# Subcontractor risk

Within the **Vendor risk** chapter, subcontractor risk is the risk arising when a vendor or partner engages another organization to perform all or part of a service, process data, operate systems, or support the organization's operations. Subcontractors may sit across multiple tiers of the supply chain, preventing the organization from directly selecting or having full visibility into every party accessing its data and assets.

In the **SECURITY_GOVERNANCE_RISK** module, managing subcontractor risk helps organizations understand which parties actually deliver the service, where data flows, who holds access privileges, how obligations flow down, and who is accountable when an incident occurs. Managing the primary vendor is insufficient if that vendor subcontracts further without transparency, approval conditions, and oversight mechanisms. Organizations must control dependency chains commensurate with risk while preserving the ability to investigate, remediate, and safely terminate relationships.

## 1. What is Subcontractor Risk?

**Subcontractor risk** is the likelihood that a subcontractor or further downstream outsourced party fails to meet requirements, is compromised, experiences disruption, or alters operations, thereby affecting the service, data, systems, obligations, or objectives of the service-consuming organization.

A primary vendor may engage another entity to:
- Store or back up data.
- Operate data centers, network infrastructure, or cloud platforms.
- Develop, test, maintain, or support software.
- Provide support staff, call centers, or business process outsourcing.
- Perform security monitoring, log analysis, or incident response.
- Process payments, verify identities, or analyze data.
- Transport equipment, destroy storage media, or manage assets.

Risk can emerge at any tier. For instance, an organization contracts with a SaaS provider; the SaaS provider uses a cloud provider to store data; the cloud provider hires an operations support contractor in another location. Although the organization only contracts with the SaaS provider, its data and service still depend on downstream parties.

Subcontractor risk is not purely a security risk. It also encompasses availability, integrity, privacy, compliance, quality, resilience, concentration, geography, and service exit capability.

## 2. Distinguishing Subcontractor, Fourth Party, and Supply Chain

Terminology must be defined consistently in policies and contracts. Naming conventions may vary across industries, but relationships and responsibilities must be described clearly.

| Term | Meaning | Example |
|---|---|---|
| Third party | External entity with a direct relationship to the organization | SaaS vendor contracting with the enterprise |
| Primary vendor / main provider | Primary vendor accountable for delivering the service under contract | Company operating the SaaS platform |
| Subcontractor | Party hired by the primary vendor to perform part of the work | Technical support entity hired by the SaaS provider |
| Fourth party | Term for a party at the next tier in the vendor's supply chain | Cloud provider used by a subcontractor |
| nth party | Party at deeper tiers in the chain | Infrastructure operations contractor for the cloud provider |
| Subprocessor | Party processing personal data on behalf of a processor or along the processing chain | Subcontracted data analytics or storage entity |
| Supply chain | Entire network of parties, components, and services contributing to service delivery | Developers, cloud, CDN, SOC, and support contractors |

A single entity may be both a subcontractor contractually and a subprocessor by data processing role. Identify actual roles, decision-making authority, processed data, and contractual relationships rather than relying solely on labels.

## 3. Why Does Subcontractor Risk Matter?

Outsourcing creates dependency points that the organization may not directly control. An incident at a deep tier can propagate across multiple customers or services.

Reasons requiring governance:

1. **Limited visibility:** the organization may not know every party processing data or operating service components.
2. **Indirect control:** the primary vendor may lack strong enough technical or contractual leverage to compel subcontractor remediation.
3. **Incident propagation:** a shared subcontractor can simultaneously affect multiple vendors and customers.
4. **Data risk:** data may be replicated, relocated, or processed by unassessed parties.
5. **Obligation gaps:** primary contract clauses fail to flow down to lower tiers.
6. **Investigation difficulty:** logs, evidence, and relevant personnel may span multiple organizations.
7. **Service disruption:** financial, staffing, technical, or geographic issues at a subcontractor can disrupt the primary service.
8. **Switching difficulty:** deep dependency chains can increase transition time and costs.
9. **Concentration risk:** multiple services may share the same cloud, library, identity provider, or operations unit.
10. **Termination challenges:** data, backups, accounts, and connections may persist after the primary contract ends.

A contract with the primary vendor does not automatically prove every subcontractor is compliant. Organizations must verify the mechanisms by which the primary vendor selects, vets, binds, and monitors those parties.

