# Due diligence

Due diligence (pre-engagement assessment) is the process of collecting, verifying, and evaluating information about a third party before an organization selects it, signs a contract, shares data, or entrusts it with delivering a service. In information security governance, this activity helps determine whether a vendor, partner, outsourcer, or subcontractor has sufficient capabilities, controls, and resilience to meet the organization's requirements.

In the **SECURITY_GOVERNANCE_RISK** module, due diligence connects third-party governance with asset identification, risk assessment, risk appetite, treatment selection, and residual risk tracking. The organization must understand which data and services will be handed over externally, what access the third party holds, what dependencies are created, what consequences arise if the service fails, and what evidence supports the decision.

Due diligence is not merely sending out a security questionnaire and filing the answers. A quality process must be risk-based, verify critical claims, evaluate gaps, define engagement conditions, and record an authorized party accepting residual risk.

## 1. Role of due diligence in third-party governance

Organizations often rely on providers of cloud, SaaS, data centers, payment services, consulting, IT operations, SOC, data processing, customer support, and many other partner types. Each relationship can introduce new access, data flows, operational dependencies, or obligations.

If assessment occurs only after contract signing, the organization may already be committed to a vendor that fails to meet requirements or is difficult to replace. Pre-engagement due diligence uncovers issues early and embeds security requirements into selection, negotiation, and service design.

This activity supports:

- Identifying risks before handing over data, assets, or processes externally.
- Assessing the capability and maturity of the control system.
- Checking readiness to meet legal, contractual, and policy obligations.
- Understanding dependencies on the vendor and subcontractor chain.
- Evaluating service sustainability and recovery capability.
- Defining engagement conditions, mitigating measures, and oversight rights.
- Providing grounds to select, reject, defer, or conditionally accept.
- Establishing a baseline for lifecycle monitoring and reassessment.

Due diligence is one stage in the third-party governance lifecycle. Initial due diligence results must be converted into contractual requirements, operational controls, and monitoring programs once the engagement begins.

## 2. Distinguishing due diligence from related activities

Third-party evaluation activities are related but have different objectives and timing.

| Activity | Focus | Typical timing |
|---|---|---|
| Due diligence | Assessing risk, capability, and suitability prior to engagement decisions | Prior to selection, signing, or material change |
| Vendor selection | Comparing vendors on business, technical, cost, and risk requirements | During procurement |
| Contract review | Examining clauses, responsibilities, rights, and obligations | Before signing and upon contract amendments |
| Security assessment | Evaluating security controls of a service or system | Before deployment and periodically |
| Ongoing monitoring | Tracking changes, incidents, metrics, and obligations during engagement | Continuously or periodically |
| Audit / assurance | Independent evaluation or providing assurance over a defined scope | Per plan or upon request |
| Renewal assessment | Reassessing risk and relationship performance prior to renewal | Before renewal |
| Exit assessment | Evaluating termination, data transition, access revocation, and data deletion | At relationship conclusion |

A third-party certification or assessment report can be an input to due diligence, but it does not automatically replace the entire assessment activity. The organization must still verify whether the report covers the exact service, data, locations, and time period in scope.

## 3. Defining the scope of a third-party relationship

Before sending information requests, the intended relationship must be clearly described. One vendor may offer multiple services with varying risk levels; assessing an entire corporate group may be unnecessary when the actual scope is one specific service.

Scope should define:

- Contracting legal entity and service-delivering units.
- Services, products, functions, and processes provided.
- Relevant assets, systems, and environments.
- Types of data accessed, processed, stored, or transmitted.
- User groups and access types.
- Processing, storage, and support locations.
- Subcontractors and underlying platform services.
- Criticality of the service to business operations.
- Term, scale, and deployment model.
- Applicable obligations and requirements.

Service scope must be distinguished from legal entity scope. Control reports for a parent company do not necessarily cover the subsidiary, support center, or platform delivering the service being procured.

## 4. Risk-based tiering of third parties

Not every vendor requires the same depth of due diligence. A risk-based approach focuses resources on relationships capable of causing significant impact.

