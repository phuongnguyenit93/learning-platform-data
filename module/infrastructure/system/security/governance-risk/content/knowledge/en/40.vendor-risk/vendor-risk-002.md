# Vendor security questionnaire

## Lesson Objectives

After this lesson, learners can:

- Explain the purpose and limitations of a vendor security questionnaire.
- Determine the scope, criticality, and appropriate question types aligned with the vendor's service, data, and access privileges.
- Design clear, answerable questions that request corresponding evidence.
- Evaluate responses, check consistency, and verify evidence rather than relying solely on self-attestation.
- Categorize findings, assess risks, and define treatment actions or engagement conditions.
- Manage questionnaires across the vendor lifecycle and update them when services or contexts change.

## 1. What is a Vendor Security Questionnaire?

**A vendor security questionnaire is a structured set of questions sent to a vendor to gather information about how they manage information security, protect data, operate services, and handle risks associated with the delivered service.** The questionnaire helps the organization understand the controls the vendor claims to apply, identify topics requiring clarification, and determine the depth of further due diligence.

In third-party risk management, a vendor may store data, process transactions, operate infrastructure, support users, develop software, or hold access to the organization's environment. An incident at a vendor can impact confidentiality, integrity, availability, contractual obligations, and the organization's operational continuity.

A questionnaire is an information-gathering tool during due diligence. It helps standardize questions across vendors, record responses, and pinpoint topics needing further inspection. However, self-attested vendor answers do not by themselves prove that controls are implemented or operating effectively. The organization must examine evidence, scope of application, currency, and reliability of the information.

For example, a vendor answers "Yes" to the question "Is customer data encrypted?". This answer does not indicate which data is encrypted, whether it is encrypted in transit or at rest, what algorithms and key management practices are used, which systems are out of scope, or whether the control is tested. A meaningful answer requires clarification through an appropriate description and supporting evidence.

## 2. Purpose and Limitations of a Questionnaire

### Purpose

A questionnaire can support the following objectives:

- **Initial screening:** gain a preliminary understanding of the vendor's information security capabilities and management practices prior to selection.
- **Pre-contract due diligence:** identify risks and conditions to address before signing or permitting connectivity.
- **Service-specific assessment:** clarify controls related to specific data, infrastructure, integrations, and access privileges.
- **Gap identification:** uncover missing, incomplete, unverified, or non-compliant controls.
- **Decision support:** provide inputs for approval, remediation requests, scope restrictions, additional contract terms, or non-engagement decisions.
- **Periodic tracking:** refresh information when services, systems, subcontractors, or the threat landscape change.
- **Recordkeeping:** retain questions, answers, evidence, observations, decisions, and actions for traceability.

### Limitations

A questionnaire does not fully replace technical assessments, audits, testing, contract reviews, or on-site verification. A lengthy questionnaire does not guarantee due diligence quality; too many irrelevant questions create overhead without clarifying critical risks.

Key limitations to recognize:

- Responses may be incomplete, outdated, misinterpreted, or reflect paper policies rather than actual operations.
- A vendor may provide a generic certification or report covering multiple services, while the organization's service is only partially covered.
- Evidence may be restricted by confidentiality, contracts, or vendor obligations to other customers.
- Responses may omit subcontractors or external service components.
- A point-in-time questionnaire does not automatically reflect subsequent changes.
- Aggregate scores can obscure a severe finding if criteria and escalation rules are poorly designed.

Therefore, questionnaires must be combined with vendor classification, service-specific risk assessment, evidence verification, contract clauses, and ongoing monitoring throughout the relationship.

## 3. Starting from the Service and Risk Level

Do not send the same questionnaire to every vendor. First, understand the service being provided and how it relates to the organization's objectives.

### Identifying the Service and Data Flows

Clarify:

- What function does the vendor perform, and which processes does the service support?
- Does the service process, store, transmit, or access organizational/customer data?
- What types of data are processed: public, internal, confidential, personal, financial, or other sensitive data?
- Where is data stored, how is it transmitted, and who can access it?
- Does the vendor have access to production environments, privileged accounts, or internal systems?
- Does the service rely on any subcontractors, cloud platforms, or external services?
- If the service is disrupted, how and for how long can the organization continue operating?
- Is it difficult to replace the vendor or migrate data out?