## 4. Scope of Subcontractor Management

Scope should be based on a subcontractor's impact on the organization's data, systems, services, and obligations. Not every party in the chain needs the same degree of direct due diligence, but critical parties must be identified and managed.

Scope dimensions include:

- **Service:** the work performed by the subcontractor and its criticality to the primary service.
- **Data:** categories of data accessed, stored, transmitted, backed up, or analyzed.
- **Assets:** systems, networks, applications, devices, keys, and credentials.
- **Access privileges:** administrative access, remote access, production access, or emergency support.
- **Location:** countries, cloud regions, data centers, and personnel access locations.
- **Deeper subcontractors:** further sub-contracted parties and their roles.
- **Timeframe:** start, change, renewal, and termination dates of participation.
- **Obligations:** relevant legal, contractual, customer, and policy requirements.

Prioritize subcontractors with access to sensitive data, operating critical components, processing high volumes, situated in jurisdictions with specific legal requirements, or hard to replace.

## 5. Service Chain Model and Data Flows

To understand risk, describe how the service is produced and how data traverses each party. A diagram showing only the primary vendor is usually insufficient.

Example:

~~~mermaid
flowchart TD
    A["Service-consuming organization"] --> B["SaaS provider"]
    B --> C["Cloud provider"]
    B --> D["Outsourced SOC"]
    C --> E["Infrastructure operations contractor"]
    B --> F["Customer support service"]
    F --> G["Outsourced ticket-handling unit"]
    C --> H["Backup service"]
~~~

The diagram should clarify:
- Which data is transferred to each party?
- Which party stores, processes, administers, or can access it?
- Are there data replicas, logs, caches, or backups?
- Which geographic regions do data flows traverse?
- Which party controls encryption keys?
- Who can access the production environment?
- Which party is responsible when an incident is detected?
- Are there reverse data flows back to the organization or onward to other vendors?

Never assume a subcontractor processes only the data described by the primary vendor. Verify actual data flows, including telemetry, logs, support data, and backups.

## 6. Building a Subcontractor Inventory

An inventory shows who participates in the supply chain, which services depend on them, and their risk levels.

Each record should contain:
- Subcontractor ID and legal name.
- Associated primary vendor.
- Delivered service or component.
- Description of role and responsibilities.
- Data accessed or processed.
- Related assets, systems, and environments.
- Access privileges and connectivity methods.
- Operating and data storage locations.
- Deeper subcontractors if applicable.
- Criticality and tier.
- Start and end dates of engagement.
- Basis of notification or approval.
- Due diligence outcomes and findings.
- Monitoring status, exceptions, and actions.
- Last assessment date and next review date.

The inventory should link to the Third-party Register, Contract Register, Asset Register, Data Inventory, Risk Register, and access privilege catalogs. Stable identifiers enable traceability from the primary vendor down to deeper tiers.

Define who is accountable for updating the inventory. The primary vendor may be required to disclose and notify changes; the vendor manager or TPRM function verifies completeness; the business owner confirms service impact.

## 7. Tiering Subcontractor Criticality

Due diligence and monitoring depth must correspond to the impact if a subcontractor fails or is compromised.

Assessment factors:
1. Data sensitivity and volume.
2. Access to production or privileged systems.
3. Component essentiality to the service.
4. Substitutability and recovery time.
5. Dependency of multiple services on the same subcontractor.
6. Processing location and related legal obligations.
7. Likelihood of further subcontracting.
8. Incident history and remediation quality.
9. Degree of control the primary vendor can enforce.
10. Ability to supply evidence and support investigations.

Reference tiering model:

| Tier | Characteristics | Example | Management approach |
|---|---|---|---|
| Tier 1 — Critical | Accesses sensitive data, operates essential components, or can cause major impact | Production cloud hosting, customer data processor, SOC handling critical alerts | Prior approval, in-depth due diligence, flow-down clauses, strict monitoring, and replacement plan |
| Tier 2 — High | Supports critical systems or accesses controlled data | Application maintenance contractor, backup service | Domain-based assessment, evidence, periodic review |
| Tier 3 — Medium | Limited scope, less sensitive data, or alternatives exist | Business support unit | Basic due diligence, standard clauses, and periodic monitoring |
| Tier 4 — Low | No access to critical data/systems and minimal service impact | Auxiliary supplier with no data contact | Recordkeeping and simple screening |

