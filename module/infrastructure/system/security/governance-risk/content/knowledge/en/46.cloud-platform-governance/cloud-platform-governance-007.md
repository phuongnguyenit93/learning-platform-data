# Platform control

Cloud and shared platforms enable organizations to deploy applications quickly, scale resources on demand, and automate operations. However, a single platform can serve multiple teams, environments, and data types. If every team independently creates accounts, networks, identities, data stores, and pipelines in its own way, the organization easily develops inconsistent configurations, excessive permissions, missing logs, hard-to-control costs, and accountability gaps.

**Platform control** is the set of governance principles, policies, architectures, technical mechanisms, and monitoring activities designed to ensure technology platforms are designed, provisioned, configured, operated, and changed within acceptable risk boundaries. Platform controls apply to shared platform layers such as cloud organizations, accounts/subscriptions/projects, networks, identities, data services, container platforms, CI/CD, logging, secrets, backups, and related operational services.

In SECURITY_GOVERNANCE_RISK, platform control connects cloud and platform governance with information security risk governance. The goal is to define who can create and alter resources, which configurations are mandatory, how deviations are detected, who handles exceptions, and what evidence demonstrates controls are operating. Controls must be consistent enough to protect the organization while enabling development and operations teams to perform their work within assigned scopes.

## 1. What is platform control?

Platform control is the system of controls applied at the platform layer and across shared services. It defines the minimum conditions that every workload, account, environment, or group using the platform must satisfy, alongside how deviations are monitored and handled when unmet.

Examples:

- Only identities federated with the centralized identity system may administer resources.
- Production accounts must enable administrative logs and forward them to centralized monitoring.
- Resources storing sensitive data must use approved encryption configurations and access permissions.
- Workloads must not be exposed directly to the Internet without appropriate design and approval.
- Deployment pipelines must use workload identities with limited permissions rather than long-lived personal keys.
- New resources must have an owner, environment, data classification, and cost information.
- Configurations violating baselines must be detected, remediated, or granted time-bound exceptions.

### Platform control differs from single-application controls

Application controls focus on the logic, data, and users of one product. Platform control focuses on the shared capabilities and boundaries that many applications depend upon. One platform-level IAM policy can impact hundreds of workloads; one network hub change can affect multiple services simultaneously.

### Platform control is more than tooling

Cloud policies, configuration scanners, CI/CD gates, and dashboards are enforcement mechanisms. For a control to be effective, the organization still needs objectives, scope, owners, criteria, handling workflows, authority, and evidence. A tool that merely generates alerts without an accountable handler does not constitute a complete operational control.

## 2. Governance objectives and risks to control

Platform control helps maintain a platform state aligned with information security, operational, and compliance requirements.

- **Clear boundaries:** determine which accounts, projects, subscriptions, networks, tenants, and environments are in scope.
- **Appropriate permissions:** limit who can create, read, modify, delete, or administer resources.
- **Consistent configurations:** apply baselines and guardrails to new and existing resources.
- **Data protection:** manage data location, classification, encryption, sharing, retention, and deletion.
- **Observability:** collect logs, metrics, traces, and security events from the platform.
- **Resilience:** ensure appropriate backups, restores, failover, and response plans.
- **Change governance:** control changes to architectures, policies, networks, IAM, and shared services.
- **Compliance:** link configurations and evidence to legal, contractual, and policy obligations.
- **Accountability:** tie resources, decisions, and exceptions to owners.
- **Cost control:** detect ownerless, over-budget, or misused resources.

Common risks include compromised administrative accounts, unintentionally public resources, improperly shared data, incomplete logs, workloads running weak configurations, abused pipelines, disruptive platform changes, ownerless resources, and excessive dependency on a single platform or provider.

## 3. Distinguishing governance, platform engineering, and platform control

These concepts are related but have different focuses.

| Concept | Focus | Outcome |
|---|---|---|
| Platform governance | Deciding principles, authorities, standards, responsibilities, and risk acceptance levels | Policies, operating models, authorities, and oversight mechanisms |
| Platform engineering | Building and operating shared platforms to deliver capabilities to development teams | Landing zones, self-service, pipelines, templates, and platform services |
| Platform control | Designing, enforcing, and monitoring constraints to maintain a secure, compliant state | Guardrails, policies, baselines, checks, alerts, and deviation handling |
| Workload security | Protecting specific applications and workloads | Controls at the application, runtime, data, and user levels |
| Cloud security posture management | Observing and evaluating cloud configurations, assets, and risks | Findings, posture scores, drift, and remediation |

Governance decides what needs protection and who is accountable. Platform engineering creates execution capability. Platform control turns requirements into enforceable and verifiable mechanisms.

## 4. Platform scope requiring control

Scope depends on architecture and service models. Organizations must identify platform layers, shared services, workloads, and accountability boundaries.

### Resource and tenant organization

- Cloud organizations, management groups, accounts, subscriptions, or projects.
- Tenants, folders, resource groups, and environments.
- Deployment regions and data zones.
- Separation models for production, non-production, and sandboxes.
- Account creation, transfer, and closure mechanisms.

### Identity and permissions

