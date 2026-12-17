# Compliance obligation

An organization may deploy many security measures, yet still face governance risks if it does not know precisely which requirements it must comply with. A contract may require incident notification within a certain timeframe; a regulation may establish data protection obligations; a license may require maintaining security conditions; an internal policy may stipulate how access is provisioned or how evidence is retained. If these requirements are not identified, interpreted, and assigned responsibilities, the organization may miss obligations, apply the wrong scope, or fail to prove execution.

A **compliance obligation** is a requirement that an organization must meet arising from laws, regulations, competent authorities, contracts, commitments, or effective internal rules applicable to the organization. An obligation must be defined in a specific context: which entity is accountable, which activities are in scope, when the requirement takes effect, who manages it, and what evidence proves fulfillment.

Within the SECURITY_GOVERNANCE_RISK module, compliance obligation management connects the identification of information security assets and risks with policies, control objectives, responsibilities, and evidence. The organization must know which obligations apply, translate them into operational requirements, track execution, and assess residual risk. This lesson presents how to build and maintain a compliance obligations catalog to support management decisions and audits.

## 1. What is a compliance obligation?

A compliance obligation is a binding requirement for an organization or a specific activity. That requirement can arise from multiple sources:

- Applicable laws and statutory instruments.
- Regulations, mandatory guidance, or decisions of competent regulators.
- Conditions of licenses, certifications, or authorization to operate.
- Contracts with customers, partners, vendors, or data processors.
- Service commitments, service level agreements, and security clauses.
- Internal policies, standards, and processes approved by the organization.
- Public commitments or voluntary commitments formally accepted by the organization.

Not every reference document automatically creates a legal obligation. A professional standard may be a voluntary recommendation; however, if a contract requires its adoption, a regulator references it, or the organization embeds it into a mandatory policy, it can become a requirement that must be met within the corresponding scope. Therefore, the source and basis giving rise to the obligation should be recorded rather than just writing the name of a standard.

For example, an enterprise processing customer data may have data protection obligations under applicable regulations, incident notification obligations under contracts with corporate clients, and internal requirements for access reviews. These three requirements have different sources, and their scope and accountable persons may also differ. The organization must manage all three instead of lumping them into a single generic line like "comply with data security."

A well-managed obligation should answer:

1. Which source creates the requirement?
2. What is the specific requirement?
3. Why and to which activities does it apply?
4. Who is responsible for fulfilling it?
5. Which controls or processes help fulfill it?
6. What evidence proves execution?
7. When does it need to be reviewed again?

## 2. Distinguishing compliance obligations from policies, standards, and controls

Related concepts must be distinguished to avoid confusing the requirement to be met with how the organization meets the requirement.

| Concept | Meaning | Example |
|---|---|---|
| Compliance obligation | Binding requirement on the organization within a scope | A contract requires notifying the customer when an incident affects their data |
| Policy | Principles and direction issued by the organization | Security incidents must be reported per approved process |
| Standard | Specific criteria for consistent application | Administrative accounts must use multi-factor authentication |
| Control objective | Outcome to achieve to manage risk or meet a requirement | Events affecting customer data must be detected and escalated promptly |
| Control | Mechanism that reduces risk or helps meet an obligation | Incident triage and customer notification process |
| Procedure | Steps, roles, and execution methods | On-duty staff verify the incident, legal reviews obligations, and an authorized person approves the notification |
| Evidence | Data proving the requirement is met | Incident record, timeline, decision, and sent notification |

The relationship typically follows this chain:

Compliance obligation → specific requirement → control objective → controls and processes → evidence → assessment of fulfillment level.

For example, a contract requires protecting customer data and notifying when an in-scope incident occurs. The organization translates the requirement into control objectives for data protection and incident handling; designs access controls, encryption, monitoring, and notification processes; then retains logs, handling records, and approval evidence.

One control can support multiple obligations. Conversely, one obligation may require multiple coordinated controls. Thus, bidirectional traceability must be maintained between requirement sources, obligations, risks, controls, and evidence.

## 3. Sources of compliance obligations

The organization should classify sources to know how to determine applicability, how to interpret, and who needs to participate.