Data flows should be described in enough detail to identify touchpoints and assessment scope. For example, a notification email vendor may receive email addresses and message content; a payment processor may handle transaction data and integrate directly with critical systems. These two services require different levels of due diligence.

### Classifying Criticality

Organizations can classify vendors or services by risk level, such as low, medium, high, and critical. Criteria may include:

- Sensitivity and volume of processed data.
- Access privileges to organizational systems, networks, or accounts.
- Importance of the service to business operations.
- Potential impact on customers, employees, or partners.
- Relevant legal, regulatory, and contractual obligations.
- Dependency on the vendor and substitutability.
- Number, dependency level, and location of subcontractors.
- Resilience, maximum tolerable downtime, and risk concentration.

Illustrative classification:

| Tier | Reference service characteristics | Due diligence approach |
|---|---|---|
| Low | No sensitive data processed, no internal system access, limited operational impact. | Abbreviated questionnaire, confirmation of basic clauses, and review on an appropriate cycle. |
| Medium | Processes internal or limited personal data; manageable operational impact. | Topic-based questionnaire, evidence required for key controls, and periodic review. |
| High | Processes sensitive data, integrates with critical systems, or holds significant access. | In-depth assessment, independent report review, subcontractor clarification, and contractual conditions. |
| Critical | Essential service, high-impact data, high dependency, or hard to replace. | Enhanced due diligence, continuous evaluation, continuity/exit plans, and clear escalation mechanisms. |

This is an illustrative model. Organizations must define criteria and thresholds based on their operations, risk appetite, and actual obligations. Classification should be tied to a specific service; the same vendor may deliver one low-risk service and one high-risk service.

## 4. Defining Questionnaire Scope and Structure

After classifying the service, determine which questions are needed to assess risk. The questionnaire can be organized by control domains.

| Control domain | Topics to examine |
|---|---|
| Information security governance | Policies, accountability, risk management, leadership oversight, and exception mechanisms. |
| Asset and data management | Inventory, classification, ownership, retention, sharing, deletion, and data return. |
| Access management | Authentication, least privilege, privileged accounts, access reviews, and revocation. |
| Encryption and key management | Protection of data in transit/at rest, key management, lifecycle, and key access. |
| Infrastructure and application security | Configuration, patching, secure development, testing, segmentation, and change management. |
| Monitoring and detection | Logging, alerting, anomaly monitoring, retention periods, and handling procedures. |
| Incident response | Intake, triage, investigation, notification, coordination, and post-incident lessons. |
| Backup and recovery | Frequency, backup protection, restore testing, RTO/RPO, and redundancy plans. |
| Personnel and awareness | Pre-employment screening where appropriate, training, role changes, and offboarding. |
| Physical security | Access controls, area monitoring, and equipment protection. |
| Subcontractors and supply chain | Inventory, due diligence, flow-down obligations, monitoring, and subcontractor changes. |
| Privacy and compliance | Data processing roles, purpose, retention, data subject requests, and related obligations. |
| Service change management | Notification of changes to architecture, locations, access privileges, personnel, or service terms. |
| Exit and portability | Data return/deletion, transition support, export formats, and access termination. |

Not every domain needs to be included in every questionnaire. Select domains relevant to the service and risk level. If the service does not process personal data, detailed questions about data subject request workflows may be unnecessary, though the non-applicability conclusion should be documented.

## 5. Designing Good Questions

A well-designed question helps the vendor understand what to answer and helps the organization identify what evidence to review. Questions should be specific, neutral, scoped, and avoid bundling multiple independent issues into a single prompt.

### Writing Clear and Verifiable Questions

Avoid overly broad questions such as "Is the vendor secure?" or "Are best practices applied?". Convert them into verifiable questions:

**Broad question:** "Does the vendor manage access well?"

**More specific question:** "Does the vendor require approval prior to granting access to the production environment of this service? Please describe the approvers, how privileges are restricted, and evidence of the most recent access review."

### Scoping Questions to the Service

A vendor may have multiple products, data centers, and operating entities. Questions must specify the service, environment, data types, and scope being assessed. If requesting certifications or independent reports, confirm that the report covers the exact legal entity, service, locations, and timeframe.