- Personnel, workload, and provider identities.
- Federation, SSO, MFA, and conditional access.
- IAM roles, groups, policies, and entitlements.
- Organization admin permissions and break-glass privileges.
- Secrets, tokens, certificates, and workload identities.

### Networking and connectivity

- Network hubs/spokes, VPCs/VNets, and subnets.
- Firewalls, security groups, routes, and network ACLs.
- VPNs, private endpoints, peering, and hybrid connections.
- DNS, ingress, egress, and API gateways.
- Network segmentation and data flow controls.

### Compute and workload platforms

- Virtual machines, servers, containers, and Kubernetes.
- Images, registries, and runtimes.
- Serverless, managed services, and application platforms.
- Orchestration, autoscaling, and service meshes.
- OS and runtime configurations.

### Data and storage services

- Object storage, block storage, and file storage.
- Databases, data warehouses, and data lakes.
- Encryption keys, KMS/HSM, and secret stores.
- Backups, snapshots, replication, and archives.
- Data catalogs, classification, and sharing permissions.

### Operational and development tooling

- CI/CD, source control, and artifact registries.
- Infrastructure as Code (IaC).
- Observability, SIEM, CSPM, and ticketing.
- Configuration management and patch management.
- ITSM, CMDB, and cost management systems.

### Third-party services

- Cloud providers and managed service providers.
- Identity, monitoring, backup, or security service providers.
- Subprocessors with access to or processing data.
- Integrated services, APIs, and external platforms.

## 5. Control plane and data plane

Distinguishing the control plane from the data plane helps identify where controls must be applied.

- **Control plane:** the layer managing and controlling resources, including administrative APIs, IAM, policies, orchestration, configuration, and resource create/modify/delete operations.
- **Data plane:** the layer processing actual traffic and workload operations, including application requests, data, network connections, user sessions, and runtime tasks.

### Control plane risks

- Administrative identities compromised.
- Overly broad permissions to create or modify policies.
- Unapproved configuration changes.
- Unmonitored administrative APIs.
- Pipelines or automation capable of modifying numerous resources.

### Data plane risks

- Unauthorized data access or sharing.
- Workloads exploited.
- Network traffic crossing boundaries.
- Applications processing data incorrectly or disrupted.
- Runtime logs insufficient for investigation.

### Controlling both layers

A policy may restrict configurations at the control plane, yet the organization must still verify the data plane operates properly. For instance, a policy banning public storage prevents new configurations, but existing buckets and actual data sharing flows still require inspection.

## 6. Landing zones and governance boundaries

A landing zone is a pre-configured cloud foundation with account structure, identities, networking, logging, security, and shared services. It is where guardrails are placed so teams can deploy workloads in a controlled manner.

### Common components

- Organization structure and account hierarchy.
- Identity federation and administrative permissions.
- Network hubs, private connectivity, and zoning.
- Central logging and security monitoring.
- KMS, secrets, and encryption services.
- Policy baselines and drift detection mechanisms.
- Backup, recovery, and operational services.
- IaC template suites and deployment pipelines.
- Tagging, ownership, and cost allocation rules.

### Environment separation

Production, development, testing, and sandboxes may require differing boundaries for identity, data, networking, permissions, and monitoring. Production data should not be copied verbatim to test environments by default. Control masking, access permissions, and deletion of test data.

### Account/project boundaries

Separating resources by business unit, application, environment, or sensitivity can reduce blast radius. However, too many accounts or projects increase complexity. The structure must balance isolation, manageability, cost, and accountability.

## 7. Guardrails and policy hierarchy

Guardrails are constraints helping prevent or detect activities exceeding permitted limits. Guardrails can apply at the organization, folder, account, project, workload, or pipeline levels.

### Types of guardrails

- **Preventive:** block inappropriate actions before they occur—for example, prohibiting public storage creation.
- **Detective:** detect non-compliant configurations or behaviors—for example, alerting when a security group widens access.
- **Corrective:** restore state to standard—for example, automatically reattaching policies or creating remediation tickets.
- **Compensating:** reduce risk when primary controls cannot yet be deployed—for example, increasing monitoring and temporarily restricting access.

### Policy hierarchy

A reference model:

1. Organization-level principles and policies.
2. Platform standards and security baselines.
3. Technical policies at organization/account/project levels.
4. IaC templates and modules.
5. Operational procedures and usage guidelines.
6. Verification, reporting, and enforcement evidence.

Layers must be consistent. A template allowing configurations prohibited by organization-level policies creates a confusing experience and encourages users to work around controls.

### Guardrails should not be arbitrary blocklists

Guardrails must tie to objectives and risks. When blocking an action, error messages should state the reason, valid conditions, and how to request an exception. This helps platform consumers understand how to achieve their goals within allowed boundaries.

## 8. Policy as Code

Policy as Code represents and enforces governance rules via code or machine-verifiable configurations. Rules can apply upon resource creation, in pipelines, during existing state evaluation, or upon change detection.

### Benefits

- Applied consistently across multiple accounts and environments.
- Checked early before deployment.
- Versioned, reviewed, and tracked in change history.
- Produces repeatable enforcement evidence.
- Reduces reliance on manual checks.
- Enables drift detection and compliance measurement.

### Conceptual rule examples

