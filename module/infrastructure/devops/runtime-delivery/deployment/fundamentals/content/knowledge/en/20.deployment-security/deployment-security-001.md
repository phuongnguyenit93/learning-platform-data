# Least Privilege for Users, Runners, and Applications

A pipeline may build the right artifact, run thorough tests, and deploy to the right target, yet still create major risk if the executing identity has overly broad permissions. For example, a runner that only needs to pull an image from a registry and update a Deployment is granted administrative rights over the entire cloud account; an application that only needs to read a single secret can access every secret in the project; or multiple engineers share a single production account, making it impossible to identify who made a change.

The principle of least privilege requires that each user, runner, and application has only the permissions necessary to complete its assigned task, within the required resource scope and time window. Permissions must have an owner, a purpose, an expiration or usage condition, and must be auditable and revocable.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson explains how to apply least privilege across the deployment lifecycle: from code authors and approvers to CI runners, CD controllers, workload identities, and communicating services. The goal is to limit blast radius when credentials are exposed or a pipeline is compromised, while keeping the release process operable and auditable.

## 1. What is least privilege in deployment?

Least privilege is the access-control design principle in which an identity is permitted to perform only the actions required on the required resources. Permissions should be constrained by:

- **Who:** which identity is permitted to act.
- **What:** which actions are allowed, such as read, update, deploy, or approve.
- **Which resource:** which resource, service, namespace, repository, or environment is affected.
- **When:** the time window or condition under which the permission is active.
- **How:** which channel, workload, network, device, or policy is allowed to exercise the permission.

A permission such as "administer all of production" is usually far too broad if the task is merely updating one service in one namespace. A permission such as "read secret" must also be scoped precisely: which secret, from which workload identity, in which environment, and for what duration.

### 1.1. Authentication and authorization

Two concepts must be distinguished:

- **Authentication:** verifying who the accessing user or workload is.
- **Authorization:** deciding what that identity is allowed to do on which resources.

Signing in successfully does not mean a user is authorized to deploy to production. A valid token does not prove that the token has an appropriate scope. The system must authenticate the identity and then check authorization for each operation.

### 1.2. Effective permissions are what must be controlled

An identity can inherit permissions from multiple sources: direct roles, groups, projects, inherited policies, service accounts, or token scopes. Therefore, **effective permissions** must be evaluated rather than inspecting only a single role in isolation.

When evaluating effective permissions, you need to know:

- Are permissions assigned directly or inherited from a group, project, or account?
- Does another policy grant additional permissions?
- Are there administrative permissions that allow granting additional roles to oneself?
- Are any service accounts or tokens used by that identity?
- Are there indirect permissions obtained by creating workloads, attaching roles, or reading secrets?

A role that appears to only allow deploying an application can still create a privilege-escalation path if it allows creating Pods with a privileged service account, mounting sensitive secrets, or modifying admission controller configurations.

## 2. Identities involved in the deployment lifecycle

In a CI/CD system, access permissions do not belong solely to engineers. Many different types of identities interact with source repositories, registries, cloud accounts, clusters, and runtimes.

| Identity | Typical task | Recommended permission scope |
|---|---|---|
| Developer | Read source, create branches/PRs, run tests | Repositories and development environments |
| Reviewer/approver | Review changes and approve releases | Approve permissions within assigned scope |
| CI runner | Build, test, scan, and publish artifacts | Source read, dependency read, artifact push to specific repositories |
| CD controller | Promote and deploy artifacts | Pull artifacts and update resources for designated services/targets |
| Migration job | Execute schema/data migrations | Specific database permissions within the migration window and scope |
| Runtime workload | Call dependencies and read required secrets | Dedicated identity per workload and environment |
| Operator/on-call | Investigate and remediate incidents | Role-based operational permissions with audit and expiration |
| Security/audit service | Read logs, policies, and evidence | Read-only access to required inspection data |

A single shared credential should never be used across developers, CI, CD, and runtime. If one credential is exposed, the blast radius encompasses every task that credential can perform.

### 2.1. Separate identities by task

For example, a build pipeline may need to:

- Read the source repository.
- Read dependencies from a package registry.
- Push images to the service's repository.
- Record build metadata and attestations.

A deploy pipeline may need to:

- Pull artifacts by digest.
- Read deployment configurations.
- Update a single service's workload.
- Read rollout status for verification.

A running application may need to:

- Read specific runtime secrets.
- Call one or two dependencies.
- Write business data to a designated database.

