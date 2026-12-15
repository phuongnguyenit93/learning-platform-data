# Service accounts

A service account is a non-human identity used by an application, process, virtual machine, container, pipeline, or automated task to access APIs and resources. It may read data, write information, call other services, deploy software, or manage infrastructure. If granted overly broad permissions, shared across workloads, or left ownerless, a service account can become an attack path expanding access from one compromised workload into many other systems.

Service accounts typically outlive a user session and run continuously without direct human supervision. Their credentials may reside in secret managers, environment variables, deployment configs, pipelines, images, or provider platforms. Thus, governance goes beyond creating an account and setting a password; it requires identifying which workload the identity represents, who is accountable, what it may do, where it can be used from, how credentials are issued and revoked, and how anomalies are detected.

In identity attack surface design, a service account is an asset requiring inventory and governance as an independent principal. This lesson covers identifying, classifying, assigning ownership, designing least privilege, choosing workload identity, managing credentials, protecting trust relationships, monitoring, and testing service account access paths.

## 1. What is a service account?

A **service account** is an identity created for an application or automated component to authenticate to other systems. Naming and implementation vary by platform: service principal, managed identity, workload identity, machine user, robot account, application identity, or operating system service account.

A service account may represent:

- An API or microservice calling a database or downstream service.
- A worker consuming messages from a queue.
- A container or workload in Kubernetes.
- A virtual machine or function on a cloud platform.
- A CI/CD pipeline reading repositories and deploying artifacts.
- A scheduled job generating reports or syncing data.
- A backup, monitoring, or logging system.
- An integration with a SaaS vendor or partner API.

Distinguish these concepts:

| Concept | Meaning | Example |
|---|---|---|
| User account | Identity tied to a human person | Employee logging into admin portal |
| Service account | Non-human identity for an app or automated task | `order-worker` reading a message queue |
| Workload identity | Identity issued to a running workload | Pod or cloud function |
| Service principal / application identity | Application identity object within a platform | App issued tokens by an IdP |
| Credential | Evidence used to authenticate an identity | Certificate, token, secret, or key |
| Role / permission | Actions the identity is permitted to execute | Read bucket or write queue |

A service account is a principal; a credential is the means of proving that principal. One principal may use multiple credentials across environments or auth mechanisms. Conversely, sharing a single credential across multiple workloads blurs identity and complicates attribution, revocation, and blast-radius containment.

## 2. Why do service accounts belong to the identity attack surface?

Service accounts usually hold machine-to-machine access and operate automatically. Many run continuously without interactive MFA or human oversight per call. If credentials leak or trust policies are misconfigured, actors can use that identity to access data or control systems.

Common risks:

- Account has broader permissions than the workload requires.
- A single credential is shared across multiple apps or environments.
- Secrets are embedded in source code, images, pipelines, or logs.
- Ownerless accounts stay active after the application is retired.
- Trust policies permit unintended workloads or repositories to obtain tokens.
- Tokens carry unsuitable audiences, scopes, or lifetimes.
- Service account can create new credentials or grant itself extra permissions.
- A compromised workload uses its identity to reach downstream systems.
- Logs lack sufficient detail to separate legitimate workloads from hijacked behavior.

Even a low-privilege service account creates risk if shared across many workloads or positioned as a link in an access chain. Assessment must examine direct permissions, inherited permissions, trust relationships, and resources impacted by the workload.

## 3. Classifying service accounts

Classification helps match controls appropriately and avoids applying a one-size-fits-all model to every account.

| Category | Purpose | Example |
|---|---|---|
| Application identity | App calling APIs or other services | `billing-api` reading customer data |
| Workload identity | Identity bound to a running workload | Pod identity or cloud instance identity |
| Database account | App connecting to a database | `orders_readonly` |
| Batch / scheduled job | Periodic task | Nightly report aggregation job |
| CI/CD identity | Pipeline accessing repos, registries, or deployment targets | `release-deployer` |
| Infrastructure account | Agent or infrastructure management tool | Backup agent, monitoring collector |
| Integration account | Connecting to vendors or partner systems | API client posting payment status |
| Legacy machine user | Old machine account using passwords or static keys | Sync account on a legacy server |
| Emergency automation identity | Controlled recovery automation | Service restoration workflow |