~~~text
RULE storage_must_not_be_public:
    WHEN resource.type == "object_storage"
    REQUIRE resource.public_access == false
    EXCEPT approved_exception_with_expiry

RULE production_requires_owner:
    WHEN resource.environment == "production"
    REQUIRE resource.owner IS NOT EMPTY

RULE privileged_identity_requires_mfa:
    WHEN identity.privilege_level == "admin"
    REQUIRE identity.mfa == true
~~~

This is illustrative pseudocode, not syntax for a specific cloud provider.

### Policy lifecycle management

- Identify objectives and risks the policy addresses.
- Select applicable scope and conditions.
- Write rules and valid/invalid examples.
- Review technical, security, and operational impacts.
- Test using representative data.
- Deploy in audit or warning mode if appropriate.
- Apply enforcement per plan.
- Track false positives, false negatives, and exceptions.
- Manage versions, changes, and rollbacks.

### Policy testing

Policies require tests for permitted cases, prohibited cases, expired exceptions, missing attributes, and unexpected changes. Overly broad rules can block valid activities; overly narrow rules can miss risks.

## 9. IAM and platform administrative privileges

Platform administrative privileges can create, modify, or delete numerous resources, alter policies, access data, and disable monitoring. Thus, they require stronger controls than standard usage permissions.

### Principles

- Federate identities with a managed identity source.
- Enforce MFA for sensitive privileges per baseline.
- Use role-based access and least privilege.
- Segregate administrative, development, and audit privileges.
- Limit standing permissions; prioritize JIT/PAM where appropriate.
- Do not use shared accounts for administrative activities.
- Manage break-glass access with protection and post-audits.
- Log all critical administrative activities.
- Review permissions periodically and upon staff changes.

### Permission hierarchy

Distinguish among:

- Organization/platform administrator.
- Security administrator.
- Network administrator.
- Identity administrator.
- Workload/application administrator.
- Data administrator.
- Billing/cost administrator.
- Read-only auditor.

Role names vary by platform. Inspect the actual permissions a role grants rather than relying solely on its name.

### Workload identity

Pipelines and applications need separate identities. Prioritize federation or short-lived credentials over long-lived keys. Permissions must be scoped to the required repository, environment, resource, and actions. Revoke or rotate credentials when workloads, pipelines, or providers change.

### Checking effective permissions

Permissions can come from multiple sources: direct roles, groups, inherited policies, organization-level grants, or service accounts. Reviews must inspect effective permissions and inheritance paths rather than just direct assignment lists.

## 10. Network control and segmentation

Network control defines which components can communicate, over which protocols, and under which conditions. The objective is to reduce attack surface, limit lateral movement, and protect data flows.

### Control components

- VPC/VNet and subnets.
- Route tables and network ACLs.
- Security groups or firewall rules.
- Ingress and egress controls.
- Private endpoints and service endpoints.
- VPNs, peering, and hybrid connectivity.
- DNS and API gateways.
- Web application firewalls where appropriate.
- Network flow logs and monitoring.

### Principles

- Open only necessary flows.
- Restrict source, destination, port, and protocol.
- Segment by environment and sensitivity.
- Limit administrative access from the Internet.
- Control egress to reduce exfiltration and unwanted connections.
- Review temporary rules and auto-expire them if possible.
- Record owner, purpose, and review date for critical rules.

### Flow controls

A connection request must state source application, destination, protocol, port, purpose, owner, and duration. Do not open entire network ranges or all ports merely to resolve a connectivity issue.

### Network segmentation

Segmentation can separate production workloads, development environments, sensitive data, management systems, and public services. Inspect both east-west flows between workloads and north-south flows between workloads and external networks.

## 11. Workload, compute, and container controls

Platform controls must define minimum conditions for workloads prior to execution and during runtime.

### Virtual machines and servers

- Use approved and updated images.
- Disable unnecessary services.
- Apply standard OS configurations.
- Restrict administrative privileges and remote access.
- Install protection agents and ship logs per baseline.
- Manage patches and vulnerabilities by severity.
- Monitor configuration changes.

### Containers and Kubernetes

- Use images only from managed registries.
- Scan images and dependencies.
- Avoid running containers as root or privileged when unnecessary.
- Limit capabilities, volume mounts, and host access.
- Apply network policies and namespace isolation.
- Use RBAC and dedicated service accounts.
- Manage secrets using appropriate secret stores.
- Control admission policies and cluster configurations.
- Forward audit logs and runtime telemetry.
- Update nodes, control planes, and add-ons on schedule.

### Serverless and managed services

Managed services reduce some infrastructure operational burden, but do not eliminate customer responsibilities for configurations, IAM, data, networking, logs, and monitoring. Clearly define responsibility boundaries by service model.

### Runtime protection

Monitoring running workloads can detect anomalous behaviors, unauthorized access, file modifications, or suspicious connections. Runtime controls must integrate with alerting and response workflows; do not simply deploy agents without designating who receives and handles events.

## 12. Data control and information protection

Platforms typically store and process multiple types of data. Controls must be based on classification, intended use, obligations, and impact levels.

### Data classification

Data classification helps determine:

- Who is authorized to access it.
- Whether external sharing is allowed.
- Required encryption levels.
- Where storage or processing is permitted.
- Retention duration and disposal methods.
- How to monitor and respond during incidents.

