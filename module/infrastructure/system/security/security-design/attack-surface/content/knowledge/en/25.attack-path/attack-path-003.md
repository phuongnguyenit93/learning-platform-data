# Privilege escalation path: identifying and preventing privilege escalation paths

A privilege escalation path is a chain of conditions, weaknesses, identities, permissions, and trust boundaries that an actor can combine to achieve a higher level of privilege than initially granted. A path may start from an ordinary user account, a compromised workload, a misconfigured API, or a host running an exploitable service; it can then traverse data access permissions, credentials, groups, roles, service accounts, control planes, or deployment workflows to reach high-value resources.

Privilege escalation can occur within a host, an application, a tenant, a cloud account, or across multiple systems. A single permission is sometimes harmless on its own, yet when combined with secret-read access, pipeline execution capability, service account impersonation, or policy modification rights, it can form a path to administrator, owner, or control plane access. Evaluating individual vulnerabilities in isolation therefore often misses the risk of the full chain.

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, privilege escalation paths must be modeled as a graph with sources, transition steps, preconditions, trust boundaries, and targets. The goal is to determine how an identity or workload can gain higher permissions, which paths can reach critical assets, which permissions create a large blast radius, and which controls can sever the path before an attacker obtains elevated privileges.

## 1. What is privilege escalation?

Privilege escalation occurs when a subject gains the ability to perform actions exceeding their initially granted permissions or outside their authorized business scope. Privileges may include operating system permissions, application permissions, data permissions, cloud permissions, Kubernetes permissions, CI/CD permissions, or identity administration permissions.

Two basic forms:

- **Vertical privilege escalation:** a subject moves up to a higher privilege level within the same domain, such as from user to administrator, from an unprivileged process to root, or from a read-only role to an administrative role.
- **Horizontal privilege escalation:** a subject accesses resources belonging to another subject with an equivalent privilege level, such as user A reading user B's profile or a tenant A workload accessing tenant B resources. Horizontal escalation does not necessarily elevate a role, but it breaches the granted scope of authority.

Some chains combine both: a user mistakenly accesses an administrator's object, reads a service secret, and then uses the service identity to modify configurations or grant a higher role.

### 1.1. Distinguishing privilege escalation from related concepts

| Concept | Meaning | Relationship to privilege escalation |
|---|---|---|
| Initial access | Gaining an initial foothold | Can be the first step of an escalation path |
| Lateral movement | Moving between systems or workloads | Can expose new credentials and permissions |
| Privilege escalation | Increasing privilege level or scope | The goal of an escalation chain |
| Persistence | Maintaining access over time | Can be established after escalation |
| Credential theft | Obtaining credentials or tokens | Can enable transition to another identity |
| BOLA/IDOR | Accessing out-of-scope objects | Can be horizontal escalation |
| Misconfiguration | Configuration creating incorrect permissions or trust | Often a condition along the attack path |

Not every lateral movement activity increases privileges, and not every authorization flaw leads to administrator access. Precisely describe before/after permissions, affected resources, and conditions before concluding escalation occurred.

## 2. Modeling a privilege escalation path

An escalation path typically includes the following components:

1. **Starting point:** the user, service, process, container, endpoint, or workload that an attacker controls or can interact with.
2. **Identity context:** the principal, groups, roles, tokens, service accounts, or credentials currently held.
3. **Weakness or excessive permission:** misconfiguration, overly broad permissions, missing checks, exposed secrets, or weak trust boundaries.
4. **Transition:** action or relationship allowing movement from one identity/resource to another.
5. **Intermediate node:** intermediate system, account, secret, pipeline, database, or control plane.
6. **Target privilege:** higher privilege, sensitive account, critical data, or infrastructure control.
7. **Impact:** data modification, takeover, disabling controls, cross-tenant access, or service disruption.

~~~mermaid
flowchart LR
    Start["Starting point: user / workload"] --> Weakness["Weak permission or trust"]
    Weakness --> Credential["Credential / token / role transition"]
    Credential --> Intermediate["Intermediate system or identity"]
    Intermediate --> Target["Privileged identity / control plane"]
    Target --> Impact["Sensitive data or critical operation"]
    Control["Preventive control"] -. cuts path .-> Weakness
    Monitor["Detection and response"] -. detects transition .-> Intermediate
~~~

The graph must describe both conditions and evidence. An arrow should not merely mean "can access"; it must indicate which permission, via which mechanism, under which conditions, and what configuration or testing evidence supports the conclusion.

### 2.1. Nodes and edges

- **Node** represents a principal, resource, host, workload, secret, policy, group, role, or control plane.
- **Edge** represents a relationship or action such as assume role, read secret, modify pipeline, impersonate service account, write policy, access object, or execute workload.
- **Precondition** describes what must hold before the edge is usable.
- **Trust boundary** shows where privileges or data cross into another administrative domain.
- **Control** is a measure that prevents, restricts, or detects the edge.
- **Evidence** is a configuration, log, policy, test result, or owner confirmation supporting the edge.

Do not connect two nodes simply because they sit in the same network. Network reachability is not equivalent to authentication, authorization, or the ability to execute privileged actions.

## 3. Classification of escalation paths

