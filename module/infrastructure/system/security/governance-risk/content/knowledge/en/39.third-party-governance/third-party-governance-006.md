# Right to audit

Right to audit is a right established in contract or arising from applicable regulations that enables an authorized party to inspect, request information, or verify that a service provider fulfills committed obligations and controls. In third-party governance, this right typically allows customers, authorized auditors, or regulators to assess controls related to services, data, and systems operated by a vendor.

Audit rights may be exercised by reviewing records, requesting independent reports, sending questionnaires, conducting remote assessments, performing on-site inspections, or executing technical procedures within an agreed scope. The appropriate method depends on service criticality, data type, risk level, legal requirements, and practical access feasibility. A clause stating only "the customer has the right to audit" without defining scope, execution methods, access rights, and finding remediation responsibilities can be difficult to exercise when issues arise.

In the **SECURITY_GOVERNANCE_RISK** module, Right to audit is a component of vendor and supply chain governance. It helps the organization verify data protection, access management, monitoring, incident handling, continuity, subcontractors, and other obligations. This right supports residual risk oversight and builds evidence for decisions to continue, require remediation, restrict, or terminate a service.

## 1. Purpose of Right to audit

When outsourcing a service, an organization may delegate certain operational activities while retaining accountability for managing its own risks and obligations. Without verification capability, the customer may have to rely solely on vendor assertions of compliance and control effectiveness.

Right to audit helps:

- verify that the vendor fulfills contractual obligations and information security requirements;
- examine the design, implementation, and operating effectiveness of controls;
- confirm the scope of relevant data, systems, locations, and personnel;
- evaluate subcontractor management and supply chain dependencies;
- verify how the vendor detects, reports, and handles incidents;
- inspect continuity, backups, recovery, and service exit capability;
- gather evidence when incidents, suspected breaches, or critical findings occur;
- support customers and regulators in exercising oversight within permitted scope;
- establish grounds for corrective action, escalation, renewal, or contract termination.

Audit rights do not automatically guarantee a vendor is secure or compliant. Their value depends on enforceability, evidence quality, access scope, assessor competence, and post-audit follow-up.

## 2. Who may hold audit rights?

In a service relationship, audit rights may belong to multiple parties. Customer contractual rights must be distinguished from regulator oversight powers under law.

| Party | Basis of right | Typical objective |
|---|---|---|
| Customer | Service contract, security addendum, data processing agreement | Verify vendor fulfills obligations toward customer's service and data |
| Customer's auditor | Customer authorization and access clauses | Execute audit procedures within assigned scope |
| Regulator | Laws, regulations, licenses, or statutory supervisory authority | Inspect compliance of regulated entities and related parties as permitted by law |
| Independent assessor | Assessment/certification engagement or delegated mandate | Evaluate against agreed criteria, scope, and standards |
| Prime vendor | Subcontract with subcontractor | Verify subcontractor fulfills flow-down obligations in the supply chain |

A vendor may serve multiple customers with different obligations. One customer's rights do not automatically grant access to data, configurations, or confidential information belonging to other customers. Contracts must define mechanisms to protect third-party information while still enabling verification of relevant obligations.

### 2.1. Contractual rights and statutory rights

Contractual rights arise from terms agreed between the parties. Statutory or regulatory rights arise from legal authority and may carry distinct scope, procedures, timelines, and cooperation duties.

Do not assume contractual clauses can restrict a regulator's lawful authority. Conversely, granting a customer contractual audit rights does not grant the customer governmental powers or authority. When a regulatory request arrives, the parties must handle it per law, regulation, and authoritative instructions.

### 2.2. Right to audit vs. right to request information

A right to request information may only permit receiving reports, records, or answers. A broader right to audit may include source verification, interviews, process walkthroughs, or observing operations. Clauses must clarify which rights the customer holds, how they are exercised, and under what circumstances.

## 3. Distinguishing Right to audit from other forms of assurance

Not every piece of vendor-supplied evidence constitutes a direct audit. Different forms carry different value and limitations.