### 3.1. Laws and regulations

These are requirements issued or enforced by competent authorities. Scope may depend on legal entity, business sector, location, data types, the organization's role, and transaction types.

Do not conclude a regulation applies merely because the organization operates on the Internet or has customers in a jurisdiction. Conditions regarding subject, territory, activity, and effective date must be verified. When interpretation is unclear, escalate to legal or competent specialists.

### 3.2. Regulatory requirements and directives

Some sectors are subject to specialized supervision and may have to meet requirements on system security, incident reporting, record retention, access control, or resilience. Determine whether the organization falls within the regulated entity class and which requirements apply to specific activities.

### 3.3. Contracts and customer commitments

Contracts may stipulate:

- Types of data processed and processing purposes.
- Minimum security measures.
- Incident notification deadlines.
- Inspection rights or evidence requests.
- Data retention and deletion periods.
- Subcontractor engagement processes.
- Obligations to support investigation and remediation.

Contracts must be read alongside addenda, data processing agreements, service level agreements, and effective amendments. Reading only the main security clauses can miss obligations in addenda.

### 3.4. Vendors and the supply chain

An organization may hold obligations to customers even when part of an operation is outsourced. Vendor contracts must delineate responsibilities, access to evidence, incident notification, subcontractor management, and handling upon service termination.

Do not assume outsourcing equates to transferring all compliance responsibility. Identify which obligations remain with the organization and which controls need monitoring on the vendor side.

### 3.5. Internal policies and commitments

An organization may set requirements higher than the legal or contractual minimum. For instance, policy requires monthly privileged access reviews or periodic recovery testing. Once approved and adopted, internal requirements become governance baselines that relevant units must execute per organizational mechanisms.

### 3.6. Standards and practice frameworks

Standards or professional frameworks can help an organization structure its management system and controls. Identify whether they are adopted voluntarily, contractually, by customer request, or as regulatory conditions. Do not label a standard "legally mandatory" without basis.

## 4. Determining whether an obligation applies

Having a requirement source does not mean every requirement in that source applies to every unit and system. Determining applicability requires justification.

Check against the following questions:

1. **Subject:** which legal entity, unit, or role is stated in the requirement?
2. **Territory:** in which country, region, or location does the requirement apply?
3. **Activity:** does the organization perform the regulated type of activity?
4. **Data and assets:** which data types, systems, or services does the requirement relate to?
5. **Role:** is the organization a data controller, processor, vendor, customer, or another role per the requirement?
6. **Thresholds or conditions:** are there conditions on size, transaction type, service type, or materiality?
7. **Timing:** has the requirement taken effect, or has it been amended, superseded, or expired?
8. **Valid exceptions:** do any exceptions or transition clauses apply, and who has authority to confirm?

Applicability determination results should be saved alongside the rationale. For example:

| Requirement source | Applicability conclusion | Rationale to record |
|---|---|---|
| Data processing contract clause | Applies to the customer data processing service of the specific contract | Contract ID, addendum, service, and effective date |
| Sector-specific incident reporting requirement | Applies only if the legal entity and activity fall under regulated scope | Basis regarding subject, sector, and scope |
| Internal access rights standard | Applies to systems within policy scope | Issuance decision, system list, and approved exceptions |
| Voluntary professional standard | Applies per committed program scope | Adoption decision, contract, or certification objective |

If there is insufficient information to conclude, the status should be "needs verification" or equivalent. Do not mark "not applicable" simply because no owner is assigned or evidence has not been found.

## 5. Translating requirements into manageable obligations

Legal and contractual texts are often written in broad language. To operationalize them, the organization needs to translate them into specific requirements that units can understand and execute.

A well-interpreted obligation should clarify:

- **Accountable subject:** organization, legal entity, unit, or role.
- **Required action:** protect, notify, retain, review, delete, test, or report.
- **Object:** data, system, user, transaction, or service.
- **Trigger condition:** incident, customer request, contract change, or periodic milestone.
- **Deadline / frequency:** time by which it must be completed or execution cycle.
- **Outcome criteria:** conditions to determine fulfillment.
- **Evidence:** records to retain as proof.
- **Responsibility:** owner and approver.