### Storage controls

- Block public configurations outside approved scopes.
- Use encryption at rest and in transit per baseline.
- Restrict read, write, delete, and share permissions.
- Manage versioning, backups, and retention.
- Log access and permission changes.
- Verify data locations and flows.
- Detect ownerless storage resources.

### Key management

Encryption keys need an owner, purpose, usage permissions, lifecycle, rotation mechanism, backup, and handling procedures upon suspected exposure. Key management permissions should be appropriately separated from data access permissions.

### Data egress

Controlling outbound data must examine APIs, network connections, exports, snapshots, replication, and third-party sharing. A policy blocking public access is insufficient if users can still copy data and share it through another channel.

## 13. Logging, monitoring, and observability

Observability shows how the platform is operating and detects deviations. Logging, metrics, and tracing serve different purposes but must be interconnected.

- **Logs:** record events and actions that occurred.
- **Metrics:** measure state or trends over time.
- **Traces:** follow processing flows across multiple components.
- **Security events:** events meaningful for security detection and response.

### Platform log sources

- IAM and administrative activities.
- Policy and configuration changes.
- Network flows and firewalls.
- Data and storage access.
- Control plane APIs.
- Kubernetes audit and runtime.
- CI/CD and source control.
- KMS, secrets, and certificates.
- Backups, restores, and schedule changes.
- Security systems and alerts.

### Log control requirements

- Identify critical log sources and owners.
- Ensure continuous collection and alert when sources drop.
- Synchronize time.
- Restrict access and modification/deletion permissions.
- Protect logs against unauthorized tampering.
- Define retention based on needs and obligations.
- Forward logs to suitable central locations.
- Verify queryability and investigative readiness.

### Monitoring is more than collection

Each alert must have a severity, recipient, response SLA, handling instructions, and escalation mechanism. Periodically verify alerts work, are not disabled, and do not generate excessive false positives.

## 14. Configuration baselines and drift management

A baseline is an approved standard configuration or state for a resource type or environment. Configuration drift is the discrepancy between actual state and desired baseline.

### Baseline examples

- Production accounts have logging enabled.
- Storage disallows public access.
- Administrative accounts require MFA.
- Servers use approved images.
- Clusters restrict running privileged workloads.
- Backups are configured per service requirements.
- Resources carry owner and environment tags.

### Sources of drift

- Manual out-of-process changes.
- Pipelines using outdated template versions.
- Automation failing or falling out of sync.
- Providers changing service defaults.
- Temporary exceptions not revoked.
- Legacy resources not brought under new baselines.

### Detecting drift

- Compare actual state with IaC or standard configurations.
- Use CSPM/configuration scanners.
- Monitor audit logs and change events.
- Run periodic checks by resource type.
- Detect resources missing from inventory.

### Handling drift

1. Verify the finding and scope.
2. Identify root cause and timestamp.
3. Assess impact and risk level.
4. Restore baseline or establish a valid exception.
5. Inspect similar resources.
6. Retain evidence and update records.
7. Adjust processes to prevent recurrence.

Do not auto-remediate every drift without assessing impact. A configuration differing from the baseline could be an approved valid change not yet updated in the authoritative source. Conversely, improper auto-remediation can disrupt workloads.

## 15. Infrastructure as Code and change control

Infrastructure as Code (IaC) represents platform resources and configurations as code. IaC helps reproduce environments, review changes, and reduce manual operations.

### IaC controls

- Store code in managed repositories.
- Review and approve changes.
- Scan for secrets and insecure configurations.
- Validate policies before applying.
- Limit pipeline permissions.
- Separate environments and state.
- Protect state files and sensitive information.
- Log deployments and outcomes.
- Check drift between code and live environments.
- Version-control modules and dependencies.

### Platform deployment pipeline

A pipeline may include:

1. Commit and pull request.
2. Linting and syntax checks.
3. Security and secret checks.
4. Policy validation.
5. Review and approval.
6. Plan/diff to inspect intended changes.
7. Apply per environment.
8. Post-deployment state verification.
9. Ship logs and update inventory.

### Preventing out-of-pipeline changes

If users retain permission to edit resources directly, actual state can diverge from IaC. Restrict manual permissions, log break-glass actions, and maintain reconciliation mechanisms. Do not remove emergency permissions entirely if the organization must maintain response capability; instead, protect and post-audit them.

## 16. CI/CD and software supply chain

Pipelines are part of the platform and can create or modify production resources. Thus, pipelines must be treated as identities and systems carrying distinct risks.

### Pipeline controls

- Segregate permissions among code authors, reviewers, and deployers.
- Branch protections and approval rules.
- Use workload identities or short-lived credentials.
- Scope permissions by repository and environment.
- Scan dependencies, artifacts, and images.
- Sign or verify artifacts where appropriate.
- Protect runners and build environments.
- Restrict untrusted scripts and plugins.
- Log activities and deployments.
- Control secrets and registry access permissions.

### Artifact provenance

For critical workloads, organizations should know which repository, commit, pipeline, approver, and executed checks produced an artifact. This supports traceability when a compromised component is discovered.

### Pipeline permissions

