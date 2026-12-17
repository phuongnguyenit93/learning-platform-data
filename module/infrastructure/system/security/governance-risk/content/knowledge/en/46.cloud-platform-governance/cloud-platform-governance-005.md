# Configuration compliance

## 1. What is configuration compliance?

**Configuration compliance** is the activity of defining, implementing, monitoring, and demonstrating that the configurations of systems, cloud services, and platforms meet organization-approved baselines, policies, technical standards, and governance requirements. This activity checks actual configuration states against desired states, detects deviations, assesses impact levels, and tracks remediation.

In cloud environments, many resources are created and modified via management consoles, APIs, Infrastructure as Code (IaC), pipelines, or automated services. A small change such as expanding IAM permissions, making storage public, disabling logs, or modifying network rules can affect multiple systems and datasets. Therefore, organizations must define which configurations are permitted, which are prohibited, who has permission to change them, and how deviations are detected throughout the resource lifecycle.

For example, a baseline stipulates that buckets storing customer data must block public access, enable encryption at rest, record access logs, and allow only approved roles to read data. Configuration compliance checks the actual configurations of in-scope buckets, identifies non-compliant buckets, assesses affected data and permissions, creates remediation actions, and retains post-fix verification evidence.

In the **SECURITY_GOVERNANCE_RISK** module, configuration compliance connects cloud and platform governance with the risk register, control library, regulatory mapping, vendor governance, and change governance. The goal is to turn security requirements into verifiable configurations, maintain an evidenced compliance posture, and help leadership understand residual risk.

## 2. Why is configuration compliance management necessary?

Cloud and platforms have a high pace of change. Resources can be created in minutes, permissions can be expanded by pipelines, and one configuration change can affect multiple environments. If checked only at deployment time, deviations can emerge afterward undetected.

Configuration compliance helps organizations:

- Standardize minimum configurations for accounts, networks, compute, storage, databases, and foundational services.
- Reduce configuration errors and limit settings that expose data or unnecessarily expand permissions.
- Detect configurations drifting from baselines after deployment.
- Clarify responsibilities among cloud, platform, application, and data owner teams.
- Produce evidence of configuration state at the time of assessment.
- Prioritize remediation based on risk level and asset criticality.
- Support audits, customer assessments, and mapping requirements to controls.
- Maintain guardrails to prevent new insecure configurations from being created.

Configuration compliance is not merely achieving a tool score. Organizations need to know which baseline applies, which resources are in scope, whether findings are accurate, which risks deviations affect, and who is accountable for handling them.

## 3. Distinguishing configuration compliance from related concepts

| Concept | Focus | Example |
|---|---|---|
| Configuration compliance | Do configurations meet approved baselines and requirements? | Storage is not public, encryption is enabled, logs are sent to a central system |
| Vulnerability management | Are there software or system weaknesses requiring remediation? | VM running a library version with a vulnerability |
| Security posture management | Overall security posture of resources, identities, networks, data, and workloads | Aggregating misconfigurations, exposures, vulnerabilities, and risks |
| Change management | Are configuration changes proposed, assessed, approved, and recorded? | Modifying firewall rules via a change request |
| Configuration management | How are configurations managed, versioned, and maintained? | Storing standard configurations in a repository and deploying via pipelines |
| Compliance assessment | Does the organization meet applicable requirements in the assessment scope? | Evaluating contractual or framework requirements across multiple controls and evidence |

A configuration may meet a baseline while the system still has software vulnerabilities. Conversely, software may be fully patched while storage remains publicly configured. These activities complement one another and must be linked within risk governance.

Configuration compliance also does not equate to compliance certification. A tool reporting compliant configurations provides only part of the evidence; compliance conclusions also depend on scope, requirements, processes, accountability, operating effectiveness, and other evidence.

## 4. Configuration layers in cloud and platforms

Configuration scope typically spans multiple layers:

1. **Organization and account:** organizational structure, accounts, subscriptions, projects, inherited policies, and governance boundaries.
2. **Identity and access:** users, groups, roles, service accounts, federation, MFA, privileged permissions, and credentials.
3. **Network:** virtual networks, subnets, routes, firewalls, security groups, load balancers, private endpoints, and ingress/egress connectivity.
4. **Compute:** virtual machines, images, operating systems, container hosts, runtimes, metadata services, and administrative configurations.
5. **Storage and database:** buckets, volumes, snapshots, databases, access permissions, encryption, backups, and retention.
6. **Application platform:** API gateways, web applications, serverless, message brokers, orchestration, and integration services.
7. **Logging and monitoring:** audit logs, flow logs, metrics, alerts, time synchronization, retention, and SIEM integration.
8. **Secrets and cryptography:** secret stores, key management, certificates, rotation, key usage permissions, and secret protection.
9. **Resilience:** backups, replication, availability zones, failover, recovery, and resource limits.
10. **Container and Kubernetes:** clusters, namespaces, workload identities, admission policies, network policies, image registries, and runtime security.