| Form | Description | Value and limitations |
|---|---|---|
| Self-assessment | Vendor self-completes questionnaires or self-evaluates | Fast and easy to deploy, but depends on accuracy and evidence supplied by the vendor |
| Attestation / certification | Certification or attestation against a defined standard/scope | Can demonstrate certain requirements within scope; must verify scope, validity, and exceptions |
| Independent assurance report | Report by an independent assessor, e.g., SOC | Can provide deeper evidence; must read report type, period, systems, and complementary customer controls |
| Remote audit | Remote assessment via records, interviews, demos, and controlled access | Reduces cost and disruption, but relies on data and remote access availability |
| On-site audit | Assessment at vendor sites or facilities | Enables observing processes and deep inspection; requires coordination, safety, security, and clear scope |
| Technical assessment | Configuration checks, technical testing, or data analysis | Useful for technical controls; must be explicitly authorized and scoped to avoid service impact |
| Regulator inspection | Regulator conducts inspection under statutory authority | Scope and authority governed by law, not ordinary commercial customer rights |

### 3.1. Using SOC reports or certifications

An independent report can be an effective way to exercise audit rights when a vendor serves many customers and cannot accommodate frequent on-site audits. However, verify:

- covered services and legal entities;
- inspected locations, systems, and environments;
- reporting period and issue date;
- criteria and control objectives;
- assessor opinion/conclusion;
- exceptions, findings, and management responses;
- complementary controls the customer must implement itself;
- whether subservice organizations are included or carved out;
- significant events after the reporting period end date.

SOC 1 focuses on controls at a service organization relevant to a customer's internal control over financial reporting. SOC 2 examines selected trust services criteria such as security, availability, processing integrity, confidentiality, and privacy within report scope. Do not assume every SOC report covers all information security domains or every customer obligation.

In certain SOC reports, Type 1 evaluates system description and suitability of control design at a point in time; Type 2 evaluates design and operating effectiveness over a period of time. A Type 1 report does not prove controls operated effectively across a period. For Type 2, still inspect the reporting period, exceptions, test results, and customer-side complementary controls.

### 3.2. Independent reports do not fully replace audit rights

An independent report may exclude specific services, locations, subcontractors, or customer-specific requirements. Contracts should allow requesting supplemental information or conducting targeted assessments when reports are insufficient, contain critical findings, or an incident occurs.

## 4. Defining Right to audit scope

Scope must be specific enough so both parties know what can be inspected. If too narrow, the customer cannot verify critical obligations. If too broad, execution may cause disruption, expose other customers' information, or create unnecessary cost.

### 4.1. Service scope

Specify:

- services or products delivered;
- accountable vendor legal entity;
- supporting systems and environments;
- processed customer data;
- operational and support processes;
- storage, processing, and access locations;
- dependent subcontractors or platforms;
- operating period and obligations to verify.

### 4.2. Control scope

Topics commonly included in scope:

- identity and access management;
- privileged accounts and remote access;
- network segmentation and infrastructure protection;
- configuration, change, and vulnerability management;
- encryption, key management, and data protection;
- logging, monitoring, and detection;
- incident response and notification;
- backup, recovery, and business continuity;
- software development, testing, and deployment;
- personnel management and employee access rights;
- subcontractor management;
- data retention, deletion, and return;
- governance, risk assessment, and finding remediation.

### 4.3. Record and system scope

Clauses must specify types of records that may be requested, such as policies, procedures, test reports, logs, tickets, training records, exercise results, assurance reports, and incident files. For sensitive technical data, redacted extracts or read-only access sessions may be used.

### 4.4. Subcontractor scope

If a vendor uses subcontractors to store or process data, support operations, or deliver critical components, audit rights must cover how the prime vendor oversees subcontractors and how the customer can verify that portion of the service.

Customers do not necessarily need to audit every subcontractor directly. Independent reports, flow-down audit rights, control attestations, or targeted assessments may be used. However, fallback mechanisms are needed when evidence is insufficient or a subcontractor poses critical risk.

## 5. Methods of exercising audit rights

Audit rights should permit choosing methods commensurate with risk and inspection objectives.

### 5.1. Requesting records and evidence

Customers may request:

- relevant policies and procedures;
- inventories of services, locations, and subcontractors;
- control reports, certifications, and independent assessments;
- testing and exercise results;
- operational metrics, incidents, and corrective actions;
- evidence of control execution during the period;
- confirmations of material changes and impactful events.

Records must show source, period, scope, and owner. A self-attestation without supporting evidence may be insufficient for critical requirements.

