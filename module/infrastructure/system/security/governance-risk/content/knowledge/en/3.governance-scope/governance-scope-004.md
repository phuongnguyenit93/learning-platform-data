# In-Scope Vendors

Vendors may participate directly in processing data, operating systems, maintaining services, or supporting critical organizational workflows. Therefore, information security governance and risk management scope must clearly identify which vendors are involved, which services they provide, which data and systems are affected, and each party's responsibilities.

In the **SECURITY_GOVERNANCE_RISK** module, identifying in-scope vendors helps the organization understand external dependencies that can impact security and operational objectives. The result of this work is a justified vendor inventory, clear assessment boundaries, and an oversight level commensurate with risk.

## 1. Why Must Vendors Be Included in Governance Scope?

Many critical activities are performed outside the organization: cloud hosting, data center operations, software delivery, payment processing, technical support, network transmission, backups, security monitoring, or HR data processing. An incident at a vendor can propagate to the organization even if internal systems are not directly attacked.

For example, an external HR management platform may store identity details, contracts, and payroll data. If a vendor administrator account is compromised, organizational data may be exposed. If the service goes down during payroll processing, internal workflows are also disrupted. Risk therefore spans data security, service availability, contractual obligations, and reputation simultaneously.

A vendor must be considered in scope when one or more of the following relationships exist:

- Accesses, receives, stores, transmits, or processes organizational or customer data.
- Holds access rights to organizational systems, networks, accounts, devices, or operating environments.
- Provides a service or technology component upon which a critical process depends.
- Can affect the confidentiality, integrity, or availability of assets and services.
- Performs an activity falling under the organization's responsibilities, legal obligations, or contractual commitments.
- Uses subcontractors or supporting services that may introduce additional dependency points or access paths.

Bringing vendors into scope does not mean every vendor must undergo the same level of assessment. The organization needs to screen all relevant relationships and then determine appropriate criticality and control depth.

## 2. Properly Understanding Vendor Boundaries

One vendor may provide multiple services carrying different risk levels. Conversely, one service may be delivered jointly by multiple providers or rely on a chain of subcontractors. Accordingly, scope should be defined by **service delivery relationship and dependency flow**, not solely by legal entity name.

Distinguish the following entities:

- **Vendor:** an external organization or individual supplying products, services, personnel, or capabilities to the organization.
- **Delivered service:** the activity or outcome the organization receives from the vendor, such as data hosting, operational support, or payment processing.
- **Related assets and data:** information, systems, devices, accounts, configurations, or records that the service uses or can impact.
- **Subcontractor (fourth party / sub-processor):** a party hired or used by the vendor to deliver part of the service.
- **Third-party dependency:** another service, platform, or infrastructure that the vendor relies on to deliver the service to the organization.

For example, an organization contracts with a company providing customer management software. The software may run on another provider's cloud platform, send emails via another messaging service, and use a technical support unit in another country. Assessment scope must identify at least the software vendor, cloud service, data flows, and known critical dependencies. The organization must also determine how much transparency the primary vendor can provide regarding supporting parties.

Boundaries should answer four questions:

1. Which service or product is the organization receiving?
2. Which assets can the vendor access or influence?
3. Which parties and components does the service depend on?
4. Which responsibilities are retained by the organization, and which are assigned to the vendor?

## 3. Criteria for Identifying In-Scope Vendors

The organization should establish screening criteria before compiling the list. Criteria must reflect objectives, data sensitivity, service criticality, and organizational obligations.

| Criterion | Screening Question | Indicators to Consider |
|---|---|---|
| Data access | Does the vendor receive or process organizational data? | Personal data, financial data, credentials, source code, or confidential data |
| System access | Does the vendor have accounts or connections into the organization's environment? | Privileged accounts, VPN, APIs, remote access, support privileges |
| Service criticality | If the service stops, which activities are impacted? | Core processes, customer service, payments, identity, or communications |
| Security impact | What consequences could a vendor incident cause? | Data exposure, data alteration, service outage, or operational disruption |
| Obligations and commitments | Does the service involve legal requirements, contracts, or customer commitments? | Processing data on behalf of the organization, mandatory record retention, outsourced services |
| Replaceability | Can the vendor be replaced within an acceptable timeframe? | Proprietary technology, long transition periods, lack of fallback options |
| Supply chain dependencies | Does the vendor use subcontractors or other platforms? | Cloud infrastructure, data centers, data processors, identity services |

