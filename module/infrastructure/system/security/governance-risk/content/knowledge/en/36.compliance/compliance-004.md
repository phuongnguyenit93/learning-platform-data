# Legal and regulatory requirements

An organization may have a strong security system yet still face risks if it fails to fully recognize the legal obligations and regulatory requirements applicable to its operations. For example, an organization may encrypt data and enforce strict access control, yet still process personal data for an improper purpose, notify an incident late, or retain records longer than permitted. Therefore, information security risk governance must start by identifying which requirements the organization must comply with, where those requirements apply, and how to prove fulfillment.

A **legal requirement** is a requirement with mandatory legal basis for the organization or activities within regulated scope. A **regulatory requirement** is a requirement issued by a regulator or competent authority, applying within the scope of a specific sector, license, organization type, or activity. In practice, the two groups can overlap: regulatory requirements are often established on the basis of laws, decrees, regulations, decisions, or authoritative instruments.

For comprehensive compliance governance, the organization must also consider contractual obligations, customer commitments, licensing requirements, adopted standards, and internal policies. These sources do not carry the same legal nature, yet all can create obligations or criteria the organization must meet. This lesson focuses on how to identify, interpret, translate, and track those requirements within an information security risk governance program.

## Learning objectives

After this lesson, learners can:

- Distinguish legal requirements, regulatory requirements, contractual obligations, standards, and internal policies.
- Identify factors determining whether a requirement applies to an organization or specific activity.
- Collect, interpret, and record compliance obligations in a requirements register.
- Translate requirements into verifiable objectives, controls, responsibilities, and evidence.
- Track changes in laws, regulations, contracts, and licensing conditions.
- Assess compliance gaps, handle violations, and track corrective actions.
- Link compliance obligations with risk assessment, audits, and governance reporting.

## 1. What are legal and regulatory requirements?

Legal and regulatory requirements define what an organization must do, must avoid, or must prove under authoritative rules. They may relate to data protection, system security, record retention, incident reporting, vendor management, consumer protection, financial operations, or conditions for operating a service.

A requirement may apply to the entire organization or only to a specific legal entity, industry, product, system, data type, or transaction. Therefore, reading only the title of an instrument is insufficient. It is necessary to determine the regulatory scope, affected subjects, applicability conditions, effective date, and specific obligations.

For example, an enterprise providing online services may be subject to requirements on personal data protection, electronic transactions, system security, document retention, and obligations under customer contracts. If the enterprise provides services for a specifically regulated sector, additional sector regulations or licensing conditions may arise.

### 1.1. Distinguishing requirement sources

| Source | Nature | Examples | How to identify obligations |
|---|---|---|---|
| Laws and statutory instruments | Mandatory rules within applicable scope | Data protection, retention, or reporting obligations | Identify subjects, scope, clauses, and validity |
| Mandatory regulations and guidance from regulators | Requirements applying to sectors, activities, or organizations under regulatory authority | System security or sector reporting requirements | Check authority, subjects, and applicability conditions |
| Licenses and operating conditions | Conditions an organization must maintain to be authorized to operate | Technical, personnel, or reporting conditions | Cross-check licenses, conditions, and related changes |
| Contracts and agreements | Obligations committed to by the parties | Incident notification deadlines, encryption requirements, or audit rights | Read clauses, addenda, service scope, and deadlines |
| Standards or codes of practice | Technical/governance requirements that may be voluntary or become obligations when referenced | Information security standards the organization commits to adopt | Determine adoption basis, version, and commitment scope |
| Internal policies | Requirements established by the organization itself | Data classification, access management policies | Check approvals, scope, and internal responsibilities |

Do not lump all sources into a single "law" bucket. For example, a standard may be voluntary in one context yet become a contractual obligation or certification condition in another context. Internal policies do not replace laws, and contracts cannot by default eliminate mandatory legal obligations.

### 1.2. Mandatory requirements and reference guidance

An authority may publish laws, mandatory regulations, enforcement decisions, guidance, recommendations, or explanatory documents. These documents may carry different legal weight and binding force. Compliance personnel must determine the document type, issuing basis, scope, and validity rather than inferring that every document on an agency's website carries the same mandatory force.

Similarly, a technical standard or reference framework may provide good practices yet not automatically become a legal obligation for every organization. One must see how it is referenced by laws, licenses, contracts, certifications, or policies.