These three tasks should have three separate identities and policies. CI does not need write access to the production database; runtime does not need image push permissions; CD does not need read access to every secret in the organization.

## 3. Designing task-based roles

Role-based access control (RBAC) assigns permissions through roles. Users or workloads receive roles according to their responsibilities rather than receiving ad-hoc permissions individually.

### 3.1. Keep roles small and single-purpose

Example set of deployment roles:

- **Source Reader:** read repositories and source metadata.
- **Artifact Publisher:** push artifacts to a designated service repository.
- **Artifact Consumer:** pull artifacts and read metadata.
- **Deployment Operator:** update specific workloads and inspect rollout status.
- **Release Approver:** approve promotions per environment.
- **Incident Responder:** perform a predefined set of emergency actions.
- **Auditor:** read release records, policy decisions, and audit logs.

A role must have a description, owner, resource scope, allowed actions, granting workflow, and review date. Avoid generic role names such as "power-user" or "admin-helper" with unclear duties.

### 3.2. Separate deployment permissions from approval permissions

The person or identity performing a deployment should not necessarily be the one approving production releases. Separation of duties reduces the risk of unreviewed changes reaching critical environments.

For example:

1. A developer creates a pull request.
2. A reviewer inspects the changes.
3. CI builds and produces artifact evidence.
4. CD runs tests and deploys to staging.
5. An authorized approver approves the production release.
6. The CD controller deploys using the approved digest and configuration.

Depending on organization size, one person may hold multiple roles, but sensitive actions require explicit policies and auditing. High-risk changes may require two approvers or an independent approval.

### 3.3. RBAC and ABAC

Attribute-based access control (ABAC) makes access decisions based on attributes of the identity, resource, and context. For example, a policy may allow a CD controller to deploy when:

- The identity belongs to an authenticated pipeline.
- The repository is on the allowlist.
- The artifact has a valid signature.
- The target is the designated staging or production environment.
- The release has a valid approval.
- The current time falls within the change window.

RBAC organizes permissions by role; ABAC adds contextual conditions. Many systems combine both. Allow/deny syntax and precedence depend on the policy engine; you must understand platform semantics and test actual evaluation outcomes.

## 4. Scoping permissions by resource and environment

A permission granted across an entire account or cluster often far exceeds what is necessary. Scope permissions along administrative boundaries:

- Repository or package namespace.
- Cloud account/project/subscription.
- Region or resource group.
- Kubernetes cluster, namespace, and resource type.
- Database/schema/table or stored procedure.
- Secret path or secret identifier.
- Bucket, topic, queue, or API audience.
- Development, test, staging, and production environments.

For example, the CD identity for **orders-api** only needs to update Deployments, Services, and ConfigMaps in the **orders-production** namespace. It should not have permissions to create ClusterRoles, modify admission policies, or read secrets belonging to **payments-api**.

### 4.1. Permissions by environment

| Environment | Users | CI | CD |
|---|---|---|---|
| Development | Developers can deploy with individual permissions | Build/test | Deploy dev services |
| Test | QA team and assigned developers | Build/test/scan | Deploy to test namespace |
| Staging | Release team and QA | Read evidence | Deploy artifacts that passed gates |
| Production | Role-based operators/approvers | No direct deploy permissions needed | Deploy using scoped identity and approval |

Never let a CI runner arbitrarily select a production target via an unvalidated input. Targets must be bound to pipeline definitions, environment policies, and approvals.

### 4.2. Avoid wildcard permissions

Wildcard permissions such as `*`, `admin`, `Owner`, or cluster-wide admin rights typically permit many actions outside the intended task. If the platform forces a broad role, you must:

- Document the technical justification and enforce a time limit.
- Isolate a dedicated identity used solely for that operation.
- Add conditions by resource scope or network.
- Monitor and audit every action.
- Evaluate replacing it with a narrower role.

Never copy an administrator role from dev to production just to make a pipeline work.

## 5. Human identities and temporary access

Human permissions change with tasks, on-call shifts, and time. Granting standing production privileges to every team member increases the attack surface and complicates access management when roles change.

### 5.1. Named accounts and MFA

Every person must use a traceable individual identity. Never use shared accounts for production operations. MFA should be required for administrative actions or sensitive access according to organizational policy.

Individual accounts enable:

- Identifying the actor in audit logs.
- Revoking access when personnel leave the team.
- Reviewing permissions by owner.
- Distinguishing human actions from pipeline/workload actions.