### 5.2. Questionnaires and self-assessments

Questionnaires can screen, classify, or refresh vendor status. Questions should map to specific controls and requirements, requesting supporting documentation for key answers.

Do not treat a completed questionnaire as independent proof that controls operate. For critical services, verify via records, independent reports, or appropriate audit procedures.

### 5.3. Remote audits

Remote audits may include:

- reviewing records via controlled shared repositories;
- interviewing accountable personnel;
- demonstrating workflows or configurations;
- inspecting reports and logs via read-only sessions;
- sampling tickets or records;
- meeting to discuss findings and actions.

Agree on tools, participant identities, access privileges, documentation methods, storage workspace, and whether recording is permitted.

### 5.4. On-site audits

On-site audits may be necessary when:

- service criticality is high;
- remote evidence is insufficient;
- material deviations are suspected;
- serious incidents or breaches occur;
- regulatory or contractual requirements mandate them;
- observing processes, physical facilities, or operational practices is needed.

On-site assessments require advance notice, agenda, participants, safety/security rules, photography/recording controls, and permitted physical access zones.

### 5.5. Technical inspections

Technical inspections may include reviewing configurations, checking authorization rules, analyzing logs, or bounded testing. Penetration testing, vulnerability scanning, or load testing are not automatically permitted solely because a contract contains a Right to audit clause.

Technical methods require explicit authorization, system scope, schedule, impact boundaries, incident contacts, and emergency stop procedures. In multi-tenant services, avoid any testing that could expose data or impact other tenants.

## 6. Designing Right to audit clauses in contracts

Clauses must translate paper rights into executable procedures. Coordinate legal, procurement, information security, risk management, service owners, and the vendor.

### 6.1. Elements to include

| Element | Content to define |
|---|---|
| Authorized parties | Customer, authorized auditors, regulators under law |
| Purpose | Verify obligations, controls, incident handling, or regulatory requirements |
| Scope | Services, data, systems, locations, personnel, and subcontractors |
| Procedure types | Document requests, independent reports, remote, on-site, or technical |
| Frequency | Periodic, risk-based, or trigger-driven |
| Notice | Standard advance notice period and emergency exceptions |
| Coordination | Contacts, schedule, agenda, and response deadlines |
| Costs | Allocation of audit costs and handling supplemental requests |
| Confidentiality | NDAs, access rights, other customers' data, and trade secrets |
| Non-disruption | Rules to prevent service impact and stop criteria |
| Subcontractors | Flow-down obligations and verification methods |
| Findings | Classification, notification, response, and remediation plans |
| Follow-up | Right to request completion evidence and re-test |
| Limitations | Reasonable refusal/restriction conditions and alternative mechanisms |
| Regulator rights | No obstruction of lawful authority of competent regulators |
| Termination | Audit rights during transition, data return/deletion, and post-termination if needed |

### 6.2. Frequency and notice

Contracts may specify one periodic audit annually or per risk level, plus additional audits upon triggers. Exact frequency must match criticality, assessment results, and applicable requirements.

Advance notice helps the vendor prepare staff, records, and safeguard services. However, excessively long notice periods can weaken the ability to verify actual conditions during suspected deviations or incidents. Distinguish:

- periodic audits: advance notice per agreed timeframe;
- event-driven audits: shortened notice upon incidents, critical findings, or regulatory requests;
- urgent inspections: executed per regulations or agreement upon imminent danger.

### 6.3. Right to use independent auditors

Customers may designate independent auditors or specialists, provided they are qualified, bound by confidentiality, and free of conflicts of interest. Contracts must specify who approves the assessor, grounds for refusal, and response deadlines. Vendor approval rights must not become an arbitrary veto.

### 6.4. Audit costs

Parties must agree on:

- whether the customer or vendor bears periodic audit costs;
- how costs of additional audits triggered by incidents or breaches are allocated;
- who bears re-testing costs;
- how travel, staffing, data handling, and specialist fees are accounted for;
- whether cost reimbursement applies when an audit uncovers a breach.

Costs should not become a barrier preventing the customer from exercising rights over critical services. At the same time, requests should be proportionate, avoiding redundant audits that disrupt operations.

### 6.5. Example clause structure

The outline below is only a content checklist for drafting and negotiation, not ready-to-use legal language. Legal must adapt it to jurisdiction, service type, and specific contract.

