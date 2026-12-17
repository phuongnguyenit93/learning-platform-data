# Security requirements in contracts

Security requirements in contracts are the clauses, criteria, and obligations agreed upon by the organization and the vendor to protect relevant systems, data, services, and operations. These requirements convert third-party risk assessment results into commitments that can be executed, monitored, and verified throughout the contract term.

When engaging cloud, SaaS, data center, software development, technical support, or security operations services, the organization may share data, grant access, or rely on vendor capabilities. Internal organizational policies do not automatically bind vendors. Critical requirements must be reflected in contracts, security addenda, data processing agreements, service descriptions, and appropriate acceptance mechanisms.

A useful clause must specify which party does what, which systems and data it applies to, when it is performed, what evidence must be provided, and what happens if requirements are not met. Phrases like "the vendor must ensure appropriate security" are too vague without criteria, scope, or verification methods. Requirement levels must be commensurate with data type, access level, service criticality, applicable obligations, and the organization's risk appetite.

## Role of information security requirements in contracts

Information security requirements in contracts establish the basis to:

- define responsibilities of the customer and the vendor;
- protect data and systems within service scope;
- establish baseline controls and exception handling;
- specify incident notification, coordination, and response procedures;
- define criteria for availability, recovery, and service quality;
- require the vendor to manage personnel, subcontractors, and the supply chain;
- enable the organization to receive evidence and monitor control effectiveness;
- specify how data, accounts, and assets are handled upon service termination;
- establish grounds to address breaches, require remediation, or exercise contractual rights.

Contracts do not replace vendor management. The organization must still assess prior to signing, assign a service owner, track metrics, review evidence, and reassess when the vendor or service changes. A signed clause without an owner tracking it or operational evidence will rarely provide the required assurance.

## Principles for drafting clauses

### Commensurate with risk

Not every vendor needs the same set of requirements. A service handling public data with no access to internal environments requires different controls than a vendor operating identity systems, storing sensitive data, or providing remote support to production.

Determining requirement levels should consider:

- sensitivity and volume of data;
- criticality of the service to operations;
- vendor access to systems, networks, and accounts;
- vendor ability to modify, copy, or transfer data;
- processing locations, storage locations, and data flows;
- dependency level on the vendor and substitutability;
- subcontractors and shared components;
- legal, regulatory, and contractual obligations of the organization;
- incident history, due diligence results, and control maturity.

### Specific and verifiable

Clauses should specify verifiable actions or outcomes. For example, rather than simply requiring "protect accounts," specify MFA for administrative and remote access, least privilege, individually named accounts, periodic access reviews, revocation when personnel leave the service, and log retention for an agreed period.

A verifiable requirement needs scope, frequency or deadline, accountable party, pass criteria, and evidence. If a criterion depends on the vendor's architecture, both parties must agree on how to demonstrate equivalence.

### Division of responsibilities

Contracts must distinguish responsibilities of the customer, vendor, and subcontractors. For instance, the vendor may be responsible for securing the underlying cloud infrastructure, while the customer is responsible for configuring access permissions, classifying data, and managing user identities. Responsibility boundaries must be clearly described to avoid gaps or false assumptions.

### Feasible to execute and monitor

Clauses must fit the actual service, architecture, and capabilities of the parties. An unachievable requirement or one lacking verifiable evidence easily leads to prolonged exceptions. If a vendor cannot meet the exact requirement, evaluate equivalent measures, residual impact, authorized risk acceptance, and review conditions.

### Effective across the entire lifecycle

Requirements must cover preparation, deployment, operations, changes, renewal, and service termination. Clauses on data deletion, access revocation, investigation support, and handover are often just as critical as protection clauses during active operations.

## Tailoring requirement levels by vendor tier

Before drafting a security addendum, the organization must classify the vendor by risk. A multi-tier model can be used, provided criteria and decision processes are approved.

