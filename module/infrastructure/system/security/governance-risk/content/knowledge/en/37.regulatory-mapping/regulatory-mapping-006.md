# Industry-specific requirements

Industry-specific requirements are legal obligations, regulatory authority rules, licensing conditions, specialized standards, and binding commitments that apply to an organization because of its business sector, service type, customer base, processed data, or geographic footprint. Regulatory mapping is the process of identifying relevant requirements, interpreting them into specific obligations, and mapping them to risks, policies, controls, owners, and evidence so the organization can execute and demonstrate fulfillment.

An organization operating across multiple sectors or delivering multiple services may be subject to several requirement sets at once. For instance, an online payment platform may face requirements related to payment operations, personal data protection, information system security, fraud prevention, partner bank contracts, and service commitments. Not every requirement applies to every legal entity or every system. The exact subject, activity, data, location, timeframe, and triggering conditions of each obligation must be determined.

In the **SECURITY_GOVERNANCE_RISK** module, regulatory mapping helps an enterprise connect external requirements with information security risk governance: knowing which requirements must be met, which risks arise if unmet, which controls must be deployed, who is accountable, and what evidence demonstrates execution. This forms the basis for compliance planning, gap assessment, regulatory change handling, and delivering reliable reporting to leadership, partners, and auditors.

## 1. Why do industry-specific requirements matter?

Different industries carry different business models, data sensitivity levels, societal impact, and operational risks. Consequently, regulatory requirements are often tailored to the characteristics of a sector or service type.

For example:

- financial institutions may have to satisfy requirements on technology risk management, continuity, customer information protection, and service vendor oversight;
- healthcare organizations may have to protect health records, control access, and ensure availability of care-delivery systems;
- telecommunications providers may have to manage network security, subscriber data, and service continuity;
- e-commerce platforms may have to manage user data, transactions, fraud, and consumer responsibilities;
- cloud service providers may have to meet enterprise customer requirements on contracts, security, resilience, and access control.

These are commonly encountered topic groups, not assertions that every organization in a sector is bound by identical clauses. Actual scope must be verified by legal entity, license, activity, data type, location, and regulations currently in force.

Regulatory mapping helps:

- identify genuinely applicable obligations and avoid omissions;
- distinguish mandatory obligations from voluntary standards or practices;
- convert lengthy texts into assignable, testable requirements;
- prevent different units from interpreting the same requirement inconsistently;
- discover where one control can satisfy multiple obligations;
- identify gaps, exceptions, and compliance risks;
- prioritize resources by materiality and deadlines;
- monitor regulatory changes before they disrupt operations;
- create a traceable trail from regulatory sources to execution evidence.

## 2. Distinguishing requirement source types

Not every document called a "standard," "framework," or "requirement" carries identical binding force. Record the source, applicability basis, and consequences of non-fulfillment.

| Source type | Characteristics | Examples |
|---|---|---|
| Laws and legal instruments | Mandatory obligations within regulated scope | Statutes, decrees, circulars, normative decisions, and implementing rules |
| Regulator rules / requirements | Obligations or applicable guidance for subjects under authority | Sector rules, reporting mandates, directives, or supervisory notices |
| Licenses and operating conditions | Conditions the organization must maintain to remain permitted to operate/deliver services | Licensing conditions, technical conditions, or capability maintenance requirements |
| Contracts and SLAs | Obligations agreed with customers, partners, or vendors | Confidentiality commitments, incident notification times, RTO/RPO, inspection rights |
| Standards / certifications | May be voluntary, contractually referenced, or become mandatory via applicability mechanisms | ISO/IEC 27001, PCI DSS, or other sector standards |
| Professional / association codes | Member mandates or professional benchmarks depending on participation mechanism | Professional codes, association rules |
| Internal policies | Rules issued and approved by the organization itself | Information security policy, access management procedures |
| Public commitments | Commitments to customers or the public that may create legal or contractual obligations | Privacy statements, security and service-level commitments |

### 2.1. Determining binding force

For each source, answer:

- is the source authoritative or issued by a competent party;
- does the organization fall under the covered subjects;
- is the text effective during the assessment period;
- is the clause mandatory or merely advisory;
- is the obligation incorporated into a license, contract, or commitment;
- are there conditions, exceptions, thresholds, or transition periods;
- which authority holds power to interpret or supervise.

