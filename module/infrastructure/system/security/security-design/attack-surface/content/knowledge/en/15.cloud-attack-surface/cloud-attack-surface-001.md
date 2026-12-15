# Cloud Account

A cloud account is a critical administrative boundary in a cloud platform. Depending on the provider, this unit may be called an account, subscription, project, or organized under a tenant and organization. It defines the scope for managing resources, identities, policies, quotas, billing metadata, audit logs, and trust relationships. A misconfigured cloud account can expose multiple workloads, allow cross-environment access, or cause an organization to lose control over resources and costs.

A cloud account should not be viewed merely as a container for virtual machines and databases. An account is also a security partitioning layer: who can administer it, which workloads can be deployed, which policies are inherited, which resources can be created, where logs are sent, and how an account can trust other accounts. How accounts are structured directly affects the blast radius when a credential or workload is compromised.

This lesson focuses on how to inventory, classify, and govern cloud accounts at the organizational level. Topics include account hierarchy, ownership, isolation boundaries, high-privilege administrative access, federation, cross-account trust, guardrails, logging, lifecycle, multi-cloud governance, and scoped testing. Detailed configurations for projects, IAM roles, security groups, object storage, or individual services are covered in dedicated topics.

## 1. What is a cloud account?

A cloud account is a logical unit managed by a cloud provider, used to organize and control resources. Naming and hierarchy models differ across platforms:

| Platform | Common unit | Higher organizational level |
|---|---|---|
| AWS | AWS account | AWS Organization and organizational unit |
| Microsoft Azure | Subscription | Microsoft Entra tenant and management group |
| Google Cloud | Project | Organization and folder |
| Other platforms | Account, project, or subscription | Tenant, organization, or management hierarchy |

These units share similarities but are not strictly equivalent. For example, a tenant on one platform can contain multiple subscriptions; an organization on another platform can contain multiple folders and projects. When building an inventory, record the exact provider-specific object type rather than forcing everything into a single name.

A cloud account typically contains or is associated with:

- Compute: VMs, containers, Kubernetes clusters, and serverless workloads.
- Network: VPC/VNet, subnets, routes, firewalls, and public endpoints.
- Storage: object buckets, disks, file shares, and backups.
- Data services: managed databases, caches, warehouses, and queues.
- Identity: principals, roles, policies, federation, and service identities.
- Security services: key management, secret stores, posture management, and audit.
- Billing: cost centers, invoice mapping, budgets, and quotas.
- Governance: tags, organization policies, resource policies, and deployment guardrails.

An account is a meaningful administrative scope, though it is not always an absolute isolation boundary. Some services, networks, identities, or resource policies can establish relationships across accounts. Both inherited permissions, trust relationships, and inter-account access paths must be evaluated.

## 2. Cloud accounts in the attack surface

An account creates multiple control points and can also create attack paths if misconfigured.

Common scenarios:

- Accounts with no owner or outdated contact information.
- Multiple production and development environments sharing the same account.
- High-privilege administrative permissions granted to too many people or workloads.
- Unprotected root or emergency credentials.
- Accounts not forwarding audit logs to an independent storage location.
- Organization policies failing to block non-standard services or regions.
- Cross-account trusts allowing unintended principals to access resources.
- Legacy accounts still holding public resources or active credentials.
- Unclear responsibilities between billing owners and security owners.
- Organizations failing to detect new accounts created outside standard processes.

Risk can propagate in multiple directions. A principal with account administration permissions can create workloads, alter networks, read secrets, or modify logging. A compromised account can become a stepping stone to other accounts if trust policies or shared services are overly broad.

## 3. Building a cloud account inventory

The inventory must reflect active accounts, newly created accounts, temporary accounts, and accounts that are decommissioned but not yet fully closed.

### 3.1. Discovery sources

Combine the following sources:

- Organization or tenant management APIs.
- Cloud asset inventories and resource graphs.
- Billing consoles and invoice exports.
- Identity providers and federation configurations.
- Cloud control plane audit logs.
- Landing zones and account vending systems.
- Infrastructure-as-code repositories.
- CMDBs and service catalogs.
- Contracts, procurement, and cloud managed service providers.
- Backup, security monitoring, and incident platforms.