| Vendor tier | Reference characteristics | Clause approach |
|---|---|---|
| Low | Processes no sensitive data, no access to internal systems, easily replaceable, low operational impact | Basic security clauses, appropriate access controls, incident notification, and confidentiality obligations |
| Medium | Processes internal data or limited customer data, has integrations or support with controlled access scope | Requirements on access control, appropriate encryption, vulnerability management, incident notification, subcontractors, and periodic evidence |
| High | Processes sensitive data, holds access to important environments, or supports critical services | Detailed security addendum, strong access controls, monitoring, testing, BCP/DR, assessment rights, and remediation plans |
| Critical | Essential service, concentrated dependency, broad admin access, or severe disruption consequences | Enhanced requirements, frequent reporting, recovery testing, appropriate audit rights, dependency management, and tested exit plans |

This is a reference model. The organization must calibrate criteria by industry, data types, risk appetite, and applicable obligations. A small vendor can still belong to a high tier if it holds encryption keys, administrative accounts, or access to sensitive data.

## Translating risks into contractual clauses

Third-party risk assessment results must be converted into concrete requirements. A mapping table such as the following can be used:

| Risk or concern | Contractual requirement to establish | Evidence or verification method |
|---|---|---|
| Vendor account compromise | MFA, individual accounts, least privilege, time-bound access, and access revocation | Account list, MFA configuration, session logs, and review records |
| Data disclosure | Classification, purpose limitation, encryption, export controls, and key management | Configurations, key management procedures, logs, and inspection reports |
| Unremediated vulnerabilities | Periodic scanning, remediation timelines by severity, exception notification | Scan reports, tickets, remediation dates, and exception lists |
| Delayed incident notification | Initial notification obligation within contractual deadline, updates, and investigation coordination | Incident procedures, contacts, exercise records, and incident reports |
| Prolonged service outage | Availability targets, RTO/RPO, backups, and recovery testing | SLA reports, restore test results, and exercise minutes |
| Uncontrolled subcontractors | Change notification or approval, flow-down obligations, and prime vendor accountability | Subcontractor list, subcontracts, and due diligence records |
| Inability to verify controls | Right to receive reports, request evidence, and audit within reasonable scope | Assurance reports, certifications, remediation plans, or audit results |
| Data lingering after termination | Data return/deletion, handling copies, and completion confirmation | Handover minutes, deletion confirmation, and retention exception records |

Do not copy an entire technical checklist into every contract. Select requirements relevant to the risks and clearly distinguish mandatory clauses, operational criteria, evidence, and implementation guidance.

## Contract document structure

Information security requirements can span multiple documents. It is necessary to clarify which documents create binding obligations, precedence in case of conflict, and amendment procedures.

- **Master Services Agreement (MSA):** governs the overall relationship, liability, confidentiality, audit rights, breaches, indemnification, and termination.
- **Statement of Work / Service Description (SOW):** defines services, systems, locations, scope of work, deliverables, and operational responsibilities.
- **Information Security Schedule (Security Schedule):** specifies controls, technical criteria, reporting, incidents, and assessment rights.
- **Data Processing Agreement (DPA):** specifies roles, processing instructions, data types, purposes, subprocessors, individual rights, and related obligations when applicable.
- **Service Level Agreement (SLA):** defines availability, response times, recovery, support, and measurement methods.
- **Continuity / Recovery Plan:** describes coordination, dependencies, recovery objectives, and testing.
- **Acceptable Use and Access Rules:** governs usage of customer accounts, devices, networks, and environments.

Documents must use consistent terminology, scope, and deadlines. If the SLA requires recovery within a specific timeframe but the security schedule does not require recovery testing, the organization may lack evidence to confirm readiness. If the DPA and Security Schedule conflict on incident notification timelines, the contract must specify which provision prevails and how conflicts are resolved.

## Core information security clause groups

### 1. Policy, governance, and accountability contacts

