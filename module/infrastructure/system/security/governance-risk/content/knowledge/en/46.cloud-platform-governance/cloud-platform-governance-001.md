# Cloud governance

Cloud computing enables organizations to deploy infrastructure, platforms, and applications faster, scale resources on demand, and use provider-operated services. However, this rapid pace of change and high degree of self-service also alter how governance operates. A project team can create a cloud account, open a storage service, grant access permissions, or deploy a workload in just a few minutes. Without common rules, an organization can easily end up with resources lacking clear owners, overly broad permissions, data residing outside intended boundaries, hard-to-control costs, and inconsistent configurations.

**Cloud governance** is a system of principles, policies, roles, processes, and control mechanisms that helps an organization use cloud services in alignment with business objectives, risk appetite, information security requirements, compliance obligations, and budget limits. Cloud governance defines who is permitted to use which services, within what scope, under what security conditions, who is accountable, and how the organization tracks outcomes.

In information security risk governance, cloud governance helps control risks arising from using infrastructure and platforms operated by external providers. An organization needs to understand the shared responsibility between provider and customer, design a controlled platform environment, manage identities and data, monitor configurations, maintain resilience, and manage changes. Effective governance requires combining centralized controls with appropriate autonomy for product and engineering teams.

## Learning objectives

After this lesson, learners can:

- Explain the purpose and scope of cloud governance.
- Distinguish cloud service models and deployment models along with their impact on responsibilities.
- Determine the shared responsibility model between the provider and the organization.
- Design a controlled structure for accounts, organizations, networks, and landing zones.
- Establish guardrails for identity, data, configuration, logging, and resources.
- Integrate security, compliance, resilience, and cost management requirements.
- Allocate roles and authorities among the cloud platform, information security, product, and operations teams.
- Manage exceptions, evaluate changes, and monitor control effectiveness.

## 1. What is cloud governance?

Cloud governance defines how an organization makes decisions and controls its use of cloud. It connects business strategy to provider selection, architecture design, workload deployment, data management, operations, and monitoring.

A cloud governance program typically includes:

- **Policies and principles:** specify permitted services, security requirements, data classification, and usage criteria.
- **Organizational model:** identify platform owners, product teams, operations teams, information security, and approval roles.
- **Cloud structure:** organize accounts, subscriptions, projects, folders, tenants, networks, and environments.
- **Guardrails:** technical and procedural rules that prevent or detect inappropriate configurations.
- **Risk management:** assess risks related to services, data, providers, integrations, and changes.
- **Compliance management:** map legal, contractual, and standard requirements to cloud controls.
- **Operations and monitoring:** track configurations, activities, incidents, costs, and control effectiveness.
- **Improvement:** review metrics, findings, exceptions, and changes in the environment.

### 1.1. Objectives of cloud governance

| Objective | Meaning | Example |
|---|---|---|
| Security | Reduce risks of inappropriate access, configuration, or data processing | Require MFA for administrative privileges |
| Compliance | Meet applicable obligations and commitments | Restrict storage locations as required |
| Cost control | Use resources within budget and business value | Tag owner and budget |
| Standardization | Reduce divergence across teams and environments | Use approved landing zone templates and IaC |
| Resilience | Maintain or recover services during incidents | Design backup, failover, and testing |
| Deployment speed | Enable team self-service within safe boundaries | Provision environments via standard templates |
| Accountability | Know who owns, approves, and operates resources | Attach owner, cost center, and service ID |

Cloud governance is not intended to remove all autonomy from engineering teams. Its goal is to set clear boundaries and conditions so teams can deploy rapidly without introducing unrecognized risks.

### 1.2. Governance, management, and operations

| Concept | Focus | Question |
|---|---|---|
| Governance | Direction, policy, authority, and oversight | Who decides what is permitted and by what criteria? |
| Management | Planning, resource allocation, and coordination | How are policies and objectives implemented? |
| Operations | Running, monitoring, incident handling, and change execution | How is the system operating and who handles it? |

These three activities are interconnected. Governance policies define requirements; management translates requirements into plans, processes, and resources; operations executes and produces evidence. Operational results feed back data so leadership can adjust policies.

### 1.3. Scope of governance

Cloud governance must cover the entire cloud usage lifecycle:

1. Identify needs and usage strategy.
2. Select providers, services, and regions.
3. Design account organization and landing zone.
4. Deploy workloads, data, and integrations.
5. Grant permissions and operate services.
6. Monitor security, compliance, cost, and performance.
7. Manage incidents, changes, and exceptions.
8. Re-evaluate, migrate, or terminate services.

## 2. Cloud service models and deployment models

Governance responsibilities depend on the type of service and how the cloud is deployed. The organization must clearly identify which layers the provider manages and which layers the customer must still configure or protect.

### 2.1. Service models

| Model | Provider typically manages | Customer typically manages |
|---|---|---|
| IaaS (Infrastructure as a Service) | Physical infrastructure, hardware, and virtualization layer per the service | Guest operating system, network configuration, applications, data, identities, and many workload controls |
| PaaS (Platform as a Service) | Infrastructure and many platform components such as runtime or managed database services | Application code, data, identities, service configuration, and access permissions |
| SaaS (Software as a Service) | Application and most of the underlying operational platform | Users, data, tenant configuration, sharing, integrations, and usage practices |

This is a general overview. Actual boundaries vary by product, service option, and contract. For example, a managed database service may handle patching the underlying software, while the customer is still responsible for configuring permissions, networking, encryption, backups, or data retention.

### 2.2. Deployment models

