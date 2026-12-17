# Cloud exception

A cloud exception is a controlled decision allowing a service, workload, cloud account, or resource group to deviate temporarily or conditionally from an organization-approved cloud policy, standard, reference architecture, or guardrail. Exceptions typically arise when the cloud platform, chosen service, business requirement, or transition phase cannot yet fully satisfy a control in the standard manner.

An exception does not eliminate risk and does not automatically waive legal obligations, contracts, or mandatory requirements. It records that the organization understands the deviation, has assessed the impact, selected compensating controls, identified an authorized party to accept residual risk, and set a review deadline. Without scope, owners, alternative controls, and termination conditions, exceptions easily become prolonged governance gaps.

In information security risk governance, cloud exceptions must be managed end-to-end from deviation detection through remediation, revocation, or re-approval. This process is especially important for multi-account, multi-subscription, or multi-project environments; shared services; sensitive data; critical workloads; and multi-provider architectures.

## What is a cloud exception?

A cloud exception is a formal record and decision for an identified deviation from a cloud baseline. A baseline may include security policies, configuration standards, identity requirements, network rules, encryption, logging, backups, data location, operational procedures, or guardrails enforced via policy-as-code.

Examples:

- A legacy workload cannot yet use modern workload identities and needs a transitional authentication mechanism during migration.
- A cloud service does not yet support customer-managed keys in the manner the organization requires; the team must evaluate service alternatives or alternative protections.
- A logging stream must temporarily ship to a different storage region while the central platform is not yet ready.
- An application requires a dedicated network port during transition; scope, access sources, and duration must be restricted.
- A shared service does not yet fully meet tagging standards or operational automation, yet still requires alternative traceability measures and ownership.

An exception must specify which requirement is unmet, which resources are affected, why it cannot be met immediately, and under what conditions the deviation is accepted. A generic request like "waive cloud policy" is insufficient for evaluation.

## Distinguishing exception from change, waiver, and risk acceptance

These concepts are related but serve different purposes:

| Concept | Purpose | Required record or decision |
|---|---|---|
| Cloud exception | Allow deviation from a baseline or guardrail within defined scope and timeframe | Exception request, risk assessment, compensating controls, approval, duration, and closure conditions |
| Change request | Control modifications to configurations, architectures, services, or environments | Change scope, impact assessment, deployment plan, testing, and rollback |
| Waiver | Exempt or adjust a requirement based on defined authority and justification | Exempted requirement, rationale, scope, authority, duration, and conditions |
| Risk acceptance | Decision to accept residual risk after evaluating and reviewing controls | Risk scenario, impact, residual risk, acceptor, and review date |
| Deviation | Describe actual state differing from standards or expected configurations | Deviation, evidence, impact level, and handling plan |

A single cloud exception may require both a change request and risk acceptance. For instance, modifying a network configuration to satisfy an exception is a change; accepting residual risk belongs to the risk owner; the exception record tracks the duration and conditions of the deviation. Do not use one record type to replace distinct decisions.

## Why do cloud exceptions arise?

Common causes include:

- **Service limitations:** the provider does not yet support a required feature, region, or control mechanism.
- **Legacy migration:** legacy applications cannot meet new baselines without architectural or source code changes.
- **Specialized business requirements:** a workload needs a specific configuration to meet performance, availability, or integration needs.
- **Platform transition:** new controls are not yet uniformly rolled out during transitions.
- **Third-party dependencies:** a service or subprocessor does not satisfy one baseline criterion.
- **Capacity or resource constraints:** the project team cannot complete the control on schedule.
- **Unsuitable baseline design:** a general standard fails to reflect a valid use case accurately.
- **Emergency response:** temporary actions needed to restore services or reduce incident impact.

Cost, schedule, or convenience reasons may be weighed in the decision, but do not inherently prove an exception is safe. Requesters must explain alternatives considered, the cost and impact of each alternative, and the rationale for the proposed approach.

## Scope and types of exceptions

Organizations must define which exception categories may be considered and which cannot be waived. Categorization can follow the nature of the deviation:

| Exception category | Scope examples | Risks to evaluate |
|---|---|---|
| Identity and access | MFA, workload identity, admin permissions, support access | Account takeover, privilege abuse, poor traceability |
| Network and exposure | Public connectivity, private endpoints, segmentation, egress | Expanded attack surface, out-of-scope access |
| Data protection | Encryption, key management, classification, masking, retention | Data disclosure, loss of control, or improper processing |
| Logging and monitoring | Log sources, retention periods, storage locations, alerts | Inability to detect or investigate incidents |
| Configuration and posture | Configuration baselines, policy-as-code, tagging, drift | Insecure configuration, lack of traceability and control |
| Resilience | Backups, replication, RTO/RPO, redundancy regions | Data loss, outage, or failed recovery |
| Vulnerability and workload | Patches, images, runtimes, legacy components | Vulnerability exploitation and lateral spread |
| Third-party and service limits | SaaS/PaaS services, subprocessors, unsupported features | Dependencies, missing evidence, and control limits |

Exceptions can also be classified by timeframe:

- **Temporary:** has an expiration date and concrete remediation plan.
- **Transitional:** tied to a migration milestone or architectural change.
- **Long-term with review:** considered only with structural justification, stable alternative controls, and authorized acceptance.
- **Emergency:** approved via rapid response mechanisms and requiring post-action review.

Long-term exceptions should not renew automatically. If a deviation persists long-term, the organization must consider revising the baseline, replacing the service, re-architecting, or formally accepting the risk.

## Requirements that cannot be waived by internal exceptions

Internal exceptions cannot unilaterally eliminate statutory obligations, licensing terms, contractual commitments, or mandatory customer requirements. If an internal baseline is stricter than mandatory obligations, the organization may adjust the baseline through appropriate governance; however, exceptions must not be recorded to legitimize violations of external obligations.

Before evaluating, determine:

- whether the requirement is internal policy or a mandatory obligation;
- source, version, scope, and effective date;
- whether related contractual clauses or certification commitments exist;
- whether alternative conditions are permitted by law or stakeholders;
- who holds expertise and authority to confirm the interpretation.

If an obligation is unclear, escalate to legal, compliance, or contract owners for verification. An appropriate status may be "pending verification," not "exempted."

## Shared responsibility model in the cloud

Cloud exceptions must be evaluated under the shared responsibility model. Cloud providers are responsible for certain infrastructure and service layers; customers are responsible for configurations, identities, data, and workloads within their scope. Accountability shifts across IaaS, PaaS, and SaaS models.

| Model | Provider is typically responsible for | Customer is typically responsible for |
|---|---|---|
| IaaS | Physical facilities, hardware, foundational network, and virtualization layer per service | Customer-managed OS, workloads, network configuration, identities, data, and application controls |
| PaaS | Infrastructure, managed OS or runtime, and part of the platform | Application code, service configurations, identities, data, access permissions, and provided protective settings |
| SaaS | Application and most of the operational platform | Users, access permissions, tenant configuration, data, integrations, endpoints, and service usage |

Specific boundaries must be verified per service and contract. Do not infer solely from IaaS/PaaS/SaaS labels because each service can partition responsibilities differently.

When a control belongs to the provider, the customer must inspect appropriate evidence such as service documentation, assurance reports, certifications, contractual commitments, incident notices, and scope information. If the provider does not disclose technical details, alternative evidence mechanisms or dependency risk assessments may be needed. Provider management of a layer does not eliminate all risks at that layer.

## Risk assessment of an exception

Risk assessments must describe concrete scenarios rather than merely stating "does not meet baseline." A helpful structure is:

**Condition or weakness → potential event → affected asset/service → consequence.**

Example: "Because the workload does not yet support passwordless service identities, static credentials are stored in deployment configurations; if the repository or pipeline is accessed without authorization, an attacker could use these credentials to access the production environment and read customer data."

Assessments must consider:

- affected assets, data, workloads, tenants, accounts, and cloud regions;
- data sensitivity, volume, and ownership;
- Internet exposure, internal network exposure, and cross-account connectivity;
- permissions of involved identities or services;
- exploitability and ease of abuse;
- existing controls and detection capability;
- impacts on confidentiality, integrity, availability, and privacy;
- legal, contractual, financial, and operational impacts;
- provider dependencies and replaceability;
- deviation duration and remediation feasibility.

Do not assess likelihood solely on "it has never happened." If an exception widens access or reduces monitoring capability, exposure can rise even without past incidents. Document assumptions, input data, uncertainty levels, and rationale for ratings.

### Inherent risk and residual risk

Inherent risk is the risk level before accounting for relevant controls. Residual risk is the risk level after applying existing controls and verified compensating controls. Do not reduce risk scores merely because controls are proposed; require evidence that controls are deployed and operating.

As an exception persists, residual risk can shift due to growing data, additional connected systems, expanded user privileges, emerging threats, or degrading controls. Thus, assessments need review dates and early re-evaluation triggers.

## Compensating controls

Compensating controls are alternative or supplemental controls that reduce the likelihood or impact of a risk when a standard requirement cannot yet be satisfied. Measures must address the exact risk scenario and be verifiable.

Examples:

| Unmet standard control | Risk | Compensating controls to consider |
|---|---|---|
| Workload does not support modern workload identities | Static credentials leaked or abused | Store secrets in a vault, restrict scope and duration, auto-rotate, ban repository storage, monitor usage, and maintain removal plans |
| Unable to deploy private endpoint | Service reachable from public networks | Restrict source networks, strong authentication, MFA, WAF if appropriate, access monitoring, and limit public functionality |
| Logs not yet integrated into central platform | Delayed detection or missing forensic evidence | Retain logs at source with access controls, integrity protection, local alerts, time synchronization, and periodic log transfer processes |
| Service does not support customer-managed keys | Limited key control | Evaluate provider encryption and key management mechanisms, minimize data, segregate permissions, enhance monitoring, and consider alternative services |
| Legacy application cannot be patched immediately | Exploitation of known vulnerabilities | Network isolation, attack surface reduction, disable vulnerable features, dedicated monitoring, and upgrade milestones |
| Backups do not meet new standards | Difficult recovery or data loss | Add independent copies, deletion controls, restore testing, and define interim RPO/RTO |

Compensating controls must be evaluated for:

- degree of risk reduction compared to the standard control;
- scope and operating conditions;
- susceptibility to being disabled or bypassed;
- reliance on manual operations;
- reliability of logs and evidence;
- side effects on performance or availability;
- operator, testing frequency, and failure detection;
- sustainability throughout the exception duration.

A control has value only when deployed, properly configured, monitored, and verified. A promise to "increase monitoring" is not a control without an assigned owner, log sources, alert rules, and evidence.

## Cloud exception request and approval workflow

A workflow can be organized into the following steps:

1. **Deviation detection:** from cloud posture management, policy-as-code, audits, architecture design, projects, or operations.
2. **Create request:** record baseline, clause, resources, owner, rationale, and requested duration.
3. **Screening:** determine whether the exception is eligible for consideration or involves unwaivable obligations.
4. **Impact assessment:** analyze data, services, architecture, shared responsibility, dependencies, and obligations.
5. **Propose measures:** identify remediation options, alternatives, scope limits, or compensating controls.
6. **Assess residual risk:** check control effectiveness and risk level against appetite.
7. **Expert consultation:** information security, cloud platform, architecture, privacy, legal, compliance, and service owners.
8. **Approval:** authorized risk owner or change authority decides based on risk level and policy.
9. **Implement conditions:** enforce compensating controls, boundaries, and monitoring requirements before or during the exception period.
10. **Track and close:** review periodically, remediate deviation, revoke exception, or submit justified renewal.

