# Evaluating Access Permissions, Team Isolation, and Identity System Integration

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, an orchestration platform does not just run containers and self-heal workloads. The platform must also accurately determine who can sign in, what actions they are allowed to perform, which teams manage which resources, and what identities workloads use when calling APIs or external services.

When choosing a Kubernetes platform, evaluate identity integration, authorization, tenant isolation, account lifecycle management, auditing, and multi-cluster operations together. A platform with rich RBAC features that cannot synchronize groups from an Identity Provider (IdP), revoke access promptly, or establish boundaries between teams can still introduce operational risk.

## 1. Three Security Questions to Answer

An access model must answer three questions:

1. **Authentication — Who is accessing?** Verify the identity of a user, workload, or automated system.
2. **Authorization — What can that identity do?** Check permissions to read, create, update, delete, or act on resources.
3. **Admission — Does the request comply with policies?** Inspect or mutate objects before the API server persists them—for example, blocking privileged Pods or requiring metadata.

These three layers serve distinct purposes. Successful login does not imply permission to deploy; permission to create a Deployment does not imply the manifest may use `hostPath`; and a Pod accepted by admission is not necessarily allowed to reach every network service.

## 2. Authentication and Authorization Flow in Kubernetes

When a user sends a request to the Kubernetes API:

1. The client connects to the API endpoint and presents credentials.
2. The API server authenticates the credentials to determine username, UID, and groups.
3. Authorization checks whether the identity is permitted for the verb, API group, resource, namespace, and resource name.
4. If the request creates or updates an object, admission controllers/webhooks check policies.
5. The API server executes the operation and persists state to storage if valid.
6. Audit policy may record the request and outcome according to configuration.

~~~~mermaid
flowchart TD
    A[User or workload] --> B[Credential]
    B --> C[Authentication]
    C -->|Valid identity| D[Authorization: RBAC]
    C -->|Invalid| X[Deny]
    D -->|Not permitted| X
    D -->|Permitted| E[Admission policy]
    E -->|Policy violation| X
    E -->|Valid| F[API server persists object]
    F --> G[Audit and controller reconciliation]
~~~~

Authentication produces an identity; RBAC decides permissions; admission evaluates object content. Do not use one layer as a substitute for another.

## 3. Identity Types to Manage

A cluster typically has at least three identity groups:

| Identity | Examples | Appropriate management approach |
|---|---|---|
| Human identity | Developers, SREs, security operators | Centralized IdP, MFA, organizational groups, and short-lived permissions |
| Workload identity | Pods, controllers, operators | Kubernetes ServiceAccounts and short-lived tokens |
| Machine/integration identity | CI/CD runners, automation, monitoring systems | OIDC federation, ServiceAccounts, or dedicated credentials with rotation |

Do not use personal accounts for workloads or share a single admin kubeconfig across a team. Human identities should tie to HR and joiner/mover/leaver processes; workload identities should tie to services with least privilege; machine identities need an owner, bounded scope, and a rotation schedule.

## 4. Kubernetes Does Not Manage User Accounts Directly

The Kubernetes API does not have standard User or Group objects to create user accounts the way you create Pods or Namespaces. The API server receives usernames and groups from configured authenticators, and RBAC uses those values in RoleBindings or ClusterRoleBindings.

Common RBAC subjects:

- User: a human user identity provided by an authenticator.
- Group: a group provided by an IdP or authenticator.
- ServiceAccount: an identity for workloads within a namespace.

Therefore, user rosters, MFA, account locking, and group memberships should be managed in an IdP or central IAM system. Do not generate individual kubeconfigs and distribute them long-term as your primary account provisioning process.

## 5. Protocols and Mechanisms for Identity Integration

| Mechanism | Purpose | Points to evaluate |
|---|---|---|
| OpenID Connect (OIDC) | Passes identity and claims from IdP to API server | Issuer, audience, username/group claims, token expiry, and JWKS rotation |
| SAML 2.0 | Enterprise SSO, typically via a portal or identity broker | Kubernetes API server does not natively consume SAML as a default authenticator; typically needs a broker translating to OIDC or a webhook |
| LDAP/Active Directory | Organizational directory and source of groups | Typically integrated via IdP, broker, or authentication webhook/proxy |
| X.509 client certificate | Client certificates for authentication | Distribution, revocation, rotation, and subject/group mapping |
| Authentication webhook | Calls external service to verify credentials | Availability, timeouts, caching, connection security, and failure behavior |
| Cloud IAM integration | Uses cloud provider IAM identities to access cluster | Group mapping, token flow, auditing, and cross-platform portability |