The vendor must maintain an information security program appropriate to the service, designate accountable contacts, and notify of material changes. Requirements may include:

- maintaining approved security policies and standards;
- assigning responsibility for information security and privacy;
- training personnel who have access;
- managing risks and exceptions;
- notifying of changes significantly impacting controls or services;
- providing control status updates on an agreed cycle.

Avoid simply requiring the vendor to "comply with all customer policies" without specifying which policies are provided, what scope they cover, and how updates are handled. Relevant policies should be attached or referenced to specific versions.

### 2. Identity and access management

Clauses may require:

- issuing individual accounts per person and prohibiting credential sharing;
- enforcing MFA for administrative accounts, remote access, and high-risk cases;
- granting access under least privilege and legitimate purpose;
- restricting access by system, environment, and duration;
- reviewing permissions periodically and revoking immediately when no longer needed;
- managing service accounts, keys, tokens, and secrets;
- logging administrative actions and access to critical data;
- providing advance notice before using special support privileges if supported by the service.

If the vendor requires emergency access, the contract or operating procedure must define activation conditions, approvers, duration, monitoring, and post-access review.

### 3. Data protection and privacy

Clauses should specify data types, purpose, party roles, processing locations, recipients, and usage restrictions. Typical requirements include:

- processing data solely under agreed instructions and purposes;
- not using customer data for the vendor's own purposes without valid legal basis and agreement;
- classifying and restricting data access;
- encrypting in transit and at rest per risk level;
- protecting encryption keys and secrets;
- controlling export, sharing, copying, and use of data in test environments;
- supporting individual rights requests and related obligations as allocated;
- retaining, returning, and deleting data per agreed timelines and conditions.

Clauses must clarify which data counts as customer data, service data, operational logs, telemetry data, and vendor-generated data. Do not assume all logs or copies fall outside protection scope.

### 4. Vulnerability and patch management

Contracts can require the vendor to maintain processes for identifying, classifying, prioritizing, and remediating vulnerabilities; notifying when vulnerabilities affect the service; and providing remediation plans and progress reports.

Remediation timelines must be set by severity, exposure, and exploitability, factoring in safe change management. If remediation cannot meet deadlines, the vendor must notify, state reasons, compensating measures, expected remediation date, and exception approver. The organization must retain rights to review residual risk and escalate.

### 5. Software development and change management

For vendors developing or customizing software, requirements may include:

- secure development lifecycle and code review;
- dependency checking and vulnerability management;
- separation of development, testing, and production environments;
- protection of secrets, keys, and credentials;
- pre-release security testing commensurate with risk;
- change management, approval, and rollback capability;
- notification of changes impacting data, architecture, or controls;
- fixing security flaws and providing patches.

Testing scope, report access rights, and conditions for testing against live environments must be agreed so service continuity and other customers' data are not disrupted.

### 6. Logging, monitoring, and evidence preservation

Contracts should specify event types to log, log source scope, retention periods, retrievability, and responsibilities for supplying logs during investigations. This can cover administrative access, configuration changes, critical data access, authentication events, and remote support actions.

Sharing raw logs entirely is not always necessary if doing so could expose other customers' data or sensitive vendor information. Both parties can agree on reports, controlled extracts, inspection rights, or incident data delivery mechanisms. Response deadlines and evidence preservation procedures must be specified.

### 7. Incident notification and response coordination

Incident clauses must clearly state:

- which events qualify as information security or data incidents affecting the service;
- 24/7 contacts and notification channels;
- initial notification deadline and subsequent update milestones;
- minimum required content of notifications;
- responsibilities for containment, investigation, evidence preservation, and remediation;
- mechanisms for coordinating communications and notifying stakeholders;
- support for independent investigations or competent authorities where appropriate;
- root cause analysis reports and recurrence prevention actions.

Contractual deadlines must reflect risk level and be early enough for the customer to fulfill its own obligations. Do not rely on a single number across all contracts; align with legal obligations, party roles, and the time needed for the organization to assess, decide, and notify.