For example, a clause requiring customer notification when an incident related to their data occurs must be translated into operational questions:

1. Which events are considered in scope for notification?
2. Who determines whether the incident affects customer data?
3. What point in time starts the contractual notification clock?
4. Who reviews the content and approves the notification?
5. Which contact channel is used?
6. What evidence proves the notification was sent on time?
7. How are cases with incomplete initial information handled?

Do not set legal deadlines or thresholds arbitrarily without verifying the requirement source. If a contract or regulation has a specific deadline, record the exact clause, unit of time, and clock start condition.

## 6. Compliance obligations register

The organization should maintain a centralized compliance obligations register to track sources, applicability, responsibilities, controls, and evidence. The catalog must have unique identifiers and change history.

Information fields may include:

| Group | Information field | Purpose |
|---|---|---|
| Identification | Obligation ID, short name, description | Lookup and reference |
| Source | Source type, document/contract title, clause or section | Trace back to basis |
| Version | Issue date, amendment, effective date, and expiration if any | Change management |
| Scope | Legal entity, location, unit, activity, system, and data | Identify where it applies |
| Applicability | Applicable / not applicable / needs verification and rationale | Record conclusion |
| Interpretation | Specific operational requirement | Turn text into tasks |
| Owner | Person or role accountable | Delineate responsibility |
| Controls | Control ID, objective, and supporting process | Link execution |
| Evidence | Record type, source, storage location, and retention period | Prove fulfillment |
| Monitoring | Metrics, review schedule, status, and issues | Detect shortfalls |
| Risk | Risk ID, impact if unmet, and residual risk | Support prioritization |
| History | Changes, updater, approval, and date | Preserve audit trail |

A row in the catalog should not contain only the name of a law or contract. It must show which requirement in that source applies, to whom it applies, and how it is met.

### Example obligation record

| Field | Illustrative value |
|---|---|
| Obligation ID | OBL-IR-02 |
| Source | Security addendum of customer contract |
| Clause | Incident notification clause |
| Scope | Storage and processing service for that customer's data |
| Requirement | Notify in-scope incidents within the stipulated timeframe |
| Owner | Customer service manager coordinating with information security |
| Controls | Incident triage, impact assessment, and notification approval |
| Evidence | Incident record, timeline, decision, and notification text |
| Review | When contract changes and per contract management cycle |
| Status | Applicable |

Values in the table only illustrate structure. The organization must substitute actual contractual and authorization information, without copying codes or applicability conclusions.

## 7. Building an obligation – risk – control – evidence traceability matrix

The obligations catalog tells the organization what it must meet. The traceability matrix shows how obligations are executed and proven.

| Obligation | Risk if unmet | Control objective | Controls / Activities | Evidence |
|---|---|---|---|---|
| Protect customer data | Unauthorized access, data exposure, disputes, or sanctions | Only people with valid need and authority gain access | Role-based provisioning, MFA, reviews, and revocation | Approval records, permission lists, logs |
| Notify incidents per contract | Missed deadlines, disputes, and loss of trust | In-scope incidents are identified and notified on time | Incident triage, time tracking, approval process | Incident records, timelines, notifications |
| Retain records per requirement | Loss of ability to prove or failure to meet retention mandates | Records are retained for sufficient duration and retrievable | Retention policy, access control, and deletion checks | Retention schedule, logs, retrieval records |
| Manage vendors | Vendor fails to meet security requirements | Critical vendors are assessed and monitored | Due diligence, contractual clauses, periodic reviews | Assessment records, contracts, reports |
| Maintain recovery capability | Prolonged disruption or data loss | Critical systems meet recovery objectives | Backups, recovery testing, and error handling | Logs, test minutes, recovery results |

The matrix helps detect:

- Obligations lacking supporting controls.
- Controls not tied to clear obligations or risks.
- Evidence insufficient to prove a requirement.
- A control being used to support multiple obligations without full scope coverage.
- Undefined responsibilities between the organization and vendors.

Do not assume a single certification or a single control proves all obligations are met. Each requirement must be matched against specific criteria and evidence.

