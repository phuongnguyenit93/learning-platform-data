# Cloud account boundary

## Learning objectives

After this lesson, you will be able to:

- Explain cloud account boundaries and their role in separating administrative privileges, resources, data, responsibilities, and risk scope.
- Distinguish account boundaries from organization, tenant, subscription, project, network, identity, and data boundaries.
- Design cloud account partitioning by environment, workload, sensitivity level, and operational responsibility.
- Identify cross-account connection paths across IAM, networking, shared services, pipelines, and data flows.
- Apply guardrails, least privilege, centralized logging, and account lifecycle management processes.
- Define inventory, threat modeling, and testing scopes to detect configurations that weaken boundaries.

## 1. What is a cloud account boundary?

A **cloud account boundary** is the governance and security boundary formed by an account unit or equivalent deployment unit within a cloud platform. This boundary helps define which resources fall under management scope, who holds administrative rights, which policies apply, where data and activity are logged, and which team holds responsibility.

Terminology varies across providers. AWS uses accounts; Azure organizes resources by tenant, management group, subscription, and resource group; Google Cloud uses organizations, folders, and projects. These concepts are not strictly equivalent. In this lesson, "cloud account" is used generally for the resource and policy management unit an organization selects as its partitioning boundary.

Account boundaries typically support multiple objectives at once:

- **Governance:** defining owners, approvers, budgets, quotas, and operational responsibilities.
- **Identity and permissions:** constraining principals, roles, service accounts, and resource management privileges within a scope.
- **Isolation:** reducing the likelihood that an incident or misconfiguration affects other workloads.
- **Control:** applying baselines, policies, logging, network controls, and compliance requirements per domain.
- **Observability:** tracking resources, configuration changes, administrative activity, and costs within a clear scope.
- **Incident response:** supporting containment, evidence collection, access revocation, and resource recovery.

An account boundary is valuable when it clarifies real permissions and connectivity paths. Creating many accounts, subscriptions, or projects does not guarantee isolation on its own. Cross-account permissions, shared networks, centralized identities, shared services, and overly broad pipelines can bridge those domains back together.

## 2. Where do account boundaries sit in cloud hierarchy?

Cloud platforms typically follow a hierarchical structure. Organizations can apply policies at top levels, divide management units in middle tiers, and place resources inside accounts or projects.

| Platform | Common hierarchy | Relevant control components |
|---|---|---|
| AWS | Organization → Organizational Unit (OU) → Account → resources | Service Control Policies (SCP), IAM, resource policies, AWS Organizations, CloudTrail, VPC, and resource sharing mechanisms |
| Microsoft Azure | Microsoft Entra tenant → Management Group → Subscription → Resource Group → resources | Azure Policy, Azure RBAC, Privileged Identity Management (PIM), Activity Logs, Virtual Network, and Private Link |
| Google Cloud | Organization → Folder → Project → resources | Organization Policy, IAM, Cloud Audit Logs, Shared VPC, VPC Service Controls, and service accounts |

Exact structures, service names, and policy enforcement capabilities depend on the platform and organizational setup. Consult vendor documentation and verify configurations for the specific provider before designing guardrails.

### 2.1. Organization and tenant

The organization or tenant is typically the top-level governance domain where identities, vendor relationships, hierarchy structure, and broad policies are managed. A tenant can contain multiple subscriptions; a cloud organization can contain multiple folders, projects, or accounts.

Tenant identity is an important boundary because it governs how users are authenticated, how applications are registered, and how permissions are granted. However, two subscriptions residing in the same tenant do not automatically share the same owner or trust level.

### 2.2. Management groups, folders, and organizational units

These are grouping units sitting between the organization and individual accounts/projects. They allow applying policies by shared purpose—such as production, non-production, sandbox, regulated workloads, or shared services.

Do not structure the hierarchy solely to mirror an org chart. Choose groupings that support security policies, administrative privileges, and operational accountability. A single team operating workloads with differing sensitivity levels may require deeper partitioning.

### 2.3. Accounts, subscriptions, and projects

These are typically the units where resources reside, permissions attach, costs are tracked, and governance configurations apply. They can provide useful isolation for identities, policies, quotas, and resource management.

