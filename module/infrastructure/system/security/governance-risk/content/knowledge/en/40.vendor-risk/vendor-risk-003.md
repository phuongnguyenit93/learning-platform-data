# Evaluating Vendor Evidence

## 1. What is Vendor Evidence?

In third-party risk management, **vendor evidence** consists of documents, data, or test results provided by a vendor to demonstrate how they design, implement, and operate safeguards protecting the organization's services, systems, or data. Evidence may include independent audit reports, certifications, test results, policies, operational records, logs, exercise records, or questionnaire responses supported by documentation.

**Evaluating vendor evidence** is the process of determining whether evidence is relevant, reliable, sufficiently scoped, current, and strong enough to support conclusions about vendor risk. Evaluators must examine what the document proves, which services it applies to, for what period, what exceptions exist, who verified it, and what still requires further inspection.

For example, a SaaS vendor submits an ISO/IEC 27001 certificate, a SOC 2 Type II report, a penetration test summary, and an incident response policy. This package may support assessment of the information security management system, certain operational controls, and incident handling capabilities. However, the certificate may cover only one legal entity or data center; the SOC report may exclude a specific service; and the penetration test may omit the production environment. Evaluators must check scope and limitations before drawing conclusions.

Within the **SECURITY_GOVERNANCE_RISK** module, evaluating vendor evidence connects vendor classification, risk assessment, risk-to-control mapping, treatment plans, exception management, and continuous monitoring. The goal is to enable decisions grounded in traceable evidence, clear accountability, and defensibility to leadership, customers, or auditors.

## 2. Why Evaluate Evidence Quality?

Vendors may process sensitive data, operate critical infrastructure, access internal systems, or support business processes. A statement such as "we comply with industry standards" does not indicate whether the specific service is adequately protected. A document may be authentic yet unrelated to the purchased service, expired, or reflective of only a single point in time.

Evaluating evidence enables the organization to:

- Verify claims regarding the vendor's controls and security capabilities.
- Understand the scope of covered services, data, legal entities, locations, and subcontractors.
- Identify weak controls, exceptions, unresolved findings, and report limitations.
- Clarify the portion of responsibility belonging to the vendor versus what the organization must execute itself.
- Compare risk levels against risk appetite and contractual requirements.
- Decide whether to approve, request additional safeguards, apply compensating controls, or decline the service.
- Establish a baseline for tracking changes throughout the contract lifecycle.

Evidence quality directly affects decision quality. If evaluators rely on an out-of-scope certification or an unverified self-attested questionnaire, the organization may underestimate risk and overlook critical weaknesses.

## 3. Distinguishing Claim, Evidence, and Conclusion

Three concepts must be kept distinct:

| Component | Meaning | Example |
|---|---|---|
| Claim | What the vendor asserts about a control or service | "All customer data is encrypted at rest" |
| Evidence | Documents or data supporting verification of the claim | Encryption architecture description, configuration, test report, and system scope |
| Assessment conclusion | The organization's determination after reviewing the claim, evidence, scope, and risk | "Evidence supports encryption in the primary data store; exports and backups are unverified" |

Do not copy a vendor's response verbatim as the organization's conclusion. Explicitly record what the vendor claimed, what evidence was reviewed, and what the evaluator concluded. If evidence is insufficient, the conclusion should be "not verified" or "additional information required," never assumed compliant.

## 4. Common Types of Evidence

### 4.1. Independent Audit or Assurance Reports

Independent reports can provide opinions on the design or operating effectiveness of certain controls within a defined scope. Common examples:

- **SOC 1:** focuses on controls at a service organization relevant to user entities' financial reporting.
- **SOC 2:** evaluates controls against selected trust services criteria, typically related to security, availability, processing integrity, confidentiality, or privacy.
- **SOC 3:** a more general report suitable for communicating assurance publicly; usually contains fewer control details than a SOC 2 report.

When reviewing a SOC report, determine the report type, opinion type, reporting period, covered services and systems, system description, vendor controls, controls the customer must implement themselves, and testing exceptions.

SOC 1, SOC 2, and SOC 3 are not ranked quality tiers from low to high. They serve different objectives and audiences. Even an unqualified opinion does not prove every service or organizational requirement is covered.

### 4.2. Certifications and Standards Attestations

Examples include ISO/IEC 27001 information security management system certification or certifications under other relevant standards. Verify:

- Name of the certified legal entity.
- Certification scope, locations, and covered services.
- Standard version and certification body.
- Issue date, expiration date, and certification status.
- Exclusions or locations outside certification scope.
- Authenticity of the certificate through an appropriate verification source.