### 3.1. Application escalation

Examples:

- A user modifies a request to alter role, owner, tenant, or verification status.
- An API checks endpoint access permissions but skips object- or field-level checks.
- A workflow allows users to self-approve changes they initiated.
- An import/export feature allows operations on out-of-scope records.
- An admin API is exposed on an internal route or lacks authorization.

Key controls are server-side authorization by subject, resource, action, and context; separation of duties; server-side business invariant validation; and consistent policy enforcement across all endpoints, jobs, and data channels.

### 3.2. Operating system and host escalation

Common causes:

- Services running as root or local administrator unnecessarily.
- Overly broad write permissions on files, directories, service configurations, or scheduled tasks.
- Privileged processes loading libraries, plugins, or scripts from untrusted locations.
- Administrative credentials stored in configuration files, environment variables, memory dumps, or scripts.
- Sudo, service control, or group memberships broader than job duties.
- Unpatched kernel, driver, or service vulnerabilities.

Assessment must determine process identity, file/service permissions, writability of components used by privileged processes, patch levels, credential access, and paths from a local foothold to system privileges.

### 3.3. Identity and directory escalation

Examples:

- A user has permission to modify membership of a sensitive group.
- A service account has permission to reset credentials or modify roles of other principals.
- Delegation or trust relationships allow out-of-scope impersonation.
- Identity provider administrative privileges assigned to an overly broad group.
- Weak recovery flows enabling takeover of privileged accounts.
- Admin sessions/tokens stolen or accepted by services with the wrong audience.

Examine both direct permissions and indirect permissions through group nesting, delegated administration, role assignments, federation, service principals, and recovery processes.

### 3.4. Cloud escalation

A workload may have permission to read secrets, create resources, attach roles, update trust policies, or impersonate another service identity. If that role can grant further permissions, an attacker can move from the initial workload to cloud administrator or account owner.

Surfaces to review:

- IAM roles, policies, permission boundaries, and trust policies.
- Service accounts, managed identities, and workload federation.
- Secret managers, KMS keys, and credential stores.
- Compute instance metadata and workload credential endpoints.
- Storage policies, snapshots, backups, and data exports.
- Deployment pipelines and infrastructure-as-code roles.
- Organization/account management and cross-account trust.

Cloud permissions must be evaluated by effective actions and policy relationships, not just role names.

### 3.5. Container and Kubernetes escalation

Configurations to inspect:

- Containers running privileged or with unnecessary Linux capabilities.
- Inappropriately mounted host namespaces, hostPath, or devices.
- Service account tokens mounted into workloads that do not need them.
- Overly broad RBAC allowing create/patch pods, role bindings, secrets, or admission configurations.
- Workloads able to impersonate service accounts or create workloads under privileged identities.
- Exposed administrative surfaces on nodes, kubelet, container runtime, or control plane.
- Network policies permitting unintended paths to metadata, control plane, or secret services.

Do not conclude a Pod can take over a node merely because the Pod runs in the cluster. Identify the specific capabilities, mounts, namespaces, runtime behaviors, node configurations, and policies that create a privilege transfer path.

### 3.6. CI/CD and supply chain escalation

Pipelines often hold stronger credentials than developers or runtime services. If someone can modify workflows, dependencies, build scripts, runner configurations, or artifacts trusted by a pipeline, they can cause the pipeline to exercise the deployment service account's privileges.

Points to inspect:

- Who can modify pipeline definitions and protected branches?
- Which identities and secrets do runners use?
- Can pull requests from forks access secrets?
- How are artifact provenance and source revisions verified?
- Are deployment approvals separated from source authors?
- What are the scope/audience and lifetime of CI tokens?
- Can the pipeline modify IAM, cluster roles, or production policies?

## 4. Effective permissions: direct, inherited, and transitive

Effective permissions are often broader than what is visible in a single policy. A principal can receive permissions via:

- Direct role assignments.
- Group memberships and nested groups.
- Inherited policies from folders, projects, subscriptions, or organizations.
- Service accounts or workload identities.
- Delegated administration.
- Trust relationships between domains/accounts.
- Policy attachments or resource-based policies.
- Permission sets, session policies, and policy boundaries.
- Permissions inherited from pipelines, runners, or deployment environments.

When inventorying, account for merged permissions and interactions among allow/deny, explicit deny, boundaries, conditions, resource policies, and session contexts according to the platform's semantics. Effective permissions cannot be deduced merely by reading an isolated policy JSON.

### 4.1. Direct and transitive permissions

For example, a developer lacks direct permission to deploy to production, yet can modify a workflow; the workflow runs under a deployment identity authorized to deploy. A developer might not own a cloud role, yet can modify the trust policy of a service account used by the pipeline. This is transitive privilege through an intermediate component.

A review must ask: which components trusted, executed, or consumed by a stronger identity can this principal modify?

## 5. Identifying starting points and targets

An attack path must have a concrete starting point and a meaningful target.

### 5.1. Starting points

Examples:

- Standard authenticated user.
- Support staff member belonging to a team.
- Workload running in an application namespace.
- Pipeline service account.
- Container in a node pool.
- Administrative workstation.
- External integration with API credentials.
- Federated partner account.