~~~text
1. Purpose and scope of audit rights
2. Covered services, data, systems, and locations
3. Right to request records and independent reports
4. Right to conduct remote/on-site assessments under conditions
5. Right to appoint independent auditors
6. Frequency and advance notice
7. Event-driven / urgent audit scenarios
8. Cooperation and information provision responsibilities
9. Confidentiality and protection of other customers' information
10. Safety controls and avoiding service disruption
11. Audit rights regarding subcontractors
12. Costs and cost allocation
13. Reporting, findings, and remediation plans
14. Re-testing and closure verification
15. Statutory rights of regulators
16. Reasonable limitations and alternative methods
17. Post-termination surviving obligations if applicable
~~~

## 7. Audit rights over subcontractors

Prime vendors frequently rely on subcontractors, cloud platforms, data centers, identity services, or support entities. If a subcontractor processes data or operates a critical component, the customer must be able to verify related controls.

### 7.1. Flow-down audit rights

Flow-down means cascading appropriate obligations from the master contract into subcontracts. The prime vendor must:

- maintain a list of subcontractors and assigned services;
- notify of subcontractor changes per agreed mechanisms;
- bind obligations for confidentiality, information security, and audit cooperation;
- verify subcontractors have appropriate controls;
- collect reports and evidence;
- manage findings and require remediation;
- notify when a subcontractor fails to comply or refuses audit rights.

### 7.2. Methods for verifying subcontractors

SOC/ISO reports, prime vendor assessments, questionnaires, on-site checks, or flow-down audit rights may be used. Methods must align with criticality and access feasibility.

If the prime vendor provides only a generic certificate without proving the specific service or critical subcontractor is covered, the customer must request supplemental information or an alternative verification method.

### 7.3. Concentration risk

A vendor may depend on a single platform or subcontractor shared across many customers. Audits must review concentration, substitutability, access rights, data locations, and recovery plans. Audit rights should allow verifying critical dependencies within service scope.

## 8. Confidentiality and reasonable limits during audits

Audit rights must be effective yet executed with proper controls. Vendors may need to protect trade secrets, other customers' data, facility security, and service continuity.

### 8.1. Protecting other customers' data

In multi-tenant systems, one customer's audit rights should not grant visibility into another tenant's data. Safeguards include:

- masked or aggregated data;
- read-only access sessions;
- vendor-supervised sessions;
- demonstration environments or controlled copies;
- independent reports covering shared controls;
- access restricted by tenant and purpose.

If masking removes verification capability, parties must find alternatives such as independent assessor inspection, metadata reconciliation, or controlled attestations.

### 8.2. Protecting trade secrets and security info

Vendors may restrict disclosure of sensitive architecture diagrams, source code, configuration details, or physical security specifics. Restrictions must be evaluated case by case, with valid rationale and alternative methods so obligations remain verifiable.

Do not accept a blanket exemption for all security information if it prevents the customer from verifying critical controls. Independent auditors can be allowed to inspect sensitive details in a secure environment and report only summarized results.

### 8.3. Avoiding service disruption

Audit plans must:

- communicate schedules and procedures;
- identify production systems potentially affected;
- use read-only privileges where appropriate;
- prohibit load testing or configuration changes without authorization;
- align maintenance windows and support contacts;
- define stop criteria if adverse impact arises;
- ensure incident response and critical operations are unimpeded.

### 8.4. Confidentiality of audit records

Records may contain personal data, logs, credentials, configurations, and security findings. Specify:

- authorized accessors;
- permitted purpose;
- storage location and retention period;
- encryption in transit and at rest where appropriate;
- excluding passwords, tokens, or secret keys from reports;
- data masking and copy handling procedures;
- incident notification regarding audit records;
- destruction or return upon completion per agreement and applicable obligations.

## 9. Process for exercising audit rights

Audit rights should operate as a structured process with clear contacts, records, timelines, and outcomes.