Document which accounts are cloud-native identities, manually created users, accounts holding long-lived credentials, and environment-scoped accounts. Never use generic `service` or `system` labels to obscure actual ownership.

## 4. Inventorying service accounts

Start from workloads and data flows, then trace the identities they use. Inventorying only IAM can miss accounts living in databases, OSes, SaaS apps, or deployment tooling.

### 4.1. Discovery sources

Combine authoritative sources:

| Source | Details to collect |
|---|---|
| Cloud IAM | Users, service principals, roles, access keys, trust policies, and last used |
| Kubernetes | ServiceAccounts, RoleBindings, ClusterRoleBindings, projected tokens, and workloads |
| IdP | Application registrations, clients, federations, and credentials |
| Secret manager | Secrets tied to service accounts, owners, versions, and policies |
| CI/CD | Pipeline identities, deploy keys, runner credentials, and environment secrets |
| Database | Users, roles, grants, connection accounts, and status |
| Hosts | Local accounts, scheduled tasks, SSH keys, and background services |
| SaaS | API clients, integration users, OAuth grants, and tenant permissions |
| CMDB / service catalog | Applications, owners, environments, and dependencies |
| Runtime inventory | Processes, pods, functions, VMs, and active runtime identities |
| Audit logs | Account creation, permission grants, token issuance, and credential usage |

Reconcile configured inventories against runtime-observed identities. An IAM account lacking a matching workload may be orphaned. A workload accessing resources without appearing in the catalog may be using a default identity or unmanaged auth mechanism.

### 4.2. Inventory fields

Each service account needs a minimum metadata record:

| Field | Content |
|---|---|
| Account ID | Unique identifier of the principal |
| Name and type | Human-readable name and managing platform |
| Workload | Consuming application, job, or component |
| Business owner | Team accountable for business purpose |
| Technical owner | Team accountable technically |
| Custodian | Team managing credentials and permissions |
| Environment | Development, staging, production |
| Principal / issuer | Identifier and issuing system |
| Permissions | Roles, scopes, resources, and actions |
| Trust source | Workloads, namespaces, repos, accounts, or providers allowed to assume the identity |
| Credential method | Managed identity, federation, certificate, secret, or key |
| Secret reference | Pointer to credential store; never store actual secret value |
| Created / expiry | Creation date and expiration if applicable |
| Last used | Most recent usage if supported by source |
| Rotation / revocation | Replacement policy and revocation method |
| Dependencies | Accessible services, data, and resources |
| Status | Requested, active, suspended, revoked, or retired |
| Evidence | Verification source and review timestamp |

Never enter actual secrets, private keys, or tokens into the inventory. If usage data is unavailable, mark `unknown` or `not available`; do not assume an account is unused.

### 4.3. Detecting ownerless accounts

Flag an account for remediation if:

- No consuming workload can be identified.
- The owner left the organization or owning team no longer exists.
- No business justification or creation ticket exists.
- Credentials lack expiration or review schedules.
- Usage logs are missing or log sources are unclear.
- The account holds high privileges without approval.
- The account remains active after its workload was deleted.

Do not immediately delete an account solely because no activity appeared over a short span. Recovery tasks or periodic jobs may run infrequently. Before revoking, verify dependencies, owners, and rollback options.

## 5. Assigning ownership and accountability

Every service account must have an accountable team for its purpose and risk. A machine identity cannot answer for permission grants or continued maintenance.

Roles to define:

- **Business owner:** confirms business need, data sensitivity, and impact if the account stops.
- **Technical owner:** manages the workload and source code using the identity.
- **IAM owner:** manages principals, roles, trust policies, and provisioning workflows.
- **Credential custodian:** manages secrets, certificates, keys, rotation, and revocation.
- **Security owner:** defines controls, monitoring, and coordinates response.
- **Approver:** approves sensitive privileges or exceptions.

In smaller systems, one team may wear multiple hats, yet requester, approver, and operator roles should be separated for high-impact privileges. Link owners to a service catalog or inventory so personnel changes do not break accountability.