Not every layer is managed by the same team. Accountability scope must be defined by service model—such as IaaS, PaaS, SaaS, or shared platforms. Some configurations belong to the cloud provider, some to the customer, and some require coordination.

## 5. Requirement sources and configuration baselines

A configuration baseline is a set of technical and governance requirements defining the minimum or permitted state for a group of resources. Baselines can be built from:

- Information security policies and internal technical standards.
- Legal, contractual, and service commitment requirements determined to be applicable.
- Cloud provider secure configuration guides.
- Security benchmarks chosen by the organization, such as CIS Benchmarks.
- Frameworks or control catalogs such as NIST, ISO/IEC 27001, and suitable requirement sets.
- Threat models, risk assessments, and lessons learned from incidents.
- Architecture, operational, availability, and data classification requirements.

Do not copy a benchmark verbatim into policy without considering architecture, services, risk levels, and operational capability. A setting suited for traditional server environments may not suit serverless services or managed platforms. Baselines must be tailored with justification and approved according to authority.

### 5.1. Structure of a baseline

A baseline may contain:

| Field | Content |
|---|---|
| Baseline ID | Stable identifier |
| Name and objective | Protected resource or configuration group |
| Version | Content version and effective date |
| Scope | Cloud, account, project, region, workload, environment, and data type |
| Requirement | Requirement to be met |
| Rule | Verifiable configuration condition |
| Rationale | Security or operational justification |
| Severity | Severity level if configuration does not comply |
| Owner | Baseline owner and control owner |
| Validation method | Checking method, tool, or data source |
| Exception process | How to request, approve, and expire exceptions |
| Evidence | Data and reports to retain |
| Review date | Review date and update conditions |

### 5.2. Writing verifiable configuration requirements

Requirements must be stated specifically enough to determine pass or fail. For example:

- Not specific enough: "Storage must be secure."
- More specific: "Storage containing customer data in production environments must block public access; read and write permissions must be granted only to approved roles; encryption at rest must be enabled; access audit logs must be forwarded to the central log repository."

If a requirement uses words like "regularly," "appropriate," or "sufficiently strong," the baseline must define criteria or reference internal standards so assessors apply it consistently.

### 5.3. Distinguishing mandatory and recommended

A baseline may include:

- **Mandatory:** required within the applicable scope.
- **Recommended:** advised settings requiring contextual evaluation.
- **Conditional:** applies only under specific conditions, such as resources processing sensitive data.
- **Not applicable:** does not apply, with rationale and verifier.

Do not mix mandatory and recommended requirements into the same compliance percentage without explanation. An unimplemented recommendation is not necessarily an obligation violation, though it may still represent a risk-reduction opportunity.

## 6. Defining resource scope

Assessments are trustworthy only when the organization knows which resources are in scope. An inventory must be maintained sufficiently to identify:

- Organization, account, subscription, project, and region.
- Workload, application, VM, container, database, and storage.
- Business, technical, and data owners.
- Production, staging, development, and sandbox environments.
- Data classification level and service criticality.
- Dependencies and connections to vendors or external systems.
- Resource status: active, inactive, temporary, or decommissioned.

### 6.1. Detecting unmanaged resources

Resources may be created outside IaC workflows or standard accounts. Reconcile inventories from multiple sources such as cloud APIs, CMDB, IaC state, tags, billing, and monitoring platforms. Resources lacking owners or tags must be investigated; do not automatically assume they are ownerless and delete them.

### 6.2. Tagging and metadata

Tags can help identify owners, environments, applications, data levels, cost centers, and durations. For example:

~~~yaml
tags:
  application: customer-portal
  environment: production
  data_classification: confidential
  business_owner: customer-services
  technical_owner: platform-team
  cost_center: CC-204
  managed_by: terraform
~~~

Tags do not replace inventory or verification. Users may attach incorrect tags, resources may miss tags, or tags may be altered. Consistency checks, allowed value definitions, and actions for missing metadata are required.

## 7. Critical configuration control domains

### 7.1. Identity and Access Management

Common requirements:

- MFA for administrative and remote access based on risk level.
- Least privilege and segregation of duties.
- Restricting root or emergency accounts.
- Not using shared credentials when individual traceability is needed.
- Service accounts with clear owners, purposes, and permission scopes.
- Credentials, access keys, and tokens with expiration or appropriate rotation mechanisms.
- Permissions reviewed and revoked upon role changes or contract termination.
- Privileged activities logged and monitored.

When checking IAM, examine directly attached policies, inherited policies, groups, roles, trust relationships, impersonation permissions, and permissions capable of creating further permissions. Checking only user lists can miss indirect privilege escalation paths.

### 7.2. Network security

Network baselines may stipulate:

- Not opening management ports to the Internet without approval and appropriate controls.
- Restricting ingress and egress based on need.
- Segmenting network zones by trust level and workload type.
- Using private connectivity where appropriate.
- Controlling flows between workloads and data services.
- Logging network flows and critical rule changes.
- Reviewing unused or overly broad rules.

A rule allowing access from any source may signal an item to investigate, though not every broad rule carries the same risk. Evaluate port, protocol, destination, service, authentication capability, resource location, and protected data.

### 7.3. Storage and databases

Commonly checked configurations:

- Public access blocked per baseline.
- Access permissions based on identity and role.
- Encryption at rest and in transit.
- Key management and key usage permissions.
- Backup, retention, versioning, and recovery capability.
- Access and change audit logging.
- Data deletion per policy and contract.
- Protection of snapshots, exports, caches, and replicas.

Do not check only whether an encryption attribute is on or off. Determine which data is encrypted, who manages keys, who can decrypt, whether keys are protected, and whether backups are in scope.

### 7.4. Compute and workloads

Check standard images, OS versions, remote management settings, endpoint protection, metadata access, patching, hardening, monitoring agents, and workload permissions. For VMs or containers, review image sources, integrity, dependent libraries, execution privileges, and update mechanisms.

An image approved at creation time can become outdated. Define update cycles and ways to detect workloads running unsupported versions.

### 7.5. Logging and monitoring

Baselines must specify:

- Types of audit events to collect.
- Log sources and in-scope resources.
- Forwarding, storage, protection, and retention mechanisms.
- Time synchronization and event correlation capability.
- Alerts for privileged actions or critical configurations.
- Recipients, handling SLAs, and escalation mechanisms.
- Detection when logs are disabled, interrupted, or altered.

Having logs does not equate to effective monitoring. Verify that logs are delivered completely, queryable, protected, and that someone handles alerts.

### 7.6. Secrets and cryptographic configuration

Check whether secrets are stored in secret managers rather than source code or images; whether access permissions are restricted; whether secrets rotate; whether certificates are tracked for expiration; whether keys are managed by purpose and authorization; and whether key usage is logged.

Do not store real secret values in compliance reports or configuration examples. Evidence should show metadata, status, and check results without disclosing secret contents.

### 7.7. Containers and Kubernetes

For container platforms, baselines may include:

- Not running workloads with privileged permissions without justification.
- Restricting containers from running as root.
- Controlling image sources and scanning images before deployment.
- Limiting service account and workload identity permissions.
- Applying appropriate network policies.
- Protecting the API server and cluster access permissions.
- Using admission policies to block prohibited configurations.
- Protecting secrets, audit logs, and control plane configurations.
- Managing namespaces, quotas, and shared resources.

Distinguish the managed cluster provider's responsibilities from customer responsibilities for workloads, namespaces, identities, and network policies.

## 8. Shared responsibility in cloud configuration

Configuration responsibilities depend on the service model:

| Model | Provider typically manages | Customer typically manages |
|---|---|---|
| IaaS | Physical infrastructure, virtualization layer, and part of the platform | Guest OS, IAM, virtual networking, workloads, data, and application configurations |
| PaaS | Infrastructure, platform OS, and service-managed runtime | Data, identities, application permissions, service configurations, and integrations |
| SaaS | Application and service infrastructure per contract | Users, permissions, tenant configuration, data, devices, and usage |

This table is only a general model. Specific responsibilities must be determined from service documentation, contracts, and the provider's shared responsibility matrix.

An organization may configure its responsible portion correctly yet still depend on vendor controls. In such cases, evaluate vendor evidence, service scope, exceptions, and how the organization monitors shared responsibilities.

## 9. Desired state and observed state

Configuration compliance typically compares two states:

- **Desired state:** configuration defined in approved baselines or IaC.
- **Observed state:** actual configuration collected from cloud APIs, agents, scanners, control planes, or other data sources.

A rule can be expressed as a condition:

~~~text
Resource: production storage containing customer data
Requirement: public access is blocked
Expected: public_access = false
Observed: public_access = true
Result: Non-compliant
~~~

Results are trustworthy only when the observation source is sufficiently fresh, targets the right resources, and holds required read permissions. If a scanner cannot access an account or region, resources there must not be marked compliant; record status as unknown or not assessed.

### 9.1. Assessment statuses that should be separated

| Status | Meaning |
|---|---|
| Compliant | Checked and satisfies the rule within the defined scope and timestamp |
| Non-compliant | Checked and detected a non-conforming configuration |
| Unknown | Insufficient data or permissions to determine |
| Not assessed | Not yet included in the assessment run |
| Not applicable | Rule does not apply, with justification and verifier |
| Error | Tool or collection process encountered an error |
| Accepted exception | Deviation approved via process, with scope and expiration |

An accepted exception does not turn a deviating configuration into a compliant configuration. Reports should display approved exceptions separately so readers understand the risk still exists and is managed under conditions.