Reconcile the account list from the organization against billing, deployment, and security tooling. Accounts absent from the central inventory must have their owner and creation source verified.

### 3.2. Fields to record

| Field | Content |
|---|---|
| Account ID | Unique ID assigned by the provider |
| Account name | Name following organizational conventions |
| Provider | Cloud provider |
| Tenant / organization | Managing tenant or organization |
| Parent / OU / folder | Position in the hierarchy |
| Environment | Production, staging, development, sandbox, or security |
| Business owner | Team responsible for business purpose |
| Technical owner | Team operating the resources |
| Security contact | Team receiving security alerts |
| Billing owner | Cost center and person responsible for costs |
| Data classification | Expected sensitivity level of the data |
| Allowed regions | Approved regions for use |
| Network connectivity | Connections to other accounts or networks |
| Identity model | Federation, native identities, and break-glass |
| Logging destination | Audit log storage location |
| Guardrail profile | Applied organization-level policies |
| Lifecycle state | Requested, active, restricted, closing, or closed |
| Creation / review date | Creation date and most recent review |

Do not record access keys, passwords, recovery codes, or private keys in the inventory. Store references to the secret manager or credential management process.

### 3.3. Detecting out-of-process accounts

Identify accounts created directly via console, API, reseller, or provider without going through account vending. Cross-check creation timestamp, creator principal, parent hierarchy, billing owner, and the first deployed resources.

New accounts without an owner should not automatically be treated as benign. Place them in a verification-required state, restrict permissions to create sensitive resources, and notify the governance team per procedure.

## 4. Designing the account hierarchy

A hierarchy helps organize policies, administrative permissions, logging, and responsibilities by team. The design should be simple enough to operate and clear enough to separate trust levels.

A reference model:

~~~mermaid
flowchart TD
    O[Cloud organization] --> M[Management and governance]
    O --> S[Security accounts]
    O --> L[Log archive accounts]
    O --> N[Shared network accounts]
    O --> P[Production accounts]
    O --> D[Non-production accounts]
    O --> X[Sandbox accounts]
    P --> P1[Business workload A]
    P --> P2[Business workload B]
    D --> D1[Development]
    D --> D2[Testing]
~~~

Common groups:

- **Management / governance:** manages the organization, policies, and account lifecycle.
- **Security:** security tooling, detection, incident response, and delegated administration.
- **Log archive:** stores centralized audit logs with separated read and write permissions.
- **Shared network:** hub networks, DNS, connectivity, and egress controls.
- **Production:** user-facing workloads or workloads processing real data.
- **Non-production:** development, test, and staging.
- **Sandbox:** bounded experimentation with appropriate data and quotas.

It is not always necessary to create a separate account for every small application. Choose boundaries based on blast radius, data, owner, lifecycle, compliance, network dependencies, and privilege level.

## 5. Choosing account boundaries by risk

Account boundaries are useful when separating administrative privileges, data, or blast radius.

Consider separating accounts when:

- Workloads have different data sensitivity levels.
- Operating teams or owners differ.
- Production needs to be separated from non-production.
- A workload requires special administrative privileges or networking.
- Different residency, compliance, or audit requirements apply.
- High-trust shared services need independent controls.
- Limiting blast radius when a workload is compromised is needed.
- An experimental environment may run untrusted code or dependencies.

Do not draw boundaries strictly along an organizational chart if workloads still need overly broad shared administrative permissions. Likewise, do not lump unrelated systems into one account merely to reduce management overhead. Evaluate operational cost, quota limits, shared networking, and observability.

## 6. Separating production, non-production, and sandbox

Production typically holds data and workloads with direct customer impact. Non-production may contain copies of data, credentials, or configurations similar to production. Sandboxes may run experiments and untrusted code.

Principles:

- Use separate accounts for production and non-production when risk requires it.
- Do not use production credentials in development or sandbox environments.
- Do not copy real data to testing environments unless protected or anonymized.
- Separate networks, roles, and secrets per account.
- Restrict the ability to deploy from non-production to production.
- Require approvals and trusted pipelines for production changes.
- Set separate quotas and budgets for sandboxes.
- Enforce expiration dates for experimental accounts.
- Automatically delete resources and close expired accounts after verifying dependencies.

A staging account can still be sensitive if it holds real data or connects to production. Classify by actual data and permissions, not just by environment name.

## 7. Management account and organization-level privileges

The management account or tenant-level administrator typically can manage child accounts, billing, policies, and organization configurations. This is a very high-impact identity and requires special protection.

Principles:

- Minimize the number of people and workloads with organization administration privileges.
- Do not use the management account for routine application workloads.
- Use individual identities with federation and strong MFA.
- Separate billing, security administration, and organization administration permissions where the platform supports it.
- Use temporary or just-in-time permissions for sensitive operations.
- Audit all changes to hierarchy, policies, and account membership.
- Protect recovery channels and contact information.
- Maintain an emergency access process with approval and post-use review.

Do not treat the management account as a convenient application account. If a high-level administrative account is compromised, an attacker can affect multiple child accounts simultaneously.

## 8. Root user and break-glass access

Some cloud providers have a root user or root account with privileges that cannot be fully restricted by standard policies. Other platforms have a tenant emergency administrator or equivalent recovery mechanism.

Governance requirements:

- Identify which accounts have root or emergency principals.
- Use strong credentials and appropriate MFA.
- Do not use root for daily tasks.
- Protect recovery emails, phones, and hardware factors.
- Store recovery information under a controlled process.
- Separate credential custodians from usage approvers where appropriate.
- Alert on every login or sensitive change.
- Periodically test recovery capability without exposing secrets.
- Revoke or replace credentials when custodians change roles.
- Record the reason, time, actions, and outcome after every break-glass event.

Break-glass access should not be an unaudited shared account. A process for identity verification, time bounds, monitoring, and post-incident review is required.

## 9. Identity federation and account access

Cloud administrative users should access via organizational identities through an identity provider and federation when the platform supports it. This centralizes lifecycle, MFA, conditional access, and revocation upon personnel changes.

Design must determine:

- Which IdP is the authoritative identity source?
- Which accounts or tenants trust that issuer?
- Which subjects, audiences, and claims are accepted?
- Who is allowed to assume roles or impersonate principals?
- What permissions are granted post-federation?
- What are the session duration and re-authentication conditions?
- Are device posture or network context controls enforced?
- How are sessions revoked when a user is locked?
- Can audit logs correlate the IdP identity with the cloud principal?

Do not use an overly broad trust condition across an entire repository, tenant, or organization. Constrain federation by specific group, workload, account, and duty. Role and permission details are managed at the dedicated IAM layer.

## 10. Cross-account trust and shared services

Accounts often need to access resources in other accounts, such as workloads reading secrets, writing logs, pulling images, or using a shared network. These relationships create access paths crossing account boundaries.

Inventory each trust relationship:

| Field | Content |
|---|---|
| Source account | Account initiating access |
| Target account | Account providing resources |
| Principal | User, role, or workload identity |
| Trust mechanism | Assume role, federation, resource policy, or service link |
| Resource scope | Target resources |
| Allowed action | Permitted actions |
| Condition | External ID, organization, source identity, or context |
| Owner | Managing teams on both ends |
| Expiry / review | Expiration and review schedule |

Principles:

- Only trust explicitly identified accounts and principals.
- Restrict resources and actions.
- Use an external ID or anti-confused-deputy conditions where appropriate for the service.
- Do not grant organization-wide access when only one account needs it.
- Record permissions on both the principal side and the resource policy side.
- Monitor trust and delegation changes.
- Revoke trusts when workloads or integrations end.

Shared networks, log archives, security tooling, and artifact registries need their own trust models. Do not let shared services become uncontrolled lateral access paths between accounts.

## 11. Organization policies and guardrails

Guardrails are organization-level policies or mechanisms that restrict the configurations child accounts are allowed to create. Names and behaviors vary by provider, such as service control policies, organization policies, management group policies, or policy constraints.