A single criterion alone is not always enough to conclude. For instance, a vendor that does not directly store data yet holds server admin privileges can still create high risk. A vendor storing only public data while sustaining an essential service may still require tight availability management.

Initial screening rules may be applied:

- If the vendor has access to sensitive systems or data, place the relationship in the assessment register.
- If the service supports a critical process or is hard to replace, assess dependency level and disruption likelihood.
- If the vendor does not access data and does not materially affect systems or operations, record the screening result and rationale for applying a lower oversight level.
- If information is insufficient to conclude, record a status requiring verification and assign someone responsible for data collection.

These rules support consistent screening. The organization still needs to examine exceptions in specific context, particularly when mandatory obligations or high-impact risks apply.

## 4. Classifying Vendor Criticality Levels

After identifying relevant relationships, the organization classifies criticality levels to allocate assessment and monitoring resources. A simple model can use four tiers:

| Tier | Reference Characteristics | Appropriate Management Approach |
|---|---|---|
| Critical | Essential service; major impact on sensitive data, critical systems, or operational continuity; difficult to replace | In-depth due diligence, approval at authorized level, strict contractual terms, frequent monitoring, and exit plan |
| High | Significant access or processes important data; incident causes major impact but alternatives exist | Detailed security assessment, control verification, metric tracking, and periodic review |
| Medium | Limited access scope or indirect impact; replaceable within manageable cost and time | Structured screening, baseline control requirements, and cyclical review |
| Low | Does not process sensitive data, lacks system access, and minimal operational impact | Record details, check baseline conditions, and re-assess when scope changes |

Tier names and classification thresholds must be defined by the organization. Do not assume every cloud service is critical or every small vendor is low risk. Vendor company size is no substitute for assessing access rights, data, dependency levels, and consequences.

When classifying, evaluate concurrently:

- Sensitivity and volume of processed data.
- Scope of access rights and ability to execute changes.
- Importance of the service to operations.
- Maximum tolerable period of disruption.
- Replaceability, data portability, and service recovery capability.
- Data processing location and related requirements.
- Reliance on subcontractors or shared infrastructure.

If a vendor supports multiple services, classify each service first and then determine overall oversight based on the highest-risk relationship or aggregate impact. This prevents overlooking a critical service simply because the vendor also supplies routine services.

## 5. Building the In-Scope Vendor Inventory

The vendor inventory is the basis for knowing whom the organization depends on and who is accountable for managing each relationship. The inventory must be updated from multiple sources, since procurement often does not capture all technology services adopted directly by individual units.

Information sources may include:

- Procurement records, contracts, purchase orders, and partner lists.
- Inventories of applications, systems, infrastructure, and cloud services.
- Lists of external accounts, support accounts, and remote connections.
- Data processing records, data flow diagrams, and API integrations.
- Lists of outsourcing providers, consultants, maintenance vendors, and operational support teams.
- Business continuity management records, recovery plans, and service dependencies.
- Discussions with process owners, system owners, and legal department.

Minimum information recommended in the inventory:

| Information Field | Purpose |
|---|---|
| Vendor ID and name | Unique identification and avoiding duplicates |
| Service or product | Clarify what the organization receives |
| Consuming unit and relationship owner | Identify internal accountable person |
| Service or risk owner | Identify person assessing and tracking risk |
| Processed data | Identify data types, classification, and purpose |
| Access rights | Record systems, account types, scope, and access methods |
| Delivery or processing location | Understand operating, storage, and data processing locations |
| Key subcontractors | Record known dependencies |
| Criticality level | Determine due diligence and monitoring depth |
| Contract and term | Track clauses, renewals, termination, and reviews |
| Assessment status | Know whether the relationship is screened, assessed, approved, or missing info |
| Last review date | Track record currency |

The inventory should link to assessment records, contracts, risk acceptance decisions, and control evidence. View and edit permissions on the inventory must be controlled because it may contain sensitive information regarding systems, access rights, and service relationships.

## 6. Assessing Subcontractors and the Supply Chain

Risk can originate from a party with whom the organization has no direct contract. A primary vendor may use cloud infrastructure, support units, analytics services, data centers, or sub-processors. These are links in the supply chain that must be examined according to their level of influence.