Tiers can shift as roles, data, access privileges, or dependencies evolve. A subcontractor initially providing only technical support may become Tier 1 if granted production administrative access.

## 8. Assessing Inherent Risk and Residual Risk

Inherent risk reflects risk prior to accounting for specific controls. Residual risk is the risk remaining after evaluating controls at the subcontractor, primary vendor, and customer organization.

Scenarios to examine:
- Subcontractor accesses data outside permitted scope.
- Subcontractor staff use shared accounts or unrevoked access.
- Data is moved to an unapproved location.
- Subcontractor suffers ransomware or loses operational capability.
- Software updates or supply chain components are compromised.
- Subcontractor fails to notify the primary vendor promptly of an incident.
- Subcontractor fails to delete data after termination.
- A shared subcontractor creates a concentrated point of failure.
- Primary vendor cannot compel the subcontractor to supply evidence.
- Subcontractor further outsources to another party without notice.

Assessments must document:
- Scenario and affected assets/services.
- Likelihood and impact.
- Existing controls at each tier.
- Verification evidence.
- Gaps and assumptions.
- Residual risk and owner.
- Additional measures, deadlines, and approval authority.

Do not take a primary vendor's certification as proof that all subcontractors are covered. Check report scope, service lists, carve-outs, included subcontractors, and controls the customer must execute itself.

## 9. Subcontractor Due Diligence

Due diligence can be performed directly by the organization, via the primary vendor, or a combination of both. The approach depends on criticality, contractual rights, and access feasibility.

### 9.1. Due Diligence Domains

| Domain | Areas to verify |
|---|---|
| Governance | Policies, owners, risk management process, and vendor accountability |
| Identity and access | MFA, least privilege, privileged accounts, reviews, and revocation |
| Data protection | Classification, encryption, key management, retention, deletion, and customer segregation |
| Infrastructure and configuration | Cloud, network, endpoint controls, hardening, and change management |
| Security operations | Patching, monitoring, logging, detection, and response |
| Secure development | Source code, dependencies, pipelines, testing, and releases |
| Business continuity | Backups, DR, RTO/RPO, dependencies, and exercises |
| Incidents | Notification timelines, investigation coordination, evidence preservation, and remediation |
| Personnel | Appropriate screening, confidentiality, training, and offboarding management |
| Deeper subcontractors | Disclosure, due diligence, flow-down, and monitoring |
| Compliance | Legal and contractual obligations, certifications, and assurance reports |
| Sustainability | Financials, staffing, technical capability, and substitutability |

### 9.2. Evidence to Request

Requests may include:
- Legal entity profile and service description.
- Architecture diagrams, data flows, and location lists.
- Subcontractor list and roles.
- Policies, procedures, and responsibility matrices.
- Appropriately scoped assurance reports or certifications.
- Testing, vulnerability scan, and remediation reports.
- Recovery and response exercise results.
- Descriptions of IAM, MFA, PAM, and logging.
- Incident notification procedures and points of contact.
- Proof of data deletion or return when needed.

### 9.3. Verification Over Self-Attestation

Questionnaire answers must be cross-checked against evidence. Clarify:
- Does the report cover the exact legal entity, services, and locations?
- Is the reporting period sufficiently recent?
- Are there exceptions, modified opinions, or carve-outs?
- Is the subcontractor included in the report scope?
- Do findings have remediation plans and closure evidence?
- Does the primary vendor verify flow-down execution?

If direct due diligence is impossible, document alternative sources and limitations. For critical subcontractors, inability to verify may increase residual risk or trigger non-approval.

## 10. Approval Rights and Notification Obligations

Organizations must define how much freedom the primary vendor has to select subcontractors. This authority should depend on risk level and data/service types.

Common models:

| Model | Application | Suitable when |
|---|---|---|
| Prior approval | Vendor must obtain consent before adding or changing a subcontractor | Sensitive data, critical services, or obligations requiring strict control |
| Prior notice | Vendor notifies in advance within an agreed window; organization has objection rights per contract | Transparency and evaluation time are needed |
| Approved list | Only subcontractors named on an approved list or schedule may be used | Chain is relatively stable and manageable |
| Post-change notice | Notification after change within a defined timeframe | Only suitable for low-criticality changes with compensating controls |