OIDC is often a strong fit for human access because many enterprise IdPs support it natively. If an organization uses SAML or LDAP, an identity broker/SSO gateway can translate identities into OIDC or integrate via a controlled webhook. Verify exact support in the chosen Kubernetes distribution or managed service.

## 6. OIDC Integration for Users

With OIDC, the IdP issues an ID token containing issuer, audience, subject, and claims. Clients commonly use an exec credential plugin to perform login and fetch tokens; kubeconfig invokes that plugin when credentials are needed.

The API server is configured to trust the issuer, verify the audience, and read username/group claims. Common flags on self-managed clusters may include:

~~~~text
--oidc-issuer-url=https://id.example.com/
--oidc-client-id=kubernetes-prod
--oidc-username-claim=preferred_username
--oidc-groups-claim=groups
~~~~

This is a conceptual example, not a complete deployment command. Issuer name, client ID, claims, CA, and prefixes must match the IdP setup and API server installation. Managed Kubernetes services may provide their own IAM flow and disallow modifying API server flags directly.

Points to check:

- Issuer URL uses HTTPS and matches the `iss` claim in tokens.
- Token audience matches the client ID trusted by the API server.
- Username claim is stable, unique, and does not rely on mutable display names.
- Group claim contains the exact groups permitted to map into RBAC.
- Tokens are short-lived and clients can refresh per IdP policy.
- JWKS/key rotation works and the API server can fetch new public keys.
- System clocks are synchronized to avoid tokens appearing not-yet-valid or expired.

Do not use mutable emails or display names as unique identifiers if the organization has an immutable subject/employee ID. Do not commit ID tokens, refresh tokens, or client secrets into Git.

## 7. SAML and LDAP Often Require an Intermediary Layer

Many organizations use SAML for SSO and LDAP/Active Directory as directories. The Kubernetes API server does not natively process all SAML/LDAP flows like a typical web SSO application.

A common pattern:

1. User signs in through the enterprise IdP using SAML/OIDC.
2. An identity broker or portal verifies the session and MFA.
3. The broker issues an OIDC token suitable for Kubernetes or provides a credential plugin.
4. The API server verifies the token and maps username/group claims.
5. RBAC enforces permissions by group.

Another pattern uses an authentication proxy/webhook. When choosing, check whether the broker supports logout, token expiry, group claims, key rotation, high availability, and auditing. The proxy must not become a single point of failure or hold unrestricted impersonation privileges without controls.

## 8. Group Claims and IdP Group Conventions

Manage permissions by group rather than binding individuals directly. Example:

| IdP Group | Recommended scope | Permissions |
|---|---|---|
| platform-viewers | Cluster or multiple namespaces | View status across approved scope |
| team-payments-developers | payments-dev | View logs and deploy dev workloads |
| team-payments-prod-readonly | payments-prod | Observe production workloads |
| team-payments-oncall | payments-prod | Bounded incident-response permissions |
| platform-operators | Cluster | Operate nodes and platform components per role |
| security-auditors | Cluster | Read permitted audit logs and security configurations |
| breakglass-admins | Cluster | Emergency permissions, controlled activation |

Group names are illustrative. Real conventions should be stable, have owners, and avoid ambiguity between developers, operators, and administrators.

The API server only sees groups included in the token or supplied by the authenticator. If a token omits group claims, groups get truncated by token size limits, or group names differ in casing, RoleBindings may fail to match. Inspect the actual identity seen by the API server before troubleshooting RBAC.

## 9. RBAC: Roles and RoleBindings

RBAC is Kubernetes's built-in authorization mechanism. A rule defines:

- `apiGroups`: API groups containing the resources.
- `resources`: resource types, such as `pods` or `deployments`.
- `verbs`: actions, such as `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`.
- `resourceNames`: restricts to specific object names in certain cases.

A Role is scoped to a single namespace. A RoleBinding binds a Role or ClusterRole to Users, Groups, or ServiceAccounts within the RoleBinding's namespace.

Example Role allowing an observer group to view Deployments, Pods, Services, and logs in namespace `payments-dev`:

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-observer
  namespace: payments-dev
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "services", "events", "pods/log"]
    verbs: ["get", "list", "watch"]