~~~mermaid
flowchart TD
    A[Detect cloud deviation] --> B[Create exception request]
    B --> C[Screen request type and obligations]
    C --> D{Eligible for exception?}
    D -->|No| E[Reject and plan compliance]
    D -->|Yes| F[Assess impact and risk]
    F --> G[Design compensating controls]
    G --> H[Assess residual risk]
    H --> I[Consult and authorized approval]
    I --> J{Decision}
    J -->|Reject| E
    J -->|Approve| K[Implement conditions and log in register]
    K --> L[Monitor and periodic review]
    L --> M{Remediated or expired?}
    M -->|Remediated| N[Verify and close exception]
    M -->|Expired, unremediated| O[Re-assess and submit renewal]
    O --> L
~~~

If cloud configuration changes are needed to establish compensating controls or remediation, execute corresponding change management. Approving an exception does not automatically authorize deploying all associated technical changes.

## Contents of an exception record

Records must provide enough information for approvers to understand the deviation, scope, risk, and conditions. A template may include:

| Field | Content |
|---|---|
| Exception ID | Unique identifier |
| Requester and request date | Proposer, unit, and timestamp |
| Risk owner | Party accountable for residual risk |
| Cloud owner/service owner | Account, subscription, project, workload, or service owner |
| Baseline/control reference | Unmet policy, standard, guardrail, or clause |
| Deviation description | Current state, requested state, and rationale |
| Resource scope | Organization, account, subscription, project, region, service, resource, environment, and tenant |
| Data and classification | Data types, sensitivity, owner, and data flows |
| Service model | IaaS/PaaS/SaaS, shared responsibility, and subprocessors |
| Alternatives considered | Remediate, replace service, re-architect, restrict scope, or exception |
| Risk assessment | Scenario, likelihood, impact, inherent and residual risk |
| Compensating controls | Controls, owner, validation method, and evidence |
| Basis and consultation | Obligations, expert opinions, contracts, and assumptions |
| Decision | Approve, approve with conditions, request more info, or reject |
| Approver and authority | Decision-maker, approval tier, and decision date |
| Duration | Start date, expiration date, and review date |
| Remediation plan | Actions, milestones, assignee, and completion criteria |
| Monitoring | Indicators, frequency, thresholds, and alert recipients |
| Status | Draft, assessment, pending approval, approved, remediation, expired, rejected, or closed |

Records should link to change tickets, risk registers, cloud assets, contracts, control evidence, and related exceptions. Do not store sensitive data like secrets, private keys, or credentials directly in the record; reference controlled vaults only.

## Approval authority and segregation of duties

Approvers must hold authority commensurate with risk level and blast radius. Tiering models can rely on:

- data classification levels;
- service criticality;
- scope across accounts, subscriptions, projects, or organization;
- exposure and privilege levels;
- exception duration;
- legal, contractual, and customer commitments;
- residual risk relative to appetite;
- potential propagation to other workloads or tenants.

| Role | Responsibility |
|---|---|
| Requester | Describe need, rationale, scope, and alternatives considered |
| Cloud/platform owner | Confirm architecture, configuration, resource scope, and feasibility |
| Security/risk specialist | Assess risk scenarios, compensating controls, and evidence |
| Data owner/privacy/legal/compliance | Assess impact on data, privacy, obligations, and contracts when relevant |
| Service/business owner | Assess business need and consequences without the exception |
| Risk owner | Accept or reject residual risk within authority |
| Approving authority | Approve per delegation matrix and conditions |
| Control operator | Implement, operate, and provide evidence for compensating controls |
| Assurance/audit | Independently inspect process, records, and effectiveness; does not replace risk owners |

Requesters must not self-approve their exceptions. Control implementers must not be the sole party verifying control effectiveness. If one individual holds multiple roles due to organizational size, require independent review matched to risk level.

Exceptions spanning organizational scope, sensitive data, broad administrative privileges, or high risk must be escalated per policy. CAB, cloud governance boards, or risk committees may review and advise; final decisions must rest with the person or body granted authority.

## Duration, conditions, and renewals

Exceptions must have a concrete time limit. Duration should be long enough to execute the remediation plan yet as short as possible based on risk. Expiration dates are not formalistic fields; they trigger re-evaluation and decisions to continue, modify, or revoke exceptions.

An approval may carry conditions:

- limit the number of resources or workloads;
- apply only in non-production environments;
- prohibit processing certain data types;
- restrict permissions, access sources, or active hours;
- require enabling logging, alerts, or extra checks;
- require testing or verification before a milestone;
- require completing migration or upgrades before expiration;
- automatically disable features or revoke permissions upon expiry.

Renewals must be treated as new decisions with updated assessments. Requesters must report remediation progress, reasons for delay, changes in threats and scope, compensating control effectiveness, occurred incidents, and needed extension time. Do not renew simply because nobody worked on it.

If an exception expires without new approval, execute predefined actions: revoke configurations, restrict functionality, transition the workload to a safe state, or escalate. Do not let exceptions continue automatically simply because alerts were absent.

## Managing exceptions in multi-account cloud environments

In large-scale cloud environments, exceptions may apply to a resource, workload, project, subscription, account, or platform group. Broader scope brings larger impact and propagation risk.

Organizations must:

- specify exact resource identifiers and environments;
- tie exceptions to queryable owners, tags, or metadata;
- distinguish production, staging, development, and sandboxes;
- restrict permitted regions, services, and resource types;
- avoid wildcards or organization-wide exceptions unless necessary;
- integrate with policy-as-code and cloud security posture management;
- monitor newly created resources within scope;
- detect when resources exceed approved scope;
- automatically alert prior to expiration dates.

An exception for one workload should not be copied to another workload without assessment. Even using identical architectural templates, data, permissions, exposure, and dependencies can differ.

### Guardrails and policy-as-code

Guardrails help prevent baseline-violating configurations or require pre-deployment evaluation. When exceptions exist, design verifiable mechanisms to express them, such as:

- exception ID referenced in resource metadata;
- specific resource or policy scope;
- automated expiration date checking;
- additional conditions verified by policies or pipelines;
- alerts or review requirements for any scope changes;
- restricted and logged bypass permissions.

Do not disable entire guardrails merely to accommodate a narrow exception. Restrict exceptions to the exact approved control and resources while keeping other controls active.

## Cloud control domains to evaluate

### Identity and privileged access

IAM-related exceptions must inspect human and workload identities, MFA, least privilege, temporary access, secret management, break-glass accounts, and administrative logs. If a workload does not yet support standard identity mechanisms, reduce permissions, limit where secrets are used, rotate, and monitor anomalies. Avoid using shared accounts or broad administrative privileges as open-ended transitional measures.

### Networking and exposure surface

Network exceptions must specify source, destination, protocol, port, environment, and duration. If public access must be opened, assess authentication, WAF or equivalents, feature limits, rate limiting, monitoring, and closure plans. Network rules need owners and reviews after the need ends.

### Data protection and key management

Encryption or key exceptions must review data types, location, transit paths, access permissions, provider encryption mechanisms, key management, and revocation capability. If customer-managed key requirements cannot be met, evaluate alternative services, data minimization, authorization, and independent evidence. For mandatory obligations or contractual commitments, verify prior to approval.

### Logging, monitoring, and incident response

If logs are not yet centralized, ensure logs are still generated, protected from unauthorized modification/deletion, time-synchronized, monitored by an assignee, and retrievable during investigations. Verify source alerts, forwarding workflows, and appropriate retention periods. Exceptions must not eliminate incident detection without evaluated alternatives.

### Vulnerability and patch management

Patching exceptions must record version, vulnerability, exposure, assets, exploitability, isolation measures, and upgrade milestones. If the provider no longer supports a version, consider replacement or retirement; compensating controls should only serve a controlled transition period.

### Backup, resilience, and disaster recovery

Backup exceptions must evaluate copy independence, deletion permissions, ransomware resistance, retention duration, and restore test results. If RTO/RPO cannot be met, document business impact, interim workarounds, service limits, and the risk acceptor.

### Data residency and providers

Data location or subprocessor exceptions must be evaluated with legal, privacy, contracts, and data owners. Identify actual locations, support access permissions, transfer flows, safeguards, and evidence. Do not assume the selected cloud region is the only location where data may be processed.

