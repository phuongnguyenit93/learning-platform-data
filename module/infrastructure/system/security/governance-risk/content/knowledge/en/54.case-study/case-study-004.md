# Third-Party Risk Governance

Enterprises increasingly rely on vendors to operate cloud platforms, process payments, store data, support customers, manage HR, and deliver technical services. Outsourcing helps organizations access specialized capabilities and deploy rapidly, yet it also expands the risk boundary. A vendor may access sensitive data, operate critical components, or depend on multiple subprocessors that the customer does not manage directly.

**Third-party risk management (TPRM)** is the process of identifying, assessing, treating, and monitoring risks arising from external organizations providing products, services, or support for enterprise operations. Scope may include direct vendors, contractors, partners, data processors, and subcontractors with significant impact on services.

This lesson uses a scenario of an enterprise deploying a SaaS customer care platform to practice the complete third-party risk governance lifecycle: scoping, criticality tiering, due diligence, risk assessment, control selection, contract negotiation, exception approval, operational monitoring, incident response, and relationship termination. The scenario demonstrates that accountability does not end when a contract is signed or when a vendor presents a certification; organizations must maintain oversight, traceability, and control over residual risk.

## Learning Objectives

After this lesson, learners will be able to:

- Identify risks from direct vendors and the third-party supply chain.
- Classify vendors by criticality, data, and access privileges.
- Design due diligence processes prior to selection and throughout the contract lifecycle.
- Evaluate evidence covering security, privacy, business continuity, and subprocessor management.
- Build risk registers, treatment plans, and residual risk acceptance decisions.
- Translate security requirements into contractual clauses and service criteria.
- Design continuous monitoring, metrics, reassessments, and escalations.
- Coordinate incident response involving vendors and preserve evidence.
- Manage changes, service termination, data return/deletion, and exit plans.
- Maintain traceable records supporting decisions, audits, and improvements.

## 1. Scenario Context

### 1.1. The Enterprise and Service Need

The hypothetical enterprise **An Phuc Retail** operates in omnichannel retail. The company has a website, mobile app, customer care center, and order management system. Customer data is used to support transactions, handle complaints, and improve service.

Executive management approves a program to replace the legacy customer care tool with the SaaS platform **CareCloud**. The new service provides:

- Management of customer profiles and support tickets.
- API integration with internal order and CRM systems.
- Storage of communication histories, attachments, and contact details.
- Service quality analytics dashboards.
- Technical support and platform operations from the vendor.

CareCloud proposes using a cloud provider to host the platform and an operational support unit in another region. The vendor also uses a notification service and an analytics tool to support operations.

### 1.2. Data and Access Privileges

The platform is expected to process:

- Full names, phone numbers, emails, and customer IDs.
- Order histories and support requests.
- Conversation contents and customer-uploaded files.
- Transaction details necessary for support.
- Customer care staff data and activity logs.

An Phuc employees authenticate via enterprise identity accounts. A CareCloud support team may be granted technical access during troubleshooting. APIs connecting to the CRM and order systems authenticate using credentials managed by both parties.

### 1.3. Stakeholders

| Stakeholder | Role in Scenario |
|---|---|
| An Phuc Retail | Customer, owner of processing purposes, and service usage decision maker |
| CareCloud | Direct SaaS vendor |
| Cloud hosting provider | Infrastructure provider used by CareCloud |
| Support partner | Technical support unit contracted by CareCloud |
| Notification provider | Notification delivery service |
| Analytics provider | Platform usage analytics service |
| End customers | Data subjects whose data is processed |
| Internal An Phuc teams | Business, customer care, IT, information security, legal, procurement, and risk management |

### 1.4. Decision Required

An Phuc must decide whether customer data and support processes are permitted on CareCloud, under what conditions, and who holds authority to accept residual risk. The decision must rest on service criticality, data types, vendor access privileges, resilience, supply chain, and applicable obligations.

## 2. Step 1 - Identifying and Inventorying Third Parties

Third-party risk governance begins with knowing which external parties and services the organization depends on. Managing only contracts recorded by procurement risks missing SaaS tools adopted independently by technical teams, subprocessors, or integrated components.

### 2.1. Defining Vendor Scope

An Phuc inventories CareCloud and related parties, recording:

- Legal entity name and service name.
- Internal business owner and technical owner.
- Supported products, functions, and processes.
- Types of data provided, stored, or processed.
- Integrated systems and APIs.
- Access privileges of vendor personnel.
- Service delivery, storage, and support locations.
- Known subprocessors and critical dependencies.
- Contract, SLA, start date, and expiration date.
- Risk assessment status and next review date.

### 2.2. Distinguishing Third Parties and Fourth Parties

In this scenario, CareCloud is An Phuc's direct vendor. The cloud hosting provider, support partner, notification provider, and analytics provider are subprocessors in CareCloud's supply chain. From An Phuc's perspective, these subprocessors are commonly called fourth parties.

Not all fourth parties carry the same impact. A subprocessor with access to customer data or operating a critical component can create substantial risk even though An Phuc has no direct contract with them. Assess impact and data accessibility rather than merely counting subprocessors.

### 2.3. Illustrative Dependency Inventory

| Vendor | Service | Related Data/Access | Initial Concern Level |
|---|---|---|---|
| CareCloud | Customer care SaaS platform | Profiles, support history, attachments | Very High |
| Cloud hosting provider | Hosting and processing infrastructure | Underlying infrastructure, stored data per service model | High |
| Support partner | Operational support and troubleshooting | Potential access to support sessions or production | High |
| Notification provider | Sending notifications | Contact numbers and notification content per configuration | Medium to High |
| Analytics provider | Usage analytics | Usage events and configured outbound data | Medium to High |

Concern levels in the table are initial assessments to prioritize due diligence, not final conclusions. Each party's actual data, privileges, contracts, and role must be verified.

