# Resource ownership

A cloud platform can contain hundreds of accounts, subscriptions, projects, networks, virtual machines, databases, buckets, clusters, workloads, and managed services. Resources can be created automatically by pipelines, provisioned by development teams in minutes, or provided by vendors. When accountability for each resource is unclear, an organization struggles to know who approves usage, who protects the data, who handles alerts, who pays the costs, and who decides when a resource is no longer needed.

**Resource ownership** is the clear identification of an individual or role accountable in a business capacity for the purpose, scope, risk, and lifecycle of cloud/platform resources, alongside assigning operational, technical administration, security, financial, and monitoring roles so resources are used as intended and controlled throughout their lifecycle.

In the SECURITY_GOVERNANCE_RISK module, resource ownership is a governance mechanism linking technology assets with service owners, data, risks, controls, and evidence. Ownership must be clear from resource proposal and creation through modification, transfer, decommissioning, and deletion. A resource without a clear owner often becomes a blind spot for security, cost, compliance, and resilience.

## 1. What is resource ownership?

Resource ownership is accountability for a resource or group of resources within a defined scope. The owner must ensure the resource has a valid purpose, an accountable party, appropriate classification, risk-based protection, a budget, and proper disposal when no longer required.

In the cloud, resources can include:

- Cloud accounts, organizations, tenants, subscriptions, projects, or resource groups.
- Virtual machines, containers, Kubernetes clusters, node pools, and workloads.
- Networks, subnets, firewalls, load balancers, gateways, and private connections.
- Object storage, block storage, file shares, databases, and data warehouses.
- Identity services, encryption keys, secrets, certificates, and service accounts.
- Logging, monitoring, backup, recovery, and security services.
- APIs, serverless functions, queues, messaging, and integration services.
- Shared platform resources used by multiple teams or multiple products.

An owner may be accountable for a single resource, a service, or a group of resources managed as a unit. The granularity of ownership must be clear enough for decision-making, incident handling, and cost tracking. Not every minor technical component needs a different owner; resources sharing the same purpose and accountability can be managed under one service owner with specific metadata and boundaries.

## 2. Why must cloud resources have assigned owners?

The cloud allows rapid creation and modification of resources. If provisioning velocity outpaces governance, an organization can accumulate resources with unclear purposes, unreviewed privileged accounts, data with no accountable owner, or services continuing to run after a project ends.

Resource ownership helps to:

1. **Clarify accountability:** know who holds business accountability, who operates, and who holds approval authority.
2. **Control security:** identify who handles alerts, vulnerabilities, access permissions, and incidents involving the resource.
3. **Protect data:** identify the Data Owner, classification level, usage purpose, and retention requirements.
4. **Manage costs:** tie consumption to the accountable business unit, product, project, or cost center.
5. **Meet compliance:** trace resource scope, owners, data locations, controls, and evidence.
6. **Maintain continuity:** identify who decides availability levels, backups, RTO/RPO, and recovery.
7. **Prevent orphaned resources:** detect resources that no longer have an owner or purpose.
8. **Support change and retirement:** know who confirms impacts when migrating environments, changing services, or deleting resources.
9. **Improve auditability:** provide records of creation, usage, modification, and decommissioning decisions.

When ownership is unclear, teams often assume another team will handle it. During an incident, finding the authorized decision-maker can be delayed; when costs arise, no unit claims responsibility; when data needs deletion, nobody knows who can approve it.

## 3. Distinguishing owner, custodian, operator, and approver

A common mistake is treating the resource creator, cloud administrator, and owner as the same role. These roles can be distinct.

| Role | Primary responsibility | Example |
|---|---|---|
| Business/Service Owner | Business accountability for purpose, outcomes, risks, service levels, and lifecycle | Owner of the payment service |
| Resource Owner | Accountable for resources or resource groups in assigned scope; ensures valid purpose and owner | Owner of the cloud project or database supporting a service |
| Data Owner | Business accountability for data, classification, purpose, usage rights, and retention | Owner of customer data |
| Technical Custodian | Technical administration, configuration, storage, backup, and maintenance per requirements | Cloud Operations team managing the cluster |
| Operator | Executes delegated operational tasks | Engineer deploying workloads per runbook |
| Security Owner/Advisor | Defines security requirements, monitors risks, and advises on controls | Cloud Security or Security Architecture |
| Cost/FinOps Owner | Tracks budgets, allocates, and optimizes costs | FinOps or cost center manager |
| Approver/Change Authority | Approves provisioning, changes, or exceptions per authority | Service owner or change advisory board |