However, this boundary does not automatically block all interactions. A role trusted from another account, a peered network, a storage resource with a sharing policy, or a shared pipeline can all create cross-boundary paths.

### 2.4. Resource groups and sub-units

Resource groups, namespaces, or resource collections help organize resources within an account or project. They are useful for permissions, lifecycle, and management, but usually cannot replace account boundaries when separation of administrative rights, blast radius containment, or independent accountability is required.

**Rule of thumb:** choose boundaries at a tier strong enough to enforce policies and contain incidents; use internal resource groupings for finer-grained organization.

## 3. Account boundaries are not synonymous with network boundaries

A common mistake is treating account boundaries and network boundaries as the same thing. They govern different aspects:

| Boundary | Core question | Example |
|---|---|---|
| Account / project | Who owns and administers the resources? Which policies apply? | Production account separated from development account |
| Identity | Which principals can log in or call APIs? | Admin staff via identity provider; workloads via service identity |
| Network | Which components can connect to which components? | VPC/VNet, subnets, routes, firewalls, private endpoints |
| Data | Who can read, modify, share, or restore data? | Storage policies, database roles, encryption keys, and backups |
| Control plane | Who can change configurations and administrative privileges? | Cloud console, management APIs, organization policies |
| Operational | Who deploys, monitors, responds to incidents, and changes the system? | CI/CD, log platform, security operations, and runbooks |

A service can live inside a production account yet accept connections only from workloads in another account. A user can authenticate against a central tenant yet receive permissions only in one specific subscription. A database can reside in its own project yet be shared over a private network or resource policy.

Accordingly, when evaluating boundaries, inspect both the control plane and the data plane. The control plane allows creating, modifying, deleting resources, and altering permissions. The data plane is where workloads and users perform business operations such as reading objects, querying databases, or sending messages. Robust protection must define who holds rights across both planes.

## 4. When should cloud accounts be separated?

There is no single account count suited to every organization. Partitioning decisions should be based on differences in trust level, incident impact, administrative rights, data requirements, lifecycle, and accountability.

### 4.1. Separating by environment

Production should have separate governance scope and permissions from development, test, and sandbox. The goal is to prevent credentials, experiments, or unstable configurations in lower environments from creating paths to production data or services.

For example:

- Development accounts use synthetic data, constrained developer permissions, and frequently created/deleted resources.
- Staging accounts mirror production configuration while using controlled data.
- Production accounts restrict deployment permissions, access to real data, and infrastructure changes.
- Security/logging accounts store evidence and monitoring data with restricted deletion rights.

If all environments share one account, very explicit compensating controls are needed across IAM, networking, data, and deployment processes. Naming resources with "dev" or "prod" alone does not create a security boundary.

### 4.2. Separating by workload or business domain

Workloads can be separated when they differ in:

- Sensitivity levels or compliance requirements.
- Owning teams and independent release cadences.
- Data access privileges or integrations.
- Criticality, risk tolerance, or recovery requirements.
- Need to limit blast radius if one workload is compromised.

For example, a payment system can be placed in a separate governance domain with tighter deployment and data access controls than an internal analytics system.

### 4.3. Separating shared services and security services

Shared services—such as identity integration, DNS, network hubs, artifact registries, monitoring, log archives, and security tooling—often impact multiple accounts. Placing them in dedicated scopes helps centralize ownership, permissions, and change management.

However, shared services are also high-value targets. If a shared service is compromised, impact can propagate to many accounts. Therefore, restrict administrative privileges, control connectivity, verify consumer identities, and log all sharing activities.

### 4.4. Separating by data or regulatory requirements

Data with specific requirements for storage location, retention, access rights, encryption, or auditing may require a dedicated governance domain. Account separation supports policy enforcement, though it does not prove compliance on its own. Inspect the services used, regional placement, backups, logs, encryption keys, and third parties receiving data.

### 4.5. Avoiding excessive fragmentation

Too many accounts can increase complexity across IAM, networking, logging, cost, quotas, and incident response. Forgotten accounts lacking owners or missing security baselines can become new weaknesses.

Before creating a new boundary, answer:

1. What is the difference in trust, data, permissions, or accountability?
2. Which policy will the new boundary enforce that the current structure does not adequately address?
3. Who administers the account, who approves permissions, and who handles incident response?
4. Which cross-boundary connections are required?
5. Can baselines, logging, inventory, and periodic reviews be sustained on the new account?