~~~~

Bind the Role to an IdP-provided group:

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-dev-observers
  namespace: payments-dev
subjects:
  - kind: Group
    name: team-payments-developers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: workload-observer
  apiGroup: rbac.authorization.k8s.io
~~~~

When employees are added to or removed from an IdP group, corresponding RBAC permissions change based on new tokens and refresh/expiry mechanisms. Verify actual revocation latency; do not assume all active tokens invalidate immediately upon group membership changes.

## 10. ClusterRole and Permission Scope

A ClusterRole can describe permissions for cluster-scoped resources or reusable permissions across namespaces. How it is bound determines scope:

| Binding | Granted subject | Scope |
|---|---|---|
| RoleBinding referencing a Role | User, Group, or ServiceAccount | One namespace |
| RoleBinding referencing a ClusterRole | User, Group, or ServiceAccount | The namespace containing the RoleBinding |
| ClusterRoleBinding referencing a ClusterRole | User, Group, or ServiceAccount | Cluster-wide |

A read-only ClusterRole for Pods can still be bound via RoleBindings inside individual namespaces to reuse rules without granting cluster-wide access.

Do not use ClusterRoleBindings for developer groups merely for convenience. Permissions to view Nodes, Namespaces, PersistentVolumes, or cluster-scoped resources must be granted deliberately.

## 11. RBAC Is Additive and Has No Deny Rules

Kubernetes RBAC accumulates permissions granted across all RoleBindings and ClusterRoleBindings. RBAC has no deny rule allowing one Role to negate permissions granted by another Role.

Consequently:

- A user belonging to multiple groups receives the union of permissions across those groups.
- Removing one RoleBinding does not revoke access if another binding still grants the same permission.
- An overly broad admin group can undermine least privilege.
- You must inspect direct user bindings, group bindings, and ServiceAccount bindings together.

Do not look at a single Role and conclude what permissions a user holds. Evaluate the identity's complete set of bindings and group memberships.

## 12. RBAC Permissions That Create Escalation Risk

Certain permissions require careful review:

- Creating Pods, Deployments, Jobs, or workloads: can allow running containers with a ServiceAccount or mounting Secrets within the namespace.
- `get`/`list` Secrets: can expose credentials and certificates.
- Creating/updating ServiceAccounts or creating tokens: can forge or obtain tokens for other workload identities.
- Creating/updating RoleBindings: can bind higher privileges to oneself if corresponding permissions exist.
- `escalate`: can create/update roles with permissions exceeding current privileges.
- `bind`: can bind Roles/ClusterRoles the caller does not already hold.
- `impersonate`: can act as another user, group, or ServiceAccount.
- Updating Nodes or CertificateSigningRequests: can affect trust and node identity.

Specifically, someone permitted to create Pods in a namespace can indirectly read Secrets that a Pod is allowed to mount, even without direct `get` permission on Secrets. Therefore, RBAC must examine workload-creation and ServiceAccount permissions, not just direct API object reads.

## 13. Separating Viewer, Deployer, and Admin Permissions

A practical permission model can separate:

| Role | Responsibilities | Typical permission scope |
|---|---|---|
| Viewer | View status, events, and logs | `get`/`list`/`watch` on permitted resources |
| Developer | Deploy apps in dev namespaces | Modify assigned workloads and configs |
| Release operator | Perform production releases/rollbacks | Update workloads per release process |
| On-call | Handle incidents | Scale, rollback, view logs, and bounded actions |
| Namespace owner | Manage resources and members within a namespace | Controlled namespace administration |
| Platform operator | Manage nodes, networking, storage, and policies | Functional cluster-scoped permissions |
| Security auditor | Inspect configs and audits | Required read access, no workload edits |
| Break-glass administrator | Recover when routine permissions are insufficient | Time-bound elevated access with auditing |

Do not grant admin permissions to everyone on a team by default. Use separate groups for production and dev; elevated access requires approval, time bounds, and audit trails.

## 14. Namespaces Are an Isolation Layer, Not an Absolute Boundary

Namespaces organize objects in the Kubernetes API and support RoleBinding, ResourceQuota, LimitRange, NetworkPolicy, and Pod Security Admission. However, Pods in two different namespaces may still run on the same node and share a kernel.

Choose isolation levels according to workload type:

| Level | Implementation | Suitable for |
|---|---|---|
| Logical isolation | Namespaces, RBAC, quotas, labels | Internal teams with comparable trust levels |
| Policy/network isolation | Namespaces combined with PSA, NetworkPolicy, admission policies, and Secret boundaries | Teams needing communication and configuration limits |
| Node isolation | Dedicated node pools, taints/tolerations, affinity, and node hardening | Workloads with differing resource or trust needs |
| Runtime isolation | Sandboxed runtimes like gVisor/Kata if platform-supported | Workloads running less-trusted code |
| Cluster isolation | Dedicated clusters or control planes | Tenants with strict compliance, data, or blast-radius separation needs |

Do not provision separate clusters for every team if cost and operations do not justify it; equally, do not treat namespaces as sufficient for untrusted tenants. Assess against threat models, data, compliance, compromise blast radius, and operational capacity.

## 15. Network Isolation Between Teams

NetworkPolicy restricts ingress/egress between Pods and Namespaces when supported by the CNI. A common pattern applies default-deny to sensitive namespaces, then explicitly opens required flows:

~~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: payments-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~~

Next, create allow policies for gateways, DNS, databases, and dependent services. NetworkPolicy does not replace authentication, authorization, or TLS; it only restricts network paths. Verify CNI policy enforcement, especially across multiple clusters or overlay networks.

## 16. Pod and Node Isolation

To reduce the risk of one workload impacting a node or another tenant:

- Apply Pod Security Admission at an appropriate level, generally targeting `Restricted` for standard applications.
- Run containers as non-root, drop capabilities, and apply suitable seccomp profiles.
- Block `privileged`, broad `hostPath`, `hostNetwork`, and `hostPID` unless an approved exception exists.
- Use dedicated node pools for sensitive workloads; control who can modify node labels and tolerations.
- Use sandbox `RuntimeClass` when untrusted workloads need an extra isolation layer.
- Restrict privileged DaemonSets and access to container runtime sockets.

Taints/tolerations only control scheduling; anyone allowed to edit Pod specs can add a toleration unless admission blocks it. Thus, protect Pod specs, node labels, and policies together.

## 17. Secret and Data Isolation

Secrets in a namespace are not encrypted across all cluster configurations by default and do not automatically stop anyone with Pod-creation rights from reading Secrets. Combine:

- RBAC restricting `get`/`list`/`watch` on Secrets.
- Admission policies restricting ServiceAccounts and Secret references if needed.
- Mounting the right Secret into the right container only.
- Encryption at rest and key management.
- External Secret Managers where appropriate.
- NetworkPolicies restricting paths to sensitive databases and services.
- Auditing Secret reads and RoleBinding changes.

If multiple teams share a database, issue per-service credentials with least-privilege database roles. Avoid sharing a single Secret across namespaces because per-team revocation becomes difficult.

## 18. Workload Identity with ServiceAccounts

A ServiceAccount is a workload's identity when calling the Kubernetes API. Each application should use a dedicated ServiceAccount rather than sharing the permissions of the `default` ServiceAccount.

Example creating a ServiceAccount and disabling automatic token mounting when the workload does not need the Kubernetes API:

~~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-api
  namespace: payments-prod
automountServiceAccountToken: false
~~~~

If a workload must call the Kubernetes API, create a Role/RoleBinding granting only necessary permissions and mount tokens as needed. Kubernetes supports projected, time-bound ServiceAccount tokens; tokens should specify appropriate audiences and use modern issuance rather than unnecessary long-lived tokens.

## 19. Workload Identity to Cloud Services

Applications inside Pods may need access to object storage, secret managers, queues, or cloud databases. The secure approach is workload identity federation when supported by the cloud provider and cluster:

1. The Pod runs under a dedicated ServiceAccount.
2. Kubernetes issues a projected token with a defined issuer and audience.
3. Cloud IAM trusts the configured issuer and subject/claims.
4. The workload exchanges the token for short-lived credentials for the right cloud role.
5. Cloud role permissions allow only required operations.

Managed platforms may offer native integrations—for example, mapping a ServiceAccount to an IAM role or workload identity pool. Evaluate trust configuration, token audiences, rotation, auditing, and provider dependency.

Do not embed long-lived access keys into images, ConfigMaps, or environment variables when federation is possible. If static credentials are unavoidable, assign an owner, store them in a secret manager, rotate them, bound permissions, and maintain a revocation procedure.

## 20. Identity Lifecycle: Joiner, Mover, Leaver