A management system certification does not mean all vendor products are automatically in scope. Read the statement of applicability/scope and confirm the purchased service is genuinely covered.

### 4.3. Security Testing and Technical Assessments

Evidence may include penetration test reports, vulnerability assessments, configuration reviews, application testing, API testing, cloud testing, or architecture reviews. Examine:

- Performing party and level of independence.
- Scope, environment, assets, and testing methodology.
- Execution dates and report date.
- Findings, severity ratings, and impact.
- Remediation status, turnaround time, and retest results.
- Limitations, exclusions, and untested conditions.

An executive summary lacking detail may suffice for initial screening but is insufficient to evaluate critical findings. Redacted excerpts or independent confirmation of remediation status may be requested.

### 4.4. Policies, Standards, and Procedures

Policies and procedures show how the vendor has formalized management activities. Examples include policies for access management, change management, encryption, data retention, incident response, and subcontractor management.

Policy documents prove requirements have been issued; they do not by themselves prove requirements are executed. Combine them with operational records such as approval tickets, logs, review reports, test results, or incident handling records.

### 4.5. Operational Evidence

Examples include:

- Access review reports, account inventories, and revocation logs.
- Authentication logs, alerts, investigation records, and incident responses.
- Patching reports, vulnerability tracking, and exceptions.
- Backup records, integrity checks, and restore test results.
- Business continuity and disaster recovery exercise records.
- Training records, awareness checks, and personnel management records.
- Change tickets, approvals, deployments, and rollbacks.

Operational evidence generally needs to be reviewed across a time period or transaction sample rather than relying solely on a descriptive document.

### 4.6. Contractual and Service Management Records

Contracts, data processing addenda, SLAs, subcontractor lists, incident notification clauses, audit rights, termination plans, and data retrieval terms serve as governance commitment evidence. Check whether terms are specific, valid, applicable to the service in use, and contractually enforceable.

### 4.7. Questionnaire Responses and Vendor Attestations

Security questionnaires facilitate structured information gathering. However, self-attested responses are only one source of information. For high-risk engagements, require supporting documentation, scope verification, interviews, independent inspections, or appropriate contractual clauses.

## 5. Reading and Evaluating SOC Reports

SOC reports are often a primary source of evidence for outsourced services, but they must be read systematically.

### 5.1. SOC Type I and Type II

- **Type I** examines the system description and suitability of control design at a specific point in time.
- **Type II** examines design and operating effectiveness over a defined period based on testing procedures described in the report.

Type II generally provides insight into operations over a longer window, but is not automatically sufficient for every decision. Review the period, scope, control types, and actual test results. Type I can be useful when a service is newly launched or lacks sufficient history for a Type II report, provided limitations on operational evidence are explicitly noted.

### 5.2. Reading the Auditor's Opinion

Identify the opinion type and accompanying explanatory paragraphs. If there is a qualified opinion or emphasis of matter, read the specific details, affected scope, and vendor response. Never look solely at the title or executive summary.

Even with an unmodified (clean) opinion, evaluators must examine objectives, scope, and criteria. The opinion pertains strictly to the audited scope; it is not an absolute guarantee against incidents or proof that all customer requirements are met.

### 5.3. Reviewing System Description and Scope

Check service names, system components, locations, data centers, processes, data, interfaces, and dependent organizations. Compare them against the architecture and services the organization actually uses.

If the report covers only the storage platform while the organization also uses support services, data analytics, or a separate management portal, determine which portions fall out of scope.

### 5.4. Checking Complementary User Entity Controls

**Complementary user entity controls (CUECs)** are controls that the service organization's report assumes the customer designs and operates so that control objectives can be achieved.

For example, a vendor may provide authentication and logging mechanisms, while the customer must still:

- Provision access to the right individuals and revoke access upon personnel changes.
- Configure MFA or SSO per customer responsibilities.
- Review accounts and access privileges.
- Monitor alerts sent to the customer.
- Protect user endpoints and credentials.

If the organization fails to implement CUECs, the vendor's assurance results do not prove the entire service environment is controlled. Convert CUECs into internal controls, assign owners, and retain evidence.

### 5.5. Checking Subservice Organizations

Vendors may rely on infrastructure providers, data centers, identity services, or other processors. Reports may use the **carve-out** or **inclusive** method:

- Under carve-out, controls at the subservice organization may be excluded from detailed testing in the primary report. Review separate reports or additional evidence for the subservice organization.
- Under inclusive, certain controls of the subservice organization are included within the report scope as described in the document.

Do not assume all of a vendor's infrastructure providers are audited within the same report. Inspect the system description, subservice organization section, and limitations.