## 5. Reference partitioning model

A common pattern separates production, non-production, shared services, and security domains. This is a starting point for discussion, not a mandatory structure.

~~~text
Cloud Organization / Tenant
|
+-- Governance
|   +-- Production OU / Folder
|   |   +-- Account: Customer-facing workloads
|   |   +-- Account: Payments
|   |
|   +-- Non-production OU / Folder
|   |   +-- Account: Development
|   |   +-- Account: Test and staging
|   |
|   +-- Shared services OU / Folder
|   |   +-- Account: Identity and DNS integration
|   |   +-- Account: Network hub
|   |   +-- Account: Artifact and platform services
|   |
|   +-- Security OU / Folder
|       +-- Account: Security tooling
|       +-- Account: Central log archive
|       +-- Account: Incident response
|
+-- Organization-level policies and identity controls
~~~

Every account needs an owner, purpose, environment, data classification level, baseline policies, and list of approved connections. Production and security domains should follow special governance processes because they hold permissions or data affecting multiple systems.

### 5.1. Production

Production hosts workloads serving real operations and real data. Administrative privileges should be limited to accountable teams; deployment rights should be separated from data read access where possible. Sensitive changes must be logged and follow proper approval workflows.

### 5.2. Non-production

Non-production serves development and testing. Real data should be replaced with synthetic data or de-identified as required. Credentials, connections, and roles in this environment should not have broad access paths into production.

### 5.3. Shared services

Shared services provide common capabilities. Define which consumers may use them, which shared interfaces are exposed, which permissions are granted, and how to revoke access when a workload no longer needs the service.

### 5.4. Security and log archive

Security accounts can host monitoring tools, detection configurations, response orchestration, and centralized logs. Log archives must protect integrity, retention periods, and deletion rights. Day-to-day administrative accounts should not have rights to alter or delete security evidence outside controlled processes.

### 5.5. Management and break-glass

Organizations need mechanisms to manage top-tier privileges and handle emergencies. Break-glass accounts must be protected, monitored, tested periodically, and used strictly according to procedure. Never use emergency accounts as daily administrative accounts.

## 6. Cross-account identities and permissions

Identity is one of the most important cross-boundary paths. An account can be isolated at the resource level yet still be impacted if principals from another account have rights to assume roles, impersonate service accounts, manage subscriptions, or call sensitive APIs.

### 6.1. Distinguishing intra-account and cross-account permissions

Intra-account permissions define what principals can do with resources within that scope. Cross-account permissions establish trust relationships between principals in one domain and resources or roles in another domain.

Examples of cross-account relationships:

- A pipeline in a tooling account is permitted to deploy into a production account.
- A security service account is permitted to read metadata across projects.
- A workload in an application account is permitted to read objects from a shared storage account.
- A central operations team is granted support permissions across multiple subscriptions.

Each relationship must have a purpose, owner, permission scope, authentication conditions, expiration, and revocation method.

### 6.2. Least privilege and trust policies

Grant only permissions needed for a specific task. Avoid wildcard principals, account-wide admin roles, or access to all resources when a use case needs only one service or set of resources.

When establishing cross-domain trust, check:

- Exactly which principal is trusted.
- Whether conditions bind organization, account, project, workload, or environment.
- What lifetime and permission scope the assumed role carries.
- Whether external ID, audience, subject, or equivalent conditions appropriate to the federation mechanism are verified.
- Whether access can be revoked without disrupting other workloads.
- Whether role assumption or impersonation activities are logged and alerted.

Do not treat residing in the same organization as sufficient justification to grant access. Identities still require verification and purpose-scoped authorization.

### 6.3. Users, workload identities, and credentials

Prefer federated identity mechanisms or short-lived credentials for workloads when supported by the platform. Restrict long-lived keys, shared secrets, and credentials stored in source code or pipelines.

Separate identity administration, infrastructure administration, application deployment, and data access roles when risk warrants it. For privileged accounts, use MFA, temporary access, and proper approval workflows. Permissions of departing staff, ending contractor engagements, or decommissioned applications must be revoked promptly.

### 6.4. Organization-level guardrails