### 2.4. Checking Inventory Completeness

The project team asks CareCloud for architecture diagrams, subprocessor lists, data flows, and descriptions of support access. An Phuc reconciles these against:

- Integration architecture and API inventory.
- Contract clauses and data processing addenda.
- Vendor service catalog and assurance reports.
- Support account lists and access mechanisms.
- Information on storage, backup, and support locations.
- List of internal systems connecting to CareCloud.

If a vendor does not disclose details of a subprocessor for security reasons, An Phuc still needs sufficient information to evaluate service type, role, accessible data, relevant regions, and change notification mechanisms. Lack of information does not mean lack of risk.

## 3. Step 2 - Criticality Tiering

The same depth of due diligence should not be applied to every vendor. Organizations must tier vendors by the impact of service disruption, data compromise, or failure to meet obligations.

### 3.1. Tiering Criteria

An Phuc uses these criteria:

- Importance of the service to business operations.
- Type and sensitivity of processed data.
- Volume of data and number of affected customers.
- Access privileges of the vendor and support personnel.
- Degree of integration with internal systems.
- Vendor substitutability.
- Time required to transition or recover.
- Dependency on subprocessors.
- Legal, contractual, and customer obligations.
- Incident history and unremediated findings.

### 3.2. Illustrative Tiering Model

| Tier | Description | Management Approach |
|---|---|---|
| Tier 1 - Critical | Service heavily impacts operations, processes sensitive data, or holds broad access | Deep due diligence, senior approval, frequent monitoring, and exit plan |
| Tier 2 - Important | Significant impact, though alternatives exist or data scope is narrower | Risk-based due diligence, periodic assessment, and finding tracking |
| Tier 3 - Standard | Low impact scope, no sensitive data processed, minimal dependency | Basic due diligence, standard terms, and periodic review |

### 3.3. Tiering CareCloud

CareCloud is classified as Tier 1 - Critical because it:

- Supports omnichannel customer care processes.
- Processes personal data and communication histories.
- Integrates with CRM and order systems.
- Involves vendor personnel who may need support access.
- Disruptions impact customer support and complaint handling.
- Migrating to another platform requires time and data handling.

This tiering determines due diligence depth, approval level, monitoring cadence, and contractual requirements.

## 4. Step 3 - Pre-Contract Due Diligence

Due diligence gathers and evaluates information to determine whether a vendor possesses capabilities, controls, and commitments commensurate with risk. Due diligence must be grounded in evidence and the specific service scope.

### 4.1. Due Diligence Domains

| Domain | Verification Questions |
|---|---|
| Governance and legal entity | Which legal entity signs the contract, who owns the service, and are ownership changes pending? |
| Information security | Are policies, risk management, access controls, encryption, logging, and vulnerability handling in place? |
| Privacy and data | Where is data processed, for what purposes, how long retained, and how deleted? |
| IAM and personnel | How are support staff granted access, are background checks performed, and is access revoked? |
| Architecture and operations | Does the service enforce tenant isolation, configuration management, patching, and monitoring? |
| Business continuity | Are backups, recovery, exercises, and RTO/RPO targets in place? |
| Incidents | Are notification, investigation, evidence preservation, and coordination procedures established? |
| Subprocessors | Are lists, approval criteria, oversight, and change notifications maintained? |
| Financial and capability | Can the vendor sustain service, support, and control investments? |
| Contract and compliance | Are security, audit rights, SLA, data processing, and termination clauses included? |

### 4.2. Evidence Requests

An Phuc asks CareCloud to provide appropriate documentation:

- Architecture and data flow diagrams.
- Shared responsibility model description.
- Information security and privacy policies.
- Independent audit or assurance reports with relevant scope.
- Applicable certifications, including scope and validity period.
- Penetration test results or shareable remediation summaries.
- Vulnerability and patch management procedures.
- IAM, privileged access, and support access procedures.
- Business continuity and recovery plans.
- Incident response and notification procedures.
- Subprocessor list and change management mechanism.
- Data return, export, and deletion procedures upon termination.

A certification or audit report does not prove every An Phuc configuration and workload is secure. Scope, period, exceptions, findings, covered services, and customer responsibilities must be examined.

### 4.3. Specific Due Diligence Questions

**Regarding Data**

- Which data does CareCloud process, and is it used for training, analytics, or proprietary purposes?
- In which regions is data stored and backed up?
- Who can access data in plaintext?
- By what mechanisms is data encrypted in transit and at rest?
- How can customers request data export, correction, and deletion?

**Regarding Support Access**

- Do support staff have individual accounts?
- Is access granted per session and time-bound?
- Is customer approval required prior to production access?
- Are support sessions logged and monitored?
- Is access revoked once the ticket concludes?

**Regarding Incidents**

- Within what timeframe does the vendor notify of incidents per contract?
- Are impact details and progress updates provided?
- Do they support log and evidence preservation?
- Who serves as the coordination point between both parties?

**Regarding Resilience**

- Does the service publish RTO/RPO targets?
- Are backups tested for restoration?
- Can customers receive data exports in a usable format?
- Is there dependency on a single region or subprocessor?

### 4.4. Evaluating Evidence Quality

Each document must be evaluated on:

- Source and authenticity.
- Covered service scope.
- Applicable period and expiration date.
- Findings, exceptions, and remediation plans.
- Assessor independence.
- Relevance to data and configurations An Phuc uses.
- Unsubstantiated gaps.

If a vendor merely answers "controls in place" without providing descriptions or supporting evidence, record it as unverified information.

## 5. Step 4 - Third-Party Risk Assessment

Following due diligence, An Phuc translates findings into assessable and treatable risk scenarios. Assessment must examine both inherent risk before controls and residual risk after considering controls.