### 5.2. Just-in-time access

Just-in-time (JIT) access grants permissions on demand and automatically expires them after a set duration. For example, an on-call engineer can request read access to production logs for one hour or permission to restart a specific workload during an incident window.

A JIT workflow may consist of:

1. The user selects the task and resource scope.
2. The system verifies identity and MFA.
3. Policy checks the role, incident/change ticket, and justification.
4. Permissions are granted for a short duration.
5. Actions are audited.
6. Permissions automatically expire and revocation is verified.

JIT reduces standing privileges, but the grant workflow must be fast enough for operational needs. Non-emergency tasks may require approval; severe incidents may use controlled break-glass access.

### 5.3. Access reviews

Periodically review:

- Do users still belong to the teams and projects they have access to?
- Is the role still needed for current responsibilities?
- Do production permissions have an expiration and an owner?
- Are there inactive or ownerless accounts?
- Are there redundant or wildcard permissions?
- Have temporary grants expired and been revoked?

Reviews should be based on effective permissions and usage history, not just directly assigned roles.

## 6. Machine identities and CI/CD runners

CI runners routinely handle source code, dependencies, and artifacts. If a runner has overly broad production permissions, a malicious pull request or compromised dependency can abuse the runner to steal credentials and alter production.

### 6.1. Dedicated runner identities

Each pipeline or task group should have its own identity. Separate:

- Build/test runners must have no production deploy permissions.
- Publish runners may only push to designated repositories.
- Staging deploy runners have permissions limited to staging targets.
- Production deploy runners may only be triggered by valid workflows and approvals.

If runners are shared across repositories or tenants, evaluate the risk of residual data and credentials between jobs. Use ephemeral runners or clean workspaces for sensitive jobs.

### 6.2. Never give production credentials to untrusted jobs

Pull requests from forks, unreviewed branches, or workflows that can execute contributor-supplied code must not receive production secrets. Check:

- Which triggers are allowed to access secrets?
- Can the workflow modify scripts before execution?
- Does the runner retain tokens or credential files after a job?
- Can the job reach metadata services or the host socket?
- Are artifacts verified before CD consumes them?

Do not rely on masking secrets in logs as the sole protection. Code executing in the job can still exfiltrate the secret over the network if the identity has access to it.

### 6.3. Short-lived credentials and workload identity federation

Instead of storing long-lived access keys in a CI secret store, use identity federation so runners receive short-lived credentials after authenticating with a trusted issuer. Policies should constrain the issuer, subject, audience, repository, workflow, or environment as supported by the platform.

Benefits:

- Reduces the window during which exposed credentials can be abused.
- Reduces the need to store long-lived secrets.
- Narrows permissions per pipeline identity.
- Supports auditing token issuance sources.

Short-lived tokens can still be abused while valid. Therefore, keep scopes narrow, audiences exact, and lifetimes short, and avoid leaking tokens into logs or artifacts.

### 6.4. Protecting runners and build environments

- Keep runner images and toolchains up to date.
- Restrict network egress to required destinations.
- Do not mount Docker/container runtime sockets into jobs that do not need them.
- Never run untrusted jobs on runners holding sensitive credentials.
- Clean workspaces and credentials after every job.
- Restrict access to the host's metadata service.
- Pin actions, plugins, and dependencies according to policy.
- Retain logs and audit trails without recording secret values.

## 7. Workload identities and running application permissions

Applications need identities to call databases, object storage, queues, secret managers, or internal APIs. Avoid embedding shared credentials into images or unprotected configuration files.

### 7.1. Workload identity

Workload identity binds an identity to a running workload—such as a Kubernetes ServiceAccount, cloud workload identity, or service mesh identity. The platform authenticates the workload and issues tokens or credentials according to policy.

Each service should have its own identity. For example:

- **orders-api** reads the orders database secret.
- **invoice-worker** reads messages from the invoice queue and writes results to invoice storage.
- **catalog-api** only reads the catalog database and cache.

If every workload shares a single overly permissive service account, one compromised container can access resources belonging to other services.

### 7.2. Permissions in Kubernetes

Kubernetes RBAC typically uses:

- **Role:** permissions within a single namespace.
- **ClusterRole:** cluster-wide permissions, or roles that can be bound within a namespace.
- **RoleBinding:** binds a role to subjects within a namespace.
- **ClusterRoleBinding:** binds a ClusterRole cluster-wide.
- **ServiceAccount:** identity for workloads inside the cluster.

