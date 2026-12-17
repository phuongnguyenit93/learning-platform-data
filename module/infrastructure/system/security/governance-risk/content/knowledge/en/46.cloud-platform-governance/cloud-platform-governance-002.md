# Account and subscription policy

An account and subscription policy is a set of principles, standards, technical rules, and processes governing how an organization creates, configures, authorizes, uses, monitors, modifies, and closes resource management units on cloud platforms. This policy defines accountability boundaries, access permissions, data scope, networking, security, cost, and compliance for each cloud account, subscription, or project.

Cloud providers use different terminology and structures. In AWS, an account is an administrative boundary commonly used to separate workloads, environments, or business units. In Microsoft Azure, a subscription is a unit for managing resources, access permissions, and billing under a tenant, and can be organized via management groups. In Google Cloud, a project is the fundamental unit for enabling services, linking billing, and applying many policies; projects typically reside within folders and an organization. These concepts serve similar purposes in some respects but are not completely equivalent.

In the **SECURITY_GOVERNANCE_RISK** module, the account and subscription policy translates risk appetite, security requirements, and compliance obligations into guardrails applied immediately upon provisioning cloud environments. The policy must clarify who owns the account/subscription, which workloads are permitted, what data is processed, which regions are used, what permissions are granted, which logs must be retained, which costs are tracked, and what conditions must be met before putting resources into operation.

## 1. Objectives and scope

A cloud account or subscription is a critical boundary for managing resources, identities, policies, costs, and accountability. A well-designed structure limits blast radius during incidents, isolates workloads, applies policies consistently, and clarifies cost allocation.

The account and subscription policy aims to:

- define a cloud organizational structure suited to the business model and risk profile;
- separate workloads, environments, and data domains as needed;
- govern how accounts/subscriptions are created, named, tagged, and owned;
- control identities, administrative permissions, and service accounts;
- apply guardrails for regions, services, networking, encryption, and configurations;
- standardize logging, monitoring, security posture, and evidence;
- manage budgets, costs, quotas, and resource limits;
- establish exception and risk acceptance processes;
- manage the lifecycle from provisioning request to closure or handover;
- ensure changes and deviations are detected, handled, and recorded.

Scope may include public cloud, private cloud, hybrid cloud, multi-cloud, sandbox, shared services, production, development, test, disaster recovery, and any subscriptions/projects/accounts owned or managed by the organization.

## 2. Terminology and structure by provider

Do not use a single generic term and assume providers share identical structures. When building multi-cloud policies, describe neutral concepts and map them to the specific objects of each platform.

| Platform | Commonly governed unit | Common top-level structure | Governance mechanisms |
|---|---|---|---|
| AWS | Account | AWS Organization → Organizational Unit (OU) → Account | Service Control Policies (SCP), account settings, IAM, tag policies |
| Microsoft Azure | Subscription | Microsoft Entra tenant → Management Group → Subscription → Resource Group → Resource | Azure Policy, RBAC, management locks, budgets |
| Google Cloud | Project | Organization → Folder → Project → Resource | Organization Policy, IAM, tags, billing account, quotas |

### 2.1. AWS account

An AWS account is a boundary for resource management, IAM, certain security settings, and billing. Multiple accounts can be organized in AWS Organizations and grouped by OUs. SCPs can set maximum effective permission boundaries for principals in member accounts, though they do not directly grant permissions to users or roles.

Separate accounts can be used to isolate production from non-production, segregate workloads with different security requirements, separate shared services, or delineate accountability and cost. Management accounts or payer/billing accounts require special protection because they can impact multiple accounts.

### 2.2. Azure subscription

An Azure subscription is a unit for managing resources, access permissions, and billing. A subscription is associated with one Microsoft Entra tenant at a time and can be placed under a management group to inherit policies, permissions, or governance structures. Resource groups help organize resources within a subscription, but do not replace subscription boundaries when stronger isolation is needed.

Azure Policy can evaluate or enforce rules on resources; Azure RBAC manages permissions to perform actions. Both mechanisms serve different purposes and must be designed together. Management group, subscription owner, and billing administrator roles require tight control.

### 2.3. Google Cloud project

A Google Cloud project is the foundational unit for organizing resources, enabling APIs/services, managing IAM, quotas, and linking billing accounts. Projects can reside within folders and an organization to inherit IAM and Organization Policies. Folders support grouping projects by environment, department, or workload.

Organization Policy sets governance constraints at the organization, folder, or project level using supported constraints. IAM grants permissions to principals on resources. Billing accounts are managed separately and can be linked to multiple projects per permitted models.

### 2.4. Concepts are not completely equivalent

Accounts, subscriptions, and projects can all serve as workload separation units, but isolation capabilities, policy inheritance, access permissions, billing, and quotas differ. When building multi-cloud standards, define the desired governance outcome and then select the corresponding mechanism on each platform. Do not assume controls with similar names share identical scope or effectiveness.

## 3. Design principles for account/subscription structure

A cloud structure must support security, operations, compliance, scalability, and cost control.