In smaller organizations, one person may hold multiple roles. However, segregation of duties is needed for critical decisions such as granting privileged access, approving exceptions, modifying security settings, and deleting data. Resource operators do not automatically hold authority to decide business purpose or accept risks on behalf of the owner.

## 4. Ownership in the cloud shared responsibility model

Cloud providers and customers share security responsibilities by service type. Specific boundaries vary across IaaS, PaaS, SaaS, and individual providers. Resource ownership must specify which part is managed by the provider, which belongs to the organization, and which requires coordination.

| Model | Provider is typically responsible for | Customer is typically responsible for |
|---|---|---|
| IaaS | Physical facilities, data centers, underlying infrastructure, and virtualization layer per service | Guest OS, network configuration, applications, data, identities, and access permissions |
| PaaS | Underlying infrastructure, managed OS or runtime per service | Applications, data, service configuration, customer identities, and access permissions |
| SaaS | Application and most of the operational platform within service scope | Users, access permissions, tenant configuration, data, integrations, and service usage |

This is a general model. Actual boundaries must be verified in the provider's service documentation, contracts, responsibility matrices, and support terms.

For example, a SaaS provider may operate the infrastructure and patch the application, but the organization must still manage who gets accounts, what data is uploaded, sharing settings, authentication, retention, and access termination processes. Subscribing to a service does not transfer full accountability for data governance and risk.

## 5. Ownership levels in cloud/platform structures

Cloud resources are usually organized across multiple tiers. Ownership must be established high enough for holistic governance and low enough to execute specific tasks.

An illustrative structure:

```text
Cloud Organization / Tenant
        │
        ├── Management Group / Folder
        │       │
        │       ├── Account / Subscription / Project
        │       │       │
        │       │       ├── Network / Security Boundary
        │       │       ├── Compute / Kubernetes
        │       │       ├── Database / Storage
        │       │       └── Application / Workload
        │       │
        │       └── Shared Platform Services
        │
        └── Organization-wide Identity / Logging / Policy
```

At the organization level, owners are needed for the tenant or organization, foundational policies, shared identity, and logging. At the account/subscription/project level, units accountable for cost, purpose, and scope must be defined. At the workload or dataset level, service owners, data owners, and operators must be identified.

Do not assume hierarchical structures are identical across providers. Terms like account, subscription, project, folder, organization, or resource group have distinct technical meanings. When building an ownership model, map each platform's actual structure into a common organizational governance model.

## 6. Defining scope and ownership management units

Before assigning owners, determine which resources are managed independently and which belong to a larger service or platform.

Questions to answer:

- Which product, process, or service does the resource support?
- What data does the resource process and at what classification level?
- Is it a shared resource used by multiple teams?
- Who decides business purpose and business changes?
- Who handles technical operations and alerts?
- Who is accountable for the budget and cost center?
- Does the resource depend on external providers or services?
- When the owner leaves the organization or changes roles, who takes over?
- When the service retires, is the resource transferred or deleted?

### 6.1. Shared resources

A network hub, identity platform, logging service, or Kubernetes cluster may serve multiple products. This requires a platform owner accountable overall, alongside service owners or tenant owners accountable for their respective workloads and data.

Clearly delineate responsibilities for baseline configuration, authorization, shared costs, multi-tenant changes, backups, monitoring, and incident handling. Avoid assigning multiple equal owners without designating who makes the final decision.

### 6.2. Temporary resources

Resources for testing, experimentation, or short-lived pipelines still require an identifiable owner or traceable workload identity. Attach lifespan, purpose, environment, accountable party, and automated reclamation mechanisms. "Temporary" does not mean bypassing access, data, and cost controls.