Example Role allowing only reading and updating Deployments in a single namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-deployer
  namespace: orders-production
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
~~~

This is an illustrative example. Add the exact resources and verbs required by your actual deployment tool; never grant extra permissions just to silence errors without understanding the root cause.

Even an apparently narrow permission can enable privilege escalation. For instance, permission to create Pods can allow selecting a privileged ServiceAccount or mounting Secrets the Pod creator cannot read directly, depending on cluster configuration and policies. Evaluate indirect permissions and use admission policies to restrict service accounts, volumes, host namespaces, privileged containers, and image sources.

### 7.3. Disable or restrict unnecessary service account tokens

Workloads that do not call the Kubernetes API generally do not need an auto-mounted token. Disable automount or issue tokens only to workloads that need them, with appropriate audiences and lifetimes when supported by the platform. This reduces the risk of tokens being extracted from containers and used to call the API.

### 7.4. Workload-scoped secret access

If a workload needs a secret, grant read access only to that exact secret or secret path. Do not grant list and read permissions across the entire secret store unnecessarily. Use a secret manager, CSI integration, or platform-supported runtime secret injection mechanism.

Never place secrets into:

- Container image layers.
- Source repositories.
- Public Helm values or manifests.
- Logs, traces, or error messages.
- Build artifacts or SBOMs.
- Environment variables dumped into uncontrolled diagnostics.

## 8. Service-to-service authorization

In multi-service architectures, each service must verify the caller's identity and check authorization for the requested action.

### 8.1. mTLS and workload identity

Mutual TLS (mTLS) lets both sides authenticate each other's certificates during connection establishment. It proves workload identity at the transport layer when certificates are issued and validated under an appropriate trust policy.

mTLS alone does not decide which endpoints on service B service A may call. The application or policy layer still needs authorization based on identity, method, route, and resource.

### 8.2. Token audience and scope

When using bearer tokens, verify:

- Is the issuer trusted?
- Does the audience match the receiving service?
- Is the subject or workload identity permitted?
- Is the scope or role sufficiently narrow?
- Is the token unexpired and unrevoked under the system's mechanism?

Do not share a broad-audience token across multiple services if per-target tokens can be issued. Services must not accept a token solely because its signature is valid without verifying issuer, audience, and permissions.

### 8.3. Network policies do not replace authorization

Network policies restrict which workloads can connect to other workloads or endpoints. However, permitting network connectivity does not mean requests are authorized to perform every operation. Combine network segmentation, authentication, and application-level authorization.

## 9. Secret management and credential lifecycle

Credentials include passwords, API keys, tokens, certificate private keys, and other authentication material. Least privilege must go hand-in-hand with credential lifecycle management.

### 9.1. Prefer short-lived credentials

When supported by the platform, use short-lived tokens or certificates issued via workload identity. Short-lived credentials shrink the abuse window if compromised. For unavoidable long-lived credentials, keep scopes narrow, store them in a secret manager, assign an owner, and enforce a rotation schedule.

### 9.2. Rotation without disrupting rollouts

A rotation plan should:

1. Create a new credential with verified permissions and scope.
2. Update the secret manager or identity provider.
3. Roll out new workloads using the new credential.
4. Verify authentication and authorization succeed.
5. Revoke the old credential once no consumers remain.
6. Monitor for access errors after rotation.

For certificates or cookie-signing keys, an overlap period may be needed so both old and new keys verify concurrently. Retention of old keys must be governed by TTL and rollback windows, alongside an emergency revocation process if a key is compromised.

### 9.3. Detecting and handling exposed credentials

- Revoke or rotate the credential based on impact severity.
- Identify the identity, resource scope, and exposure timeframe.
- Inspect audit logs and network activity.
- Verify whether data was read, modified, or exfiltrated.
- Re-issue permissions with a narrower scope.
- Purge the credential from logs, artifacts, and repositories per procedure.
- File an incident record and update secret scanning and policies.

Removing a secret from source history does not revoke an exposed credential. You must rotate or revoke it at the issuing system.

## 10. Break-glass and emergency access

Some incidents require operations beyond day-to-day permissions. Break-glass is a controlled emergency access mechanism, not an administrative account for routine work.

A break-glass mechanism should include:

- Dedicated identities, never shared across multiple people.
- MFA or strong verification steps.
- Justification and incident/change reference.
- Predefined permission scope.
- Short duration and automatic expiration where possible.
- Complete auditing and alerts upon use.
- Post-incident review by an independent party.
- A revocation and credential rotation procedure if exposure is suspected.