Guardrails can control:

- Allowed regions or locations.
- Services that must not be enabled.
- Public IPs or public endpoints per standard.
- Disabling audit logs or security services.
- Creating long-lived keys or modifying identity policies.
- Resource encryption and key selection.
- Network configuration and peering.
- Public storage or resource sharing.
- Mandatory tags and owner metadata.
- Accounts leaving the organization or changing hierarchy.

Distinguish between deny guardrails, policy inheritance, and permission grants. An organization policy can block an action without itself granting permissions to a principal. Also inspect exceptions and which principals can modify policies.

Guardrails must be tested in an appropriate environment. Overly broad policies can block legitimate operations or cause operations teams to work around them using other accounts.

## 12. Landing zone and account vending

A landing zone is the initial configuration baseline so new accounts are created with defined guardrails, logging, identity, network, and security baselines. Account vending is the process of provisioning accounts using standardized templates and metadata.

A sound process includes:

1. Requesting an account with purpose, owner, environment, and data classification.
2. Approval by owners and governance teams based on risk level.
3. Creating the account under the proper organization, OU, or folder.
4. Applying baseline policies and guardrails.
5. Configuring identity federation and emergency access.
6. Connecting audit logs and security monitoring.
7. Establishing networks and shared services per template.
8. Assigning budget, quota, tags, and contacts.
9. Verifying posture before allowing workload deployment.
10. Adding the account to the inventory and service catalog.

An account should not be considered ready merely because the account creation API returned success. Verify that baselines and logs are active before introducing data or workloads.

## 13. Ownership and responsibilities

Every account needs a specific owner. Do not assign only an individual's name because personnel changes can leave the account unowned.

Typical roles include:

- **Business owner:** confirms purpose, data, and criticality.
- **Technical owner:** manages workloads, deployment, and operations.
- **Account custodian:** manages account configuration and metadata.
- **Security owner:** monitors posture, findings, and incidents.
- **Billing owner:** tracks costs, budgets, and chargebacks.
- **Organization administrator:** manages hierarchy and guardrails.
- **Approver:** approves sensitive permissions or exceptions.

One team may cover multiple roles, but separate requester, approver, and executor for high-impact operations. Accounts must have a backup group owner when an individual leaves the organization.

## 14. Billing, quotas, and cost governance

Billing is not a security boundary, but it is an important part of account governance. Unusual costs can indicate resource abuse, cryptomining, unmanaged workloads, or misconfigurations.

Requirements:

- Associate accounts with cost centers and owners.
- Set budgets and alerts per account or environment.
- Monitor quotas and service limits.
- Alert on unusual new resources or regions.
- Analyze cost spikes by service and time.
- Restrict permissions to create expensive resources.
- Set quotas for sandboxes and experimental accounts.
- Check costs after an incident or exposure change.
- Do not let billing alerts be the sole signal of an incident.

Accounts can be grouped under one billing profile while still needing separate security boundaries. Conversely, separating invoices does not automatically create isolation.

## 15. Centralized logging and auditing

Cloud account audit logs must be sent to storage controlled independently from the account generating the logs. If a principal with account admin permissions can also delete logs locally, investigative capability is degraded.

The design should:

- Collect control plane audit events from every account.
- Cover sign-ins, API calls, policy changes, and resource changes.
- Send logs to a log archive account or centralized platform.
- Separate permissions for writing, reading, retention, and deleting logs.
- Enable logging for all regions and services in use.
- Protect logs with encryption and access policies.
- Monitor for accounts that stop sending logs.
- Synchronize time and account IDs for event correlation.
- Test log querying and recovery capabilities.
- Preserve evidence when an account is closed.

Do not merely turn on default logging and assume it is sufficient. Verify event types, regions, retention, delivery failures, and permissions to alter configuration.

## 16. Security services and delegated administration

Centralized security services can manage findings, posture, threat detection, vulnerabilities, and policies across multiple accounts. Delegated administration allows a dedicated account to manage services without using the management account for every task.

Review:

- Which account is the delegated administrator?
- Which member accounts are granted administrative visibility?
- Who can enroll or remove an account from centralized services?
- Are findings aggregated across all regions and accounts?
- Are new accounts automatically onboarded?
- Do closed accounts still have active subscriptions or role trusts?
- Which resources or metadata can the security service read?
- Where are logs and findings stored, and who can delete them?

The security account itself must be protected as a privileged asset. If this account is compromised, an attacker could weaken detection or alter configurations across multiple accounts.

## 17. Inter-account network connectivity

Connectivity between accounts can be established via VPC/VNet peering, transit gateways, hub-and-spoke, VPNs, private endpoints, service endpoints, or the public Internet. These connections create east-west access paths.

Map out:

- Source and destination accounts.
- Networks, subnets, and routes.
- Allowed protocols, ports, and services.
- DNS resolution and private zones.
- Firewalls, network policies, and egress.
- Shared network accounts or hubs.
- Owners and connection purposes.
- Logging and exception expiration dates.

Do not assume private connectivity is unconditionally trusted. Workloads in a source account can be compromised; allow connections only to necessary services and ports, authenticate at the application layer, and monitor access.

## 18. Resource sharing and shared services

Some cloud services allow sharing images, snapshots, keys, datasets, secrets, artifacts, networks, or resources between accounts. Inventory both the sharing side and receiving permissions.

Review questions:

- Who can share resources outside the organization?
- Is there any public or cross-tenant sharing?
- Are recipients specified by account ID, group, or wildcard?
- Do shared resources contain sensitive data or credentials?
- Does sharing automatically expire?
- When an account leaves the organization, how are sharing permissions revoked?
- Do audit logs record creation, acceptance, and revocation?
- Are there shared resources with no remaining consumers?

Resource policies and identity policies can jointly determine permissions. Check effective access on both the owner and recipient sides.

## 19. Account lifecycle

Cloud accounts must be managed from request through closure. An account with no active workloads can still hold credentials, trusts, DNS, public endpoints, backups, or data.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Approved --> Provisioning
    Provisioning --> Active
    Active --> Restricted
    Restricted --> Active
    Active --> Closing
    Restricted --> Closing
    Closing --> Closed
    Closed --> [*]
~~~

### 19.1. Account creation

Define purpose, owner, environment, data classification, region, network dependencies, guardrails, and billing. Create via standardized processes and verify baselines before deploying workloads.

### 19.2. Periodic review

Review owners, hierarchy, administrative privileges, trust relationships, public exposure, log delivery, resource sharing, budgets, and exceptions. Accounts with sensitive data or high privileges need a review cadence matched to their risk.

### 19.3. Restricting an account

When compromise or policy violation is suspected, an account can be transitioned to a restricted state per playbook: restricting credentials, egress, or provisioning while preserving logging and investigative capability. Determine business impact and approval procedures before blocking critical resources.

### 19.4. Closing an account

Before closing:

1. Identify owners and remaining active workloads.
2. Inventory data, backups, snapshots, and retention requirements.
3. Identify DNS, certificates, network links, and resource sharing.
4. Revoke users, keys, role trusts, and federation.
5. Migrate or archive logs per policy.
6. Settle billing, contracts, and quotas.
7. Delete resources following an approved procedure.
8. Verify no public endpoints or credentials remain.
9. Close the account via organization controls.
10. Update the inventory and completion evidence.

Do not close an account simply because no compute instances are running. Object storage, databases, backups, DNS, or trust relationships may still exist.

## 20. Multi-cloud and unified governance model

Organizations using multiple providers need a common governance model without assuming provider concepts are strictly equivalent.

Standardize attributes:

- Provider and account identifier.
- Parent organization or tenant.
- Environment and data classification.
- Owner and contact.
- Identity source and emergency access.
- Network connectivity.
- Audit log destination.
- Guardrail profile.
- Billing owner and budget.
- Lifecycle state and review date.

Use a common inventory schema while retaining provider-specific metadata as needed. Map policies by security objective, not merely by feature name. For example, a requirement that "production has no public database endpoints" must be implemented and verified in provider-specific ways on each platform.