1. **Risk-based separation:** workloads with different data, permissions, or criticality need appropriate boundaries.
2. **Limit blast radius:** an incident or misconfiguration in one workload should not easily spread across the entire organization.
3. **Least privilege:** administrative permissions are granted only to required identities and for necessary durations.
4. **Centralized governance, delegated execution:** common guardrails are placed at appropriate levels; workload teams are responsible within their assigned scope.
5. **Controlled automation:** accounts/subscriptions are created from standard processes with repeatable configurations.
6. **Clear ownership:** every management unit has a business owner, technical owner, and cost owner.
7. **Environment separation:** production and non-production are separated by risk level and requirements.
8. **Day-one visibility:** logging, monitoring, billing, and asset inventory are enabled immediately upon provisioning.
9. **Traceability:** names, tags, metadata, decisions, and evidence follow a uniform format.
10. **Lifecycle management:** accounts/subscriptions have statuses, review dates, and closure procedures.
11. **Context-driven evaluation:** avoid creating excessive management units that complicate operations, and avoid lumping all workloads into an inappropriately large boundary.

### 3.1. Choosing separation boundaries

Factors that can determine separating an account/subscription/project:

- production, staging, test, and development environments;
- data classification and security requirements;
- legal entity, jurisdiction, and data residency requirements;
- business unit or service owner;
- criticality and downtime tolerance;
- network or administrative isolation requirements;
- billing model and cost allocation;
- independence of the release lifecycle;
- dependencies and blast radius during incidents;
- audit or customer requirements.

Do not create a separate account for every minor component without commensurate governance benefit. Nor should multiple workloads with different security requirements be grouped into one account merely to minimize account counts.

### 3.2. Production and non-production

Separating production from non-production limits the chance of development accounts, test data, or experimental tools impacting live services. Consider:

- distinct identities and roles;
- test data that is synthetic, mocked, or appropriately masked;
- stricter controls on production access;
- separate network connections and secrets;
- distinct deployment and approval workflows;
- appropriate levels of logging and monitoring;
- not copying production data into less controlled environments without justification.

### 3.3. Shared services

Shared services such as identity federation, DNS, network hubs, logging, security tooling, artifact repositories, and backup platforms require dedicated governance boundaries or appropriate isolation models. Shared services can become concentrated points of risk, so they must have owners, change controls, redundancy, and dedicated access permissions.

## 4. Organization and landing zone model

A landing zone is a pre-configured cloud foundation containing governance, security, networking, identity, logging, and operational components so workloads can deploy to standard. The account/subscription policy is part of the landing zone.

### 4.1. Illustrative logical structure

~~~mermaid
flowchart TB
    ORG[Cloud Organization / Tenant]
    GOV[Governance policies and identity]
    SEC[Security and logging]
    NET[Network and connectivity]
    BILL[Billing and cost management]
    OU1[Production workloads]
    OU2[Non-production workloads]
    OU3[Sandbox and experimentation]
    OU4[Shared services]
    ORG --> GOV
    ORG --> SEC
    ORG --> NET
    ORG --> BILL
    ORG --> OU1
    ORG --> OU2
    ORG --> OU3
    ORG --> OU4
~~~

The diagram illustrates functional groupings, not a mandatory structure for a specific provider. Groupings may be represented as OUs, management groups, folders, accounts, subscriptions, or projects depending on the platform.

### 4.2. Foundational components

- **Identity foundation:** enterprise identity federation, MFA, federation, roles, and provisioning/revocation processes.
- **Organization hierarchy:** OU/management group/folder structure and policy hierarchy.
- **Network foundation:** connectivity, segmentation, ingress/egress, DNS, and private connectivity.
- **Security foundation:** logging, threat detection, security posture, key management, and incident integration.
- **Management foundation:** inventory, configuration, automation, patching, and operational tooling.
- **Cost foundation:** billing accounts, budgets, tags, cost allocation, and quotas.
- **Compliance foundation:** policy baseline, data residency, evidence, and reporting.

### 4.3. Separating management plane and workload plane

The management plane contains control, organization, identity, policy, billing, and administrative tooling components. The workload plane contains business applications, data, and resources. Management plane administrative privileges must be restricted because a change here can impact numerous workloads.

### 4.4. The landing zone must have an owner

The platform team is typically responsible for designing and operating the landing zone. Security/GRC defines requirements and monitors compliance. Workload teams are responsible for configuring and operating within their provisioned scope. The model must clarify who updates baselines, who approves changes, and who handles deviations.

## 5. Account/subscription/project creation policy

Users must not be allowed to arbitrarily create cloud management units using personal accounts or untraceable processes. New creation must follow a standard process checking purpose, owner, scope, data, cost, and baseline configuration.

### 5.1. Pre-creation prerequisites

A provisioning request should include:

- workload, product, or project name;
- business owner and technical owner;
- cost center or cost allocation code;
- environment and criticality;
- data classification;
- legal entity and operating region;
- networking and connectivity requirements;
- security, compliance, and storage requirements;
- expected services, regions, and quotas;
- relevant providers or dependencies;
- expected start date and usage duration;
- approver.

### 5.2. Account vending

Account vending is an automated process for creating and configuring accounts/subscriptions/projects from standard templates. The workflow may:

1. receive requests from a catalog or workflow;
2. authenticate the owner and request authority;
3. check purpose, data classification, and risk;
4. determine the target OU/management group/folder;
5. create the account/subscription/project;
6. link billing and cost center;
7. configure identity, roles, and break-glass access;
8. apply policy baselines;
9. configure networking, logging, monitoring, and security tooling;
10. enable quotas, budgets, tags, and inventory;
11. validate compliance readiness;
12. hand over to the owner and record evidence.

### 5.3. Do not provision directly with personal identities