## Monitoring exceptions and detecting deviations

After approval, organizations must monitor both recorded exceptions and newly emerging deviations. Monitoring can combine:

- cloud security posture management (CSPM) to detect non-compliant configurations;
- policy-as-code to check guardrails in pipelines and environments;
- asset inventory to verify in-scope resources;
- IAM analytics to detect anomalous permissions;
- logging and SIEM to monitor activities;
- vulnerability management to track vulnerabilities;
- tickets/workflows to manage conditions and deadlines;
- provider reports and assurance results.

Each exception needs specific indicators. For instance, for an exception allowing administrative access from public networks, indicators may include out-of-list source IPs, logins without MFA, sessions exceeding time limits, activity outside support windows, or interrupted logs.

When compensating controls fail, scope exceeds approval, or incidents occur, re-evaluate immediately. Organizations may revoke exceptions, restrict resources, isolate workloads, or escalate via incident/risk management workflows.

## Cloud exception register

An exception register provides a centralized tracking source helping leadership and control teams see which deviations the organization accepts, what residual risks look like, and when action is needed.

The register should support views for:

- exceptions awaiting assessment or approval;
- active exceptions by risk level;
- exceptions nearing expiration or overdue;
- exceptions with unverified compensating controls;
- recurring exceptions across the same baseline or platform;
- exceptions affecting sensitive data or critical services;
- exceptions tied to providers or service limitations;
- closed exceptions and closure reasons.

The register must link to the risk register, cloud assets, control catalog, change records, and evidence. Retain change histories to trace who created, edited, approved, renewed, or closed an exception.

## Closing exceptions and verifying remediation

Exceptions are closed when deviations are eliminated or the governance decision no longer applies. A closure process may include:

1. confirming remediation actions are completed;
2. inspecting actual configurations and resource scope;
3. re-running relevant policy checks or tests;
4. verifying compensating controls can be safely removed;
5. revoking temporary permissions, rules, secrets, or configurations;
6. updating baselines, inventory, architecture docs, and registers;
7. recording evidence, verifier, and closure date;
8. monitoring post-closure to detect recurring deviations.

If a deviation cannot be remediated due to permanent service limits, consider reclassifying it as a controlled design decision or modifying the baseline via formal governance. Do not keep a temporary exception indefinitely by repeating renewals.

When an exception is rejected or revoked, identify corresponding technical actions. Changing a record status to rejected or revoked does not automatically close network ports, revoke permissions, or delete configurations; require change records and live verification.

## Cloud exception program metrics

Metrics should demonstrate exposure levels, duration, handling quality, and control effectiveness. Reference metrics:

| Metric | Meaning | Interpretation |
|---|---|---|
| Active exceptions by risk level | Total accepted deviations | Slice by domain, environment, asset, and control type |
| Percentage of exceptions with valid risk owner and approver | Clarity of accountability | Verify actual authority, not just names |
| Percentage of exceptions with expiration dates | Time-control capability | Indefinite exceptions require separate review |
| Overdue exception count | Risks persisting outside current decisions | Track automated actions, owners, and escalations |
| Median exception age | Speed of eliminating deviations | Analyze by root cause and risk level |
| Verified compensating control rate | Effectiveness of alternative controls | Based on operational evidence |
| Renewal rate | Degree of incomplete remediation | Repeated renewals may indicate unsuitable baselines or plans |
| Recurring exception rate | Quality of root cause remediation | Group by service, platform, and control |
| Incidents linked to exceptions | Realized risk level | Analyze root causes and control effectiveness |
| Evidenced closure rate | Closure workflow quality | Inspect actual configurations and revocation of temporary controls |

Do not use low exception counts as the sole indicator of security. Low numbers may result from undetected deviations or project teams failing to report. Cross-check against CSPM, audits, policy-as-code, incidents, and asset coverage.

## Example: logging exception for a cloud workload

A workload processing internal transactions is migrating to a new cloud platform. The baseline requires administrative and data access logs to ship to the centralized monitoring platform. Initially, the central logging service does not support the new platform's log format, so the project team requests a transitional exception.