A technical standard may not be legally mandatory, yet become a contractual obligation if required by customers and committed to by the organization. Conversely, holding a certification does not automatically prove all sector legal obligations are satisfied.

### 2.2. Do not use one simple hierarchy for every case

When two sources specify differing requirements, do not automatically pick the one with a "higher-sounding" title or stricter clause. Determine applicability scope, authority, effective dates, relationships between instruments, specific vs. general clauses, and conflict resolution rules. Unclear legal questions must be escalated to Legal or competent specialists.

## 3. Determining whether a requirement applies to the organization

A requirement should enter the applicable obligations catalog only when grounds show the organization, activity, or data falls within its scope. Registered industry codes alone are often insufficient to determine all obligations.

### 3.1. Dimensions to consider

| Applicability dimension | Question |
|---|---|
| Legal entity | Which legal entity delivers services or signs contracts? |
| Role | Is the organization data controller, processor, vendor, intermediary, or outsourced unit? |
| Activity | Which activities does the organization perform, and are licenses/registrations required? |
| Product / service | Which services fall within regulatory scope? |
| Data | Does it process personal data, health data, financial data, identity data, or critical data? |
| Customer | Are customers individuals, enterprises, government agencies, or regulated entities? |
| Geography | Where are operations, data, users, servers, and vendors located? |
| Systems | Which systems store, transmit, process, or administer in-scope data? |
| Scale / thresholds | Are there conditions on user counts, transaction values, size, or materiality? |
| Timing | From when does the obligation apply, and are there transition periods or reporting deadlines? |

### 3.2. Determining role in the service chain

An organization may hold multiple roles in the same chain. For example, a technology platform may act as a data processor for enterprise customers in one service, yet decide processing purposes for user data in another service. Obligations must be determined by specific activity and role rather than applying one blanket label across the enterprise.

### 3.3. Recording non-applicability rationale

If a requirement is assessed as not applicable, record:

- the applicability conditions in the text;
- facts and evidence showing the conditions are absent;
- legal entity, service, and period assessed;
- reviewer and approver of the conclusion;
- triggers requiring the conclusion to be revisited.

Do not delete a requirement from the catalog merely because no related activity exists today. Retain a "not applicable" or "pending confirmation" status for re-review if products, customers, or territories change.

## 4. Source lookup and document verification

Regulatory mapping must rely on authoritative sources and accurate versions. Consultant summaries, promotional articles, or training materials may help orient teams, yet should not be the sole basis for concluding obligations.

Preferred sources depending on jurisdiction:

- official gazettes and official statutory databases;
- portals of legislatures, governments, and ministries/sectors;
- websites of sector regulatory authorities;
- licensing authorities and supervisory bodies;
- official texts, decisions, or guidance sent directly to the organization;
- signed contracts, addenda, and approved SLAs;
- official standards from issuing bodies or certification schemes;
- organization-approved legal opinions and specialist analyses.

### 4.1. Metadata to record for each source

- document title and code;
- issuing authority;
- issue date and effective date;
- version, amendment, or superseding text;
- relevant articles, clauses, sections, or paragraphs;
- official source URL and access date;
- validity status at assessment date;
- relationships to guidance, amending, or transitional instruments;
- verifier and interpretation approver.

### 4.2. Tracking amendments and consolidated texts

An instrument may have been amended, supplemented, superseded, or partially repealed. Check history and related texts. Consolidated texts are convenient to read, yet references to authoritative enacting and amending instruments should still be retained.

### 4.3. Handling language and terminology

Texts may use specialized legal or technical terms. Do not translate or abbreviate in ways that alter obligations. If using translations, record original text, translation source, and confirmer. Terms like "must," "shall," "may," "within [timeframe]," "except where," and "upon request" can create material differences.

## 5. Translating clauses into verifiable obligations

Legal texts often pack multiple elements into one clause: subjects, actions, deadlines, conditions, exceptions, and reporting recipients. Regulatory mapping must break content into atomic obligations so responsibilities can be assigned and tested.

### 5.1. Structure of an obligation

An obligation can be expressed as:

**Accountable subject + mandatory action + object/scope + triggering condition + deadline/frequency + outcome to retain or report.**

Illustrative example:

"The service-operating unit must log and retain privileged access trails for in-scope systems, ensuring retrievability during investigations and retention for the prescribed duration."

When decomposing obligations, determine:

- who must execute;
- what must be done;
- which assets, data, or activities apply;
- when or at what frequency;
- completion deadline;
- exceptions and conditions;
- whom to notify;
- what evidence to retain.

### 5.2. Splitting long clauses into multiple requirements

A clause may simultaneously mandate access control, logging, incident notification, and record preservation. Do not create one generic row "comply with Clause X" if elements have different owners, controls, and evidence.

Each obligation must retain a reference to the original clause so readers can return to the text and understand full context.

### 5.3. Writing verifiable requirements

Requirements must be specific enough to determine pass or fail from evidence. Avoid vague phrasing like "ensure appropriate security" without specifying target outcomes or test criteria.

Examples:

| Insufficiently clear description | Testable phrasing |
|---|---|
| Manage access securely | Access to in-scope systems must be granted upon approval, restricted to job duties, and reviewed at a defined frequency |
| Protect data | Data in defined classification categories must be protected during storage/transit using approved measures |
| Respond to incidents promptly | Incidents meeting notification thresholds must be triaged and reported to the right point of contact within the applicable timeframe |
| Manage vendors | Vendors with access to or processing in-scope data must undergo due diligence, approval, and risk-based monitoring |

Do not invent deadlines, thresholds, or technical measures and attribute them to the text if the source does not specify them. If the organization sets internal criteria to demonstrate compliance, distinguish internal implementation criteria from the wording of the original obligation.

## 6. Regulatory mapping from source to evidence

A complete map must support bidirectional traceability: from clause to controls and evidence, as well as from a control to all obligations it supports.

~~~mermaid
flowchart TD
    A[Legal / contractual / standard source] --> B[Clause and applicability scope]
    B --> C[Atomic obligation]
    C --> D[Related legal entity / service / asset]
    D --> E[Risk if unmet]
    E --> F[Control objective and control]
    F --> G[Owner and process]
    G --> H[Evidence and test method]
    H --> I[Status / gap assessment]
    I --> J[Action, deadline, and monitoring]
    J --> K[Review when regulation changes]
    K --> B
~~~

### 6.1. Mapping obligations to risks

For each obligation, identify what could happen if unmet:

- penalties or operational restrictions;
- license revocation or failure to meet business conditions;
- contract or SLA breach;
- data exposure, loss, or improper processing;
- service disruption;
- complaints, disputes, or loss of trust;
- investigation, remediation, and reporting costs;
- impact on customers, partners, or stakeholders.

Risks must reflect real context and severity rather than repeating clause names. One obligation can create multiple risk scenarios, and one risk scenario can involve multiple obligations.

### 6.2. Mapping obligations to controls

One control can support multiple obligations. For example, identity management can support access restriction, accountability, data protection, and vendor access requirements. Conversely, one obligation may need multiple coordinated controls such as policies, technical configurations, approvals, monitoring, and exception handling.

Do not mark "fulfilled" merely because a control name sounds like the obligation. Check content, scope, owner, and actual effectiveness.

### 6.3. Mapping controls to evidence

For each control, define:

- design evidence;
- implementation evidence;
- operating evidence within the period;
- generation source and owner;
- scope, timeframe, and sampling method;
- evaluation criteria and reviewer;
- storage location and retention duration.

A policy proves a rule was issued, yet does not prove staff follow it. A point-in-time configuration screenshot does not prove a control held across the entire period.

## 7. Obligation maps and the regulatory obligations register

Organizations should maintain a structured data source to manage obligations. Titles may include Regulatory Obligations Register, Compliance Obligations Register, or Legal and Regulatory Register.

### 7.1. Recommended data fields

| Field | Content |
|---|---|
| Obligation ID | Unique identifier |
| Source ID | Identifier of legal, contractual, or standard source |
| Source title | Document name and issuing authority |
| Version/status | Version and validity status |
| Clause reference | Article, clause, section, or paragraph |
| Obligation text | Interpreted obligation content |
| Binding nature | Mandatory, contractual, voluntary standard, or internal policy |
| Applicability rationale | Reason for applicable or not applicable |
| Legal entity | Bound legal entity |
| Business/service | Activity, product, or service |
| Data/system | Involved data, systems, and assets |
| Jurisdiction | Jurisdiction, location, or market |
| Effective date | Date validity begins |
| Deadline/frequency | Deadline, cycle, or trigger |
| Risk ID | Related risk |
| Control ID | Control supporting fulfillment |
| Control owner | Person accountable for the control |
| Evidence reference | Evidence and storage location |
| Status | Fulfillment assessment status |
| Gap/action | Gap, action, and deadline |
| Reviewer/approver | Interpretation reviewer and approver |
| Last reviewed/next review | Review date and next cycle |