Root accounts or global owner privileges should not be tied to a single employee. Use organizational identities, federation processes, controlled administrative privileges, and independent recovery mechanisms.

### 5.4. Sandbox environments

Sandboxes can support experimentation but must be constrained:

- budgets and quotas;
- enabled service types;
- permitted regions and data;
- permissions to create Internet-facing resources;
- lifespan;
- access permissions and log retention;
- process to transition workloads to formal environments.

Do not treat sandboxes as security-free zones. Sandboxes can contain secrets, source code, or sensitive data and remain part of the attack surface.

## 6. Naming, tagging, and metadata rules

Names and metadata help identify owners, environments, purposes, costs, and criticality. Conventions must be stable, automation-friendly, and avoid placing sensitive information in resource names.

### 6.1. Naming rules

An account/subscription/project name may include:

- organization or legal entity;
- business unit;
- workload/service;
- environment;
- region or jurisdiction if needed;
- sequence number or identifier.

Illustrative example:

~~~text
<org>-<business>-<workload>-<environment>-<region>-<sequence>
acme-payments-ledger-prod-apac-01
acme-data-analytics-dev-apac-02
~~~

Do not include personal names, customer data, secret information, or sensitive architectural details in names.

### 6.2. Minimum tags and metadata

| Tag/metadata | Purpose |
|---|---|
| Owner | Accountable party |
| BusinessUnit | Business unit |
| CostCenter | Cost allocation |
| Environment | Production, staging, test, development, sandbox |
| Workload | Application/service name |
| DataClassification | Data classification |
| Criticality | Criticality level |
| ComplianceScope | Obligation/audit scope |
| Region/Jurisdiction | Relevant region or jurisdiction |
| CreatedDate | Creation date |
| ExpiryDate | Expiration date for temporary resources |
| ManagedBy | Managing team or platform |
| SupportContact | Support point of contact |

### 6.3. Tag controls

Policies should define mandatory tags, valid values, formats, exemptions, and detection mechanisms for missing tags. Tags are not security boundaries; do not use tags in place of IAM or policy enforcement.

### 6.4. Metadata change management

Owner, cost center, criticality, or data classification can change. Changes must be updated in the authoritative data source and synchronized with billing, inventory, risk registers, and reports.

## 7. Identity and administrative privileges

Identity governance is one of the most critical layers of an account/subscription policy. Cloud administrative privileges can create, delete, share data, modify logging, and disable controls.

### 7.1. Federation and enterprise identity

Prioritize integrating the cloud with enterprise identity systems to:

- centralize authentication and HR lifecycle management;
- enforce MFA;
- revoke access when personnel leave or change roles;
- manage groups and roles by job function;
- log administrative activities;
- reduce unmanaged local accounts.

Root or emergency accounts must be managed separately and not used for daily work.

### 7.2. Least privilege and role-based access

Permissions should be granted by job function, resource scope, and duration. Segregate roles:

- organization/platform administrator;
- security administrator;
- network administrator;
- billing administrator;
- workload administrator;
- auditor/read-only reviewer;
- deployment/service identity;
- incident responder.

Do not grant full subscription/account owner privileges to every engineer simply for deployment convenience.

### 7.3. Privileged access management

For privileged permissions, require:

- pre-grant approval;
- temporary access where appropriate;
- MFA and strong authentication;
- session and action logging;
- separation of administrative accounts from standard accounts;
- periodic reviews;
- immediate revocation when no longer needed;
- alerting on anomalous activities.

### 7.4. Break-glass accounts

Break-glass is an emergency access mechanism when primary identity systems are unavailable or during incident recovery. Policies must define:

- activation conditions;
- authorized users;
- credential protection;
- secret storage and control;
- notification and monitoring;
- recording reasons and actions;
- post-use review;
- credential rotation after the event.

Break-glass accounts are not shared daily-use accounts. Periodic testing is required to ensure emergency mechanisms work without creating standing access paths.

### 7.5. Service principals and workload identity

Applications and pipelines require dedicated service identities. Prioritize managed identities, workload identity federation, or secretless mechanisms when supported by the platform. If secrets/keys must be used, require vaults, rotation, minimal scope, and usage monitoring.

### 7.6. Cross-account and cross-subscription permissions

Access between accounts/subscriptions requires a clear purpose, trust relationship, owner, and scope. Do not open broad organization-level permissions merely to simplify integrations. Logs must be reviewed on both the granting and consuming sides.

## 8. Policy guardrails and foundational configuration

Guardrails are rules or mechanisms limiting how resources are created and operated. They can be categorized into preventive, detective, and corrective.

### 8.1. Preventive guardrails

Prevent unauthorized configurations from the outset, for example:

- restrict permitted regions;
- block public storage or public databases outside approved cases;
- require encryption;
- require mandatory tags;
- prohibit unapproved services or SKUs;
- restrict creating administrative accounts;
- require network flows through control points;
- require private endpoints for sensitive services;
- prevent disabling logs or security tooling;
- restrict deployed image or artifact types.

### 8.2. Detective guardrails

Detect deviations after creation or when configurations change:

- detect public resources;
- detect unapproved regions;
- detect overly broad IAM;
- detect disabled logs or missing sources;
- detect misconfigured encryption/key policies;
- detect resources lacking owners/tags;
- detect budget thresholds exceeded;
- detect anomalous changes.

### 8.3. Corrective guardrails

Automate or orchestrate remediation:

- apply tags or route resources into remediation workflows;
- create tickets for owners;
- revoke expired permissions;
- isolate violating resources per playbooks;
- re-enable logging when permitted;
- delete expired temporary resources per procedure;
- apply standard configurations.

Automated remediation requires impact assessment and rollback capability. Do not automatically delete or isolate production resources without defining conditions, owners, and safety mechanisms.

### 8.4. Policy hierarchy

Organization-level policies can set minimum guardrails. OUs/management groups/folders can apply group-level standards. Accounts/subscriptions/projects and workloads can add specific rules, but must not disable mandatory guardrails from higher levels.

### 8.5. Platform-specific mechanisms

| Need | AWS | Azure | Google Cloud |
|---|---|---|---|
| Unit organization | Organizations, OUs, accounts | Management groups, subscriptions | Organization, folders, projects |
| High-level permission limits | SCP | Management group/subscription RBAC boundaries and policy controls per design | Organization Policy and IAM |
| Configuration evaluation | AWS Config and suitable security posture services | Azure Policy and Defender for Cloud | Cloud Asset Inventory, Security Command Center, and Organization Policy |
| Access management | IAM, IAM Identity Center | Microsoft Entra ID, Azure RBAC, PIM | Cloud IAM, workforce/workload identity |
| Cost management | AWS Budgets, Cost Explorer | Azure Cost Management | Cloud Billing budgets and reports |

Service names and functional scope may vary by version, service tier, and configuration. Check provider documentation when designing implementations. This table outlines mechanism categories, not complete configurations.

## 9. Region, data residency, and service policies

Permitted regions must be determined by data, jurisdiction, latency, resilience, service availability, and contractual obligations.

### 9.1. Region allowlist

Policies may:

- define permitted regions for each data classification;
- restrict creating resources in unassessed regions;
- regulate how DR regions are used;
- identify cross-border data transfer requirements;
- require approval when a service is unavailable in standard regions;
- record data processing locations of providers and subprocessors.

Do not treat the resource's region as the sole proof of data location. A service may back up, process metadata, or run its control plane in another region. Check the specific service's documentation and terms.

### 9.2. Service allowlist

Organizations can restrict usable services based on:

- risk level;
- operational and monitoring capability;
- logging and control capability;
- data and compliance requirements;
- cost and support;
- integration capability with the standard platform.

New services must be assessed before broad enablement. They can be tested in a controlled sandbox before being added to the catalog.

### 9.3. Disabling unused services

Unnecessary services should be restricted or disabled by baseline to reduce attack surface and cost. However, dependencies must be assessed before disabling services currently used by workloads.

## 10. Networking and connectivity

Account/subscription policies must define the network model and connectivity management responsibilities.

### 10.1. Segmentation

Segmentation may be based on:

- production/non-production;
- workloads and trust boundaries;
- data classification levels;
- Internet-facing/internal;
- shared services and workloads;
- legal jurisdiction or physical location;
- management systems and business systems.

### 10.2. Ingress and egress

Policies should define:

- permitted entry points;
- WAF, load balancer, and API gateway controls;
- outbound rules and DNS;
- proxies or egress inspection when needed;
- remote administrative access permissions;
- private connectivity;
- approval workflows for public IPs and endpoints.

Do not allow all workloads unrestricted Internet access without assessment. At the same time, overly rigid egress controls can disrupt updates, backups, or integrations; maintain an exception list and management workflow.

### 10.3. Cross-account/subscription connectivity

Hub-and-spoke, transit networks, or private connections enable centralized management, but must define:

- owners of hubs and spokes;
- route propagation;
- network segmentation;
- DNS resolution;
- east-west traffic controls;
- logging and investigation;
- redundancy and failure domains.

### 10.4. Network change governance

Changes to routes, firewalls, peering, private endpoints, or public exposure require appropriate change review. Requests, approvals, test results, deployment logs, and post-change verification must be retained.

## 11. Logging, monitoring, and security posture

Logging and monitoring must be enabled as soon as an account/subscription is created. Configuring them only after workloads enter production creates evidence and detection gaps.

### 11.1. Minimum log sources

Depending on the platform and criticality, required sources may include:

- organization/account/subscription/project administrative activities;
- IAM and role changes;
- sign-ins and authentications;
- policy and configuration changes;
- network activities and flows;
- data access;
- workload and application events;
- key management operations;
- billing and quota changes;
- findings from security tooling.

### 11.2. Log centralization

Logs must be sent to a centralized system with access controls, storage, retention, and alerting. Workload teams should not be able to arbitrarily delete or alter critical governance evidence.

### 11.3. Retention and protection

Retention periods must be based on legal obligations, contracts, investigative needs, costs, and organizational policy. Protect integrity, time synchronization, and retrievability.

### 11.4. Security posture

Policies should require:

- asset inventory;
- configuration assessment;
- vulnerability management;
- threat detection;
- security incident integration;
- key and secrets management;
- backup/restore;
- access reviews;
- policy compliance tracking;
- drift remediation.

### 11.5. New accounts must be monitored from day one

The account vending process must verify log destinations, alerts, security tooling, owners, and contacts before marking an account ready. Do not treat successful account creation as completed onboarding.

## 12. Encryption, key management, and secrets

Account/subscription policies must define data protection standards across storage, transit, and processing layers.

### 12.1. Encryption baseline