## 21. Inter-account attack paths

Cloud accounts can participate in multi-step attack chains. For example:

~~~mermaid
flowchart LR
    A[Compromised developer identity] --> B[Non-production account]
    B --> C[Read shared secret or artifact]
    C --> D[Cross-account trust]
    D --> E[Production workload account]
    E --> F[Access sensitive data]
    E --> G[Attempt to alter audit or security config]
    L[Central log archive] -. records .-> B
    L -. records .-> D
    L -. records .-> E
~~~

Paths to examine:

- Non-production identities with permission to read production secrets.
- Workload accounts able to assume roles in shared service accounts.
- Shared networks allowing overly broad backend access.
- Untrusted artifacts or images deployed into production.
- Delegated administrators with permissions to modify policies across multiple accounts.
- Compromised management accounts or emergency identities.
- Compromised accounts able to disable logging or security monitoring.
- Legacy accounts retaining trusts after workloads were decommissioned.

Evaluate each edge using policies, trust configurations, network rules, and audit evidence. Do not infer that movement from account A to account B is possible simply because both belong to the same organization.

## 22. Scoped cloud account testing

Testing must verify account inventory, guardrails, trusts, and logging without introducing out-of-scope changes.

### 22.1. Testing matrix

| Case | Check | Expected outcome |
|---|---|---|
| Account inventory | Reconcile organization, billing, and CMDB | No unowned accounts |
| Hierarchy | Verify parent and OU/folder | Account resides in correct policy zone |
| Management access | Review high-privilege principals | Only approved groups hold access |
| Root / break-glass | Inspect MFA status and recovery procedure | Credentials protected and audited |
| Federation | Verify issuer, subject, and audience | Only intended identities receive access |
| Cross-account trust | Read policies and verify allowed principals | Trust narrowed by account and task |
| Guardrails | Test policies in test environment | Prohibited actions are blocked |
| Audit logs | Verify events reach log archive | Logs are complete and cannot be deleted by source account |
| Network links | Reconcile routes and rules | Only approved dependencies connect |
| Lifecycle | Inspect expired experimental accounts | Revoked and closed per process |
| Billing | Inspect budgets and alerts | Owners receive accurate alerts |
| New account | Provision via sandbox process | Baseline applied before workloads |

### 22.2. Testing methodology

- Prioritize read-only inventory and policy review.
- Use organization-controlled test accounts or environments.
- Use test principals with least privilege.
- Evaluate policies with a simulator or dry-run if supported by the provider.
- Do not attempt to disable logging or remove guardrails in production.
- Verify via audit events and actual configurations.
- Record account ID, principal, timestamp, and policy version.
- Stop if out-of-scope permissions or data are discovered.

### 22.3. Safety boundaries

- Do not use real root credentials in routine testing.
- Do not create public resources or open network rules in production to prove exposure.
- Do not read out-of-scope customer data.
- Do not delete accounts, keys, backups, or logs during review activities.
- Do not modify organization policies without change approval.
- Use mock accounts and test data.
- Protect test outputs because account IDs and topology can also be sensitive.

## 23. Logging, metrics, and alerting

An account governance program must monitor both current state and changes over time.

Metrics may include:

- Percentage of accounts with business owners and technical owners.
- Number of accounts outside the hierarchy or not provisioned via vending.
- Number of production accounts shared with non-production.
- Number of principals with organization administrative privileges.
- Number of cross-account trusts without owners or review dates.
- Percentage of accounts delivering complete audit logs.
- Number of accounts missing guardrails or security baselines.
- Number of emergency access events and post-incident review results.
- Number of expired accounts not yet closed.
- Number of public resource or network exposure findings.
- Number of overdue exceptions.
- Cost anomalies by account and service.

Alerts must be tied to owners and remediation actions. For example, newly created out-of-process accounts must be verified; log delivery stoppage must trigger an alert; organization policy changes must be audited and reviewed.

Do not rely on a single metric to conclude an account is secure. An account with an owner and guardrails can still contain public resources or overly broad IAM policies.