## 7. Resource tagging and ownership metadata

Tagging attaches structured metadata to resources to support identification, cost allocation, security governance, and automation. Tags do not create ownership on their own if values are unverified or lack maintenance processes.

A minimum tag set may include:

| Tag/metadata | Purpose | Example value |
|---|---|---|
| `owner` | Accountable person or team | `team-payments` |
| `service` | Supported service or product | `payment-api` |
| `environment` | Operating environment | `prod`, `test`, `dev` |
| `cost_center` | Cost-bearing unit | `CC-240` |
| `data_classification` | Data classification level | `confidential` |
| `criticality` | Criticality level | `high` |
| `managed_by` | Managing team or system | `platform-ops` |
| `created_by` | Creating person or pipeline | `pipeline-release` |
| `created_at` | Creation timestamp | Timestamp per organizational standard |
| `expiry_date` | Expiration date for temporary resources | Date in uniform format |
| `lifecycle_status` | Lifecycle status | `active`, `retiring`, `decommissioned` |
| `data_residency` | Data region/requirement if applicable | Region code per internal taxonomy |

Tag names and value sets must be standardized. Use allowed value catalogs, automated validation, and avoid storing personal information or secrets in tags. Avoid using a personal email or employee name as the sole owner if a stable group or role can be used alongside current contacts in a management system.

### 7.1. Mandatory tags and automated validation

Organizations can define mandatory tags by resource type or environment. Policy engines or pipelines can reject production resource creation when owner, service, environment, or classification is missing. For provider-created resources or services that do not support tags, provide alternative metadata mechanisms in the inventory.

### 7.2. Metadata quality verification

Do not just check whether a tag exists. Verify that the owner is still active, the service ID is valid, the cost center is current, the expiration date is valid, and the classification is appropriate. Incorrect or outdated tags can make cost and security reports misleading.

## 8. Process for assigning ownership upon resource provisioning

Ownership must be established before or at the time a resource is created. A standard workflow may include:

1. **Proposal:** requester states purpose, service, environment, data, duration, and resource needs.
2. **Owner identification:** designate Business/Service Owner, Resource Owner, Data Owner if data is involved, and Technical Custodian.
3. **Assessment:** review criticality, data classification, risks, location, connectivity, costs, and compliance obligations.
4. **Approval:** authorized approver approves based on resource type, environment, and risk level.
5. **Provisioning:** create resources through standard processes, controlled accounts/projects, and appropriate baseline configurations.
6. **Metadata attachment:** apply tags, service ID, cost center, owner, classification, and duration.
7. **Registration:** update cloud inventory, CMDB, or service catalog.
8. **Verification:** verify permissions, logging, backup, monitoring, and policy compliance.
9. **Handover:** confirm owner and custodian accept operational accountability.
10. **Tracking:** place the resource on periodic review schedules for access, cost, risk, and lifecycle.

If an owner cannot be identified, the resource should not enter production operation. Emergency provisioning cases must use a time-bound exception mechanism with a sponsor, compensating controls, and a schedule to designate the formal owner.

## 9. RACI responsibility matrix

RACI distinguishes who performs (Responsible), who holds final accountability (Accountable), who is consulted (Consulted), and who is informed (Informed). Each activity should have one clear Accountable role.

Illustrative example:

| Activity | Service Owner | Resource Owner | Platform Ops | Security | FinOps | Change Authority |
|---|---|---|---|---|---|---|
| Define service purpose | A | R | C | C | C | I |
| Assign owner and metadata | C | A/R | R | C | C | I |
| Approve provisioning | A | R | C | C | C | A* |
| Operations and maintenance | I | A | R | C | I | I |
| Security configuration review | C | A | R | R/C | I | I |
| Cost tracking | C | A | C | I | R | I |
| Approve major changes | A | R | R | C | C | A* |
| Retire and delete resources | A | R | R | C | C | C |

`A*` depends on the delegation model; the organization must designate a single final Accountable role for each decision, avoiding two A roles for the same activity. The table is a design example, not a default assignment.