### Splitting Multi-Part Questions

Do not bundle "Are MFA, encryption, backups, and monitoring applied?" into a single Yes/No answer. A vendor may partially comply but be unable to clearly articulate gaps. Split them into separate questions and allow descriptions of scope and exceptions.

### Requiring Structured Responses

Each question can include the following fields:

- Answer: Yes, No, Partial, Not Applicable, or Undetermined.
- Description: how the control is implemented and its coverage scope.
- Evidence: referenced documents or reports.
- Exceptions: uncovered systems, locations, user groups, or conditions.
- Owner: point of contact able to confirm the information.
- Last updated: date when the information was confirmed.

Do not force Yes/No answers on questions requiring explanation. "Not Applicable" must include justification tied to service scope; "Undetermined" indicates missing information requiring follow-up.

## 6. Example Questions by Control Domain

The following questions are examples for designing a questionnaire; adapt them to the service, risk level, and contractual requirements.

### Governance and Accountability

- Does the vendor have an information security policy approved by management and reviewed periodically?
- Who is accountable for information security of the delivered service?
- How are information security risks identified, assessed, tracked, and escalated?
- How are control exceptions approved, time-bound, and reviewed?

### Data and Privacy

- What categories of organizational/customer data are collected, processed, stored, or transmitted by the service?
- In which countries/regions is data stored, and which parties can access it?
- What criteria does the vendor use to classify, restrict access to, retain, and delete data?
- Upon service termination, how is data returned or deleted, and is confirmation evidence provided?

### Access Management

- Under what roles is access approved for employees and contractors?
- Is MFA enforced for remote access and privileged accounts within the service scope?
- How frequently are privileges reviewed and who certifies them?
- How quickly are accounts disabled or revoked after a user leaves or changes roles?
- Are privileged access sessions logged and monitored?

### Technical Security

- How does the vendor manage baseline configurations and detect misconfigurations?
- By what criteria or timelines are vulnerabilities evaluated, prioritized, and remediated?
- Are production changes tested, approved, and logged?
- In which components is data encrypted in transit and at rest? Who manages the keys?
- Is the application security-tested before release and after material changes?

### Monitoring and Incident Response

- Which events are logged, how long are they retained, and who has access?
- Under what process are critical alerts received and handled?
- Under what conditions and timelines does the vendor notify customers of an incident affecting the service or data?
- Is there a process for joint investigation, evidence preservation, and incident status updates?
- Are incidents and near misses analyzed for root cause with corrective actions tracked?

### Business Continuity and Recovery

- Does the service have a business impact analysis and business continuity plan?
- How are RTO (Recovery Time Objective) and RPO (Recovery Point Objective) defined?
- Are backups protected against unauthorized modification/deletion and periodically restore-tested?
- Did the most recent exercise meet published objectives? If not, what actions remain open?

### Subcontractors and Supply Chain

- Which subcontractors participate in delivering or supporting the service?
- How does the vendor assess the information security of subcontractors prior to engagement?
- Are security requirements flowed down into subcontractor contracts?
- Through what mechanism are customers notified of or permitted to object to subcontractor changes?
- How does the vendor monitor incidents and risks arising from subcontractors?

## 7. Requesting and Evaluating Evidence

Evidence helps verify whether responses are accurate for the service and assessment timeframe. Request the right type of evidence for each question, avoiding demands for overly broad or irrelevant documents.

| Evidence type | What it helps verify | Limitations to consider |
|---|---|---|
| Policies/procedures | Designed objectives, responsibilities, and requirements. | Does not prove procedures are followed in practice. |
| Architecture/data flow diagrams | Components, connections, storage locations, and service scope. | May be outdated or omit actual configurations. |
| Independent audit/certification reports | Certain controls assessed against defined criteria and scope. | Must check reporting period, scope, exceptions, opinion, and covered services. |
| Security test reports | Test results within a specific scope and point in time. | Does not prove zero vulnerabilities; review scope, methodology, and remediation actions. |
| Configurations and system screenshots | Configuration state at the time of collection. | May not prove continuous operation or all environments. |
| Logs and operational reports | Actual activity, timestamps, and event handling. | Must verify integrity, scope, data period, and originating source. |
| Exercise/recovery records | Ability to execute procedures under test conditions. | Results may not represent all scenarios or production load. |
| Contracts and schedules | Obligations, liabilities, audit rights, notification, and data handling. | Paper terms must be cross-checked against operational reality. |