## 10. Configuration as Code and Policy as Code

### 10.1. Infrastructure as Code

Infrastructure as Code (IaC) describes infrastructure in code or configurations that can be version-controlled, reviewed, and deployed repeatably. For instance, platform teams use templates to create networks, storage, IAM roles, and logging.

IaC helps standardize configurations, reduce manual work, and create change trails. However, IaC does not automatically guarantee security. Templates can hold misconfigurations, shared modules can propagate errors, and resources created manually outside pipelines can still drift from baselines.

Required practices:

- Store infrastructure code in controlled repositories.
- Review and approve changes before merging.
- Scan configurations and secrets in pipelines.
- Use vetted modules or templates.
- Segregate permissions among authors, approvers, and deployment pipelines.
- Retain state, versions, and deployment results.
- Detect out-of-band resources or drift from desired state.

### 10.2. Policy as Code

Policy as Code expresses configuration requirements as rules executable automatically. Rules can run in pipelines, admission controllers, or cloud posture evaluation tools.

Simple logic example:

~~~text
IF resource.environment == "production"
AND resource.data_classification IN ["confidential", "restricted"]
THEN require:
  encryption_enabled == true
  public_access == false
  audit_logging == true
  owner_tag IS NOT EMPTY
~~~

Policies must be tested for compliant cases, non-compliant cases, valid exceptions, and missing data. An overly broad rule can block valid workloads; an overly narrow rule can miss resources. Require an owner, version, rationale, scope, effective date, and change workflow.

### 10.3. Preventive and detective guardrails

- **Preventive guardrail:** blocks unauthorized actions before configurations are applied—for example, a policy denying public storage creation in production accounts.
- **Detective guardrail:** detects deviations after configurations appear—for example, a scanner alerting on public storage created outside pipelines.

Organizations typically need both. Preventive guardrails can be limited by service capabilities or administrative privileges; detective controls catch what slips through and post-deployment changes.

Do not deploy preventive rules without suitable break-glass workflows for emergencies. Guardrail bypass permissions must be restricted, logged, approved, and post-audited.

## 11. Continuous compliance and configuration drift detection

**Configuration drift** is the divergence between actual configuration and desired configuration or approved baselines. Drift can arise from:

- Administrators making direct edits in the console.
- Pipelines or IaC modules changing out of sync.
- Cloud services updating defaults or changing APIs.
- Resources created outside standard workflows.
- Emergency changes not reconciled back into IaC.
- Policies or baselines being updated while legacy resources are not yet adjusted.
- Permissions or configurations altered by automation or vendors.

Continuous compliance is repeated or continuous assessment to detect non-compliant states and changes over time. Not every rule needs to run in real time; frequency should be based on change velocity and risk level.

### 11.1. Drift detection lifecycle

1. Collect observed state from designated sources.
2. Normalize data and identify in-scope resources.
3. Compare against effective baselines.
4. Record results, timestamps, and confidence levels.
5. Create findings for deviations needing action.
6. Assign owner, severity, due date, and action.
7. Remediate via approved change processes or pipelines.
8. Re-run checks to verify.
9. Retain evidence, close findings, or renew exceptions with proper authority.

### 11.2. Detect without auto-remediating every configuration

Auto-remediation can be useful for simple, evaluated, and reversible deviations. However, automatically modifying a configuration can cause outages or data loss without context. For example, closing a network port could cut connectivity for a critical service; deleting a role could break recovery jobs.

Before enabling auto-remediation, define:

- Finding types permitted for automated handling.
- Resource scope and exclusion conditions.
- Expected impact and rollback capability.
- Automation permissions and credential protection mechanisms.
- Testing in appropriate environments.
- Action logs, notifications, and accountable parties.
- Handling workflow when automation fails.

For high-impact changes, create a ticket or change request for authorized review first.

## 12. Assessing severity and prioritizing remediation

Do not prioritize findings solely on rule names or default tool scores. Assess:

- Asset sensitivity and criticality.
- Reachability from the Internet or untrusted zones.
- Permissions the configuration grants or allows.
- Data types and consequences if accessed, altered, or deleted.
- Exploitability and required preconditions.
- Other controls mitigating the risk.
- Exposure level and duration.
- Legal obligations, contracts, and risk appetite.

For example, two storage resources with public access enabled may carry different risk levels if one holds approved public data while the other holds customer records. Both must be checked against the baseline; remediation decisions and priorities must factor in data, purpose, and scope.

### 12.1. Reference prioritization matrix

| Level | Characteristics | Handling direction |
|---|---|---|
| Critical | Likely to cause severe impact, critical asset or sensitive data exposed; immediate action needed | Isolate or reduce exposure, escalate, and remediate urgently |
| High | Deviation creates significant access path or privilege affecting important services | Prioritize remediation within a short approved deadline |
| Medium | Deviation with more limited impact or multiple mitigating controls | Plan and track by risk level |
| Low | Minimal impact or standardization-focused deviation, yet still needs an owner and decision | Remediate on schedule or via improvement plans |