Pipelines should not use organization-wide admin privileges if they only deploy a single application. Restrict scope, duration, and environment, and separate build identities from deploy identities where appropriate.

## 17. Secrets, keys, and certificate governance

Secrets are credentials or technical secrets granting access to systems, data, and services. Secret leaks can invalidate multiple layers of controls.

### Types of secrets

- API keys and access tokens.
- Service account passwords.
- Private keys and certificates.
- Database credentials.
- KMS keys and key encryption keys.
- Secrets used in pipelines and automation.

### Controls

- Use appropriate secret managers or vaults.
- Do not store secrets in source code, images, or logs.
- Restrict read and usage permissions.
- Prioritize short-lived credentials or federation.
- Rotate and revoke throughout the lifecycle.
- Monitor access and alert on anomalies.
- Maintain response workflows when secrets are exposed.
- Separate secret administration permissions from secret usage permissions where appropriate.

### Certificate lifecycle

Track issuance, owner, purpose, expiration, renewal, and revocation of certificates. Expired certificates can cause outages; compromised or misissued certificates create authentication risks.

### Automated checks

Pipelines can scan for secrets before merging; platforms can alert on unrotated credentials or anomalous access permissions. Alerts must trigger remediation workflows rather than merely logging records.

## 18. Backup, recovery, and resilience controls

Platform controls must ensure platform and workload recoverability. Backups do not automatically prove recovery capability.

### Control content

- Identify services, data, and configurations needing backups.
- Set RPO/RTO matching criticality.
- Separate backup administration permissions from source systems when needed.
- Protect backups from unauthorized alteration or deletion.
- Encrypt and access-control backup copies.
- Monitor backup failures and capacity.
- Test restores and data consistency.
- Test failover and infrastructure dependencies.
- Retain test results and corrective actions.

### Control plane resilience

If identity, management, DNS, or logging systems stop working, operations and response can be impacted. Evaluate shared platform services, failure domains, emergency privileges, and recovery plans.

### Recovery testing

Results must verify that data, configurations, permissions, connectivity, and applications work properly. A "backup job succeeded" report alone is insufficient to prove a service can recover within RTO/RPO.

## 19. Layered security controls

Effective platform control combines controls across multiple layers rather than relying on a single tool or policy.

| Layer | Objective | Example controls |
|---|---|---|
| Organization/account | Establish boundaries and guardrails | Org-level policies, account vending, region restrictions |
| Identity | Limit identities and permissions | Federation, MFA, RBAC, JIT, PAM |
| Network | Control flows | Segmentation, firewalls, private endpoints, egress |
| Compute/workload | Reduce runtime risks | Image baselines, patches, container policies, EDR |
| Data | Protect information | Classification, encryption, access, retention |
| Application/API | Protect functions and interfaces | API authentication, rate limits, validation, WAF |
| Pipeline/supply chain | Protect deployment paths | Code reviews, artifact scans, provenance, workload identity |
| Logging/monitoring | Detect and investigate | Audit logs, SIEM, alerting, immutable evidence |
| Recovery | Maintain resilience | Backups, restore tests, failover, runbooks |

Layers must interconnect. For instance, network segmentation reduces access scope but does not replace IAM; encryption does not replace permission management; logging does not replace alert handling.

## 20. Preventive, detective, corrective, and compensating controls

Control design must consider prevention, detection, and remediation.

### Preventive controls

Block inappropriate actions before impact occurs:

- Policies blocking public storage.
- Allowing only approved deployment regions.
- Requiring MFA for administrative privileges.
- Restricting pipeline permissions.
- Blocking non-compliant images.
- Requiring owner and environment tags.

### Detective controls

Detect inappropriate states or behaviors:

- CSPM detecting misconfigurations.
- Alerts upon policy changes.
- Detecting anomalous privileged account activity.
- Monitoring log sources stopping delivery.
- Detecting ownerless resources.
- Detecting abnormal cost spikes.

### Corrective controls

Return state to acceptable levels:

- Create tickets and assign owners.
- Revoke permissions or credentials.
- Restore standard configurations.
- Isolate workloads.
- Patch vulnerabilities and re-verify.
- Execute rollbacks or recovery.

### Compensating controls

Reduce risk when primary controls cannot yet be applied:

- Restrict networking and time windows.
- Increase monitoring and manual reviews.
- Use read-only permissions instead of administrative privileges.
- Isolate data or workloads.
- Apply dual approval.

Compensating controls must have an owner, duration, and evidence. Do not let compensating controls become permanent states without re-evaluation.

## 21. Exception management and risk acceptance

Some workloads may require configurations differing from baselines due to technical, compatibility, or service limitations. Exceptions must be clearly managed.

### Exception record

- Deviating policy or baseline.
- Affected resources, environments, and scope.
- Business/technical rationale.
- Risks and impacts.
- Alternatives considered.
- Compensating controls.
- Owner and risk owner.
- Authorized approver.
- Start date, expiration date, and review schedule.
- Exception termination conditions.

### Not every exception request can be accepted

Internal exceptions cannot waive legal or contractual obligations. If a configuration is prohibited by mandatory obligations, consult legal/compliance functions and identify compliant options. Do not use risk acceptance to legitimize violations.