### 1.3. Direct obligations and obligations through third parties

An organization may bear direct obligations under law or contract. In addition, customers or partners may require the organization to implement measures so they can meet their own obligations. For instance, a platform provider may have to support customers in fulfilling data deletion requests, providing audit records, or notifying incidents within a contractual timeframe.

When using vendors, the organization must identify which obligations remain its own responsibility, which obligations are allocated to the vendor, and how execution is monitored. Outsourcing an activity does not mean all legal responsibility is transferred.

## 2. Determining which requirements apply

An instrument may relate to a business sector, yet not every clause applies to every organization. Determining applicability must be based on facts about legal entities, activities, locations, data, customers, and the organization's role in the service delivery chain.

### 2.1. Factors to consider

- **Legal entity and location:** under which legal entity does the organization operate, in which country or region, and where are branches or data processing facilities located?
- **Industry and licenses:** does the organization provide services in a regulated or conditional sector?
- **Role in data processing:** is the organization the party determining purposes/means of processing, a processor acting on instructions, a joint controller, or another role per applicable rules?
- **Data types:** is personal data, sensitive data, financial data, health data, trade secrets, or critical data processed?
- **Customer types:** does the organization serve individuals, enterprises, government agencies, or entities in specialized industries?
- **Cross-border activities:** do data, services, personnel, or vendors involve multiple countries?
- **Scale and applicability thresholds:** are there conditions regarding size, revenue, user count, transaction type, or criticality?
- **Commitments and certifications:** has the organization signed contracts, joined certification programs, or committed to comply with specific standards?

### 2.2. Applicability determination process

1. Identify legal entities, activities, products, locations, and data flows.
2. Gather a list of potentially relevant instruments, contract clauses, and requirements.
3. Read clauses on subjects, scope, definitions, and applicability conditions.
4. Compare the organization's actual facts against those conditions.
5. Identify specific obligations, accountable subjects, and effective dates.
6. Record the applicability rationale or reasons for non-applicability.
7. Route unclear content to the legal department or competent specialists for confirmation.

Determining non-applicability also requires rationale and a review date. When activities, legal entities, locations, or data types change, old conclusions may no longer hold.

### 2.3. Avoiding inferences from instrument titles

The title of a statute or regulation rarely describes all subjects and applicability conditions completely. A regulation may apply only to certain types of organizations, transactions, or data. Definitions, scope clauses, transition clauses, exceptions, and related amendments must be read.

If multiple instruments govern an activity, examine the relationship between them and identify the applicable requirements. When conflicts or unclear interpretations exist, escalate to legal or qualified counsel for review; do not simply pick the most convenient clause.

## 3. Interpreting requirements into manageable obligations

Legal texts often use broad phrasing such as "apply appropriate measures," "ensure security," "retain per regulations," or "notify within the timeframe." To operationalize, the organization must translate these words into clear obligations with owners and evidence.

### 3.1. Breaking requirements into components

For each clause, identify:

| Component | Question |
|---|---|
| Subject | Who must execute or be accountable? |
| Action | What must be done or must not be done? |
| Object | To which data, systems, transactions, or processes does the obligation apply? |
| Trigger condition | What event or circumstance gives rise to the obligation? |
| Deadline / frequency | When, within what duration, or at what recurring frequency? |
| Criteria | What outcome or level of fulfillment is required? |
| Evidence | What records are needed to prove execution? |
| Consequences / measures | What happens if unmet or who must be reported to? |

For example, a contract clause requires a vendor to notify the customer upon discovering an incident affecting data within 24 hours of confirming the incident. Operational obligations must clarify: which incidents are in scope, who confirms the timestamp, who sends the notification, the notification channel, minimum content, backup personnel, and sending/receiving evidence.

### 3.2. Distinguishing obligations from control measures

An **obligation** describes the outcome or action the organization must meet. A **control** is the measure the organization designs and operates to fulfill the obligation or reduce risk.

For example:

- Obligation: restrict access to personal data to persons with valid duties.
- Control objective: only approved accounts with a business need can access the data.
- Control activities: role-based provisioning, approval, strong authentication, periodic review, and access revocation.
- Evidence: access requests, role configurations, access logs, and review results.

One obligation may require multiple controls. One control may also support multiple obligations. Having a policy should not be treated as sufficient evidence to prove all related requirements have been met.