Explicitly record initial access level: unauthenticated, authenticated, local user, low-privilege service, developer, or workload identity. Do not assume an attacker controls a host if scope only proves the ability to call an API.

### 5.2. Targets

Targets may include:

- System administrator or owner.
- Domain/directory administrator.
- Cloud account/subscription/project owner.
- Kubernetes cluster-admin or node management privileges.
- Production deployment identity.
- Database owner or read access to restricted data.
- Signing keys, KMS keys, or secret manager administrator.
- Permission to modify security policies, audits, or logging.
- Access to other tenants or other customers' data.

Targets should be defined by action and asset—for example, "able to modify production account policies"—rather than simply writing "admin access."

## 6. Sources creating escalation paths

### 6.1. Excessive privilege

Permissions granted beyond duties, lacking expiry, unreviewed, or retained after role changes. Unused permissions can turn a minor compromise into a wide-ranging incident.

### 6.2. Misconfiguration

Incorrect policies, trust rules, network routes, service settings, or deployment parameters can open a privilege transition. Inspect default configurations, runtime overrides, and template-generated configs.

### 6.3. Credential and secret exposure

Credentials in repositories, build logs, environments, shared drives, backups, support tickets, or memory dumps can let an attacker transition to a stronger identity.

### 6.4. Insecure delegation

A service allowed to act on behalf of a user or another service without constraining audience, scope, resource, and actor. If the service is compromised, an attacker can exercise delegated permissions.

### 6.5. Authorization gaps

Endpoints, objects, fields, tenants, GraphQL resolvers, export jobs, or background workers that fail to enforce complete authorization. Permissions enforced at one layer are not propagated or re-verified at the next layer.

### 6.6. Vulnerable privileged components

A component running with high privileges that has vulnerabilities, untrusted dependencies, or plugins/scripts controllable from a low-privilege source. Assessment must establish practical conditions and interactability within the approved scope.

### 6.7. Weak recovery and approval workflows

MFA reset, credential re-issuance, privilege approval, or break-glass workflows can become bypass routes around normal controls. Assess requester, approver, evidence, and audit together.

## 7. Identity graphs and permission graphs

An identity graph describes principals, groups, roles, workloads, and trust relationships. A permission graph describes what actions a principal can perform on which resources and via which policies. Combining both graphs reveals transitive paths.

Illustrative example:

~~~mermaid
flowchart TD
    Dev["Developer"] -->|can modify| Pipeline["CI pipeline"]
    Pipeline -->|runs as| DeploySA["Deployment service account"]
    DeploySA -->|can assume| CloudRole["Cloud deployment role"]
    CloudRole -->|can update| IAMPolicy["IAM policy"]
    IAMPolicy -->|grants| AdminRole["Privileged role"]
    AdminRole -->|controls| Production["Production resources"]
~~~

This path is only feasible if every edge meets its corresponding conditions. For instance, branch protection, signed commits, independent approval, protected environments, or policy boundaries can sever an edge. Record those conditions instead of treating the illustrative diagram as proof of exploitation.

### 7.1. Node and edge schema

| Attribute | Node | Edge |
|---|---|---|
| Identifier | Unique principal/resource ID | Relationship or action ID |
| Type | User, group, role, service, host, secret, resource | Membership, assume, read, write, execute, delegate |
| Owner | Identity/resource owner | Owner of policy or workflow |
| Scope | Tenant, account, project, namespace, host | Scope conditions |
| Privilege | Current permissions or sensitivity level | Transferred/gained permissions |
| Preconditions | State and context | Authentication, approval, network, time, trust |
| Evidence | Inventory, config, log | Policy, binding, test, or audit |
| Controls | MFA, isolation, hardening | Deny, approval, condition, monitoring |
| Confidence | Node data reliability | Relationship reliability |

## 8. Evaluating edges and preconditions

Each step in an escalation path must be verified across:

- **Reachability:** can the principal reach the endpoint, API, host, or control plane?
- **Authentication:** is the identity authenticated and can it be spoofed?
- **Authorization:** does the policy permit that action?
- **Precondition:** which roles, groups, secrets, approvals, network paths, or states are needed?
- **Execution context:** under which identity does the action execute?
- **Scope:** do permissions apply to one object, namespace, project, account, or the whole organization?
- **Time:** when is the permission active and how long does it last?
- **Evidence:** which configuration or test proves the edge?
- **Mitigation:** which controls can prevent or restrict the edge?

Do not label a path "exploitable" merely because a policy looks broad. Distinguish:

- **Confirmed:** configuration evidence and authorized testing confirm the path.
- **Strongly indicated:** configuration shows the path likely exists, with one condition unverified.
- **Potential:** hypothesis needing additional data or testing.
- **Blocked:** a verified control severs the path within the scope and timeframe of the assessment.

## 9. Escalation paths in applications and APIs

### 9.1. Role/tenant/owner mass assignment

A profile update endpoint may accept additional attributes like role, tenant ID, owner ID, or verification status if the server binds requests directly to entities. A user allowed only to edit a display name who can alter administrative attributes creates a path from standard user to elevated privilege.

Controls:

- Dedicated input DTO allowlists per use case.
- Server derives owner and tenant from trusted identity/context.
- Field-level authorization for all writable properties.
- Server-side validation of business invariants.
- Test requests containing out-of-contract fields and nested objects.

### 9.2. BOLA/IDOR and horizontal privileges

If an API only verifies that a user is logged in without checking object ownership or relationships, a user can access another user's objects. When objects contain tokens, API keys, invitations, or administrative privileges, horizontal access can become the first step of vertical escalation.

Controls:

- Queries scoped by principal/tenant.
- Authorization on every object and nested resource.
- Do not rely on hard-to-guess IDs as protection.
- Cross-user and cross-tenant testing.

### 9.3. Workflows and separation of duties

A user who submits a request and approves their own request can obtain privileges or sensitive changes beyond their duties. Approval steps should separate requester, approver, and executor based on risk level.

### 9.4. Background jobs and delegated context

Jobs may run under a service identity stronger than the initiating user. If a job does not record the actor, tenant, and purpose—or does not re-verify permissions at execution time—a low-privilege request can cause a worker to perform high-privilege actions.

Controls:

- Job payloads contain only references and minimal context.
- Workers authenticate the job producer and check policies before execution.
- Service identities have narrow permissions per job type.
- Audit both the original actor and executing workload.
- Control replay, idempotency, and queue poisoning.

## 10. Escalation paths through identity providers and directories

The identity provider is a central control point. Permission to modify groups, reset credentials, edit federation, or create service principals can affect multiple applications.

Review:

- Who can create, edit, or delete users/groups/roles?
- Who can add members to privileged groups?
- Do nested groups or dynamic groups grant indirect privileges?
- Who can reset MFA or recover accounts?
- Who can create app registrations, service principals, or client credentials?
- Who can change redirect URIs, federation trust, or signing configurations?
- Who can grant consent for applications to access data?
- Are there delegated admins or cross-directory trusts?
- Are break-glass privileges protected, monitored, and reviewed?

Controls:

- Separate identity administration roles from application administration roles.
- Use phishing-resistant MFA for privileged accounts where feasible.
- Just-in-time elevation and task-based approvals.
- Alert on changes to groups/roles, credentials, federation, and recovery methods.
- Review group nesting and indirect privileges.
- Protect break-glass accounts and test usability periodically.

## 11. Escalation paths in cloud IAM

Cloud IAM may combine identity-based policies, resource-based policies, trust policies, permission boundaries, organization policies, session policies, and conditions. A principal might lack direct admin permissions yet have permission to alter a policy or resource trusted by a stronger principal.

### 11.1. Patterns to look for

- A principal can assume another principal's role.
- A workload can attach or change a service identity.
- A role can modify policy attachments or trust relationships.
- An identity can read secrets used by a deployment/admin service.
- A pipeline can create resources with a stronger role.
- A resource policy permits cross-account principal access.
- Permission boundaries or conditions are missing/not applied on a permission-granting path.
- KMS key policies permit decryption or modification of key permissions.

### 11.2. Controls

- Least privilege by action, resource, and condition.
- Separate role creation from policy attachment and role assumption permissions.
- Restrict trust policies by principal, audience, subject, and external ID where appropriate.
- Use permission boundaries and organization guardrails for role creation/assignment permissions.
- Restrict secret read and KMS decrypt permissions.
- Use short-lived workload identities instead of long-lived credentials.
- Alert on policy changes, anomalous role assumptions, and privilege grants.
- Check effective permissions using platform tools and approved test roles.

Do not rely on permission boundaries as the sole control. Verify overall policy evaluation and whether resource-based policies create another allow path.

## 12. Escalation paths in Kubernetes and containers

Kubernetes involves many identity and policy types: users, groups, service accounts, RBAC, admission control, node identities, cloud workload identities, and certificates. Escalation paths can run from workload creation rights to a privileged service account, from Pod to node, or from an application namespace to the control plane.

### 12.1. Review questions

- Can a principal create or modify Pods, Deployments, Jobs, or CronJobs?
- Can they specify an arbitrary `serviceAccountName`?
- Can they create RoleBindings/ClusterRoleBindings?
- Can they read Secrets or tokens from other namespaces?
- Do Pods use privileged mode, hostPath, hostNetwork, hostPID, or sensitive capabilities?
- Can they access kubelet, node APIs, or the metadata service?
- Can they modify admission webhooks, policies, or image registry configurations?
- Do service accounts have minimal audiences and RBAC?
- Do node roles hold overly broad cloud permissions?

### 12.2. Controls

- Namespace-scoped RBAC with specific resources/verbs.
- Separate workload creation permissions from choosing privileged service accounts.
- Use admission policies to block privileged containers, host mounts, and unapproved specs.
- Do not mount service account tokens when workloads do not need them.
- Restrict audience and permissions of projected tokens.
- NetworkPolicy and egress controls for metadata/control plane.
- Image provenance, signatures, and registry allowlists.
- Separate node pools, workload identities, and security boundaries for sensitive workloads.
- Audit workload create/patch, role bindings, secret access, and exec/attach.

## 13. Escalation paths via host, service, and runtime

A host compromise can create a path to service identities or other resources if processes hold credentials or broad system permissions.

Factors:

- Process owner and privileges.
- File/registry/service configuration permissions.
- Scheduled tasks, service managers, and startup mechanisms.
- Kernel capabilities, namespaces, and sandbox boundaries.
- Local groups, sudo rules, and administrative shares.
- Secrets, tokens, certificates, and keys in memory/config.
- Management, backup, monitoring, and endpoint management agents.
- Patch level and exploitability of privileged components.

Controls:

- Run services under dedicated low-privilege accounts.
- Remove unnecessary write permissions on binaries, configs, and directories loaded by privileged services.
- Restrict sudo/service control and local admin membership.
- OS hardening, patching, and application control.
- Secret managers and workload identities instead of static credentials.
- EDR/application control and auditing of privilege changes.
- Separate the management plane from the workload plane.

## 14. CI/CD, repositories, and build identities

CI/CD typically connects source control, package registries, build runners, artifact stores, signing services, and production deployment. This forms a trust chain that can create an escalation path from source modification rights to deployment or IAM provisioning rights.

Review:

- Merge permissions and branch protection bypasses.
- Workflow triggers from forks, tags, releases, or comments.
- Secret availability in jobs and pull requests.
- Runner isolation, persistence, and workspace reuse.
- CI job token permissions.
- Artifact provenance and signing keys.
- Production environment approvals.
- Deployment and IAM modification permissions of service accounts.
- Dependencies, build plugins, and scripts executed in the pipeline.

Controls:

- Protected branches and independent code reviews.
- Read-only default CI tokens; grant write permissions per job.
- Ephemeral runners and separate trust zones for forks/untrusted code.
- Do not expose production secrets to untrusted pull requests.
- Artifact signing, provenance, and deployment verification.
- Separate pipeline authors from production approvers.
- Short-lived workload identities with narrow audiences/scopes.
- Audit workflows, secret access, and role assumptions.

## 15. Database and data platform privilege escalation

A read-only data account can become an intermediate step if the data contains credentials, tokens, connection strings, or information to compromise another service. Permissions to write schemas, procedures, or extensions can have impacts extending beyond data tables.

Review:

- Database roles, schema ownership, and grant inheritance.
- Permissions to create/alter procedures, functions, triggers, extensions, or jobs.
- Permissions to read secrets, credential tables, and backups.
- Service accounts shared between application runtime and migrations.
- Cross-database links, linked servers, foreign data wrappers, or external integrations.
- Backup/restore and snapshot permissions.
- Replication, CDC, and data export administration permissions.

Controls:

- Separate runtime roles, migration roles, backup roles, and DBA roles.
- Runtime accounts should not own schemas unless required.
- Restrict DDL permissions and permissions to create executable objects.
- Separate credentials by service and environment.
- Protect backups, snapshots, and exports.
- Audit grant/revoke, schema changes, and privileged queries.
- Inspect data flows from databases to secrets or other service identities.

## 16. Credential paths and secret chaining

A credential path is a chain where a principal can read, use, or expose a credential representing another principal. For example, workload A reads a secret used by workload B; B has production deployment permissions; the pipeline uses B's credential to modify resources.

Map out:

- Secret owners and consumers.
- Principals with read, list, write, rotate, or decrypt permissions.
- Where secrets are mounted, injected, or cached.
- Environments where the credential is valid.
- Token audiences and client bindings.
- Rotation and revocation paths.
- Whether logs/backups/CI artifacts contain copies.

Do not only check who can read a secret. Determine what actions the credential authorizes, where it applies, and which identities it can exchange into. A read-only secret in a vault may still hold administrative credentials with extensive privileges on a target system.

## 17. Trust boundaries and confused deputy

A confused deputy occurs when a high-privilege component performs an action requested by a low-privilege caller without properly checking identity, intent, or scope. The service exercises its own privileges on behalf of the caller, inadvertently acting as an escalation bridge.

Examples:

- An API accepts a user-supplied object ID and uses a service account authorized across all tenants.
- A worker processes a job without verifying the original tenant and actor.
- A gateway validates a token, yet the backend trusts an identity header that can be spoofed.
- A deployment service accepts an artifact or manifest from an unverified source.
- Admin automation fulfills a request based solely on a caller-provided ticket ID.

Controls:

- Keep actor, subject, and workload identities distinct.
- Enforce authorization at the resource server or point of execution.
- Bind audience, scope, tenant, and resource.
- Authenticate job/event sources and payload integrity.
- Do not allow stronger service identities to automatically expand caller privileges.
- Audit both the original caller and executing principal.

## 18. Building an attack graph and finding critical paths

An attack graph can contain multiple paths to the same target. The shortest path is not necessarily the most dangerous; a longer path may be easier to execute if all edges are already confirmed.

### 18.1. Steps to construct

1. Select the target privilege and critical assets to protect.
2. List principals with direct permissions to the target.
3. Trace back permissions, trust, and credentials that can yield those principals.
4. Add intermediate nodes such as pipelines, secrets, service accounts, hosts, and groups.
5. Record preconditions for each edge.
6. Attach evidence and confidence levels.
7. Mark controls currently severing edges.
8. Identify alternative paths leading to the same target.
9. Check whether paths rely on unverified assumptions.
10. Identify controls capable of eliminating multiple paths at once.