### 5.6. Reviewing Test Results and Exceptions

Read testing procedures, sample sizes, results, and exceptions. For each exception, determine:

- Which control was affected?
- When and across what scope did the exception occur?
- Was it an isolated event or a recurring issue?
- What was the root cause and impact on the organization's service?
- Has the vendor remediated it or applied compensating measures?
- Is there retest evidence or confirmation of closure?

An exception does not necessarily invalidate an entire report. However, the organization must assess relevance to its risk scenarios and decide whether additional actions are needed.

### 5.7. Addressing Gaps Between Reporting Periods

If a SOC report ended prior to the assessment date, request a **bridge letter** or updates regarding changes and events since the period end date. A bridge letter is typically a vendor-issued attestation, not automatically a new independent audit.

Check the elapsed time from report end date to the present, major changes, material incidents, subcontractor changes, and new findings. If the gap is long or risk is high, obtain additional evidence or conduct appropriate direct evaluation.

## 6. Evaluating Certifications and Test Reports

### 6.1. Reviewing Certifications

For certifications such as ISO/IEC 27001, verify:

1. Does the certificate match the contracting legal entity?
2. Does the scope cover relevant services and locations?
3. Are the standard version and validity dates appropriate?
4. Is the certification body accredited under an appropriate mechanism?
5. Are any critical locations, processes, or services excluded?
6. Is there any record of suspension, withdrawal, or scope modification?

A management system certificate indicates the organization underwent assessment for the stated scope. It does not replace control-level evaluation, does not prove zero vulnerabilities, and does not guarantee customer-side configurations are secure.

### 6.2. Reviewing Penetration Test Reports

Review a penetration test report for:

- Testing firm, independence, and appropriate competence.
- Objectives, scope, environment, and dates.
- Methodology and testing limitations.
- Findings by severity, impact, and exploitability.
- Remediation plan and accountable owner.
- Retest results or remediation confirmation evidence.
- Excluded systems, APIs, components, or test types.

Never accept a simple letter stating "tested" without knowing scope and results. For critical findings, verify remediation status before accepting risk.

### 6.3. Reviewing Vulnerability Assessment Reports

Vulnerability scan reports help evaluate patch currency and weakness management, but review asset scope, scan dates, tools, authenticated scan configuration, coverage, false positives, prioritization, and remediation timelines. A clean report does not prove systems have zero vulnerabilities; assets may have been omitted or vulnerability classes undetected by the scanner.

### 6.4. Reviewing BCP/DR and Recovery

Evidence may include business continuity plans, disaster recovery plans, exercise results, target RTO/RPO, and actual results. Examine:

- Disruption scenarios and covered systems.
- Date, scope, and participants of the exercise.
- Whether data and services were restored completely.
- Whether actual RTO/RPO met targets.
- Issues discovered and corrective actions.
- Dependencies on cloud, telecom, personnel, and subcontractors.

An approved DR document does not prove recovery capability has been successfully tested. Review exercise results and actual restore evidence.

## 7. Evidence Quality Evaluation Criteria

Evidence can be evaluated across the following dimensions:

| Criterion | Question | Indicators of strong evidence |
|---|---|---|
| Relevance | Does the evidence support the specific risk and control under review? | Content ties directly to the service, data, and requirement |
| Scope | Does it cover the exact legal entity, locations, systems, and processes? | Scope is clearly defined and matches the service used by the organization |
| Authenticity | Can provenance and integrity be verified? | Clear issuer, signature, or appropriate verification mechanism |
| Independence | Was the evidence produced or verified by a sufficiently independent party? | Independent assessment aligned with objectives and scope |
| Currency | Does the evidence reflect current state? | Period, issue date, and validity status are clear |
| Completeness | Does it include full content, results, exceptions, and limitations? | Not merely a cover page or generic statement |
| Reliability | Are the source, methodology, and data trustworthy? | Sound methodology with verifiable results |
| Traceability | Can it be linked to requirements, controls, owners, and decisions? | Reference IDs, storage source, and reviewer sign-off |
| Remediation | Are findings addressed and verified? | Owner, deadline, status, and retest or closure evidence |

Not all evidence requires the same degree of independence. A self-attested questionnaire may suit low-risk screening; for critical vendors processing sensitive data, independent evidence and deeper verification are required.

## 8. Assessing Currency and Evidence Coverage Period

Evidence may be accurate at issuance yet no longer reflect current state. Check creation date, period end date, expiration date, most recent test date, and subsequent changes.

Currency depends on evidence type and service rate of change:

- Certificates carry validity periods, yet scope and material changes still require verification.
- SOC Type II reports reflect a past period; evaluate the gap up to the assessment date.
- Penetration tests can quickly go stale after substantial architecture or application changes.
- Subprocessor lists must be updated whenever the vendor changes subcontractors.
- DR exercise results must be reviewed after major system or dependency changes.
- Policies must be the current approved version, paired with operational evidence.

Organizations can establish review cadences by risk level, such as annual checks for overall assurance evidence and early reviews upon material changes. Specific cadences must be based on obligations, contracts, rate of change, and criticality; no single timeframe fits every vendor.

### 8.1. Determining Coverage Timeframes

When reviewing a periodic report, document:

- Reporting period start and end dates.
- Report issue date.
- Contract signature or service start date.
- Current assessment date.
- Uncovered gap intervals.
- Changes or incidents occurring during the gap.

If the organization uses the service before or after the reporting period, identify which intervals lack evidence and what supplemental measures are needed.

## 9. Checking Service Scope and Shared Responsibility

Vendors typically bear partial responsibility within a service model. The customer organization remains responsible for its configurations, identities, data, endpoints, and processes.

For example, with cloud services:

- The vendor may be responsible for protecting physical infrastructure and the underlying platform layer.
- The customer may be responsible for configuring privileges, classifying data, managing keys, enabling logs, and securing accounts.
- Some responsibilities are shared, such as vulnerability management, incident response, and recovery.

Do not assume the vendor is responsible for every security layer. Read the shared responsibility matrix, contract, and architecture documents, and confirm customer obligations. These obligations must be translated into internal controls with assigned owners and evidence.

### 9.1. Verifying Scope via Data Flows

Draw or inspect a data diagram to identify:

1. Where data is collected from.
2. Through which components data is transmitted.
3. Where data is stored and for how long.
4. Who can access it, including vendor personnel and subprocessors.
5. To which systems data is backed up or exported.
6. How data is returned, deleted, or handled at contract end.

Then compare the data flow against evidence scope. If a report omits backup storage components or support services, assess the uncovered gap.

## 10. Evaluating Subcontractors and the Supply Chain

Vendors may use subprocessors or infrastructure providers to deliver services. Risk can propagate across layers, so examine:

- Subprocessor list and each party's function.
- Data or privileges accessible to each party.
- Processing and storage locations.
- Assurance evidence for critical sub-parties.
- Notification clauses when changing subprocessors.
- Supply chain management, monitoring, and incident handling mechanisms.
- Primary vendor liability for dependent parties' activities.

It is unnecessary to collect the same document set for every subcontractor. Prioritize parties with access to sensitive data, operating critical components, or capable of disrupting the service. For subservice organizations carved out of assurance reports, evaluate separate evidence or define compensating controls.

## 11. Workflow for Evaluating Vendor Evidence

### Step 1. Classify Vendor and Determine Criticality

Examine service type, data, access privileges, dependency level, substitutability, outage impact, and related obligations. Classification determines depth and frequency of evidence collection.

### Step 2. Define Requirements to Verify

Link the vendor to risk scenarios, requirements, control objectives, and contract clauses. Determine what the organization must prove: data protection, access management, availability, incident response, recovery, or subprocessor governance.

### Step 3. Compile Requested Evidence List

Select evidence commensurate with risk. Specify document types, scope, reporting period, required contents, and detail level. Request only what is sufficient to evaluate; avoid collecting irrelevant documents or unnecessary sensitive data.

### Step 4. Receive and Verify Provenance

Log receipt date, provider, issuer, version, and authenticity verification method. Check access permissions, integrity, and storage location.

### Step 5. Check Scope and Currency

Cross-check legal entity, services, locations, systems, data, reporting period, and dependent parties against the actual scope used by the organization. Document time gaps and exclusions.

### Step 6. Evaluate Content, Results, and Exceptions

Read conclusions, findings, test samples, limitations, and remediation responses. Determine which controls are supported, which remain unproven, and where additional evidence is needed.

### Step 7. Assess Shared Responsibility

Identify vendor-executed controls, organization-executed controls, and shared controls. Translate customer responsibilities into internal actions with owners and evidence.

### Step 8. Identify Gaps and Residual Risk

Document evidence gaps, control gaps, exceptions, and assumptions. Evaluate impact on risk, compare against risk appetite, and identify needed controls or contract conditions.

### Step 9. Make Decision and Approve

Options include approval, conditional approval, requesting additions, restricting scope, delaying connectivity, applying compensating measures, or declining the vendor. Decisions must have proper authority and rationale.

### Step 10. Retain Records and Monitor Continuously