- identify data types requiring encryption;
- require secure transport protocols;
- apply encryption at rest based on classification;
- restrict weak encryption configurations;
- manage keys via approved procedures;
- address key rotation and revocation;
- monitor key usage permissions;
- record exceptions.

### 12.2. Customer-managed keys

For workloads requiring customer-managed keys, define the owner, administrative permissions, backup/rotation, recovery, separation of duties, and impact if a key is disabled. Using customer-managed keys does not automatically make data secure if key administrative permissions are too broad or recovery processes are missing.

### 12.3. Secrets

Do not store secrets in source code, images, or public metadata. Prioritize secret managers/vaults, workload identities, and rotation mechanisms. Define which account owns the vault, who is authorized to read secrets, and where access logs are sent.

## 13. Billing, budgets, and cost governance

Cloud costs can escalate rapidly when resources are created without controls. Billing governance must be integrated into the account/subscription policy from the start.

### 13.1. Cost allocation

Each account/subscription/project must be linked to:

- cost center;
- business unit;
- workload;
- owner;
- environment;
- project or product;
- contract code if needed.

### 13.2. Budgets and alerts

Establish budgets by account, subscription, project, workload, or cost center. Alerts should have thresholds, recipients, actions, and handling procedures. Budget alerts are typically notifications and do not always automatically block spending.

### 13.3. Quota and service limit management

Quotas limit resources and protect against unexpected consumption. Organizations must:

- set quotas by environment and criticality;
- monitor utilization levels;
- identify owners requesting increases;
- assess cost and impact;
- approve quota increases;
- review unneeded quotas.

Do not broadly increase quotas solely to work around temporary deployment errors.

### 13.4. Shared services costs

Costs for network hubs, logging, security tooling, and backups can be allocated using transparent rules. Without cost allocation, workloads may remain unaware of actual costs or dispute budget responsibility.

### 13.5. FinOps

FinOps connects engineering, finance, and business to optimize cloud costs. Account policies must support sufficiently accurate cost data, clear owners, consistent tags, forecasting, and review mechanisms. Cost optimization must not degrade security controls or resilience without risk assessment.

## 14. Resource policies, quotas, and technical limits

Beyond organization-level policies, specify which resources may be created and how they are configured.

### 14.1. Resource baseline

A baseline may include:

- permitted service types and SKUs;
- approved images/base images;
- default encryption;
- network exposure;
- logging and diagnostic settings;
- backup and retention;
- tagging;
- access permissions;
- public endpoint restrictions;
- data protection configurations.

### 14.2. Policy as code

Policy as code represents rules as code for review, testing, version control, and consistent deployment. The process requires:

- policy owner;
- repository and branch protection;
- peer review;
- policy testing with valid/invalid samples;
- change approval;
- environment-by-environment deployment;
- outcome monitoring and rollback;
- version history retention.

### 14.3. Preventing drift

Configuration drift occurs when resources diverge from the baseline due to manual changes, automation, or pipeline errors. Drift must be detected, classified, and handled. Not every discrepancy should be automatically remediated; review impact and owner first.

### 14.4. Public resources

Public storage, databases, VMs, endpoints, or services must be controlled. Policies can block by default and require exceptions for cases with a clear purpose, safeguards, and expiration date. Detected public exposures must be handled based on severity and data accessibility.

## 15. Account/subscription lifecycle

Accounts/subscriptions require lifecycle statuses and procedures rather than being created once and left indefinitely.

~~~mermaid
flowchart TD
    A[Provisioning request] --> B[Classification and approval]
    B --> C[Create from landing zone]
    C --> D[Apply baseline and guardrails]
    D --> E[Readiness validation]
    E --> F[Operate and monitor]
    F --> G[Periodic review]
    G --> H{Still needed?}
    H -- Yes --> F
    H -- Owner/scope change --> I[Assess and update]
    I --> F
    H -- No --> J[Close and handle data/resources]
    J --> K[Verify and archive records]
~~~

### 15.1. Request and approval

Requests must state purpose, owner, data, environment, region, cost, quota, and duration. Approval is based on risk level and authority.

### 15.2. Provisioning

Create the management unit from a controlled template. Automatically apply identity, policy, networking, logging, security tooling, billing, and tags.

### 15.3. Readiness validation

Before handover, verify:

- owner and contact;
- billing and cost center;
- policy baseline;
- administrative permissions;
- logging and monitoring;
- security posture;
- networking;
- region and service restrictions;
- budgets and quotas;
- inventory.

### 15.4. Operations and periodic reviews

Review:

- whether the owner is still accurate;
- whether the usage purpose remains valid;
- permissions and roles;
- unused resources;
- policy compliance and drift;
- costs and budgets;
- logs/alerts;
- exceptions and risk acceptances;
- dependencies and data;
- expiration dates.

### 15.5. Changing owner or purpose

When migrating workloads, changing owners, or altering legal entities, regions, or data classifications, assess impacts on permissions, billing, obligations, backups, logs, and contracts. Do not simply change a tag while ignoring related controls.

### 15.6. Closing an account/subscription/project

Before closure:

- confirm the business owner no longer needs it;
- identify resources and dependencies;
- export or archive data that must be retained;
- fulfill retention and legal hold obligations;
- revoke permissions and credentials;
- terminate connections and integrations;
- handle backups/snapshots;
- decommission resources per procedure;
- settle billing and commitments;
- verify logs and evidence to retain;
- update inventory and registers.

