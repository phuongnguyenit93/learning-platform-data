# Jurisdictional Scope

An organization may be headquartered in one country, serve customers across multiple countries, engage cloud providers in another region, and process data of individuals located in many places. Consequently, information security governance scope cannot be determined solely by headquarters address or server location. The organization must understand which jurisdictions may regulate its legal entities, operations, data, personnel, services, and contractual relationships; from there, it can identify obligations to satisfy, accountable parties, and evidence to retain.

In the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, risk appetite definition, impact assessment, and response selection through residual risk monitoring. Determining jurisdictional scope is a foundational step to identify compliance obligations and compliance risks with sound justification. This scope affects asset classification, control design, vendor selection, data transfers, incident handling, and exception approvals.

## Learning Objectives

After this lesson, learners can:

- Explain why an organization may be subject to multiple jurisdictions simultaneously.
- Distinguish jurisdictions applicable to legal entities, operations, data, infrastructure, personnel, and contracts.
- Identify factors to examine when assessing whether a legal obligation applies.
- Build a jurisdiction map and an obligations matrix linked to assets, processes, and owners.
- Identify risks arising from differences, overlaps, or conflicts between legal requirements.
- Establish a process to track changes and retain evidence of scope determination decisions.

## 1. Jurisdiction and Governance Scope

A **jurisdiction** is the domain within which a state authority or legal system holds competence to establish, interpret, or enforce rules over an entity, activity, or event. A jurisdiction may be a country, territory, state, province, or administrative unit with designated authority. In certain sectors, industry regulators also hold oversight authority over organizations or activities within their regulatory remit.

**Jurisdictional governance scope** is the set of relevant jurisdictions and obligations an organization must consider when setting information security direction, policies, accountability, controls, and oversight mechanisms. This scope answers the following questions:

1. Which legal entity or unit of the organization is performing the activity?
2. Which activities, products, services, and customer groups are involved?
3. Where is data collected, accessed, stored, processed, and transferred from and to?
4. In which locations do personnel, partners, and vendors participate in operations?
5. Which regulators may supervise, require reporting, or conduct inspections?
6. Which obligations arise from laws, regulations, licenses, contracts, or other commitments?

Scope must be determined by actual operations and relevant legal nexus factors. An organization should not assume that only the laws where its legal entity was incorporated apply. Likewise, the mere fact that a website is accessible from another country does not by itself suffice to conclude that every rule of that country applies. Specific nexus factors and conditions in the relevant instruments must be analyzed.

### Distinguishing Commonly Confused Concepts

| Concept | Meaning | Example Governance Question |
|---|---|---|
| Jurisdiction | Where a legal system or competent authority relates to an entity or activity | Which authority has competence to supervise this activity? |
| Governing law of contract | The legal system chosen by the parties or determined by conflict-of-laws rules to govern a contract | Which law does the service contract specify to govern interpretation and performance of obligations between the parties? |
| Data location (data residency / storage) | Physical location or infrastructure region where data is stored | In which region do primary and backup copies reside? |
| Data processing location | Location or environment where data is accessed or acted upon | Can support staff in another country view the data? |
| Data residency or localization requirement | Requirement mandating certain data be stored or processed within a specific geographic boundary | Which data types must meet location requirements for storage or processing? |
| Cross-border data transfer | Moving data or permitting data access from another jurisdiction, depending on definitions in applicable rules | Does remote support or overseas backup constitute a data transfer requiring specific conditions? |

These concepts are related but not identical. Choice-of-law clauses in a contract between two businesses generally do not automatically override mandatory regulatory obligations governing activities, data, or entities within a regulator's remit. Nor is server location the sole factor determining applicable law.

## 2. Factors Giving Rise to Nexus with a Jurisdiction

When mapping jurisdictions, the organization must examine multiple factors. Not every factor carries the same weight across every domain; applicability conditions must be cross-checked against specific regulations and legal counsel where needed.

### Legal Entities and Organizational Presence

Place of incorporation, registration, headquarters, branches, offices, personnel, or business establishments can create obligations for a legal entity. A corporate group with multiple subsidiaries must identify which legal entity signs contracts, employs staff, owns systems, determines data processing purposes, and delivers services.

Do not treat the entire corporate group as a single entity in every situation. Affiliates may carry distinct legal statuses, obligations, licenses, and liabilities. Sharing systems or internal policies does not automatically merge the obligations of separate legal entities.

### Customers, Users, and Target Markets