### 8. Business continuity and disaster recovery

For important services, contracts must define Recovery Time Objective (RTO), Recovery Point Objective (RPO), availability levels, outage notification workflows, redundancy options, and coordination responsibilities.

Requirements may include:

- maintaining approved BCP/DR plans;
- backing up and protecting backups from unauthorized alteration or deletion;
- recovery testing periodically and after major changes;
- providing test results and remediation plans;
- notifying when critical dependencies fail to meet requirements;
- participating in joint exercises when the service is essential;
- maintaining handover or transition options upon service discontinuation.

RTO/RPO must match business impact and actual architecture. Paper commitments do not prove recovery capability; the organization must review test results and actual achieved recovery times.

### 9. Personnel and physical security

Vendors must manage staff with access to data or systems, including legally permitted background checks, confidentiality agreements, training, role changes, and access revocation upon departure. Clauses may require facility access controls, equipment protection, visitor management, and media disposal.

Background check requirements must comply with labor law, privacy, jurisdiction, and job role. Contracts should specify required outcomes or criteria rather than demanding excessive personal data collection.

### 10. Subcontractors and the supply chain

The prime vendor must remain accountable for subcontracted services within contract scope and ensure information security obligations flow down appropriately to subcontractors. Clauses may require:

- disclosing the list of subcontractors and performed services;
- advance notice before adding or changing subcontractors;
- mechanisms to object or require assessment when changes elevate risk;
- applying equivalent obligations for security, data protection, incidents, and data deletion;
- maintaining a list of processing locations and data flows;
- providing evidence of subcontractor due diligence and oversight.

Flowing obligations down the supply chain does not automatically absolve the prime vendor of responsibility to the customer. Contracts must specify coordination responsibilities and remedies when a subcontractor fails to perform.

## SLAs, metrics, and remediation mechanisms

Information security requirements should tie to metrics or tracking criteria where appropriate. Metrics must have definitions, data sources, calculation methods, reporting frequencies, and escalation thresholds.

| Metric or commitment | Monitoring method | Note |
|---|---|---|
| Service availability | Periodic uptime reports and agreed measurement method | Specify excluded maintenance, force majeure, and measurement source |
| Vulnerability remediation time | Time from confirmation to remediation by severity | Define severity levels, start clock, and exceptions |
| Incident notification time | Time from when vendor knows or has reasonable basis of an incident until notice | Do not allow awareness definitions to delay notification |
| MFA / access coverage | Percentage of in-scope accounts meeting criteria | Must define denominator and exception accounts |
| Recovery results | Actual RTO/RPO achieved in tests | Report failures, test scope, and remediation plans |
| Audit action completion | Percentage of actions completed and verified | Do not rely solely on vendor self-reported status |

When metrics are missed, contracts must specify notification procedures, root cause analysis, remediation plans, deadlines, verification rights, and escalation mechanisms. Service credits or commercial remedies can apply to SLA breaches, but service credits must not be treated as a substitute for addressing information security risk. Remedies, liability caps, and termination rights must be reviewed by legal in the broader contract context.

## Audit rights and receiving assurance evidence

The organization must be able to verify that the vendor meets requirements. Audit rights may include:

- receiving independent audit reports or certifications;
- receiving summaries of security testing and recovery test results;
- requiring remediation plans for critical findings;
- requiring responses to questionnaires and scoped evidence;
- conducting remote or on-site assessments under agreed conditions;
- inspecting controls relevant to the organization's services and data;
- reassessing after incidents or material changes.

Audit rights must balance vendor security, other customers' data, operational safety, and audit information confidentiality. Both parties may use independent reports instead of direct audits when reports cover the exact legal entity, service, location, period, and criteria. Review exceptions, auditor opinions, complementary customer controls, and out-of-scope systems.