### 3.3. Recording interpretations

When a clause can be understood in multiple ways, record:

- Exact clause content and source.
- Interpretation currently applied.
- Rationale and assumptions.
- Person or department confirming the interpretation.
- Scope, timing, and applicability conditions.
- Content still needing clarification and resolution deadline.

Do not arbitrarily turn an internal understanding into a legal conclusion. Matters of scope, exceptions, deadlines, or responsibilities with significant impact must be reviewed by legal or appropriate specialists.

## 4. Building a compliance requirements register

The **compliance obligations register** is a central repository for collecting and managing requirements relevant to the organization, along with information on scope, owners, controls, evidence, and fulfillment status. The register helps units know what they must do and helps leadership track gaps.

### 4.1. Recommended information fields

| Field | Content |
|---|---|
| Requirement ID | Unique identifier |
| Source | Instrument name, issuing authority, clause, or contract |
| Source type | Legal, regulatory, license, contract, standard, or policy |
| Version and date | Document number, version, issue date, and effective date |
| Obligation content | Description of the action or outcome to be met |
| Applicability rationale | Related legal entity, activity, data, location, or conditions |
| Scope | Unit, system, product, process, and third parties |
| Obligation owner | Role accountable for coordinating fulfillment |
| Related controls | Control objectives and activities supporting the obligation |
| Evidence | Records or data demonstrating fulfillment |
| Frequency / deadline | Execution cycle or event-driven deadline |
| Status | Compliant, partially compliant, non-compliant, not assessed, or not applicable |
| Gaps and actions | Issues, priority level, assignee, and deadline |
| Review date | Most recent confirmation date and next review milestone |

### 4.2. Example of a register entry

| Field | Illustrative content |
|---|---|
| ID | LEG-PRIV-01 |
| Source | Data protection clause in an instrument applicable to the organization's activities |
| Obligation | Process data only within identified purposes and bases |
| Scope | Customer data in the service system |
| Owner | Data process owner |
| Controls | Processing purpose catalog, change approval, access reviews, and data flow checks |
| Evidence | Purpose records, approvals, data inventory, review results |
| Status | Under assessment |
| Action | Verify new data flows with vendor |

The ID and content above are only an example of how to record entries, not a citation or interpretation of a specific legal clause.

### 4.3. Managing versions and sources

Each requirement must be traceable to an authoritative source and applicable version. When an instrument is amended or replaced, the organization must identify which changes affect obligations, controls, contracts, and evidence. Do not record a generic link to a homepage without identifying the specific instrument, clause, or version used.

For contracts, retain signed copies, addenda, amendments, effective dates, and terms. For standards, record the version and scope of certification or commitment. Access to source documents must be managed so reviewers can inspect them.

## 5. Translating requirements into controls and responsibilities

After identifying obligations, the organization must embed them into policies, processes, systems, and daily operations. A requirement only recorded in the register without a corresponding owner or control will be difficult to execute consistently.

### 5.1. Compliance traceability chain

Relationships can be organized along this chain:

**Requirement source → Obligation → Control objective → Control activity → Owner → Evidence → Compliance assessment**

Example with a contractual incident notification requirement:

1. **Source:** incident notification clause in the service contract.
2. **Obligation:** notify the customer within the committed timeframe and conditions.
3. **Control objective:** in-scope incidents are detected, confirmed, and routed to accountable personnel promptly.
4. **Activities:** triage incidents, determine clock start time, approve content, and send notification via designated channel.
5. **Owner:** incident response focal point and contract focal point.
6. **Evidence:** incident record, timestamps, notification decision, sent copy, and delivery confirmation.
7. **Assessment:** inspect incident samples and compare actual duration against contractual deadline.

### 5.2. Assigning responsibilities

- **Legal or compliance department:** assists in identifying sources, defining scope, interpreting obligations, and advising on changes.
- **Obligation owner:** coordinates fulfillment of requirements in the assigned domain, tracks gaps, and reports.
- **Process or asset owner:** ensures activities and data in scope are controlled.
- **Control owner:** designs, operates, and retains evidence of the measure.
- **Information security department:** advises on technical requirements, assesses risks, and monitors related controls.
- **Procurement and vendor management:** embeds obligations into contracts, tracks commitments, and handles changes.
- **Authorized leadership:** provides resources, reviews risks, and decides matters within scope of responsibility.
- **Internal audit:** independently assesses compliance governance and controls per plan.