IdP integration only delivers value when permissions track staffing changes:

| Event | Identity action | Kubernetes action |
|---|---|---|
| Joiner | Create account, enforce MFA, assign role groups | Groups map to corresponding RoleBindings |
| Mover | Change team, environment, or responsibilities | Remove old groups, add new groups, review leftover access |
| Leaver | Disable account, revoke sessions and credentials | Remove memberships, revoke temporary access, handle tokens/certs per policy |
| Contractor expiration | Automatic contract expiry | Revoke groups and access on end date |
| Break-glass | Activate emergency permissions with approval | Grant temporary access, log audit trail, and auto-expire |

Do not rely on cluster admins manually editing individual RoleBindings when staff changes occur. Use central groups and sync processes; periodically detect bindings referencing non-existent users/groups.

## 21. Permission Revocation Latency and Token Expiry

Removing group membership does not necessarily invalidate already-issued tokens immediately. Actual latency depends on:

- ID token/access token lifetime.
- How clients refresh tokens.
- How the API server checks token signatures and expiration.
- Caching in authenticators or webhooks.
- IdP session revocation and whether clients can keep using existing credentials.

For sensitive permissions, select appropriate token lifetimes, enforce account disabling and session revocation at the IdP, revoke certificates if using X.509, and audit activity after the leaver timestamp. Test the elapsed time from disabling a user until the API rejects their final request.

## 22. MFA, Conditional Access, and Session Protection

MFA and conditional access are typically enforced at the IdP, not in RBAC. The platform should integrate with IdP policies to enforce:

- MFA for production cluster access and administrative roles.
- Device or network posture per organizational policy.
- Step-up authentication when activating break-glass access.
- Session lifetime and refresh policies.
- Risk-based access and anomaly sign-in alerts.
- Session revocation workflows when accounts are locked.

Do not treat MFA as a replacement for least-privilege RBAC. Strongly authenticated users must still hold only permissions appropriate to their roles.

## 23. Auditing and Action Traceability

Audit logs record who sent a request, to which API, with which verb, on which resource, and what the result was, per the audit policy. Capture:

- Username, UID, groups, and source IP.
- Verb, API group, resource, namespace, and object name.
- Timestamp and response status.
- User agent or client details if recorded.
- Request/response bodies at levels consistent with data policy.
- Correlation with IdP sign-in logs and ticketing/change systems.

Do not log full request/response bodies indiscriminately if they may contain Secrets or personal data. Choose appropriate audit levels, protect logs from tampering/deletion, synchronize clocks, and retain logs per compliance requirements.

Audits should answer: who created a RoleBinding, who altered a Pod Security label, who read a Secret, who created a Pod with a privileged ServiceAccount, and who performed break-glass actions.

## 24. Break-Glass Access

Break-glass provides emergency access when routine permissions are insufficient to restore a service. Design it beforehand:

- Dedicated identities protected by strong MFA.
- Credentials stored in a vault or emergency access mechanism.
- Approval tied to incident severity and authorized approvers.
- Short duration with automatic expiration or revocation.
- Complete auditing and alerts upon activation.
- Runbooks specifying permitted actions and rollback procedures.
- Post-incident review and credential rotation if needed.

Do not use shared admin accounts for daily operations. Do not keep a break-glass group permanently bound to `cluster-admin` without activation controls.

## 25. Identity Integration in Multi-Cluster Environments

When operating multiple dev, staging, production, or regional clusters, adopt a consistent model:

- Use a unified IdP or consistent trust federation.
- Standardize group names and role mappings.
- Use GitOps or policy controllers to distribute RBAC baselines.
- Restrict `cluster-admin` per cluster and role.
- Ship audit logs to a centralized system.
- Separate production permissions from dev/test.
- Track orphaned groups and RoleBindings lacking owners.

Central identity does not mean every cluster grants identical permissions. The same group may be bound read-only on production clusters while receiving broader deployment rights in dev. Mappings must be explicit and reviewed.

## 26. Comparing Platform Types During Selection