- **Public cloud:** infrastructure provided to multiple customers on a service model; resources are isolated using the provider's mechanisms.
- **Private cloud:** a cloud environment dedicated to a single organization or organizational scope.
- **Hybrid cloud:** combining cloud with on-premises environments or private environments.
- **Multi-cloud:** using services from multiple cloud providers.

Each model differs in control, integration, dependencies, cost, and operational capability. Hybrid or multi-cloud is not automatically more secure; they can increase complexity across identity, networking, data, monitoring, and response processes.

### 2.3. Shared responsibility model

The shared responsibility model describes the cloud provider's share of responsibility and the customer's share of responsibility. The provider is generally responsible for protecting the cloud infrastructure within the service scope; the customer is responsible for protecting how it uses the cloud, including identities, data, configurations, and workloads according to the service boundary.

For example:

| Layer | Provider | Customer |
|---|---|---|
| Physical facilities | Data centers, power, physical controls | Evaluate provider assurance and select appropriate services |
| Hardware/virtualization | Maintain and protect the infrastructure layer per the service | Understand service boundaries and configure provisioned resources |
| Operating system | Depends on IaaS/PaaS/SaaS model | With IaaS, typically must patch and configure; managed services may shift part of this to the provider |
| Application | With SaaS, typically operates the underlying application | Configure the application, integrations, and user management |
| Identity | Provide authentication mechanisms and IAM platform | Manage accounts, permissions, MFA, identity federation, and lifecycle |
| Data | Protect underlying storage infrastructure per the service | Classification, purpose, access permissions, encryption, and retention per responsibilities |
| Configuration | Provide service tools and defaults | Establish secure configurations and monitor for drift |

This table should not be treated as a fixed matrix for every provider. Organizations must review service documentation, contracts, certification scope, deployment model, and active configurations to determine actual responsibilities.

### 2.4. Responsibility cannot be fully transferred

Having a provider operate a technical layer does not eliminate the organization's obligations toward its data, customers, and operations. For instance, a SaaS provider may operate the application, but the organization must still manage employee accounts, sharing configurations, uploaded data, and access revocation when employees leave.

Organizations should maintain a shared responsibility record for each critical service, specifying:

- Service and features used.
- Tasks the provider is responsible for.
- Tasks the organization is responsible for.
- Controls requiring coordination.
- Evidence required from the provider.
- Owner and verifier.

## 3. Cloud governance design principles

An effective governance model must be consistent in principle yet flexible enough to apply to different types of workloads.

### 3.1. Security by design

Security requirements must be considered from the service selection and platform design stages. Do not wait until a workload is already in operation to add identity, network segmentation, encryption, logging, or backup.

### 3.2. Least privilege

Human and workload identities should only be granted necessary permissions. Administrative privileges should be restricted, approved, time-bound, and monitored. Do not use shared administrative accounts for day-to-day operations.

### 3.3. Defense in depth

Do not rely on a single control. Cloud protection must combine identity, networking, encryption, configuration, monitoring, backup, response, and provider management.

### 3.4. Secure defaults

Base templates and services should have secure default configurations: resources are not made public unless authorized, encryption is enabled, required logs are collected, administrative permissions are restricted, and resources have owners.

### 3.5. Automation and policy as code

Rules can be implemented via code, templates, policy engines, and pipelines to reduce manual errors. However, policy code also requires review, testing, version control, and rollback mechanisms.

### 3.6. Traceability

Every account, resource, dataset, and significant decision needs an owner, purpose, environment, and reference ID. This supports risk management, cost tracking, incident handling, and audits.

### 3.7. Risk-based governance

The level of control should be commensurate with the data, criticality, exposure, and impact. Experimental workloads that do not process real data may apply a lighter set of controls than payment systems or sensitive data, while still complying with baseline guardrails.

## 4. Organizational model and responsibilities

Cloud governance requires a clear operating model. If every team makes independent decisions without common standards, the organization easily fragments. If every change has to wait for one central team, deployment speed drops and the central team becomes a bottleneck.

### 4.1. Operating models

| Model | Characteristics | Suitable when |
|---|---|---|
| Centralized | A central team owns most decisions and operations | Small organizations or high centralized control requirements |
| Decentralized | Product teams manage their own environments and decisions within their scope | Organizations with mature teams and clear distributed standards |
| Federated | Platform team sets standards and provides shared services; product teams deploy independently within guardrails | Organizations with multiple products needing autonomy while maintaining consistent governance |

The federated model typically combines a cloud platform team with product teams. The platform team provides the landing zone, IAM, logging, network foundation, and deployment templates; product teams are responsible for their workloads, data, and service operations.

### 4.2. Key roles

- **Cloud governance board:** approves principles, policies, major exceptions, and investment priorities.
- **Cloud platform team:** builds and operates the shared platform, landing zone, guardrails, and self-service offerings.
- **Cloud security team:** defines security standards, assesses risks, monitors, and supports incident response.
- **Data governance:** defines data classification, owners, purposes, and processing requirements.
- **Workload owner/product owner:** accountable for the business objectives and risks of the workload.
- **Cloud operations/SRE:** operates, monitors, backs up, recovers, and handles incidents.
- **FinOps/Finance:** manages costs, budgets, allocation, and usage optimization.
- **Procurement/Legal/Compliance:** manages contracts, obligations, vendor assessments, and compliance requirements.
- **Internal audit:** independently assesses the design and effectiveness of governance and controls.

### 4.3. Illustrative RACI

| Activity | Governance board | Platform team | Security | Workload owner | FinOps/Legal |
|---|---|---|---|---|---|
| Issue cloud policy | A | C | R/C | C | C |
| Build landing zone | I | A/R | R/C | C | I |
| Define guardrails | A | R | R | C | C |
| Deploy workload | I | C | C | A/R | I |
| Classify data | I | C | C | A/R | C |
| Monitor configurations | I | R | A/R | R | I |
| Manage costs | I | C | I | R | A/R |
| Approve major exceptions | A | C | R/C | R/C | C |
| Handle cloud incidents | I | R | A/R | R | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This is a reference model; organizations must adjust it according to their scale, authority, and actual structure.