Where customers or users reside, where services are delivered, which markets the organization actively targets, and the type of activity performed can all be relevant factors. For example, an online service may serve users across many countries without having offices in all of those locations.

The organization must distinguish incidental accessibility from a country from actively offering services, marketing, contracting, or conducting operations in that market. Making this distinction avoids both errors: missing applicable obligations and expanding scope without justification.

### Data Subjects and Data Types

Personal data, financial data, health data, children's data, trade secrets, classified government information, and data supporting sector-regulated activities may face different requirements. Some regulations determine scope based on an individual's residence, relationship with the organization, processing purpose, or nature of the data.

The organization must know which category the data belongs to, who the data subjects are, who determines processing purposes and means, who processes on behalf of another, which systems the data traverses, and which parties it is shared with. Simply writing "customer data" in an asset inventory is rarely sufficient to assess obligations.

### Access, Storage, and Processing Locations

Data may be stored in one region yet accessed from another. Vendors may operate data centers, failover systems, support services, monitoring tools, or subcontractors across multiple countries. Therefore, data flow diagrams must be created to identify both primary paths and secondary paths.

Activities such as remote technical support, log analysis, backups, disaster recovery, testing, fraud prevention, and external AI service usage can cause data to be accessed or processed in another location. Evaluate according to the definitions and conditions of relevant rules rather than relying solely on a vendor's "in-country storage" label.

### Vendors and Supply Chain

Cloud providers, data centers, payment processors, HR platforms, customer support, data analytics, and cybersecurity vendors can introduce new jurisdictional connections. Contracts must clarify service delivery locations, subcontractors, access rights, security obligations, incident notification, cooperation with competent authority requests, data retention, and deletion.

The organization must still assess its own accountability when outsourcing. Assigning a task to a vendor does not inherently extinguish the organization's obligations toward customers, users, regulators, or partners.

### Sector-Specific and Activity-Based Obligations

Sectors such as finance, healthcare, telecommunications, energy, education, critical infrastructure, and public services may carry sector-specific requirements on security, retention, reporting, inspection, licensing, or business continuity. The same technology may face different requirements depending on which service the organization uses it to deliver and in what capacity.

## 3. Classifying Sources of Requirements to Bring into Scope

Not all requirements share the same origin or mandatory force. When building an obligations register, record the source clearly so decision-makers understand the basis, interpretive authority, and consequences of non-fulfillment.

| Requirement Source | Characteristics | Examples Requiring Governance |
|---|---|---|
| Laws and statutory instruments | Mandatory obligations when the entity or activity falls within applicability scope | Data protection, cybersecurity, record retention, incident notification, or consumer protection. |
| Regulations and regulatory mandates | Detailed requirements, guidelines, decisions, or conditions issued by competent authorities | Periodic reporting, inspections, remediation orders, or licensing conditions. |
| Licenses and operating conditions | Conditions tied to the right to deliver a particular service or activity | Requirements on access control, record keeping, or business continuity plans. |
| Contracts and agreements | Obligations between parties, which may be stricter than statutory minimums | Incident notification deadlines, data processing locations, audit rights, or service standards. |
| Voluntary standards and frameworks | Adopted for governance, demonstrating capability, or meeting customer expectations; sometimes become mandatory via contracts or regulatory reference | Information security management systems, security controls, or independent assessment requirements. |
| Internal policies and public commitments | Rules set by the organization or declared to employees, customers, and partners | Data retention limits, access provisioning workflows, privacy commitments, or codes of conduct. |

A voluntary standard can become a contractual obligation when the organization commits to applying it. An internal policy can also create expectations and legal or reputational risk if the organization publishes it and fails to execute it. Accordingly, capture both external obligations and self-imposed commitments while clearly distinguishing source and enforcement mechanism.

## 4. Methodology for Determining Jurisdictional Scope

Organizations can use the following process to determine scope consistently and auditably.

### Step 1: Identify In-Scope Units and Activities

List relevant legal entities, branches, business units, products, services, processes, and markets. Specify which unit owns each activity, signs contracts, controls data, and makes decisions. For each activity, describe its purpose, target audience, and the organization's role.

### Step 2: Map Data and Assets

Identify data types, systems, devices, accounts, personnel, locations, vendors, and subcontractors. Record where data is collected, accessed, stored, backed up, processed, shared, and deleted. Diagrams must illustrate data flows across legal entities and across borders, including remote support access.

### Step 3: Identify Legal Nexus Factors