| Criterion | Self-managed Kubernetes | Managed Kubernetes | Enterprise Kubernetes platform |
|---|---|---|---|
| IdP integration | Self-configure OIDC/webhooks/certificates | Usually includes provider IAM integration | May include portals, brokers, and directory integrations |
| RBAC | Full design control, must self-operate | Kubernetes RBAC plus provider IAM layer | May add project/tenant roles at the management layer |
| User/group lifecycle | Self-built workflows and syncing | Depends on IAM and cluster service | May support centralized access workflows |
| Multi-tenancy | Assemble namespaces, policies, and node isolation manually | May offer baselines, verify scope | May provide project/tenant abstractions |
| Workload identity | Self-configure federation and tokens | Usually includes convenient cloud IAM integration | Depends on platform and cloud integration |
| Auditing | Self-configure, store, and protect | Can integrate audits with cloud logging | May provide centralized multi-cluster auditing |
| Control-plane operations | Organization owns responsibility | Provider operates control-plane parts | Depends on product model and support contract |
| Customization | Very flexible | Limited by service | Typically includes proprietary guardrails and abstractions |
| Cost/lock-in | Higher staffing cost, low managed-service dependency | Service fees and cloud provider dependency | Platform fees, licensing, and ecosystem dependency |

There is no single best platform type for every organization. Managed Kubernetes reduces control-plane operations, yet does not solve RBAC, network isolation, or application permissions on its own. Enterprise platforms can simplify multi-cluster governance, yet require checking Kubernetes API compatibility, policy portability, and costs.

## 27. Platform Evaluation Criteria Set

Score each criterion by fulfillment level—for example, 0 for unsupported, 1 for heavy custom build required, 2 for partial support, and 3 for fully met with evidence:

| Category | Evaluation question | Required evidence |
|---|---|---|
| Identity integration | Supports current IdP via OIDC, broker, webhook, or IAM? | Login demo and claim mapping |
| Group lifecycle | Do group changes update permissions promptly? | Joiner/mover/leaver test |
| MFA/sessions | Can it leverage IdP MFA, conditional access, and token expiry? | IdP policies and session tests |
| RBAC granularity | Clear namespace and cluster-scoped permissions? | Role/RoleBinding and `auth can-i` |
| Privilege escalation | Detects risky Pod-create, bind, escalate, impersonate, and Secret-read permissions? | Permission review and policy test |
| Tenant isolation | Supports NetworkPolicy, PSA, quotas, node pools, and runtime boundaries? | Cross-namespace and workload-escape control tests |
| Workload identity | Short-lived ServiceAccount tokens and cloud federation? | Cloud access demo without static keys |
| Auditing | Audits user/group/action and exports centrally? | Sample logs and retention policy |
| Availability | Which IdP/webhooks does the auth path depend on if control plane or network fails? | Failure tests and recovery design |
| Multi-cluster | Can distribute roles/policies consistently and separate production access? | Demo across at least two clusters |
| Portability | Do configs rely on vendor-specific APIs? | Manifest export and migration test |
| Operations | Who manages certificates, key rotation, IdP outages, and access reviews? | RACI, runbooks, and support model |

Do not score solely off feature checklists. Require evidence via demos, real configurations, and failure tests.

## 28. PoC Scenarios to Execute

A PoC should include at least the following scenarios:

1. User signs in via the current IdP and receives accurate username/groups.
2. A developer-group user can deploy only in the dev namespace.
3. A read-only user in production cannot modify Deployments or read Secrets.
4. A user is removed from a group and permissions are revoked within the target time.
5. Someone permitted to create Pods cannot use an unauthorized privileged ServiceAccount.
6. Team A cannot access Team B's private service when NetworkPolicy blocks it.
7. Admission rejects privileged Pods, non-compliant `hostPath`, and workloads missing metadata.
8. A workload uses a dedicated ServiceAccount to call cloud APIs via federation without static keys.
9. Audit logs identify who modified a RoleBinding and who read a Secret.
10. The IdP or authentication webhook loses connectivity; clearly determine how new requests are affected and how break-glass works.
11. A break-glass user activates access, actions are audited, and access expires.
12. The same group holds different permissions on dev and production clusters.

PoC results should record expected behavior, actual behavior, revocation latency, observed errors, and remediation actions.

## 29. Questions to Answer Before Selecting a Platform