## 10. Ownership and identity/access management

Owners must ensure access to resources aligns with responsibilities and is reviewed. Accounts with cloud administrative privileges can create, modify, or delete many resources, so these privileges require strict control.

Principles:

- Grant permissions by role and least privilege.
- Prioritize identity groups and functional roles over uncontrolled direct grants.
- Use MFA and strong authentication mechanisms per policy.
- Separate business owner roles from technical administrative privileges where appropriate.
- Restrict shared accounts; use traceable individual identities or workload identities.
- Manage privileged access through approval workflows, time limits, and monitoring.
- Review permissions when owners change roles, personnel leave, or services change.
- Record provider access permissions and support accounts.

A Resource Owner does not need admin privileges to fulfill their responsibilities. The owner can approve purpose, risk, and changes; Platform Ops executes configurations; Security checks requirements and monitors. This separation reduces the risk of a single individual deciding and performing every sensitive operation.

## 11. Ownership and resource security governance

Owners are accountable for ensuring resources are brought into appropriate security management systems. Technical execution may be performed by custodians or platform teams, but accountability must be clear.

Areas requiring assignment:

### 11.1. Secure configuration

Define applicable baselines, verifiers, exceptions, and remediation deadlines. Resources must be configured per organizational standards and checked periodically or continuously.

### 11.2. Vulnerabilities and patching

Owners must know which resources belong to their services, criticality, vulnerability remediation SLAs, and who deploys patches. Platform Ops may execute patching, but service owners must coordinate impact assessments and deployment windows.

### 11.3. Logging and monitoring

Define which logs must be collected, storage locations, retention, alert handlers, and escalation paths. Owners must ensure critical resources are integrated into monitoring.

### 11.4. Backup and recovery

Owners define data protection levels, RTO/RPO, backup frequency, and restore testing requirements. Custodians implement technical execution; owners confirm test results meet service objectives.

### 11.5. Encryption and key management

Define data classification, encryption requirements, key usage permissions, key lifecycle, and exception approvers. Keys should not have unclear accountability or depend on an individual account without a handover plan.

### 11.6. Incidents and response

When a resource triggers alerts or is compromised, it must be clear who has authority to isolate, who assesses business impact, who notifies customers, and who preserves evidence. Owners must be reachable via on-call rosters and defined escalation mechanisms.

## 12. Ownership and cost governance (FinOps)

Every consumed cloud resource incurs costs: compute, storage, network egress, licenses, managed services, log ingestion, or backups. Without linking to services and cost centers, an organization struggles to allocate and optimize costs.

Resource ownership supports FinOps by:

- Linking resources to services, products, projects, teams, and cost centers.
- Identifying who reviews budgets and cost variances.
- Setting budgets, quotas, alerts, and usage limits.
- Tracking idle, oversized, or duplicate resources.
- Determining who decides to shut down, rightsize, or delete resources.
- Allocating shared resource costs by transparent rules.
- Tying optimization accountability to service owners and engineering teams.

### 12.1. Shared resource cost allocation

A logging platform or network hub can serve multiple services. Organizations must choose an appropriate allocation method such as measured usage, workload count, fixed percentages, or showback/chargeback models. Rules must be published and consistent so owners understand actual costs.

### 12.2. Budget accountability

Owners do not necessarily operate billing tools directly. However, they are accountable for reviewing budgets, explaining variances, deciding priorities, and approving threshold overages. FinOps provides data and methodology; owners make business decisions within their authority.

## 13. Ownership in Infrastructure as Code and self-service platforms

Infrastructure as Code (IaC) defines and deploys resources using code. Self-service platforms help product teams create resources without step-by-step manual intervention. This makes ownership metadata and guardrails even more critical.

Recommended controls:

- Standard modules/templates with mandatory owner, service, environment, classification, and cost center fields.
- Pipelines authenticating requesters, deployment permissions, and approved repositories.
- Policy-as-code checking regions, network exposure, encryption, logging, and tags.
- Rejecting or isolating resources missing owners or violating policies.
- Recording commits, pipeline runs, actors, timestamps, and deployment status.
- Module version control and template change procedures.
- Reviewing drift between actual state and declarative configuration.
- Ensuring owners remain preserved when resources are recreated or replaced.