### Tracking exceptions

The platform should detect upcoming expirations, overdue exceptions, or ownerless exceptions. Upon expiration, systems can block deployments, raise alerts, or require re-approval. Avoid auto-deleting exception configurations if doing so causes outages; actions must rely on assessment and planning.

## 22. Configuration drift and remediation workflow

Detected drift must be translated into manageable actions.

### Suggested workflow

1. Receive finding from policy engine, CSPM, logs, or periodic checks.
2. Identify resource, owner, environment, and criticality.
3. Verify the finding and rule out false positives.
4. Assess exploitability and impact.
5. Select action: fix configuration, isolate, accept exception, or investigate.
6. Assign executor and deadline by risk level.
7. Verify whether changes are approved.
8. Verify post-remediation state.
9. Retain evidence and close the finding.
10. Analyze root cause to prevent recurrence.

### Prioritizing remediation

Prioritize by:

- Misconfiguration severity.
- Exploitability and exposure level.
- Data sensitivity.
- Workload criticality.
- Reachability from the Internet.
- Involved privileged permissions.
- Duration of existence and spread.
- Obligations or remediation deadlines.

Do not rely solely on scanner scores. A medium-scored finding on a highly critical system may need earlier action than a high-scored finding on an isolated resource, depending on context.

## 23. Platform change governance

Changes to platform policies, network hubs, IAM, logging, KMS, clusters, or shared IaC modules can impact multiple workloads.

### Before change

- Identify scope and dependent services.
- Assess risks and impacts.
- Test policies and templates.
- Define rollout and rollback plans.
- Notify affected owners.
- Define stop conditions and monitoring.
- Obtain approval per criticality.

### During deployment

- Use pipelines and limited permissions.
- Deploy in phases or canaries when appropriate.
- Monitor errors, alerts, and impacts.
- Record status and decisions.
- Halt expansion if thresholds are breached.

### After deployment

- Verify services and workloads.
- Check policy enforcement and logging.
- Evaluate drift and new findings.
- Update baselines, documentation, and inventory.
- Conduct post-implementation reviews.

### Emergency changes

Emergency changes may be necessary to stop an incident or actively exploited vulnerability. They still require authorized approvers, minimal scope, logs, monitoring, and post-implementation review. Avoid letting emergency admin privileges become routine deployment channels.

## 24. Platform control in multi-cloud environments

Organizations may use multiple cloud providers, SaaS platforms, on-premises systems, and Kubernetes. Controls must unify objectives while understanding technical differences across platforms.

### General principles

- Maintain centralized inventory.
- Standardize data classification and criticality levels.
- Use federation and consistent authorization rules.
- Define equivalent baselines per platform.
- Standardize logs, owners, tags, and remediation workflows.
- Manage secrets and credentials under the same principles.
- Monitor dependencies and concentration risks.
- Define comparable minimum evidence.

### Do not force identical configurations across platforms

Two platforms may offer similar capabilities with different enforcement mechanisms. Governance should standardize control objectives and acceptance criteria; platform teams map them into policies and configurations tailored to each provider.

### Shared responsibility

Provider responsibilities vary across IaaS, PaaS, SaaS, and managed services. Organizations must document who manages infrastructure, OS, runtime, data, identity, networking, backups, and logs. Do not assume the provider is responsible for the entire stack.

## 25. Cost and resource governance

Cost is part of governance because unmanaged resources cause waste, increase attack surface, and obscure ownership.

### Basic controls

- Mandate owner, application, environment, and cost center tags.
- Track budgets and threshold alerts.
- Detect unused or ownerless resources.
- Manage quotas and resource creation limits.
- Monitor public resources or abnormal costs.
- Maintain reclamation workflows upon project completion.
- Distinguish production and non-production costs.

### FinOps and security governance

Cost optimization must not weaken security controls. For example, disabling logging or cutting retention to save money can create investigation and compliance risks. Cost changes impacting controls must be assessed and approved.

### Orphaned resources

Resources lacking owners or active workloads can retain data, secrets, IPs, or access permissions. Verify dependencies and retention before deletion; do not auto-delete based solely on inactivity duration.

## 26. Evidence and auditability of platform controls

Platform controls must generate evidence showing policies are defined, enforced, and monitored.

### Types of evidence

- Approved policies and baselines.
- Organization/account/project configurations.
- Policy evaluation and enforcement results.
- IaC repositories, pull requests, and pipeline logs.
- IAM role assignments and access reviews.
- Audit logs, network logs, and security events.
- CSPM findings and remediation tickets.
- Backup/restore reports and DR tests.
- Exception and risk acceptance records.
- CAB minutes and post-implementation reviews.
- Dashboards, KPIs/KRIs, and governance reports.

### Evidence requirements

- Linkable to control objectives and scope.
- Include source, timestamp, and owner.
- Cover the relevant period or point in time.
- Traceable and reproducible.
- Protected from unauthorized alteration.
- Retain appropriate duration.
- Reflect both exceptions and remediation outcomes.

### Evidence is more than configuration screenshots

Screenshots can illustrate state at one moment, but typically do not prove history, scope, or operational effectiveness. Combine configurations, logs, policy engine outputs, tickets, approvals, and verification evidence.