### 18.2. Attack graph data example

~~~json
{
  "nodes": [
    {"id": "developer", "type": "principal", "privilege": "low"},
    {"id": "pipeline", "type": "workload", "privilege": "deployment"},
    {"id": "deploy-role", "type": "role", "privilege": "high"},
    {"id": "prod-policy", "type": "policy", "privilege": "critical"}
  ],
  "edges": [
    {
      "from": "developer",
      "to": "pipeline",
      "action": "modify_workflow",
      "precondition": "workflow change is not independently approved"
    },
    {
      "from": "pipeline",
      "to": "deploy-role",
      "action": "runs_as",
      "precondition": "pipeline identity can assume deployment role"
    },
    {
      "from": "deploy-role",
      "to": "prod-policy",
      "action": "update_policy",
      "precondition": "role has policy administration permission"
    }
  ]
}
~~~

This is illustrative data for modeling relationships, not proof that a specific pipeline can be compromised. Each precondition must be verified with configuration and in-scope testing.

### 18.3. Finding cut points

A control can sever one or more edges:

- Independent approval severs turning workflow edits into deployment rights.
- Protected environments restrict which pipelines can deploy.
- Workload identity audience restrictions prevent tokens from being used at other services.
- Permission boundaries prevent roles from creating excessive privileges.
- Secret isolation prevents workloads from reading other services' credentials.
- Admission policies block creating workloads with privileged service accounts.
- Resource authorization stops services from exercising their own privileges on behalf of callers.

Prioritize controls that sever multiple paths and shrink the blast radius, while evaluating operational impact and bypass potential.

## 19. Assessing path risk

Do not just count steps. A path with few steps leading to a signing key or cloud owner can be far more dangerous than a long path leading to low-sensitivity data.

Assessment factors:

- **Initial access likelihood:** how easily can an attacker reach the starting point?
- **Edge exploitability:** does each step require rare or common conditions?
- **Privilege gain:** how high do privileges escalate?
- **Target criticality:** what is the target's value and impact?
- **Blast radius:** how many tenants/services/accounts does one compromised identity affect?
- **Exposure:** is the path reachable from the Internet, internally, or only in special environments?
- **Detection:** are actions logged and alerted on in time?
- **Persistence:** do privileges persist long-term or self-recreate?
- **Recovery:** can revocation, rotation, or rollback occur rapidly?
- **Evidence confidence:** is the path verified or still a hypothesis?

### 19.1. Simple prioritization model

A 1–5 scale can be used for likelihood, impact, and confidence:

~~~
Priority score = Likelihood × Impact
Confidence = Confirmed / Strongly indicated / Potential
~~~

Scores help order reviews; they do not replace expert judgment. A low-confidence path with a critical target may still need early verification. Do not compare scores across teams if scale definitions differ.

### 19.2. Assessing blast radius

Ask:

- How many resources can this identity access?
- Does it span multiple tenants/accounts/regions?
- Can it create or provision additional identities?
- Can it alter logging, monitoring, backups, or security policies?
- Can it sign artifacts/tokens or alter roots of trust?
- Can access persist after the original user is disabled?

Permissions capable of creating further permissions usually have a high blast radius and require strong guardrails.

## 20. Layered preventive controls

### 20.1. Identity and authentication

- Strong MFA for privileged accounts.
- Phishing-resistant authentication where appropriate.
- Separate user identities and workload identities.
- Appropriate session/token lifetimes and revocation.
- Credential rotation and recovery controls.
- No shared administrator accounts.

### 20.2. Authorization and privilege

- Least privilege by action, resource, condition, and duration.
- Default deny and explicit permissions.
- Separate permissions to grant roles, use roles, and approve roles.
- Just-in-time elevation and privileged access management.
- Permission boundaries, organization guardrails, and separation of duties.
- Revalidate authorization where the action executes.

### 20.3. Workloads and hosts

- Run services under unprivileged identities.
- Harden OS/containers and drop capabilities.
- Isolate runners, build agents, and production workloads.
- Do not mount unnecessary secrets/tokens into workloads.
- Patch and remove unused privileged components.
- Egress restrictions and network segmentation.

### 20.4. Data and secrets

- Secret managers, KMS/HSM, and key separation.
- Separate read/decrypt/rotate/admin permissions.
- Never store credentials in source code, logs, or artifacts.
- Data classification and field-level authorization.
- Protect backups, snapshots, exports, and caches.

### 20.5. Pipelines and change management

- Protected branches, independent reviews, and signed artifacts.
- Production approvals separated from source authors.
- Infrastructure-as-code reviews and policy validation.
- Short-lived deployment identities.
- Audit role/policy/workflow changes.
- Controlled rollback and emergency change processes.

## 21. Detecting and monitoring privilege escalation

Not every privilege grant is an attack. Systems must capture sufficient context to distinguish legitimate administrative activity from anomalous privilege transitions.

### 21.1. Events to collect