- What is the current IdP, and which OIDC, SAML, LDAP, or federation options does it support?
- By what mechanism does the API server or managed service authenticate human identities?
- How are group claims synchronized, and are there limits on the number of groups in a token?
- Can developer, operator, auditor, and break-glass roles be separated?
- Are permissions granted by namespace, project, or cluster-wide?
- Who can create RoleBindings, ClusterRoleBindings, ServiceAccounts, and tokens?
- Are policies in place to block `privileged`, `hostPath`, host namespaces, and Secret access?
- Does the CNI enforce NetworkPolicy and support cross-cluster traffic controls?
- Does workload identity use short-lived tokens and cloud federation?
- Can audit logs be exported to a SIEM or centralized storage system?
- When the IdP, broker, or webhook fails, what is the impact on API access?
- Who operates key rotation, certificates, group sync, and access reviews?
- Can workloads and policies move to another platform without rewriting everything?

## 30. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Sharing a common admin kubeconfig | Cannot trace actors and hard to revoke | Individual human identities via IdP |
| Binding individual users directly | Hard to maintain during staff turnover | Bind stable groups |
| Treating successful login as sufficient | Users may lack or hold excess permissions | Test authentication and authorization separately |
| Granting `cluster-admin` to teams | One team can impact the whole cluster | Namespace-scoped Roles/RoleBindings |
| Treating namespaces as complete sandboxes | Misses kernel, node, and network risks | Combine PSA, NetworkPolicy, node/runtime isolation |
| Ignoring Pod-creation permissions | Can indirectly read Secrets or assume strong ServiceAccounts | Review workload creation and admission |
| Using long-lived tokens/certificates | Compromised credentials are hard to revoke | Short-lived tokens, federation, and rotation |
| Integrating SAML/LDAP improperly without a broker | Login flow hard to operate or unsupported by API server | Use an OIDC broker or controlled webhook |
| Lacking centralized audits | Hard to investigate changes and access | Enable audits, protect, and export logs |
| Keeping break-glass permanently active | Emergency access becomes everyday access | Approval, expiry, alerts, and reviews |
| Not testing IdP outages | Loss of access during incidents | Failure tests and recovery paths |

## 31. Selection and Implementation Checklist

**Identity**

- Have the IdP and integration protocol been confirmed?
- Are username and group claims stable, unique, and accurate?
- Do MFA, conditional access, token expiry, and key rotation work?
- Do joiner/mover/leaver processes automate updates with measured revocation time?
- Are human, workload, and machine identities separated?

**Authorization**

- Does RBAC separate permissions by role and namespace?
- Are ClusterRoleBindings restricted to cluster-wide needs?
- Are `create`, `secrets`, `serviceaccounts`, `bind`, `escalate`, and `impersonate` permissions reviewed?
- Are group memberships and all bindings reviewed periodically?
- Are production permissions separated from dev/test?

**Isolation**

- Do namespaces have appropriate quotas, PSA, and NetworkPolicies?
- Does the CNI enforce NetworkPolicy?
- Are node pools, runtime sandboxes, or dedicated clusters considered based on the threat model?
- Are Secrets, storage, and cloud IAM scoped per workload?
- Do admission policies block risky configurations?

**Operations**

- Do audit logs contain sufficient detail and protection?
- Are runbooks ready for IdP outages, certificate expiry, and break-glass?
- Are access reviews and credential revocations in place?
- Has a PoC tested both happy paths and failure paths?
- Is there evidence covering portability, support, and total cost?

## 32. Key Points to Remember

- Authentication verifies identity; authorization decides permissions; admission validates object policies.
- Kubernetes receives human users/groups from external authenticators; RBAC is not a user account management system.
- OIDC is typically the direct human identity integration path; SAML/LDAP usually require a suitable broker, proxy, or webhook.
- Roles/RoleBindings restrict permissions within a namespace; ClusterRoleBindings can grant cluster-wide access.
- RBAC is additive and has no deny rules; inspect all group memberships and bindings.
- Permissions to create Pods, read Secrets, create ServiceAccounts, `bind`, `escalate`, and `impersonate` must be reviewed as sensitive permissions.
- Namespaces support multi-tenancy but do not create a complete kernel boundary; add network, Pod, node, runtime, or cluster isolation per risk.
- Workload identity should use ServiceAccounts and short-lived tokens; federation reduces the need for static cloud credentials.
- MFA, lifecycle management, auditing, token expiry, and break-glass are operational requirements, not just login features.
- Platform selection must be validated with a PoC for group mapping, effective permissions, access revocation, tenant isolation, auditing, and failure behavior.

The right platform integrates organizational identity, grants properly scoped permissions, isolates workloads according to risk, and produces verifiable audit evidence. Base decisions on real access scenarios and the team's long-term operational capability.
