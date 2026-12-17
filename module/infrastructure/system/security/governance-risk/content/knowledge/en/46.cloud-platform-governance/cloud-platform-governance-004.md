# Cloud security baseline

Cloud platforms enable organizations to deploy services rapidly, scale flexibly, and consume infrastructure on demand. However, moving systems to the cloud also changes how an organization manages identities, networks, data, configurations, logs, providers, and operational responsibilities. A publicly exposed storage resource, an overly broad administrative role, or an unrecoverable backup can create major risks even when the provider protects the physical infrastructure well.

A cloud security baseline is the set of minimum security configuration and control requirements that every in-scope cloud account, subscription, project, landing zone, workload, or service must meet. A baseline translates the organization's policies and risk appetite into requirements that can be deployed, verified, monitored, and evidenced. It provides a consistent starting point for platform, development, operations, information security, and audit teams.

A baseline is not a single configuration applied regardless of context. Control levels must be based on service type, data, criticality, deployment model, obligations, and responsibilities between the customer and the provider. This lesson explains how to build, deploy, and govern a cloud security baseline—from the shared responsibility model and landing zone structure to identity, networking, data, logging, workloads, resilience, compliance monitoring, and exception management.

## 1. What is a cloud security baseline?

A cloud security baseline is an organization-approved set of foundational security requirements for cloud environments. Each requirement must describe the desired state, applicable scope, verification method, accountable party, and handling when non-compliant.

A baseline typically includes:

- Principles for organizing accounts, subscriptions, projects, tenants, and environments.
- Identity, authentication, authorization, and privileged account management requirements.
- Network segmentation, Internet connectivity, and private connectivity rules.
- Data classification, encryption, storage, sharing, and deletion requirements.
- Management of configurations, resources, images, workloads, and foundational services.
- Log collection, monitoring, alerting, and evidence preservation.
- Backup, recovery, availability, and incident response.
- Vulnerability, patch, change, and software supply chain management.
- Provider, third-party service, and data location management.
- Compliance verification, deviation handling, and exception management.

A baseline must distinguish three layers:

| Layer | Content | Example |
|---|---|---|
| Policy | Outcomes and principles required by the organization | Resources holding sensitive data must be protected with appropriate access controls and encryption |
| Baseline | Verifiable minimum configuration state | Storage buckets must not allow public access; encryption at rest must be enabled |
| Implementation guidance | How to achieve the baseline on a specific platform or service | How to use policies, roles, encryption keys, and logging on the chosen cloud provider |

A baseline must be specific enough to verify without being tightly coupled to a volatile product UI. When platforms or services change, the organization updates implementation guidance and assesses the impact on baseline requirements.

## 2. Objectives and design principles

A quality cloud security baseline must achieve the following objectives:

1. **Reduce misconfigurations:** Prevent common states such as unintended public storage, exposed management ports, disabled logging, or overly broad permissions.
2. **Establish accountability:** Clarify which parts the provider is responsible for and which parts the customer must configure, monitor, or operate.
3. **Create a secure shared environment:** Provide a standard foundation for teams to deploy workloads without reinventing foundational controls.
4. **Support compliance:** Link configuration requirements to legal, contractual, policy, and organizational standard obligations.
5. **Enable automation:** Translate requirements into policies, template configurations, pipeline checks, and continuous monitoring where possible.
6. **Produce evidence:** Retain configuration states, check results, exceptions, remediation actions, and approvers.
7. **Align with risk:** Apply higher controls for sensitive data, critical services, privileged accounts, and high-impact data flows.

Key design principles:

- **Secure by default:** Initial configurations are secure; unnecessary features or access paths are disabled.
- **Least privilege:** Identities and workloads have minimal permissions.
- **Defense in depth:** Combine multiple control layers so a single failure does not remove all protection.
- **Central guardrails, local accountability:** The central platform sets protective guardrails; workload teams remain accountable for their data and applications.
- **Immutable and traceable changes:** Critical configuration changes must be controlled, recorded, and traceable.
- **Continuous verification:** Verify actual state rather than relying solely on initial designs or commitments.
- **Recoverability:** Be able to detect, isolate, and recover when preventive controls fail.