### Checking Evidence Suitability

When receiving evidence, verify:

1. **Right entity:** does the document pertain to the legal entity and service under assessment?
2. **Right scope:** are relevant systems, locations, data, and subcontractors covered?
3. **Right timeframe:** is the document still valid and covering the period under review?
4. **Sufficient content:** are exceptions, limitations, conditions, or unresolved findings disclosed?
5. **Clear provenance:** who created it, who approved it, and when was it issued?
6. **Verifiable:** can the organization cross-reference it against other sources, reports, or evidence?

For example, a management system certificate may confirm certified scope against a specific standard, but does not automatically prove every vendor service is covered. Read the scope statement, locations, exclusions, and validity dates.

### Protecting Information During Evidence Exchange

A vendor may be unable to share detailed network diagrams, source code, or reports containing other customers' information. The organization should agree on secure channels and suitable alternative evidence, such as independent audit summaries, redacted excerpts, or supervised viewing sessions.

Never ask vendors to send passwords, secret keys, access tokens, or unrelated customer data. All evidence must be stored and shared in accordance with both parties' information protection rules.

## 8. Evaluating Responses and Verifying Consistency

Do not score immediately upon receiving a completed questionnaire. First check for completeness and plausibility.

### Detecting Missing or Contradictory Responses

Indicators requiring clarification:

- Answering "Yes" without describing scope or providing evidence.
- Claiming "all systems" while the report covers only one location or one product.
- Policy states quarterly reviews, yet operational records show only one review per year.
- Independent report notes exceptions, yet the questionnaire states "No findings."
- Vendor claims no subcontractors are used, yet architecture shows reliance on an external platform.
- Data location or incident notification timeline differs from contract terms.

When contradictions arise, do not assume the more favorable answer. Log the clarification question, request the vendor to confirm the accurate version, and update the evidence.

### Classifying Responses

Reference classification scheme:

| Status | Meaning | Next action |
|---|---|---|
| Compliant | Appropriate control exists with clear scope and sufficiently reliable evidence. | Record and continue assessing other domains. |
| Partially compliant | Control exists but has limitations or exceptions. | Clarify scope, impact, and remediation plan. |
| Non-compliant | Control is missing or fails to address a critical requirement. | Assess risk, escalate, and define engagement conditions. |
| Unsubstantiated | Vendor affirms the control exists but has not proven it. | Request appropriate evidence or conduct enhanced assessment. |
| Not applicable | Question does not apply to the service per verified scope. | Document rationale and approver. |
| Undetermined | Response is unclear, contradictory, or awaiting verification. | Track open question and response deadline. |

"Unsubstantiated" does not mean the control certainly does not exist, nor should the organization mark an unverified control as effective. Accurately reflect the level of uncertainty in the assessment outcome.

## 9. Scoring and Risk Rating Vendors

Some organizations use a scoring scale to compare results and prioritize due diligence. Scoring systems must be pre-defined, consistently applied, and must not mask critical findings.

### Scoring by Question or Control Domain

Example compliance scoring scale:

| Score | Compliance level | Reference interpretation |
|---:|---|---|
| 0 | Non-compliant | No appropriate control exists or there is evidence of severe control failure. |
| 1 | Limited compliance | Measures exist but lack substantial scope, implementation, or evidence. |
| 2 | Partial compliance | Basic controls exist but gaps require remediation. |
| 3 | Good compliance | Controls are appropriate, implemented, with operational evidence; minor limitations remain. |
| 4 | Full compliance | Appropriate scope, stable control operation, periodically monitored and verified. |

Higher scores indicate stronger compliance on this scale. Organizations must pre-define how to handle unsubstantiated and not-applicable answers; do not automatically award maximum points for "Not Applicable."

### Weighting by Criticality