### 7.2. Applicability and fulfillment statuses

Separate applicability status from compliance status. For example:

**Applicability status**

- Applicable: confirmed as applying;
- Not applicable: rationale confirms out of scope;
- Pending assessment: scope under verification;
- Trigger-based: applies only when a defined condition or event occurs.

**Compliance status**

- Compliant: sufficient and appropriate evidence for assessed scope;
- Partially compliant: part of requirement met, gaps remain;
- Non-compliant: evidence shows failure to fulfill;
- Not assessed: assessment not yet conducted;
- Evidence insufficient: insufficient evidence to conclude;
- Remediation in progress: remediation actions underway.

"Missing evidence" does not equal "non-compliant" in all cases, nor can it be treated as "compliant." Precisely record the uncertainty level and verification action.

### 7.3. Sample obligation record

~~~text
Obligation ID:
Source ID / document title:
Issuing authority:
Version / validity status:
Referenced clause:
Obligation content:
Binding nature:
Legal entity / role:
Activity / service:
Data / system:
Jurisdiction / location:
Applicability rationale:
Effective date:
Deadline / frequency / trigger:
Risk ID:
Control ID:
Control owner:
Evidence reference:
Applicability status:
Compliance status:
Gap:
Action / assignee / due date:
Reviewer / approver:
Last reviewed / next review date:
~~~

## 8. Requirements across selected industry groups

The examples below describe topic groups commonly needing review during mapping. They are not exhaustive lists and do not assert that every organization in an industry faces identical rules. Verify against jurisdiction, licenses, services, data, and operating model.

### 8.1. Finance, banking, and payments

Topics commonly examined:

- technology and information security risk governance;
- access management and privileged accounts;
- customer data protection and business confidentiality;
- outsourcing and technology vendor management;
- incident management, reporting, and regulator coordination;
- continuity, contingency, and recovery;
- transaction control, fraud, and data integrity;
- record retention and retrievability;
- segregation of duties and change control.

For card payment activities, industry standards or contractual card-data protection rules may arise. Applicability scope depends on role in the payment chain, data processed, and agreements with payment organizations.

### 8.2. Healthcare

Topics commonly examined:

- security and privacy of health records;
- patient and practitioner identity authentication;
- access control by role and care need;
- logging record access and modifications;
- integrity and availability of clinical data;
- data sharing between healthcare facilities and partners;
- management of connected medical devices and specialized software;
- backup, recovery, and continuity of care;
- retention, destruction, and provision of records under applicable obligations.

A healthcare facility may concurrently face requirements on personal data, clinical records, medical devices, operating licenses, and vendor contracts. Map per activity and data type.

### 8.3. Telecommunications and network services

Topics commonly examined:

- protection of network infrastructure and control systems;
- subscriber data and location data management;
- management of technical staff access and activities;
- incident monitoring, detection, and response;
- network continuity and resilience;
- configuration and equipment change management;
- interconnection and vendor management;
- notification, retention, or coordination obligations under applicable rules.

### 8.4. E-commerce, digital platforms, and online services

Topics commonly examined:

- transparent service and terms information;
- user data protection;
- account protection, transaction security, and anti-fraud;
- handling user complaints and requests;
- managing merchants, partners, and integrations;
- audit trails for transactions and changes;
- controls over advertising, content, or platform functions if regulated;
- incident handling and notification under applicable obligations.

### 8.5. Cloud, data centers, and IT services

Topics commonly examined:

- responsibility delineation between provider and customer;
- administrative access control and tenant isolation;
- data protection at rest, in transit, and in processing;
- data location and cross-border transfers if applicable;
- subprocessor and supply chain management;
- logging, monitoring, and incident notification;
- backup, disaster recovery, and continuity;
- audit rights, evidence provision, and investigation support;
- data export, deletion, and service exit.