## 3. Shared responsibility model

In cloud services, providers and customers share security responsibilities, but boundaries shift depending on the service model and deployment configuration.

### 3.1. IaaS, PaaS, and SaaS

| Model | Provider typically manages | Customer typically manages |
|---|---|---|
| IaaS | Data centers, hardware, virtualization layer, and part of foundational networking | Guest OS, virtual network configuration, identities, applications, data, encryption, and service-level monitoring |
| PaaS | Infrastructure, underlying OS, runtime, or service platform per contract scope | Identities, service configuration, data, application permissions, secrets, integrations, and platform usage |
| SaaS | Application and service infrastructure per contract | User identities, permissions, input/output data, tenant configuration, integrations, endpoints, and account activity monitoring |

This table is general. Specific boundaries must be verified against the provider's services, features, contracts, and responsibility documentation. A PaaS service may offer multiple configuration modes; customers may still have to manage permissions, networking, data, keys, and logs.

### 3.2. Responsibility matrix

For each control, the organization should determine:

- What part the provider is responsible for designing or operating.
- Which features the customer must configure or enable.
- Which guardrails the internal platform team manages.
- Which application controls the workload team must implement.
- Who verifies and provides evidence.
- Who handles deviations or incidents.

For instance, a provider may protect the physical storage infrastructure, but the customer is responsible for configuring bucket access permissions, classifying data, managing keys, and checking public sharing. If an organization relies solely on the statement "the provider secures the service," customer-side configuration responsibilities may be missed.

### 3.3. Tying accountability to risk decisions

Every cloud risk needs an accountable person within the organization, even when the cause lies in a provider's service. The risk owner must track impacts on objectives, ensure actions are taken, and escalate when exceeding authority. A provider may execute a control, but does not automatically replace the organization's accountability for its data and services.

## 4. Cloud environment organization and landing zones

A landing zone is a standardized initial cloud foundation enabling the organization to deploy workloads consistently. It typically includes account or project structure, identity, networking, logging, policies, foundational security, and provisioning workflows.

### 4.1. Hierarchy and environment separation

Organizations must decide how to organize:

- Top-level organization or tenant.
- Management groups, folders, or account groups.
- Subscriptions, projects, accounts, or workload boundaries.
- Development, test, staging, and production environments.
- Data scopes, business units, products, or criticality levels.

Separation limits impact if an account or workload is compromised while supporting scoped policies and budgets. Avoid overly complex structures that become unmanageable; each boundary needs a clear security, operational, cost, or accountability purpose.

### 4.2. Platform accounts and workload accounts

A common model separates platform accounts or projects for shared functions such as:

- Identity and access management.
- Network connectivity and routing.
- Logging, monitoring, and alerting.
- Security, configuration checking, and key management.
- Shared services or operational tooling.

Workloads are deployed in separate scopes following approved templates. This separation limits application teams' administrative privileges over shared platforms and reduces the risk of a workload change affecting the entire organization.

### 4.3. Guardrails and policies

Guardrails are technical or procedural barriers preventing or detecting baseline-violating configurations. They can be categorized into:

- **Preventive:** Block creating inappropriate resources or configurations.
- **Detective:** Detect non-compliant resources or states.
- **Corrective:** Automatically or procedurally bring states back to approved levels.

Not every deviation should be auto-remediated. A configuration fix can disrupt services or alter business behavior. Automated remediation requires clear scope, testing, rollback capability, and exclusion conditions. For high-impact changes, release gates or approval requirements can be used.

### 4.4. Standard provisioning workflow

Workloads should be created from vetted templates via Infrastructure as Code (IaC) or controlled provisioning workflows. Base templates can provide networking, logging, encryption, roles, policies, and default configurations. Workload teams add application and data configurations as required.

Templates must have owners, versions, change processes, and testing evidence. Avoid manually copying an old configuration without knowing whether it remains compliant.

~~~mermaid
flowchart TD
    A["Workload request"] --> B["Classify data and criticality"]
    B --> C["Select landing zone / standard template"]
    C --> D["Provision via IaC"]
    D --> E["Apply guardrails and baseline"]
    E --> F["Verify configuration and permissions"]
    F --> G{"Meets baseline?"}
    G -->|Yes| H["Hand over workload operations"]
    G -->|No| I["Remediate or request exception"]
    I --> F
    H --> J["Continuous monitoring"]