## 5. Landing zone and platform structure

A **landing zone** is a pre-configured cloud foundation environment ready for deploying workloads in accordance with the organization's governance and security standards. It typically includes account or project structure, identity, networking, logging, policies, encryption, connectivity, cost management, and deployment mechanisms.

A landing zone relieves teams from redesigning critical foundational components for every project. It also establishes a common control point for enforcing guardrails.

### 5.1. Common components

- Organization, account, subscription, project, or tenant structure.
- Administrative identities and integration with enterprise identity systems.
- Core networking, private connectivity, and segmentation.
- Centralized logging, audit trail, and monitoring services.
- Configuration policies and permitted deployment regions.
- Key, secret, and certificate management.
- Baseline security services and posture management tools.
- IaC templates, pipelines, and deployment approval mechanisms.
- Tagging, cost allocation, and budget tracking.
- Backup, recovery, and incident response plans.

### 5.2. Environment separation

Organizations can separate environments by function or trust level:

- Management or organization account to govern structure and policies.
- Security account/project to centralize security tools and logs.
- Network account/project to manage connectivity and shared network components.
- Development, test, staging, and production for workloads.
- Shared services for common foundational services.

Naming and partitioning depend on the cloud platform. The objective is to limit blast radius, segregate duties, and prevent workload accounts from modifying foundational controls.

### 5.3. Account and resource group hierarchy

Structures can be hierarchical by organization, environment, business unit, application, or data level. Avoid overly deep or complex structures that make inherited permissions hard to understand. Each level should have a clear purpose, owner, and rules.

### 5.4. Production isolation

Production environments require enhanced protection:

- Separate administrative permissions and accounts from development environments.
- Control changes and deployment approvals.
- Restrict direct access.
- Log administrative activities.
- Control real data in non-production environments.
- Maintain backup and recovery plans.
- Monitor configuration and drift.

Production data should not be used in test environments without justification and appropriate safeguards. When test data is needed, prioritize synthetic, mocked, or appropriately de-identified data.

## 6. Guardrails and policy as code

A **guardrail** is a boundary or rule that helps prevent, detect, or adjust cloud usage to align with policy. Guardrails can be implemented through baseline configurations, organizational policies, IAM permissions, pipelines, alerts, or approval workflows.

### 6.1. Types of guardrails

| Type | How it works | Example |
|---|---|---|
| Preventive | Block unauthorized operations | Prevent creating resources outside an approved region list |
| Detective | Detect configuration or activity deviations | Alert when a bucket has public access |
| Corrective | Bring resources back to a compliant state | Automatically disable unauthorized sharing per approved policy |
| Compensating | Reduce risk when standard controls cannot yet be applied | Restrict network access and increase monitoring during an exception period |

Automated remediation must be designed carefully. A corrective action can disrupt services or break valid configurations. For high-impact changes, require warning mode first, testing, and rollback mechanisms.

### 6.2. Examples of baseline guardrails

- Allow deployments only in approved cloud regions.
- Require MFA for administrative privileges.
- Disallow routine use of root or account owner accounts.
- Prohibit storing sensitive data in public mode.
- Enforce encryption according to organizational standards.
- Require audit logging to be enabled for critical accounts and services.
- Require tags for owner, environment, application, and cost center.
- Restrict unassessed service types or images.
- Prohibit or restrict creating long-lived access keys.
- Require backups for critical workloads.
- Require managing secrets through an approved vault.
- Restrict permissions to create and modify organization-level policies.

### 6.3. Policy as code

Policy as code expresses governance rules as code or configurations that can be automatically evaluated. Rules can run in pipelines, at resource creation time, or within posture management tools.

Example of a rule verifying that resources have owner and environment tags:

```text
POLICY: required-resource-tags
SCOPE: all workload resources
REQUIRED_TAGS:
  - owner
  - application
  - environment
  - cost_center
ON_VIOLATION:
  - block_creation_for_critical_resources
  - report_missing_tags
EXCEPTION:
  - approved_by: cloud-governance-owner
  - expires_at: required
```

This is an illustrative logic description, not an implementation syntax for a specific provider.

### 6.4. Policy as code lifecycle

1. Identify requirements and control objectives.
2. Write rules and applicable scope.
3. Review code and check for conflicts with existing policies.
4. Test in a test environment or audit mode.
5. Assess impact and approve.
6. Deploy across scopes incrementally.
7. Monitor alerts, false positives, and operational impact.
8. Update, roll back, or retire rules as needed.

Policies can have bugs just like software. Version control, approvers, testing, and deployment evidence are required.

## 7. Cloud identity and access governance

Identity is a critical control boundary in the cloud. Even a strong network configuration can be bypassed if an administrative account is compromised or a workload has overly broad permissions.

### 7.1. Enterprise identity federation

Prioritize centralized identity systems and federation where appropriate to manage user lifecycle, strong authentication, and unified access revocation. Avoid creating numerous local accounts with no owner or synchronization with HR processes.

### 7.2. Role-based permissions

RBAC (Role-Based Access Control) assigns permissions through defined roles. Roles must have scope, actions, an owner, and an approval process. Do not use full administrative roles for routine tasks if narrower roles can be created.

Some platforms support ABAC (Attribute-Based Access Control), where permissions are determined based on attributes such as business unit, environment, resource tags, or data type. ABAC can increase flexibility but requires governing attribute quality and policy logic.