Avoid hardcoding usernames or secrets in templates. Ownership metadata should use stable team identifiers or service codes; current owner rosters are managed in appropriate systems.

### 13.1. Declarative structure example

Illustrative YAML showing metadata fields in an infrastructure definition:

```yaml
metadata:
  owner: team-payments
  service: payment-api
  environment: production
  cost_center: CC-240
  data_classification: confidential
  criticality: high
  managed_by: platform-ops
  review_date: 2027-03-31
```

This is an illustrative example, not a universal schema for all cloud providers. Organizations must standardize field names and metadata attachment mechanisms according to the platforms in use.

## 14. Ownership of shared resources and platforms

Cloud platforms commonly include shared resources such as identity, network connectivity, DNS, logging, monitoring, secrets, container registries, CI/CD runners, and policy engines. These resources can impact multiple services.

The responsibility model should distinguish:

- **Platform Owner:** accountable for objectives, roadmap, risks, and service levels of the shared platform.
- **Platform Operations:** implements, configures, maintains, backs up, and handles technical incidents.
- **Tenant/Workload Owner:** accountable for configurations, data, and applications within the tenant/workload scope.
- **Security Governance:** defines baselines, verifies policies, and tracks shared risks.
- **Service Owner:** identifies dependency levels and impacts if the shared platform is disrupted.

For wide-impact changes, establish notification mechanisms, impact assessments, deployment schedules, and rollbacks. Do not allow platform teams to independently make changes that break business requirements or tenant obligations without coordination processes.

## 15. Managing orphaned resources and invalid owners

An orphaned resource is a resource that no longer has a valid owner, clear purpose, or link to an active service. Orphaned resources may still consume costs, hold data, or create an attack surface.

Common scenarios:

- A project team finishes, but VMs, buckets, or databases remain.
- An employee creates personal resources and leaves the organization.
- A subscription or project has no confirmed owner.
- Resources created automatically by pipelines lack metadata.
- A workload migrated to a new platform, but the old version was never retired.
- Expired trial resources still expose public addresses or hold data.

### 15.1. Detecting orphaned resources

Detection methods include:

- Owner or service tags are missing, invalid, or no longer exist.
- Resources have had no activity for a defined period.
- Costs increase without an owner explaining why.
- Unable to link to CMDB, service catalog, or active projects.
- Owner fails to respond after multiple verification attempts.
- Resources have expired tags or closed project statuses.

Do not automatically delete resources based solely on low utilization. An inactive resource could be a backup, DR site, archive, or critical standby system.

### 15.2. Handling process

1. Detect and record suspected orphaned resources.
2. Gather metadata, dependency relationships, data, and costs.
3. Search for owners via service catalog, CMDB, pipelines, cost centers, and team directories.
4. Send confirmation requests per workflow and deadline.
5. Assess risks of retaining, transferring, or deleting.
6. If needed, isolate or restrict access per approval to reduce risk.
7. Transfer to a new owner or approve resource decommissioning.
8. Back up/export necessary data and confirm legal hold/retention.
9. Delete per procedure, verify results, and update inventory.
10. Retain evidence, final costs, and approver records.

## 16. Ownership handover during staff or organizational changes

Ownership can be disrupted when employees leave, change teams, services change owners, companies restructure, or vendors change. Organizations need a proactive handover process.

A handover process should include:

- Identifying resources and services owned by the departing person.
- Confirming the new owner and backup designee.
- Transferring documentation, architectures, runbooks, budgets, and open risks.
- Reviewing administrative privileges, service accounts, secrets, and keys.
- Updating tags, CMDB, service catalogs, on-call schedules, and contact lists.
- Confirming backup, monitoring, incident, and vendor responsibilities.
- Revoking the previous owner's permissions per IAM procedures.
- Recording effective dates and handover approvers.