~~~

## 5. Cloud identity and access governance

Identity is one of the most critical control planes of a cloud platform. Administrative permissions at the organization, tenant, subscription, or project level can impact multiple workloads and datasets.

Identity baselines should include:

- Using centralized identities and federating with enterprise identity sources where appropriate.
- Enabling MFA for users and especially for privileged accounts.
- Restricting standing administrative accounts; prioritizing time-bound and task-based access.
- Applying least privilege for users, groups, roles, and workload identities.
- Separating administrative accounts from daily working accounts.
- Restricting root or emergency accounts; monitoring and periodically testing them.
- Reviewing effective permissions, inherited permissions, custom roles, and unused accounts.
- Revoking permissions when staff, contractors, or engagements end.
- Managing workload identities instead of static keys where supported by the platform.
- Logging changes to roles, policies, keys, and authentication configurations.

### 5.1. Permission hierarchy

High-scope permissions can impact numerous resources. Distinguish organization administration, platform management, security administration, and workload operations permissions. Do not grant global administrative privileges just to solve a limited task.

Roles must be named by task and scope. Custom permissions must be reviewed to avoid unintentionally including sensitive actions such as creating identities, assigning roles, altering logging, or disabling policies.

### 5.2. Temporary access and emergency access

Temporary permissions should have expiration times, approvers, purposes, scopes, and usage evidence. Emergency access requires break-glass workflows, enhanced monitoring, alerting, and post-event reviews. Once the need ends, permissions and credentials must be revoked or rotated.

### 5.3. Workload identities and secrets

Applications, functions, containers, and pipelines frequently need to call APIs or access resources. Baselines should require:

- Dedicated identities for workloads or functional groups with clear accountability boundaries.
- Permissions restricted solely to needed resources and actions.
- Prioritizing short-lived tokens or credentials bound to the workload.
- Not embedding long-lived secrets in source code, images, or repositories.
- Storing secrets in approved secret management services.
- Processes for rotation, revocation, and investigation upon suspected secret exposure.
- Tracking credential creation and usage.

## 6. Network protection and connectivity boundaries

Cloud networks must be designed by purpose and trust level rather than assuming all resources in the same network are trustworthy.

Network baselines should consider:

- Segmenting networks by workload, environment, and sensitivity.
- Exposing endpoints publicly only with an approved business need.
- Restricting management ports and unnecessary protocols from the Internet.
- Using private connectivity for internal services or sensitive data where appropriate.
- Controlling ingress and egress on a need-to-connect basis.
- Managing DNS, routing, firewalls, security groups, and network policies.
- Controlling connectivity between tenants, accounts, and network zones.
- Protecting API gateways, load balancers, and TLS termination points.
- Monitoring network flows and critical configuration changes.

### 6.1. Segmentation and flow restriction

Each workload should accept connections only from necessary sources and connect only to destinations serving defined purposes. Consider east-west flows between workloads, administrative flows, data flows, and outbound Internet flows.

Broad allow rules such as "any source, any port" create a large attack surface. If temporary widening is needed to resolve an incident, set a time limit and a closure step.

### 6.2. Managing administrative access

Administrative access paths must be separated from regular user access. Prioritize dedicated management channels, strong authentication, compliant devices, logging, and source restrictions. Avoid exposing management interfaces directly to the Internet if safer access solutions exist.

### 6.3. Egress and third-party connectivity

Egress controls help prevent workloads from sending data to unauthorized destinations or downloading components from untrusted sources. Destination lists must be based on business needs and reviewed when integrations change. Third-party connections require an owner, purpose, exchanged data, authentication, and monitoring.

## 7. Data classification, storage, and protection

Data baselines must be based on classification and the impact if data is disclosed, altered, lost, or unavailable.

### 7.1. Data identification

Organizations must know which data is stored in which services, regions, accounts, and copies. Consider:

- Databases and object stores.
- Snapshots, backups, and replicas.
- Logs, telemetry, and analytics data.
- Caches, queues, temporary files, and exports.
- Data in development and test environments.
- Data processed by providers or subprocessors.