Store evidence, assessment results, gaps, owners, deadlines, decisions, and review schedules. Update when the vendor changes services, experiences incidents, alters subprocessors, certifications expire, or new reports are issued.

\`\`\`mermaid
flowchart TD
    A[Classify vendor and criticality] --> B[Identify risks and verification requirements]
    B --> C[Compile evidence list]
    C --> D[Receive and verify provenance]
    D --> E[Check scope and currency]
    E --> F[Evaluate content, exceptions, and remediation]
    F --> G[Review shared responsibility]
    G --> H[Assess gaps and residual risk]
    H --> I[Decision and approval]
    I --> J[Retain records and monitor continuously]
\`\`\`

## 12. Inspection Depth by Risk Level

Evaluation depth must match risk level. A three-tier reference model can be used:

| Vendor tier | Characteristics | Evidence evaluation approach |
|---|---|---|
| Low | No sensitive data processed, no internal access, easy to replace | Basic questionnaire, contract terms, confirmation of minimum controls |
| Medium | Processes business data or involves notable dependency | Questionnaire with evidence, relevant policies, suitable certificates/reports, review of key gaps |
| High/Critical | Processes sensitive data, accesses critical systems, high service impact, or hard to replace | In-depth assessment, independent reports, scope and exception checks, operational evidence, subprocessors, BCP/DR, audit clauses, and periodic monitoring |

This is a reference model, not a mandatory classification. Organizations must define criteria tailored to their context and obligations. A small vendor holding administrative access to a critical system may still require in-depth evaluation.

## 13. Scoring and Concluding on Evidence

An internal scoring scale can aid comparison, but should not replace expert judgment. For example, each criterion can be rated from 1 to 4:

| Score | Label | Meaning |
|---|---|---|
| 1 | Weak | Irrelevant, unverifiable, or missing critical scope |
| 2 | Limited | Relevant but lacks content, coverage period, or supporting evidence |
| 3 | Good | Suitable, with credible scope and source; minor limitations noted |
| 4 | Strong | Directly relevant, clear scope, current, independently verified, with clear remediation outcomes |

Evaluate each dimension: relevance, scope, authenticity, independence, currency, completeness, reliability, traceability, and remediation. Never mechanically sum scores to declare a vendor safe. A critical scope omission or unresolved severe finding may require escalation despite a high total score.

### 13.1. Conclusion Statuses

| Status | Meaning |
|---|---|
| Sufficient | Evidence adequately supports the conclusion within the defined scope and assessment period |
| Sufficient with limitations | Evidence is useful but has limitations or conditions requiring monitoring |
| Insufficient | Evidence does not adequately support the required conclusion |
| Not verified | Source, scope, or authenticity has not been verified |
| Not provided | Vendor has not provided the requested evidence |
| Not applicable | Evidence or requirement is not relevant, with documented justification |

"Sufficient" only means adequate for the stated assessment objective, not that the vendor is risk-free. Clearly record which requirements are supported and which remain unverified.

## 14. Handling Findings and Exceptions in Evidence

When a report contains findings or a vendor withholds documents, determine the impact:

1. Which control relates to the organization's risk scenario?
2. Does the finding apply to the service and environment in use?
3. What are the severity, duration, and exploitability?
4. Does the vendor have a remediation action, owner, and deadline?
5. Are there retest results or independent evidence confirming closure?
6. Can the organization apply compensating controls in the interim?
7. Is it necessary to restrict data, access privileges, or functionality?

If a vendor cannot provide detailed reports due to confidentiality, consider redacted excerpts, independent assessor confirmation, supervised viewing sessions, or contractual clauses permitting appropriate inspection. Withholding documentation does not automatically prove a vendor has issues, but it creates an assurance gap that must be recorded.

### 14.1. Distinguishing Vendor Findings from Organizational Gaps

A finding in a vendor report may be an auditor finding regarding the vendor. An organizational gap can arise because the organization has not implemented a CUEC, verified scope, or gathered evidence for internal controls. Both types must be tracked separately and linked where related.

For example, a vendor report requires customers to perform quarterly access reviews. If the organization fails to do so, this is a customer-responsibility gap even though the vendor operated its portion of the control.

## 15. Practical Example: Evaluating a SaaS Vendor's Evidence

### 15.1. Context

An enterprise uses a SaaS platform to store customer records, handle support requests, and integrate with its internal identity management system. The vendor provides:

- ISO/IEC 27001 certificate.
- SOC 2 Type II report.
- Most recent penetration test summary.
- Incident response policy.
- Subprocessor list.
- Shared responsibility table.

The service is classified as critical because it processes customer data and integrates with internal systems.

### 15.2. Scope Review Results

The evaluation team identifies:

- The ISO certificate covers the legal entity operating the core platform, but a support location is unclear.
- The SOC 2 report covers the core service and primary data center; an analytics service provided by a subservice organization is carved out.
- The SOC reporting period ended several months prior to the current assessment date.
- The penetration test covers the web application, but excludes several custom integration APIs.
- The incident response policy defines roles and procedures, yet lacks recent exercise evidence.
- The subprocessor list has an update date, but the contract needs clearer change notification timelines.

### 15.3. Evidence Evaluation Table

| Evidence | Supported points | Limitations | Initial conclusion |
|---|---|---|---|
| ISO/IEC 27001 certificate | Supports assessment of the ISMS | Need to verify legal entity scope and support location | Sufficient with limitations |
| SOC 2 Type II | Supports assessment of control design and operation during the period | Analytics service is carved out; post-period gap exists | Sufficient with limitations |
| Penetration test summary | Supports assessment of web application weaknesses | Custom integration APIs were not tested | Insufficient for API scope |
| Incident response policy | Shows procedures and roles are defined | Lacks exercise evidence or operational effectiveness | Sufficient for design only |
| Subprocessor list | Identifies participating processing parties | Need to verify changes and evidence for critical sub-parties | Sufficient with limitations |
| Shared responsibility matrix | Clarifies vendor and customer responsibilities | Need to convert customer responsibilities into internal controls | Sufficient for responsibility mapping |

### 15.4. Gaps and Actions

1. Require vendor confirmation of certification scope for the support location or supplemental evidence.
2. Request appropriate assurance reports for the subservice organization or alternative controls.
3. Request test results for custom integration APIs or arrange supplemental testing per agreement.
4. Obtain a bridge letter or updates on changes, incidents, and findings since the SOC report end date.
5. Verify incident response exercise results and notification timelines.
6. Translate CUECs into internal controls: SSO/MFA, access reviews, log monitoring, data management, and access revocation.
7. Review subprocessor change notification terms and rights to request evidence.

### 15.5. Governance Decision

Suppose the unclarified API and subservice organization gaps significantly affect customer data. The risk owner may propose conditional approval if the vendor agrees to provide supplemental evidence by a fixed deadline, while the organization restricts high-risk data or features and enforces enhanced monitoring. If the vendor cannot provide necessary assurance or residual risk exceeds appetite, consider halting expansion, limiting integrations, or choosing another vendor.

The decision must document conditions, owner, deadline, required evidence, KRIs, and approving authority. This example illustrates the methodology; it is not a conclusion about an actual vendor.

## 16. Evidence Management and Document Security

Vendor evidence may contain sensitive details such as network diagrams, vulnerabilities, configurations, logs, customer data, and subcontractor details. Organizations must:

- Request only information needed for assessment objectives.
- Define who is authorized to receive and view documents.
- Use approved transmission channels and storage repositories.
- Protect documents according to sensitivity and contractual obligations.
- Record provenance, receipt date, version, reporting period, and verifier.
- Never alter original content; if creating excerpts or redactions, maintain linkage to the original.
- Set appropriate retention periods and disposal rules.
- Document rights to share with auditors or other assessors.

Do not include passwords, secret keys, or unnecessary personal data in assessment records. If the vendor only allows viewing documents in a restricted environment, record the timestamp, viewed scope, participants, and verification outcomes.

## 17. Tracking Evidence Across the Vendor Lifecycle

Evidence evaluation does not end at contract signature. Define refresh schedules and review trigger events:

- SOC reports or certifications expire or new versions are released.
- Vendor changes services, architecture, locations, or subprocessors.
- Security incidents, disruptions, or new audit findings occur.
- Vendor updates policies, access privileges, or data processing methods.
- Major changes occur in the organization's data flows or integrations.
- Remediation actions become overdue or evidence is no longer provided.
- Contract is up for renewal, amendment, or approaching termination.

Each evidence item needs a next review date, owner, status, and update trigger conditions. For critical vendors, track incidents and material changes between formal assessment cycles.

### 17.1. Tracking Metrics

- Percentage of critical vendors with appropriate, current assurance evidence.
- Number of expired or unrefreshed evidence items.
- Number of severe gaps lacking a remediation plan.
- Number of overdue findings or findings awaiting retest.
- Number of critical subprocessors lacking evidence.
- Number of CUECs not yet implemented by the organization.
- Number of vendors missing contractual evidence delivery deadlines.
- Number of conditional approvals approaching review expiration.

When reporting percentages, state the denominator and vendor scope. Do not lump low-criticality vendors together with vendors processing sensitive data without stratification.

## 18. Vendor Evidence Assessment Record Template

The YAML below illustrates the structure for recording an assessment. Values, IDs, and dates are hypothetical data for learning purposes.

\`\`\`yaml
vendor_assessment_id: VRA-EXAMPLE-01
vendor_id: VND-SAAS-01
vendor_name: Illustrative SaaS Platform Vendor
service: Customer record storage and processing platform
criticality: High
data_categories:
  - Customer information
  - Support request history
access_profile:
  - SSO integration
  - API access
  - Approved remote administrative support
assessment_date: 2026-12-03
assessor: Third-Party Risk Management Function

evidence_items:
  - evidence_id: EVD-001
    type: ISO certificate
    title: Information security management system certification
    issuer: Verified certification body
    issue_date: 2026-02-01
    expiry_date: 2027-01-31
    scope: Legal entity operating core service
    relevance: High
    authenticity: Verified
    currency: Current
    limitations:
      - Support location unconfirmed
    conclusion: Sufficient with limitations

  - evidence_id: EVD-002
    type: SOC 2 Type II
    period_start: 2025-10-01
    period_end: 2026-09-30
    report_date: 2026-11-15
    scope: Core SaaS service
    opinion: Reviewed per report contents
    exceptions:
      - Certain controls require impact assessment for scope in use
    subservice_method: Carve-out
    limitations:
      - Requires subservice organization evidence
      - Requires update information after period end date
    conclusion: Sufficient with limitations

  - evidence_id: EVD-003
    type: Penetration test summary
    test_date: 2026-08-10
    scope: Primary web application
    exclusions:
      - Custom integration APIs
    remediation_status: Some findings awaiting verification
    conclusion: Insufficient for excluded API scope

requirements_mapping:
  - requirement_id: REQ-DATA-01
    control_objective: Protect customer data
    evidence_refs:
      - EVD-001
      - EVD-002
    coverage: Partial
  - requirement_id: REQ-APP-02
    control_objective: Application and API security testing
    evidence_refs:
      - EVD-003
    coverage: Partial

shared_responsibility:
  vendor_controls:
    - Protect service infrastructure per contract scope
    - Operate platform incident response process
  customer_controls:
    - Configure SSO and MFA
    - Review user access privileges
    - Monitor provided logs
    - Manage data and data deletion requests

gaps:
  - gap_id: VGAP-001
    description: Lacks appropriate evidence for custom integration APIs
    severity: High
    owner: Integration owner
    action: Request API testing and verify remediation
    due_date: 2027-01-15
    status: Open
  - gap_id: VGAP-002
    description: Lacks subservice organization evidence
    severity: Medium
    owner: Vendor manager
    action: Collect assurance or compensating controls
    due_date: 2027-01-20
    status: Open

overall_assessment:
  evidence_quality: Sufficient with limitations
  residual_risk: Pending risk owner review
  decision: Conditional approval under review
  approver: Authorized approver per delegation matrix
  next_review_date: 2027-03-31
review_triggers:
  - Critical security incident
  - Subprocessor change
  - New assurance report
  - Overdue critical gap
\`\`\`

In actual records, use internal vendor and evidence IDs, verify dates and scope from original documents, and protect sensitive information. Never copy illustrative values as confirmed conclusions.

## 19. Roles and Responsibilities

- **Vendor relationship owner:** manages commercial relationship, requests contractual evidence, and tracks vendor commitments.
- **Risk owner:** accountable for risk assessment, residual risk level, and proposing decisions.
- **Control owner:** confirms related internal controls, including CUECs the organization must execute.
- **Information security team:** evaluates technical evidence, architecture, vulnerabilities, monitoring, and incident response.
- **Legal/compliance:** reviews obligations, terms, data scope, and audit rights.
- **Procurement:** ensures requirements for evidence, incident notification, subprocessors, and inspection rights are embedded in selection and contracting.
- **Business/data owner:** confirms criticality, data types, processing flows, and operational impact.
- **Third-party risk management:** maintains methodology, records, review schedules, and portfolio reporting.
- **Approver:** decides on approval, conditional approval, or rejection within authority.
- **Internal audit:** independently evaluates processes and evidence within assigned scope.

One person may hold multiple roles in smaller organizations, but accountability and approval authority must be clearly documented. Evidence evaluators should not self-approve exceptions beyond their authority.

## 20. Common Mistakes When Evaluating Vendor Evidence

| Mistake | Consequence | How to improve |
|---|---|---|
| Looking only at certificates or logos | Unknown whether service and location are in scope | Read scope, legal entity, validity dates, and exclusions |
| Treating SOC Type II as absolute assurance | Ignores reporting period, exceptions, and CUECs | Read system description, test results, CUECs, and subservice organizations |
| Using old reports without checking gaps | Misses post-period changes or incidents | Request bridge information or updated evidence |
| Accepting only self-attested questionnaires | Claims remain unverified | Require supporting docs or independent assurance per risk level |
| Not checking out-of-scope APIs or integrations | Misses components actually used by the organization | Compare test scope against architecture and data flows |
| Ignoring carve-outs | Fails to assess dependent providers | Collect separate evidence or alternative measures |
| Confusing policy with operation | Overestimates control effectiveness | Combine policy with logs, tickets, reports, and test results |
| Failing to convert CUECs into internal controls | Vendor complies while customer fails its own obligations | Assign owner, frequency, and evidence for each CUEC |
| Not tracking unresolved findings | Gaps persist without governance decisions | Record owner, deadline, retest, and residual risk |
| Collecting excessive sensitive documents | Increases storage and sharing risk | Enforce minimum necessary evidence per risk |
| Treating missing evidence as compliant | Produces unsupported conclusions | Use "not verified" status and request additions |
| Failing to update when vendor changes | Assessment no longer reflects current service | Set trigger events and review schedules |

## 21. Practical Exercise

An enterprise hires a vendor providing a cloud-based HR management platform. The service stores employee records, payroll data, and contract files. The vendor supplies an ISO/IEC 27001 certificate, a SOC 2 Type II report, a penetration test summary, and a completed security questionnaire.

Upon review, the assessment team notes:

- The certificate covers the legal entity providing the platform, but a support location is unclear.
- The SOC 2 reporting period ended several months prior to the current assessment date.
- The SOC report specifies CUECs requiring customers to review user access and monitor logs.
- An auxiliary storage service is carved out.
- The penetration test covers only the web application, excluding the payroll integration API.
- The questionnaire answers "Yes" for data encryption without attaching supporting documents.

Perform the following:

1. Classify each evidence item and identify the claim it supports.
2. Check the scope, period, and limitations of each document.
3. Identify the CUECs the enterprise must execute.
4. Evaluate evidence for the integration API and the auxiliary storage service.
5. Identify at least four evidence gaps or control gaps.
6. Propose supplemental evidence, owners, and deadlines.
7. Define conditions for conditional approval or service rejection.
8. Propose an evidence tracking schedule during the contract term.

**Analysis Hints:** The certificate requires verifying support location scope. SOC 2 requires reading system description, CUECs, carve-out sections, and post-period updates. The enterprise must perform access reviews and log monitoring itself; it cannot rely on the SOC report to replace those activities. The payroll API is untested, requiring supplemental test reports or separate evaluation. The auxiliary storage service needs assurance evidence or compensating measures. The encryption claim in the questionnaire must be backed by architecture docs, encryption descriptions, independent confirmation, or appropriate evidence. The risk owner reviews residual risk and submits for approval per authority; if critical gaps remain unaddressed, data or functionality can be restricted or integration delayed.

## 22. Pre-Conclusion Checklist for Vendor Assessment

- [ ] Vendor and service are classified by criticality.
- [ ] Risk scenarios, data, access privileges, and processing flows are defined.
- [ ] Evidence is mapped to specific requirements and control objectives.
- [ ] Issuer and authenticity have been verified.
- [ ] Legal entity, services, locations, and in-scope systems are confirmed.
- [ ] Reporting period, issue date, and time gaps are recorded.
- [ ] Opinion, exceptions, findings, and remediation status have been reviewed.
- [ ] CUECs and shared responsibilities have been converted into internal controls.
- [ ] Critical subservice organizations and subprocessors are assessed.
- [ ] Penetration test and vulnerability evidence cover the exact service, APIs, and environment.
- [ ] Operational evidence is distinguished from policies and claims.
- [ ] Evidence gaps, control gaps, and residual risk have owners and actions.
- [ ] Conditional approval or rejection decision aligns with delegation authority.
- [ ] Documents are stored, protected, and retrievable per rules.
- [ ] Review schedule and refresh trigger events are defined.

## 23. Conclusion

Evaluating vendor evidence is the process of verifying whether vendor-supplied documents and data are relevant, in scope, authentic, current, complete, and reliable enough to support decisions. Evaluators must carefully examine assurance reports, certifications, test results, findings, CUECs, subservice organizations, and time gaps, while distinguishing claims from evidence and conclusions. When evidence is linked to requirements, controls, risk owners, and gap-treatment actions, organizations can evaluate vendors commensurate with risk, manage shared responsibilities, and maintain oversight throughout the service lifecycle.