- Group or role membership additions/removals.
- Changes to policies, permission boundaries, trust relationships, or federation.
- Role assumptions, impersonation, token exchange, and delegated access.
- Creation of service principals, access keys, certificates, or workload identities.
- Secret reads, key decryptions, or vault accesses.
- Workload creation/patching, role bindings, admission policies, or cluster config changes.
- Changes to pipelines, runners, protected branches, or deployment environments.
- Sudo/local admin/service account changes.
- Changes to audits, logging, alerts, or security controls.
- Break-glass elevations and actions taken after elevation expires.

### 21.2. Anomaly signals

- Low-privilege principal modifying configurations consumed by a privileged identity.
- Role assumption from a new source, region, device, or workload.
- Privilege elevation immediately preceding data reads or large exports.
- A service account accessing tenants or accounts outside baseline.
- New credentials created and used immediately afterward.
- Trust policy, redirect URI, or federation config changes outside change windows.
- Pipeline triggered from an untrusted source possessing production permissions.
- Privileged account disabling auditing or altering alerts.
- A user adding themselves to a group or approving their own request.
- Break-glass privileges not revoked after the time limit.

### 21.3. Correlation

Combine identity audits, cloud control-plane logs, endpoint telemetry, Kubernetes audits, CI/CD events, secret access logs, network flows, and application audits. Use request ID, actor, subject, workload, resource, policy version, and timestamp to link steps.

Do not alert only on isolated events. For instance, reading a secret might be legitimate; however, if immediately afterward the workload assumes a new role, modifies an IAM policy, and disables logging, the sequence may indicate an escalation path requiring investigation.

## 22. Safe attack path verification

Privilege escalation testing must have a clear scope, identities, and environment. The goal is to prove or disprove an edge without making unintended privilege changes.

Methods:

- Use test tenants, test accounts, test roles, and synthetic data.
- Read policies and effective permissions using audit/read-only tools first.
- Use policy simulators or authorization test harnesses where supported.
- Verify denied requests and corresponding audit events.
- Use canary secrets or test resources to check boundaries.
- Test pipelines on test branches/environments.
- Use dedicated test containers/nodes for runtime isolation checks.
- Document preconditions and evidence; do not perform real privilege grants in production.

Do not attempt kernel exploits, extract real credentials, compromise nodes, modify production IAM, or disable audits without explicit testing authorization. If an edge can only be verified by high-impact actions, document configuration evidence and propose a controlled test environment.

## 23. Practical example: from developer to production administrator

An organization runs a production deployment pipeline. Developers can edit workflows in the repository. The pipeline runs with a deployment service account. That service account can assume a cloud deployment role, which has permission to update certain policies in the production account.

### 23.1. Initial path

1. Developer has permission to edit workflows.
2. Workflow executes in a runner with access to deployment identity credentials.
3. Pipeline uses the service account to assume a cloud role.
4. Cloud role has permission to modify policies in production.
5. Modified policies can grant further permissions to other principals or weaken guardrails.

The risk lies in the relationship between workflow edit rights and the deployment identity. A developer does not need direct cloud permissions to effect a change executed with the pipeline's privileges.

### 23.2. Condition analysis

| Step | Condition to verify | Evidence |
|---|---|---|
| Edit workflow | Can the developer merge/bypass protection? | Repository permissions and branch rules |
| Runner receives code | Does the workflow run with production secrets from untrusted sources? | CI trigger/secret policy |
| Use deployment identity | Can the runner obtain service account tokens/credentials? | Workload identity binding |
| Assume cloud role | Does the trust policy constrain repo, branch, environment, and audience? | IAM trust policy |
| Edit production policy | Does the role have relevant actions/resources? | Effective permissions and policy simulator |

### 23.3. Severing the escalation path

- Protected branches and independent reviews for workflows.
- Pull requests from forks cannot access production secrets.
- Ephemeral runners and dedicated runners for untrusted code.
- Workload identities trust only the exact repository, branch, environment, and audience.
- Deployment role can update only specific resources; it cannot grant additional roles.
- Production environment requires independent approval.
- Policy changes are audited and alerted.
- Artifact signatures/provenance are verified prior to deployment.

After fixing, re-verify each edge. Do not merely check that the developer lost workflow edit rights; verify runners, identity bindings, trust policies, and actual permissions of the deployment role.

## 24. Privilege escalation path inventory

Each path requires a record detailed enough for others to review and verify:

| Field | Content |
|---|---|
| Path ID | Unique identifier |
| Starting point | Principal/workload and initial permissions |
| Target | Privileged identity, resource, or action |
| Node sequence | Intermediate principals/resources |
| Edge sequence | Actions or relationships between nodes |
| Preconditions | Conditions required for each edge |
| Trust boundaries | Administrative domains crossed |
| Effective permissions | Actual permissions, including inherited/transitive |
| Evidence | Policies, configs, logs, tests, and collection timestamps |
| Confidence | Confirmed, strongly indicated, potential, or blocked |
| Likelihood/impact | Evaluation using an agreed-upon scale |
| Blast radius | Potentially affected tenants, accounts, services, and data |
| Existing controls | Controls severing or restricting the path |
| Gaps | Uncontrolled conditions |
| Remediation | Changes needed |
| Owner/due date | Accountable person and deadline |
| Validation | How to prove the path is severed |
| Review date | Re-review date and update triggers |