Never store break-glass passwords in a wiki or shared configuration file. If emergency credentials must be held offline, enforce controlled storage, access, and inventory procedures.

## 11. Auditing and traceability

A least-privilege system must be able to answer who or which workload did what, where, when, under which release, and under which permission.

Audit events should record:

- Actor identity and identity type (human, CI, CD, workload).
- Action or API verb.
- Resource and environment.
- Timestamp and request/correlation ID.
- Source pipeline, workflow, or session.
- Approval, change, or incident reference if applicable.
- Policy decision or associated role when provided by the platform.
- Success or failure outcome.

Never record tokens, passwords, private keys, or secret values in audit logs. Logs must be protected from modification or deletion by the same identities that hold deploy permissions. Forward audit logs to centralized storage with separate write permissions and appropriate retention.

### 11.1. Monitoring anomalous behavior

Signs requiring investigation include:

- A CI runner accesses production secrets outside a deploy workflow.
- A service account calls an API not in its declared dependencies.
- A developer modifies an IAM role or ClusterRole without approval.
- Credentials are used outside expected hours or regions.
- An identity reads a large number of unrelated secrets or artifacts.
- A deployment job modifies resources outside its namespace or service.
- Break-glass access is used without a corresponding incident record.

Alerts need owners and response runbooks. Unacted-upon alerts create an illusion of control without reducing actual risk.

## 12. Policy as code and pre-deployment permission checks

Policy as code expresses security conditions in a testable and automatically enforceable form. You can use cloud policy engines, Kubernetes admission controllers, CI policy checks, or centralized authorization systems.

### 12.1. Conditions you can check

- Workloads must use an approved ServiceAccount.
- Containers must not run as privileged without an exception.
- Disallow mounting `hostPath` or host sockets outside policy.
- Images must come from allowed registries and use digests.
- Deployment identities may only update in-scope resources.
- Production releases must have approval.
- Secret references must point to secrets in the matching environment.
- Service-to-service calls must have matching identity and scope.
- New roles must not grant wildcard or administrative permissions outside process.

### 12.2. Pre-deploy and post-deploy checks

Pre-deployment policies check manifests, roles, secret references, and approvals before applying. Post-deployment verification inspects actual state, effective permissions, and real workload identities.

A manifest passing policy checks does not guarantee runtime safety if:

- Cluster role bindings differ from what was reviewed.
- The admission controller is inactive.
- The workload receives unexpected tokens.
- A secret is mounted via an alternate path.
- An operator manually edits permissions after deployment.

Therefore, reconcile desired state against actual state and audit post-release permission changes.

## 13. Example: separating CI, CD, and runtime permissions for orders-api

Suppose a team deploys **orders-api** to Kubernetes and uses a database, a queue, and a secret manager.

**CI build identity**

- Reads the **orders-api** repository.
- Reads dependencies from the package registry.
- Pushes images to the **platform/orders-api** repository.
- Writes build provenance and SBOMs.
- Has no access to the production cluster or production database.

**CD production identity**

- Pulls images by digest.
- Reads approved release manifests and config revisions.
- Updates Deployments and Services in the **orders-production** namespace.
- Reads rollout status and necessary Pod states.
- Cannot create ClusterRoles, modify node pools, or read secrets of other services.

**Runtime identity**

- Reads the database secret for `orders-api`.
- Connects to the database using a database role limited to business-required permissions.
- Consumes the orders queue if required by the service.
- Calls the shipping API using a token with the proper audience and scope.
- Has no permissions to push images or modify Kubernetes resources.

**Human approver/operator**

- Reviewers inspect code and release evidence.
- Approvers approve the digest and production target.
- On-call receives JIT permissions when needed for incident response.
- Break-glass is reserved for emergencies, with auditing and post-incident review.

If the CI runner is compromised, its permissions do not allow modifying production workloads or reading database credentials. If **orders-api** is compromised, the runtime identity limits damage strictly to the dependencies the service actually needs.

## 14. Common mistakes in deployment access control