Tiering factors may include:

- Criticality of the service to business operations.
- Sensitivity and volume of processed data.
- Access to networks, systems, and privileged accounts.
- Potential impact on confidentiality, integrity, and availability.
- Dependency level and vendor substitutability.
- Geographic scope and subcontractor chain.
- Legal, contractual, and industry obligations.
- Recovery capability and tolerable outage duration.
- History of incidents, findings, and breaches.
- Rate of change or service complexity.

A three-tier model can serve as a starting point:

| Tier | Characteristics | Suggested due diligence approach |
|---|---|---|
| Low | Processes no sensitive data, no access to critical systems, limited impact | Basic checks, confirmation of obligations and legal entity info |
| Medium | Processes internal data or supports important processes, with alternatives available | Scoped questionnaire, document review, and selected evidence |
| High / Critical | Processes sensitive data, privileged access, essential service, or hard-to-replace dependency | Deep due diligence, independent evidence, supply chain and recovery review, contracting, and appropriate approval level |

Tiering thresholds must be defined by the organization. This should not be treated as a universal standard or assigned solely based on contract value. A low-cost service can still carry high risk if granted access to sensitive data or critical systems.

## 5. Building an initial risk profile

Before assessing controls, describe what could go wrong as a result of the vendor relationship.

Scenario examples:

- Vendor personnel access customer data beyond authorized scope.
- A third-party support account is compromised and used to access systems.
- Vendor outage disrupts payment or customer care processes.
- A subcontractor processes data at an unapproved location.
- Backups or exported data are not deleted after contract termination.
- The vendor fails to report an incident within the committed timeframe.
- A vulnerability in a shared component affects multiple customers or services.
- The organization cannot migrate data or replace the service when the contract terminates.

Each scenario should specify source or cause, event, asset, and consequence. Avoid generic statements such as "the vendor poses a cybersecurity risk" because that description fails to pinpoint protected targets and controls requiring evaluation.

## 6. Assessing data and access rights

Data and access rights are typically the two primary drivers of third-party relationship risk.

Determine:

- Which data can the third party view, create, modify, delete, or export?
- Does the data include personal info, trade secrets, credentials, or sensitive data?
- Under what purpose and instructions is the data processed?
- Are copies, caches, logs, or derived data stored?
- Where is data stored and through which systems does it transit?
- Who has access, including support staff and administrators?
- Is access restricted by task, duration, and environment?
- Are strong authentication, logging, and access reviews enforced?
- How is data returned or deleted upon termination?

Data flows should be mapped or described from source to destination, through intermediate services and subcontractors. If data can be copied to support or analytics environments, those copies must also fall within assessment scope.

Do not accept claims that "the vendor does not store data" if the service processes data in memory, logs, temporary copies, or support systems. Ask specifically about the data lifecycle and supporting evidence.

## 7. Assessing security governance and accountability

A vendor with strong technology but unclear accountability can still introduce substantial risk.

Areas to examine:

- Information security policies and applicability scope.
- Leadership roles and security accountability.
- Risk and exception management processes.
- Division of responsibilities among vendor, customer, and subcontractors.
- Change approval and configuration management mechanisms.
- Policy and control review processes.
- Employee training and confidentiality commitments.
- Conflict of interest management and segregation of duties.
- Handling of audit findings and corrective actions.
- Notification mechanisms for changes that may impact the service.

Request evidence that policies are approved, communicated, and reviewed. A standalone policy document does not prove requirements are executed in operations.

## 8. Assessing identity and access management

If a vendor or its staff have access to organizational assets, evaluate the entire access lifecycle.

Key areas:

- Unique identifiers per person and service account.
- Multi-factor authentication (MFA) for access commensurate with risk.
- Least privilege and task-based restrictions.
- Approval prior to access provisioning.
- Privileged account and emergency access management.
- Periodic access reviews and reviews upon role change.
- Timely access revocation when staff leave the project or vendor.
- Monitoring of remote access sessions.
- Logging and log protection.
- Procedures for handling compromised credentials.