One person may hold multiple roles, yet accountability gaps must be avoided. Legal advisors are not necessarily the ones directly operating controls, and control owners do not automatically hold authority to decide to accept violations of mandatory obligations.

### 5.3. Many-to-one and one-to-many mapping

A single requirement may be supported by multiple controls. For example, data protection may require access management, encryption, vendor management, data retention, and deletion. Conversely, a single control such as change management may support multiple requirements on security, integrity, audit trails, and continuity.

The mapping matrix helps identify:

- Which obligations lack controls.
- Which controls lack owners.
- Which evidence fails to prove an obligation.
- Whether a control is being used to support too many requirements without assessing scope.
- Whether overlapping or conflicting controls exist across units.

## 6. Tracking changes in laws and regulatory requirements

Compliance requirements can change due to new instruments, amendments, regulator guidance, licensing decisions, rulings, contract changes, or changes in operating models. Organizations need a tracking process so they do not depend on an individual stumbling upon new information by chance.

### 6.1. Tracking sources

Sources may include:

- Official portals and statutory databases of government agencies.
- Notices and guidance from sector regulators.
- Instruments or notices sent directly to the legal entity.
- Updates to licenses, operating conditions, and regulatory decisions.
- Change notifications from customers, partners, and vendors.
- Contract addenda, tender requirements, and service commitments.
- Professional bodies or specialist advisory firms, used as signals to verify official sources.

Secondary sources can help detect changes, yet the original instrument, issuing authority, version, and effective date must be verified before updating obligations.

### 6.2. Change management process

1. Gather information on new instruments, clauses, or requirements.
2. Verify source, authority, issuance status, and effective date.
3. Compare against currently recorded requirements to identify additions or changes.
4. Assess applicability to legal entities, activities, data, and contracts.
5. Analyze impact on policies, controls, processes, systems, and resources.
6. Assign owner, actions, deadlines, and priority level.
7. Update the register, related documentation, and guidance.
8. Train or communicate changes to accountable personnel.
9. Collect implementation evidence and verify fulfillment level.

### 6.3. Tracking effective dates and transitions

An instrument may be issued prior to its effective date or have a transition period. Do not apply it mechanically on the publication date, nor wait until the effective date to start preparing. The register must distinguish issue date, effective date, transition deadline, and the milestone by which the organization must complete actions.

If requirements change without complete guidance, record the level of uncertainty, monitor official sources, and seek appropriate counsel. Do not fabricate definitive conclusions when the text is unclear.

## 7. Assessing compliance posture

Compliance assessment is the process of comparing actual status against defined obligations, based on criteria and evidence. Results must indicate the examined scope, timing, methodology, and limitations.

### 7.1. Commonly used statuses

| Status | Meaning |
|---|---|
| Compliant | Sufficient evidence exists showing the requirement is met within the assessment scope and period |
| Partially compliant | Some components have been implemented, yet gaps remain |
| Non-compliant | Evidence indicates the obligation has not been implemented or criteria were violated |
| Not assessed | Insufficient assessment activities have been performed to conclude |
| Undetermined | Applicable scope or interpretation still requires verification |
| Not applicable | Rationale exists showing the requirement does not apply to the assessed scope |

Do not use "compliant" merely because a policy or commitment exists. Execution and evidence must be checked. The "not applicable" status requires rationale, a confirmer, and a review date.

### 7.2. Assessment evidence

Evidence may include:

- Approved policies, processes, and guidelines.
- System configurations, logs, and monitoring reports.
- Access provisioning, approval, and review records.
- Contracts, addenda, vendor assessments, and meeting minutes.
- Training records, attendance confirmations, and awareness checks.
- Incident records, notifications, reports, and handling timestamps.
- Test results, audits, impact assessments, and recovery tests.
- Records of handling data subject or customer requests if relevant.

Evidence must match the right source, scope, timeframe, and version. A summary report can support assessment, yet it is necessary to know where the data originates, whether it covers the entire population, and whether it was verified.

### 7.3. Sampling and limits of conclusions

When assessing a high volume of transactions, sampling may be used per an appropriate methodology. Population, unit, time period, selection method, sample size, and criteria must be defined. If a sample is judgmental/purposive, do not automatically extrapolate the deviation rate to the entire population.