Do not accept a generic certification as sole proof for every requirement. A certification may cover only one system or site; certain contractual requirements such as incident notification timelines, data deletion, or individual rights support may require separate evidence.

## Managing exceptions and contract changes

A vendor may fail to meet a requirement due to technical constraints, multi-tenant architecture, third-party dependencies, or cost. Exceptions must follow a structured process:

1. the vendor describes the unmet requirement and reason;
2. provides affected scope, timeframe, and systems;
3. proposes alternative or compensating measures;
4. assesses residual risk and impact on obligations;
5. the risk owner and authorized authority review/accept;
6. documents expiration date, conditions, indicators, and review date;
7. feeds the exception into remediation planning or renewal decisions.

Exceptions must never exist indefinitely or be approved verbally. If risk exceeds appetite or compromises mandatory obligations, escalate and evaluate scope changes, controls, or vendor alternatives.

Contract amendments must be triggered when services expand, new data is added, new processing locations are introduced, subcontractors change, access shifts, or new obligations arise. Every change must be assessed for impact on clauses, schedules, SLAs, DPAs, RTO/RPO, and evidence.

## Third-party contract lifecycle governance

Information security requirements must be managed from procurement request through service conclusion.

1. **Pre-selection:** classify vendor, identify data and access, assess risk, and set minimum requirements.
2. **Due diligence:** evaluate capabilities, controls, incident history, assurance reports, subcontractors, and dependencies.
3. **Negotiation:** convert risks into concrete clauses; agree on scope, evidence, timelines, and breach remedies.
4. **Approval:** legal, information security, privacy, business owners, and procurement review per roles.
5. **Onboarding:** verify accounts, connections, data, configurations, incident contacts, and baseline evidence.
6. **Operations:** monitor SLAs, incidents, vulnerabilities, access rights, assurance reports, and changes.
7. **Review / renewal:** reassess risks, clause effectiveness, exceptions, and continued service need.
8. **Termination:** revoke access, return/delete data, hand over assets, handle copies, verify completion, and archive records.

~~~mermaid
flowchart TD
    A[Proposal to engage vendor] --> B[Classify and assess risk]
    B --> C[Conduct control and supply chain due diligence]
    C --> D[Draft/negotiate security clauses]
    D --> E[Approve and sign]
    E --> F[Onboard and verify controls]
    F --> G[Monitor SLAs, incidents, and evidence]
    G --> H{Renew or change?}
    H -->|Yes| I[Reassess risk and update contract]
    I --> G
    H -->|No| J[Exit service, revoke access, and handle data]
    J --> K[Verify and archive records]
~~~

Each stage needs appropriate approval gates. Access to data or production environments should not be granted before critical security conditions, operational contacts, and incident procedures are verified.

## Roles and internal approvals

| Role | Responsibility in contract requirements |
|---|---|
| Business / service owner | Define need, criticality, service scope, and acceptable risk |
| Vendor management / procurement | Coordinate selection, commercial terms, contract tracking, and changes |
| Information security | Define control baseline, evaluate evidence, and set technical risk mitigation requirements |
| Legal | Review enforceability, order of precedence, breaches, liability, and contractual rights |
| Privacy / compliance | Define data requirements, roles, notices, transfers, and applicable obligations |
| Operations / architecture | Confirm integration, monitoring, recovery, and handover feasibility |
| Risk owner / approver | Decide on exceptions and risk acceptance within delegated authority |
| Internal audit / assurance | Independently evaluate governance and evidence; does not replace negotiators or contract owners |

No single department should set requirements, approve all exceptions, and self-certify effectiveness without appropriate review. Important requirements require participation from business, technical, information security, legal, and privacy functions within scope.

## Clauses for service termination or transition

Service exit must be designed at contract signing. Requirements may include:

- supporting data migration in agreed formats and timeframes;
- returning assets, equipment, documents, and credentials;
- revoking accounts, keys, tokens, VPNs, and support privileges;
- deleting data from primary systems, backups, and related environments per agreement;
- handling data required to be retained under valid obligations and restricting access;
- providing deletion confirmation or retention exception reports;
- maintaining transition support for a defined period;
- preserving evidence and cooperating on open incident investigations;
- handing over configurations, operational documentation, and needed knowledge;
- defining costs, timelines, and responsibilities during the transition phase.

If a service lacks alternatives or data cannot be exported easily, vendor lock-in risk can be very high. The organization must check data exportability, compatibility, transition duration, and interim operating plans.

## Example: SaaS service contract processing customer data

An enterprise engages a SaaS vendor to manage support requests and customer information. The service stores contact details, transaction history, communications, and attachments. Vendor personnel can access the environment to provide support upon request.

During due diligence, the enterprise classifies the service as high risk because it processes customer data and involves support privileges. Information security requires individual accounts, MFA for administrative access, time-bound privileges, support session logs, and access reviews. Privacy requires purpose limitation, subcontractor lists, processing locations, individual rights support, retention limits, and deletion. Operations defines SLAs, RTO/RPO, outage notifications, and recovery testing.

The security schedule requires the vendor to notify of incidents within an agreed timeframe from discovery or reasonable basis to believe an incident affects the service; initial notice provides known facts, preliminary scope, and coordination contacts; subsequent updates provide investigation progress and measures. The clause also requires log preservation, investigation cooperation, and root cause reports.

Before go-live, both parties verify MFA configuration, support access workflows, subcontractor lists, and incident contacts. In operations, the enterprise receives periodic reports on SLAs, vulnerabilities, and audit actions. When the vendor proposes moving part of the data to a new processing region, the change undergoes reassessment and the contract schedule is updated prior to deployment.

Upon termination, the vendor must assist with data export, revoke access, delete data per scope, and provide confirmation. The enterprise samples exported data, verifies revoked access, and checks deletion evidence before closing the file. The example illustrates that clauses deliver value only when connected to due diligence, onboarding, monitoring, and exit processes.

## Common mistakes

- **Using one addendum for all vendors:** failing to reflect differing data levels, access rights, and criticality.
- **Using vague language:** lacking scope, deadlines, pass criteria, or evidence.
- **Focusing only on data security:** neglecting availability, recovery, subcontractors, and service exit.
- **Not defining shared responsibility:** both customer and vendor assume the other is accountable.
- **Failing to align incident notification deadlines:** contractual deadlines leave insufficient time for the organization to meet its own obligations.
- **Accepting certifications as comprehensive proof:** failing to verify scope, period, exceptions, and customer-side controls.
- **Overlooking subcontractors:** not knowing where data and access flow onward.
- **Omitting audit rights or alternative evidence:** unable to verify controls when concerns arise.
- **Failing to manage exceptions:** unmet requirements accepted indefinitely or without an accountable owner.
- **Checking only at signing:** failing to track changes, incidents, and effectiveness in operations.
- **Lacking an exit plan:** data, accounts, or dependencies remain after service ends.
- **Treating commercial remedies as security measures:** collecting service credits while technical risks remain unresolved.

## Self-check on security requirements in contracts

Before approving a contract, confirm that the vendor is risk-classified; service, data, access rights, and processing locations are described; responsibilities among customer, vendor, and subcontractors are clear; requirements are specific and verifiable; clauses on identity, data, vulnerabilities, changes, logs, incidents, and BCP/DR are appropriate; SLAs and metrics have definitions, sources, and escalation thresholds; evidence and audit rights are sufficient; exceptions are assessed, approved, and time-bound; contract documents do not conflict; change and renewal mechanisms are defined; and the exit plan covers access revocation, data return/deletion, and verification. If the organization cannot determine who is accountable, what evidence proves compliance, or how non-compliance is handled, the clauses are not yet sufficient to support third-party risk governance.