Objection rights require a handling workflow. The organization must assess risk, request mitigating measures, require subcontractor replacement, or terminate the service if agreement cannot be reached. Never grant approval rights without response timelines or designated authority, as doing so can disrupt operations.

## 11. Flow-Down — Passing Obligations to Subcontractors

Flow-down requires the primary vendor to embed relevant obligations into subcontractor contracts or agreements to maintain equivalent protection across the chain.

Obligation categories to flow down where appropriate:
- Information security and purpose limitation.
- Data classification, processing, storage, and transfer.
- Encryption and key management.
- Access privileges, MFA, least privilege, and revocation.
- Logging, monitoring, and evidence preservation.
- Vulnerability, patch, and change management.
- Secure software development and component management.
- Incident notification, coordination, and response support.
- Audit support and evidence provision obligations.
- Personnel and security management.
- Control over deeper subcontractors.
- Data return, deletion, and offboarding support.
- Record retention and cooperation with competent authorities where applicable.

Not every primary contract clause can be copied verbatim into a subcontract. Translate obligations into equivalent, verifiable requirements suited to the subcontractor's role. For instance, a storage-only subcontractor may not decide end-customer notification, yet must promptly notify the primary vendor and support investigations.

Flow-down must be verified with evidence such as subcontract clauses, primary vendor attestations, review results, or assurance reports. Simply stating "vendor ensures sub-party compliance" without verification mechanisms leaves a gap.

## 12. Shared Responsibility in the Subcontractor Chain

Responsibilities must be defined by actual operations. The primary vendor is usually responsible for contract management and subcontractor oversight; the subcontractor is responsible for executing in-scope controls; the service-consuming organization is responsible for decisions, configurations, and obligations within its scope.

| Activity | Consuming organization | Primary vendor | Subcontractor |
|---|---|---|---|
| Approve service and risk | Accountable | Consulted | Informed |
| Disclose subcontractor chain | Review/approve per contract | Accountable | Responsible for supplying info |
| Protect subcontractor infrastructure | Risk-based oversight | Accountable per contract | Responsible for operation |
| Configure customer tenant | Accountable/Responsible | Supports per service | Involved only if assigned |
| Notify organization of incident | Receives and assesses | Accountable for timely relay | Responsible for notifying primary vendor |
| Provide evidence | Requests and evaluates | Accountable for coordination | Responsible for supplying in-scope portion |
| Revoke access upon termination | Confirms and monitors | Accountable for coordination | Responsible for executing its access portion |

This table is an example. A formal RACI must reflect contracts, architecture, data processing roles, and service models. Organizations should never assume primary vendor contractual liability eliminates the need for organizational oversight.

## 13. Contractual Clauses Regarding Subcontractors

The master contract and security addendum should clearly describe chain management.

Clauses to examine:

| Clause group | Requirements to clarify |
|---|---|
| Disclosure | Subcontractor list, services, data, and locations |
| Approval/notification | Process for adding, modifying, or replacing subcontractors |
| Flow-down | Security, data, access, incident, and audit obligations passed down |
| Liability | Primary vendor remains contractually liable for subcontractor performance |
| Inspection | Rights to receive info, reports, evidence, or scoped audits |
| Incidents | Notification timelines, contacts, contents, and investigation support |
| Data | Purpose, location, retention, transfer, return, and deletion |
| Deeper subcontractors | Conditions for sub-subcontracting, disclosure, and continued flow-down |
| Changes | Notice of ownership, location, service, or control changes |
| Remediation | Plans, deadlines, evidence, and right to require action |
| Termination | Right to require replacement, suspend, or terminate if risk is unacceptable |
| Exit | Data transfer, access revocation, copy deletion, and transition support |

Clauses must be practical. Direct audit rights at every subcontractor may be unfeasible in certain cloud or shared-service models. In those cases, establish alternative mechanisms such as independent reports, scoped inspections, information request rights, and remediation cooperation obligations. Limitations of alternative mechanisms must be documented in the risk assessment.

## 14. Managing Subcontractor Access

Subcontractor personnel may receive access to systems of the primary vendor or the consuming organization. Access must be limited by need, duration, and scope.