| Mistake | Consequence | Improvement |
|---|---|---|
| Sharing admin credentials across CI/CD/runtime | A single credential leak compromises the entire system | Separate identities by task |
| Granting Owner or cluster-admin to deploy bots | Pipelines can modify out-of-scope resources | Scope roles narrowly by namespace/resource/verb |
| Using shared human accounts | Cannot trace individual actors | Use named accounts and dedicated identities |
| Storing long-lived access keys in CI secrets | Credentials can be stolen and abused long-term | Use federation and short-lived tokens |
| Allowing untrusted forks/PRs to read production secrets | Malicious code can exfiltrate credentials | Separate workflows and runners; never pass secrets to untrusted jobs |
| Sharing one ServiceAccount across all workloads | One compromised service can access other services' resources | Assign dedicated ServiceAccounts per workload |
| Granting read access to the entire secret store | Exposes secrets outside the task | Scope secrets by path or resource |
| Relying solely on network policies | Allowed network requests can still exceed business permissions | Combine mTLS/tokens with authorization |
| Roles without owners or review dates | Permissions persist long after they are no longer needed | Enforce access reviews and expiration |
| Using break-glass daily | Loses distinction between emergency and routine actions | Implement JIT workflows and separate auditing |
| Checking only manifests, not actual state | Effective permissions can drift after deployment | Run post-deploy permission verification |
| Rotating without an overlap plan | Existing workloads abruptly lose access | Rotate in phases and verify consumers |

## 15. Least-privilege release checklist

### Human identities

- [ ] Every user operates with an individual named identity.
- [ ] MFA is enforced for sensitive permissions per policy.
- [ ] Developer, reviewer, approver, and operator roles are clearly defined.
- [ ] Production access has a scope, owner, and expiration.
- [ ] JIT and break-glass access have auditing, expiration, and review.
- [ ] Access reviews verify effective permissions.

### CI/CD identities

- [ ] CI build, artifact publish, and CD deploy use separate identities.
- [ ] Untrusted runners do not receive production credentials.
- [ ] Short-lived tokens/federation are used where supported by the platform.
- [ ] CD only deploys to the designated service, namespace, and environment.
- [ ] Approvals are bound to artifact digest, target, and release plan.
- [ ] Runner workspaces, tokens, and credentials are cleaned up after jobs.

### Runtime workloads

- [ ] Each workload has its own ServiceAccount or workload identity.
- [ ] Permissions are granted only to required dependencies.
- [ ] Secrets are read by specific resource or path.
- [ ] Service-to-service calls validate identity, audience, and scope.
- [ ] Workloads not calling the Kubernetes API do not receive unnecessary tokens.
- [ ] Network egress and admission policies are restricted.

### Auditing and operations

- [ ] Assigned permissions have an owner, purpose, and review period.
- [ ] Audit logs record actor, action, resource, target, and outcome.
- [ ] Audit logs contain no secret values.
- [ ] Alerts exist for privilege escalation and anomalous access.
- [ ] Policies are checked pre-deploy and actual state is verified post-deploy.
- [ ] Credential rotation and incident revocation are rehearsed.

## 16. Measuring access control effectiveness

Key metrics for evaluating least-privilege adoption include:

- **Standing privilege count:** number of identities with permanent production privileges.
- **Overprivileged identity count:** number of identities holding permissions beyond their defined tasks.
- **JIT access ratio:** proportion of sensitive accesses granted temporarily.
- **Credential age:** age of remaining long-lived credentials.
- **Workload identity coverage:** proportion of workloads using dedicated identities instead of shared secrets.
- **Access review completion:** proportion of permissions reviewed on schedule by owners.
- **Stale permission count:** number of no-longer-needed permissions not yet revoked.
- **Privilege escalation events:** number of changes to high-privilege roles or policies.
- **Audit coverage:** proportion of sensitive operations with complete trace events.
- **Policy violation rate:** number of releases or workloads violating policies.

Do not optimize by reducing permissions to the point that workloads cannot operate or incidents cannot be resolved. The goal is sufficient, justifiable permissions granted through governed processes. Exceptions require justification, an owner, an expiration, and monitoring.

## 17. Conclusion

Least privilege must apply across humans, CI/CD runners, and running applications. Identities must be separated by task; permissions must be constrained by action, resource, environment, and time. RBAC provides roles, ABAC adds contextual conditions, and workload identities plus short-lived credentials reduce reliance on long-lived secrets.

In a deployment workflow, CI only needs permissions to build and publish artifacts; CD only needs permissions to promote and update assigned resources; runtime only needs access to dependencies serving business logic. Human production access should be role-based or JIT, while break-glass access requires expiration and auditing. Combining policy as code, effective-permission checks, secret lifecycle management, and auditing shrinks the blast radius when any single identity is compromised and keeps every release traceable.