This is a reference scale. Organizations must define criteria, deadlines, and escalation levels. Avoid assigning rigid uniform deadlines across all environments or obligations.

## 13. Evaluating configuration exceptions

Some workloads may require configurations differing from the baseline due to compatibility, business requirements, or service limits. Exceptions must be managed with boundaries.

An exception request should state:

- Baseline rule and affected resources.
- Evidenced technical or business rationale.
- Scope, data, environment, and duration.
- Risk scenario and residual risk level.
- Compensating controls.
- Risk owner, control owner, and approver.
- Expiration date, review conditions, and remediation plan.

Do not use exceptions to bypass legal requirements or mandatory obligations the organization has no authority to waive. Even if internal baselines allow exceptions, check higher-order obligations.

### 13.1. Exception example

A legacy workload needs a network port to communicate with specialized hardware. The default baseline blocks that port. Operations requests an exception during migration. The record must specify source addresses, destinations, protocol, port, rationale, assets, duration, monitoring, and replacement plan. Where possible, restrict connectivity via private networks or gateways; enable logging and alerts; set an end date. Once the workload is upgraded, revoke the rule and verify with the scanner.

Approved exceptions remain deviations from the baseline. Reports should display status as `exception accepted` separately alongside expiration dates to avoid confusion with `compliant`.

## 14. Evidence for configuration compliance

Evidence must show which configurations were checked, where, when, and by what method. Sources may include:

- Cloud API query results or control plane configurations.
- CSPM or posture management tool reports.
- IaC plans, source code, policy check outputs, and pull request approvals.
- Cloud audit logs and configuration change logs.
- Resource inventories, tags, and owner relationships.
- Manual inspection results with appropriate minutes and screenshots.
- Remediation tickets, deployment results, and verification rescans.
- Exception records, approvals, and compensating controls.

### 14.1. Attributes of quality evidence

| Criterion | Question |
|---|---|
| Relevance | Does the evidence support the exact rule and control? |
| Scope | Does it cover the right accounts, regions, resources, and environments? |
| Currency | When was the data collected, and does it still reflect current state? |
| Authenticity | Is the data source verifiable and protected? |
| Completeness | Were any resources unscanned or lacking read permissions? |
| Traceability | Is it linked to findings, owners, changes, and actions? |
| Integrity | Are modification controls and appropriate retention in place? |

Screenshots can assist explanation but are generally insufficient as sole evidence without timestamp, account, region, resource ID, and verification source. Summary reports must record methodology, rule version, and collection scope.

### 14.2. Snapshots and continuous evidence

Snapshots show state at a single point in time. They are useful for periodic assessments but do not prove configurations remained compliant throughout the entire period. Continuous evidence can record changes or repeated check results, but completeness, data loss gaps, and collection error handling must be verified.

If a tool fails to scan an account or region, reports must clearly reflect the unassessed portion. Do not interpret "no findings" as "no deviations" when coverage is incomplete.

## 15. Linking baselines to risks, controls, and requirements

A configuration rule must link to the control objectives and risks it supports. For example:

| Baseline rule | Control objective | Mitigated risk | Evidence |
|---|---|---|---|
| Block public access for customer data storage | Prevent data access by unauthorized parties | Data leakage via public storage misconfiguration | Cloud config, access policy, audit log |
| MFA for administrative roles | Reduce risk of administrative account takeover | Compromised privileged accounts | IAM policy, MFA status, sign-in logs |
| Enable control plane audit logging | Detect and trace changes | Unauthorized or unapproved changes | Log configuration, delivery status, alert test |
| Restrict ingress to workloads | Reduce access surface | Exploitation of administrative or application services | Firewall rules, network flow logs |
| Protected and tested backups | Support data and service recovery | Data loss or prolonged outage | Backup policy, restore test, access logs |

One rule may support multiple risks and one risk may require multiple rules. Do not treat a single configuration finding as an entire risk scenario; consider causes, consequences, other controls, and residual risk.

When framework or contractual requirements enter regulatory mapping, crosswalks should link requirements to internal controls and baseline rules. Mappings show relationships; implementation and operational evidence must still be assessed separately.

## 16. Process for implementing a configuration compliance program

### Step 1. Define objectives and scope

Identify clouds, platforms, accounts, regions, workloads, data, environments, and vendor groups in scope. Document objectives such as reducing misconfigurations, supporting audits, or meeting customer requirements.

### Step 2. Gather requirement sources

Compile policies, baselines, benchmarks, obligations, and risk assessments. Determine versions, applicability, owners, and effective dates.

### Step 3. Build baselines

Translate requirements into concrete rules with rationale, severity, scope, validation methods, and exception workflows. Review with cloud, security, platform, application, and data owner teams.