Requirements:
- Identify the individual and organization using each account.
- Issue individual named accounts; avoid shared accounts.
- Enforce MFA and strong authentication methods.
- Grant least privilege restricted by system.
- Require approval prior to granting sensitive privileges.
- Use managed remote access channels.
- Monitor access sessions and privileged actions.
- Review access periodically and upon trigger events.
- Immediately revoke access when staff leave the project or change roles.
- Check emergency accounts and deeper subcontractor privileges.

Organizations should know who can directly or indirectly access their data and environments. If the primary vendor cannot list specific personnel due to operating models, require equivalent verification mechanisms such as session attribution, access logs, and personnel control attestations.

## 15. Data Management and Processing Locations

Data may cross multiple organizations and geographic jurisdictions. Determine which data may be transferred, who processes it, for what purpose, where, and under what retention terms.

Questions:
- Does the subcontractor access production data or de-identified data?
- Are there replicas, caches, logs, or backups?
- Is data encrypted in transit and at rest?
- Who controls encryption keys?
- Can data be transferred to other countries or regions?
- Can the subcontractor use data for its own purposes?
- Is data shared with subsequent parties?
- How are retention periods and deletion mechanisms enforced?
- Is proof of return or deletion provided upon termination?

If personal data is involved, determine each party's role in the processing chain and corresponding obligations. Engaging a subcontractor does not automatically remove responsibilities of the controller or primary processor. Data transfer, notice, data subject rights, and retention requirements must be verified by legal or privacy functions under applicable laws and contracts.

## 16. Lifecycle Monitoring of Subcontractors

Initial assessment is insufficient because subcontractors can change staff, locations, technology, deeper contractors, and control posture.

Monitoring activities include:
- Tracking subcontractor lists and changes.
- Reviewing assurance reports and certifications.
- Tracking findings, vulnerabilities, and corrective actions.
- Checking SLAs and service quality.
- Monitoring incidents, alerts, and notifications.
- Reviewing access privileges and accounts.
- Checking changes in data location and architecture.
- Monitoring flow-down execution.
- Reviewing inspection or audit results.
- Re-evaluating tier and residual risk.

Frequency must align with criticality and rate of change. Tier 1 subcontractors may require event-driven change notices, frequent finding reviews, and periodic re-vetting. Lower-tier subcontractors may be monitored through primary vendor attestations and longer review cycles.

## 17. Handling Incidents Involving Subcontractors

Incidents may be detected by the organization, primary vendor, or subcontractor. Notification chains must be short enough for the organization to assess impact and fulfill its obligations.

When an incident occurs:
1. Identify the affected subcontractor, primary vendor, and services.
2. Identify involved data, systems, assets, and customers.
3. Record detection time, estimated onset time, and information source.
4. Activate the organization's incident response process.
5. Require the primary vendor to coordinate containment and evidence preservation.
6. Identify which subcontractor holds logs, systems, or data needed for investigation.
7. Evaluate notification obligations and applicable deadlines.
8. Track updates, decisions, and corrective measures.
9. Assess root cause and potential impact on other services.
10. Update the Risk Register, Vendor Register, and finding records.

Contracts should require subcontractors to notify the primary vendor quickly enough for the primary vendor to meet its deadline to the organization. Never specify only the final notification deadline to the organization while ignoring propagation time across tiers.

## 18. Managing Subcontractor Changes

Changes can substantially alter risk. Events requiring notification and assessment include:
- Adding or replacing a subcontractor.
- Changing services or processing scope.
- Relocating data storage or processing.
- Adding deeper subcontractors.
- Modifying access privileges or connectivity methods.
- Ownership changes, mergers, or acquisitions.
- Loss of certification or altered assurance outcomes.
- Changes in key operational personnel.
- Changes in financial condition or service delivery capacity.

Change workflow:
1. Primary vendor notifies per contractual terms.
2. Organization identifies affected services, data, and assets.
3. TPRM assesses criticality and new risks.
4. Security, privacy, legal, and business owner review specialist aspects.
5. Request additional due diligence or evidence.
6. Approve, object, or require an alternative.
7. Update inventory, contracts, risks, and control mappings.
8. Monitor implementation and verify post-change.