### 8.6. Critical infrastructure and industrial manufacturing

Topics commonly examined:

- industrial control system and OT security;
- IT/OT segmentation and remote access management;
- change management, patching, and legacy equipment;
- operational safety and continuity of operations;
- management of maintenance vendors and connected equipment;
- detection, response, and recovery;
- physical and environmental access controls;
- coordination among information security, occupational safety, and operations.

## 9. Handling multiple concurrent requirements

One service may face multiple obligations from laws, regulators, contracts, and standards. Map relationships among them rather than creating disconnected standalone lists.

### 9.1. One control satisfying multiple obligations

For instance, an access management process can support multiple obligations for data protection, accountability, vendor management, and system security. One Control ID may map to multiple Obligation IDs, provided the control is verified to meet every obligation's scope and conditions.

### 9.2. One obligation requiring multiple controls

An incident management requirement may need:

- incident policy and classification;
- detection and logging tools;
- coordination and escalation procedures;
- Legal/Compliance points of contact;
- notification procedures;
- evidence preservation;
- exercises and post-incident reviews.

Do not mark a single control as fulfilling the whole obligation if other components are not yet deployed.

### 9.3. Differing or seemingly conflicting requirements

When two requirements differ in deadlines, scope, or handling:

1. verify both sources and active status;
2. check whether they apply to the same legal entity, activity, and data;
3. determine which requirement is mandatory, contractual, or voluntary;
4. examine specific clauses, exceptions, and transitions;
5. assess whether both can be satisfied concurrently;
6. consult Legal or qualified specialists;
7. record conclusion, rationale, and approver.

Do not arbitrarily pick the less strict requirement to cut costs. Likewise, do not blindly apply the strictest interpretation if doing so alters legal obligations or conflicts with another requirement.

### 9.4. Avoiding control duplication

If multiple obligations are met by one control, maintain one standardized control description and link it to those obligations. This cuts duplication without dropping specific evidence or criteria required by each obligation.

## 10. Assessing compliance gaps

After mapping, evaluate fulfillment for each obligation. Assessments should rely on evidence rather than owner self-attestation alone.

### 10.1. Assessment questions

- is the obligation accurately understood and applied;
- do policies/procedures reflect the requirement;
- is the control properly designed;
- is the control deployed across the full scope;
- did the control operate during the period;
- is evidence sufficient, appropriate, and traceable;
- are exceptions approved and tracked;
- are there unmet reporting mandates or deadlines;
- have vendors and related parties been considered.

### 10.2. Gap classification

| Gap type | Description | Example |
|---|---|---|
| No control | No control exists supporting the obligation | No process for handling data requests |
| Design gap | Control exists, yet design fails to cover requirement | Process covers employees only, excluding vendors |
| Implementation gap | Design is sound, yet deployment is incomplete | Logging not configured on some in-scope systems |
| Operating gap | Deployed, yet does not operate consistently | Access reviews skipped in some cycles |
| Evidence gap | Insufficient evidence to conclude | Approvals or test results not retained |
| Ownership gap | No clear owner | No unit assigned reporting accountability |
| Change gap | Not updated for new regulations | Process still uses old deadline after requirement changed |

### 10.3. Prioritization

Remediation priority may consider:

- mandatory nature and legal consequences;
- deadlines or effective dates;
- impact on data and services;
- likelihood and severity of impact;
- number of affected legal entities, customers, and systems;
- propagation or concentration potential;
- extent of missing controls and duration exposed;
- evidence reliability and uncertainty;
- remediation capacity, timeline, and cost.

Do not prioritize solely by qualitative risk scores. A reporting obligation with a fixed deadline may require immediate action even when technical risk is rated low.

## 11. Governing regulatory changes

Regulatory mapping is not a one-time exercise. New texts, amendments, guidance, supervisory decisions, license changes, or contracts can alter obligations.

### 11.1. Change detection sources

- monitoring official gazettes and issuing authority portals;
- subscribing to regulator alerts;
- updates from industry associations;
- legal counsel and specialist units;
- notices from customers, partner banks, or vendors;
- contract reviews and service renewals;
- audits, inspections, and regulator inquiries;
- changes in business models, products, data, or geography.

### 11.2. Change management workflow