~~~mermaid
flowchart TD
    A[Classify vendor and risk] --> B[Identify basis and audit objectives]
    B --> C[Select method: reports, remote, on-site, technical]
    C --> D[Send request and agree scope/schedule]
    D --> E[Vendor prepares records and contacts]
    E --> F[Execute procedures and collect evidence]
    F --> G[Analyze, verify, and discuss findings]
    G --> H[Issue report and remediation plan]
    H --> I[Track remediation evidence]
    I --> J{Effectively resolved?}
    J -- Not yet --> K[Escalation, re-test, or contractual remedies]
    K --> I
    J -- Yes --> L[Update risk and vendor records]
~~~

### Step 1. Classify the vendor

Determine criticality based on processed data, service role, impact level, access rights, dependencies, substitutability, and disruption consequences.

### Step 2. Identify basis and objectives

Check the Right to audit clause, legal obligations, regulator rights, and inspection objectives. State specific questions to answer, such as verifying vendor employee access revocation or backup effectiveness.

### Step 3. Select the method

Prioritize methods suited to risk and available evidence. Start with independent reports and document requests; escalate to direct assessments if scope is insufficient or triggers arise.

### Step 4. Send request and agree on a plan

Requests must specify scope, criteria, period, record types, participants, schedule, security methods, data handling, and contacts. The vendor must confirm the plan or provide rationale for limitations.

### Step 5. Prepare

The customer prepares the audit team, questions, samples, criteria, and access requirements. The vendor prepares contacts, records, environments, operators, and service protection measures.

### Step 6. Execute procedures

Inspect records, interview, observe, review configurations, or sample within approved scope. Record source, date, scope, results, and limitations.

### Step 7. Verify and discuss findings

Compare evidence against criteria. Discuss factual observations with the vendor, review supplemental evidence, and document unresolved disagreements.

### Step 8. Report

Reports must state objectives, scope, period, methodology, conclusions, findings, severity, limitations, and recommendations. Distinguish verified facts from potential risks.

### Step 9. Track remediation

Require an action plan with owner, deadline, interim measures, and completion evidence. Track until effectiveness is verified or escalation is triggered.

### Step 10. Update records and risks

Update the risk register, vendor profile, obligation status, exceptions, governance reports, and service continuation decisions.

## 10. When should audits be conducted?

Periodic cadence is part of the program, though certain events must trigger out-of-cycle assessments.

### 10.1. Periodic audits

May follow criticality levels:

- critical vendors: more frequent periodic assessments and continuous metric tracking;
- important vendors: periodic assessments and upon major changes;
- low-criticality vendors: questionnaires, certifications, or simpler assessments.

Specific cycles must reflect organizational policy, applicable obligations, contracts, and risk level.

### 10.2. Event-driven triggers

Supplemental audits may be triggered when:

- an incident affects data or services;
- a breach of obligations is suspected;
- an independent report contains qualified opinions or critical findings;
- the vendor changes subcontractors, locations, or architecture;
- a critical vulnerability or new threat emerges;
- controls fail or corrective actions are overdue;
- end customers or regulators request an audit;
- the vendor alters access permissions or data processing models;
- preparing for contract renewal, expansion, or termination.

### 10.3. Audits during an incident

During an incident, first priority is usually protecting people, data, and services, isolating impact, and preserving evidence. Audit rights can be used to request records, timelines, investigation reports, logs, and coordination details. Avoid audit procedures that impede active incident response.

## 11. Managing findings from vendor audits

A finding must be described by criteria, current state, cause, and impact. Identify which service, data, control, and obligation the finding relates to.

### 11.1. Classifying findings

| Severity | Reference interpretation | Action |
|---|---|---|
| Critical | Could cause severe or widespread impact, or material breach | Immediate notification, containment, escalation, and service continuation decision |
| High | Critical control ineffective or significant risk | Priority remediation plan and close monitoring |
| Medium | Meaningful deviation with more limited scope/impact | Remediate per deadline and track |
| Low | Minor issue or improvement opportunity | Address in improvement cycle |
| Advisory | Recommendation to enhance practice, not necessarily a deviation | Vendor reviews and responds |

This scale is illustrative only. Use criteria agreed in the contract or assessment methodology.

### 11.2. Remediation plans

Plans must specify:

- action description;
- root cause to address;
- accountable owner;
- deadline and interim milestones;
- interim controls;
- completion evidence;
- effectiveness verification method;
- escalation contact if delayed.

Do not accept vague statements like "will improve the process." Specify verifiable outcomes such as updating account inventories, configuring workflows, and supplying revocation confirmation logs.