## 8. Assessing compliance gaps

After identifying obligations and existing controls, the organization needs to assess the gap between requirements and actual status.

This can be executed in the following steps:

1. Identify the requirement and applicable scope.
2. Identify controls or processes used to meet it.
3. Collect design and operating evidence.
4. Compare actual status against criteria.
5. Record gaps, causes, and impact levels.
6. Assess risk and select actions.
7. Assign owner, deadline, and verification method.

Gaps can belong to multiple categories:

| Gap type | Description | Example |
|---|---|---|
| Unidentified | Obligation not yet added to catalog | New contract has incident notification clause not yet recorded |
| Wrong scope | Identified but omitted units or systems | Process applies only to internal systems, omitting outsourced services |
| Design gap | Lacking appropriate control | No procedure to determine when notification clock starts |
| Implementation gap | Designed but not fully deployed | Only part of systems send logs |
| Operating gap | Control deployed but not executed on schedule | Access review skipped |
| Evidence gap | Unable to prove activity took place | Approval records or handling timestamps not saved |
| Monitoring gap | No way to detect when requirement is unmet | Not tracking contract deadlines or certificate expirations |
| Unupdated change | Requirement source amended but control unchanged | New contract clause has different deadline |

Do not equate missing evidence with definitely not executed, though both require handling. The organization must verify actual status, assess risk, and document limitations if evidence cannot be reconstructed.

## 9. Prioritizing obligations and compliance risks

Not all obligations have the same impact level or deadline. The organization must prioritize based on mandatory nature, consequences, scope, and likelihood of violation.

Factors to consider:

- Mandatory nature of the requirement source and consequences of non-fulfillment.
- Approaching deadlines or reporting milestones.
- Sensitivity and materiality of data, systems, or activities.
- Potential to cause disruption, financial loss, disputes, or customer impact.
- Likelihood of inspection, enforcement, or loss of operating rights.
- Degree of dependency on vendors or third parties.
- History of violations, findings, and incidents.
- Controllability and resources required.

A prioritization matrix can support screening:

| Illustrative priority level | Characteristics | Management action |
|---|---|---|
| Urgent | Signs of ongoing violation, mandatory deadline nearly expired, or severe impact risk | Verify and escalate immediately, apply risk-limiting measures |
| High | Material obligation unmet or control ineffective | Plan with short milestones, leadership oversight |
| Medium | Gap exists but impact is bounded and time remains to address | Assign owner, deadline, and track periodically |
| Low | Administrative deviation or improvement with no significant assessed impact | Place in improvement plan and review on cycle |

This classification is for reference only. Mandatory obligations cannot be ignored simply because a composite risk score is low. Obligations with legal or contractual deadlines must be handled per applicable deadlines and authority.

## 10. Roles and responsibilities in managing obligations

Managing compliance obligations requires coordination across legal, compliance, information security, business, technology, procurement, and vendor management.

| Role | Primary responsibility |
|---|---|
| Senior leadership | Approves direction, allocates resources, and oversees material obligations |
| Legal | Interprets legal requirements, defines scope, and advises on ambiguities |
| Compliance / GRC | Maintains methodology, obligations register, traceability matrix, and reporting |
| Obligation owner | Coordinates fulfillment of an obligation or group of requirements |
| Risk owner | Assesses impact if unmet and manages residual risk |
| Control owner | Designs, operates, or monitors controls supporting obligations |
| Asset / Process owner | Confirms scope, data, activities, and business requirements |
| Procurement / Vendor management | Embeds obligations into contracts and tracks vendor execution |
| HR and business units | Executes processes, training, and provides evidence per responsibility |
| Internal audit | Independently evaluates governance system and evidence within audit scope |

Obligation owners do not necessarily interpret every regulation themselves. They must coordinate with legal or competent specialists, then ensure requirements are translated into tasks, controls, and evidence.

### Illustrative RACI