Do not allow a new subcontractor to access data or systems before approval conditions and necessary controls are satisfied.

## 19. Concentration Risk in the Subcontractor Chain

A single subcontractor may serve multiple primary vendors. Consequently, an organization can face concentration risk even when direct vendors appear independent.

Examples:
- Multiple SaaS providers all using a single cloud region.
- Multiple authentication services relying on the same identity provider.
- Multiple applications sharing a common library or release pipeline.
- Multiple SOC vendors relying on the same telemetry source.
- Multiple data processors sharing one backup platform.

Map dependencies and evaluate:
- Number of critical services dependent on one party.
- Correlation of incidents.
- Substitutability or transition capability.
- Recovery time if the subcontractor ceases service.
- Ability to retrieve and migrate data.
- Independent fallback options.
- Geographic and infrastructure concentration.

Treatments may include diversification, redundant architectures, independent backups, standardized data exports, transition plans, and exercises. Diversification does not always reduce risk if the organization lacks capacity to manage additional vendors; evaluate both cost and complexity.

## 20. Managing Findings and Remediation

Subcontractor findings must be tracked through the primary vendor and linked to organizational risks.

Finding records should include:
- Finding ID and Subcontractor ID.
- Associated primary vendor and service.
- Description, source, and timestamp of finding.
- Affected criteria or clauses.
- Involved assets, data, and scope.
- Severity and risk level.
- Containment or compensating measures.
- Root cause and remediation plan.
- Owner, deadline, and interim milestones.
- Completion evidence and verifier.
- Decision to continue, restrict, or terminate the relationship.

Do not close findings when the vendor merely submits a plan. Verify actions are implemented and effective. For severe or recurring findings, the organization may demand independent testing, restrict privileges, pause data flows, or consider termination under contract.

## 21. Renewal and Re-Vetting

Before renewing a service involving subcontractors, reassess the chain rather than reviewing only the primary vendor.

Review items:
- Is the subcontractor list still accurate?
- Are there new parties or data location changes?
- Are assurance reports still valid and properly scoped?
- Are there critical findings or overdue actions?
- Were incidents during the term handled with lessons applied?
- Were SLAs and service quality met?
- Has concentration or dependency risk increased?
- Can the subcontractor be replaced if needed?
- Are flow-down clauses and audit rights still suitable?
- Is residual risk within appetite and approval authority?

If the primary vendor cannot supply required information or a critical subcontractor poses unacceptable risk, evaluate renewal conditions, alternatives, or exit plans.

## 22. Offboarding and Ending Subcontractor Involvement

A subcontractor may cease participation while the primary contract continues. Therefore, manage both subcontractor replacement and full service termination.

Steps:
1. Confirm termination date and scope of involvement ending.
2. Identify related data, systems, assets, and privileges.
3. Revoke accounts, tokens, keys, certificates, and connections.
4. Return or transfer data per agreement.
5. Confirm deletion of data and copies consistent with retention obligations.
6. Recover equipment, documents, and physical access.
7. Transfer knowledge and operational documentation.
8. Verify replacement subcontractor has been vetted and approved.
9. Verify no unintended data flows or access privileges remain.
10. Update inventory, contracts, risk, and control registers.
11. Retain completion evidence and primary vendor confirmation.

Handle backups, logs, legally retained data, or evidence under legal hold appropriately. If immediate deletion is impossible due to technical cycles, document the timeline, protective controls, and completion verification method.

## 23. Integration with Risk Governance and Internal Processes

Subcontractor management must connect with other processes so changes or actions are not missed.

| Process | Integration point |
|---|---|
| Third-party risk management | Inventory, tiering, due diligence, and primary vendor monitoring |
| Procurement | Requiring subcontractor disclosure before commitment |
| Contract management | Managing notice, approval, flow-down, audit, and exit |
| Privacy governance | Tracking subprocessors, data flows, locations, and obligations |
| IAM / PAM | Managing identities, privileges, and access revocation |
| Change management | Assessing subcontractor, architecture, and location changes |
| Incident response | Notification chain, investigation, and coordinated response |
| Business continuity | Evaluating dependencies, substitution, and recovery |
| Compliance management | Mapping obligations and contract clauses |
| Risk Register | Tracking inherent, residual, and concentration risks |
| Audit and assurance | Evidence, inspection rights, and finding tracking |
| Asset / Data inventory | Linking assets, data, and processing flows to parties |