Do not rely on resource names to conclude data is non-sensitive. Maintain data owners, classification labels, and usage rules.

### 7.2. Data access permissions

Baselines must define:

- Disallowing public access without clear justification and approval.
- Separating read, write, delete, and share permissions by duty.
- Applying enhanced access controls and appropriate monitoring for sensitive data.
- Restricting, logging, and revoking provider access permissions.
- Controlling cross-tenant or cross-environment access.
- Logging sharing policy changes.

### 7.3. Encryption and key management

Encryption in transit and at rest are critical measures, but effectiveness depends on key management and access permissions. Baselines must specify:

- Which services or data types require encryption.
- Approved algorithms and configurations per internal standards.
- Who can create, use, rotate, disable, or delete keys.
- Customer-managed keys versus provider-managed keys.
- How key administration permissions are separated from data access permissions.
- How keys are backed up, recovered, and handled if exposed or lost.
- How key usage activities are logged and reviewed.

Encryption does not replace access control. An identity with permission to read data and use a valid key can still access the content. Therefore, combine data permissions, key permissions, monitoring, and segregation of duties.

### 7.4. Retention and deletion

Data must have a purpose, retention period, and deletion or anonymization rules. When a workload or account terminates, handle primary data, snapshots, backups, logs, exports, and data at providers. If data cannot be deleted immediately from backups, establish procedures to restrict access, record overwrite timelines, and handle it upon restoration.

## 8. Workload configuration and platform management

Workloads inherit partial protection from the platform, but still must meet specific requirements for OS, runtime, applications, containers, and data.

Baselines should stipulate:

- Using approved images and artifacts from vetted sources with versions and provenance.
- Disabling unnecessary services, ports, and features.
- Applying role-appropriate OS and runtime security configurations.
- Managing patches and vulnerabilities by risk level.
- Scanning images, dependencies, IaC, and secrets in pipelines.
- Restricting container execution privileges, host permissions, and workload privileges.
- Not running applications with elevated privileges unless necessary.
- Managing configurations and secrets outside images.
- Recording version, owner, environment, and end-of-support date.
- Verifying configurations after deployment and upon changes.

### 8.1. Infrastructure as Code

IaC describes infrastructure in code, enabling review, testing, reuse, and traceability. Baselines should require:

- Storing IaC code in managed repositories.
- Reviewing and approving changes based on risk level.
- Checking policies, secrets, and misconfigurations before applying.
- Protecting pipeline state and credentials.
- Restricting pipeline permissions to required environments and resources.
- Controlling drift between desired configuration and actual state.
- Maintaining rollback or recovery procedures when changes cause errors.

### 8.2. Vulnerability and patch management

Organizations need a resource and component inventory to determine vulnerability impact scope. Prioritize based on severity, exploitability, exposure, assets, data, and existing controls. For resources that cannot be patched immediately, establish mitigations, accountable owners, deadlines, and exception decisions.

## 9. Logging, monitoring, and detection

Without adequate logging, an organization struggles to detect anomalous behavior, investigate incidents, or prove controls operated.

Baselines should specify:

- Mandatory log sources: control plane, identity, network, workload, data access, key management, and security services.
- Events to record: sign-ins, permission changes, resource creation/deletion, policy changes, data access, and administrative actions.
- Time synchronization and source identification.
- Forwarding logs to centralized storage protected from unauthorized alteration.
- Segregating log access permissions and separating log administration from workload operations.
- Retention periods per legal, investigative, and business requirements.
- Monitoring log disabling, log configuration changes, and collection gaps.
- Alerting on high-impact actions and anomalous behaviors.

### 9.1. Monitoring use cases

Scenarios to consider include:

- Creating or modifying privileged accounts.
- Disabling logging, policies, alerts, or security services.
- Creating public storage resources or opening management ports.
- Accessing data in unusual volumes or from unusual locations.
- Changing encryption keys or key usage permissions.
- Creating new credentials or using secrets out of scope.
- Modifying network configurations that expand access flows.
- Creating workloads or accounts in unapproved regions.
- Disabling backups or changing retention policies.

### 9.2. Measuring logging quality