Not every question carries equal significance. MFA for privileged accounts, incident notification, protection of sensitive data, or recovery capability of a critical service may carry higher weight than lower-impact topics. Weights must be grounded in objectives and risk levels, never adjusted after seeing results to make overall scores look more favorable.

A reference calculation multiplies each question's score by its weight, then aggregates by domain. Pre-define score normalization and handling of non-applicable items, missing evidence, and exceptions. A scoring formula is not an incident probability and does not replace expert judgment.

### Escalation Rules

Certain findings must trigger escalation regardless of average score, such as:

- Vendor holds privileged access without strong authentication or traceability.
- Sensitive data is processed outside approved scope or in unclear storage locations.
- No incident notification mechanism aligns with applicable obligations and timelines.
- Unresolved critical findings appear in independent reports or testing.
- Inability to recover a critical service or demonstrate usable backups.
- Vendor refuses to provide essential information or provides unresolved contradictory answers.

Final outcomes should combine scores, critical findings, confidence levels, scope, and service context. A vendor with a good average score may still be unsuitable if a severe gap affects critical data or services.

## 10. From Questionnaire Results to Decision

Questionnaire results are an input to risk governance decisions, not an automated decision. Depending on risk level and authority, the organization may:

- Approve the vendor within defined scope and conditions.
- Require a remediation plan before signing the contract or connecting systems.
- Grant conditional approval, restricting data/access and setting remediation deadlines.
- Request additional evidence, technical assessments, or independent reports.
- Negotiate contract clauses on security, incident notification, audit rights, subcontractors, data return/deletion, and service termination.
- Decline selection or discontinue the service if risk cannot be reduced to acceptable levels or mandatory obligations cannot be met.

Service owners must participate because they understand dependencies and business impact. Information security evaluates controls and technical risks; legal/compliance reviews obligations; vendor management checks commercial and contractual terms; authorized approvers decide according to internal authority matrices.

Indemnification or insurance clauses should not be treated as measures that eliminate information security risk. Such clauses may allocate some liability or financial loss, but they do not prevent data breaches or service disruptions.

## 11. Tracking Remediation Actions

Every gap must be recorded as a trackable action. Records should contain:

| Field | Contents |
|---|---|
| Finding ID | Identifier linked to the question and control domain. |
| Gap description | What is unmet, scope, and evidence. |
| Risk level | Impact on data, service, obligations, and operations. |
| Required action | Specific steps to close the gap or reduce risk. |
| Owner | Vendor contact and internal tracker. |
| Due date | Completion date and interim milestones. |
| Completion evidence | Documentation, configuration, logs, test results, or independent confirmation. |
| Status | New, in progress, pending verification, completed, or overdue. |
| Decision | Accept, conditionally accept, escalate, or reject. |

Do not close a finding simply because a vendor submits a plan or claims remediation. Verify evidence matching the action. For example, if the vendor commits to enabling MFA, verify account scope and configuration reports rather than accepting a confirmation email alone.

For conditional approvals, document interim controls, service restrictions, approver, expiration date, and escalation triggers if the vendor fails to complete actions. Never let overdue actions linger without reassessing risk.

## 12. Managing Questionnaires Across the Vendor Lifecycle

Due diligence does not end upon contract signature. Risk can shift when the vendor updates services, changes subcontractors, migrates data, experiences incidents, or modifies access privileges.

```mermaid
flowchart TD
    A[Propose vendor engagement] --> B[Classify service and risk]
    B --> C[Select questionnaire and evidence]
    C --> D[Vendor responds]
    D --> E[Review and verify]
    E --> F[Assess risks and gaps]
    F --> G[Decision and engagement conditions]
    G --> H[Monitor actions and service]
    H --> I[Periodic review or upon change]
    I --> C
    H --> J[Terminate service and verify exit]
```

### Before Selection or Contracting

Identify the service, data, access privileges, subcontractors, processing locations, and criticality. Send the tailored questionnaire, request evidence, assess gaps, and define conditions to be completed prior to start.

### During Service Onboarding

Confirm that actual architecture and data flows match declared information. Verify that accounts, access privileges, integrations, security configurations, incident contacts, and monitoring mechanisms are in place.

### During the Relationship