### Step 4. Build inventory and tagging

Collect resources from cloud APIs and internal management sources. Identify owners, environments, data, criticality, and status. Route resources with unclear owners into verification workflows.

### Step 5. Select checking methods

Determine which rules are checked via IaC, cloud APIs, CSPM, agents, logs, or manual inspection. Document limits and required permissions for each method.

### Step 6. Test rules and scope

Test compliant, non-compliant, not applicable, exception, and unknown cases. Assess false positives, false negatives, and impacts of enabling preventive guardrails.

### Step 7. Deploy guardrails and monitoring

Prioritize preventive controls for clear requirements that can be safely automated. Complement with detective monitoring for out-of-pipeline deviations and post-deployment changes.

### Step 8. Evaluate and prioritize findings

Verify findings, assets, data, owners, exposure levels, and related risks. Separate true findings, false positives, unknowns, and exceptions.

### Step 9. Remediate and verify

Assign owners, actions, due dates, and acceptance criteria. Execute changes via approved workflows; re-run checks and retain verification evidence.

### Step 10. Report and improve

Aggregate coverage, status, gaps, exceptions, remediation times, and trends. Review baselines, rules, and scope when architecture, services, or requirements change.

~~~mermaid
flowchart TD
    A[Define objectives and scope] --> B[Gather requirements and baselines]
    B --> C[Inventory and tagging]
    C --> D[Select checking sources and tools]
    D --> E[Test rules]
    E --> F[Deploy guardrails and monitoring]
    F --> G[Detect, verify, and prioritize findings]
    G --> H[Remediate via change process]
    H --> I[Rescan and verify evidence]
    I --> J[Report, review baseline, and improve]
~~~

## 17. Handling findings and managing remediation

A configuration finding must contain enough information for the owner to understand and resolve it:

- Finding ID and detection timestamp.
- Baseline ID, rule ID, and rule version.
- Resource ID, account, region, and environment.
- Observed value and expected value.
- Related data, applications, and risk scenarios.
- Severity, rationale, and verifier.
- Owner, action, due date, and status.
- Related change request or ticket.
- Pre- and post-remediation evidence.

### 17.1. Handling statuses

| Status | Meaning |
|---|---|
| New | Newly created finding |
| Triaged | Preliminarily verified and categorized |
| Assigned | Assigned to an owner |
| In progress | Remediation underway |
| Pending change | Awaiting change request or deployment window |
| Exception requested | Exception under request |
| Exception approved | Approved with boundaries |
| Remediated | Configuration changed but not yet re-verified |
| Verified | Re-checked with passing evidence |
| Closed | Closed per procedure |
| False positive | Rule or data does not reflect an actual deviation, with justification |

Do not close a finding simply because the owner claims it is fixed. Re-run the rule or use appropriate independent evidence. False positives must have justification, evidence, and a verifier; if a rule is flawed, create an action to fix the rule instead of repeatedly dismissing findings.

### 17.2. Remediation via change governance

Production configuration changes must follow appropriate change processes. Remediation tickets must link to change requests, testing, approvals, rollback plans, and deployment results. For emergency cases, record rationale, approval authority, and post-implementation review.

## 18. Measuring and reporting configuration compliance

A useful dashboard must show posture and risk, not just a single aggregate percentage.

Metrics may include:

- **Asset coverage:** percentage of in-scope resources inventoried and assessed.
- **Rule coverage:** percentage of baseline rules automated or having validation methods.
- **Compliance rate:** percentage of compliant results across assessed rules and resources.
- **Unknown rate:** percentage of resources or rules lacking sufficient data for conclusion.
- **Critical finding count:** number of open critical findings.
- **Mean time to remediate:** average time from detection to verified remediation.
- **Overdue findings:** number of overdue findings by severity.
- **Exception count and age:** number of exceptions and duration active.
- **Recurring drift:** number of deviations reappearing after remediation.
- **Prevented changes:** number of changes blocked by guardrails per rule.

### 18.1. Reading compliance rates correctly

Suppose a dashboard reports 98% compliant. Ask:

- Which resources and rules are in the denominator?
- Are unscanned accounts or regions excluded from the denominator?
- Do rules have differing criticality levels?
- Does the rate count approved exceptions as compliant?
- Is the data collected in a timely manner?
- Are there open Critical findings despite the high overall rate?

A high percentage can hide a critical deviation on a vital asset. Executive reports should display coverage, findings by severity, exceptions, unknowns, and trends.

### 18.2. Reporting example

| Metric | Illustrative value | Interpretation |
|---|---:|---|
| Resources in inventory | 1,200 | Total resources identified in scope |
| Assessed | 1,140 | 60 resources still lack results |
| Compliant | 1,060 | Pass checked rules |
| Non-compliant | 80 | Have deviations needing triage and action |
| Unknown/Error | 60 | Insufficient basis for conclusion |
| Open Critical findings | 3 | Require escalation and priority handling |
| Active exceptions | 12 | Require tracking owners and expiration dates |