Distinguish vendor employee access from technical system-to-system integration permissions. API keys, service accounts, certificates, and tokens are also credentials requiring appropriate management, scoping, and rotation.

If access spans multiple systems, evaluate shared dependencies and isolation capability if an account is compromised.

## 9. Assessing infrastructure and application protection

For technology services, understand how the vendor secures infrastructure and software within the service scope.

Common topics:

- Network architecture and segmentation.
- Configuration management and hardening.
- Vulnerability and patch management.
- Secure software development and change management.
- Security testing and finding remediation.
- Endpoint and server protection.
- Source code, library, and third-party component management.
- Data encryption in transit and at rest.
- Key and secrets management.
- Separation of development, testing, and production environments.
- Monitoring and anomaly detection.
- Access management for vendor and support personnel.

Verify relevance to the procured service. A test report for a different product or a staging environment does not necessarily prove production is similarly protected.

## 10. Assessing incident management and notification

The vendor must be able to detect, handle, investigate, and report incidents that may impact the organization.

Ask:

- What is the incident classification and handling process?
- Who is responsible for command and communications?
- Do on-call and escalation mechanisms meet service requirements?
- Under what circumstances and within what timeframe does the vendor notify customers?
- Does it provide updates, impact scope, and response actions?
- How are evidence and logs preserved?
- Does it support investigation, remediation, and recovery?
- How are subcontractor incidents escalated?
- Are exercises and post-incident lessons learned conducted?

Notification terms must be defined in the contract. Avoid using a single default timeframe across all relationships; timeframes must align with applicable obligations, criticality, and the parties' response capabilities.

## 11. Assessing continuity and resilience

A technically secure vendor that cannot sustain service during an incident can still create major business risk.

Evaluate:

- Vendor's BIA or business impact analysis.
- Business continuity and disaster recovery plans.
- Committed RTO, RPO, and service levels.
- Dependencies on regions, power, network, and subcontractors.
- Ability to maintain staffing and support during an incident.
- Exercise and recovery test results.
- Ability to restore data and configurations.
- Notification mechanisms when SLAs are missed.
- Plans for prolonged service outages.
- Ability to transition to an alternative vendor or fallback option.

Do not review only DR/BCP documents. Examine test results, scope, timing, identified issues, and corrective actions. An exercise that tests only communication trees does not prove systems can restore data within RTO.

## 12. Assessing data protection and privacy

When a third party processes personal or sensitive data, due diligence must address both security and how data is used.

Topics include:

- Roles and responsibilities of parties in data processing.
- Purpose, scope, and types of processed data.
- Basis and processing instructions per applicable requirements.
- Data storage and processing locations.
- Subcontractors and onward data transfers.
- Restrictions on access, use, and sharing.
- Retention periods and deletion methods.
- Support for data subject requests where applicable.
- Data breach handling and notification.
- Inspection rights and compliance evidence.

Verify that data processing terms clearly describe roles, purpose, security, support, subcontractors, transfers, retention, deletion, and audits.

Do not assume a security certification fully covers privacy obligations. Requirements regarding subject rights, processing purposes, retention, and data transfers may need separate assessment.

## 13. Assessing legal, contractual, and compliance posture

Due diligence must determine whether the vendor can satisfy obligations associated with the service. Legal scope depends on industry, legal entity, data type, location, and activities.

Topics to review with legal or compliance:

- Legal standing and signing authority.
- Licenses or operating conditions where applicable.
- Security and data protection obligations.
- Data localization and transfer requirements.
- Record retention and audit support obligations.
- Incident notification, investigation, and coordination rights.
- Subcontractor rules.
- Termination and service transition rights.
- Insurance or indemnification obligations if required.
- Conditions on data usage, intellectual property, and confidential information.

Do not conclude a vendor is "legally compliant" based solely on generic statements or certifications. Identify which specific obligations apply to the relationship and what evidence supports compliance.

## 14. Assessing subcontractors and the supply chain