Review periodically based on risk level and event triggers. Request questionnaire updates, control reports, incident information, or fresh evidence. Triggers include changes in service, subcontractors, processing locations, access privileges, ownership structure, major incidents, or audit findings.

### Upon Service Termination

Verify that data is returned or deleted as agreed, accounts and connections are revoked, assets are handed over, and surviving obligations are maintained. Questionnaires and due diligence records must be retained according to organizational retention rules.

## 13. Managing Subcontractors and Supply Chain Risk

Vendors may rely on numerous other parties to deliver services. A cloud vendor may use third-party identity, monitoring, storage, or support services. Assessing only the direct contracting entity while ignoring critical dependencies leaves the organization blind to full risk.

Clarify:

- List of subcontractors and the functions they perform.
- Data types or access privileges held by each party.
- Relevant processing and storage locations.
- How the direct vendor vets and monitors subcontractors.
- Whether security, incident notification, and investigation cooperation obligations flow down.
- Notification mechanisms when subcontractors are changed or added.
- Fallback options if a subcontractor ceases service.

Not all subcontractors carry equal risk. Prioritize parties processing sensitive data, holding privileged access, or providing essential components. If a vendor cannot disclose detailed information due to confidentiality, request suitable independent evidence or confirmation to understand scope and controls.

## 14. Metrics for Tracking Vendor Due Diligence Quality

Metrics help organizations monitor progress and quality of the questionnaire process. Reference metrics include:

| Metric | Meaning | Notes |
|---|---|---|
| % of vendors classified prior to use | Completion rate of risk tiering. | Specify whether denominator is new vendors or entire portfolio. |
| % of questionnaires completed on time | Ability to collect information on schedule. | Completion does not equate to quality responses. |
| % of critical answers with evidence | Verification depth of key controls. | Count only relevant and valid evidence. |
| Open high-risk findings | Unresolved significant gaps. | Analyze by service and days overdue. |
| % of overdue remediation actions | Ability of vendor and organization to fulfill commitments. | Track owners and escalation mechanisms. |
| Average due diligence duration | Time from initiation to decision. | Do not optimize speed by skipping critical checks. |
| % of vendors reviewed on schedule | Continuity of post-contract oversight. | Cycle should be driven by risk level and trigger events. |
| % of subcontractor changes assessed | Control over supply chain changes. | Cross-check against notifications and subcontractor lists. |

Each metric needs a definition, data source, frequency, owner, and alert threshold. Never use the raw count of questionnaires sent as the sole measure of vendor risk management effectiveness.

## 15. Integrated Example: Assessing a Cloud Service Vendor

An enterprise wants to engage a cloud vendor to store customer data and run an order-processing application. The service connects to the enterprise's identity system, processes personal data, and relies on several subcontractors.

### Defining Scope

The due diligence team records:

- Data: contact details, order history, and transaction records.
- Access privileges: vendor personnel can assist operations; admin accounts can configure the environment.
- Availability: prolonged disruption could halt order intake.
- Dependencies: storage, backup, monitoring, and technical support services.
- Criticality: high or critical per internal criteria, determined by impact analysis and substitutability.

### Selecting Questions and Evidence

| Topic | Question | Required evidence |
|---|---|---|
| Privileged access | How are admin accounts provisioned, protected, and reviewed? | MFA report, account list, review records, and session logs. |
| Encryption | In which components is data encrypted in transit and at rest? | Encryption architecture, key management description, and service scope. |
| Incidents | How does the vendor notify and coordinate investigations? | Procedure, contract clauses, exercise records, or sanitized incident records. |
| Recovery | What RTO/RPO does the service achieve and how is it tested? | Exercise reports, restore results, and availability reports. |
| Subcontractors | Which parties process data or provide essential components? | List, functions, locations, and subcontractor due diligence mechanism. |

### Evaluating Responses

The vendor provides an independent control report, but it covers only the storage platform and excludes administrative support services. The questionnaire states MFA is applied to "all accounts," yet an appendix notes emergency accounts are exempt. The vendor also has not provided recovery test results for the order application.

The assessment team must not conclude the entire service is compliant. They must request clarification on report scope, the list of exempted accounts, compensating controls for emergency accounts, and service-specific recovery evidence. If gaps involving admin access or recovery capability could cause severe impact, escalate per internal criteria.