### 5.1. Risk Statements

A risk statement may follow this structure:

> Due to [cause/condition], [risk event] may occur, leading to [consequence for objectives].

Example:

> Due to vendor and subprocessor personnel being able to access customer data during support while access scope and duration are not fully verified, data could be accessed or copied outside intended purposes, leading to a security breach, customer harm, and remediation obligations.

### 5.2. Illustrative Risk Register

| ID | Risk Scenario | Primary Impact | Controls to Verify |
|---|---|---|---|
| TPR-01 | Vendor support account abused | Customer data exposure or alteration | MFA, session-based access, approval, logging, and revocation |
| TPR-02 | Misconfiguration or platform flaw exposes data out of scope | Loss of confidentiality and remediation obligations | Tenant isolation, IAM, encryption, testing, and monitoring |
| TPR-03 | Vendor or subprocessor suffers prolonged outage | Customer care disruption | BCP, backup, RTO/RPO, manual workarounds |
| TPR-04 | Subprocessor processes data outside assessed scope | Loss of supply chain control | Subprocessor list, change notice, and appropriate objection rights |
| TPR-05 | Unable to export or delete data upon termination | Vendor lock-in and data retention | Exit clauses, export formats, deletion certificates |
| TPR-06 | API integration uses long-lived credentials | Unauthorized access to internal systems | Secret management, narrow scope, rotation, and monitoring |
| TPR-07 | Security evidence does not cover service in use | Decisions based on inadequate assurance | Scope review, gap analysis, and supplemental checks |

### 5.3. Assessing Likelihood and Impact

An Phuc uses an internal 1-to-5 scale for likelihood and impact. Each level must be defined in the organization's methodology; examples here only illustrate recording.

| Score | Likelihood | Impact |
|---:|---|---|
| 1 | Rare, few indicators and strong controls | Minor, narrow scope, easy recovery |
| 2 | Infrequent | Limited, short-lived effect |
| 3 | Possible | Significant impact on a process or team |
| 4 | High likelihood or indicators present | Major impact on data, customers, or services |
| 5 | Very high or clear exposure conditions | Severe, widespread, or difficult-to-recover impact |

Risk scores may be calculated as likelihood multiplied by impact to aid grouping. Do not treat this multiplication as exact probability or a substitute for qualitative assessment. Scenarios involving special obligations or impacts may require escalation even if combined scores are modest.

### 5.4. Hypothetical Rating Table

| Risk | Likelihood | Impact | Illustrative Score | Rating |
|---|---:|---:|---:|---|
| TPR-01 - Support access abuse | 3 | 5 | 15 | High |
| TPR-02 - Out-of-scope data access | 3 | 5 | 15 | High |
| TPR-03 - Platform outage | 3 | 4 | 12 | High |
| TPR-04 - Subprocessor risk | 3 | 4 | 12 | High |
| TPR-05 - Inability to exit service | 3 | 4 | 12 | High |
| TPR-06 - API credential exposure | 3 | 5 | 15 | High |
| TPR-07 - Insufficient evidence scope | 4 | 3 | 12 | High |

Scores are hypothetical for exercise purposes, not actual CareCloud due diligence results.

### 5.5. Reviewing Inherent and Residual Risk

Do not lower risk scores merely because a vendor states they have controls. Evaluate control design, deployment scope, and operating evidence. Where controls are unverified, risk reduction must remain conservative.

For example, CareCloud states technical support uses MFA. An Phuc must verify whether MFA applies to all support accounts, whether exceptions exist, whether sessions are logged, and whether permissions are bounded. If only MFA is confirmed while data access controls remain unknown, abuse risk stays significant.

## 6. Step 5 - Selecting Treatment Measures

After assessment, the organization decides to avoid, mitigate, transfer, or accept risk per policy and authority. In practice, vendor risks often require combining multiple measures.

### 6.1. Treatment Options

- **Avoid:** do not use the service or exclude specific data types from the service.
- **Mitigate:** add controls, restrict privileges, encrypt, monitor, build redundancy, or add clauses.
- **Transfer/share:** allocate part of liability or loss via contracts, insurance, or other mechanisms; this does not erase all organizational accountability.
- **Accept:** accept residual risk under proper authority, with rationale and re-evaluation conditions.

### 6.2. Risk-Specific Treatment Plan

| Risk | Planned Measures | Internal Owner |
|---|---|---|
| TPR-01 - Support access | Session-based access, An Phuc approval, MFA, logging, and revocation verification | IAM Lead and Service Owner |
| TPR-02 - Out-of-scope data | Verify tenant isolation, encryption, data permissions, testing, and monitoring | Data Owner and Security |
| TPR-03 - Disruption | Define RTO/RPO, test recovery, manual support procedures | Business Continuity Owner |
| TPR-04 - Subprocessors | Subprocessor list, risk-based assessment, change notices, and remediation rights | Vendor Risk Owner |
| TPR-05 - Exit difficulty | Test data export, open formats, transition plan, and deletion certificates | Procurement and IT |
| TPR-06 - API credentials | Secret vault, narrow scopes, rotation, and anomaly alerts | Integration Owner |
| TPR-07 - Missing evidence | Request supplemental documentation, independent checks, or restrict usage scope | CISO and Compliance |

### 6.3. Pre-Go-Live Conditions

An Phuc defines conditions required prior to introducing real data:

- Verify data inventory and processing flows.
- Complete support access assessment.
- Approved security and data processing terms in place.
- Incident notification mechanism and dual contacts established.
- Verify appropriate IAM, encryption, logging, and tenant isolation controls.
- Integration test and API control results obtained.
- Acceptable backup, data export, and recovery plans in place.
- Owners, monitoring metrics, and reassessment schedule established.