| Activity | Legal | GRC / Compliance | Business owner | Control owner | Leadership |
|---|---|---|---|---|---|
| Identify requirement sources | A/R | R | C | I | I |
| Determine applicability | A/R | R | C | C | I |
| Interpret operational requirements | C | A/R | R | C | I |
| Design controls | C | C | A | R | I |
| Collect evidence | I | C | A/R | R | I |
| Assess gaps | C | A/R | R | C | I |
| Approve resources and material treatment | C | C | R | C | A |
| Report status | C | A/R | R | C | I |

RACI must be tailored to the actual governance model. For each activity, there must be a clearly accountable person and defined approval authority. A RACI table does not replace legal counsel or formal decisions by authorized persons.

## 11. Tracking obligation changes

Compliance obligations can change due to new laws, regulatory amendments, contract renewals, service changes, geographic expansion, or changes in data processing. The catalog must have tracking mechanisms so it does not rely on outdated versions.

Change sources may include:

- Regulators or issuing authorities.
- Updates from legal and compliance departments.
- Contract amendments, renewals, or terminations.
- Changes in business model, legal entities, or locations.
- Deployment of new products, data, or vendors.
- Audit findings, incidents, or changes in interpretation.
- New commitments with customers or partners.

A change management process may include:

1. Identifying change information and source.
2. Verifying authenticity, version, and effective date.
3. Assessing whether the requirement applies to the organization.
4. Identifying affected obligations and units.
5. Assessing gaps between new requirements and current controls.
6. Assigning actions, owners, and deadlines.
7. Updating the catalog, processes, training, and evidence.
8. Verifying implementation and retaining history.

Do not merely update the source document while overlooking affected controls, contracts, guidelines, and systems. Traceability is needed to know which version of an obligation applied at the time a decision or activity occurred.

## 12. Managing obligations in contracts and third parties

Vendor-related obligations must be defined before signing contracts and monitored throughout the service lifecycle.

### Before signing

Determine:

- Data and assets the vendor will access.
- Processing purpose and scope.
- Security, privacy, and retention requirements.
- Notification and coordination responsibilities when incidents occur.
- Inspection rights, reporting, and evidence requirements.
- Rules on subcontractors and service changes.
- Requirements for data return, export, or deletion upon termination.

### During the contract term

Track:

- Is the vendor meeting commitments and SLAs?
- Are assurance reports still valid and within the right scope?
- Have there been changes in subcontractors, locations, or data processing?
- Are there incidents, violations, or findings requiring remediation?
- Are certifications, licenses, or commitments due for renewal?
- Is the organization receiving contractually required evidence?

### Upon contract termination

Verify revocation of access, return or deletion of data, handling of copies, service transition, account termination, and record retention as required. Do not treat a terminated contract as proof that all related obligations have also concluded.

## 13. Evidence demonstrating compliance

An organization must not only fulfill obligations but also prove fulfillment. Evidence must link to the requirement, period, scope, and accountable person.

Types of evidence may include:

| Evidence type | Examples | Purpose |
|---|---|---|
| Requirement source | Instruments, contract clauses, decisions, and versions | Prove basis and scope |
| Policy / Process | Approved documents, effective date, version history | Prove requirement was translated into internal rules |
| Operational records | Tickets, approvals, logs, minutes, and reports | Prove activity was executed |
| Technical configurations | IAM, encryption, backup, monitoring, and retention configs | Prove control state |
| Training | Content, rosters, dates, and confirmation results | Prove relevant audiences were instructed |
| Testing / Assessment | Test results, vendor assessments, sample checks | Prove effectiveness or uncover gaps |
| Reports and notifications | Reports to authorities, customer notices, receipts | Prove reporting obligations were fulfilled |
| Management decisions | Approvals, escalations, exception handling, and risk acceptance | Prove accountability and authority |

### Assessing evidence quality

Evidence must be examined against the following factors:

- **Relevant:** does it directly support the requirement being assessed?
- **Complete:** does it cover the entire scope and period?
- **Accurate:** can the data be reconciled against a reliable source?
- **Timely:** was it created during or close to the time of the activity being proved?
- **Intact:** can unauthorized modification or omission be detected?
- **Traceable:** does it have an ID, source, creator, date, and storage location?
- **Protected:** are access controls, retention, and handling appropriate?