For each potentially relevant jurisdiction, record bases such as place of incorporation, business presence, target markets, location of customers or data subjects, activity type, processing locations, licenses, contracts, and regulated sectors. Do not conclude applicability based on a single factor if the regulation requires multiple conditions.

### Step 4: Determine Obligations and Applicability Conditions

Coordinate with legal counsel or appropriate specialists to look up effective instruments, covered entities, activities, data, exceptions, effective dates, and transition requirements. Record specific provisions or reference sources, interpretation, certainty level, confirming owner, and review date. Where information is insufficient, flag it as an open issue requiring clarification rather than assuming compliance or non-applicability.

### Step 5: Translate Obligations into Control Requirements

Each obligation must be translated into actionable and verifiable operational requirements. For example, a requirement to restrict data access must link to authorization, authentication, access reviews, and logging; an incident management requirement must link to detection, classification, escalation, notification deadlines, and handling records. Identify affected systems, processes, and vendors.

### Step 6: Assess Gaps and Risks

Compare requirements against existing controls. Identify gaps, root causes, impacts, likelihood, potentially breached obligations, and remediation timelines. Prioritize by severity, data scope, potential operational impact, and organizational consequences.

### Step 7: Approve Scope and Treatment Plan

Business owners, legal, information security, privacy, IT, and authorized leadership review relevant conclusions. Record assumptions, applicability or non-applicability decisions, exceptions, approvers, actions, deadlines, and conditions for re-evaluation.

### Step 8: Maintain and Update

Monitor changes in laws, guidelines, regulatory decisions, contracts, markets, products, vendors, data flows, and legal entity structures. When changes occur, re-assess obligations, risks, controls, and approved scope.

## 5. Jurisdiction and Obligations Matrix

A useful matrix connects jurisdictions to real activities, obligations, controls, and evidence. The template below illustrates structure; jurisdiction names and requirements must be replaced by the organization's analysis results.

| Jurisdiction / Source | Nexus Factor | Related Activity or Data | Obligations to Verify | Controls and Evidence |
|---|---|---|---|---|
| Country of incorporation | Legal entity registered and managed here | System governance, HR, contracts, and corporate records | Relevant security, record retention, reporting, and sector obligations | Approved policies, system inventory, training records, logs, and reports. |
| Country where service is delivered | Organization actively approaches market or operates here | User accounts, transactions, support, and marketing | Service delivery conditions, user protection, data, and sector obligations | Applicability assessment, terms of service, request-handling workflows, and control records. |
| Country of data subjects | Data of individuals within protected scope | Collection, analytics, sharing, and deletion of personal data | Lawful basis, transparency, subject rights, security, and transfer conditions if applicable | Data map, privacy notices, processing records, access controls, and request logs. |
| Country hosting infrastructure or vendor | Servers, support staff, or subcontractors operate here | Hosting, backups, monitoring, and technical support | Obligations relating to infrastructure, access, data disclosure requests, and contracts | Location list, vendor due diligence, contract clauses, access logs, and tests. |
| Jurisdiction with sector rules | Organization or service falls within licensed or supervised category | Payment, healthcare, telecom, or essential service operations | Sector-specific security, continuity, reporting, and audit requirements | Obligations matrix, sector controls, inspection minutes, and compliance reports. |

For each row, the organization should add at minimum: obligation owner, specific legal source, applicability condition, effective date or review cycle, compliance status, risk level, remediation action, and evidence storage location. The matrix does not replace original legal texts; it is a governance tool helping track how obligations are operationalized.

## 6. Overlaps and Conflicts Between Requirements

A single activity may be governed simultaneously by multiple requirement sets. Sometimes requirements are compatible and can be satisfied by a single common control. Other times they differ in definitions, deadlines, storage locations, access rights, retention periods, or disclosure obligations.

### Overlaps

Overlaps occur when multiple requirement sources regulate the same activity or outcome. For instance, statute, customer contracts, and internal policy may all set data protection requirements. The organization can build a unified control if that control fully satisfies each requirement and can demonstrate it.

Do not assume that meeting one standard or certification automatically satisfies all laws and contracts. Map each obligation to specific controls, capture supplemental requirements, and determine how to demonstrate compliance.

### Conflicts or Divergences

Conflicts can arise when one requirement restricts transferring data outside a territory while another demands producing information to a competent authority; when retention periods differ; or when one party demands data deletion while another holds a record-keeping obligation. These situations require analysis grounded in specific regulations and facts.