Policies at the organization, management group, or folder level can block prohibited configurations, restrict deployment regions, limit services, or prevent disabling logging. Examples include SCPs in AWS, Azure Policy, or Organization Policy in Google Cloud.

Guardrails typically set upper bounds on what child accounts can do; they do not grant permissions to principals themselves. Effective permissions still depend on IAM, resource policies, trust relationships, and other mechanisms. Verify how policies interact, evaluation order, and platform-specific exceptions.

## 7. Cross-boundary networking and shared services

Cross-account connectivity may be needed for operations, yet every connection opens an additional interaction path to manage.

### 7.1. Hub-and-spoke model

In a hub-and-spoke model, a central network domain provides connectivity or inspection for multiple workload domains. This pattern supports centralized routing, firewalls, DNS, and hybrid connectivity management.

Avoid turning the hub into an unconditionally trusted zone. Controls must still constrain flows by source, destination, protocol, and purpose. One spoke should not automatically access every other spoke merely because both connect to the hub.

### 7.2. Peering, shared VPC, and private connectivity

VPC/VNet peering, Shared VPC, Private Link, or similar connectivity mechanisms let workloads communicate across administrative boundaries. For each connection, document:

- Provider side and consumer side.
- Shared address ranges, routes, and DNS.
- Permitted services and ports.
- Whether bidirectional or strictly unidirectional connectivity is allowed.
- Who has permission to alter configurations.
- How to monitor, revoke, and inspect the connection.

Do not assume private connectivity equates to security. Private connections can still be abused if application permissions are weak or target services trust requests improperly.

### 7.3. Egress and connections to external services

Workloads may create outbound paths to vendor APIs, package registries, SaaS, or the Internet. Egress control reduces data exfiltration possibilities and restricts communications to unauthorized infrastructure.

Record destinations, protocols, workload identities, and data types permitted to leave the account. Exceptions require an owner, rationale, and review date. Egress logs aid investigations, though coverage, cost, and log data protection must be weighed.

## 8. Data boundaries, encryption, and storage

Account boundaries must be reflected in data permissions. If the production account holds sensitive data yet a non-production account can read full copies, the boundary fails its isolation goal.

### 8.1. Data classification and localization

For each data flow, record:

- Data owner and processing purpose.
- Classification and sensitivity level.
- Source and destination accounts/projects.
- Geographic region, storage service, and copies.
- Principals permitted to read, modify, export, or delete.
- Retention period, backups, and deletion procedures.
- Whether third parties or shared services receive the data.

### 8.2. Resource policies and sharing permissions

Storage, databases, message queues, and other services can have dedicated policies permitting access by external principals or accounts. Review both IAM policies and resource policies. A permission restricted in IAM can still be opened by a resource-level policy, depending on the platform's evaluation logic.

Share resources only with specific principals for a clear purpose. Avoid public or wildcard policies when unnecessary. For sensitive data, log access and review data exports leaving the governance domain.

### 8.3. Encryption keys

Encryption keys can be managed centrally or within each account. Each model carries trade-offs regarding governance, recoverability, authorization, and blast radius.

If using centralized keys, restrict which principals may use keys, separate key administration from data read permissions, and monitor policy operations. If using per-account keys, establish baselines for rotation, backups, usage rights, and handling when an account is closed or transferred.

### 8.4. Backups and recovery

Backups need their own strong permission boundary so that a compromised admin account cannot easily delete both primary data and backup copies. Consider separate backup accounts, restricted deletion permissions, immutable retention, or equivalent provider protections.

Test restoration periodically to verify that required data, keys, network configurations, and identities remain usable if the primary account suffers an incident.

## 9. Shared services and concentration risk

Shared services reduce duplication, standardize tooling, and support operations. At the same time, they can create concentrated points of power and dependency.

Common shared services:

- Identity providers, federation, and directory integration.
- DNS, certificate management, and network hubs.
- Logging, monitoring, SIEM, and security tooling.
- Artifact registries, package mirrors, and CI/CD platforms.
- Secret management, key management, and platform configuration.
- Backup, recovery, and shared data services.

For each service, identify providers, consumers, interfaces, permissions, data, SLAs, owners, and handling if the service is compromised or disrupted.