Every subcontractor change should trigger updates to related records. Never update only the vendor register while neglecting the Data Inventory, Risk Register, or IAM.

## 24. Records and Evidence to Maintain

A subcontractor management program must preserve evidence of identification, approval, due diligence, monitoring, and termination.

| Record | Contents |
|---|---|
| Subcontractor inventory | Name, role, service, data, location, tier, and status |
| Supply-chain map | Relationships across organization, primary vendor, and lower tiers |
| Data-flow map | Data flows, storage locations, processors, and transfer points |
| Due diligence record | Questionnaires, reports, evidence, findings, and verification |
| Approval / notice record | Notices, objections, approvals, and conditions |
| Contract flow-down | Applicable clauses and proof of obligation pass-through |
| Responsibility matrix | Owners and responsibilities of each party |
| Access register | Accounts, privileges, durations, and access logs |
| Monitoring record | SLAs, certifications, findings, incidents, and reviews |
| Finding/action register | Actions, owners, deadlines, and closure evidence |
| Incident record | Timeline, notices, investigation, and remediation |
| Exit record | Access revocation, data return/deletion, and transition |
| Audit trail | Updater, timestamp, changes, and rationale |

Evidence must include source, period, scope, provider, and appropriate access controls. Sensitive subcontractor documents must be stored in approved repositories with restricted viewing and retention adherence.

## 25. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Executive management | Approve policy, risk appetite, and decisions on critical risks |
| Third-party risk function | Manage methodology, inventory, tiering, assessments, and reporting |
| Business owner | Accountable for needs, service objectives, and business risk |
| Vendor manager | Coordinate primary vendor and request subcontractor details |
| Procurement | Ensure procurement workflows trigger disclosure and due diligence |
| Legal | Review approval rights, flow-down, liability, and termination |
| Security | Evaluate access, infrastructure, logging, vulnerabilities, and incidents |
| Privacy / Data protection | Evaluate processing roles, data, locations, and subcontractors |
| Compliance / GRC | Map obligations, track gaps, and manage evidence |
| Primary vendor | Disclose, vet, bind, and monitor subcontractors |
| Subcontractor | Execute controls and obligations within its scope |
| Risk owner | Assess residual risk and propose treatment |
| Internal audit | Independently evaluate program within audit scope |

The primary vendor must bear clear responsibility for managing parties it hires. The consuming organization still needs to verify that this mechanism operates effectively and that residual risk is accepted by proper authority.

## 26. Subcontractor Risk Tracking Metrics

| Metric | Reference measurement | Meaning |
|---|---|---|
| % of critical vendors fully disclosing subcontractors | Records with verified list and roles / total critical vendors | Measures chain visibility |
| % of critical subcontractors vetted | Tier 1/2 subcontractors with valid due diligence / total Tier 1/2 subcontractors | Measures coverage |
| % of changes notified on time | Changes notified per contract / total identified changes | Measures notice compliance |
| % of verified flow-downs | Subcontractors with proof of equivalent clauses / total requiring flow-down | Measures contractual effectiveness |
| % of overdue findings | Overdue unclosed findings / total open findings | Tracks backlog |
| % of subcontractors with valid evidence | Records with properly scoped and current evidence / total requiring evidence | Measures verifiability |
| % of incidents notified on time | Incidents notified within SLA / total in-scope incidents | Measures notification chain effectiveness |
| % of complete offboardings | Ended engagements with verified access and data handling / total ended engagements | Measures safe termination |
| Subcontractor concentration | Number of critical services dependent on the same party or platform | Detects concentrated failure points |
| Recurrence rate | Findings repeating with same root cause / total closed findings | Evaluates root-cause remediation |

Define denominators, data sources, measurement periods, and handling of non-applicable subcontractors. A high disclosure rate does not prove inventory completeness if the organization lacks independent cross-checks or fails to inspect deeper tiers.

## 27. Example: SaaS Vendor Using Cloud and Support Subcontractor

An organization engages a SaaS platform to manage customer records. The SaaS vendor uses a cloud provider to host data and hires a technical support contractor to handle tickets. The support contractor can view partial customer details when troubleshooting errors.

### 27.1. Chain Identification