Any unfulfilled condition must be documented, impact-assessed, and handled per authority. Contract signing should not be treated as proof that technical conditions are implemented.

## 7. Step 6 - Embedding Requirements in Contracts

Contracts are a vital component of third-party risk control. Requirements must be specific enough to establish responsibilities, timelines, evidence, and remedies if the vendor fails to comply.

### 7.1. Clause Categories

| Clause Category | Content to Define |
|---|---|
| Service scope | Services, functions, environments, and support levels |
| Data | Data types, purpose, processing roles, and usage limits |
| Security | IAM, encryption, logging, vulnerability, and environment protection controls |
| Access rights | Personnel, support, privileged access, approval, and revocation |
| Subprocessors | Usage conditions, lists, change notifications, and liability |
| Incidents | Notification timelines, update content, coordination, and evidence |
| Audit | Assurance reports, audit rights, and finding remediation |
| SLA | Availability, support, response, and remediation |
| BCP/DR | RTO/RPO, backups, testing, and recovery assistance |
| Retention/deletion | Duration, data export, deletion, and certification |
| Termination | Handover, exit assistance, data deletion, and access revocation |
| Changes | Notice of service, region, architecture, or subprocessor changes |

Specific clauses must be reviewed by legal and subject-matter teams based on service type, laws, contracts, and negotiating leverage. The table above is a control structure, not a complete legal template.

### 7.2. Incident Notification Clauses

Contracts should define:

- Which events fall within notification scope.
- When the notification clock starts.
- Channels and contacts receiving notices.
- Minimum initial content.
- Update cadence as investigations progress.
- Support for evidence preservation and investigation.
- Coordination on remediation and recovery.
- Handling when a subprocessor is the incident source.

Timelines must be set according to applicable obligations and organizational governance needs. Do not assume a single timeline suits every incident type and service.

### 7.3. Subprocessor Clauses

An Phuc requires CareCloud to:

- Maintain a list of relevant subprocessors.
- Describe services and data categories processed by each subprocessor.
- Provide advance notice of material changes per agreed mechanisms.
- Ensure appropriate security obligations flow down to subprocessors.
- Remain contractually liable for subcontracted services within commitments.
- Support related risk assessments and incident investigations.

Rights to object or terminate upon subprocessor changes must be negotiated with clear conditions, timelines, alternatives, and service impacts.

### 7.4. SLAs and Service Metrics

SLAs may stipulate:

- Service availability targets and measurement methods.
- Support response times by severity.
- Update intervals during incidents.
- Recovery targets and applicability conditions.
- Breach reporting procedures.
- Remediation and root cause review mechanisms.

Service credits or contractual remedies do not replace risk assessment. A service credit does not restore data, customer trust, or An Phuc's obligations.

## 8. Step 7 - Approving and Managing Residual Risk

Before go-live, An Phuc compiles due diligence results, risk assessments, treatment plans, and contractual terms for approval.

### 8.1. Decision Record

The record must include:

- Intended use and business benefits.
- Service, data, and integration scope.
- Criticality tiering.
- Subprocessor list.
- Due diligence outcomes and evidence limitations.
- Risk register and inherent risk ratings.
- Existing controls and controls to add.
- Post-treatment residual risk.
- Go-live conditions and exceptions.
- Risk owner and approver.
- Reassessment date and re-approval triggers.

### 8.2. Acceptance Decisions

Risk acceptance must be executed by authorized individuals per the approval matrix. Business owners must understand impacts; the CISO or risk function advises on exposure; legal and compliance assess obligations; procurement manages terms.

A single generic sign-off should not replace necessary specialist confirmations. If risk exceeds appetite or involves non-waivable obligations, escalate or withhold deployment until an appropriate solution exists.

### 8.3. Conditional Exceptions

Suppose CareCloud cannot provide a recent recovery test report before planned go-live. An Phuc may consider:

- Limiting the pilot phase to synthetic or de-identified data.
- Prohibiting real data in the service until evidence is verified.
- Requiring CareCloud to submit test results and a remediation plan within a deadline.
- Identifying the approver and exception expiration date.
- Defining stop-conditions if evidence fails.

This is an example of scope reduction while waiting, not a recommendation to accept risk in all situations. Every exception must align with obligations, policies, and authority.

### 8.4. Post-Treatment Residual Risk

| Risk | Verified Controls | Illustrative Residual Risk | Decision Required |
|---|---|---|---|
| Support access | MFA, session-based access, and approval | Medium | Conditional acceptance, monitor logs |
| Out-of-scope data | Tenant isolation and encryption partially verified | High | Withhold real data until further verification |
| Service outage | SLA and recovery plans provided | Medium | Require exercise and check results |
| Subprocessors | List provided but details for one party missing | Medium to High | Require updates prior to expanding data |
| Exit difficulty | Export feature exists but not fully tested | High | Test data export prior to long-term commitment |
| API credentials | Secret vault and narrow scopes deployed | Low to Medium | Monitor rotation and anomalous access |

Risk levels in the table are hypothetical. Actual levels must be determined after verifying evidence and applying organizational assessment methodology.

## 9. Step 8 - Onboarding and Control Implementation

After approval, the organization must ensure committed controls are deployed before data or access expands.

### 9.1. Identity Controls

- Use federation or approved authentication mechanisms where appropriate.
- Enable MFA for administrative and support accounts.
- Use individual accounts; avoid shared accounts.
- Restrict permissions by role and data scope.
- Grant support access per session, time-bound, and approved.
- Revoke access upon task completion.
- Log sessions and administrative actions.
- Review permissions periodically and upon events.

### 9.2. API Integration Controls

- Separate credentials by environment and purpose.
- Use a secret vault or approved secrets management mechanism.
- Restrict accessible scopes and resources.
- Rotate and revoke credentials.
- Monitor anomalies in traffic and access scope.
- Never write secrets into source code, tickets, or logs.
- Maintain a credential exposure response procedure.