For example, if a CI/CD account has permission to deploy into all production accounts, it is a critical control path. Protect repositories, runners, identity federation, approvals, artifacts, and secrets. Scope deployment rights by workload, environment, and duration; track every grant or use of privileges.

Similarly, centralized log archives aid investigation yet must ensure monitored workloads or accounts cannot alter or delete evidence. Separate log writing rights, log platform administration, and investigative read access.

## 10. Account lifecycle management and security baselines

Boundaries are only effective when enforced consistently from account creation through closure.

### 10.1. Account creation

Provision accounts through a controlled process or landing zone. Before placing into service, define:

- Purpose, owner, environment, and data classification.
- Position in hierarchy and applicable policies.
- Admin group and login methods.
- IAM, network, logging, encryption, and tagging baselines.
- Permitted connections to shared services and other accounts.
- Budget, quotas, regions, and compliance requirements.
- Change detection mechanisms and incident response contacts.

### 10.2. Baseline

Baselines typically include:

- No root/owner account use for daily tasks; protect and monitor top-level privileges.
- Enable MFA and manage privileged access under least privilege.
- Log control plane activity and necessary data plane logs.
- Ship logs to a centralized storage domain with controlled deletion rights.
- Apply network baselines, restrict ingress/egress, and govern DNS.
- Manage secrets, encryption keys, and credentials per policy.
- Enable policy guardrails, detection rules, and alerts.
- Attach tags or metadata for owner, environment, data, cost, and lifecycle expiration.
- Monitor public resources, sharing policies, and cross-account permissions.

### 10.3. Changes and drift

Configurations can drift from baselines due to manual edits, pipelines, new services, or temporary exceptions. Compare actual state against desired state; record who changed it, why, approval, and exception expiration.

Changes must be assessed for impact on account boundaries. For instance, opening a trust policy, adding a route, sharing storage, creating a new service account, or altering a log destination can introduce new attack paths even without deploying new workloads.

### 10.4. Closing or transferring accounts

Before closing an account, identify data requiring retention, logs and evidence, encryption keys, DNS, certificates, shared resources, trust relationships, backups, costs, and dependent consumers. Revoke permissions and credentials, delete or migrate data per policy, remove connections, and update inventory.

Do not close an account merely because workloads stopped running. The account may still hold keys, data, roles, or trust relationships actively relied upon by other systems.

## 11. Mapping and assessing cross-account attack paths

To assess the attack surface, connect accounts to entry points, identities, services, and reachable resources. A diagram listing only account names fails to reveal traversal paths.

### 11.1. Collecting data

Use organization-authorized sources:

- Inventories from cloud organization, tenant, management groups, subscriptions, folders, projects, and accounts.
- IAM roles, service accounts, federation, trust policies, and resource policies.
- Network topology, routes, firewalls, peering, shared networks, and private endpoints.
- Storage, databases, encryption keys, backups, and data-sharing policies.
- CI/CD, artifact registries, secret stores, and deployment roles.
- Audit logs, configuration history, security findings, and owner registries.

Record timestamp, source, and reliability of data. Resources missing from one source may still exist in another or be managed by a different team.

### 11.2. Mapping connection paths

For each account, determine:

1. Which principals can administer the account or assume roles into it?
2. Which workloads can call APIs or services in another account?
3. Which network paths allow cross-domain connectivity?
4. Which resource policies permit remote reading, writing, or resource management?
5. Which shared services can modify workloads or data?
6. Are there paths from non-production, developer tooling, or third parties into production?
7. If an account is compromised, which other accounts and data could be impacted next?

### 11.3. Sample attack path

~~~text
Developer account credential exposed
             |
             v
Access to shared CI/CD
             |
             v
Pipeline with production deployment role
             |
             v
Production account
             |
             v
Workload or configuration modification
             |
             v
Customer data
~~~

This is a hypothetical architectural scenario. Check whether credentials in the development account can trigger the pipeline, how broad the pipeline's deployment role is, whether approvals are independent, and whether logs suffice for traceability.

Mitigations can include isolating runners by environment, using short-lived workload identities, scoping deployment roles by account and service, requiring independent approvals for production, verifying artifacts, and protecting logs.

### 11.4. Assessing blast radius

Blast radius is the scope of resources, data, services, or users that can be affected if a component is compromised or misconfigured. To evaluate it, assume a principal or workload is compromised and determine:

- Direct privileges and subsequently reachable privileges.
- Reachable accounts, projects, subscriptions, or services.
- Data that can be read, modified, deleted, or exported.
- Ability to alter identity, networking, logging, and policies.
- Shared dependencies enabling incident propagation.
- Ability to contain, revoke credentials, and recover.

An isolated account with overly broad trust relationships can still carry a large blast radius. A highly privileged shared service can similarly become a concentrated risk point.

## 12. Scoped cloud account boundary testing

Testing must stay within approved scope. Before starting, explicitly define organization/tenant, account/subscription/project, environment, test principals, operation types, limits, and contacts. Do not probe permissions on accounts or data outside scope.

Typical verification checks include:

| Item | What to verify | Appropriate evidence |
|---|---|---|
| Account inventory | Are any accounts/projects missing owners, misplaced in hierarchy, or lacking baselines? | Inventory, owner registry, policy assignments |
| IAM and trust | Which principals hold cross-account permissions, and are rights purpose- and scope-appropriate? | Role bindings, trust policies, access reviews, audit logs |
| Guardrails | Are org-level policies properly enforced and free of uncontrolled exceptions? | Policy evaluations, configuration records, exception register |
| Networking | Do cross-account connections match approved sources, destinations, and protocols? | Network topology, routes, firewalls, and flow logs |
| Resource sharing | Are storage, databases, keys, and services shared too broadly? | Resource policies, key policies, sharing configurations |
| Logging | Are logs shipped to an independent store and protected from tampering/deletion? | Audit config, destination policies, retention settings |
| CI/CD | Does the pipeline hold deployment rights beyond required workloads or environments? | Pipeline identity, deployment roles, approval history |
| Recovery | Can accounts be isolated and data restored during an incident? | Drill results, backup and recovery test logs |

When testing permissions, use designated test principals and test resources. Verify both allowed and denied cases. For changes potentially affecting production, prioritize configuration review, policy simulation, or test environments; live actions must remain within an approved plan.

Each finding should record account ID or internal identifier, owner, principal, resource, connection path, relevant policies, evidence, impact, remediation, and re-verification outcome.

## 13. Prioritizing risks at cloud account boundaries

A misconfiguration at an account boundary can have major impact if it opens paths to multiple workloads or datasets. Evaluate according to:

- **Reachability:** which principals or services can touch the boundary?
- **Privilege scope:** is access read-only, modify, deploy, or full account admin?
- **Sensitivity:** how critical are the target data, workloads, or functions?
- **Propagation potential:** are there trust relationships, shared services, or network paths bridging to other domains?
- **Detectability:** is activity logged, alerted, and linked to an owner?
- **Recoverability:** can permissions be revoked, the account isolated, and data restored?

For example, a cross-account role that only reads metadata does not carry the same impact as a role able to edit IAM policies, modify networks, and deploy workloads. A private connection to a sensitive database must also be assessed alongside application privileges and database authorization, not solely on its private status.

Remediation can be prioritized across three tiers:

- **Urgent:** unowned trust relationships, exposed privileged credentials, production accounts with admin paths from untrusted domains, or logs deletable by monitored principals.
- **Time-bound:** cross-account privileges broader than needed, shared services lacking clear owners, guardrails with unreviewed exceptions, or unowned network paths.
- **Tracked:** legacy accounts, inconsistent policies, or missing metadata lacking significant reachability paths; assign owners and remediation deadlines.

Do not use account count or policy count as the sole metric. The goal is knowing whether boundaries enforce intent and contain incident impact.

## 14. Practical example: partitioning a SaaS platform

Suppose a company operates a SaaS platform handling customer profiles, payments, and analytics. The company maintains the following domains:

- Production workload account hosting customer-facing APIs, workers, and databases.
- Payments account managing payment integrations and sensitive transaction data.
- Development account for engineering teams.
- Shared services account providing DNS, network hub, and artifact registry.
- Security account receiving audit logs, alerts, and response tooling.

### 14.1. Defining boundaries

Production and payments are separated due to differing data, permissions, and incident impacts. Development contains no real customer data and holds no direct production administrative privileges. Shared services expose only required interfaces; consumers are registered and constrained. The security account receives logs from domains, while log deletion permissions are restricted.