Do not measure log volume alone. Track source coverage, latency, completeness, queryability, time synchronization, alert handling rate, and time to detect. Logs containing personal data or secrets must also be minimized, masked, or appropriately access-controlled.

## 10. Backup, recovery, and resilience

A cloud security baseline must cover recovery from errors, attacks, accidental deletion, or provider outages. Having backups does not equate to proving the organization can recover.

Requirements should specify:

- Which data and workloads require backups.
- Backup frequency, retention duration, and copy locations.
- Separating backup deletion/modification permissions from primary system operational permissions.
- Protecting backups from unauthorized access and ransomware.
- Recovery Time Objective (RTO) and Recovery Point Objective (RPO).
- Restore testing based on criticality.
- Procedures to recover keys, configurations, identities, and dependencies.
- Contingency plans when regions, services, or providers are unavailable.

For critical services, restore capability should be tested independently of production and data verified post-restore. Test results should record actual timings, errors, corrective actions, and verifiers.

## 11. Provider and third-party service management

Cloud platforms frequently depend on infrastructure providers, SaaS, security services, DNS, CDNs, monitoring, and subprocessors. Baselines must link to third-party governance programs.

Common requirements include:

- Assessing providers before use based on criticality and data.
- Defining the responsibility model and controls the customer must implement.
- Reviewing assurance reports, certifications, scopes, and exceptions.
- Identifying storage locations, support locations, and data transfer flows.
- Controlling subprocessors and support access permissions.
- Specifying incident notification, investigation coordination, and evidence provision.
- Evaluating SLAs, resilience, and termination conditions.
- Tracking service changes, terms, and risk posture.
- Maintaining plans for data export, deletion, and transition upon exit.

Do not treat a provider's certification as evidence that all customer configurations are secure. Determine certification scope, covered services, period, exceptions, and controls the customer must implement independently.

## 12. Compliance, policy-as-code, and continuous monitoring

Baselines should link each requirement to a source obligation or governance decision. A requirement may originate from internal policy, contracts, laws, standards, risk models, or customer demands.

### 12.1. Translating requirements into checks

A good baseline requirement must:

- Have a unique ID and description.
- State applicable scope and exclusion conditions.
- Describe the desired configuration state.
- Specify validation methods and evidence.
- Have an owner and evaluation frequency.
- Have a severity rating when non-compliant.
- Have deviation handling and exception workflows.

Example:

| ID | Requirement | Validation method | Action on deviation |
|---|---|---|---|
| CLD-IAM-01 | Privileged accounts must enable MFA | Check authentication status of privileged identities | Block new grants or create urgent remediation ticket |
| CLD-DATA-02 | Storage containing sensitive data must not be public | Check policy and effective access permissions | Block deployment or isolate public permissions |
| CLD-LOG-03 | Administrative events must be forwarded to the central log system | Check log sources and receipt timestamps | Alert, open incident, and restore log pipeline |
| CLD-BKP-04 | Critical workloads must have backups and restore tests | Check policies, copies, and restore test results | Escalate to service owner and plan remediation |

### 12.2. Policy-as-code

Policy-as-code expresses governance rules as machine-evaluable policies. It can block unauthorized configurations, alert on deviations, or require approvals. Policies must undergo version control, review, testing, change authorization, and release processes just like source code.

Do not enable blocking mode broadly before understanding the impact on existing workloads. Start in audit mode, measure deviations, triage valid cases, and test in a small scope before enforcing.

### 12.3. Drift and continuous verification

Configuration drift is the discrepancy between approved state and actual state. Drift can arise from manual operations, emergency changes, differing pipelines, or provider service updates. Monitoring systems must detect, assess impact, and restore or record exceptions per procedure.

## 13. Exception and baseline deviation management

Not every workload can meet every requirement immediately. However, exceptions must be time-bound and risk-based.

An exception record must contain:

- Baseline requirement ID and affected resources.
- Description of deviation, scope, and rationale.
- Potentially affected data, services, and objectives.
- Residual risk assessment.
- Alternatives or compensating controls.
- Risk owner and authorized approver.
- Duration, review date, and expiration conditions.
- Remediation plan, executor, and evidence.