## 27. Process for implementing platform controls

A program can be implemented in twelve steps.

### Step 1: Define scope

Inventory clouds, accounts, projects, platform services, workloads, environments, and providers.

### Step 2: Classify assets and risks

Identify data, criticality, access permissions, dependencies, and obligations.

### Step 3: Define control objectives

Translate governance requirements and risks into specific, verifiable objectives.

### Step 4: Design baselines and guardrails

Define policies, standard configurations, permitted exceptions, and enforcement levels.

### Step 5: Assign owners and authorities

Designate platform owners, control owners, workload owners, risk owners, and approvers.

### Step 6: Implement enforcement mechanisms

Use policy as code, IaC, IAM, network controls, logging, and posture management tools.

### Step 7: Test

Verify valid cases, violations, exceptions, false positives, and workload impact.

### Step 8: Phased rollout

Apply to pilot scopes or audit mode where appropriate, then expand per plan.

### Step 9: Monitor and detect drift

Collect states, alerts, findings, and metrics; designate handlers.

### Step 10: Remediation and exceptions

Remediate deviations, evaluate exceptions, verify effectiveness, and escalate.

### Step 11: Report and review

Aggregate coverage, risks, exceptions, findings, and trends for leadership.

### Step 12: Improve

Update baselines, policies, templates, and workflows based on changes, incidents, and lessons.

### Operational flow

~~~text
Inventory and classification
          |
          v
Risk assessment and objective setting
          |
          v
Baselines / Guardrails / Policy as Code
          |
          v
Testing and approval
          |
          v
Phased deployment
          |
          v
Enforcement and monitoring
          |
          v
Findings / Drift / Exceptions
          |
          v
Remediation and verification
          |
          v
Reporting, evidence, and improvement
~~~

## 28. Roles and responsibilities

Platform controls involve multiple teams. Distinguish platform owners, workload owners, risk owners, and control operators.

| Role | Typical responsibility |
|---|---|
| Board/Executive governance | Approve principles, appetite, and escalations exceeding authority |
| Platform owner | Accountable for platform, architecture, capacity, and operations |
| Platform engineering | Build landing zones, templates, automation, and shared services |
| Cloud/Infrastructure operations | Operate resources, configurations, networking, and resilience |
| CISO/Cloud security | Define baselines, guardrails, and security requirements |
| IAM owner | Manage identities, roles, permissions, and access reviews |
| Network owner | Manage segmentation, flows, and connectivity |
| Data owner | Classify data and approve usage permissions |
| Workload/application owner | Accountable for applications, data, and workload configurations |
| Risk/compliance | Track risks, obligations, exceptions, and reporting |
| FinOps | Track costs, budgets, and resource optimization |
| Internal audit | Independently evaluate control design and effectiveness |

### Illustrative RACI

RACI comprises Responsible, Accountable, Consulted, and Informed.

| Activity | Platform owner | Platform engineering | CISO/Cloud security | Workload owner | Risk/compliance |
|---|---|---|---|---|---|
| Define baselines | A | R | R/C | C | C |
| Build guardrails/policies | A | R | R | C | C |
| Deploy landing zone | A | R | C | I | I |
| Deploy workloads | C | C | C | A/R | I |
| Monitor drift | A | R | R | C | C |
| Remediate platform findings | A | R | C | C | I |
| Remediate workload findings | C | C | C | A/R | I |
| Approve exceptions | C | I | R/C | R | A per authority |
| Report critical risks | R | C | R | C | A/C per charter |

RACI must be adapted to actual structure. Do not let the platform team unilaterally accept all workload risks; workload owners remain accountable for their application's purpose and data.

## 29. Metrics and KPIs/KRIs

Metrics must reflect control coverage, operational quality, and risk.

| Metric | Meaning | Usage |
|---|---|---|
| Percentage of accounts in inventory | Scope completeness | Detect unmanaged accounts/projects |
| Percentage of resources with owners | Accountability | Address orphaned resources |
| Percentage of resources meeting baselines | Configuration compliance | Analyze by environment and criticality |
| Number of unresolved critical drifts | Existing configuration risk | Escalate per deadline |
| Finding remediation time | Remediation effectiveness | Compare by severity and owner |
| Percentage of privileged permissions reviewed | IAM governance quality | Detect lingering privileges |
| Percentage of critical log sources active | Observability | Alert on monitoring gaps |
| Percentage of workloads with tested backups | Resilience | Compare against RTO/RPO |
| Number of overdue exceptions | Prolonged risk | Require action or re-approval |
| Percentage of pipelines using short-lived identities | Reduction of long-lived credentials | Track adoption |
| Number of platform changes causing incidents | Change impact | Analyze root cause and controls |
| Cost of ownerless resources | Waste and missing governance | Verify before reclamation |

### Leading and lagging indicators

Leading indicators may include the percentage of new resources created from standard templates, upcoming expiring exceptions, or percentage of tested policies. Lagging indicators include misconfiguration incidents, unintentionally public resources, and log outages.

Do not use a single overall posture score to declare a platform secure. Examine severity, scope, duration, and criticality of each finding.

## 30. Practical example: building a landing zone for a cloud platform

### Context