## 6. Designing least privilege

A service account should hold only the permissions needed for its specific task. Constrain privileges by resource, action, environment, time, and caller source.

### 6.1. Permission scoping

For each account, specify:

- Resource: bucket, database, queue, API, project, namespace, or tenant.
- Action: read, write, publish, consume, deploy, sign, administer.
- Scope: permitted dataset or API subset.
- Context: environment, workload, namespace, repository, or time window.
- Delegation: can the account grant privileges or issue other credentials?
- Network path: which connection sources are allowed if network controls apply?

Example matrix:

| Service account | Resource | Granted permissions | Unneeded permissions |
|---|---|---|---|
| `report-reader` | Data warehouse | Read designated reporting views | Alter schema, create users, drop tables |
| `order-worker` | Order queue | Consume and ack messages | Administer queues, read other queues |
| `invoice-uploader` | Invoice bucket | Write objects under designated prefix | List entire bucket, delete other objects |
| `release-deployer` | Production project | Deploy managed workloads | Administer organization, edit global IAM |
| `monitor-agent` | Metrics endpoint | Read required metrics | Read business databases or secrets |

Role names rarely reveal full permissions. Inspect actual policies, wildcards, inherited permissions, resource scopes, and privileges reachable via delegation.

### 6.2. Separating identities by workload and environment

Never share one service account across unrelated applications. Each workload needs its own identity to bound blast radius and support independent revocation.

Minimum separations:

- Development, staging, and production.
- Read workloads and write workloads.
- Build pipelines and deploy pipelines.
- Operational tasks and business tasks.
- Tenants or resource groups requiring isolation.
- Application accounts and platform admin accounts.

Sharing one principal means an incident in one consumer impacts all other consumers. When legacy platform limits force sharing, document the exception, owner, scope, monitoring controls, and split plan.

## 7. Prioritizing workload identity and federation

Workload identity lets platforms identify workloads from their runtime environment or linked identity. Federation lets workloads exchange identity proof with an IdP for short-lived tokens without storing long-term secrets.

Common methods:

| Method | How it works | Points to protect |
|---|---|---|
| Managed identity | Cloud provider assigns identity bound to resource | Identity assignment permissions and metadata endpoints |
| Workload identity federation | Workload proves identity to IdP to get tokens | Trust conditions, issuer, subject, and audience |
| Kubernetes projected token | Pod receives token with audience and TTL | ServiceAccount binding, namespace, and token projection |
| mTLS client certificate | Workload proves identity via certificate | Private key, CA trust, and rotation |
| Static client secret | App uses long-lived secret to authenticate | Vault, distribution, rotation, and revocation |
| Access key / API key | Static credential issued by platform or vendor | Scope, expiry, secret storage, and usage tracking |

Prefer managed identity or federation where supported by the platform because they reduce static credential storage. However, federation is not automatically safe: overly broad trust policies let unintended repositories, namespaces, or workloads mint tokens.

### 7.1. Checking trust policies

Trust policies should constrain:

- Trusted issuer.
- Intended token audience.
- Specific subject or workload identity.
- Repository, branch, workflow, or deployment environment for CI/CD.
- Cloud account, namespace, service account, or cluster.
- Token lifetime and issuance conditions.
- Privileges the principal receives after successful federation.

Avoid broad wildcards whenever specific subjects can be named. Re-evaluate trust relationships whenever switching repositories, namespaces, clusters, or providers.

## 8. Managing credentials and secrets

When workload identity or federation is unavailable, manage credentials as sensitive assets.

Principles:

- Store secrets in an approved secret manager or vault.
- Never commit secrets to repositories or config files.
- Never bake credentials into container images, packages, or artifacts.
- Never log tokens, passwords, or private keys.
- Restrict secret read permissions to the exact workload and environment.
- Use dedicated credentials per consumer.
- Enforce expirations and rotation policies.
- Audit secret reads, updates, exports, and revocations.
- Avoid passing secrets manually via chat, email, or tickets.
- Maintain procedures to revoke active sessions and issued tokens when needed.

Environment variables and mounted files are convenient, yet require protecting process access, debug dumps, crash reports, and observability tools. Prevent unrelated users or workloads from reading runtime configurations holding secrets.