Do not accept indefinite exceptions simply because a workload is legacy or a provider lacks feature support. Consider isolation, permission reduction, increased monitoring, data restriction, or service migration. When conditions change, exceptions must be re-evaluated.

## 14. Process for building and deploying a baseline

A workflow may consist of:

1. **Define scope:** Select platforms, service types, accounts, workloads, environments, and data.
2. **Classify risks:** Determine criticality, data, exposure, and obligations.
3. **Define responsibility model:** Specify what the provider, central platform, and workload teams are accountable for.
4. **Gather requirements:** Link policies, obligations, contracts, and standards.
5. **Design baseline:** Define requirements, scope, priority, validation methods, and evidence.
6. **Build landing zone:** Create structure, identity, network, logs, policies, and IaC templates.
7. **Test:** Test on representative environments to confirm no unintended disruptions.
8. **Phased rollout:** Apply to pilot scopes first, then expand.
9. **Measure and remediate deviations:** Triage findings, assign owners, deadlines, and measures.
10. **Manage exceptions:** Approve, track, review, and close exceptions.
11. **Continuous monitoring:** Track configurations, policies, logs, vulnerabilities, and changes.
12. **Review baseline:** Update based on new services, incidents, changing obligations, and operational lessons.

## 15. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Executive leadership / governance body | Approve policies, risk appetite, and resources |
| Cloud platform owner | Accountable for platform architecture, landing zone, and guardrails |
| Cloud security architect | Design baselines, control models, and technical guidance |
| IAM / security operations | Manage identities, monitoring, alerts, and incident handling |
| Network / infrastructure team | Manage networking, connectivity, core configurations, and resilience |
| Workload owner | Accountable for workload data, applications, configuration, and risks |
| Data owner / privacy | Classify data, processing purposes, access permissions, and retention requirements |
| Procurement / vendor risk | Assess providers, contracts, assurance, and service changes |
| Risk / compliance | Track obligations, risk appetite, exceptions, and reporting |
| Internal audit | Independently evaluate baseline design and effectiveness |

A control may involve multiple parties, but one primary accountable party and one approval contact must be designated. For example, the platform team operates policies blocking public storage; the workload team classifies data and ensures appropriate sharing permissions; the risk owner decides exceptions within their authority.

## 16. Baseline tracking metrics

Metrics must reflect both compliance levels and control quality:

| Metric | Meaning |
|---|---|
| Percentage of workloads deployed from standard templates | Adoption of approved landing zones and IaC |
| Percentage of resources meeting baseline | Configuration compliance across defined scope |
| Number of critical deviations | Configurations potentially creating high exposure |
| Deviation remediation time | Ability to return configurations to permitted states |
| Percentage of privileged accounts with MFA | Strong authentication control coverage |
| Percentage of resources with owners and data labels | Accountability and classification capability |
| Percentage of log sources delivering successfully | Monitoring coverage and continuity |
| Percentage of critical workloads with tested backups | Verified resilience capability |
| Number of overdue exceptions | Risks persisting outside baselines without review |
| Percentage of policies tested and versioned | Policy change management quality |
| Number of incidents linked to misconfiguration | Actual outcome of the baseline program |

When reporting, state the denominator and scope. For instance, a baseline compliance rate is only meaningful when knowing which resources are in scope, which resource types were checked, and the collection timestamp. Avoid using aggregate percentages to mask a small number of critical deviations in vital services.

## 17. Practical example: Landing zone for a customer service

An enterprise deploys a customer service on a cloud platform. The service includes a web frontend, API, customer database, notification service, and analytics tool. Data includes identity information, contact details, support request history, and some transaction data. The service has development, test, and production environments.

### 17.1. Classification and organization

The project team identifies personal and transaction data needing protection, service criticality, processing regions, and participating providers. Production is separated from development and testing; platform accounts managing identity, networking, logs, and policies are separated from workload accounts.

### 17.2. Applied baseline