### 7.3. Privileged access

- Separate regular accounts from administrative accounts.
- Use MFA or strong authentication mechanisms.
- Grant time-bound or session-based access where possible.
- Require approval for high-impact operations.
- Log and monitor administrative activities.
- Conduct periodic reviews of privileged permissions and accounts.
- Revoke promptly when users change roles or leave the organization.

### 7.4. Workload identity

Applications, virtual machines, containers, pipelines, and automated services also need identities. Prioritize workload identities or short-lived credentials over long-lived static keys where supported by the platform.

Each workload identity must have an owner, purpose, permission scope, environment, credential rotation mechanism, and revocation process. Do not place secrets in source code, images, or logs.

### 7.5. Access reviews

Reviews should include:

- Users and groups.
- Administrative privileges and data access permissions.
- Service accounts and workloads.
- Inherited roles and direct permissions.
- Provider accounts.
- Access keys and tokens.
- Permissions at organization, project, subscription, resource, and application levels.

Results must include decisions to retain, modify, revoke, or grant an exception, along with verification of effective permissions after changes.

## 8. Cloud data governance

Cloud makes data easy to copy, share, and process across many services. Data governance must cover the lifecycle from creation, collection, classification, storage, use, and sharing to retention and deletion.

### 8.1. Classification and ownership

Each dataset must have:

- Data owner and data custodian/steward.
- Processing purpose.
- Classification and sensitivity level.
- Source and system of record.
- Authorized users, services, and providers.
- Storage and processing regions.
- Retention period.
- Backup, encryption, and deletion requirements.

Do not create copies of sensitive data in the cloud without identifying the owner, purpose, and access permissions.

### 8.2. Data location and data flows

Organizations must know in which regions data is stored or processed, whether it transfers across countries or third parties, and which services can access it. Data location requirements depend on laws, contracts, data types, and specific operations; do not assume all data must stay in a single region or that all regions of a provider are equivalent.

Data flow diagrams should show:

- Data sources.
- Receiving and processing services.
- Storage locations.
- Integrations and APIs.
- Authorized users and providers.
- Relevant locations or regions.
- Export, sharing, or deletion points.

### 8.3. Encryption and key management

Encryption in transit and at rest reduces the risk of unauthorized data reading, but does not replace authorization and key management. Organizations must define:

- Data and components requiring encryption.
- Approved encryption mechanisms and configurations.
- Who can use or manage keys.
- Processes for key generation, storage, rotation, revocation, and recovery.
- Separation of duties between data managers and key managers where appropriate.
- Handling procedures if keys are exposed or lost.

A service may encrypt data by default while still allowing users with broad permissions to read data in plaintext through the application. Therefore, encryption must be combined with IAM, monitoring, and access controls.

### 8.4. Retention, backup, and deletion

Data policies must be translated into retention, backup, and deletion configurations. Consider copies, snapshots, logs, exports, and data at subprocessors. When the retention period expires, data must be handled according to applicable requirements; deleting from the primary system does not necessarily delete all backup copies immediately.

### 8.5. Sharing and public access

Public or external sharing permissions must be tightly controlled. Guardrails can block by default, require approval, or alert when sensitive data is shared. Access permissions should be reviewed at the bucket, object, folder, database, API, and application levels.

## 9. Network and trust boundary governance

Cloud networks are typically software-defined and can change rapidly. Organizations must define network zones, connectivity paths, permitted flows, and monitoring mechanisms.

### 9.1. Network segmentation

Segmentation helps limit access scope between workloads, environments, and services. It can separate:

- Management network.
- Application network.
- Data network.
- Public-facing service network.
- Development, test, and production environments.
- Connectivity with on-premises systems.

Segmentation must be based on actual business flows. Do not open full internal connectivity solely to deploy faster.

### 9.2. Inbound and outbound connectivity

Governance must define:

- Which services are permitted to be accessed from the Internet.
- How inbound and outbound traffic are controlled.
- Private connectivity mechanisms to internal systems.
- DNS, proxies, gateways, and centralized control points.
- Permissions to manage network configurations.
- Traffic logs and alerts.

Resources that do not require public access should be deployed in private zones or behind controlled access points. Permissions to open ports or modify firewalls must have an owner and justification.

### 9.3. Zero Trust

Zero Trust is an approach that does not implicitly trust users or workloads merely because they reside within an internal network. Access is evaluated based on identity, device, context, posture, and policy. Cloud governance can apply this principle through strong authentication, least privilege, continuous verification, and segmentation.

Zero Trust is not a single product. It must be implemented on a roadmap aligned with architecture, identity, and monitoring capabilities.

## 10. Configuration, workload, and platform governance

Misconfiguration is a common source of risk in the cloud. Resources can be created quickly, copied from old templates, or modified directly outside standard processes. Organizations need configuration standards, automated checks, and drift management.

### 10.1. Configuration baseline

A baseline is the minimum approved configuration for a resource type or workload. It may include:

- Supported operating system and image versions.
- Network and firewall configurations.
- Identity and access permissions.
- Encryption and key management.
- Logging and monitoring.
- Backup and resilience.
- Patch and vulnerability management.
- Secret management.
- Tagging and ownership.

Baselines must have a version, approver, scope, and review cycle. Do not copy one baseline for all workload types if technical requirements differ.

### 10.2. Infrastructure as Code

Infrastructure as Code (IaC) describes infrastructure using code so it can be reviewed, tested, reproduced, and version-controlled. IaC supports standardization but does not automatically guarantee security. Templates can contain overly broad permissions, secrets, or inappropriate configurations if checks are lacking.

The IaC process should:

1. Store code in access-controlled repositories.
2. Review changes and require approvers.
3. Check policies, configurations, and secrets before deployment.
4. Test in appropriate environments.
5. Record versions and deployment results.
6. Monitor drift between code and actual resources.
7. Maintain rollback or recovery plans.

### 10.3. Managing changes outside IaC

Sometimes emergency changes must be made directly via the console or CLI. The organization must record who performed the change, the reason, scope, and time, and then synchronize the change back into the standard source code. Otherwise, the next IaC deployment may overwrite the configuration or create an unintended state.

### 10.4. Vulnerability and patch management

Cloud governance must identify who tracks vulnerabilities for each layer:

- Physical infrastructure and service layer under the provider's responsibility.
- Operating systems and middleware within customer-managed scope.
- Images, containers, libraries, and dependencies.
- Applications and workload configurations.
- Managed services with shared responsibility per provider documentation.

A process is needed for severity triage, remediation SLAs, exceptions, verification, and reporting. Do not assume the provider patches every component simply because a service is labeled managed.

## 11. Logging, monitoring, and cloud security posture

Organizations must have visibility into cloud activities and configurations across the governed scope. If logs are scattered across individual accounts or can be deleted by workload administrators, investigation and control verification become difficult.

### 11.1. Baseline logging

Logs should include:

- Sign-ins and identity changes.
- Administrative activities and policy changes.
- Resource creation, modification, and deletion.
- Access to critical data.
- Network and sharing permission changes.
- Key, secret, and certificate operations.
- Security events and alerts.
- Deployment activities and IaC changes.

Not all logs require the same retention period or level of detail. Purpose, source, owner, retention duration, access permissions, and protection requirements must be defined.

### 11.2. Centralizing and protecting logs

Critical logs should be forwarded to a storage area or monitoring system controlled independently of workloads. They must be protected from unauthorized modification or deletion, time-synchronized, and restricted in administrative permissions. For logs containing sensitive data, consider minimizing or masking unnecessary information.

### 11.3. Cloud Security Posture Management

Cloud Security Posture Management (CSPM) is a set of capabilities or tools that helps detect misconfigurations and posture risks in cloud environments. Tools can check public permissions, encryption, logging, policies, ownerless resources, or network configurations.

CSPM supports detection but does not replace governance. The organization still needs to:

- Define criteria and severity levels.
- Assign resource owners.
- Triage false positives and exceptions.
- Prioritize remediation by impact.
- Verify corrective actions.
- Track trends and recurrences.

### 11.4. Cloud-native detection and SIEM

Cloud-native detection services can generate alerts based on behavior and configuration. Organizations can forward critical events to a SIEM or centralized monitoring platform. Log scope, latency, alert quality, and incident handling capacity must be verified.

## 12. Compliance and legal governance

Cloud governance must translate legal obligations, industry regulations, contracts, and standards into executable controls within the cloud environment.

### 12.1. Identifying applicable requirements

Assess:

- Legal entities and operating locations.
- Data types and data subjects.
- The organization's role in data processing.
- Regulated services and industries.
- Data storage and transfer regions.
- Customer and provider contracts.
- Retention, reporting, audit, and recovery requirements.

Do not select a cloud region based solely on geographic location without checking where services, replicas, logs, backups, support teams, and subprocessors may process data.

### 12.2. Mapping requirements to cloud controls

| Requirement | Cloud controls that can support | Evidence |
|---|---|---|
| Data access restriction | IAM, RBAC/ABAC, access review | Policies, effective permissions, logs, and review results |
| Data protection | Encryption, key management, classification, sharing limits | Configurations, key records, data diagrams |
| Record retention | Lifecycle policies, log retention, and backups | Retention configurations, reports, and logs |
| Activity tracking | Audit logs, monitoring, and alerts | Log configurations, tested alerts, and handling records |
| Vendor management | Due diligence, contracts, and assurance reports | Assessments, contracts, certifications, and findings |
| Resilience | Backup, replication, failover, and exercises | Plans, restore test results, and RTO/RPO |
| Change management | IaC, approval workflows, and change logs | Pull requests, approvals, and deployment history |

One control can support multiple obligations; one obligation may require multiple controls. Scope and evidence must be clearly documented rather than marking a requirement as met simply because a cloud feature was turned on.

### 12.3. Compliance evidence

Evidence may include:

- Cloud policies and configuration standards.
- Configuration and posture reports.
- Administrative and access logs.
- Access review results.
- Architecture and data flow diagrams.
- Vendor due diligence records.
- Audit reports or certifications with appropriate scope.
- Backup and recovery test results.
- Exception, approval, and remediation records.

Evidence must identify its source, timestamp, scope, creator, and integrity. A provider's general overview report does not automatically prove that a specific customer workload is properly configured.

## 13. Resilience and service continuity governance

Cloud offers many redundancy services and scalability features, but it does not automatically guarantee continuity. Organizations must design resilience based on business impact, dependencies, and risk levels.

### 13.1. Service classification

Identify critical services, vital data, external dependencies, and tolerable downtime. Business impact analysis results help establish RTO and RPO targets.

### 13.2. Backup and restore

Backup policies must define:

- Data and configurations to be backed up.
- Frequency and retention period.
- Location and isolation level of backup copies.
- Encryption and access permissions.
- Protection against unauthorized deletion or modification.
- Integrity verification methods.
- Frequency of restore testing.
- Provider and customer responsibilities.

A managed service may provide automated backups, but the customer must verify scope, configuration, retention duration, and restoration capability against requirements.

### 13.3. Multi-zone and multi-region

Multi-zone or multi-region deployments can increase availability, but also increase cost and complexity. Evaluate:

- Types of incidents addressed by the redundancy plan.
- Latency and data consistency.
- Failover and failback capabilities.
- Dependencies on services in other regions.
- Data location and legal requirements.
- Operational and testing capabilities.

Not every workload requires multi-region. The choice should be based on impact, recovery objectives, and cost.

### 13.4. Exercises and verification

Recovery plans must be tested. Testing can include tabletop exercises, data restore tests, controlled failovers, or end-to-end exercises. Results should record actual timings, failures, owners, and improvement actions.

## 14. Cost governance and FinOps

Cloud costs can escalate rapidly due to self-service provisioning, growing storage, network traffic, managed services, and test environments running longer than expected. Cost governance is part of governance because ownerless or untracked resources also impair risk management.

### 14.1. Principles

- Every resource must have an owner and purpose.
- Tag by application, environment, business unit, and cost center.
- Set budgets and alerts.
- Track utilization and idle resources.
- Analyze costs by product and unit.
- Define approval responsibilities for high-cost services.
- Consider cost impact when designing redundancy and logging.

### 14.2. FinOps

FinOps is a collaborative approach among engineering, finance, and business teams to understand, allocate, and optimize cloud costs. FinOps is not solely about reducing bills; it helps organizations balance cost, speed, performance, and risk.

### 14.3. Cost control without weakening security

Do not disable critical logs, backups, encryption, or monitoring solely to reduce costs without assessing the impact. Organizations can optimize by adjusting log retention tiers, storage tiering, access permissions, test environment schedules, or architecture, while preserving security and compliance requirements.

## 15. Cloud provider and service management

Cloud providers are critical third parties. Before use, organizations must assess the service, scope of responsibility, data, regions, dependencies, and support capabilities.

### 15.1. Pre-selection due diligence

Items to review:

- Legal entity and service scope.
- Certifications and assurance reports.
- Shared responsibility model.
- Data processing and storage locations.
- Personnel management and support access permissions.
- Incident notification and response coordination.
- Subprocessors and supply chain.
- Backup, recovery, and continuity capabilities.
- Audit rights and finding handling.
- Termination, data export, and deletion.

### 15.2. Contracts and SLAs

Contracts must define service scope, data, access permissions, security responsibilities, incident notification, service levels, support, audit rights, subprocessors, and exit plans. SLAs must distinguish availability levels, response times, resolution times, and exclusions.

### 15.3. Continuous monitoring

During usage, organizations must monitor service changes, incidents, certifications, assurance reports, performance, costs, and corrective actions. Re-evaluate when there are changes in regions, features, data, subprocessors, or the responsibility model.

## 16. Change and exception management

Cloud environments change continuously. Changes may be executed via console, API, IaC, pipelines, or the provider. Governance must define how impacts are assessed, approved, and recorded.

### 16.1. Change classification

- Standard changes with pre-approved templates and low risk.
- Normal changes requiring impact assessment and approval.
- Emergency changes to address incidents or vulnerabilities.
- Platform changes affecting multiple workloads.
- Service or terms changes initiated by the provider.

### 16.2. Change process

1. Record objective, scope, and rationale.
2. Identify dependent resources, data, and services.
3. Assess security, compliance, availability, and cost impacts.
4. Define testing, deployment, and rollback plans.
5. Approve according to authority.
6. Execute within an appropriate window or process.
7. Verify configuration, functionality, and monitoring.
8. Update documentation, IaC, and asset records.

### 16.3. Exception management

Exceptions may be necessary when a workload cannot immediately meet a standard guardrail. Records should document:

- Unmet guardrail or requirement.
- Rationale and scope.
- Risks and impacts.
- Compensating controls.
- Owner and approver.
- Expiration date.
- Re-evaluation conditions.
- Long-term remediation plan.

Exceptions must not be used to waive mandatory obligations. If legal or contractual requirements do not allow deviation, an alternative compliant approach must be found or the service must not be deployed within that scope.

## 17. Cloud information security incident management

Cloud incidents may involve compromised accounts, misconfigurations, leaked secrets, unauthorized data access, workload vulnerabilities, or provider incidents. Response processes must cover both customer-controlled layers and provider-responsible layers.

### 17.1. Preparation

- Identify cloud provider contacts and emergency support channels.
- Ensure logs and audit trails are centrally collected.
- Define permissions to isolate resources and revoke tokens and keys.
- Maintain emergency account lists and approval workflows.
- Identify potentially affected services, data, and customers.
- Clarify legal and contractual notification obligations.
- Conduct exercises for compromised administrative accounts or data exposure scenarios.

### 17.2. Handling

1. Verify the alert and scope of impact.
2. Activate the response process and designate an incident commander.
3. Preserve logs, snapshots, and evidence.
4. Isolate workloads or revoke permissions as needed.
5. Coordinate with the provider if the incident involves their service layer.
6. Identify affected data, services, and obligations.
7. Remediate root causes, rotate keys, and reconfigure.
8. Recover services from a trusted state.
9. Execute notifications per applicable requirements.
10. Conduct post-incident review and update guardrails.

### 17.3. Distinguishing provider incidents from customer incidents

Incidents in provider infrastructure can affect multiple customers; incidents caused by a customer's IAM or data configuration may fall under customer responsibility. In practice, an incident can involve both parties. Rely on logs, provider communications, contracts, and investigation to determine scope and responsibility rather than guessing based solely on a cloud service outage.

## 18. Cloud governance metrics and reporting

Metrics help leadership know whether the cloud environment is governed in accordance with policies and acceptable risk levels. Security, compliance, operations, cost, and deployment experience should be combined.