### 8.1. Credential rotation

Rotation workflows must identify every consumer before swapping credentials:

1. Identify owner, consumers, targets, and dependencies.
2. Create a new credential with equivalent or narrower privileges.
3. Store the new credential in the vault or secure distribution mechanism.
4. Update workloads and verify connectivity.
5. Monitor authentication errors and residual usage of the old credential.
6. Revoke the old credential after cutover.
7. Check associated sessions, tokens, or caches.
8. Update inventory and completion evidence.

Do not leave both credentials active indefinitely during cutover. For certificates or signing keys, account for trust chains, overlap windows, rollback readiness, and consumer impact.

### 8.2. Compromised credentials

When a service account credential is suspected exposed:

- Identify principal, issuer, scope, consumers, and accessible resources.
- Revoke or disable the credential and related trust relationships.
- Terminate any sessions or tokens that could stay active.
- Inspect audit logs for anomalous usage.
- Locate workloads, images, pipelines, or repositories that might hold copies.
- Issue a replacement credential with minimal scope.
- Update all consumers and verify the old credential is no longer accepted.
- Audit any privilege or credential creation actions during the exposure window.
- Update inventory and fix the root cause of leakage.

Never simply remove a secret from config and consider the incident closed. Exposed credentials must be revoked at the issuer or target system.

## 9. Service accounts in Kubernetes

In Kubernetes, a ServiceAccount provides identity to a Pod. Pods can use ServiceAccount tokens to call the Kubernetes API or external services if configured for that purpose.

Points to check:

- Which ServiceAccount is assigned to each Pod?
- Are Pods running under the `default` ServiceAccount?
- Is automatic token mounting necessary?
- Which verbs, resources, and namespaces do Roles and ClusterRoles grant?
- Which RoleBindings or ClusterRoleBindings attach principals to privileges?
- Can a workload create Pods running under a different ServiceAccount?
- Does it hold permission to read Secrets or launch privileged workloads?
- Do tokens enforce suitable audiences and lifetimes?
- Are namespaces isolated by trust level?

Principles:

- Create dedicated ServiceAccounts for workloads needing privileges.
- Disable automatic token mounting when a workload does not call the Kubernetes API.
- Use namespace-scoped RoleBindings whenever sufficient; avoid broad ClusterRoleBindings.
- Grant only required verbs and resources.
- Use projected service account tokens with bounded lifetimes and audiences where supported.
- Never store long-lived tokens in images or repositories.
- Govern permissions to create Pods, modify ServiceAccounts, and bind roles.
- Monitor changes to RoleBindings, ClusterRoleBindings, and service account tokens.

Workload creation rights can create indirect privilege escalation paths. A principal lacking direct Secret read permissions might still launch a Pod bound to a high-privilege ServiceAccount; assess both workload control and identity assignment privileges.

## 10. Service accounts in the cloud

Cloud IAM provides service accounts or service principals for workloads calling control planes and data services. Understand the interplay of identities, roles, resource policies, and trust policies.

Review questions:

- Which workloads attach to the identity?
- Who can attach or impersonate that identity?
- Do roles contain wildcards or admin permissions?
- Does it hold permissions to create keys or mint tokens?
- Is cross-account trust or delegation enabled?
- Is the metadata service reachable from unintended workloads?
- Which privileges inherit from organizations, projects, or folders?
- Can logs trace actions back to the specific workload and principal?

Never grant owner, administrator, or equivalent roles merely to clear deployment errors. Separate deploy, runtime, monitoring, and data-access permissions. Whenever possible, use resource-scoped roles and short-lived tokens.

Where platforms support impersonation, govern who can impersonate which principal, under what conditions, and how actions are logged. Permission to impersonate a service account can be equivalent to holding all privileges of that principal.

## 11. Service accounts in CI/CD and supply chains

Pipelines often require access to repositories, package registries, artifact stores, and deployment environments. Pipeline identities can wield immense power if backed by long-lived tokens or shared roles.

Secure design:

- Separate identities for build, publish, and deploy.
- Prefer OIDC federation over static cloud keys.
- Constrain trust by repository, branch, workflow, and environment.
- Use isolated runners with restricted filesystem and network privileges.
- Separate pipeline-editing rights from release-approval rights.
- Grant production access only to protected workflows.
- Limit package registry and artifact store scopes.
- Never expose production secrets to pull requests from untrusted sources.
- Record principal, workflow, artifact, and deployment events.
- Revoke identities when repositories, runners, or projects are retired.

A pipeline might not read customer data directly yet still possess privileges to deploy workloads that can read that data. Evaluate attack paths across artifacts, images, deployment roles, and runtime identities.

## 12. Service accounts for databases, queues, and integrations

### 12.1. Database accounts

Separate read and write accounts where business logic permits. Never use DBA accounts for standard runtime connections. Restrict schemas, tables, views, stored procedures, and operations as needed. Use separate credentials per app and environment; monitor connections, new grants, and anomalous queries.

### 12.2. Message queues and event buses

Producers need only publish permissions on designated topics or queues; consumers need only consume and ack permissions. Never grant broker-wide admin privileges to a workload processing a single event stream.

Inspect dead-letter queues, replay, subscriptions, and consumer-creation rights. Messages may carry tenant data or business commands; consumers must validate source, schema, and resource impact authorization.

### 12.3. Third-party integrations

For API clients or integration accounts, record vendor, tenant, exchanged data, OAuth scopes, credential reference, owner, and mutual revocation procedures. Upon ending an integration, revoke API keys, OAuth grants, webhook secrets, and related service accounts.

## 13. Trust boundaries and attack paths

Service accounts routinely bridge trust zones. A compromised workload can leverage its identity to reach downstream resources. If the identity holds broad rights or can impersonate other identities, blast radius expands.

Path modeling:

- **Source:** workload, container, VM, pipeline, or repository.
- **Principal:** service account or workload identity.
- **Credential / trust:** token, certificate, key, or federation.
- **Permission:** role, scope, resource, and action.
- **Target:** API, database, cloud resource, or tenant.
- **End goal:** sensitive data, admin privileges, deployment capability, or minting new credentials.

Example:

~~~mermaid
flowchart LR
    SRC[Compromised repository or runner] --> CI[CI workload]
    CI -->|Federation trust| IDP[Identity provider]
    IDP -->|Short-lived token| SA[Deploy service account]
    SA -->|Deploy permission| CLOUD[Cloud control plane]
    CLOUD --> APP[Production workload]
    APP -->|Runtime identity| DB[(Customer database)]
    SA -->|Audit event| LOG[Central audit log]
    APP -->|Access event| LOG
~~~

This path illustrates why pipeline and runtime privileges must stay separated. If a deploy identity can edit IAM or read databases directly, a CI/CD compromise spreads beyond deployment goals.

### 13.1. Attack path patterns

- Secret leaks in repositories leading to API or cloud access.
- Pod-creation permissions enabling attachment of a privileged ServiceAccount.
- Impersonation rights allowing token retrieval for another principal.
- Overly broad federation trust policies issuing tokens to unintended workloads.
- Shared service accounts causing a compromise in one consumer to impact others.
- Secret-read permissions exposing secondary credentials and downstream access.
- Tampered pipelines releasing workloads running under high-privilege runtime identities.
- Permissions to alter audit policies or log sinks degrading forensic visibility.

Verify every edge using policies, configurations, logs, or approved tests. Never conclude an attack path is viable solely from role names or diagrams.

## 14. Detecting and monitoring service account activity

Logs must identify which principal acted, from which workload, on which resource, and under which permissions.

Events to record:

- Creation, modification, disablement, or deletion of service accounts.
- Creation, rotation, or revocation of keys and certificates.
- Assignment or modification of roles, policies, and trust relationships.
- Token issuance, impersonation, and federation.
- Secret reads or credential usage.
- API calls and sensitive data operations.
- Changes to ServiceAccounts, RoleBindings, and ClusterRoleBindings.
- Changes to pipelines, runners, or deployment identities.
- Identity usage from unusual sources, environments, or times.

Recommended log fields:

| Field | Purpose |
|---|---|
| Principal ID | Service account identity |
| Workload identity | Associated workload, namespace, repository, or VM |
| Issuer / audience | Token issuer and intended target |
| Source context | Verified IP, cluster, account, or runner |
| Action | API or business operation |
| Resource | Impacted resource |
| Permission context | Role, scope, or policy reference |
| Timestamp | Event time |
| Result | Success, failure, or denied |
| Correlation ID | Correlates requests and events |

Never write tokens, private keys, or secrets to logs. Store audit logs where monitored principals cannot alter or delete them. Separate identity admin permissions from logging system admin permissions.

### 14.1. Alert signals

- Service account authenticating from a previously unapproved environment.
- Tokens issued for unusual audiences or subjects.
- Account accessing new resources for the first time.
- Spikes in request volume, data reads, or write operations.
- Actions creating new keys, roles, or principals.
- Workloads exercising admin privileges outside their function.
- Old credentials still used post-rotation.
- Identity activity after its workload was deleted.
- Attempts to impersonate another service account.
- Out-of-process changes to trust policies or role bindings.

Alerts must map to owners and response playbooks. Verify anomalous activity before locking an account if locking could disrupt critical services; when clear compromise indicators exist, trigger approved containment workflows.

## 15. Service account lifecycle

Service accounts must be governed from request to retirement. Accounts should not linger merely because nobody remembered to delete them.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Approved --> Provisioned
    Provisioned --> Active
    Active --> Review
    Review --> Active
    Active --> Suspended
    Suspended --> Active
    Active --> Revoked
    Suspended --> Revoked
    Revoked --> Retired
    Retired --> [*]
~~~

### 15.1. Request and approval

A service account creation request must specify:

- Workload and business purpose.
- Business owner and technical owner.
- Target environment and resources.
- Required actions, scopes, and permissions.
- Intended authentication method.
- Workload sources permitted to assume the identity.
- Expiration or review conditions.
- Revocation steps and impact if the account is stopped.

Approvers must validate necessity, permissions, and whether an existing managed identity applies. Do not create new accounts merely to bypass privilege-granting workflows when a properly governed identity already fits.

### 15.2. Provisioning and activation

Create the principal via an authoritative identity management system. Assign least-privilege roles, specific trust conditions, and owners. Configure the workload to use the identity, verify the environment, and record metadata. Distribute credentials exclusively through secure mechanisms.

### 15.3. Periodic reviews

Review owners, consumers, permissions, last-used dates, trust sources, credentials, and dependencies. Inactive accounts should be investigated on a cadence suited to workload type. High-privilege accounts require more frequent reviews and explicit approval evidence.

### 15.4. Revocation and retirement

When a workload is decommissioned or the owner confirms it is no longer needed:

1. Identify dependencies and shutdown schedule.
2. Halt issuance of new tokens or credentials.
3. Revoke keys, certificates, sessions, and trust relationships.
4. Remove obsolete role bindings or permissions.
5. Verify requests using the old identity are rejected.
6. Monitor logs for activity after the revocation timestamp.
7. Update inventory and transition status to retired.

Do not delete principals before understanding dependencies if deletion destroys forensic traceability or causes unexpected outages.

## 16. Scoped service account testing

Testing must verify proper permissions and trust paths without accessing out-of-scope data or systems.

### 16.1. Test matrix

| Case | Check | Expected result |
|---|---|---|
| Legitimate workload | Obtains identity and calls granted resources | Allowed strictly within scope |
| Different workload | Attempts to use a trust relationship not meant for it | Denied |
| Wrong audience | Uses token not meant for target service | Denied |
| Wrong namespace or repository | Workload fails trust conditions | Token not issued |
| Out-of-scope permission | Calls ungranted action or resource | Denied |
| Expired credential | Presents expired token or certificate | Rejected |
| Revoked credential | Presents disabled key or principal | Denied |
| Deleted workload | Checks residual identity and bindings | No remaining access paths |
| Ownerless service account | Reviews origin and accountability | Placed in remediation backlog |

### 16.2. Testing methods