Do not close an account simply because no visible workloads remain; snapshots, backups, domains, keys, logs, or contractual obligations may still exist.

## 16. Exception management and risk acceptance

Not every workload can follow the exact same baseline. Some requirements may need exceptions due to technical limits, legacy systems, customer requirements, or service characteristics. Exceptions must be governed with time limits.

### 16.1. Exception record

An exception request must include:

- policy/control for which an exception is requested;
- affected account/subscription/project and resources;
- rationale and objective;
- risks and impacts;
- compensating controls;
- owner;
- approver;
- duration;
- re-evaluation triggers;
- long-term remediation plan;
- evidence and review history.

### 16.2. Authority

High-risk exceptions must be approved at an appropriate level. Requesters should not self-approve. CISO/GRC can assess and advise, but risk acceptance authority must follow the delegation of authority matrix.

### 16.3. Limits of acceptance

Risk acceptance does not replace legal obligations, licenses, or mandatory contractual commitments. If a baseline reflects a mandatory obligation, address it according to the regulation and consult legal/compliance; do not use an internal exception ticket to bypass obligations.

### 16.4. Automatic expiration

Exceptions must have an expiry date and alerting mechanisms. Upon expiration, they must be renewed with re-evaluation, remediated, or terminated per decision. Exceptions must not persist indefinitely.

## 17. Policy and structure change governance

Changes to hierarchy, policies, identities, billing, or networking can impact multiple workloads. A change management process is required.

### 17.1. Changes requiring review

- creating, moving, or deleting OUs/folders/management groups;
- modifying SCPs, Azure Policy, or Organization Policies;
- modifying high-level administrative permissions;
- modifying billing accounts or cost allocation;
- modifying region/service allowlists;
- modifying network hubs, peering, or routing;
- modifying log destinations or retention;
- modifying baseline images or encryption;
- changing account owners or legal entities;
- modifying automation/account vending.

### 17.2. Change process

~~~mermaid
flowchart TD
    A[Change request] --> B[Analyze scope and dependencies]
    B --> C[Assess security, compliance, and cost]
    C --> D[Test policy/automation]
    D --> E[Approve per authority]
    E --> F[Controlled deployment]
    F --> G[Verify impact and drift]
    G --> H[Update documentation and evidence]
~~~

### 17.3. Testing before broad rollout

New policies should be tested in test environments or audit/dry-run mode where supported by the platform. After understanding the impact and resolving false positives, roll out by group or wave. For policies that could block production workloads, prepare a rollback plan and an on-call owner.

## 18. Multi-cloud governance

Enterprises using multiple providers need a common set of principles while allowing implementation using each platform's native mechanisms.

### 18.1. Provider-neutral standards

Common requirements can be defined:

- every cloud unit has an owner and cost owner;
- production workloads are separated from sandboxes;
- enterprise identity and MFA are used;
- privileged access is controlled;
- regions and services are approved;
- logging is centralized;
- encryption and key management follow classification;
- mandatory tags/metadata;
- budgets and quotas;
- time-bound exceptions;
- closure processes and evidence retention.

### 18.2. Platform mapping

Each common requirement needs a mapping:

| Control intent | AWS | Azure | Google Cloud |
|---|---|---|---|
| Workload isolation | Account/OU | Subscription/Management Group | Project/Folder |
| High-level action restrictions | SCP, IAM boundaries, and permission design | Azure Policy, RBAC, and PIM | Organization Policy, IAM |
| Centralized identity | IAM Identity Center/federation | Microsoft Entra ID | Workforce Identity Federation/Cloud IAM |
| Configuration checking | AWS Config, security services | Azure Policy, Defender for Cloud | Asset Inventory, Security Command Center |
| Cost allocation | Cost allocation tags, billing reports | Cost Management, tags | Billing account, labels/tags |

The mapping must document differences in scope, permission inheritance, deny/allow behavior, and technical limits. Do not mark a platform compliant simply because a similarly named service was enabled.

### 18.3. Policy catalog governance

A policy catalog may include:

- neutral control ID;
- control objective;
- addressed risk;
- minimum requirement;
- mapping to each provider;
- validation method;
- evidence;
- owner;
- version and effective date.

### 18.4. Managing cross-platform gaps

If a platform does not support the same control level, define compensating controls, residual risk, and an approver. Do not assume native mechanisms are fully interchangeable across providers.

## 19. Integrating account policy with governance, risk, and compliance

Account/subscription policies must link to other GRC components.

### 19.1. Risk register

Risks may include:

- ownerless accounts;
- overly broad administrative permissions;
- production and non-production sharing boundaries;
- uncontrolled public exposure;
- inappropriate regions;
- uncentralized logs;
- unallocatable billing;
- uncontrolled quotas;
- expired exceptions;
- unused accounts with active credentials/resources.

### 19.2. Control register

Each guardrail should have a control ID, objective, scope, owner, frequency, validation method, evidence, and status. One control can be linked to multiple accounts/subscriptions.

### 19.3. Compliance mapping

Legal, contractual, and standard requirements must map to:

- in-scope accounts/subscriptions;
- data types and regions;
- relevant policies/controls;
- owner;
- evidence;
- exceptions;
- compliance status.

### 19.4. Internal audit and external assurance

Auditors can sample accounts/subscriptions to verify policies are enforced, permissions are appropriate, logging is active, and costs are allocated. External reports can support this, but check scope and period; they do not automatically prove the entire organization is compliant.