## 24. Common mistakes

**Using one account for all environments.** An incident in development can affect production. Separate accounts by trust level and data.

**Creating accounts without an owner.** Findings, billing, and incidents have no responsible party. Assign group owners and contacts from the start.

**Using the management account for workloads.** Workload permissions can propagate across the entire organization. Reserve the management account for governance.

**Treating an account as an absolute isolation boundary.** Cross-account trusts, shared networks, and resource policies create access paths. Inventory inter-account relationships.

**Enabling logging only within the source account.** Account administrative principals can tamper with local logs. Ship logs to an independent archive.

**Allowing uncontrolled manual account creation.** Out-of-inventory accounts may lack guardrails and monitoring. Use account vending and drift detection.

**Sharing root or break-glass credentials.** Difficult to trace and revoke. Protect emergency access under an audited process.

**Believing a billing boundary is a security boundary.** Grouping invoices does not create isolation. Design separate accounts and policies by risk.

**Not reviewing decommissioned accounts.** Credentials, backups, DNS, and trusts may persist. Use a lifecycle and retirement checklist.

**Applying the exact same policy to every account.** Sandboxes, production, and security accounts have different needs. Use appropriate profiles while keeping mandatory baselines.

## 25. Cloud account review checklist

- [ ] Inventoried accounts, subscriptions, or projects across all organizations and tenants.
- [ ] Every account has an ID, provider, parent, and environment.
- [ ] Business owner, technical owner, security contact, and billing owner are clear.
- [ ] Production, non-production, and sandbox are separated according to risk.
- [ ] Account hierarchy and landing zone are documented.
- [ ] Management account does not run routine application workloads.
- [ ] Root and break-glass access have MFA, recovery controls, and auditing.
- [ ] Federation uses restricted issuers, subjects, and audiences.
- [ ] Cross-account trusts have owners, scopes, and review dates.
- [ ] Organization-level guardrails are applied and tested.
- [ ] New accounts go through account vending or an approval process.
- [ ] Audit logs are shipped to an independent storage location.
- [ ] Security delegated administration has a clear scope.
- [ ] Inter-account network connectivity is inventoried.
- [ ] Resource sharing is restricted and reviewed.
- [ ] Budgets, quotas, and alerts are tied to owners.
- [ ] Account lifecycle defines states and closure criteria.
- [ ] Out-of-process accounts are detected and investigated.
- [ ] Read-only testing and guardrail evidence exist.
- [ ] Changes to hierarchy, identity, trust, or logging trigger a review.

## 26. Expected deliverables

A cloud account review should produce:

1. **Cloud account inventory:** ID, provider, hierarchy, environment, owner, data classification, and lifecycle.
2. **Account hierarchy map:** organization, tenant, management groups, OUs, folders, and accounts.
3. **Isolation decision record:** rationale for separating or grouping accounts based on blast radius and dependencies.
4. **Ownership matrix:** business, technical, security, billing, and organization owners.
5. **Privileged access register:** management access, root, emergency principals, and recovery controls.
6. **Trust relationship map:** federation, cross-account access, and shared services.
7. **Guardrail baseline:** mandatory policies, exceptions, and verification methods.
8. **Landing zone record:** account vending, logging, network, identity, and security onboarding.
9. **Audit and monitoring plan:** event coverage, log archive, alerts, and owners.
10. **Lifecycle register:** requested, active, restricted, closing, and closed.
11. **Test evidence:** account, principal, policy, timestamp, and outcome.
12. **Remediation backlog:** orphan accounts, broad trusts, missing logs, guardrail gaps, and out-of-process accounts.

Deliverables must link accounts to workloads, identities, networks, data, owners, and policies. As the organization adds new providers or accounts, the team can apply the same governance objectives while verifying platform-specific differences.

The cloud account is one of the foundational layers determining the blast radius of a cloud incident. When accounts are partitioned by risk, have clear ownership, protect administrative privileges, constrain trusts, and consistently enforce guardrails and audit logging, an organization can operate cloud at scale while maintaining control over critical access paths and changes.