Do not store real credentials in the inventory. Use principal IDs, secret references, policy references, or appropriate hashes to point to evidence without copying secrets.

## 25. Privilege escalation path review process

1. **Lock scope:** applications, tenants, cloud accounts, hosts, clusters, directories, and environments.
2. **Choose targets:** define critical privileges and assets needing protection.
3. **Build identity inventory:** users, groups, service accounts, roles, workloads, and delegated identities.
4. **Collect effective permissions:** direct, inherited, transitive permissions, and trust relationships.
5. **Define starting points:** initial access level and conditions an attacker can obtain.
6. **Build the graph:** nodes, edges, preconditions, trust boundaries, and targets.
7. **Verify edges:** policies, configurations, network reachability, workflows, and runtime evidence.
8. **Search for alternative paths:** credential paths, CI/CD, recovery, background jobs, support, and admin interfaces.
9. **Assess risk:** likelihood, impact, blast radius, detection, and confidence.
10. **Find cut points:** least privilege, separation of duties, isolation, approvals, policy guardrails, or monitoring.
11. **Prioritize remediation:** address edges that open multiple paths or lead to critical targets.
12. **Retest:** use test identities and test resources to verify permissions are restricted.
13. **Update inventory:** record evidence, owner, residual risk, and review date.

Re-review when roles/groups, cloud accounts, pipelines, service accounts, trust policies, container base images, secret stores, federation, or control planes change.

## 26. Testing checklist

| Test case | Expected result |
|---|---|
| Standard user sends out-of-contract role/tenant/owner fields | Rejected without state change |
| User accesses another user's object | Blocked by object/tenant authorization |
| Developer modifies production deployment workflow | Independent review and approval required |
| Pull request from fork runs pipeline | Does not receive production secrets or deploy identity |
| Workload assumes another role | Allowed only with approved trust, audience, and scope |
| Role attempts to grant itself more permissions | Prevented by permission boundary/guardrail |
| Service account reads another service's secret | Denied without approved dependency |
| Pod selects a privileged service account | Blocked by admission/RBAC policy |
| Pod does not need a token | Service account token is not mounted |
| Container requests unapproved privileged/hostPath | Blocked by policy |
| User adds self to a privileged group | Denied or requires independent approval |
| Support accesses a tenant outside assignment | Denied and audited |
| Background job executes on behalf of a user | Worker verifies actor, tenant, and policy before running |
| Break-glass elevation expires | Privileges revoked and audited |
| Principal reads secret then assumes new role | Sequence correlated/alerted |
| Role/policy modified outside change window | Alert and complete evidence |
| Attacker path severed by new control | Test confirms edge is no longer usable |
| Control plane logging disabled | Independent alert and escalation |

Record starting identity, target, nodes/edges, preconditions, test environment, policy version, result, and timestamp. Do not perform real privilege grants, retrieve real secrets, or alter production policies just to complete a checklist.

## 27. Common mistakes

- **Checking only direct roles:** missing group nesting, inherited permissions, and delegated trust.
- **Checking only one policy:** effective permissions may result from multiple policies and resource bindings.
- **Treating internal networks as trusted:** reachability does not imply authorization.
- **Evaluating vulnerabilities in isolation:** missing chains from low privilege to privileged targets.
- **Confusing horizontal and vertical escalation:** failing to accurately describe crossed privileges and scopes.
- **Assuming a developer without a cloud role is safe:** developers may control pipelines running with stronger identities.
- **Sharing service accounts:** increases blast radius and loses attribution.
- **Failing to preserve the original actor:** workers or gateways can become confused deputies.
- **Treating admin as a single role:** data, identity, cloud, and deployment administration have distinct scopes.
- **Relying solely on permission names:** verify actions/resources/conditions and effective permissions.
- **Failing to assess permission-creation capabilities:** rights to edit policies or trust can expand the entire graph.
- **Skipping recovery and break-glass reviews:** attackers can bypass the primary authentication flow.
- **Neglecting logging and detection:** escalation paths may leave insufficient traces.
- **Closing a path after fixing one edge:** other paths to the same target may still exist.
- **Not updating graphs after changes:** inventories rapidly go stale.

## 28. Self-check

1. How does a privilege escalation path differ from a single vulnerability?
2. How do vertical and horizontal privilege escalation differ?
3. Which nodes, edges, and preconditions does an attack path require?
4. How can direct, inherited, and transitive permissions combine into effective permissions?
5. Why can a developer create a path to production administrator even without a cloud role?
6. Which IAM, service account, and trust policy permissions can open an escalation path?
7. How should Kubernetes RBAC, service account tokens, and privileged containers be reviewed?
8. Why can a background worker become a confused deputy?
9. How do you identify a cut point that eliminates multiple paths?
10. When is a path considered confirmed, potential, or blocked?
11. How do you evaluate blast radius and confidence?
12. What evidence should be saved to verify a path is severed after remediation?

Once you can answer these questions, you can define starting points and privileged targets, build an effective permission graph, locate transitions across identities/workloads/policies, evaluate blast radius, and select controls to cut the path. A strong privilege escalation review must explain who can move from which permissions to which permissions, based on what conditions and evidence, and how to verify that the path is blocked.