- Review policies and role bindings in read-only mode.
- Cross-check workload identities against running workloads.
- Inspect secret references and vault read permissions.
- Verify audience, issuer, subject, and expiry on test tokens.
- Inspect token issuance and API usage logs.
- Use test principals in organization-controlled tenants or environments.
- Test revocation rights and post-rotation state.
- Verify a workload cannot impersonate out-of-scope principals.

### 16.3. Safety boundaries

- Never use real production credentials in testing without approval.
- Never copy secrets or tokens into reports.
- Never attempt to read out-of-scope customer data.
- Never modify roles or delete production service accounts during routine testing.
- Never deploy privileged workloads to prove escalation on live clusters.
- Bound request rates and duration.
- Halt upon discovering out-of-scope access and alert the owner.
- Store redacted evidence removing sensitive data.

For high-impact behavior testing, use staging or test environments with equivalent configs and synthetic data.

## 17. Managing changes and exceptions

Service accounts evolve as workloads deploy, change environments, switch owners, add dependencies, or retire. Update inventory and policies with every change.

Events triggering review:

- Adding or deleting workloads.
- Changing repositories, branches, runners, clusters, or namespaces.
- Changing cloud accounts, projects, or subscriptions.
- Adding resources or actions to roles.
- Modifying issuers, audiences, or federation conditions.
- Changing credential methods, certificates, or secrets.
- Adding vendors or integrations.
- Changing data accessible to the workload.
- Changes in personnel or owning teams.
- Retiring apps or migrating to new identities.

If static credentials cannot yet be eliminated or shared service accounts cannot yet be split, record an exception detailing rationale, scope, owner, compensating controls, expiration date, and closure criteria. Never leave exceptions without a review date.

Management metrics may include:

- Percentage of service accounts with clear owners and workloads.
- Percentage of identities using managed identity or federation.
- Count of accounts holding wildcard or admin privileges.
- Count of overdue static credentials or those lacking rotation policies.
- Count of accounts lacking consumers or last-used evidence.
- Time to revoke identity after workload retirement.
- Count of trust relationships with wildcards or overly broad subjects.
- Count of anomalous impersonation or token issuance events.
- Percentage of service accounts with full audit logging.
- Count of overdue exceptions.

Interpret metrics in context. High federation adoption does not prove trust policies are accurate; an owned account may still hold excessive permissions.

## 18. Example: service account for an order worker

An e-commerce platform runs a worker consuming messages from an order queue, querying specific database fields, and calling a shipping API. The worker runs on production Kubernetes.

The initial design used a single shared service account across multiple workers, holding permission to read many secrets and access the entire database. If one worker were compromised, an attacker could use the shared credential to call unrelated APIs and read unrelated data.

Improved design:

1. Create a dedicated workload identity for `order-worker`.
2. Bind the identity to a specific namespace and ServiceAccount.
3. Use projected tokens with appropriate audience and lifetime.
4. Permit consuming solely the order queue.
5. Grant a database role reading only needed views.
6. Grant API scopes updating shipments for the designated partner.
7. Deny the worker from reading secrets belonging to other workloads.
8. Log principal, queue, resource, and action.
9. Assign Commerce Platform as technical owner and Order Operations as business owner.
10. Maintain revocation steps when the worker is replaced or the namespace is retired.

Diagram:

~~~mermaid
flowchart LR
    POD[Order worker Pod] -->|ServiceAccount binding| WI[Workload identity]
    WI -->|Federated token| IAM[Identity provider]
    IAM -->|Scoped permission| QUEUE[Order queue]
    IAM -->|Read-only role| DB[(Order data views)]
    IAM -->|Shipment update scope| API[Carrier API]
    WI -->|Identity event| LOG[Audit log]
    QUEUE -->|Message| POD
    DB -->|Limited data| POD
    API -->|Shipment status| POD
~~~

If the Pod is compromised, the identity exposes access solely to the designated queue, data views, and API. The team can revoke the identity without rotating credentials for other workers. Audit logs pinpoint requests made by this principal to aid investigations.

## 19. Common mistakes

**Using the default service account for every workload.** Workloads inherit identical privileges and blast radius. Create distinct identities per app and task.

**No owner.** When credentials leak or need revocation, nobody is accountable. Assign business and technical owners upon creation.