~~~mermaid
flowchart TD
    A[Detect text / change] --> B[Verify source and validity]
    B --> C[Analyze subjects and applicability scope]
    C --> D[Split obligations and deadlines]
    D --> E[Assess impact on risks / controls]
    E --> F[Assign owner and plan]
    F --> G[Deploy and collect evidence]
    G --> H[Check fulfillment level]
    H --> I[Update register and report]
    I --> J[Monitor subsequent changes]
~~~

### 11.3. Managing deadlines

For each change, record:

- issue date;
- effective date;
- transition period;
- deadline to complete actions;
- reporting or notification date;
- internal review date;
- prerequisite dependencies.

If a regulation takes effect in the future, plan early rather than discovering unpreparedness on the effective date.

### 11.4. Impact assessment

When regulations change, identify which clauses are new, modified, repealed, or replaced; which legal entities and services are affected; and which policies, systems, contracts, training, and evidence need updates. Do not send generic alerts without assigning specific owners and actions.

## 12. Roles and responsibilities in regulatory mapping

| Role | Responsibilities |
|---|---|
| Board / Executive management | Set compliance expectations, oversee risks, and allocate resources |
| Legal | Verify sources, interpret laws, assess scope, and advise on conflicts |
| Compliance | Maintain obligations, track changes, coordinate assessments, and report |
| CISO / Information security | Map info-sec obligations to policies, controls, and evidence |
| Risk management / GRC | Link obligations to risk register, appetite, treatment, and aggregation |
| Business / service owner | Confirm operations, data, customers, and applicability scope |
| Control owner | Design, operate, and provide control evidence |
| Procurement / vendor management | Embed obligations into contracts and monitor third parties |
| HR / training | Deliver role-based training and track awareness |
| Internal audit | Independently assess adequacy and effectiveness of mapping/compliance |
| External auditor / assessor | Assess per independent scope, criteria, and agreement |

One person may hold multiple roles in smaller organizations, yet legal interpreters, control owners, evidence confirmers, and risk approvers must remain distinct.

### 12.1. Reference RACI

| Activity | Legal | Compliance / GRC | CISO | Business owner | Control owner | Internal audit |
|---|---|---|---|---|---|---|
| Verify sources and interpret | A/R | C | C | I | I | I |
| Determine applicability scope | A | R | C | C | I | I |
| Split obligations and maintain register | C | A/R | C | C | I | I |
| Map info-sec controls | C | C | A/R | C | R | I |
| Deploy controls | I | C | C | A | R | I |
| Provide evidence | I | C | C | A | R | I |
| Assess compliance | C | A/R | R | C | C | I |
| Independent assessment | I | I | I | I | I | A/R |

This RACI is illustrative only. Adapt to organizational structure, charter, delegations, and legal requirements.

## 13. Regulatory mapping for third parties and supply chains

Some organizational obligations involve outsourced activities. Outsourcing does not automatically remove the organization's responsibility toward customers, data, or regulators.

When mapping vendors, identify:

- which services are outsourced and which data is processed;
- roles of vendors and subcontractors;
- which requirements must go into contracts;
- inspection rights, report receipts, and evidence requests;
- incident notification timelines and investigation coordination;
- data storage locations and transfers;
- access, encryption, retention, and deletion requirements;
- continuity and recovery capabilities;
- support obligations upon regulator or customer requests;
- termination, transition, and data deletion conditions.

### 13.1. Distinguishing organizational obligations from vendor contract obligations

A legal clause may require the organization to control outsourcing. The organization can pass operational requirements into vendor contracts, yet must still oversee execution and evaluate residual risk. Clearly show:

- original organizational obligation;
- obligations translated into contract clauses;
- evidence the vendor must supply;
- controls the organization must still perform;
- accountability if the vendor fails to perform.

### 13.2. Reviewing vendor assurance reports

Certifications or SOC reports can support evaluating certain controls, yet check covered services, locations, periods, exceptions, subcontractors, and complementary user entity controls. Do not treat a vendor's certification as proof that all organizational obligations are met.

## 14. Linking regulatory mapping with risk appetite and risk treatment

Mandatory obligations influence how organizations choose treatment. A risk rated low in likelihood may still tie to an obligation that must be satisfied.

### 14.1. Mandatory obligations are not optional under risk appetite