### 9.3. Data Controls

- Transfer only data necessary for service purposes.
- Define data fields transmitted via APIs.
- Classify and appropriately label data.
- Control attachments and export permissions.
- Verify encryption and key management per responsibilities.
- Establish retention periods and handle deletion requests.
- Validate data in test environments.

### 9.4. Operational Controls

- Record assets, owners, and dependencies.
- Enable necessary logs and test traceability.
- Define support and escalation contacts.
- Integrate appropriate incident alerts.
- Test backups, data export, and recovery.
- Retain records of configurations, changes, and approvals.
- Establish vendor monitoring dashboards.

## 10. Step 9 - Lifecycle Monitoring

Initial due diligence only reflects status at assessment time. Vendors can alter architecture, personnel, subprocessors, storage regions, support access, or financial health. An Phuc requires continuous monitoring and risk-based reassessments.

### 10.1. Monitoring Activities

- Review SLAs and service quality.
- Track incidents and vendor notifications.
- Examine audit reports, certifications, and new findings.
- Monitor vulnerabilities and remediation deadlines.
- Review support access permissions.
- Check subprocessor lists.
- Track changes in architecture, data, and regions.
- Verify backups, recovery, and exercise results.
- Track contractual or commitment breaches.
- Assess financial health and service continuity viability when appropriate.

### 10.2. Risk-Based Review Cadence

| Vendor Tier | Reference Cadence | Events Triggering Reassessment |
|---|---|---|
| Critical | At least annually, with more frequent metric tracking | Severe incident, subprocessor change, data or architecture change |
| Important | Per policy-defined cycle, more frequently when findings exist | Service, contract, or access level changes |
| Standard | Longer cadence and event-driven | Scope expansion, new data processing, or risk detection |

Specific cadences must align with risk appetite, obligations, and organizational policy. Continuous monitoring does not necessarily mean humans inspect every metric daily; automated alerts can be combined with periodic reviews.

### 10.3. Vendor KRIs

| KRI | Measurement | Signal of Concern |
|---|---|---|
| Overdue critical vendor assessments | Number or percentage of due files incomplete | Lack of current control information |
| Open critical findings | Number of findings lacking remediation evidence | Prolonged control gaps |
| Incidents exceeding notice SLA | Number of incidents missing agreed notification timelines | Coordination capability and obligations |
| Unassessed subprocessors | Number of critical subprocessors lacking appropriate assessment | Supply chain blind spots |
| Critical SLA breaches | Breach count per period | Service delivery capability |
| Failed recovery tests | Count failing approved targets | Insufficient recovery capability |
| Overdue support access | Number of sessions/permissions not revoked on time | Residual access risk |
| Untested exit plans | Test status of data export/migration capability | Dependency and vendor lock-in |

KRIs need definitions, sources, thresholds, owners, and actions. Do not use an aggregate percentage to mask a critical finding at a critical vendor.

### 10.4. Subprocessor Changes

When CareCloud proposes a new analytics provider, An Phuc must:

1. Identify which data will be transmitted.
2. Identify purpose and access privileges.
3. Verify processing and storage regions.
4. Assess related controls and contracts.
5. Examine impact on obligations and data flows.
6. Approve or object per agreed terms.
7. Update inventories, risk registers, and data processing records.

Do not assume that because a direct vendor is approved, every new subprocessor is automatically acceptable.

## 11. Step 10 - Supply Chain Incident Response

During operations, An Phuc receives notice from CareCloud that a technical partner's support account showed anomalous activity. The vendor temporarily locked the account and is investigating. No accessed data has yet been identified.

### 11.1. Activating the Process

An Phuc opens a third-party incident record, designates a coordinator, and convenes:

- CareCloud service owner.
- SOC and information security team.
- IAM and integration teams.
- Data owner.
- Legal/privacy.
- Vendor manager and procurement.
- CareCloud representative via contractual channel.

### 11.2. Initial Questions

- Which account exhibited anomalous activity?
- Does the account belong to CareCloud or the support partner?
- Which systems and data can the account access?
- Were MFA, session logging, and access approval enabled?
- What timeframe of activity requires inspection?
- Is there evidence of data access, export, or modification?
- Was the account used to access other systems?
- Which subprocessors or integrated services are involved?

### 11.3. Containment Actions

An Phuc coordinates with CareCloud to:

- Suspend related support access per approved mechanisms.
- Revoke or rotate potentially exposed credentials.
- Inspect access logs and API activity.
- Preserve evidence per procedure.
- Identify potentially affected data and customers.
- Monitor related indicators on internal systems.
- Assess ability to continue service under restricted permissions.

Do not arbitrarily delete logs or modify environments before coordinating evidence preservation. All emergency actions must be recorded per response procedures.

### 11.4. Coordinating Notifications

Legal and privacy assess notification obligations under laws, contracts, and data processing roles. An Phuc must ask CareCloud for updates on:

- Confirmed incident scope.
- Potentially affected data and services.
- Containment and remediation measures.
- Involved subprocessors.
- Evidence and investigation limitations.
- Next update timestamp.

Do not conclude "no data was affected" merely because the vendor has found no indicators yet. Explicitly state sources, log scope, and investigation limitations.

### 11.5. Post-Incident

An Phuc holds a post-incident review to evaluate:

- Why the partner account had access and whether privileges were appropriate.
- Support session approval and monitoring mechanisms.
- Quality of vendor notification and coordination.
- Traceability of logs and evidence.
- Impact on data and obligations.
- Adequacy of contract clauses.
- Whether KRIs, guardrails, or review cycles need adjustment.

Results are fed into the risk register, vendor profile, and action register.

## 12. Step 11 - Managing Changes and Contract Renewals