## 20. Governance metrics and reporting

Metrics must reflect governance quality and risk, not just account counts.

| Metric | Meaning |
|---|---|
| Owner coverage | Percentage of accounts/subscriptions with business and technical owners |
| Baseline compliance | Percentage of units meeting mandatory baselines |
| Policy drift | Count and age of policy deviations |
| Privileged access review | Percentage of privileged access reviewed on schedule |
| MFA coverage | Percentage of administrative identities using standard MFA |
| Logging coverage | Percentage of units sending sufficient critical logs centrally |
| Region compliance | Percentage of workloads in permitted regions |
| Public exposure | Number of public resources outside valid exceptions |
| Tag completeness | Percentage of units with mandatory tags/metadata |
| Budget coverage | Percentage of accounts/subscriptions with budgets and alert owners |
| Cost variance | Cost variance against forecast/budget |
| Unused accounts | Number of inactive or ownerless units |
| Exception overdue | Number of overdue exceptions |
| Account closure lead time | Time from closure request to verified completion |
| Vending success rate | Percentage provisioned compliant with baseline on the first attempt |

### 20.1. Cloud governance dashboards

Governance reports can be grouped by:

- cloud provider;
- OU/management group/folder;
- business unit;
- workload and environment;
- criticality level;
- data classification;
- region;
- policy status;
- cost and exceptions.

### 20.2. Thresholds and actions

Each KRI/KPI must have an owner, threshold, frequency, and action when breached. For example, a production account missing logs requires priority handling; a subscription exceeding budget requires identifying the cause, forecasting, and making adjustment decisions.

## 21. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Cloud governance board | Approve principles, structures, and critical exceptions |
| Cloud platform team | Build landing zones, account vending, and baselines |
| Cloud account/subscription owner | Accountable for the management unit and coordinating compliance |
| Workload owner | Accountable for application, data, and workload risks |
| Security/CISO | Define guardrails and monitor posture |
| IAM team | Manage federation, roles, MFA, and privileged access |
| Network team | Manage connectivity, segmentation, and traffic controls |
| FinOps/Finance | Manage billing, budgets, forecasts, and cost allocation |
| Legal/Compliance/Privacy | Define obligations, data regions, and compliance requirements |
| Procurement/vendor management | Manage providers, contracts, and dependencies |
| Operations/SRE | Monitor, recover, and operate services |
| Internal audit | Independently evaluate governance design and effectiveness |

### 21.1. Reference RACI

| Activity | Governance board | Platform team | Security/IAM | Workload owner | FinOps | Legal/Compliance |
|---|---|---|---|---|---|---|
| Approve account policy | A | R | C | C | C | C |
| Design hierarchy | A | R | C | C | C | I |
| Provision account/subscription | I | A/R | C | C | C | I |
| Apply security baseline | I | R | A | C | I | C |
| Manage workloads and data | I | C | C | A/R | I | C |
| Budget and cost allocation | I | C | I | R | A | I |
| Security exceptions | A per authority | C | R | R | I | C |
| Compliance reviews | I | R | R | R | C | A |
| Close account/subscription | I | R | C | A | C | C |

RACI must be adjusted to fit the actual organizational structure and delegation of authority matrix.

## 22. Example: account/subscription policy for a financial enterprise

A financial enterprise uses Azure for transaction, reporting, and analytics systems. The organization holds sensitive data, critical production workloads, and multiple development teams.

### 22.1. Structural design

- top-level management group for platform governance;
- dedicated production subscriptions for transaction systems;
- non-production subscriptions for dev/test;
- shared services subscriptions for logging, networking, and security tooling;
- sandbox subscriptions with quotas and expiration;
- partitioning based on data and operational requirements.

### 22.2. Core policies

- every subscription must have an owner, cost center, and criticality;
- administrative access via Entra ID and PIM per procedure;
- MFA required for privileged identities;
- Azure Policy enforces region, tag, encryption, and logging baselines;
- production disallows public storage by default;
- administrative and diagnostic logs sent to a central workspace;
- budgets and alerts attached to cost owners;
- exceptions must have owners, expiry, and approvals;
- subscription closure must verify data, backups, and retention obligations.

### 22.3. Pre-handover checks

The platform team verifies the subscription is placed in the correct management group, policies are applied, owner permissions are restricted, logs are delivered, budgets are configured, and inventory contains metadata. The workload owner confirms data, regions, and intended purpose.

### 22.4. Exception handling

A legacy application that does not yet support private endpoints needs access via a public endpoint. The owner must state the rationale, involved data, compensating controls, IP range, monitoring, duration, and migration plan. Security/GRC evaluates, the authorized approver decides, and the exception is tracked until expiration.

## 23. Example: provisioning an AWS account for a new workload

A development team needs a new AWS account for a data analytics service.

Process:

1. create request with workload, owner, cost center, data classification, and region;
2. assign account to the appropriate OU;
3. approve permissions and budget;
4. create account via account vending workflow;
5. link billing and cost allocation tags;
6. configure federation and roles;
7. apply SCPs and configuration baselines;
8. configure VPC, DNS, egress, and connectivity;
9. enable CloudTrail and send logs to the central repository;
10. configure security posture, alerts, and inventory;
11. set budgets, quotas, and service allowlists;
12. check policy compliance and hand over to the owner.