| Metric | Meaning | Note |
|---|---|---|
| Percentage of resources with an owner | Level of accountability traceability | Must verify the owner is still valid |
| Percentage of workloads in standard landing zones | Adoption rate of the governed platform | Must define exceptions and scope |
| Number of unresolved critical configurations | Outstanding posture risk | Track age, severity, and owner |
| Percentage of privileged permissions reviewed | IAM governance effectiveness | Include workload identities where applicable |
| Percentage of accounts with audit logging enabled | Monitoring coverage | Verify logs are forwarded and protected |
| Percentage of backups restore-tested | Actual recovery capability | Do not rely solely on backup status |
| Number of overdue exceptions | Outstanding policy deviation risk | Track compensating controls |
| Percentage of changes managed via pipeline | Standardization and traceability level | May need to account for emergency changes |
| Costs without an assigned owner | Lack of financial accountability | Reconcile resources and allocation codes |
| Finding remediation time | Remediation speed | Group by severity and source |

Do not report only a single aggregate posture score. Provide measurement scope, data sources, trends, exceptions, and critical issues. A high compliance rate can mask a public resource containing sensitive data.

## 19. Practical example: building governance for an enterprise cloud platform

An enterprise wants to migrate its customer management system and data analytics to the cloud. Multiple product teams need to self-provision environments for development, testing, and deployment. Data includes customer information, transaction history, and internal reports. Some services are provided by SaaS vendors and managed platforms.

### 19.1. Defining objectives and risks

The organization sets objectives:

- Enable product teams to deploy rapidly via a self-service platform.
- Protect customer data and restrict access.
- Maintain centralized logs and evidence.
- Control processing locations and providers.
- Ensure backup, recovery, and operational capability.
- Allocate costs by product.

Key risks include compromised administrative accounts, publicly shared data, test environments containing real data, missing logs, ownerless resources, and uncontrolled cost growth.

### 19.2. Landing zone design

The platform team builds:

- Organization management account separated from workloads.
- Security zone centralizing logs and monitoring tools.
- Network zone managing connectivity and segmentation.
- Separate dev, test, and production environments.
- Enterprise identity federation and MFA.
- IaC templates with policy checks.
- Backup, key management, and secret services.
- Mandatory resource tagging.

### 19.3. Guardrails

Some baseline rules:

| Guardrail | Control mechanism | Evidence |
|---|---|---|
| MFA for administration | Identity policy and access checks | Configuration reports and sign-in logs |
| No public storage of sensitive data | Preventive policy and CSPM alerts | Posture reports and violation events |
| Resources must have an owner | Tagging policy and missing-tag reports | Resource list and owners |
| Audit logging enabled | Base templates and configuration monitoring | Log configurations and centralized checks |
| Backup for critical workloads | Deployment templates and backup schedules | Backup reports and restore results |
| Time-bound privileged access | Approval workflow and session-based grants | Approval records and permission logs |

### 19.4. Operating model

The platform team is responsible for the landing zone, guardrails, and foundational services. Product teams are responsible for data, workload configurations, and remediating findings within their scope. Information security defines standards and monitors risk. Data governance manages data classification and ownership. FinOps tracks costs. The governance board approves policies and major exceptions.

### 19.5. Monitoring and improvement

After deployment, the organization tracks resources lacking owners, public configurations, privileged access, log coverage, backup results, and exceptions. Repeated findings may indicate that templates or guardrails are unclear; in such cases, improve the platform rather than just asking each team to fix issues manually.

## 20. Common mistakes in cloud governance

| Mistake | Consequence | Mitigation |
|---|---|---|
| Assuming the provider is responsible for everything | Overlooking customer IAM, data, and configurations | Maintain shared responsibility per service |
| No standard landing zone | Fragmented environments and difficult monitoring | Build shared platform and deployment templates |
| Using shared administrative accounts | Difficult accountability and higher compromise risk | Individual identities, MFA, and time-bound access |
| Granting broad permissions for operational convenience | Increased blast radius if an account is abused | Least privilege and access reviews |
| Not controlling data and regions | Potential violation of obligations or contracts | Classification, flow mapping, and location policies |
| Relying solely on CSPM | Missing context, accountability, and finding resolution | Combine policies, owners, workflows, and verification |
| Not managing IaC and direct changes | Configuration drift, hard to reproduce | Version control and synchronize changes |
| Not testing backups | Unable to recover when needed | Test restores and measure RTO/RPO |
| Disabling logging to cut costs | Loss of detection and investigation capability | Optimize retention and tiered storage with control |
| Exceptions with no expiration | Policy deviations persist long-term | Assign owners, expiration, and re-approval |
| Not attaching owners and tags | Difficult cost allocation and resource handling | Guardrails enforcing mandatory metadata |
| Not assessing subprocessors | Overlooking supply chain risks | Due diligence and monitoring of meaningful subprocessors |

## 21. Practical roadmap for building cloud governance

The following roadmap can be applied:

1. **Assess current state:** inventory providers, accounts, workloads, data, connections, and costs.
2. **Define objectives and risk appetite:** align on security, compliance, resilience, and deployment speed requirements.
3. **Clarify responsibilities:** establish shared responsibility models and RACI.
4. **Design structure:** define account organization, environments, networking, and data zones.
5. **Build landing zone:** deploy identity, logging, networking, policies, backups, and foundational services.
6. **Issue guardrails:** define preventive, detective, and corrective rules along with exception processes.
7. **Integrate into pipelines:** apply IaC, policy as code, reviews, and testing.
8. **Establish monitoring:** track posture, IAM, data, incidents, costs, and compliance.
9. **Manage lifecycle:** operate, handle changes, assess providers, recover, and decommission.
10. **Measure and improve:** report metrics, resolve findings, and update policies.

## 22. Cloud governance record template