Do not just update the owner field in tags without reviewing permissions and operational responsibilities. Conversely, changing access permissions without updating the owner can cause alerts and decisions to still route to the former owner.

## 17. Ownership in multi-cloud and hybrid environments

Organizations may use multiple cloud providers, private data centers, and SaaS services. Each platform has different resource structures, inventory tools, tags, and IAM mechanisms.

For unified governance, organizations must:

1. Build a common taxonomy for owner, service, environment, classification, criticality, and cost center.
2. Map common metadata fields to each platform's tags/labels.
3. Maintain an aggregated inventory with source and sync timestamps.
4. Identify service-level owners and platform-specific technical owners.
5. Manage shared responsibility per specific service.
6. Standardize provisioning, change, handover, and revocation workflows.
7. Track access permissions and support accounts across platforms.
8. Manage costs uniformly by service and cost center.
9. Identify storage locations for data, backups, DR, and data transfer flows.
10. Periodically check discrepancies between the central inventory and source platforms.

Do not force all platforms to use identical tag names if providers have technical limits. Maintain a metadata mapping layer so common reporting and policies continue functioning.

## 18. Ownership and resource lifecycle management

Owners must remain accountable throughout the lifecycle, not only at provisioning time.

| Stage | Ownership responsibility | Typical evidence |
|---|---|---|
| Proposal | Define purpose, service, data, environment, and duration | Provisioning request, business justification |
| Assessment | Identify risks, classification, costs, and compliance requirements | Risk assessment, security review, budget approval |
| Provisioning | Ensure owner, metadata, permissions, and baselines are set | Provisioning record, tags, policy result |
| Operations | Maintain configuration, monitoring, backup, patching, and permissions | Logs, scan reports, access review, restore test |
| Change | Assess impacts, dependencies, and approve | Change record, approval, test evidence |
| Review | Confirm purpose, owner, cost, risk, and permissions remain appropriate | Ownership review, cost review, risk review |
| Handover | Transfer accountability, documentation, and permissions | Handover record, updated inventory |
| Decommissioning | Confirm data, dependencies, retention, and deletion | Decommission approval, deletion evidence |

### 18.1. Periodic ownership reviews

Review frequency should be based on criticality and risk. Production resources, sensitive data, administrative accounts, and shared platforms generally require more frequent verification than short-lived test resources. In addition to scheduled reviews, trigger reviews upon events such as an owner leaving, service changes, incidents, vendor transitions, or compliance changes.

## 19. Managing ownership exceptions

In some cases, an owner cannot be identified immediately—for example, discovering legacy resources or resources created by automated services. Exceptions must be limited and time-bound.

An exception record should document:

- Affected resources and scope.
- Reason an owner cannot be identified or transferred yet.
- Interim sponsor.
- Security, cost, data, and operational risks.
- Compensating controls such as restricting access, isolation, and enhanced monitoring.
- Deadline for identifying the formal owner.
- Approver and escalation conditions.
- Action plan if an owner is not identified on time.

Do not maintain exceptions indefinitely. If no owner is found after the deadline, escalate to decide whether to transfer, suspend, or decommission the resource based on risk and applicable obligations.

## 20. Ownership records and evidence

To demonstrate substantive ownership governance, organizations must retain both identifying information and evidence of fulfilling responsibilities.

A resource ownership register may contain:

| Field | Content |
|---|---|
| Resource ID | Resource identifier from the source platform |
| Resource type | Type of resource |
| Provider/account/project | Provider, tenant, account, subscription, or project |
| Resource name | Technical name and friendly name |
| Business purpose | Business purpose |
| Service/Product ID | Associated service or product |
| Business/Service Owner | Business-accountable role |
| Resource Owner | Designated owner |
| Technical Custodian | Technical operations team |
| Data Owner/classification | Data owner and classification if applicable |
| Environment/criticality | Environment and criticality level |
| Location/region | Deployment region and related requirements |
| Cost center/budget | Cost unit and budget |
| Security baseline | Baseline and compliance status |
| Dependencies | Dependent resources and services |
| Lifecycle/expiry | Status and expiration date |
| Last reviewed | Date, verifier, and review result |
| Evidence references | Requests, approvals, logs, checks, and handover records |