Risks can shift when a vendor expands services, alters architecture, increases access, or revises terms. Every material change requires pre-implementation assessment.

### 12.1. Reassessment Trigger Events

- Adding data categories or processing purposes.
- Expanding vendor access privileges.
- Changing storage or support regions.
- Adding or replacing subprocessors.
- Altering architecture, tenant model, or APIs.
- Major incidents or audit findings.
- Changes in ownership or financial condition.
- Contract renewals or SLA changes.
- Changes in legal, regulatory, or customer requirements.

### 12.2. Change Process

1. Vendor or internal owner logs the change.
2. Identify affected services, data, and subprocessors.
3. Assess risks and obligations.
4. Identify controls or clauses needing updates.
5. Consult stakeholders.
6. Approve per authority.
7. Implement and verify.
8. Update inventories, contracts, risk registers, and evidence records.

### 12.3. Contract Renewal

Prior to renewal, An Phuc reassesses:

- SLA compliance levels.
- Incidents and findings during the term.
- Remediation status.
- Latest security evidence.
- Subprocessor changes.
- Fitness of service and data scope.
- Costs and substitutability.
- Data export and service exit test results.

Renewal should not be merely a procurement transaction. It is a control gate to confirm residual risk still aligns with organizational decisions.

## 13. Step 12 - Service Termination and Exit Planning

Vendor relationships may end due to contract expiration, platform migration, severe incidents, or vendor non-compliance. Without advance preparation, organizations risk data loss, service disruption, or lingering access after termination.

### 13.1. Exit Plan

The plan must define:

- Exit trigger conditions.
- Authorized decision maker.
- Affected services and business processes.
- Data to export and format.
- How to verify data completeness and integrity.
- Alternative platform or vendor.
- Transition timeline and interim operating measures.
- Costs, staffing, and dependencies.
- Revocation of privileges, tokens, keys, and connections.
- Data deletion and vendor certification.
- Evidence and verifier.

### 13.2. Data Return and Deletion

An Phuc must determine:

- Which data is exported and who validates it.
- Usable formats and importability into another system.
- Whether metadata, attachments, logs, and configurations are included.
- How data in backups and replicas is handled.
- Deletion deadlines and legal retention exceptions.
- How deletion certificates or equivalent proof are obtained.

Deleting an account or closing a tenant should not be treated as proof that all data was purged from replicas, backups, and secondary systems.

### 13.3. Revoking Access and Connectivity

- Revoke vendor and subprocessor accounts.
- Revoke tokens, API keys, certificates, and secrets.
- Tear down federation or trust relationships.
- Terminate network connections and whitelists.
- Revoke support access.
- Verify logs and retain required evidence.
- Update asset and vendor inventories.

### 13.4. Completion Verification

Close the termination file only when:

- Required data is exported and verified.
- Replacement service or interim process is operational.
- Access and connections are revoked.
- Retention and deletion obligations are addressed.
- Completion evidence is retained.
- Residual risks are accepted or handled per authority.

## 14. Governance and Role Assignment

TPRM requires coordination across business, technical, information security, legal, procurement, finance, and risk management. Without clear accountability, due diligence may be viewed as solely procurement's or info-sec's task.

### 14.1. Key Roles

| Role | Responsibilities |
|---|---|
| Business owner | Defines needs, business impact, and owns the service |
| Vendor manager | Manages relationships, records, SLAs, and periodic assessments |
| Procurement | Selection, commercial, and contracting processes |
| Legal/Privacy | Reviews clauses, data, and applicable obligations |
| CISO/Security | Assesses controls, information security risks, and incidents |
| Risk function | Assessment methodology, appetite, escalation, and residual risk |
| IT/Architecture | Architecture, integrations, IAM, logging, and operations |
| Data owner | Data classification, purpose, and access rights |
| Finance | Financial viability, budget, and cost risk |
| Approver | Approves per criticality and authority |
| Internal Audit | Independently evaluates governance design and effectiveness |

### 14.2. Illustrative RACI

| Activity | Business owner | Vendor manager | Security/Risk | Legal/Privacy | IT/Data | Approver |
|---|---|---|---|---|---|---|
| Propose vendor | A/R | C | C | C | C | I |
| Tier criticality | A | R | R | C | C | I |
| Due diligence | C | R | A/R | R/C | R/C | I |
| Risk assessment | A | C | R | C | R/C | I |
| Contract negotiation | C | R | C | A/R | C | I |
| Approve residual risk | R | C | C | C | C | A |
| Periodic monitoring | A | R | R | C | R/C | I |
| Incident response | A | R | R | R/C | R | I |
| Service termination | A | R | C | C | R | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This is an example; organizations must adjust to their structure, authority matrix, and segregation of duties requirements.

## 15. Third-Party Risk Governance Records and Evidence

Records must enable tracing from the decision to use a service back to evidence, risks, controls, and accountable individuals.

### 15.1. Minimum Record Set

| Record | Content |
|---|---|
| Third-party inventory | Vendors, services, owners, and statuses |
| Criticality assessment | Tiering rationale |
| Due diligence questionnaire | Answers and due diligence evidence |
| Evidence register | Documents, sources, scope, expiration, and verifiers |
| Data flow map | Data flows and processors |
| Shared responsibility matrix | Vendor/customer accountability boundaries |
| Risk assessment | Scenarios, risk scores, and controls |
| Risk treatment plan | Measures, owners, deadlines, and statuses |
| Contract/SLA | Clauses, addenda, and commitments |
| Approval/exception | Decisions, authorities, and conditions |
| Monitoring record | KRIs, SLAs, incidents, and periodic reviews |
| Incident record | Incidents, impacts, evidence, and coordination |
| Exit plan | Data migration, access revocation, and data deletion |
| Closure evidence | Termination verification and remaining obligations |