The requester identifies the workload, account, region, data types, log sources, and relevant baseline. Risk assessment shows that without centralized logs, information security may detect anomalous administrative activity late and lack forensic evidence. The team evaluates delaying migration, using another log service, or applying temporary controls.

The exception is proposed scoped to one workload with a short timeframe tied to an integration milestone. Compensating controls include enabling full logging at source, forwarding copies to an isolated repository with access controls and integrity protection, synchronizing time, setting local alerts for administrative events, assigning a daily reviewer, and periodically testing log retrieval.

The security specialist evaluates measures and residual risk; the service owner confirms impact; the authorized risk owner approves conditioned on completing central logging integration before expiry. The exception register links to resources, change records, and testing evidence. Workflow tools send pre-expiry reminders.

Once the connector is supported, the team deploys integration via change management, verifies log completeness and queryability, tests alerts, and removes temporary controls per plan. The verifier updates evidence and closes the exception. If the integration milestone is missed, the team must submit a re-evaluation prior to expiry; the exception does not extend automatically.

## Example: workload identity exception for a legacy application

A legacy application running on a cloud VM cannot immediately migrate to passwordless workload identities. The application requires credentials to access a data service. The application team proposes continuing to use static secrets during refactoring.

The assessment identifies risks of secrets leaking via configuration files, logs, VM snapshots, or pipelines. The team considers changing the application immediately, using an identity proxy, or time-boxing the transitional solution. If the application cannot yet be replaced, compensating controls may include storing secrets in a vault, permitting reads only by the specific workload, avoiding disk or repository storage, auto-rotating, limiting secret permissions, restricting networks, monitoring access, and auditing usage.

The exception must bind to a specific instance or instance group, one target service, and a refactoring milestone. The application owner holds accountability for the static-secret removal plan; the platform team verifies vault configuration and permissions; the security team monitors logs and exceptions. If a secret leaks or anomalous access appears, the exception is re-evaluated immediately and incident response is activated if needed.

This example shows compensating controls do not turn static secrets into an ideal design. They merely reduce risk over a bounded period while the organization tracks the plan to eliminate the root cause.

## Common mistakes

- **Treating exceptions as risk waivers:** records approved without compensating controls or trackers.
- **Overly broad scope:** account- or organization-wide exceptions when the need applies to a single workload.
- **Misidentifying obligations:** using internal exceptions to bypass legal, contractual, or mandatory commitments.
- **Citing schedule alone:** failing to analyze alternatives, consequences, and design changes.
- **Proposing unverified measures:** lacking configuration, logs, tests, or operational evidence.
- **Allowing requesters to self-approve:** lacking segregation of duties and accountability for residual risk.
- **Omitting expiration dates:** temporary exceptions become permanent states.
- **Auto-renewing:** failing to review changes in scope, threats, incidents, and remediation progress.
- **Disabling guardrails too broadly:** a narrow exception disables many unrelated controls.
- **Not monitoring newly created resources:** new resources outside scope inherit old exceptions.
- **Relying solely on provider reports:** failing to verify service scope, customer responsibilities, and internal controls.
- **Closing records without removing temporary configurations:** register shows closed while deviations remain live.
- **Failing to analyze recurring exceptions:** identical deviations appear repeatedly without improving baselines, architectures, or services.

## Self-check for a cloud exception

Before approving, confirm the baseline requirement and obligation source are clear; the exception belongs to a reviewable category; resource, data, environment, and duration scopes are bounded; the cloud responsibility model is defined; the risk scenario is substantiated; remediation or alternative options were considered; compensating controls address the exact risk and have evidence; residual risk sits within permitted limits; risk owner and approver hold authority; conditions, monitoring indicators, and expiration date are documented; the exception links to assets, change records, and the register; renewals require re-evaluation; and closure will verify actual configurations alongside revoking temporary measures. If you cannot answer who accepts the risk, which resources the deviation affects, which controls replace the standard requirement, and when the exception ends, the record lacks sufficient basis for approval.