The organization should require the primary vendor to disclose key subcontractors relevant to the service. Details of interest include:

- Subcontractor name or type and role in the service.
- Data, systems, or components that party can access.
- Service delivery and data processing locations where relevant.
- How the primary vendor vets, approves, and monitors subcontractors.
- Advance notification mechanism before changing key subcontractors.
- Incident handling responsibilities and investigation cooperation across the supply chain.

The organization does not always need to directly vet every subcontractor. Necessity depends on risk, information visibility, and influence. For critical subcontractors, the organization may request independent evidence, appropriate audit rights, or more detailed control information. For less critical dependencies, it may rely on commitments and oversight results from the primary vendor.

Concentration risk must also be identified. Multiple distinct services may rely on the same cloud platform, identity provider, or network carrier. When a shared dependency suffers an incident, multiple workflows may be disrupted simultaneously. Therefore, assessing individual contracts in isolation may fail to reflect enterprise-level risk.

## 7. Integrating Scope with the Vendor Lifecycle

Vendors must be managed from the moment a need arises until the relationship ends. Assessing only at contract signing may miss changes in access rights, expansion of data processing scope, or degradation in control quality during operations.

A reference lifecycle includes:

1. **Need proposal:** the consuming unit describes the service, objective, data, systems, and operational requirements.
2. **Scope screening:** determine whether the relationship involves information security, data, critical operations, or organizational obligations.
3. **Risk classification:** assess criticality and determine due diligence depth.
4. **Pre-selection due diligence:** examine capabilities, security controls, access rights, data handling, continuity, and subcontractor chain.
5. **Approval and contracting:** record risks, conditions, responsibilities, audit rights, and approval authority.
6. **Service onboarding:** verify configurations, integrations, accounts, data flows, and evidence before going live.
7. **Operational monitoring:** monitor incidents, changes, service metrics, control results, and corrective actions.
8. **Renewal or change:** re-assess upon material changes to service, data, technology, location, or subcontractors.
9. **Termination:** revoke rights, return or delete data, transition services, and retain relationship closure evidence.

The workflow can be represented as follows:

~~~mermaid
flowchart TD
    A[Need to use service] --> B[Screen vendor relationship]
    B --> C{Impacts data, systems, or operations?}
    C -->|Negligible| D[Record basis and baseline oversight]
    C -->|Yes| E[Classify criticality level]
    E --> F[Conduct risk-based due diligence]
    F --> G{Meets requirements and approved?}
    G -->|No| H[Add controls or select alternative]
    H --> F
    G -->|Yes| I[Contract and onboard]
    I --> J[Monitor, review, and manage changes]
    J --> K{Renew, change, or terminate?}
    K -->|Continue| J
    K -->|Change| F
    K -->|Terminate| L[Revoke access, handle data, and close record]
~~~

The workflow needs clear gates. For example, a service with access to sensitive data should not enter production before required security controls and access permissions are approved.

## 8. Due Diligence Content Aligned with Scope

Due diligence should focus on how the vendor protects the service the organization actually uses. A general questionnaire can serve as a baseline, supplemented with questions tailored to the service type.

| Topic | Content to Verify |
|---|---|
| Information security governance | Policies, accountability, risk management, and oversight mechanisms |
| Access management | Authentication, authorization, privileged accounts, support access, and revocation |
| Data protection | Classification, encryption, storage, transmission, backups, retention, and deletion |
| Secure operations | Configuration, vulnerability, and patch management, logging, and monitoring |
| Incident response | Notification, investigation coordination, evidence preservation, and remediation |
| Business continuity | Backups, redundancy, recovery, testing, and recovery time objectives |
| Personnel | Appropriate background screening, confidentiality commitments, and training |
| Subcontractors | Approval, controls, change notification, and supply chain monitoring |
| Compliance and assurance | Control evidence, independent audit reports, and finding remediation |
| Service termination | Data return, data deletion, account revocation, and transition support |

Evidence may include control descriptions, independent assessment results, certifications matching the service scope, test reports, policies, procedures, exercise results, and contractual clauses. Scope, time period, exceptions, and covered services must be verified in every piece of evidence. A corporate certification does not automatically prove every service offered by that company falls under the certified scope.