Evidence may include provisioning requests, approval decisions, tags, CMDB records, policy-as-code outputs, access lists, review minutes, cost reports, handover records, and deletion evidence. Tags are supporting data; they do not replace ownership decisions and periodic confirmations.

## 21. Metrics for tracking resource ownership quality

Metrics help detect gaps and evaluate governance effectiveness:

| Metric | Meaning | Usage note |
|---|---|---|
| Percentage of resources with valid owners | Ownership coverage | Owner must remain active and hold appropriate accountability |
| Percentage of resources with service/cost center | Ability to tie resources to purpose and cost | Validate metadata values |
| Percentage of resources with classification | Classification coverage | Pay attention to resources storing logs, backups, and copies |
| Number of orphaned resources | Scale of resources with unclear accountability | Categorize by criticality and data |
| Average time to identify owners | Speed of closing gaps | Track both production and temporary resources |
| On-time ownership review rate | Information maintenance level | Tier by criticality |
| Percentage of departed owners unreplaced | Risk of accountability disruption | Link HR/IAM and handover workflows |
| Percentage of policy-violating resources | Baseline compliance level | Analyze root causes and remediating owners |
| Unallocated resource cost | Degree of lacking cost accountability | Check shared resources and incorrect tags |
| Evidenced decommission rate | Lifecycle closure control level | Include data, backups, and providers |

Metrics require definitions, scopes, sources, frequencies, and escalation thresholds. Avoid targeting 100% simply by assigning one generic group to all resources; ownership must be meaningful with sufficient authority to act.

## 22. Practical example: ownership for a cloud payment service

An enterprise operates a payment service in the cloud. The architecture includes an API gateway, Kubernetes cluster, transaction database, object storage for records, logging system, and key management service. Some components are shared across multiple products.

### 22.1. Defining owners by resource group

| Resource group | Business/Service owner | Custodian | Key responsibilities |
|---|---|---|---|
| API gateway | Payment Service Owner | Platform Networking | API scope, authentication, access limits, and SLA |
| Kubernetes cluster | Platform Owner | Cloud Platform Ops | Cluster configuration, nodes, policies, patching, and base logging |
| Payment workload | Payment Service Owner | Payment Engineering | Application code, secrets, workload configuration, and error handling |
| Transaction database | Payment Data Owner/Service Owner | Database Operations | Classification, data permissions, backup, restore, and retention |
| Object storage | Payment Data Owner | Storage Operations | Bucket permissions, encryption, lifecycle, sharing, and deletion |
| Logging platform | Security/Platform Owner | Observability Team | Collection, retention, access permissions, and log integrity |
| Key management | Security Key Owner | Cloud Security/Platform Ops | Key lifecycle, usage permissions, rotation, and audit trails |

### 22.2. Establishing metadata

Resources are tagged with service ID, owner group, environment, cost center, classification, criticality, and managed_by. For shared resources, record the platform owner and consuming tenants/services; costs are allocated per published rules.

### 22.3. Incident handling

When an anomalous database access alert fires, Security Operations receives and investigates; Database Operations preserves logs and provides technical support; the Payment Service Owner assesses business impact; the Data Owner identifies data types; the Incident Manager coordinates; Legal/Compliance evaluates notification obligations. Pre-assigning roles prevents delays during incidents.

### 22.4. Retiring a workload

When a service version is replaced, the owner confirms the workload no longer serves transactions, checks dependencies, retains necessary records, handles secrets and permissions, deletes old resources, updates inventory, and verifies no unneeded endpoints or copies remain. If data must be retained by obligation, migrate it to an archive with dedicated ownership and retention rather than leaving the old database running indefinitely.

## 23. Common mistakes