### 11.3. Re-audits

For critical findings, overdue actions, or unconvincing evidence, the customer may require re-inspection per contract terms. Re-audits must focus on root cause and corrected controls, not merely verifying newly issued documents.

### 11.4. Failure to remediate or audit refusal

If a vendor fails to cooperate:

1. identify relevant clauses and rights;
2. document requests, responses, and refusal reasons;
3. assess risk level and impact on obligations;
4. request an equivalent alternative method if reasonable;
5. escalate to service owner, legal, GRC, and leadership;
6. evaluate limiting data, access rights, or service scope;
7. evaluate suspension, termination, or contractual remedies per legal advice.

Never attempt unauthorized system access or testing outside approved scope to compensate for vendor refusal.

## 12. Limitations and alternative methods

Vendors may have legitimate reasons to restrict a procedure, such as protecting other customers' data, trade secrets, facility safety, or continuity. Limitations must be documented, assessed, and paired with alternatives.

### 12.1. Common limitations

- disallowing direct access to other tenants' data;
- disallowing inspection of source code or trade secrets;
- disallowing photography or copying sensitive documents;
- disallowing load testing on production systems;
- disallowing access to high-security physical zones;
- requiring auditors to sign non-disclosure agreements;
- requiring schedule coordination to avoid impacting other customers.

### 12.2. Alternative methods

Consider:

- appropriately scoped independent SOC/assurance reports;
- assessments by a mutually agreed third party;
- redacted data extracts;
- supervised read-only demonstrations;
- verifying a representative sample or shared control;
- independent attestations of processes and results;
- on-site inspection restricted to specific zones and records.

An alternative method has value only if it satisfies the inspection objective. A vendor-authored summary may be insufficient when independent verification of a critical finding is needed.

### 12.3. Documenting limitations

Records must state:

- restricted item;
- reason and basis;
- affected audit objective;
- alternative methods attempted;
- unverified portion;
- impact on conclusions and residual risk;
- party accepting the limitation and escalation level.

## 13. Relationship between Right to audit and other contract clauses

Right to audit must be read alongside other clauses so paper rights are not rendered ineffective in practice.

| Related clause | Relationship |
|---|---|
| Security obligations | Defines controls the vendor must maintain and the customer may inspect |
| Data processing agreement | Defines processing roles, support, inspections, and processor obligations |
| Incident notification | Allows customer to verify events, timing, impact, and actions |
| Subprocessor | Governs notice, approval, and flow-down obligations to subcontractors |
| Business continuity / DR | Allows reviewing plans, exercise results, and recovery capability |
| Service levels | Links metrics, reports, and service performance inspection |
| Confidentiality | Protects information accessed during the audit |
| Data return / deletion | Supports verifying data return, export, and deletion at termination |
| Termination and transition | Maintains needed inspection access during transition and closure |
| Regulatory cooperation | Ensures vendor cooperates with lawful regulator requests |

### 13.1. Post-termination audit rights

Some issues surface only after a service ends, such as undeleted data, lingering backups, or incident records requiring investigation. Contracts may grant rights to request return/deletion evidence and inspection support for an appropriate post-termination period, while complying with retention and preservation obligations.

### 13.2. Access during service transition

During transition, customers may need to verify complete data export, access revocation, backup handling, and secure receipt by the new vendor. Right to audit should align with transition assistance and exit plan clauses.

## 14. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Business / service owner | Determine criticality, service objectives, and commercial decisions within authority |
| Third-party / vendor manager | Coordinate assessments, audit schedules, records, and vendor follow-up |
| CISO / security | Define security controls to inspect and evaluate technical findings |
| Risk / GRC | Link findings to the risk register, appetite, treatment, and reporting |
| Legal / procurement | Draft/negotiate clauses, verify rights, and enforce contractual remedies |
| Privacy / data protection | Define data requirements, privacy rules, and sharing limits |
| Internal audit | Independently evaluate the vendor management program and leverage external audit outputs |
| External auditor / assessor | Execute procedures per scope, criteria, and authorization |
| Supplier | Supply records, cooperate in audits, remediate findings, and oversee subcontractors |
| Senior management | Decide escalations, resources, risk acceptance, and service continuation/termination |

### 14.1. Reference RACI