| Control domain | Workload requirement | Evidence |
|---|---|---|
| Identity | MFA for administration; task-based roles; least privilege for workloads | Role list, MFA check results, and grant logs |
| Network | Public API via managed entry point; database receives no direct Internet connections | Network diagrams, rules, and check results |
| Data | Encryption in transit and at rest; role-based read/write; no public storage | Encryption configs, policies, and effective permissions |
| Secrets | Secrets in secret management service; pipelines contain no long-lived keys | Secret scan results and permission configs |
| Logging | Administrative, data access, and application logs sent to central system | Log source table, ingestion status, and alerts |
| Workload | Vetted images; risk-based patching; IaC configurations reviewed | Scan results, pull requests, and drift reports |
| Backup | Database backed up, RPO/RTO targets, and restore testing | Backup policies and restore test minutes |
| Provider | Notification service assessed; data and access permissions restricted | Assessment records, contracts, and integration configs |

### 17.3. Deviation detection

During an audit, the team discovers a bucket holding customer support data exports with broader access permissions than the baseline. The team must identify the data, permission scope, duration of exposure, actual accessibility, and whether unauthorized access occurred. Initial actions may include narrowing permissions, blocking public sharing, preserving logs, and assessing impact. Next, the workload owner confirms data classification, the platform team checks policies to prevent recurrence, and the risk owner tracks results.

If the bucket must be shared with a support vendor, the organization must define the purpose, minimum data, recipient identity, duration, and contractual terms. Opening permissions must not be done merely for technical convenience.

### 17.4. Exception decision

Suppose a legacy component does not yet support short-lived workload identity mechanisms. The project team proposes using static credentials during the transition period. The exception must specify scope, secret storage location, minimal permissions, rotation method, monitoring, duration, upgrade plan, and approver. If compensating controls are not strong enough or risk exceeds appetite, change the design or hold deployment.

## 18. Common mistakes

- **Assuming the provider holds full responsibility:** Overlooking customer-side configurations and responsibilities.
- **Using one baseline for all services:** Fails to reflect differences among SaaS, PaaS, IaaS, and criticality levels.
- **Checking only at deployment:** Configurations can drift after the system enters operation.
- **Relying solely on provider certifications:** Fails to inspect scope, exceptions, and customer responsibilities.
- **Granting overly broad administrative permissions:** Increases impact if an account is compromised.
- **No network segmentation:** One compromised workload can reach many resources.
- **Encrypting with weak key management:** Identities with key usage permissions can still read data.
- **Overlooking logs and secondary data:** Failing to account for copies, snapshots, logs, or test environments.
- **Auto-remediating every deviation:** Can cause outages or break valid configurations.
- **Not testing recovery:** Having backups that cannot be restored when needed.
- **Time-unlimited exceptions:** Deviations become permanent configurations.
- **Not defining owners:** Nobody is accountable for remediating non-compliant resources.

## 19. Self-check

Before putting a workload into operation or reviewing a baseline, ask:

1. Is the responsibility model among provider, platform team, and workload team clear?
2. Are accounts, projects, subscriptions, and environments organized by logical governance boundaries?
3. Do user, administrator, and workload identities have least privilege and owners?
4. Are network flows and public endpoints approved, segmented, and monitored?
5. Is data classified, encrypted, access-controlled, and assigned retention periods?
6. Are IaC, images, secrets, dependencies, and workload configurations checked?
7. Are critical logs centrally collected, protected, and monitored?
8. Have backups and recovery capabilities been tested against RTO/RPO?
9. Have providers and subprocessors been assessed based on data and criticality?
10. Do deviations and exceptions have accountable parties, durations, approvals, and evidence?

**Applied exercise:** A team is preparing to deploy an employee records management application in the cloud. The app uses a web frontend, API, database, object storage, email service, and an analytics provider. Build a minimum baseline for the landing zone and workload: define account/environment boundaries, responsibility model, IAM, networking, data, key, logging, backup, IaC, and monitoring requirements. Write at least eight requirements with codes, validation methods, owners, and actions upon deviation. Then analyze a scenario where object storage is unintentionally exposed publicly, and propose a handling process, evidence to preserve, recurrence prevention, and escalation conditions.

A cloud security baseline is effective when requirements are translated into standard configurations, automated checks, continuous monitoring, and clear accountability. When baselines are governed by risk and updated alongside platform changes, organizations can deploy workloads faster in a consistent environment while controlling deviations and proving security posture with evidence.