For obligations with strict deadlines or high consequences, it may be necessary to inspect all in-scope events, such as all incidents identified as requiring notification during the period. Sampling must not omit reporting obligations or urgent actions.

### 7.4. Distinguishing missing evidence from violations

Failing to find evidence does not always mean the obligation was definitely not executed, yet the organization also cannot claim compliance when it cannot prove it. Investigate the source, search for reliable alternative evidence, and record conclusions clearly.

For example, a training session may have occurred without an attendance list or confirmation results. The assessment team should verify through other sources if available; at the same time, record a weakness in evidence retention if governance requirements demand proving the training.

## 8. Handling compliance gaps and violations

When an unmet requirement is detected, the organization must assess urgency, scope, root cause, and consequences. Do not simply update the status to "non-compliant" and leave it there.

### 8.1. Handling process

1. **Record:** identify the obligation, clause, scope, event, and evidence.
2. **Verify:** check the interpretation, applicability, and actual facts.
3. **Assess impact:** identify affected data, customers, operations, reporting obligations, and legal risks.
4. **Immediate response:** halt improper behavior, protect data, restrict access, or notify per requirements when needed.
5. **Notify and escalate:** report to legal, compliance, leadership, or competent authorities per applicable processes and deadlines.
6. **Root cause analysis:** examine people, processes, technology, vendors, and governance.
7. **Build remediation plan:** state actions, owners, deadlines, resources, and completion evidence.
8. **Verify effectiveness:** check whether remediation addressed the cause and prevents recurrence.
9. **Update records:** adjust the register, risk assessments, and governance reports.

### 8.2. Distinguishing remediation from risk acceptance

An organization may accept certain residual risks per its appetite and authority. However, a risk acceptance decision does not automatically waive mandatory legal obligations. If a legal requirement or licensing condition is mandatory, the organization cannot simply approve internally to bypass that obligation.

For contractual obligations, examine clauses, amendment mechanisms, waivers, or agreements with the counterparty per proper authority and process. Do not treat silence from a customer or vendor as consent to alter obligations.

### 8.3. CAPA and recurrence prevention

CAPA (Corrective and Preventive Action) helps manage corrective and preventive actions. Actions must address root causes, not merely fix symptoms. For example, if the organization notified an incident late because it lacked a focal point identifying obligations per contract, solutions might include building an obligations catalog, setting up deadline timers, assigning backup personnel, and exercising the process.

Each action requires an owner, deadline, evidence, and verifier. Close an action only when there is basis showing the outcome is achieved and effectiveness has been checked.

## 9. Linking compliance with information security risk management

Non-compliance can create legal, financial, operational, contractual, and reputational consequences. Conversely, meeting minimum requirements does not necessarily eliminate all information security risks. Therefore, obligations and risks must be managed as two connected perspectives.

### 9.1. Compliance risk scenarios

A scenario can be described as:

**Due to [cause/condition], the organization may [fail to perform obligation or incur violation], leading to [legal, financial, operational, or contractual consequences] and impacting [objectives].**

Example:

> Due to the contract catalog not being linked with the incident response process, the operations team may fail to recognize differing notification deadlines across customers, leading to late notifications under one or more contracts and resulting in disputes, handling costs, or erosion of trust.

This scenario can be analyzed by causes, events, consequences, existing controls, and residual risk. It also shows why contract management and response processes must coordinate.

### 9.2. Integrating with the risk register

The risk register should reference related obligation IDs when a risk could cause the organization to violate a requirement. The obligations register should also reference risk IDs when compliance gaps increase risk.

This linkage helps:

- Prioritize treating obligations with high consequences.
- Identify new risks when requirements change.
- Avoid evaluating a control solely from a technical angle.
- Track the impact of audit findings on obligations.
- Report to leadership on both fulfillment status and residual risk.

### 9.3. Incorporating obligations into appetite and decisions

Risk appetite can define the level of risk the organization is willing to maintain, yet it does not replace legal limits. When assessing risk, distinguish:

- Residual risk that may be considered for acceptance per authority.
- Mandatory obligations that must be performed.
- Contractual obligations that can be changed only with valid agreement.
- Voluntary recommendations or standards the organization has committed to adopt.

This distinction helps avoid risk acceptance decisions exceeding authority or creating the misconception that the organization can waive mandatory obligations via internal approval.