When divergences are detected, the organization should:

1. Identify the exact regulations, contracts, and entities involved.
2. Check the scope, conditions, exceptions, order of precedence, and effective timing of each requirement.
3. Identify affected data, systems, legal entities, and activities.
4. Evaluate technical and organizational options such as data partitioning, access restriction, encryption, key separation, data minimization, workflow adjustments, or contract amendments.
5. Obtain competent legal counsel before making decisions that could impact mandatory obligations.
6. Document the decision, rationale, approver, residual risk, and monitoring plan.

Do not pick the most convenient requirement on one's own or assume contractual terms can override mandatory regulation. When unresolved, record it as an open risk or legal issue, apply appropriate interim mitigating measures, and report to the right authority level.

## 7. Translating Jurisdictional Scope into Information Security Controls

Once obligations are determined, translate them into concrete processes and controls. Common control groups include:

- **Data governance:** data classification, owner assignment, processing purpose, retention limits, sharing rules, deletion, and destruction.
- **Identity and access management:** role-based provisioning, least privilege, strong authentication, periodic access reviews, and third-party access control.
- **Encryption and key management:** protecting data at rest and in transit, key lifecycle management, separation of duties, and decryption access control.
- **Vendor management:** pre-engagement due diligence, identifying processing locations and subcontractors, security clauses, audit rights, incident notification, and service termination.
- **Incident management:** classifying incidents by involved data and regions, identifying decision-makers, escalation channels, notification obligations, deadlines, and evidence.
- **Change management:** assessing legal impact before entering markets, transferring data, changing vendors, altering architecture, or repurposing data.
- **Record keeping and traceability:** retaining decisions, logs, processing records, control evidence, and correspondence with regulators for appropriate periods.

One control can support multiple obligations, yet verify whether it fully meets scope, rigor, frequency, and evidence requirements of each obligation. For example, a logging system supports investigation and traceability, yet log retention periods, access rights, and storage locations still must be evaluated against specific requirements.

## 8. Practical Scenario: Multi-Country SaaS Data Processing Service

An enterprise provides customer management software. The primary legal entity is incorporated in Country A. The service is marketed to customers in Countries B and C. Primary cloud infrastructure resides in Country D; backup copies reside in Country E. The vendor's support team has staff in Country F who can access logs and account details when handling support tickets. Enterprise customers upload data of their own employees and customers.

### Identifying Scope

One cannot conclude only Countries A and D are relevant. Map the factors:

- Which legal entity signs contracts, collects fees, and determines processing purposes and means?
- Is the service actively offered to customers in B and C; which activities are conducted there?
- Whose personal data is uploaded, what data types are involved, and what role does the organization play regarding that data?
- Where do primary data, backup copies, logs, and support exports reside?
- Which data types can staff in F access, under what conditions, and is access logged?
- Which other subcontractors does the vendor use, and do any parties have rights to use data for their own purposes?
- What additional requirements do customer contracts impose regarding data location, incident notification, data deletion, or audit rights?

### Identifying Obligations and Gaps

Legal and privacy teams must determine which regulations apply to each legal entity, activity, and data group; verify processing and data transfer conditions; and review contractual obligations. Information security maps confirmed obligations to controls and evidence.

For example, if support access from F is determined to be a data transfer or data access subject to legal conditions, the organization must establish a valid mechanism, scope of accessible data, protection measures, and supporting records. If contracts require customer data to be processed only in a specific region, verify whether backups, logs, support tools, and subcontractors also comply with that condition.

### Governance Decisions

The organization may consider partitioning environments by customer or region, minimizing data in support tools, masking or pseudonymizing data during ticket handling, granting approved temporary access, controlling access sessions, encrypting, and separating key management. Adjustments to backup locations, service configurations, contracts, or support models may be needed.

Each option must be evaluated on compliance, security, cost, complexity, and operational impact. If requirements remain unverified, an authorized authority must record assumptions and risks, assign an owner, set a deadline, and decide whether operations must be restricted while awaiting conclusions.

### Evidence to Retain

- List of assessed legal entities, branches, products, services, and markets.
- Data maps, access flows, storage, processing, backup locations, and subcontractors.
- Obligations register with reference sources, applicability conditions, effective dates, and confirming owners.
- Matrix mapping obligations to policies, controls, systems, and owners.
- Vendor due diligence records, contracts, data processing addenda, and subcontractor assessments.
- Approval records for cross-border data transfers or access where required.
- Access logs, access review results, encryption configurations, and test results.
- Conflict resolution minutes, exception decisions, remediation plans, and leadership reports.