**Granting admin rights to clear errors.** Broad permissions let one compromised workload affect the entire system. Define exact resources and actions needed.

**Using static keys when workload identity exists.** Long-lived keys elevate leakage risk and rotation overhead. Prefer managed identity or federation where appropriate.

**Overly broad wildcard trust policies.** Unintended workloads can obtain tokens. Bind exact issuers, subjects, audiences, and sources.

**Inspecting only direct permissions.** Rights to create Pods, edit pipelines, or impersonate principals create indirect privileges. Evaluate full attack paths.

**Baking secrets into images or repositories.** Values persist in layers, history, caches, and clones. Revoke credentials and purge all copies.

**Not isolating environments.** Staging credentials can reach production or vice versa. Isolate principals and trust conditions per environment.

**Failing to audit stale accounts.** Deleted workloads leave active principals and credentials behind. Reconcile inventory with runtime and offboarding processes.

**Assuming short-lived tokens cannot be abused.** Tokens remain usable throughout their validity window. Restrict audience, scope, subject, and monitor behavior.

**Monitoring only human logins.** Service accounts execute privileged actions without human interaction. Collect audit events for machine identities too.

**Deleting accounts without checking dependencies.** Causes outages and erases forensic trails. Verify consumers, revoke methodically, and retain retirement metadata.

## 20. Service account review checklist

- [ ] Service accounts across IAM, cloud, Kubernetes, databases, CI/CD, and SaaS are inventoried.
- [ ] Every principal has an identifier, workload, environment, and owner.
- [ ] Business owner, technical owner, and custodian are defined.
- [ ] Each account serves a single workload or clearly related task.
- [ ] Permissions are scoped by resource, action, scope, and environment.
- [ ] No admin or wildcard permissions exist without approved justification.
- [ ] Managed identities or federation are preferred where supported.
- [ ] Trust policies constrain issuer, subject, audience, and workload.
- [ ] Static credentials live in vaults with rotation/revocation policies.
- [ ] Secrets are absent from repositories, images, artifacts, and logs.
- [ ] Service accounts and credentials are separated by environment.
- [ ] Kubernetes ServiceAccounts, RoleBindings, and token projections are reviewed.
- [ ] Pipeline identities are separated from runtime identities.
- [ ] Database, queue, and vendor integrations hold minimal scopes.
- [ ] Logs capture token issuance, impersonation, permission edits, and API usage.
- [ ] Alerts detect anomalous behavior and stale credential usage.
- [ ] Response procedures exist for workload or credential compromise.
- [ ] Orphaned accounts are verified before revocation.
- [ ] Workload, owner, and dependency changes trigger reviews.
- [ ] Exceptions have owners, compensating controls, and review dates.

## 21. Expected outputs

A service account management effort should produce:

1. **Service account inventory:** principal, type, workload, environment, status, and verification source.
2. **Ownership matrix:** business owner, technical owner, IAM owner, custodian, and approver.
3. **Permission matrix:** resources, actions, scopes, contexts, and excluded privileges.
4. **Trust relationship map:** issuers, subjects, audiences, federation conditions, and workload bindings.
5. **Credential catalog:** authentication method, secret reference, expiry, rotation, and revocation.
6. **Dependency map:** services, data, and resources accessed by each service account.
7. **Attack path assessment:** starting points, intermediate privileges, lateral movement potential, and controls.
8. **Test plan:** test principals, positive/negative cases, and boundaries.
9. **Monitoring plan:** audit events, alerts, metrics, and alert owners.
10. **Lifecycle workflow:** request, approval, provisioning, review, revocation, and retirement.
11. **Exception register:** shared accounts, static keys, broad privileges, or accounts awaiting owner clarification.

Outputs must connect each service account to real workloads, its credentials or trust relationships, granted permissions, and reachable resources. When workloads deploy or retire, teams can identify exactly which identities must be created, updated, or revoked.

Service accounts are a vital part of the identity attack surface because they connect applications to data and infrastructure. When every machine identity has clear ownership, least privilege, explicit trust conditions, managed credentials, and monitored activity, organizations contain the blast radius of compromised workloads and curb privilege escalation paths across systems.