A direct vendor may rely on multiple subcontractors for storage, data processing, technical support, monitoring, payments, or infrastructure operations. Risks may sit in deeper tiers hidden from the organization.

Determine:

- List of critical subcontractors.
- Services or data handled by each party.
- Geographic locations and access rights.
- How the direct vendor assesses and monitors subcontractors.
- Conditions to approve or object to subcontractor changes.
- Security obligations flowed down into subcontracts.
- Incident and change notification mechanisms.
- Ability to replace subcontractors.
- Shared dependencies across multiple vendors.

If a vendor cannot disclose full details for security reasons, the organization may request appropriate abstractions such as service type, region, data scope, assurance reports, or control attestations. Missing details must be logged as a due diligence limitation and evaluated under residual risk.

## 15. Assessing concentration risk and substitutability

Multiple services may depend on the same vendor or underlying platform. Using a large vendor does not automatically make risk low; nor does it mean all shared services must be avoided.

Evaluate:

- Proportion of critical processes dependent on the vendor.
- Concentration of data and administrative rights.
- Shared underlying platforms or subcontractors.
- Switching time and cost.
- Ability to export data in usable formats.
- Ability to sustain operations during service disruption.
- Independence of fallback options.
- Access rights and revocation capability during an incident.

Exit plans must be realistic. A termination clause is insufficient if the organization cannot migrate data, rebuild configurations, or onboard an alternative vendor within an acceptable timeframe.

## 16. Collecting evidence and verifying claims

Vendor assertions are a starting point for inquiry, not final proof for every conclusion.

Types of evidence that may be requested:

| Evidence type | Example | How to use |
|---|---|---|
| Policies and procedures | Security policy, access management, incident response | Understand control design and accountability |
| Certifications | Management system or service-scoped certifications | Verify certification scope and validity |
| Assurance reports | Independent control reports such as SOC 2 Type II where appropriate | Evaluate controls within report period and scope |
| Technical testing | Penetration test, vulnerability assessment reports | Review scope, methodology, findings, and remediation |
| Operational evidence | Logs, access review outputs, patch reports | Verify controls operate in practice |
| Resilience | DR test, restore test, BCP exercise results | Verify continuity and recovery capability |
| Contracts | DPA, SLA, security clauses, audit rights | Identify commitments and responsibilities |
| Supply chain info | Subcontractor list and service descriptions | Identify dependencies and extended scope |

When receiving a SOC report or certification, verify:

- Issuing body and authenticity.
- Covered services, legal entities, locations, and systems.
- Reporting period and issue date.
- Exceptions or findings.
- Complementary user entity controls the customer must implement itself.
- Whether subservice organizations are carved out or included.
- Material events after the end of the reporting period.

Do not treat a familiar report title as sufficient. Scope and exceptions determine relevance to the service under review.

## 17. Using security questionnaires

Questionnaires help gather information consistently but must be tailored to scope and risk level.

Questions should:

- Be clear, answerable, and scoped.
- Distinguish "having a policy" from "implemented and operating".
- Require evidence for high-impact answers.
- Allow explanation of exceptions and limitations.
- Identify when the information was confirmed.
- Record the person accountable for providing the answer.
- Include rules for handling "not applicable" or "unknown" answers.

Example:

| Unclear question | Better question |
|---|---|
| Do you have MFA? | Is MFA enforced for privileged accounts and remote access to the in-scope service? Provide scope and configuration or verification evidence |
| Do you have backups? | Which data is backed up, at what frequency, retention period, deletion access, and what were the latest restore test results? |
| Do you handle incidents? | How are classification, notification, evidence preservation, and customer update deadlines defined? |
| Do you manage subcontractors? | Which subcontractors process data or operate the service, and how are changes approved/notified? |

Do not evaluate vendors solely by summing self-reported scores. Verify high-impact responses and resolve contradictions between questionnaires and independent reports or technical evidence.

## 18. Interviews and deep-dive reviews

Interviews clarify how controls are executed and pinpoint areas needing deeper inspection. Participants should understand the processes and hold authority to explain them.

Interview topics may include:

- Access and privileged account management.
- Change, patch, and vulnerability management.
- Incident triage and handling.
- Backup, recovery, and continuity.
- Data management and privacy.
- Subcontractor management.
- Metric tracking and finding remediation.
- Exception management and risk acceptance.

Responses must be corroborated against documents, logs, test outputs, or observations. If a vendor claims all privileged accounts use MFA, request a scope report and check sample configurations rather than relying solely on verbal confirmation.

For critical services, the organization may require on-site assessments, demonstrations, controlled technical checks, or independent evaluations per contractual rights and security conditions.

## 19. Gap analysis and residual risk

After gathering information, compare actual state against organizational requirements and defined criteria.

A gap record should document:

- Requirement or control objective.
- Actual status and evidence.
- Affected scope.
- Cause or reason for non-fulfillment.
- Potential consequences.
- Risk level and criticality.
- Treatment action or engagement condition.
- Accountable owner and due date.
- Evidence required to close the gap.

Distinguish gaps resolvable before signing, gaps manageable during a transition period, and unacceptable gaps. If evidence is lacking, do not assume a control exists or operates effectively.

Residual risk must be evaluated after considering verified controls and enforceable binding conditions. Future remediation plans must not be counted as existing controls.

## 20. Developing remediation plans and pre-engagement conditions

Due diligence results must translate into trackable actions. Some conditions must be completed before signing or before the vendor accesses data.

Condition types:

- **Prerequisites:** must be completed prior to signing or implementation.
- **Pre-access conditions:** must be completed prior to provisioning accounts, connections, or data.
- **Post-implementation actions:** may occur during a transition period if interim controls and approvals exist.
- **Ongoing operational requirements:** must be maintained throughout the contract.
- **Stop conditions:** events requiring the organization to restrict or suspend the service.

Plans should specify:

- Gap and priority level.
- Action and target outcome.
- Owners on both vendor and organizational sides.
- Deadlines and interim milestones.
- Acceptance evidence.
- Interim controls.
- Residual risk during the interim period.
- Approval level and closure criteria.

Do not allow access to critical data or systems based solely on remediation promises without interim controls and an appropriate risk decision.

## 21. Embedding requirements into contracts

Due diligence findings must be converted into enforceable clauses. If a requirement lives only in a questionnaire or email, tracking and enforcement upon breach may be limited.

Clause groups commonly needed:

- Service scope and security responsibilities.
- Purpose, data types, and processing restrictions.
- Access rights, authentication, and account management.
- Encryption, storage, and data transfer requirements.
- Vulnerability, patch, and change management.
- Incident notification, coordination, and response support.
- Subcontractors and change conditions.
- SLAs, RTO, RPO, and service reporting.
- Assurance evidence and audit rights.
- Finding remediation and timelines.
- Data retention, return, and deletion.
- Transition, termination, and exit support.
- Liability, indemnification, and insurance where appropriate.
- Rights to suspend or terminate if risks go unaddressed.

Clauses must be reviewed by legal, procurement, information security, and business owners per authority. Do not apply generic contract templates without checking data types, criticality, and service model.

## 22. Selection decision and risk approval

Due diligence findings must be presented so decision-makers understand benefits, gaps, and residual risk.

Common decision options:

- Approve the vendor and proceed under agreed conditions.
- Conditional approval, with actions, deadlines, and interim controls.
- Request additional evidence or deeper due diligence.
- Defer decision until critical gaps are resolved.
- Reject the vendor if risk is unsuitable or obligations cannot be met.
- Select an alternative or modify service scope.

The decision record should specify:

- Business benefits and rationale.
- Tiering and risk assessment results.
- Critical findings.
- Evidence and due diligence limitations.
- Residual risk compared against risk appetite.
- Engagement conditions and treatment measures.
- Person accountable for tracking.
- Approving authority and basis of authority.
- Next review date and assessment triggers.

Approvers must hold authority commensurate with the risk level. Internal decisions must not be used to waive legal obligations or contractual prohibitions on exceptions.