Numbers are illustrative only. Define counting units and avoid summing non-mutually-exclusive groups.

## 19. Baseline version control and rule changes

Baselines must be reviewed when:

- New cloud services or features appear.
- Architecture, data, or criticality changes.
- Incidents, recurring findings, or audit results occur.
- Providers change defaults, APIs, or responsibility models.
- New requirements emerge from policies, contracts, or frameworks.
- Rules generate excessive false positives or miss deviations.
- The organization shifts risk appetite or security strategy.

Each baseline change needs a rationale, owner, version, effective date, impact assessment, testing, and approval. When a new rule takes effect, define how existing resources are handled and how newly created resources are governed.

Do not edit production rules directly without version control. Retain history to explain why a resource was assessed compliant previously yet no longer satisfies a newer baseline.

## 20. Roles and responsibilities

- **Cloud/platform governance owner:** maintains the program, scope, baselines, rules, and reporting.
- **Security architecture:** defines technical requirements, threat models, and required protection levels.
- **Cloud platform owner:** manages accounts, organizations, guardrails, shared platforms, and configuration data sources.
- **Workload/application owner:** accountable for application configurations and workload resources.
- **Data owner:** defines classification, access permissions, retention, and data protection requirements.
- **Control owner:** confirms control objectives, design, operations, and evidence.
- **Risk owner:** evaluates residual risk, prioritizes remediation, and proposes acceptance within authority.
- **DevOps/SRE:** maintains IaC, pipelines, monitoring, remediation, and recovery capability.
- **Vendor manager:** verifies provider configuration responsibilities and related evidence.
- **Legal/Compliance:** defines applicable requirements and contractual obligations.
- **Change authority:** approves critical configuration changes per the delegation matrix.
- **Internal audit/assurance:** independently assesses methodology and evidence within assigned scope.

A finding may involve multiple teams. Designate one coordinating owner and assign executors for each action; avoid leaving findings open because teams assume configurations belong to someone else.

## 21. Configuration compliance record template

The YAML below illustrates a baseline structure, assessment results, and findings. IDs and values are for educational purposes only.

~~~yaml
baseline:
  baseline_id: CLD-STORAGE-BASELINE
  title: Customer data storage protection baseline
  version: 1.2
  effective_date: 2026-12-01
  scope:
    cloud_accounts:
      - production-account
    environments:
      - production
    data_classifications:
      - confidential
      - restricted
  owner: Cloud security governance

rules:
  - rule_id: CFG-STO-001
    requirement: Public access must be blocked
    expected_state:
      public_access: false
    severity: Critical
    rationale: Prevent data access from unauthorized entities
    validation_method: Cloud control plane query
    mandatory: true

  - rule_id: CFG-STO-002
    requirement: Encryption at rest must be enabled
    expected_state:
      encryption_enabled: true
    severity: High
    rationale: Protect stored data
    validation_method: Storage configuration assessment
    mandatory: true

  - rule_id: CFG-STO-003
    requirement: Audit logs must be forwarded to central log repository
    expected_state:
      audit_logging: enabled
      central_destination: configured
    severity: High
    rationale: Support access detection and traceability
    validation_method: Configuration and delivery test
    mandatory: true

assessment:
  assessment_id: ASM-CLOUD-2026-12-01
  assessed_at: 2026-12-03T08:00:00Z
  source: Cloud posture scanner
  scope:
    accounts_assessed: 1
    regions_assessed: 3
    resources_discovered: 120
    resources_assessed: 116
  results:
    compliant: 108
    non_compliant: 8
    unknown: 4

findings:
  - finding_id: CFG-F-001
    rule_id: CFG-STO-001
    resource_id: storage-customer-export
    account: production-account
    region: region-a
    observed_state:
      public_access: true
    expected_state:
      public_access: false
    severity: Critical
    risk_id: RSK-CUSTOMER-DATA-EXPOSURE
    owner: Customer data platform team
    action: Restrict public access and verify data access history
    due_date: 2026-12-04
    status: Assigned
    evidence_refs:
      - EVD-CLOUD-CONFIG-001
      - EVD-STORAGE-AUDIT-001

exceptions:
  - exception_id: EXC-CFG-001
    rule_id: CFG-NET-004
    resource_id: legacy-integration
    reason: Technical dependency during migration
    compensating_controls:
      - Source network restriction
      - Enhanced network flow monitoring
    risk_owner: Platform service owner
    approver: Authorized risk approver
    expiry_date: 2027-01-15
    status: Approved

review:
  next_review_date: 2027-01-01
  triggers:
    - Baseline version change
    - New production account
    - New data classification
    - Critical cloud security incident
~~~