Evidence must reflect actual operations and be traceable to specific obligations. An outdated architecture diagram or a generic vendor statement is insufficient to prove all current data flows fall within assessed scope.

## 9. Governance Responsibilities and Review Mechanisms

Determining jurisdictional scope requires cross-functional coordination. Responsibilities may be allocated as follows:

| Role | Responsibilities |
|---|---|
| Senior leadership or governing body | Approve governance principles, material risk tolerance, and resources to meet obligations. |
| Legal | Identify, interpret, and confirm legal obligations; advise on conflicts of laws and communicate with competent authorities. |
| Business or product owner | Provide operational, market, customer, and impact details; ensure workflows meet identified requirements. |
| Privacy or data governance function | Map data, determine processing roles, purposes, data subject rights, and data transfer conditions. |
| Information security and risk governance | Translate obligations into control requirements; assess risk; track gaps and report. |
| IT and operations | Implement configurations, partitioning, access controls, encryption, logging, backups, and technical measures. |
| Procurement and vendor management | Gather location details, subcontractors, service clauses, and evidence from vendors. |
| Internal audit or assurance function | Independently evaluate map completeness, control execution, and ability to demonstrate compliance. |

Specific allocation depends on organizational size and model. Designate a point of contact responsible for maintaining the obligations register and an authority empowered to approve scope conclusions. Legal interpretation requires qualified expertise; technical teams should not draw legal conclusions solely from server locations or network configurations.

### Events Triggering Reviews

Scope should be re-examined when:

- Incorporating, merging, or dissolving legal entities, or opening offices in a new region.
- Launching products, delivering services, or entering new markets.
- Collecting new data types or changing processing purposes.
- Moving infrastructure, backups, logs, or support services to another region.
- Changing vendors, adding subcontractors, or modifying contract terms.
- New laws, regulatory amendments, guidelines, or regulatory decisions emerge.
- Incidents, complaints, data production requests, or audit findings indicate prior assumptions no longer hold.

Beyond these events, the organization should set a periodic review cycle based on risk level and rate of operational change. Areas with fast-changing regulations or sensitive data processing may require more frequent reviews.

## 10. Common Mistakes

**Considering only headquarters location.** This approach misses customers, markets, data, vendors, and activities in other regions. Start from a map of legal entities, activities, and data flows.

**Equating server location with applicable jurisdiction.** Servers are an important factor but do not determine the entire scope. Examine who processes data, who can access it, where data subjects are located, and which activities are conducted.

**Assuming choice-of-law clauses resolve all obligations.** Contractual clauses govern relations between parties within certain bounds; they do not automatically exclude mandatory rules or regulatory authority.

**Overlooking remote access and secondary copies.** Data may be accessed through support tools, stored in logs, backups, test environments, or subcontractor systems. A map showing only primary servers will not reflect full processing activities.

**Lumping all corporate group entities together.** Subsidiaries may have distinct roles and obligations. Identify the entity signing contracts, controlling data, delivering services, and bearing accountability for each activity.

**Treating standards or certifications as comprehensive compliance proof.** Certifications carry specific scopes, periods, and criteria. Map each legal and contractual obligation to controls, and record gaps outside the certification scope.

**Failing to update when operations change.** A conclusion accurate at assessment time may no longer fit when expanding markets, changing vendors, or altering data flows. Link scope reviews to the change management process.

## 11. Self-Check Questions

1. Why is server location insufficient to determine all jurisdictions relevant to an online service?
2. List at least four nexus factors that may require bringing a jurisdiction into assessment.
3. Distinguish governing law of a contract from mandatory regulations that may govern an organization's operations.
4. Why must remote data access by support staff be included in a data map?
5. When two requirements on data retention and deletion differ, what steps must an organization take before deciding?
6. List three events that can trigger a review of jurisdictional scope.

## Conclusion

Jurisdictional governance scope is determined from real connections linking legal entities, activities, markets, data, personnel, infrastructure, vendors, and contracts to relevant legal systems. Organizations must map these connections, verify applicability conditions for each obligation, translate obligations into owned controls with evidence, and update when operations or regulations change. When overlaps or conflicts arise, decisions must rest on sound legal analysis, receive proper approval, and link to residual risk. This approach keeps governance aligned with the organization's true operating environment and supports defensible information security decisions.