## 23. Approving exceptions and unacceptable risks

Some gaps can be managed via compensating controls or time-bound residual risk acceptance. However, internal exceptions must be distinguished from mandatory obligations.

Examples of exceptions potentially considered under authority:

- A vendor has not completed a specific test report but holds alternative evidence and interim controls.
- A monitoring feature is not yet enabled during transition, with an alternative tracking mechanism in place.
- An internal requirement can be satisfied by another control achieving an equivalent objective.

Examples of issues that may be unacceptable:

- The vendor refuses mandatory incident notification obligations.
- Unable to determine where sensitive data is processed while the organization has control obligations.
- Inability to return or delete data upon termination within required scope.
- Uncontrollable or untraceable privileged access.
- Service cannot meet mandatory requirements and has no valid workaround.

Each exception requires rationale, scope, duration, owner, compensating controls, residual risk, approving authority, and closure criteria. Renewals must be based on reassessment, never automatic.

## 24. Due diligence lifecycle workflow

A practical workflow may comprise these steps:

1. Intake business need and define proposed service.
2. Identify legal entity, scope, data, systems, and access rights.
3. Tier third-party risk level.
4. Define security, privacy, legal, and continuity requirements.
5. Send questionnaire and request appropriate evidence.
6. Verify documents, certifications, reports, and claims.
7. Interview or conduct deep checks on critical items.
8. Assess subcontractor chain and shared dependencies.
9. Log gaps, assess likelihood/impact, and determine residual risk.
10. Establish engagement conditions and remediation plans.
11. Review contract and obtain approval per authority.
12. Verify conditions prior to signing, deployment, or access provisioning.
13. Hand over findings and commitments to the ongoing monitoring program.
14. Reassess upon changes, incidents, renewals, or termination.

~~~mermaid
flowchart TD
    A[Proposal to use third party] --> B[Define service and scope]
    B --> C[Tier risk]
    C --> D[Define requirements and criteria]
    D --> E[Collect responses and evidence]
    E --> F[Verify and evaluate controls]
    F --> G[Analyze gaps and residual risk]
    G --> H{Risk acceptable and obligations met?}
    H -->|Not yet| I[Additional evidence, conditions, or reject]
    I --> G
    H -->|Conditionally| J[Negotiate contract and remediation plan]
    H -->|Yes| J
    J --> K[Approve per authority]
    K --> L[Verify pre-deployment conditions]
    L --> M[Monitor and reassess]
~~~

The workflow needs clear gate checks before the vendor receives data or access. If due diligence is incomplete, status must explicitly show unverified portions and the authorized party deciding next steps.

## 25. Reassessment and trigger events

Due diligence does not end when the contract is signed. Risk levels can shift due to changes in service, data, personnel, subcontractors, architecture, or legal context.

Triggers for reassessment:

- Changes to scope or types of processed data.
- Expansion of access rights or new integrations.
- Changes in subcontractors or processing locations.
- Information security incidents or severe outages.
- Audit findings or overdue corrective actions.
- Changes in ownership, legal entity, or financial capability.
- Changes in architecture, platform, or support model.
- SLA or recovery test failures.
- Contract renewal or re-tendering.
- Changes in legal obligations or customer requirements.

Periodic review frequency should reflect risk tiering and applicable requirements. Critical vendors may require more frequent and event-driven reviews; low-risk vendors may use simpler processes.

Do not wait until the renewal date if an incident or change has significantly increased exposure.

## 26. Managing due diligence evidence and records

Due diligence records must enable future reviewers to understand what the organization evaluated, which sources it relied upon, and why it reached its decision.

Records may include:

- Service proposal and scope description.
- Risk tiering and rationale.
- Questionnaires and confirmed responses.
- Vendor policies, procedures, and evidence.
- Certifications and assurance reports.
- Interview, inspection, and analysis results.
- Subcontractor lists and data flow maps.
- Risk assessment, findings, and residual risk.
- Engagement conditions and treatment plans.
- Contract review minutes.
- Decisions and approvals.
- Evidence of completing pre-deployment conditions.
- Reassessment schedule and monitoring outcomes.