| Activity | Service owner | Vendor manager | CISO / GRC | Legal / Procurement | Supplier | Internal audit |
|---|---|---|---|---|---|---|
| Criticality classification | A | R | C | I | C | I |
| Define control scope | C | R | A | C | C | I |
| Negotiate audit rights | C | R | C | A | C | I |
| Plan audit | A | R | C | C | C | I |
| Supply evidence | I | C | C | I | A/R | I |
| Evaluate findings | A | R | R | C | C | I |
| Execute remediation | A | C | C | I | R | I |
| Verify finding closure | A | R | C | I | R | C |
| Independent program evaluation | I | I | I | I | I | A/R |

This RACI is illustrative. Adjust per organizational structure and contracts. Internal audit should not operate the process or own vendor management that it must subsequently evaluate.

## 15. Example: Right to audit for a cloud service provider

An enterprise engages a cloud platform to store customer data and run critical applications. The provider uses data centers, identity services, and several operational support subcontractors.

### 15.1. Define objectives

The customer needs to verify:

- data is protected per commitments;
- administrative access is restricted and logged;
- subcontractors are managed;
- incidents are notified within deadlines;
- backups and recovery are tested;
- data is returned/deleted at termination.

### 15.2. Audit right clauses

The contract allows the customer to request periodic independent reports, supplemental records, and remote assessments. On-site audits occur upon critical findings, incidents, or lawful regulator requests, under agreed notice and confidentiality conditions. The vendor must cascade appropriate obligations to subcontractors and supply evidence of overseeing them.

### 15.3. Executing the audit

The customer receives a SOC 2 Type 2 report but discovers it excludes a key management service used in the architecture. The customer requests:

- a separate independent report or evidence for the key management service;
- descriptions of access rights and key rotation procedures;
- privileged account review evidence;
- details of the subcontractor delivering the service;
- explanation of scope and customer-side complementary controls.

If information remains insufficient, the customer may request a targeted assessment under contract terms rather than treating the existing SOC report as covering the whole service.

### 15.4. Findings and actions

Suppose the audit identifies a group of support accounts omitted from periodic access reviews. The customer logs the finding, requires the vendor to determine root cause, add the accounts to the workflow, review access, and provide confirmation logs. Meanwhile, the vendor restricts access and heightens monitoring.

### 15.5. Governance decision

The service owner and GRC assess residual risk, criticality, and remediation capability. If the vendor misses deadlines or findings recur, the organization may escalate, demand a re-audit, limit scope, or consider termination per contract and legal advice.

## 16. Example: auditing a data-processing subcontractor

A customer care provider hires another company to process tickets and store communication logs. The prime customer wants to verify its data is protected and accessed only by authorized staff.

Steps to perform:

1. review the prime contract and subcontractor clauses;
2. identify data, locations, and processing roles;
3. verify the vendor notified and obtained approval for the subcontractor per mechanism;
4. check flow-down of security, access, incident notification, and data deletion obligations;
5. review the subcontractor's assurance reports or assessments;
6. verify access rights, logs, and revocation procedures;
7. assess exceptions and corrective actions;
8. update vendor risk and evidence records.

If the contract does not permit direct subcontractor audits, the customer must determine whether the prime vendor can provide sufficient evidence and whether alternatives meet the objective. If not, consider adding clauses or changing the service model.

## 17. Metrics for tracking Right to audit

The program may track these metrics:

| Metric | Meaning |
|---|---|
| Audit-right coverage | Share of critical vendors with appropriate audit-right clauses |
| Subprocessor flow-down coverage | Share of critical subcontractors with flowed-down audit/evidence obligations |
| Assurance freshness | Share of independent reports within valid period |
| Scope coverage | Share of critical services/systems covered by reports or procedures |
| Audit completion | Share of audits completed on schedule |
| Evidence sufficiency | Share of evidence requests adequately and suitably fulfilled |
| Finding closure | Share of findings with verified remediation |
| Overdue remediation | Number of overdue findings by severity |
| Repeat findings | Number of findings recurring across periods |
| Refusal / limitation | Count of vendor refusals or restrictions and their impact |
| Time to exercise | Time from audit request to start of procedures |

Do not use audit-clause coverage percentage as the sole metric. A clause may exist on paper yet lack adequate scope or enforceability. Track evidence quality, access feasibility, and remediation outcomes as well.