Risk appetite defines how much risk the organization is willing to accept. It does not authorize bypassing laws, license conditions, or binding contract obligations. If controls do not yet meet requirements, remediate or resolve via valid mechanisms—do not sign a risk acceptance to make a mandatory obligation optional.

### 14.2. Gap treatment

A treatment plan should include:

- related obligation and clause;
- specific gap;
- risk and impact;
- remediation measures;
- interim measures if needed;
- accountable owner;
- resources and deadline;
- completion evidence;
- verifier and approver.

If unable to meet deadlines, consult Legal/Compliance to identify notification obligations, extension mechanisms, or legally permitted options. Never assume regulators will accept delays.

### 14.3. Prioritizing among multiple obligations

Prioritization may consider deadlines, mandatory nature, consequences, impact scope, risk level, dependencies, and implementation time. Obligations with fixed reporting deadlines or license conditions may require action ahead of voluntary improvements.

## 15. Example: mapping industry requirements for an online payment platform

An enterprise provides an online payment platform integrating with banks and transaction processing partners. The platform stores some customer details, processes transaction data, and uses a cloud infrastructure provider.

### 15.1. Determining scope

The mapping team must first clarify:

- which legal entity delivers services and signs contracts;
- the enterprise's role in the payment chain;
- relevant licenses or operating conditions;
- customer data and transaction data processed;
- in-scope systems, environments, and vendors;
- markets and operating locations;
- which partners impose additional contractual requirements.

### 15.2. Illustrative requirement categories

| Requirement category | Items to verify | Potentially related controls |
|---|---|---|
| Technology risk management | Governance, risk assessment, and system monitoring requirements | Risk assessment, risk register, leadership reporting |
| Data protection | Processing, access, storage, and protection obligations for in-scope data | Data classification, encryption, IAM, logging |
| Payment operations | Requirements by role and license in the payment chain | Transaction controls, segregation of duties, reconciliation |
| Incident management | Conditions, contacts, and reporting deadlines | Incident response, escalation, evidence preservation |
| Outsourcing | Vendor and subcontractor management requirements | Due diligence, contracts, monitoring, exit plan |
| Business continuity | Service continuity and recovery requirements | Backup, DR, BCP, exercises |
| Partner commitments | SLAs, notification deadlines, and inspection rights | Contract register, monitoring, audit evidence |

These categories are analytical guides only. Legal must determine actual applicable texts, clauses, and scope before recording obligations.

### 15.3. Sample mapping record

Suppose a partner contract requires notifying incidents affecting transaction data within an agreed timeframe. A record may contain:

- Source: signed service contract and security addendum;
- Clause: incident notification clause;
- Obligation: the accountable unit must evaluate events per contractual definition and notify the partner contact within the prescribed timeframe;
- Applicability: platform-providing entity and transaction-processing systems;
- Risk: delayed notification may breach contract, delay response coordination, and trigger disputes;
- Controls: incident triage procedure, on-call contact, escalation, notification approval;
- Evidence: incident timeline, tickets, triage decision, notification transmission log, and receipt acknowledgment;
- Owner: incident manager and contract point of contact;
- Status: evaluated from incident records and process testing.

### 15.4. Verifying effectiveness

Do not merely verify that the contract is filed. Confirm contact details remain valid, triage properly identifies in-scope events, on-call staff have access to information, and the procedure has been exercised. If real incidents occurred during the period, inspect timelines and notification evidence within permitted scope.

## 16. Example: data requirements in digital health services

An online medical booking and consultation platform processes account details, appointments, and user-provided health data. The service uses a storage vendor and a notification service.

Mapping questions:

- what role does the organization hold for each data processing activity;
- which data is classified as health data or sensitive data under applicable rules;
- are appropriate grounds and notices in place for processing;
- who has access, and is access logged;
- where is data stored, and is it transferred across borders;
- under what clauses do vendors and subcontractors process data;
- when an incident occurs, who classifies it and determines notification obligations;
- under what rules is data retained, exported, and deleted;
- what evidence demonstrates controls operated.

A public privacy policy does not automatically prove every processing activity is compliant. Map each purpose, data category, recipient, retention period, and actual control.

## 17. Tracking metrics and reporting regulatory mapping

Leadership needs to know not only obligation counts, but also applicability status, fulfillment levels, gaps, and upcoming deadlines.