Each piece of evidence should record source, receipt date, scope, validity period, reviewer, and storage location. Access controls are needed because due diligence files may contain confidential vendor information.

## 27. Metrics for tracking due diligence quality

Metrics should reflect timeliness, verification quality, and governance outcomes.

| Metric | Meaning |
|---|---|
| Pre-signing vendor tiering rate | Evaluates adoption of risk-based methodology |
| Records with clear data and access scope | Evaluates scoping quality |
| Critical answers backed by verified evidence | Measures evidence-based rigor |
| High open findings prior to deployment | Tracks unaddressed pre-launch risk |
| On-time completion of pre-deployment conditions | Evaluates entry gate control |
| Critical vendors with valid assurance reports | Tracks independent evidence coverage |
| Vendors with updated subcontractor lists | Tracks supply chain visibility |
| On-time reassessment rate | Evaluates lifecycle governance |
| Unreported incidents or changes within SLA | Evaluates obligation effectiveness and monitoring |
| Verified remediation rate | Distinguishes completion from effectiveness |
| Average due diligence completion time | Tracks process efficiency; review alongside quality |

Each metric needs a definition, formula, data source, owner, frequency, and action threshold. Do not set targets to shorten turnaround times at the cost of skipping verification for critical vendors.

## 28. Roles and responsibilities

Due diligence requires cross-functional collaboration. Procurement alone cannot evaluate all technical, legal, and business aspects.

| Role | Responsibility |
|---|---|
| Business owner | State business need, criticality, and business consequences |
| Vendor owner | Manage relationship and track vendor commitments |
| Procurement | Organize selection, gather files, and coordinate commercial terms |
| Information security | Assess controls, architecture, access, and incident readiness |
| Privacy / data protection | Assess personal data, purpose, and processing flows |
| Legal / compliance | Review legal entity, obligations, contracts, and applicable rules |
| IT / architecture | Assess integrations, dependencies, configuration, and exit capability |
| Business continuity | Assess BCP, DR, RTO/RPO, and recovery capability |
| Risk management | Aggregate risks, track exceptions, and support decisions |
| Approver | Approve within delegated authority and risk appetite |
| Internal audit | Independently evaluate the governance program when in audit plan |

One individual must be accountable overall for the vendor relationship, and one individual accountable for each critical risk. A RACI matrix helps clarify who is responsible, accountable, consulted, and informed.

## 29. Practical example: due diligence for a SaaS vendor processing customer data

An organization wants to adopt a SaaS platform for customer relationship management. The vendor will store contact information, transaction history, and support content; some vendor support staff may access data when resolving incidents.

**Scope:** identify contracting legal entity, service, storage region, data flows, support staff access, API integrations, and subcontractors.

**Tiering:** the service is rated high because it processes customer data and supports sales and customer care processes.

**Due diligence areas:**

1. Verify scope of vendor certifications and assurance reports.
2. Check MFA, privileged rights, and support access provisioning/revocation procedures.
3. Review encryption, key management, logging, and data export capability.
4. Assess incident notification, investigation support, and evidence preservation.
5. Verify subcontractors and processing locations.
6. Review SLAs, DR tests, RTO/RPO, and recovery capability.
7. Review data processing, data deletion, and audit right clauses.
8. Check data migration and service termination capabilities.

**Illustrative finding:** the vendor has an appropriate assurance report for its core platform, but a support subcontractor is excluded from the report scope. The vendor must provide supplemental evidence or explain controls applied to that subcontractor.

**Engagement conditions:** update the subcontractor list, mandate change notification, confirm time-bound support access, provide data deletion evidence upon termination, and complete data export testing.

**Decision:** provide live data only after critical conditions are verified and residual risk is approved under proper authority. This is a methodological example, not a conclusion regarding any specific vendor.

## 30. Practical example: due diligence for an outsourced SOC operator

An organization plans to engage an external SOC for 24/7 alert monitoring. The vendor requires access to logs, the SIEM platform, and certain response tools.