If evidence is incomplete, document the gap, impact severity, compensating measures, and remediation deadline. A vendor's self-assessment questionnaire should not be treated as the sole independent evidence for a critical service.

## 9. Embedding Governance Requirements into Contracts

Contracts and information security addenda turn governance requirements into enforceable and verifiable obligations for both parties. Specific content depends on service type, data, and legal requirements, but typically requires considering:

- Service description, scope, locations, and key assumptions.
- Roles, responsibilities, and points of contact for both parties.
- Data processing purpose, data types, access rights, and protection requirements.
- Authentication, authorization, encryption, backup, and logging requirements where appropriate.
- Timelines and methods for incident notification; responsibilities for investigation coordination and remediation.
- Availability commitments, recovery support, and service levels.
- Rights to receive reports, audit, or request appropriate evidence.
- Conditions for using, changing, and monitoring subcontractors.
- Notification obligations upon material changes to service, location, or controls.
- Rules for data retention, return, deletion, and permission revocation upon termination.
- Handling of breaches, unresolved findings, and liability disputes.

Clauses must fit operational reality and have an owner responsible for tracking them. A clause requiring incident notification within a specific timeframe only works when both parties know the intake contact, notification channel, and after-hours coordination procedure.

Legal, procurement, information security, service owners, and data-processing units should review jointly. Business owners confirm the service meets needs; information security defines control requirements; legal reviews obligations and wording; procurement manages selection and contracting workflows.

## 10. Allocating Responsibilities Between the Organization and Vendor

Outsourcing an activity does not eliminate the organization's accountability for the objectives, data, and obligations it must uphold. A contract may assign the vendor to operate a measure, yet the organization still must determine who monitors and who decides when risk exceeds limits.

| Internal Role | Vendor Responsibilities |
|---|---|
| Service owner | Define operational requirements, criticality, and accept service impact |
| Risk owner | Track relationship risk, propose treatment, and escalate acceptance decisions within authority |
| Information security | Establish criteria, guide due diligence, evaluate evidence, and track findings |
| Procurement or vendor management | Maintain inventory, coordinate selection, contracts, renewals, and performance reviews |
| Legal or privacy | Advise on obligations, clauses, data processing, and notification requirements |
| Information technology | Manage integrations, accounts, connections, configurations, and access revocation |
| Internal audit | Independently evaluate the design and effectiveness of the vendor management process |

The vendor is responsible for fulfilling committed obligations, notifying of incidents, supplying evidence, and cooperating on remediation under the contract. The organization needs an internal point of contact responsible for consolidating information and ensuring issues reach the appropriate decision level.

A RACI matrix can clarify who executes (R), who is ultimately accountable (A), who is consulted (C), and who needs to be informed (I). Each activity should have one clear A role to prevent multiple units from assuming another unit is taking responsibility.

## 11. Vendor Monitoring and Scope-Changing Events

Once a service is operational, the organization must monitor both control effectiveness and changes in the relationship. Monitoring frequency should match service criticality, obligations, and rate of change.

Useful metrics include:

- Percentage of in-scope vendors classified and assigned an owner.
- Percentage of critical vendors with a valid assessment.
- Number of overdue information security findings by severity.
- Number of vendor-related incidents or disruptions.
- Percentage of external access permissions reviewed on schedule.
- Percentage of critical vendors with appropriate recovery or exercise evidence.
- Number of unassessed key subcontractor changes.
- Percentage of terminated relationships with unconfirmed access revocation or data disposition.

Each metric needs a data source, calculation method, owner, frequency, alert threshold, and follow-up action. Counting assessed vendors is insufficient to prove program effectiveness if critical findings remain open or inventory data is outdated.

The following events should trigger a scope review or re-assessment:

- Vendor changes access rights, platform, processing location, or data types.
- Service is expanded to new workflows or user groups.
- Vendor adds or changes key subcontractors.
- Security incident, prolonged outage, or breach of obligations occurs.
- Changes in laws, contracts, operational objectives, or data sensitivity.
- Monitoring results show control degradation or findings not remediated on time.
- Organization shifts strategy, consolidates systems, or increases reliance on the vendor.

When an event occurs, determine whether the relationship remains within current scope, whether classification needs adjustment, and who holds authority to approve the next course of action.