A cloud governance record for a workload may document:

```text
CLOUD_WORKLOAD_ID:
APPLICATION / SERVICE:
BUSINESS_OWNER:
TECHNICAL_OWNER:
CLOUD_PROVIDER:
SERVICE_MODEL: IaaS / PaaS / SaaS
DEPLOYMENT_MODEL: Public / Private / Hybrid / Multi-cloud
ACCOUNT / SUBSCRIPTION / PROJECT:
ENVIRONMENT:
DATA_CLASSIFICATION:
DATA_LOCATION:
DATA_FLOWS:
THIRD_PARTIES / SUBPROCESSORS:
SHARED_RESPONSIBILITY_REFERENCE:
IDENTITIES_AND_ACCESS:
NETWORK_BOUNDARIES:
ENCRYPTION_AND_KEY_MANAGEMENT:
LOGGING_AND_MONITORING:
BACKUP_AND_RECOVERY:
COMPLIANCE_REQUIREMENTS:
GUARDRAILS_APPLIED:
OPEN_FINDINGS:
EXCEPTIONS_AND_EXPIRY:
COST_CENTER / BUDGET:
CHANGE_AND_RELEASE_PROCESS:
INCIDENT_CONTACTS:
LAST_REVIEW_DATE:
NEXT_REVIEW_DATE:
EVIDENCE_REFERENCES:
```

This template should be adapted to the platform and organizational policies. Do not store secrets, passwords, private keys, or credentials in the record. Reference a controlled secret vault if needed.

## 23. Cloud governance checklist

Before deploying a workload:

- Are business and technical owners identified?
- Have the service and shared responsibility model been defined?
- Is data classified with clear processing locations?
- Is the workload within a governed landing zone?
- Do identities and permissions follow least privilege?
- Are networking, encryption, and key management designed?
- Are logging, monitoring, and alerting ready?
- Are backup, recovery, and RTO/RPO targets defined?
- Have the provider and subprocessors been assessed?
- Are guardrails, budgets, and resource tags applied?

During operations:

- Are permissions and privileged accounts reviewed?
- Are configurations monitored and drift handled?
- Are logs centralized and protected?
- Do posture findings have owners and deadlines?
- Are backups restore-tested?
- Do exceptions have expiration dates and compensating controls?
- Are changes assessed and recorded?
- Are costs and unused resources reviewed?

Upon termination:

- Has data been exported, returned, or deleted as required?
- Have permissions, tokens, keys, and connections been revoked?
- Has deletion or transfer evidence been retained?
- Have resources and billing been closed?
- Have dependencies and operational documentation been updated?

## 24. Self-check

### Question 1

An enterprise uses a SaaS service and assumes the provider is responsible for all security. Why is this understanding incomplete?

**Hint:** The provider operates the application, but the organization must still manage user identities, MFA, sharing settings, uploaded data, integrations, permissions, and revocation processes when employees leave. Shared responsibility must be checked for the specific service.

### Question 2

Why should a landing zone separate management zones from workload zones?

**Hint:** Separation limits permissions, reduces the risk of workloads altering foundational controls, centralizes logging, and establishes blast radius boundaries. The structure must align with the platform and how the organization operates.

### Question 3

A storage bucket has encryption enabled but is configured for public access. Can we conclude the data is protected?

**Hint:** No. Encryption does not replace access control. It is necessary to check who can access it, public permissions, key management, logs, and data type. Guardrails must prevent or detect unauthorized public sharing.

### Question 4

An organization deploys multi-region to increase availability. Why is recovery testing still necessary?

**Hint:** Multi-region does not automatically ensure data consistency, proper failover, or meeting RTO/RPO. Dependencies, latency, permissions, configurations, failover, and failback capabilities must be tested.

### Question 5

A new policy as code blocks creating resources in unapproved regions, but simultaneously blocks a valid workload. How should the team handle this?

**Hint:** Record the impact, identify conditions and scope, check the policy logic, and use the change process to fix and re-test. If a temporary exception is needed, it must have an owner, compensating controls, and an expiration date.

### Practical exercise

Choose a hypothetical cloud service such as a customer storage platform, HR management application, or analytics data warehouse. Design a basic cloud governance model:

| Item | Requirement |
|---|---|
| Context | State objectives, data, users, and criticality |
| Cloud model | Choose IaaS/PaaS/SaaS and public/private/hybrid/multi-cloud |
| Shared responsibility | Partition at least five responsibilities between provider and organization |
| Landing zone | Describe account structure, environments, network, and foundational services |
| Guardrails | Propose at least six preventive/detective rules |
| IAM and data | Define identities, permissions, classification, location, and encryption |
| Logging and recovery | Define logs, monitoring, backup, RTO/RPO, and testing |
| Roles | Create a RACI for platform, security, workload owner, and FinOps |
| Exception | Create an exception scenario with owner, expiration, and compensating controls |
| Metrics | Select security, compliance, operational, and cost metrics |

After completion, check whether a new product team can tell how to request an environment, deploy a workload, meet guardrails, request an exception, and demonstrate compliance. If someone has to ask an individual to understand responsibilities or find evidence, the governance model needs further clarification.

## Key takeaways

Cloud governance is the system of policies, roles, structures, and controls that helps an organization use the cloud in alignment with objectives, risks, obligations, and budgets. Responsibility is shared by service model; the organization must still manage identities, data, configurations, and cloud usage within its scope. Clear landing zones, guardrails, policy as code, and operating models help standardize deployment. Governance must cover IAM, data, networking, configurations, logging, compliance, resilience, providers, costs, and changes. Every workload must have an owner, evidence, and re-evaluation mechanisms throughout its lifecycle.