An organization scales its cloud usage to deploy multiple internal applications and customer services. Teams need to self-provision resources while the platform must maintain common requirements for IAM, networking, logging, data, and costs.

### Control design

The platform team builds an organization and account structure by environment, sets up identity federation, MFA for administrative privileges, a network hub, central logging, KMS, and policy baselines.

IaC templates create resources with owner, application, environment, and cost center tags. The policy engine validates deployment regions, storage configurations, network exposure, and logging.

### Rollout

The team pilots on a non-production account. Policies initially run in audit mode to identify false positives and impact. After tuning, critical policies switch to enforcement. Pipelines validate IaC prior to apply.

### Findings

A workload needs to open an outbound connection to integrate with a partner, but the default baseline blocks egress. The owner submits a request stating destination, protocol, purpose, duration, and monitoring measures. The network owner and security review assess risk, approve minimum scope, and set a review date.

### Monitoring

Dashboards track ownerless resources, public storage, administrative privileges, log sources, findings, and overdue exceptions. Findings are assigned to owners and tracked through verification.

### Outcome

Teams can self-serve within standard boundaries; the platform team maintains guardrails and visibility; leadership has evidence of scope, exceptions, and residual risk.

## 31. Practical example: controlling a Kubernetes platform

### Context

An organization operates a shared Kubernetes platform for multiple product teams. Risks include overly privileged workloads, untrusted images, leaked secrets, unsegmented networks, and incomplete audit logs.

### Guardrails

- Namespaces carry owner and environment tags.
- RBAC is scoped by namespace and job function.
- Dedicated service accounts for workloads.
- Images sourced from managed registries.
- Admission policies validate configurations.
- Restrict privileged containers and host mounts.
- Network policies limit flows.
- Secrets fetched from secret managers.
- Audit logs forwarded to central systems.
- Nodes and control planes updated on schedule.

### Monitoring

Policy engines and runtime monitoring detect baseline-violating workloads, anomalous permissions, vulnerable images, or cluster changes. Each finding links to the namespace owner and severity.

### Exception handling

A legacy workload requires special privileges to access hardware. The owner must prove the need, restrict nodes and namespaces, apply extra monitoring, define an expiration, and plan dependency removal. The exception is reviewed on schedule.

### Verification

After remediation, re-check manifests, policy results, runtime state, and logs. Do not close a finding simply because a pipeline succeeded if the live state still violates policy.

## 32. Common mistakes

- **Deploying only tools:** having scanners without owners and remediation.
- **No inventory:** not knowing which resources are in scope.
- **Using broad administrative privileges:** increasing impact when identities or pipelines are compromised.
- **Controlling only the control plane:** overlooking actual data and operations on the data plane.
- **Baselines disconnected from risk:** rigid policies or missing critical controls.
- **Untested Policy as Code:** blocking valid operations or letting misconfigurations pass.
- **Not managing drift:** actual state differs from source code without remediation.
- **Auto-remediating without assessment:** remediation causes workload outages.
- **Not managing exceptions:** exceptions have no expiration or owner.
- **Relying solely on provider certifications:** overlooking organizational configuration responsibilities.
- **Missing logging:** unable to investigate changes or access.
- **Not testing restores:** having backups that fail recovery.
- **Pipelines using long-lived secrets:** elevating credential leak risk.
- **Not separating environments:** production data and permissions spill into test environments.
- **Not tracking dependencies:** shared service changes cause widespread impacts.
- **Optimizing costs by disabling controls:** creating security and evidence gaps.
- **Measuring posture with a single score:** masking critical findings.
- **Not updating documentation:** stale baselines, owners, and architectures.

## 33. Platform control checklist

When building or reviewing a platform, confirm:

- Organization, account, project, and workload scopes are inventoried.
- Production/non-production boundaries are defined.
- Approved landing zones and baselines exist.
- Administrative identities use federation/MFA and least privilege.
- Workload identities and pipelines have limited permissions.
- Network segmentation and egress are controlled.
- Storage, databases, and sensitive data have protective configurations.
- KMS, secrets, and certificates have owners and lifecycles.
- Compute/containers have image, runtime, and patch baselines.
- CI/CD and IaC have reviews, policy validation, and logs.
- Logging covers critical sources with alerts on source loss.
- Drift and findings have owners, severities, and remediation deadlines.
- Exceptions have approvals, compensating controls, and expiration dates.
- Backups/restores are tested per service requirements.
- Platform changes have impact assessments and rollbacks.
- Providers and shared responsibilities are defined.
- Evidence is protected and traceable.
- KPIs/KRIs support decisions and improvement.

## 34. Conclusion

Platform control is the set of governance and technical controls maintaining cloud and platforms in a state aligned with objectives, obligations, and acceptable risk. It spans resource boundaries, identity, networking, workloads, data, pipelines, secrets, logging, backups, configurations, and providers.

An effective program begins with inventory and risk classification, defines baselines and guardrails, applies policy as code and IaC, restricts administrative privileges, monitors drift, handles findings, and manages time-bound exceptions. Controls must combine preventive, detective, corrective, and compensating controls, supported by owners, authority, evidence, and metrics. When platform control is integrated into design and operations, teams can use platforms consistently, observably, and accountably while the organization maintains information security risk control.