An approved policy proves the organization issued a requirement, yet does not by itself prove employees execute it properly. A training report proves training occurred, yet does not by itself prove learners understand and apply it. Design, implementation, and operational evidence must be combined per the nature of the obligation.

## 14. Assessing fulfillment level and handling non-compliance

The organization may use statuses to track progress:

| Status | Meaning |
|---|---|
| Applicable | Obligation is determined to apply to the scope |
| Not applicable | Appropriate rationale and approval exist for non-applicability conclusion |
| Pending assessment | Insufficient information to conclude applicability or fulfillment level |
| Compliant | Appropriate evidence exists showing the requirement is met within scope and period |
| Partially compliant | Some components are met, remaining gaps require treatment |
| Non-compliant | Evidence indicates the requirement has not been met |
| Remediation in progress | Plan and owner exist and are executing actions |
| Accepted residual risk | Valid decision exists on residual risk, within permitted limits |

Status names may differ across organizations. Criteria and evidence must be defined for each status. Do not mark Compliant merely because no violation has been detected or no complaint has been received.

When non-compliance is detected, it is necessary to:

1. Verify the requirement, scope, and actual status.
2. Determine the cause and affected timeframe.
3. Assess legal, contractual, operational, and information security impacts.
4. Take immediate action to limit consequences if needed.
5. Consult legal, compliance, and appropriate specialist roles.
6. Define a remediation plan, owner, and deadline.
7. Escalate according to severity and reporting obligations.
8. Retain evidence, decisions, and verification results.

If the obligation has a mandatory reporting deadline, verify the clock start and notification process immediately. Do not delay handling simply to wait for the entire internal investigation to finish.

## 15. Exceptions and limits of compliance risk acceptance

An organization may grant an exception to an internal requirement per an approved process, yet cannot arbitrarily use a risk acceptance decision to waive mandatory legal or contractual obligations.

Distinguish:

- **Internal exception:** permitting deviation from an internal policy or standard within a defined scope, duration, and authority.
- **Contractual waiver:** valid only when validly agreed upon by authorized parties and consistent with other obligations.
- **Regulatory exception:** exists only if permitted by the instrument or competent authority and applicable conditions are met.
- **Residual risk acceptance:** management decision regarding risk remaining after controls have been considered.

One cannot simply write "leadership accepted the risk" to legitimize failing to perform a mandatory obligation. If anything is unclear regarding waiver eligibility or conflicting clauses, escalate to legal or authorized persons to establish the basis before deciding.

An internal exception still needs impact assessment against external obligations. For example, an organization might permit an internal system to temporarily not meet a policy's technical standard, yet if a customer contract requires the corresponding control, the internal exception does not alter the contractual obligation.

## 16. Tracking metrics and compliance reporting

Metrics help leadership know which obligations are being managed, which gaps exist, and how trends are shifting.

Metrics that may be used:

| Metric | Meaning |
|---|---|
| Percentage of obligations with assigned owners | Measures level of responsibility assignment |
| Percentage of obligations with verified source basis and version | Measures catalog quality |
| Percentage of applicable obligations mapped to controls | Detects gaps between requirements and operations |
| Percentage of obligations with up-to-date evidence | Measures ability to demonstrate fulfillment |
| Number of overdue obligations or critical gaps | Tracks issues requiring escalation |
| Number of requirement source changes unassessed | Tracks risk from legal/contractual updates |
| Percentage of corrective actions completed on time | Measures remediation progress |
| Number of recurring compliance findings | Identifies systemic causes |
| Percentage of critical vendors reviewed on schedule | Tracks obligations in the supply chain |

Each metric must define numerator, denominator, data source, measurement period, owner, and action threshold. A high percentage does not automatically prove effective compliance if the obligations catalog is incomplete or data sources are unreliable.

### Report content for leadership

Reports should present:

- New or changed obligations with material impact.
- Obligations whose applicability is undetermined.
- Non-compliant or partially compliant obligations.
- Approaching reporting deadlines, renewals, or contract expirations.
- Audit findings and overdue actions.
- Residual risks exceeding appetite or limits.
- Vendors with compliance issues.
- Decisions, budget, or resources needing leadership support.