## 10. Practical example: data protection requirements in an online service

An enterprise provides an online platform collecting account details, contact details, and transaction history. Data is stored on cloud infrastructure and part is shared with a notification vendor. The enterprise wants to establish management of legal, contractual, and control requirements.

### 10.1. Identifying sources and scope

The responsible team lists potentially applicable sources:

- Personal data and information security regulations relevant to the legal entity, activities, and data types.
- Sector regulatory requirements if the service falls under regulated scope.
- Customer contract clauses on data protection and incident notification.
- Data processing agreements with vendors.
- Internal policies on data classification, access, retention, and deletion.

The team must verify original texts, applicable scope, the enterprise's role in data processing, and cross-border conditions if any. This list is a starting point for review, not a conclusion that all sources definitely apply.

### 10.2. Translating obligations into activities

| Topic | Obligation to identify | Controls that can be designed | Evidence |
|---|---|---|---|
| Processing purpose | Identify and limit purposes per applicable basis | Manage purpose catalog and change approvals | Purpose records, approvals, related notices |
| Access rights | Limit access to persons based on duties | Provisioning, authentication, reviews, and revocation | Requests, logs, review reports |
| Vendors | Manage data processing and protection per agreement | Due diligence, clauses, access limits, and monitoring | Contracts, assessments, access logs |
| Incidents | Perform notification per applicable deadlines and conditions | Triage, confirmation, escalation, and notification approval | Incident records, timelines, notifications |
| Retention and deletion | Execute per defined periods and purposes | Retention schedule, deletion process, and exception checks | Configurations, deletion logs, verification minutes |

### 10.3. Assessing gaps

During review, the team discovers contracts with two customers specify different incident notification deadlines, yet the current response process has only one generic timeframe. The gap lies not in lacking an alerting tool, but in not having translated contractual obligations into coordination rules.

Actions may include building a per-contract deadline catalog, linking customers to services, identifying accountable persons, establishing escalation mechanisms, and testing scenarios. After deployment, the team inspects several exercise or actual incident records to verify deadlines are recognized and handled properly.

### 10.4. Governance outcomes

Results must be updated in the obligations register, risk register, and control records. Leadership can track which requirements are met, which have gaps, which risks have high impact, who is accountable, and when actions must be completed.

## 11. Compliance reporting and monitoring

Compliance reporting must help recipients understand important obligations, fulfillment status, and decisions needed. Do not report only an overall compliance rate without stating the calculation method, scope, and severity of gaps.

### 11.1. Report content

- Number and types of obligations in scope.
- New, amended, or upcoming effective obligations.
- Fulfillment status by group and owner.
- Gaps or violations, impact levels, and deadlines.
- Corrective actions overdue or at risk of delay.
- Obligations needing decisions, resources, or escalation.
- Audit and assessment results, and incomplete evidence.
- Residual compliance risks and changing trends.

### 11.2. Tracking metrics

| Metric | Meaning | Notes |
|---|---|---|
| Percentage of obligations with owners | Level of responsibility assignment | Having an owner does not equate to the obligation being met |
| Percentage of obligations reviewed in period | Currency of the register | Review criteria and scope must be defined |
| Number of requirements approaching due dates | Ability to spot actions needing preparation | Must link to actual deadlines and assignees |
| Number of open severe gaps | Level of issues needing leadership attention | Must classify severity and duration |
| On-time corrective action rate | Effectiveness of handling findings | Do not measure closure alone; effectiveness must be verified |
| Number of requirement changes unassessed for impact | Backlog of the change management process | Age and importance must be determined |

Each metric requires a definition, data source, owner, frequency, threshold, and action when thresholds are breached. Aggregate metrics should not obscure a single violation with severe consequences.

### 11.3. Incident reporting and notification obligations

When an incident occurs, the organization must identify early any obligations that may arise: notifying regulators, customers, data subjects, partners, or insurers per applicable conditions. Deadlines, content, and recipients may vary by law, sector, and contract.

The response process should include consulting legal/compliance, establishing timelines, preserving evidence, and approving notification content. Do not wait until the technical investigation is complete to consider obligations; obligations must be assessed in parallel with incident handling per applicable processes and regulations.

## 12. Common errors when managing compliance requirements