Actual records must use resource IDs, accounts, regions, timestamps, rule versions, and evidence references from management systems. Do not put secrets or credentials into YAML. Statuses and figures in the example are not actual assessment results.

## 22. Common mistakes in managing configuration compliance

| Mistake | Consequence | Improvement |
|---|---|---|
| Using one baseline for every workload type | Inappropriate configurations or missed specific requirements | Build baselines by service, data, environment, and risk level |
| Not defining resource scope | Reports miss accounts or regions | Maintain inventory and measure asset coverage |
| Treating no findings as compliant | Unscanned resources are mistakenly assumed compliant | Separate Unknown, Not assessed, and Error |
| Checking only at deployment time | Post-deployment drift goes undetected | Continuous monitoring based on risk level |
| Trusting tool scores blindly | False or contextless findings lead to poor decisions | Verify assets, data, permissions, and risk scenarios |
| Auto-remediating every finding | May cause outages or data loss | Categorize remediation, test, and provide rollback |
| Not linking rules to risks and controls | Unclear why a rule matters | Attach objective, risk, owner, and evidence |
| Treating exceptions as compliant | Hides residual risk | Report exceptions separately with expiry and conditions |
| Unversioned baselines | Unable to trace point-in-time conclusions | Manage versions, effective dates, and history |
| Ignoring shared responsibility | Assuming the vendor handles every layer | Define vendor and customer controls |
| Not verifying after remediation | Findings closed while configurations remain wrong | Re-run rules and retain evidence |
| Reporting only compliance rate | Masks Critical findings and unknowns | Report coverage, severity, exceptions, and trends |

## 23. Practical exercise

An organization operates a cloud platform processing customer records. The internal baseline requires sensitive data storage not to be public, administrative roles to use MFA, control plane audit logs to be forwarded centrally, and service accounts to have owners. The posture management tool reports:

- One production storage bucket allows public access.
- Two administrative roles lack MFA enabled.
- One account has not sent audit logs for 36 hours.
- Twelve service accounts lack owner tags.
- One workload has an exception opening a network port until month-end without monitoring evidence.
- One new region is not yet in scanner scope.

Perform the following:

1. Determine compliant, non-compliant, unknown, or not assessed status for each result.
2. Categorize priority levels based on assets, data, and exposure.
3. Link each finding to a risk scenario and control objective.
4. Identify evidence to collect to verify findings.
5. Propose remediation, owner, due date, and closure criteria.
6. Evaluate the network port exception and specify needed additional conditions.
7. Handle the unscanned region/account and ownerless service accounts.
8. Propose appropriate preventive and detective guardrails.
9. Build an executive reporting dashboard.

**Analysis hints:** Public storage in production holding sensitive data must be verified and have exposure reduced immediately; check access policies and logs to determine whether unintended access occurred. Administrative roles missing MFA require determining effective permissions and enforcing strong authentication or restricting access while resolving. An account not sending logs must be treated as unknown regarding monitoring capability until verified; restore the log pipeline and check events during the gap. Service accounts missing owners require identifying dependent applications—do not mass-delete before understanding impact. The network exception must have scope, owner, monitoring, and an expiration date; if evidence is missing, re-examine the approval. The region not covered by the scanner is not assessed, not compliant. After remediation, re-run rules, verify evidence, and update the risk register.

## 24. Checklist before concluding configuration compliance

- [ ] Baseline has ID, version, owner, and effective date.
- [ ] Requirement sources and applicability are defined.
- [ ] Account, region, resource, workload, and environment scope is clear.
- [ ] Inventory includes owners, data, and criticality.
- [ ] Rules have expected states, rationale, severity, and validation methods.
- [ ] Observed state sources have sufficient permissions, freshness, and coverage.
- [ ] Compliant, Non-compliant, Unknown, Not assessed, and Error are distinguished.
- [ ] Findings are verified against assets and risk scenarios.
- [ ] Shared responsibility is clarified.
- [ ] Exceptions have justification, scope, compensating controls, owner, and expiration date.
- [ ] Remediation is executed via appropriate change processes.
- [ ] Findings are closed only after re-checking and storing evidence.
- [ ] Baselines and policy-as-code are version-controlled and approved.
- [ ] Reports include coverage, severity, unknowns, exceptions, and trends.
- [ ] Review schedule and baseline update triggers exist.

## 25. Conclusion

Configuration compliance enables organizations to define and maintain cloud and platform configurations according to approved baselines. An effective program requires specific requirements, complete inventory, verifiable rules, reliable observed state sources, appropriate guardrails, and owner-driven drift handling workflows. Results must distinguish compliant states from unknowns, exceptions, and unassessed portions; findings must link to risks, controls, actions, and verification evidence. When baselines are versioned, monitoring is sustained, and changes are controlled, organizations can reduce configuration drift, clearly understand residual risk, and demonstrate cloud governance posture traceably.