| Metric | Meaning |
|---|---|
| Applicable obligations | Number of obligations determined applicable |
| Applicability pending | Number of obligations awaiting scope verification |
| Mapping coverage | Percentage of obligations linked to risks, controls, and owners |
| Evidence coverage | Percentage of obligations with appropriate evidence references |
| Compliance status | Breakdown across compliant, partial, non-compliant, not assessed, and evidence insufficient |
| Open gaps | Unremediated gaps by severity |
| Overdue actions | Number of overdue actions |
| Upcoming deadlines | Number of obligations due within the upcoming window |
| Regulatory change lead time | Time from change detection to impact assessment |
| Review freshness | Percentage of obligations reviewed on schedule |
| Third-party coverage | Percentage of critical vendors with related obligations mapped |

Do not use a standalone "compliant" percentage as proof of organizational compliance. Metrics must include scope, sample, evidence quality, materiality, and assessment limitations.

### 17.1. Governance report contents

Periodic reports may cover:

- new regulatory changes and impacts;
- critical obligations and owners;
- fulfillment status by industry, legal entity, and service;
- high-risk or near-deadline gaps;
- overdue actions and reasons;
- exception decisions and escalation items;
- vendor dependencies;
- missing or unverified evidence;
- resources and decisions needing leadership support.

## 18. Common mistakes

- **Listing only document names:** failing to extract specific obligations. Convert clauses into atomic obligations.
- **Assuming all sector rules apply:** failing to verify legal entity, license, role, and data. Record applicability rationale.
- **Using summaries only:** may miss amendments or exceptions. Verify authoritative sources.
- **Not verifying validity:** using expired texts or skipping transition periods. Manage versions and effective dates.
- **Equating standards with laws:** treating voluntary certifications as legal mandates or vice versa. Record binding basis.
- **Writing overly generic requirements:** impossible to test pass or fail. Specify subject, action, scope, deadline, and evidence.
- **Mapping only to policies:** failing to link operational controls. Inspect implementation and effectiveness.
- **Marking one control as meeting all obligations:** failing to verify unique conditions. Assess each obligation.
- **Ignoring contracts and commitments:** checking laws only. Include binding contracts, SLAs, and commitments in the register.
- **Not distinguishing entities and services:** applying one enterprise-wide conclusion. Define exact scope.
- **Not managing change:** register rapidly becomes outdated. Establish monitoring sources, owners, and update triggers.
- **Lacking ownership:** obligations exist with nobody accountable. Assign accountability and escalation.
- **Treating missing evidence as compliant:** marked met merely because no finding occurred. Separate evidence insufficient.
- **Using risk acceptance to skip mandatory obligations:** internal decisions do not replace compliance. Consult Legal and resolve validly.
- **Overlooking subcontractors:** mapping direct vendors only. Understand supply chains and data scope.

## 19. Regulatory mapping quality checklist

Before approving an obligations map, the team can check:

1. Are sources authoritative, right version, and currently effective?
2. Are obligations cited to specific clauses?
3. Is binding nature of each source clearly distinguished?
4. Are applicable legal entities, roles, activities, data, systems, and territories identified?
5. Are conditions, exceptions, thresholds, and deadlines recorded?
6. Have long clauses been split into testable obligations?
7. Does each obligation link to risks, controls, and owners?
8. Does evidence prove design, deployment, and operation?
9. Are applicability status and fulfillment status separated?
10. Have contractual, vendor, and subcontractor obligations been examined?
11. Is there a process to detect, analyze, and deploy regulatory changes?
12. Do gaps have assignees, deadlines, and interim measures?
13. Are obligations periodically reviewed and reported?
14. Is there an escalation mechanism when obligations are unmet or conflict?

If a requirement cannot yet be verified, record pending status and assign a handler. Do not infer applicability scope or mark compliant merely to finish the register.

## Conclusion

Industry-specific requirements must be determined from authoritative sources and the scope of legal entities, roles, activities, data, systems, territories, and timeframes. Regulatory mapping turns clauses into specific obligations linked to risks, controls, owners, and evidence, while distinguishing mandatory rules from contracts, standards, and internal policies. When an organization maintains a structured register, evaluates gaps on evidence, manages change, and tracks deadlines, it can govern sector obligations consistently and proactively reduce information security compliance risks.