Items to assess:

- Competent SOC staffing, shift rotations, and backups.
- Scope of collected logs and storage locations.
- Analyst and administrator access privileges.
- MFA, PAM, tenant isolation, and session management.
- Alert handling, investigation, and escalation workflows.
- Response times and incident support.
- Does isolating a device or locking an account require approval?
- Are logs and investigation data preserved, handed over, and deleted?
- Does the vendor use subcontractors or shared platforms?
- Can the organization transition to another SOC without losing data and detection rules?

A notable risk is overly broad response privileges held by the vendor. Actions can be scoped by severity, approvals required for high-impact actions, sessions logged, and post-action reviews performed.

The contract must define the responsibility matrix, notification channels, SLAs, access rights, evidence, data retention, and service exit procedures.

## 31. Common mistakes

- Sending only a questionnaire and accepting self-reported answers.
- Tiering vendors by contract value instead of exposure level.
- Failing to identify the exact legal entity and in-scope service.
- Failing to map data, access rights, and subcontractors.
- Treating certifications as proof covering every service and obligation.
- Failing to check reporting periods, exceptions, and customer-side controls in assurance reports.
- Failing to verify DR test or restore test results.
- Overlooking vendor support access and privileged accounts.
- Failing to translate findings into enforceable contract clauses.
- Granting data or access before critical conditions are fulfilled.
- Approving exceptions without expiration dates and owners.
- Failing to assess transition or data deletion feasibility upon termination.
- Failing to reassess upon changes or incidents.
- Closing actions on verbal commitments without verifying evidence.
- Omitting limitations and residual risk from decision records.

## 32. Due diligence self-review checklist

| Question | Required evidence or action |
|---|---|
| Are the service and legal entity accurately identified? | Vendor profile, contract, and service description |
| Are data scope and access rights clear? | Data flow, data types, user privileges, and APIs |
| Has the risk level been tiered? | Criteria, result, and confirming party |
| Are risk scenarios specific? | Cause, event, asset, and consequence |
| Have governance and access controls been assessed? | Policies, MFA, PAM, access reviews, and logs |
| Have app, infrastructure, and data protections been reviewed? | Technical reports, encryption, patching, and testing |
| Do incident and recovery capabilities meet requirements? | IR plan, notification, BCP/DR, RTO/RPO, and test results |
| Are subcontractors and shared dependencies identified? | List, function, location, and access rights |
| Is evidence within scope and period? | Certifications, assurance reports, exceptions, and verification |
| Have gaps and residual risk been assessed? | Risk assessment and treatment plan |
| Are engagement conditions embedded in the contract? | DPA, SLA, security clauses, and audit rights |
| Is approval within proper authority? | Decision record and risk acceptance |
| Are pre-deployment conditions complete? | Acceptance evidence and provisioning confirmation |
| Is there a monitoring and reassessment plan? | Schedule, metrics, triggers, and owner |
| Is there a service exit plan? | Data return, deletion, transition, and access revocation plan |

## 33. Learning outcome self-check

After completing this lesson, learners should be able to:

1. Explain the role of due diligence in third-party governance.
2. Distinguish due diligence from vendor selection, control assessment, ongoing monitoring, and audit.
3. Identify the legal entity, service, data, access rights, and subcontractor chain in scope.
4. Tier vendors by risk level and criticality.
5. Build risk scenarios covering security, privacy, continuity, and dependencies.
6. Assess governance, IAM, infrastructure, incident response, recovery, and data protection.
7. Verify questionnaires, certifications, assurance reports, and operational evidence.
8. Analyze gaps, residual risk, and engagement conditions.
9. Translate security requirements into contract clauses and treatment plans.
10. Establish approvals, reassessments, monitoring, and service exit plans.

Due diligence enables organizations to factor third-party risk into selection and engagement decisions right from the start. When scope is clearly defined, claims are verified with evidence, gaps become enforceable conditions, and residual risk is approved under proper authority, the organization can govern third-party relationships more transparently throughout the service lifecycle.