### 14.2. Defining permitted connections

| Source | Destination | Purpose | Required controls |
|---|---|---|---|
| Development | Artifact registry | Push test artifacts | Dedicated identity, permitted repositories, scanning, and tagging |
| CI/CD production runner | Production workload | Deploy releases | Short-lived identity, scoped role, approvals, and audit |
| Production workload | Payments service | Process transactions | Private connectivity, service identity, least-privilege API rights |
| All accounts | Security log archive | Ship audit logs | Controlled write channel, retention, and separate deletion rights |
| Workload accounts | Shared DNS/network | Use platform services | Explicit consumer allowlist, routes, and policies |

### 14.3. Scenario analysis

Suppose a developer's credentials are exposed. If the developer can access the production account or edit pipelines carrying production deployment rights, environment boundaries failed their goal. Revoke credentials, inspect activity, review inherited privileges, and verify released artifacts.

If the developer only has permissions in development, production pipelines use dedicated identities requiring independent approvals, and logs reside in the security account, the incident can be contained much more effectively. These controls reduce propagation yet still require practical verification.

Next, suppose a production workload is compromised. If the workload has permission to read all storage inside the payments account, impact can exceed its intended function. Tightening resource policies, limiting APIs, and enforcing per-service authorization reduces blast radius.

## 15. Common mistakes

- **Treating an account as an absolute isolation boundary:** ignores IAM trusts, resource policies, network peering, and shared services.
- **Sharing admin privileges across all accounts:** weakens partitioning and widens propagation when credentials leak.
- **Placing production and development in the same privilege scope:** lets experiments or dev tools affect real data and services.
- **Relying solely on network isolation:** forgets to inspect the control plane, admin APIs, service identities, and data permissions.
- **Creating accounts without owners:** causes baselines, logging, patching, and incident response to go unmaintained.
- **Sharing services too broadly:** a shared service can become a central control point or incident propagation path.
- **Failing to check resource policies:** IAM may appear restrictive while resources remain exposed via unintended sharing.
- **Granting pipelines overly broad deployment rights:** a flaw in one repository or runner can impact multiple accounts.
- **Closing accounts without a process:** leaves behind credentials, DNS, keys, data, or trust relationships.
- **Failing to review guardrail exceptions:** temporary exceptions persist and undermine organization-wide policies.

## 16. Cloud account boundary design and review checklist

- [ ] Every account, subscription, or project has a clear purpose, owner, and environment.
- [ ] Organization, tenant, management group, folder, and account structures reflect governance and security requirements.
- [ ] Production, non-production, shared services, and security are partitioned according to appropriate trust levels.
- [ ] New accounts receive IAM, network, logging, encryption, tagging, and guardrail baselines prior to workload deployment.
- [ ] Principals, roles, service accounts, and cross-account trust relationships have owners and purposes.
- [ ] Cross-account permissions follow least privilege and are revocable.
- [ ] Cross-account network connections have documented sources, destinations, protocols, and owners.
- [ ] Resource policies, storage sharing, database access, and key policies are reviewed.
- [ ] Sensitive data has clear classification, storage locations, sharing flows, and retention periods.
- [ ] Shared services maintain consumer lists, admin permissions, and incident handling processes.
- [ ] CI/CD holds deployment rights only to required workloads and environments.
- [ ] Audit logs ship to a storage domain with controlled deletion rights.
- [ ] Drift, policy exceptions, and trust/network/resource-sharing changes are detected.
- [ ] Processes exist for account creation, ownership transfer, and closure.
- [ ] Cross-account attack paths and blast radius are evaluated periodically.
- [ ] Boundary testing has scope, test principals, evidence, and post-remediation verification.
- [ ] Drills cover access revocation, account isolation, and data restoration.

## Conclusion

Cloud account boundaries help organizations separate administrative rights, responsibilities, resources, and risk scope. A boundary's security value depends on how it integrates with identity, networking, data, the control plane, shared services, and operational workflows. Good design clearly specifies which account belongs to which scope, which connections are allowed, which principals may cross boundaries, and how changes are detected. When boundaries are inventoried, protected by guardrails, tested, and maintained across their lifecycle, organizations can reduce blast radius and control the attack surface across the entire cloud environment.