If the workload processes sensitive data, add assessments for region, key management, data access, retention, backup, and applicable obligations. Do not allow teams to self-create accounts with personal emails and transfer them later.

## 24. Common mistakes

- **Lumping all workloads into one account/subscription:** large blast radius and hard-to-segregate permissions. Design boundaries by risk and responsibility.
- **Creating too many unstandardized accounts:** higher operational and governance overhead. Use a principled separation model.
- **Confusing accounts, subscriptions, and projects as identical:** policies apply to the wrong scope. Map by platform functionality.
- **No owner:** nobody handles alerts, costs, and exceptions. Require owners before provisioning.
- **Granting broad owner privileges:** increases risk of missteps or abuse. Apply least privilege and privileged access management.
- **Using personal accounts as root/admin:** loss of control when personnel leave. Use organizational identities and managed break-glass access.
- **Not separating production and non-production:** test data and permissions can impact live systems. Establish boundaries and data rules.
- **Enabling policies without monitoring:** drift persists for a long time. Pair with detective controls and remediation owners.
- **Preventive policies only:** misconfigurations or out-of-band changes go undetected. Combine preventive, detective, and corrective controls.
- **Treating tags as security controls:** tags do not prevent access. Use IAM and policy enforcement.
- **Not enabling logs from day one:** lack of evidence during incidents. Integrate logging into account vending.
- **Not restricting regions/services:** data and resources can move outside assessed boundaries. Enforce allowlists and exception workflows.
- **Not managing billing and quotas:** unexpected costs occur. Maintain budgets, alerts, and owners.
- **Indefinite exceptions:** baselines erode over time. Require expiry and reviews.
- **Closing accounts too quickly:** loss of data, logs, or required evidence. Follow a decommission checklist.
- **Not reviewing dependencies:** closing an account disrupts other services. Perform dependency mapping.
- **Assuming multi-cloud policies work identically:** ignores inheritance and permission differences. Test mappings per platform.

## 25. Account and subscription policy checklist

Before creation:

- purpose, workload, and owner are identified;
- business unit, cost center, and criticality are assigned;
- data, legal entity, and region are classified;
- hierarchy and boundaries are appropriate;
- required services and quotas are determined;
- security, compliance, and provider requirements are reviewed.

During provisioning:

- account/subscription/project created via controlled workflow;
- identity federation, MFA, and roles configured;
- break-glass managed;
- policy baseline and guardrails applied;
- networking and regions compliant;
- logging, monitoring, and security tooling active;
- tags, inventory, budget, and quotas complete;
- owner confirms handover.

During operations:

- privileged permissions reviewed;
- policy drift and public exposure monitored;
- logs centralized and retained properly;
- budgets, costs, and quotas tracked;
- exceptions time-bound and reviewed;
- structure/policy changes approved;
- owner and purpose remain valid.

During closure:

- workloads and dependencies migrated or terminated;
- data, backups, snapshots, and logs properly handled;
- credentials and permissions revoked;
- billing and commitments settled;
- retention/legal hold obligations met;
- inventory, registers, and records updated;
- closure verified and approved.

## 26. Account/subscription provisioning request template

~~~text
Request ID:
Cloud provider:
Requested unit: Account / Subscription / Project
Business purpose:
Workload / product:
Business owner:
Technical owner:
Cost owner / Cost center:
Environment:
Criticality:
Data classification:
Legal entity / jurisdiction:
Required regions:
Required services:
Network/connectivity:
Identity/access requirements:
Logging/monitoring requirements:
Security/compliance scope:
Supplier/dependencies:
Budget:
Quota:
Start date:
Expiry/review date:
Approver:
Landing zone / hierarchy target:
Provisioning result:
Readiness validation:
Evidence location:
~~~

## 27. Policy quality verification questions

1. Does the policy accurately distinguish accounts, subscriptions, projects, and organizational levels?
2. Do boundaries align with data, criticality, and blast radius?
3. Does every management unit have a business owner, technical owner, and cost owner?
4. Are production and non-production properly separated?
5. Does the account vending process apply baselines from the start?
6. Are identity federation, MFA, and privileged access controlled?
7. Is break-glass protected, monitored, and post-audited?
8. Do regions, services, and network exposure have guardrails?
9. Are logging and security posture enabled and monitored?
10. Do encryption, keys, and secrets have owners and lifecycle processes?
11. Do billing, budgets, quotas, and tags support accountability?
12. Does the policy include preventive, detective, and corrective controls?
13. Do exceptions have justification, owner, approver, expiry, and remediation plans?
14. Are policy and hierarchy changes tested, approved, and recorded?
15. Does the account closure process address data, backups, logs, credentials, and dependencies?
16. Does the multi-cloud mapping account for scope and policy inheritance differences?
17. Is evidence traceable from request through configuration to operational results?

If the answer to any critical requirement is unclear, record the gap, responsible party, and resolution deadline before marking the cloud unit ready.

## Conclusion

Account and subscription policy defines how an organization designs, provisions, protects, monitors, and closes cloud management units. An effective policy must distinguish each provider's structure, design boundaries by risk, attach owners and cost owners, enforce identity and guardrails, control regions/services/networking, enable logging and security posture, manage budgets/quotas, and maintain a controlled lifecycle. Exceptions must have justification, authority, and expiration; changes must be assessed and evidenced. When account vending and policy enforcement are integrated into the landing zone, the organization can scale cloud consistently, limit blast radius, and demonstrate accountability in information security risk governance.