### Decision and Tracking

The organization may require the vendor to enforce MFA for in-scope accounts, provide recovery test evidence, and clarify subcontractors before ingesting production data. If granted conditional approval, the decision must document data limits, access restrictions, approver, expiration date, and suspension or escalation triggers if unfulfilled.

Once live, the organization monitors incidents, subcontractor changes, control reports, and open actions. The initial questionnaire serves as a baseline and must be updated as services or context evolve.

## 16. Common Pitfalls When Using Vendor Security Questionnaires

- **Sending the same questionnaire to all vendors:** questions are disproportionate to the service and risk, wasting effort while missing critical issues.
- **Asking only Yes/No questions:** fails to capture scope, exceptions, execution, and evidence.
- **Failing to scope to the service:** enterprise-level answers do not prove controls for the specific product or environment in use.
- **Trusting self-attestation completely:** skipping verification of reports, configurations, logs, and scope.
- **Accepting out-of-scope certifications:** certifications may exclude the specific legal entity, location, or service.
- **Ignoring exceptions:** strong controls across most systems can still leave severe gaps in privileged accounts.
- **Mechanical scoring:** average scores mask critical findings or missing evidence.
- **Skipping subcontractor evaluation:** misses supply chain dependencies.
- **Failing to link results to contracts:** findings are noted without contractual conditions, audit rights, or remediation obligations.
- **Not monitoring post-signature:** initial information goes stale yet continues to be treated as current state.
- **Mismanaging exchanged data:** sensitive documents sent via insecure channels or retained beyond necessary scope.
- **Closing findings on promises:** failing to verify completion evidence and actual effectiveness.

## 17. Applied Exercise

An e-commerce company plans to outsource customer support operations to an external vendor. The vendor needs access to the support ticketing system, partial visibility into order details, and the ability to download customer-submitted attachments. The service operates across multiple locations and uses a subcontractor for the contact center platform.

**Requirements:**

1. Classify the service's risk level and explain the criteria used.
2. Identify data flows, access privileges, and participating parties within scope.
3. Design at least 12 questionnaire items across governance, data, access, monitoring, incidents, subcontractors, and service termination.
4. For each question, specify the response type and suitable evidence.
5. Create three hypothetical responses—one compliant, one partially compliant, and one unsubstantiated—and analyze how to handle each.
6. Define escalation criteria for critical findings and how to evaluate residual risk.
7. Propose contractual conditions and post-deployment monitoring metrics.

**Analysis Hints:**

- Because the service views order data and customer files, examine data classification, access controls, downloads, and local storage.
- Clarify operating locations, vendor users, MFA mechanisms, endpoints, logging, and access revocation.
- The contact center platform and subcontractors may process data; clarify roles, locations, security obligations, and change notification mechanisms.
- Evidence may include data flow diagrams, access matrices, access configurations, monitoring reports, incident procedures, and subcontractor lists.
- If the vendor cannot prove download restrictions or endpoint controls, assess impact and consider restricting privileges or requiring additional safeguards.
- Contractual conditions may cover processing purpose, data limits, incident notification, audit rights, subcontractors, data return/deletion, and transition support.

## Key Takeaways

- A vendor security questionnaire is an information-gathering tool for vendor security due diligence; self-attestation does not replace verification.
- Start from the service, data flows, access privileges, criticality, and dependencies before selecting questions.
- Questions must be clear, properly scoped, split by topic, and require appropriate descriptions and evidence.
- Verify evidence by entity, scope, timeframe, content, provenance, and verifiability.
- Distinguish among compliant, partially compliant, non-compliant, unsubstantiated, not applicable, and undetermined statuses.
- Scoring only supports prioritization; critical findings and escalation triggers must be evaluated separately.
- Results must tie into decisions, contracts, remediation actions, owners, and deadlines.
- Due diligence continues throughout the vendor lifecycle, covering service changes, subcontractors, and relationship termination.

A vendor security questionnaire is valuable when it helps an organization understand the real risks of a service and verify vendor commitments. Proper classification, well-crafted questions, evidence verification, and action tracking enable organizations to make informed engagement decisions while maintaining data and operational protection across the service lifecycle.