### 15.2. Evidence Quality

Evidence must:

- Have clear source, date, and scope.
- Cover the actual service in use.
- Be valid at assessment time.
- Record exceptions and open findings.
- Have a reviewer and conclusion.
- Be stored securely with restricted access.
- Be traceable to decisions and actions.

### 15.3. Managing Sensitive Information

Vendor records may contain architecture, vulnerabilities, contract details, personal data, and testing specifics. Classify, restrict access, manage versions, and retain per policy. Do not transmit sensitive questionnaires or technical reports over unapproved channels.

## 16. Metrics for Tracking the TPRM Program

Metrics must reflect coverage, due diligence quality, monitoring effectiveness, and risk remediation capability.

| Metric | Reference Measurement | Meaning |
|---|---|---|
| % of critical vendors with valid assessments | Valid files / total critical vendors | Due diligence coverage |
| % of overdue critical findings | Overdue critical findings / total open critical findings | Outstanding third-party risk |
| % of subprocessors assessed | Assessed subprocessors / in-scope subprocessors | Supply chain visibility |
| % of critical contracts with incident clauses | Compliant contracts / total critical contracts | Coordination and notification capability |
| % of critical services with tested exit plans | Tested plans / total critical services | Substitutability |
| Vendor incidents by severity | Count by period and type | Impact trend |
| % of support access revoked on time | Sessions/access revoked on time / total closed sessions | Access control |
| % of overdue periodic assessments | Overdue files / files due | Oversight discipline |

Do not judge TPRM effectiveness solely by questionnaire completion rates. Examine evidence quality, findings, residual risk levels, and incident response capability.

## 17. Difficult Decisions in the Scenario

### 17.1. Vendor Holds Certification but Withholds Detailed Reports

**Scenario:** CareCloud provides a valid information security certification but declines to share detailed audit reports for confidentiality reasons.

**Analysis:**

- Check whether certification scope covers the CareCloud service An Phuc uses.
- Verify legal entity, locations, services, and period.
- Request an independent summary of findings and remediation.
- Identify exceptions or out-of-scope components.
- Consider supplemental questionnaires, assurance calls, or contractual audit rights.
- Document missing evidence and its impact on assurance level.

**Decision:** certification is one source of evidence, not the sole proof. Acceptance depends on criticality, data, access rights, and supplemental controls.

### 17.2. Vendor Wishes to Add a New Subprocessor

**Scenario:** CareCloud wants to adopt a new analytics platform and transmit certain usage events.

**Analysis:**

- Identify transmitted data fields and whether customers can be identified.
- Determine purpose, retention period, and processing location.
- Check access permissions and further subprocessors.
- Evaluate related terms and obligations.
- Consider data minimization or disabling the integration if unnecessary.

**Decision:** permit only after completing assessment and approval per the subprocessor change process.

### 17.3. Unremediated Critical Finding

**Scenario:** a new report shows CareCloud has an open critical finding related to administrative access.

**Analysis:**

- Request impact and scope descriptions.
- Check interim safeguards.
- Identify remediation deadlines and evidence.
- Assess whether An Phuc's data access is affected.
- Consider restricting permissions or pausing a function.
- Escalate if risk exceeds appetite.

**Decision:** do not automatically accept merely because the vendor has a plan. Assess residual risk and authorized decision makers.

### 17.4. Strong SLA but Untested Exit Plan

**Scenario:** CareCloud meets SLAs during the period, yet An Phuc has never tested a full data export.

**Analysis:**

- Identify data, metadata, and files requiring export.
- Test export in an appropriate environment.
- Verify completeness, format, and re-importability.
- Measure transition time and resources.
- Identify data remaining in backups and deletion methods.

**Decision:** a strong SLA does not address vendor lock-in risk. Exit capability must be tested as a distinct control.

## 18. Comprehensive Scenario Exercise

An Phuc prepares to renew CareCloud. Over the past period:

- A new subprocessor was added to the analytics flow.
- An administrative access finding lacks remediation evidence.
- One technical support engagement ended, yet access revocation was delayed.
- The recovery test report is older than the internal review cycle.
- Business units wish to expand attachment data to support customers faster.

Perform the following tasks:

1. Update the vendor inventory and data flow diagram.
2. Identify which events trigger a risk reassessment.
3. Update the risk register with at least four scenarios.
4. Assess the impact of expanding attachment data.
5. Identify missing evidence and questions to send to CareCloud.
6. Propose renewal conditions and go-live conditions for the expanded scope.
7. Build KRIs, thresholds, and breach actions.
8. Identify who holds authority to accept residual risk.
9. Propose methods to inspect support access and timely revocation.
10. Update the exit plan and test data export.

### 18.1. Analysis Hints

| Situation | Risk to Examine | Evidence/Actions |
|---|---|---|
| Adding subprocessor | Data shared outside assessed scope | Data flow, due diligence, contracts, and approval |
| Unremediated admin finding | Privileged access or insecure configuration | Scope, compensating controls, remediation deadline, and verification |
| Delayed revocation | Lingering support access | Session logs, end time, revocation time, and root cause |
| Stale recovery report | Unverified recovery capability | New exercise results and RTO/RPO reconciliation |
| Expanding attachments | Collecting more sensitive data or malware | Classification, file scanning, size limits, retention, and access rights |

### 18.2. Assessment Criteria

- Vendor and subprocessor scope clearly defined.
- Risks written as cause, event, and consequence.
- Assessments grounded in evidence, explicitly noting limitations.
- Treatment measures have owners, deadlines, and verification methods.
- Contract clauses reflect real risks.
- Acceptance decisions match proper authority.
- Metrics have definitions, sources, and thresholds.
- Incident response and service exit plans exist.

## 19. Third-Party Risk Assessment Record Template

The template below can record a vendor assessment:

```text
TPRM_ID:
VENDOR_LEGAL_NAME:
SERVICE_NAME:
BUSINESS_OWNER:
VENDOR_MANAGER:
TECHNICAL_OWNER:
CRITICALITY_TIER:
ASSESSMENT_DATE:
NEXT_REVIEW_DATE:

1. SERVICE SCOPE
   Business purpose:
   Service description:
   Systems and integrations:
   Data categories:
   Data locations:
   Access types:

2. SUPPLY CHAIN
   Direct vendor:
   Subprocessors:
   Critical dependencies:
   Changes requiring notification:

3. DUE DILIGENCE
   Security evidence:
   Privacy evidence:
   IAM and privileged access:
   Vulnerability management:
   Logging and monitoring:
   Incident response:
   Business continuity:
   Financial/operational capability:
   Contract/SLA:
   Evidence limitations:

4. RISK ASSESSMENT
   Risk ID:
   Risk statement:
   Inherent likelihood:
   Inherent impact:
   Existing controls:
   Control evidence:
   Residual risk:
   Risk appetite decision:

5. TREATMENT PLAN
   Treatment:
   Action:
   Owner:
   Due date:
   Interim measure:
   Verification evidence:

6. APPROVAL
   Business approval:
   Security/Risk review:
   Legal/Privacy review:
   Residual risk approver:
   Exceptions and expiry:

7. MONITORING
   KRI:
   SLA:
   Review frequency:
   Incident contacts:
   Escalation criteria:

8. EXIT
   Data export:
   Data deletion:
   Access revocation:
   Transition plan:
   Exit test date:
   Closure evidence:
```

Do not place passwords, tokens, private keys, or secrets into records. Store only references to controlled vaults where needed. Unverified fields must be explicitly marked rather than auto-filled.

## 20. Checklist

**Before Selection and Contracting**

- Do the vendor and service have an owner?
- Has criticality tier been determined?
- Are data, purpose, flows, and processing regions clear?
- Have personnel and subprocessor access rights been verified?
- Does due diligence contain clear evidence and limitations?
- Have inherent risk, controls, and residual risk been evaluated?
- Does the contract include security, incident, subprocessor, SLA, and exit clauses?
- Does the approver hold proper authority?

**During Onboarding and Operations**

- Are permissions and integrations configured per least privilege?
- Are logging and monitoring operating?
- Is support access time-bound and revoked?
- Are KRIs, SLAs, and reassessment schedules established?
- Are subprocessor changes notified and assessed?
- Do findings and exceptions have owners, deadlines, and compensating controls?
- Are backups, recovery, and data export tested?

**During Incidents or Termination**

- Are contacts and coordination procedures activated?
- Are evidence and logs preserved?
- Have data scope and notification obligations been evaluated?
- Are permissions, tokens, and connections revoked?
- Is data exported, verified, and deleted as required?
- Are transition plans and replacement services working?
- Are closure records and residual risks approved?

## 21. Self-Check

### Question 1

CareCloud holds a valid information security certification. Can An Phuc skip conducting its own risk assessment for the service in use?

**Hint:** no. Check certification scope, covered services and legal entities, period, exceptions, and customer responsibilities. An Phuc must still assess its specific usage regarding data, configurations, integrations, access rights, and residual risk.

### Question 2

CareCloud does not store data directly at the support partner. Does the support partner still require assessment?

**Hint:** examine actual access privileges and role. If partner staff can access support sessions or production environments, they still create significant risk even though data is stored on other infrastructure.

### Question 3

The vendor notifies that a critical finding has been remediated. Should An Phuc close the finding immediately?

**Hint:** not yet. Obtain evidence, determine scope, inspect implemented measures, and evaluate effectiveness. If independent verification is not yet possible, state assurance level and residual risk clearly.

### Question 4

A service has a high SLA yet cannot export complete data within a reasonable timeframe. What risks remain?

**Hint:** vendor lock-in risk, transition disruption, metadata loss, or inability to meet data return/deletion obligations. Test the exit plan and include transition assistance clauses.

### Question 5

A new subprocessor handles only de-identified analytics data. Can it be automatically exempted from assessment?

**Hint:** no. Verify de-identification strength, re-identification potential, purpose, access privileges, region, and clauses. Assessment scope may be proportionate to risk, but subprocessors should not be skipped.

### Applied Exercise

Choose a hypothetical third-party service such as an HR SaaS platform, cloud service, payment gateway, or customer support center. Build a TPRM dossier:

| Item | Requirement |
|---|---|
| Inventory | Identify direct vendor and subprocessors |
| Criticality | Propose classification tier and rationale |
| Data | Diagram data flows, locations, and access rights |
| Due diligence | Draft questions and evidence list |
| Risks | Write at least five risk scenarios |
| Controls | Define controls and evidence to verify |
| Contract | Propose security, incident, SLA, and exit clauses |
| Approval | Identify risk owners, approvers, and exceptions |
| Monitoring | Design at least four KRIs and review schedules |
| Incidents | Build coordination workflow for vendor incidents |
| Termination | Plan data export/deletion and access revocation |

After completing, simulate a new critical finding from the vendor. Update the risk register, assess residual risk, propose actions, and identify who holds authority to continue, restrict, or terminate the service.

## Key Takeaways

Third-party risk governance must span the entire vendor lifecycle, from identification and tiering through due diligence, contracting, onboarding, monitoring, incident response, and termination. Due diligence depth depends on criticality, data, access rights, integration, and supply chain. Certifications or questionnaires are only partial evidence; organizations must verify scope, exceptions, and actual controls. Residual risk must be decided under proper authority with conditions and review dates. Contracts must support incident notification, subprocessor management, audits, recovery, and service exit. Every decision and action requires an owner, deadline, evidence, and traceability.