The organization maps:
- Organization: service consumer defining ingested data.
- SaaS provider: operates application, manages tenant, and coordinates subcontractors.
- Cloud provider: provides infrastructure and stores data.
- Support subcontractor: processes tickets and accesses data on a case-by-case basis.

### 27.2. Criticality Assessment

The cloud provider is rated Tier 1 because it stores data and supports production services. The support subcontractor is rated based on data visibility, access methods, and necessity of support operations.

### 27.3. Due Diligence and Contract

The organization requires the SaaS provider to:
- Disclose subcontractor names, roles, and locations.
- Provide appropriately scoped assurance reports.
- Confirm MFA, least privilege, and logging for support staff.
- Demonstrate flow-down of security and incident notification clauses.
- Provide advance notice before changing subcontractors or processing locations.
- Supply evidence and investigation support during incidents.

### 27.4. Onboarding and Monitoring

The organization ingests production data only after approval conditions are met. The SaaS provider enforces ticket-based, short-lived, logged support access. GRC monitors changes, assurance reports, and findings; security reviews access privileges and sensitive sessions.

### 27.5. Handling Changes

If the SaaS provider wants to replace the support unit with a company in another location, the organization reassesses data flows, obligations, access privileges, and contract terms. The change proceeds only after satisfying agreed notification or approval procedures.

### 27.6. Termination

When the support subcontractor's involvement ends, the SaaS provider must revoke privileges, confirm disposition of support data, and update the inventory. The organization retains verification evidence and checks whether residual accounts, logs, or data copies require handling.

This example shows that a subcontractor need not operate the core service to create substantial risk if it has access to data or systems.

## 28. Common Mistakes

- **Managing only the contracting vendor:** ignoring lower tiers of the chain.
- **Not requiring disclosure:** lacking visibility into which parties touch data and services.
- **Recording only subcontractor names:** missing roles, data, locations, and access privileges.
- **Not assessing by criticality:** applying identical procedures to every party.
- **Relying entirely on primary vendor assurances:** skipping verification of flow-down or evidence.
- **Lacking notice/approval rights:** vendor alters the chain without the organization knowing.
- **Generic flow-downs:** clauses not translated into verifiable obligations.
- **Ignoring deeper subcontractors:** stopping at the first sub-tier.
- **Unclear shared responsibility:** uncertainty over who notifies, investigates, or remediates.
- **Overlooking data location:** location changes trigger obligations without evaluation.
- **Uncontrolled access privileges:** subcontractor staff retain access after work ends.
- **Not monitoring changes:** lists and assurance reports go stale.
- **Ignoring concentration risk:** multiple vendors rely on the same sub-party.
- **Closing findings on plans alone:** lacking evidence of effectiveness.
- **Skipping offboarding verification:** data, accounts, and connections persist.
- **Treating contracts as sufficient:** failing to verify operational execution of obligations.

## 29. Self-Check for Subcontractor Risk Management Program

1. Does the organization require primary vendors to disclose participating subcontractors?
2. Does the inventory capture roles, services, data, access privileges, and locations?
3. Are deeper subcontractors and critical dependencies identified?
4. Do tiers reflect data, access level, criticality, and substitutability?
5. Does due diligence verify reports, scope, period, exceptions, and evidence?
6. Do contracts define notification, approval, and objection rights for changes?
7. Are security, data, incident, audit, and exit obligations appropriately flowed down?
8. Is there a shared responsibility matrix across organization, primary vendor, and subcontractors?
9. Are subcontractor personnel access rights uniquely identified, restricted, monitored, and revoked?
10. Are data flows and processing locations updated upon change?
11. Are certifications, SLAs, findings, incidents, and changes monitored across the lifecycle?
12. Are concentration risk and replacement options evaluated?
13. Do findings have owners, deadlines, compensating controls, and closure verification?
14. Does offboarding confirm access revocation, data return/deletion, and inventory updates?
15. Do records contain sufficient evidence to trace decisions and accountability?

Subcontractor risk management gives organizations visibility into the parties operating behind primary vendors and clarifies how they impact data, systems, and services. When chains are mapped, criticality is tiered, obligations flow down, changes are notified, and operations are monitored with evidence, organizations can manage risk across the supply chain while maintaining accountability for the services they use.