| Error | Consequence | How to mitigate |
|---|---|---|
| Saving only document titles | Unknown specific clauses and obligations | Record clauses, scope, and required actions |
| Treating all standards as law | Confusing binding force and priority | Classify sources and applicability basis |
| Failing to determine applicability | Over-applying or omitting requirements | Analyze legal entities, activities, data, and locations |
| Relying solely on summaries | May miss exceptions, conditions, or amendments | Check original texts and authoritative sources |
| Having no owner | Obligations are not translated into operations | Assign roles and accountable persons |
| Using policies as sole evidence | Fails to prove execution | Collect operational evidence and check effectiveness |
| Not tracking changes | Register and controls become outdated | Establish sources, frequency, and tracking focal points |
| Not linking contracts to processes | Missing deadlines or specific commitments | Map clauses to services and owners |
| Treating outsourcing as full responsibility transfer | Failing to monitor vendor obligations | Define remaining responsibilities and inspection rights |
| Treating risk acceptance as obligation waiver | May continue violating mandatory requirements | Distinguish mandatory obligations from residual risk |
| Closing actions without verification | Violations may recur | Check evidence and effectiveness after remediation |
| Reporting percentages without context | Leadership does not see severe issues | Report scope, severity, deadlines, and exceptions |

## 13. Practical process for managing requirements

An operational process may include:

1. **Define context:** legal entities, locations, industry, products, data, and dependencies.
2. **Collect sources:** legal instruments, regulatory requirements, licenses, contracts, standards, and policies.
3. **Verify applicability:** cross-check subjects, scope, conditions, versions, and effective dates.
4. **Extract obligations:** identify subject, action, object, deadline, and evidence.
5. **Record in register:** assign ID, owner, scope, and status.
6. **Map controls:** link obligations to objectives, activities, and evidence.
7. **Assess gaps:** check design, deployment, and effectiveness.
8. **Remediate:** assign actions, deadlines, resources, and verifiers.
9. **Track changes:** monitor authoritative sources and update requirements.
10. **Report:** provide status, issues, risks, and needed decisions to leadership.

## 14. Self-check

### Question 1

An enterprise voluntarily adopts an information security standard. When can requirements in the standard become obligations the enterprise must manage as a commitment?

**Hint:** when the standard is incorporated into contracts, certification conditions, licenses, customer commitments, or approved internal policies. Scope, version, and actually committed clauses must be identified.

### Question 2

A company hires a vendor to process customer data. Why must the company still track data protection obligations and the vendor's controls?

**Hint:** outsourcing does not automatically transfer all responsibility. The company must identify its legal role, direct obligations, contractual clauses, access scope, vendor controls, and monitoring evidence.

### Question 3

The obligations register marks "compliant" because the organization has a data protection policy. Why is this conclusion insufficiently substantiated?

**Hint:** a policy only demonstrates requirements at the governance level. It is necessary to check whether controls are deployed and operating, whether data is processed within scope, how access is granted, and what evidence proves it.

### Question 4

A contract has an incident notification deadline shorter than the internal process. How should the organization handle this?

**Hint:** verify the clause and contract scope, assess applicable deadlines, update coordination processes, assign focal points, and test capability to meet it. Do not assume internal processes supersede contractual commitments.

### Practical exercise

Choose a hypothetical service such as an HR platform, e-commerce, or data storage service. Draft part of an obligations register:

| Content | Requirement |
|---|---|
| Context | State legal entity, location, activities, data, and dependencies |
| Sources | Select at least three different source types, e.g., law, contract, and policy |
| Applicability | Record applicability conditions and rationale needing verification |
| Obligation | Write specific action, object, and deadline if any |
| Owner | Assign accountable role |
| Controls | Propose control activities to meet the obligation |
| Evidence | State records that can prove execution |
| Assessment | Define verification method and current status |
| Changes | State sources and how updates are tracked |

After completing, check whether another person can trace from the obligation to its source, owner, controls, and evidence. If not, supplement the information or flag unverified sections.

## Takeaways

Legal and regulatory requirements define obligations an organization must meet within applicable scope. To manage effectively, distinguish legal sources, regulatory requirements, licenses, contracts, standards, and policies; verify applicability; translate clauses into obligations with owners, controls, and evidence; track changes; assess gaps; and handle violations. Compliance must be integrated with information security risk governance, vendor management, auditing, and leadership reporting. Internal decisions on risk acceptance do not automatically waive mandatory obligations.