Do not report only an overall compliance rate. A material obligation being violated can be masked by many minor completed requirements. Severe issues, trends, and decisions to be made must be highlighted separately.

## 17. Managing obligations across the operational lifecycle

Compliance obligations are not checked only at audit time. They must be managed throughout operations and asset lifecycles.

| Phase | Content to review |
|---|---|
| Product/service proposal | Identify data, geographies, audiences, contracts, and related obligations |
| Design | Translate requirements into control objectives, architecture, and processes |
| Procurement | Embed obligations into vendor requirements and contracts |
| Deployment | Verify controls, access rights, retention, and evidence |
| Operation | Monitor controls, deadlines, incidents, and changes |
| Expansion | Reassess scope, locations, data, and new obligations |
| Vendor change | Review responsibilities, data transfers, subcontractors, and evidence |
| Service retirement | Handle access rights, data return/deletion, and record retention as required |

This approach helps uncover obligations right from the design phase instead of waiting until systems are live or contracts are signed. Changes affecting data, processing locations, or customer audiences must trigger reassessment.

## 18. Practical example: Managing customer data protection obligations

An enterprise provides an order management platform for corporate clients. The platform stores contact information, transaction history, and some identification data. Data is processed on cloud infrastructure; a sub-provider assists with monitoring and operations.

The enterprise must identify obligations related to data protection, access rights, incident handling, record retention, and vendor responsibilities. Specific requirements must be verified by legal according to legal entity, location, activities, data types, and actual contracts.

### 18.1. Building the obligations catalog

| Group | Obligation to verify | Scope |
|---|---|---|
| Data protection | Protect data per applicable requirements | Customer data on the platform |
| Access | Limit access based on need and authority | Employee and vendor accounts |
| Incidents | Notify and coordinate per regulations/contracts | Incidents affecting data or services |
| Retention | Retain and delete data per requirements | Transaction data, records, and copies |
| Vendors | Put security requirements and responsibilities in contracts | Cloud provider and sub-operators |
| Evidence | Maintain records proving controls | Access, incident, assessment, and change records |

### 18.2. Translating into controls

- Classify data and maintain an asset inventory.
- Provision access by role, approve, and review periodically.
- Encrypt data appropriately for requirements and architecture.
- Log access and monitor alerts.
- Maintain incident triage, handling, and notification processes.
- Define retention periods and deletion procedures.
- Assess vendors, manage addenda, and track evidence.

### 18.3. Verifying evidence

| Requirement | Evidence to examine |
|---|---|
| Appropriate access rights | Account lists, requests, approvals, and review results |
| Protected data | Encryption configs, key management, and test results |
| Incidents handled | Triage records, detection times, decisions, and notifications |
| Proper retention/deletion | Retention schedules, configs, deletion logs, and vendor confirmations |
| Managed vendors | Contracts, assessments, reports, and finding handling records |

### 18.4. Handling discovered gaps

Suppose a sub-provider has data access rights, yet the contract does not clarify incident notification deadlines and obligations to provide evidence. The organization must verify actual data and access rights, assess impact, consult legal and vendor management, and apply appropriate temporary measures. Long-term actions may include amending the contract, restricting access, adding notification requirements, and establishing verification mechanisms.

Do not mark an obligation as compliant merely on a vendor's verbal commitment. Appropriate clauses, evidence, and tracking mechanisms are required.

## 19. Common mistakes

**Recording only the name of a law or standard.** Clauses, specific requirements, applicability, and scope must be identified.

**Assuming every standard is a legal obligation.** Mandatory, contractual, internal policy, and voluntary practice sources must be distinguished.

**Assuming a requirement applies to the entire organization.** Applicability may depend on legal entity, location, activity, data, and role.

**Turning legal text verbatim into a checklist without interpretation.** Actions, owners, deadlines, criteria, and evidence must be clarified.

**Having a catalog without controls.** Obligations must be mapped to objectives, activities, and accountable persons.

**Using certifications to replace assessing each obligation.** Certifications have specific scopes and periods and do not automatically prove every requirement is met.

**Not tracking changes.** Requirement sources, contracts, services, and geographies can change; an outdated catalog will no longer be complete.