## 12. Terminating Relationships and Managing Transition Risk

Contract termination does not mean all risks have ended. Data may persist in backups, support accounts may remain active, or a replacement system may not yet be ready to take over the service.

A termination plan must include:

1. Confirming termination date and the owner responsible for coordination.
2. Revoking accounts, keys, certificates, tokens, VPN connections, APIs, and physical access.
3. Transferring data, configurations, documentation, and necessary knowledge as agreed.
4. Requesting data return or deletion per agreed obligations; defining backup handling and retention periods.
5. Confirming subcontractors have also ceased access or processing of related data.
6. Verifying the replacement service, recovery capability, and remaining dependencies.
7. Retaining evidence of access revocation, handover, data deletion, and contract closure.
8. Updating the vendor inventory, risk records, and dependency diagrams.

If data cannot be deleted immediately due to retention mandates or identified technical limits, document which data remains, where it is stored, duration, access rights, and interim protection measures during transition. This decision must have justification and an accountable owner.

## 13. Practical Example: Bringing a SaaS Payroll Service into Scope

An organization engages a SaaS platform for payroll calculation and HR record management. The provider stores identity details, bank accounts, salary levels, and contract data. The HR department uses the platform monthly; the vendor's support team can access the environment when troubleshooting incidents.

**Step 1 — Screening:** The service processes sensitive data and supports a critical process. The vendor holds technical access. This relationship clearly falls within assessment scope.

**Step 2 — Defining boundaries:** Record the SaaS platform, data flows from the HR system, internal user permissions, vendor support access, and known supporting services.

**Step 3 — Classification:** Assess data sensitivity, impact of data exposure or payroll disruption, replaceability, and time required to migrate to another platform. Classification results must follow criteria established by the organization.

**Step 4 — Due diligence:** Verify privileged access management, encryption, logging, backups, recovery, incident handling, subcontractors, data processing locations, and control evidence. Examine the scope of assurance reports supplied by the vendor.

**Step 5 — Contracting and approval:** Agree on data processing purpose, protection obligations, incident notification timelines, audit rights, subcontractor change notification, recovery support, and data return or deletion methods. The risk owner submits for approval per delegated authority.

**Step 6 — Operation and monitoring:** Conduct periodic access reviews, monitor incidents, assess service changes, and test data export capability for transition readiness. If the vendor changes hosting platforms or data sub-processors, trigger a re-assessment.

**Step 7 — Termination:** When switching to another provider, revoke support accounts, export and reconcile data, confirm data deletion as agreed, and retain relationship closure evidence.

This example shows that vendor scope encompasses the service, data, access rights, dependencies, and governance accountability across the entire lifecycle.

## 14. Common Mistakes

- Using only procurement's contract list, overlooking cloud services or tools signed up for independently by teams.
- Assessing by company name without identifying specific services and processed data.
- Treating every vendor as carrying identical risk and sending the same questionnaire to all.
- Overlooking support accounts, privileged access, and technical vendor connections.
- Failing to ask about subcontractors or shared infrastructure dependencies.
- Accepting certifications or control reports without checking covered scope and time period.
- Signing contracts before clarifying incident notification responsibilities, audit rights, and termination data handling.
- Failing to update the inventory when services change or contracts terminate.
- Assuming outsourcing means the organization has transferred all risk accountability to the vendor.

## 15. Learning Outcomes Self-Check

After completing this lesson, learners should be able to:

1. Explain why vendors and subcontractor chains can affect an organization's information security objectives.
2. Distinguish between vendor, delivered service, related assets, and third-party dependencies.
3. Build screening criteria based on data, access rights, criticality, obligations, and replaceability.
4. Classify vendors by criticality level and explain the basis for each tier.
5. Compile a vendor inventory containing services, owners, data, access rights, dependencies, and assessment status.
6. Identify due diligence content, contractual clauses, and evidence aligned with scope.
7. Allocate responsibilities between the organization and vendor throughout the service lifecycle.
8. Identify scope-changing events and plan a controlled relationship termination.

A sound vendor profile helps an organization know which services it depends on, where risks may arise, who is accountable, and what evidence is needed for oversight. When that information is kept up to date throughout the lifecycle, leadership has the basis to decide acceptable risk levels, supplemental controls, and resource priorities.