- **Treating the resource creator as the owner:** the creator may change teams or merely execute technical requests.
- **Putting only individual names in tags:** lacks backup groups or handover processes when staff change.
- **Owners lacking authority:** the assigned person cannot decide budgets, risks, or required changes.
- **Equating owners with admins:** business ownership does not require full platform administrative privileges.
- **Failing to separate service owner and resource owner:** accountability at the service and technical component levels becomes blurred.
- **Using tags as the sole evidence:** tags can be inaccurate, stale, or unverified.
- **Ignoring shared resources:** unclear who is accountable when changes affect multiple services.
- **Not managing provider ownership:** support accounts and external services hold access permissions without a point of contact.
- **Not attaching costs:** resources are unallocated, causing waste and poor accountability.
- **Not setting expiration dates:** test environments and temporary resources persist.
- **Automatically deleting low-activity resources:** risks accidentally deleting critical backups, DR, or archives.
- **Failing to update after restructuring:** owners in CMDB, tags, and on-call become outdated.
- **Not linking ownership to incidents:** response teams waste time searching for decision-makers.
- **No exception workflow:** ownerless resources are kept indefinitely.

## 24. Self-check exercise

An organization discovers many resources in its cloud tenant lacking owner tags. Several VMs have been inactive for 90 days; a bucket storing security logs lacks a service ID; a production database was created by a departed employee; a shared Kubernetes cluster serves three products, but only the infrastructure team is listed as owner. Cloud costs are rising rapidly without being allocated to business units.

Propose a plan to improve resource ownership:

1. Categorize issues by risk level and resource type.
2. Identify information to gather to find valid owners.
3. Propose a mandatory metadata set and automated validation methods.
4. Delineate roles for the shared cluster and the three workloads.
5. Propose a process for handling the ownerless production database.
6. State conditions before acting on the inactive VMs.
7. Propose cost allocation methods and tracking metrics.

**Suggested answer:**

- The ownerless production database and security log bucket require high priority because they may involve data, investigations, and continuity. The shared cluster requires clarifying the platform owner and individual service owners. Inactive VMs require verifying their role before stopping/deleting.
- Query service catalogs, CMDB, projects, pipelines, cost centers, approvers, creation logs, network relationships, data, and change histories. Do not rely solely on the creator's name.
- Metadata can include owner group, service ID, environment, cost center, classification, criticality, managed_by, created_at, and expiry_date. Pipelines/policies validate allowed values and reject production resources missing mandatory fields.
- The Platform Owner is accountable for the cluster, baseline configuration, and shared changes; each Service Owner is accountable for their respective workload, data, purpose, and costs; Platform Ops handles technical operations.
- For the database, identify service and data owners, permissions, backups, retention, alerts, dependencies, and risks. Assign an interim owner if needed, conduct formal handover, or plan approved decommissioning.
- Before handling VMs, verify whether they are DR, batch, archive, or standby resources; check owner, dependencies, data, backups, usage history, and approvals. Try monitored stopping before deletion if appropriate.
- Allocate costs by service/cost center with specific rules for the shared cluster. Track valid owner rates, orphaned resources, unallocated costs, on-time reviews, and evidenced decommissions.

Do not delete resources solely because they lack tags or recent activity. Verify purpose, dependencies, data, and obligations before deciding.

## 25. Connecting resource ownership to the risk governance lifecycle

Resource ownership is the mechanism that anchors accountability onto cloud/platform assets. The owner defines purpose and scope; the organization assesses risks, classifies data, and assigns controls and permissions; resources are provisioned and operated; changes, costs, alerts, and evidence are tracked; when the owner or purpose changes, accountability is handed over or the resource is retired.

```text
Propose resource and purpose
              ↓
Identify owner / custodian / approver
              ↓
Assess risks, data, cost, and obligations
              ↓
Approve, provision, and attach metadata
              ↓
Operate, secure, monitor, and optimize
              ↓
Review owner, permissions, cost, and lifecycle
              ↓
Controlled handover / retirement / deletion
              ↓
Retain evidence and update inventory
```

A strong resource ownership model must show what purpose a resource exists to serve, who holds ultimate accountability, who operates it, what data is processed, who owns the risks and costs, and who decides when the resource must change or retire. When this information is maintained throughout the lifecycle, organizations can govern cloud/platform environments more clearly, reduce orphaned resources, and improve security, compliance, cost control, and accountability.