**Treating zero incidents as proof of compliance.** Detecting no incidents does not prove controls are effective or obligations are met.

**Accepting risk to bypass mandatory obligations.** Internal acceptance decisions do not automatically waive legal or contractual requirements.

**Not retaining evidence and history.** When unable to trace sources, versions, approvals, and operational results, the organization struggles to prove fulfillment.

## 20. Case study exercise

A SaaS enterprise expands its service to corporate customers across multiple regions. The service stores user data, transaction history, and activity logs. The enterprise uses a cloud provider, a customer support unit, and a security monitoring subcontractor.

Recently, customers requested adding clauses on incident notification deadlines, inspection rights, and data deletion upon contract termination. At the same time, the legal department announced changes in a regulatory requirement applicable to several of the enterprise's data processing activities.

### Tasks

1. List the obligation sources to review.
2. Identify the information needed to conclude applicability of the new requirement.
3. Propose fields to update in the obligations catalog.
4. Map the incident notification requirement to risks, control objectives, activities, and evidence.
5. Define responsibilities of legal, GRC, service owner, and vendor management.
6. Propose how to track contract changes and regulatory changes.
7. State actions needed if the subcontractor lacks clauses for providing evidence or notifying incidents.

### Analysis suggestions

Obligation sources include applicable regulations, customer contracts and addenda, vendor contracts, internal policies, and professional commitments accepted by the enterprise. To determine applicability, it is necessary to know legal entities, locations, data types, processing activities, the enterprise's role, and the requirement's effective date.

The incident notification obligation must be interpreted into a process: criteria for in-scope incidents, triage person, how timestamps are recorded, approver, notification channels, deadlines, and sending evidence. Risks may include late notification or missing information; controls include incident triage, deadline-tracking clocks, approval processes, and maintained contact lists.

Legal verifies interpretations and obligations; GRC updates the catalog and tracks; the service owner deploys the process; vendor management secures contracts and evidence from third parties. If a subcontractor lacks appropriate clauses, assess actual access and data, consult legal, limit scope or access when needed, and establish time-bound contractual actions.

## 21. Knowledge self-check

**Question 1.** What is a compliance obligation?

- A. A security tool purchased by the organization.
- B. A requirement the organization must meet from effective legal, contractual, commitment, or internal rule sources.
- C. A closed audit finding.
- D. A metric used to measure system performance.

Answer: **B**. A compliance obligation is a binding requirement within a specific applicable scope.

**Question 2.** Does a professional standard automatically become a legal obligation?

Answer: **No**. The basis creating mandatory force must be identified, such as a law or regulation referencing it, a contract requiring it, or an accepted internal policy.

**Question 3.** Why must the reason be recorded when determining an obligation does not apply?

Suggested answer: So others can verify the rationale regarding subject, territory, activity, data, role, and timing. Without a reason, a non-applicable conclusion may merely be an assumption.

**Question 4.** A contract requires incident notification within a specific timeframe. What elements must be translated into a process?

Suggested answer: Criteria for in-scope incidents, identifier, clock start point, approver, notification channel, recipients, and evidence of timely dispatch.

**Question 5.** Why does a security certification not automatically prove all obligations are met?

Suggested answer: A certification has a specific scope, criteria, and assessment period; it may not cover all legal entities, contracts, systems, data, or obligations of the organization.

**Question 6.** When a mandatory obligation is discovered to be unmet, what must be done?

Suggested answer: Verify source and scope, assess impact, consult specialist roles, limit consequences, assign actions and deadlines, escalate per authority, retain evidence, and verify results.

**Question 7.** Can internal risk acceptance waive a legal or contractual obligation?

Answer: **No**. Only a valid waiver mechanism under the requirement source or an authorized agreement can alter the obligation; an internal risk acceptance decision does not automatically create waiver rights.

---

Managing compliance obligations helps an organization know clearly which requirements apply, why they must be met, who is accountable, and what evidence proves the results. When obligations are linked to risks, control objectives, activities, owners, and review schedules, the organization can detect gaps early, respond to changes, and report consistently to leadership, customers, competent authorities, and auditors.