## 18. Audit right management records

A record may include:

- vendor ID and criticality tier;
- in-scope services, data, and systems;
- contract and Right to audit clauses;
- subcontractors and flow-down obligations;
- permitted audit methods;
- frequency, notice period, and triggers;
- SOC/ISO reports and independent assessments;
- evidence requests and response status;
- audit plan, procedures, and participants;
- findings, severity, and vendor responses;
- remediation plan, owner, and target date;
- verification evidence and closure status;
- limitations, exceptions, and acceptance decisions;
- review date and next actions.

### 18.1. Audit request template

~~~text
Audit request ID:
Supplier / legal entity:
Service and contract:
Audit-right clause:
Reason / trigger:
Audit objective:
Scope (systems, data, locations, subprocessors):
Criteria / obligations:
Period under review:
Audit method (documents, report, remote, on-site, technical):
Requested evidence:
Auditor / authorized assessor:
Proposed dates and notice:
Confidentiality and data-handling controls:
Supplier contact:
Limitations / alternative evidence:
Findings and severity:
Supplier response:
Corrective action / owner / due date:
Validation evidence:
Closure / escalation decision:
~~~

## 19. Common mistakes

- **Clauses stating only "right to audit":** lacking scope and procedures. Define record types, methods, frequency, triggers, and responsibilities.
- **Accepting only self-assessment questionnaires:** lacking independent verification. Require evidence commensurate with criticality.
- **Treating certifications as sufficient:** certificates may omit the service or subcontractors. Verify scope, period, and exceptions.
- **Excluding subcontractors:** risks reside in deeper supply chain tiers. Require flow-down and verification methods.
- **No emergency triggers:** auditing only on schedule despite incidents or critical findings. Include event-driven audit rights.
- **Excessively long notice in every scenario:** undermines verification during incidents. Differentiate routine and urgent audits.
- **Overly broad access:** risks exposing other customers' data or disrupting services. Restrict by purpose, tenant, and safety controls.
- **Vendor limits without alternatives:** paper rights become unenforceable. Require independent reports or targeted inspections.
- **Unauthorized technical testing:** risks outages or scope violations. Require approval, boundaries, and stop procedures.
- **Unspecified costs:** sparks disputes during execution. Allocate clearly in the contract.
- **Not tracking findings:** audit ends while risk persists. Assign owners, deadlines, and verification.
- **Closing findings on verbal confirmation:** lacking completion evidence. Verify results and effectiveness.
- **Treating audit rights as a substitute for management accountability:** leadership ignores risk because the contract includes audit rights. Customers remain accountable for managing their risks.
- **Ignoring regulator powers:** using commercial clauses to restrict statutory rights. Preserve lawful authority of competent regulators.

## 20. Right to audit quality checklist

Prior to signing a contract or initiating an audit, check:

1. Who holds audit rights and on what basis?
2. Are objectives, services, data, systems, and locations clearly defined?
3. How do rights cover subcontractors and critical dependencies?
4. Can records, independent reports, remote, and on-site assessments be requested?
5. Are there triggers for incidents, critical findings, and regulator requests?
6. Are frequency, advance notice, and coordination workflows clear?
7. Can independent auditors be appointed, and what are the confidentiality terms?
8. Are costs and party responsibilities allocated?
9. Are protections in place for other customers' data and trade secrets?
10. Does technical testing have explicit boundaries and authorization?
11. Is the vendor obligated to respond to findings and remediate?
12. Are rights to request completion evidence and re-audit included?
13. Do restrictions require alternative methods and escalation?
14. Are statutory regulator rights preserved?
15. Do audit rights support transition and service termination?

If answers to critical points are unclear, refine the clauses or reassess risk before signing or renewing the contract.

## Conclusion

Right to audit enables customers and authorized parties to verify that vendors execute obligations and controls within service scope. Rights must be clearly designed regarding authorized parties, purpose, scope, methods, frequency, triggers, access rights, confidentiality, subcontractors, costs, and finding remediation. SOC reports, certifications, and self-assessments can assist, but must be inspected for scope, period, and limits; they do not automatically replace all audit rights. When rights are exercised through an evidence-backed process, remediation tracking, and Risk Register integration, organizations can proactively monitor third-party risk, protect data, and maintain accountability.
