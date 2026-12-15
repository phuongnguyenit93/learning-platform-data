# NIST Risk Management Framework

## 1. RMF turns risk into grounded decisions

The NIST Risk Management Framework (RMF) is a risk management process integrated with the system life cycle. This lesson uses **NIST SP 800-37 Revision 2** as the foundational reference and places RMF within the **Risk management and compliance** chapter of the **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS** module. RMF connects control selection, implementation, and assessment with risk acceptance decisions and ongoing monitoring. [NIST SP 800-37 Rev. 2](https://csrc.nist.gov/pubs/sp/800/37/r2/final)

The practical focus is translating information security objectives and threat models into concrete, measurable, and verifiable security requirements. Learners will link authentication, authorization, data protection, logging, and recovery with business risk, architecture, test evidence, and decision authorities.

For example, the statement "the system must be secure according to NIST" does not tell engineers what to build or assessors what to verify. A clearer chain is:

~~~text
Customer records must be kept confidential
  -> Risk of a user reading another tenant's records
  -> Backend object-level authorization requirement
  -> Architectural decision on tenant context and data queries
  -> Testing with two tenants, direct APIs, and the export flow
  -> Evidence against a specific deployed version
  -> Operational decision and monitoring conditions
~~~

Requirement IDs, tables, time thresholds, and scenarios in this lesson are **hypothetical project examples**. They are not mandatory NIST forms or default values that every system must use.

## 2. Distinguishing process, control catalog, and product requirements

Related documents serve different purposes:

| Component | Primary question | How it is used in requirements specification |
| --- | --- | --- |
| RMF in SP 800-37 Rev. 2 | Who does what to manage risk across the system life cycle? | Organizes activities, outputs, and decisions |
| FIPS 199 | What is the potential harm from loss of confidentiality, integrity, or availability? | Provides the basis for impact categorization when applying this model |
| SP 800-53 Rev. 5 | What security and privacy controls exist? | Looks up appropriate controls and identifies parameters to specify |
| SP 800-53B | Which baselines serve as starting points for control selection? | Selects an appropriate baseline and tailors it to context |
| SP 800-53A Rev. 5 | How are controls assessed? | Builds assessment objectives, methods, and evidence |

FIPS 199 categorizes by potential impact to confidentiality, integrity, and availability. SP 800-53 is the control catalog; SP 800-53B provides security baselines by impact level and a privacy baseline independent of impact level; SP 800-53A provides assessment methods and procedures. The specific versions and updates applied by the project must be recorded. [FIPS 199](https://csrc.nist.gov/pubs/fips/199/final), [SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final), [SP 800-53B](https://csrc.nist.gov/pubs/sp/800/53/b/upd1/final), [SP 800-53A Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final)

A control in a catalog often requires multiple product requirements to implement fully. Conversely, one product requirement may support multiple controls. Therefore, putting a reference code in a ticket only creates a link; the scope of fulfillment still must be explained and demonstrated.

For example, the requirement "log export operations" must state the actor, tenant, object type, outcome, timestamp, storage location, and log read permissions. Selecting an audit control family alone does not answer those details.

RMF can be used by organizations outside the U.S. federal sector. When studying or applying it in an enterprise, applicable governance requirements, contracts, and obligations for the system must be identified; using RMF by itself does not create a NIST-issued product certification. [NIST RMF: About the framework](https://csrc.nist.gov/Projects/risk-management/about-rmf)

## 3. Concepts to keep separate

| Concept | Practical meaning | Example in this lesson |
| --- | --- | --- |
| Assets and objectives | What the organization needs to protect or maintain | Records belong to the right subject; approval decisions are not altered without authorization |
| Risk scenario | Conditions, events, and consequences that could occur | A user swaps an ID to download another tenant's record due to missing authorization checks |
| Control | Organizational or technical measure to address risk | Enforcing access permissions at the service layer |
| Security requirement | Concrete statement of required behavior or property | Every read, edit, and export operation must check the tenant from the authenticated identity |
| Evidence | Data serving as the basis for evaluating a claim | API test results, configuration, permission decision records, and build version |
| Residual risk | Risk remaining after accounting for actual controls and demonstrated effectiveness | Authorized staff can still misuse exported data |
| Risk acceptance | Governance decision by an authorized official | Allowing operation within a defined scope under monitoring conditions |

In the documentation structure of this lesson, "implemented," "assessed as passing," and "authorized to operate" are three different states. Engineering may complete an authorization mechanism without yet assessing the export flow; decision-makers need to see that gap clearly.

An internal risk score also does not replace evidence. If a team uses a qualitative scale or scoring matrix, it must document the meaning of each level and its assumptions. Do not turn "high impact" into an arbitrary quantitative probability, or lower a score merely because a ticket was closed.

## 4. Seven steps and feedback loops

RMF has seven steps: **Prepare, Categorize, Select, Implement, Assess, Authorize, Monitor**. Execution aligns with the SDLC and can revisit earlier steps as context changes. [NIST: RMF Steps](https://csrc.nist.gov/Projects/risk-management)

| Step | Question the project team must answer | Outputs used in the example |
| --- | --- | --- |
| Prepare | What are the objectives, boundaries, roles, and decision-making approach? | Context, owners, scope, risk treatment principles |
| Categorize | What is the potential harm to information and the system? | Impact categorization record and rationale |
| Select | What control set is needed to meet needs and address risk? | Selected controls, tailoring, concrete requirements |
| Implement | Where and how are controls implemented? | Design, configuration, implementation, and actual-state description |
| Assess | Are controls implemented correctly and operating effectively? | Assessment plan, results, findings, remediation actions |
| Authorize | Is the operational risk acceptable? | Decision by the authorizing authority and conditions |
| Monitor | Does the basis for the decision remain valid in operation? | Monitoring data, changes, risk updates, and records |

~~~mermaid
flowchart LR
    P["Prepare"] --> C["Categorize"]
    C --> S["Select"]
    S --> I["Implement"]
    I --> A["Assess"]
    A --> R["Authorize"]
    R --> M["Monitor"]
    A -->|"Remediate findings"| I
    M -->|"Data or business changes"| C
    M -->|"Control changes"| S
    M -->|"Implementation changes"| I
    M -->|"New evidence needed"| A
~~~

The diagram illustrates common feedback paths; the project chooses which step to revisit based on the impact of a change. Replacing an authentication library may only require updating the design and re-assessing; adding a new type of sensitive data may force revisiting both categorization and control selection.

## 5. Running scenario: multi-tenant record processing portal

Assume an enterprise builds a portal for receiving and approving customer records. Each tenant is an independent customer organization. Submitters create records; tenant specialists review and approve them; administrators manage permissions. The system includes an export feature for business operations.

The hypothetical architecture consists of:

- Web client and API receiving requests.
- Shared enterprise identity provider.
- Record service and export processing worker.
- Database storing metadata and object storage storing attachments.
- Centralized audit platform and backup system.

~~~mermaid
flowchart LR
    U["Users by tenant"] --> G["Web and API"]
    G --> IDP["Shared identity service"]
    G --> H["Record service"]
    H --> DB["Metadata"]
    H --> O["Attachments"]
    H --> W["Export worker"]
    W --> O
    H --> L["Centralized audit"]
    W --> L
    DB --> B["Backup and recovery"]
    O --> B
~~~

The team records four scenarios to illustrate the full specification chain:

| ID | Scenario | Consequences of concern |
| --- | --- | --- |
| R-01 | An admin account is compromised or a revoked session remains usable | Permission changes, unauthorized access, concealed actions |
| R-02 | API, worker, or file download path fails to validate tenant properly | Disclosure or modification of another customer's records |
| R-03 | Exports and logs collect data beyond the business purpose | Expanding who can see data; difficulty investigating leak sources |
| R-04 | Backups exist, but recovery misses files or has wrong permissions | Records unusable or improperly accessible after recovery |

These scenarios are working inputs, not a complete risk assessment result. The project must still determine exploitation conditions, business impact, existing controls, and information confidence levels.

## 6. Prepare: establishing context before selecting controls

Prepare includes organization-level and system-level activities. Key outcomes include defining roles, risk management strategy, risk tolerance, monitoring strategy, and available common controls. [NIST: Prepare](https://csrc.nist.gov/Projects/risk-management/about-rmf/prepare-step)

### 6.1. Defining boundaries and dependencies

For the record portal, the team must agree on what falls within the operational decision scope:

| Subject | Content to record in the example context |
| --- | --- |
| Functions | Submit, view, approve, export, permission management, recovery |
| Data | Records, attachments, identities, audit, backup copies |
| Components | API, worker, data stores, tenant configuration, integration points |
| External dependencies | Identity service, storage infrastructure, shared monitoring service |
| Assumptions | Tenant is determined from trusted identity; assessment environment represents deployment |
| Change conditions | Opening export to partners, adding new data, changing identity service |

A service outside the deployment boundary can still be a dependency that directly affects risk. For example, the identity service belongs to the platform team, yet how the application validates tokens and enforces permissions must still be part of the system description.

### 6.2. Mapping work to accountable roles

RMF distinguishes the system owner, common control provider, assessor, and authorizing official. When applying this to a project team, these roles must be mapped to specific individuals or titles, while defining an appropriate level of assessor independence for the context. [NIST: RMF Roles and Responsibilities](https://csrc.nist.gov/Projects/risk-management/about-rmf)

In the example, the team may organize roles as follows:

| Project role | Specific responsibility |
| --- | --- |
| System owner | Maintains scope, resources, records, and remediation plans |
| Business and data owner | Explains the impact of record disclosure, corruption, or loss |
| Architect and development team | Translates requirements into design and implementation |
| Platform team | Provides identity effectiveness info, logging, and shared infrastructure |
| Assessor | Collects evidence, states limitations, and reports findings |
| Designated risk-acceptance authority | Decides on operation within delegated scope |
| Privacy lead | Reviews purpose, data volume, accessibility, and consequences for individuals |

Do not assume a tech lead or ticket closer has authority to accept all risks. Even in a small organization where one person wears multiple hats, it must still be clear which responsibility they are exercising and who reviews conflicts of interest.

### 6.3. Setting decision rules for the example

The hypothetical project team agrees: missing tenant isolation on any production flow is a blocking condition for operating that flow; an operational reporting gap may be handled with a remediation plan if evidence already exists that primary protection mechanisms work.

This is a governance rule of the learning scenario. The lesson is to establish criteria before release pressure hits, so later decisions rest on risk and authority rather than how many days remain until the deadline.

## 7. Categorize: analyzing the impact of lost protection

Categorize examines the information a system processes, stores, and transmits. When using FIPS 199, it evaluates impact to confidentiality, integrity, and availability; system categorization takes the highest applicable level for each objective rather than averaging. This is an analysis of potential consequences, not a vulnerability exploitability score. [NIST: Categorize](https://csrc.nist.gov/Projects/risk-management/about-rmf/categorize-step), [FIPS 199, full text](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.199.pdf)

The table below assumes the business owner has analyzed and explained the impacts; levels are for illustration only:

| Information type | Confidentiality C | Integrity I | Availability A | Hypothetical business rationale |
| --- | --- | --- | --- | --- |
| Customer records and documents | Moderate | Moderate | Moderate | Disclosure or corruption causes significant harm |
| Critical approval decisions | Moderate | High | Moderate | Unauthorized modification could create business decisions causing severe harm |
| Public help content | Low | Low | Low | Limited impact when handled separately within this scope |

Applying the rule above to the example yields C = Moderate, I = High, A = Moderate; the overall impact level is High. Do not use "most components are Moderate" to erase the High integrity level.

The team must also record information scope, business assumptions, and the approver of the rationale. The word "High" without a consequence explanation is hard to use when architecture changes or when debating investment levels.

Things that cannot be inferred directly from the table:

- A High impact level does not by itself determine timeout durations, retention, or RTO.
- Having encryption in place does not turn the potential consequence of lost confidentiality into Low.
- A "personal data" label does not replace analyzing how data processing can cause harm.
- Information security impact levels do not cover all privacy issues.

For example, an export performed only by authorized users might still contain too many data fields relative to the agreed purpose. The team must set field-limitation and usage-control requirements alongside requirements to prevent unauthorized access.

## 8. Select: choosing and specifying controls

Select starts from an appropriate control set and tailors it to context, risk, and applicable requirements. A baseline provides the starting point; tailoring requires rationale and records of how controls are applied, parameter values, and responsibilities. [NIST: Select](https://csrc.nist.gov/Projects/risk-management/about-rmf/select-step), [SP 800-53B](https://csrc.nist.gov/pubs/sp/800/53/b/upd1/final)

### 8.1. From control families to what must be implemented

The table below uses SP 800-53 control family names to guide lookup. It is not a conclusion that sufficient controls or control enhancements have been selected for a specific baseline. [SP 800-53 Rev. 5: Control families](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)

| Risk | Control families to consider | Questions to translate into requirements |
| --- | --- | --- |
| R-01 | Identification and Authentication; Access Control | How do admin accounts authenticate? When does permission revocation take effect? |
| R-02 | Access Control; System and Communications Protection | On which paths does the backend verify tenant and object permissions? |
| R-03 | Audit and Accountability; PII Processing and Transparency | Which events and data fields are logged? Who can access them and for what purpose? |
| R-04 | Contingency Planning; Configuration Management | Can data, permissions, and configuration be restored consistently? |

When finalizing the actual control set, the team must record control IDs, enhancements if any, catalog version, and implementation content. Listing only control family names as above is insufficient for a concrete assessment.

### 8.2. Allocating common, system-specific, and hybrid controls

Common controls can be inherited by multiple systems; system-specific controls are implemented specifically for the system; hybrid controls have a shared part and a part the system must fulfill itself. Records must indicate each party's responsibility. [NIST SP 800-37 Rev. 2, common controls section](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf)

Example allocation in the record portal:

| Capability | What the platform provides | What the application must still do |
| --- | --- | --- |
| Shared identity | Authenticates and provides identity attributes per agreement | Validate tokens, map accounts, enforce permissions and tenant |
| Centralized logging | Transport, storage, platform access restrictions | Emit proper events, strip secrets, provide tenant and outcome |
| Storage and backup | Backup infrastructure, component recovery capability | Verify complete records, valid file links, and post-recovery permissions |
| Network protection | Protection capabilities within service scope | Configure application flows and end-to-end identity checks per design |

Inheritance must tie to the service, scope, configuration, and still-valid evidence. In the example, an identity service report does not by itself prove the export worker checked permissions properly.

### 8.3. Recording tailoring decisions

A useful project tailoring record answers:

1. Which control or control part is under consideration?
2. Where is it applied, who implements it, and which parameters must be filled in?
3. Is any part not applicable or replaced by an alternative measure? What is the rationale?
4. How are related risks and obligations addressed?
5. Who approves the decision and what conditions trigger a review?

"Not yet implemented" is a deficiency to manage, not an automatic justification to mark "not applicable." For an alternative measure, the team must describe expected effectiveness and how that effectiveness is verified.

## 9. Implement: turning selections into traceable requirements and implementation

Implement puts selected controls into place and describes how they are actually implemented. When specifying requirements, the team must separate the required outcome from the architectural solution chosen to achieve it. [NIST: Implement](https://csrc.nist.gov/Projects/risk-management/about-rmf/implement-step)

In the example, the team uses the template: **scope + subject + required behavior + conditions + failure outcome + verification criteria**. Each requirement has an owner, risk links, and applicable version.

### 9.1. REQ-AUTH-01: protecting administrative operations

**Hypothetical project requirement:** Users performing permission administration operations must have a session meeting the approved multi-factor authentication policy. The backend must verify this condition along with administrative privileges before modifying data. When unmet, the request is denied and no permission change occurs.

The referenced policy must state accepted methods, validity window, and how account recovery is handled. Machine identities used for automation have a separate approved profile; do not use that exception to let human accounts bypass authentication.

**Illustrative architectural decision:** The identity service supplies authentication level claims per contract; the backend verifies trustworthiness and checks required attributes before the operation.

**Acceptance criteria:**

- A policy-compliant session with admin privileges can perform operations within assigned scope.
- A session with basic authentication only, an invalid token, or a user lacking privileges cannot change permissions.
- Direct API calls yield the same enforcement result as going through the UI.
- Account recovery flows do not create an administrative path bypassing specified conditions.

Evidence must tie to the identity configuration and the application deployment under assessment. A login screenshot does not suffice to prove backend enforcement.

### 9.2. REQ-AUTHZ-02: tenant isolation across all data flows

**Hypothetical project requirement:** Before every read, modify, file download, or record export operation, the processing component must verify that the subject has permission for the specific tenant, action, and object. The tenant used for authorization decisions must be derived from or matched against the authenticated context; client-supplied values do not grant access by themselves.

When unauthorized, the system returns no record content and modifies no objects. The API contract must define appropriate responses while limiting the ability to infer the existence of records belonging to other tenants.

**Illustrative architectural decision:** The service layer receives a trusted tenant context; queries and file storage accesses are bound to the tenant. The export worker checks the requesting identity, current permissions, and object scope according to specified policy.

**Acceptance criteria:**

- Test using at least two independent tenants and different roles.
- Attempt swapping record IDs, file IDs, tenant fields in payloads, and export parameters.
- Verify direct APIs, caches, background processing, and export result download paths.
- Include positive cases proving authorized users can still complete business workflows.

Testing only the list screen misses direct read paths by ID. Creating a valid job also does not prove the export file download endpoint is protected.

### 9.3. REQ-SESSION-03: time-bounded permission revocation

**Hypothetical project requirement:** After the system successfully records account lock or admin privilege revocation at time t0, by t0 + 60 seconds at the latest, all new administrative requests using previously issued sessions or tokens of that subject must be denied. Request processing start time and authorization decision outcomes must be observable in testing.

"60 seconds" is an illustrative threshold chosen by the project. The team must evaluate cost, availability, and consistency models before committing to an actual threshold.

**Illustrative architectural decision:** Use session state or a permission version checked with a bounded cache TTL. The design must explain how the bound is maintained when an application node loses connectivity to the authority source, rather than relying solely on long token lifetimes.

**Acceptance criteria:** Lock an account and replay the old token across multiple application nodes, administrative paths, and cache states. Record t0, test timestamps, results, and allowed clock skew. Also test when the authority source is unreachable.

This requirement covers new requests after the revocation window. Canceling already-running operations, background jobs, or long-running file downloads requires a separate contract if risk demands it; do not assume they are automatically covered.

### 9.4. REQ-DATA-04 and REQ-AUDIT-05: purpose-bound data and logging

**REQ-DATA-04:** Each export type must use a data field list approved by the business owner and privacy lead. New fields are not added to exports by default when source schemas change. Permission to create and download exports must be verified separately under REQ-AUTHZ-02.

**REQ-AUDIT-05:** The system must log permission changes as well as export creations and downloads with minimum fields: event ID, timestamp, actor, tenant, operation type, object reference, outcome, and correlation ID. Do not log passwords, tokens, secret keys, or verbatim record content. Permissions to read, modify, and delete audit data must follow a separate approved policy.

The project must also specify retention duration, protection measures, log-delivery failure handling, and event-loss detection. Those values are chosen based on investigation needs and applicable requirements, not derived solely from using RMF.

**Acceptance criteria:**

- Add a sensitive field to test data; the export contains only approved fields.
- Perform allowed and denied operations; verify events contain all required fields.
- Test regular user permissions against the audit store and export files.
- Inspect log data to detect secrets or out-of-spec record content.
- Disrupt the log destination; verify agreed behavior and corresponding alerts.

Event records must suffice for investigation while minimizing data. Logging full request bodies can turn the audit store into a new exposure point.

### 9.5. REQ-REC-06: meeting recovery targets while preserving permissions

**Hypothetical project requirement:** In a defined production data store loss scenario, the system must restore the record service within an RTO of no more than 4 hours, with an RPO of no more than 15 minutes. Restored records must maintain consistent metadata, attachments, and tenant relationships; permission checks under REQ-AUTHZ-02 must still pass.

In the example, RTO is measured from the declared disruption start t0 until the approved recovery test suite passes. RPO is verified using marker data committed before t0 and the consistent recovery data point. An actual project must clearly define measurement methods, dependencies, incident scope, and corresponding completion criteria.

**Illustrative architectural decision:** Back up both metadata and files under a consistent design; maintain a way to restore permission configurations, key dependencies, and necessary connections. The procedure must not assume that restoring the database alone completes the service.

**Acceptance criteria:** Run recovery into an isolated environment from designated backups, measure duration, verify marker data, test file downloads, and execute two-tenant tests. Reports must explicitly note untested components and conditions differing from production.

A backup job reporting success is evidence of backup execution. Concluding that the recovery requirement above is met requires restore results and business-level verification.

## 10. Assess: evaluating claims with appropriate evidence

Assess determines whether controls are implemented correctly, operate as intended, and produce desired protective outcomes. Activities include planning, executing assessments, reporting findings, and managing remediation. [NIST: Assess](https://csrc.nist.gov/Projects/risk-management/about-rmf/assess-step)

SP 800-53A uses the methods **examine, interview, test**. Assessment depth and scope must match organizational objectives, assurance levels, and context. [NIST SP 800-53A Rev. 5, full text](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53Ar5.pdf)

### 10.1. Combining methods in the example

| Method | Execution for REQ-AUTHZ-02 | Limitations to record |
| --- | --- | --- |
| Examine | Review tenant context design, file store config, queries, and worker policy | Documentation may not reflect what is currently running |
| Interview | Ask developers and operators how tenants are handled in export and recovery | Verbal descriptions do not prove actual behavior |
| Test | Call API and download exports with two tenants; test cross-ID, cache, and background jobs | Results cover only tested scope and conditions |

A project assessment plan should state the claims to verify, assessment objects, build and configuration versions, test data, methods, pass criteria, assessors, and access limitations.

Automation supports frequent assessment, but only has value within what it actually checks. For instance, a test proving the API returns a denial does not prove object storage cannot be downloaded directly via another path.

### 10.2. Evidence must answer "what was checked?"

Each piece of evidence in the example is tied to:

- Related requirement and risk scenario.
- Timestamp, environment, deployed version, and relevant configuration.
- Test conditions, test data, and executing principal.
- Expected result, actual result, and any deviations.
- Evidence source, reviewer, and conclusion limitations.

If the assessment environment uses different file store permissions than production, that difference must be verified before using results to support a production decision. If the tested configuration cannot be reproduced, evidence confidence drops.

### 10.3. From findings to remediation actions

Suppose testing shows the API blocks cross-tenant access, while the export worker relies solely on the tenant in the payload. The team logs a finding with impact path, reproduction conditions, unmet requirement, and remediation owner.

Appropriate actions may include temporarily disabling the affected export, adding worker permission checks, fixing job data, and re-assessing the entire export creation/download path. Closing the ticket after merging code is not enough: corresponding tests must be re-run against the fixed deployment and residual risk updated.

Do not mark untested parts as "passing." If access is lacking to assess file storage, the report must note missing evidence, inconclusive scope, and the impact of that gap on decisions.

## 11. Authorize: operational decisions belong to the authorizing authority

Authorize requires an authorized official to determine whether security and privacy risks from operating a system or using common controls are acceptable. Supporting packages typically contain an executive summary, security/privacy plans, assessment reports, and a plan of action and milestones, abbreviated **POA&M**. [NIST: Authorize](https://csrc.nist.gov/Projects/risk-management/about-rmf/authorize-step)

**Authorization here is the system risk-governance decision.** It differs from granting API access permissions to a user in REQ-AUTHZ-02.

### 11.1. Records helping decision-makers understand risk

In the learning scenario, the briefing for the decision-maker should clarify:

1. System scope, functions, data, and environment under review.
2. Which controls are implemented, assessed, and inherited.
3. Open findings, missing evidence, and significant uncertainties.
4. Remaining possible consequences, treatment options, and associated costs.
5. Operating conditions, responsibilities, deadlines, or review cycles.
6. Events requiring re-evaluation of the decision.

The assessor provides conclusions and limitations; the system owner organizes remediation; the authorizing authority decides on risk. Do not infer authority to sign off on risk acceptance from code-commit or infrastructure-admin privileges.

### 11.2. Example of a clearly scoped decision

After fixing the worker, REQ-AUTHZ-02 passes on tested flows. However, the recovery drill only demonstrated database recovery; file storage has not been fully rehearsed.

The authorizing authority should not receive a blanket "recovery passed" conclusion. Project options may include requiring completion of the drill before operation, reducing business scope to an appropriately assessed design, or accepting residual risk under defined conditions and timeframes if policy allows.

Adding an item to the POA&M creates a remediation plan. It does not grant permission to operate or turn an unmet requirement into a met one.

Governance decisions also do not alter mandatory obligations. If a finding involves a requirement that cannot be waived within the applicable scope, it must be handled according to proper authority and process; do not use an internal risk-acceptance ticket to pretend the obligation disappeared.

### 11.3. Example linked risk and POA&M record

The structure below is a project learning template, not an official NIST schema:

~~~yaml
risk_id: R-04
scope: "Recovery of record portal metadata and attachments"
requirement_ids:
  - REQ-REC-06
  - REQ-AUTHZ-02
finding: "No evidence of full file storage recovery drill"
evidence_reference: "REC-DRILL-01, assessed deployment version"
residual_risk: "Metadata may recover while records miss files or have wrong permissions"
remediation_owner: "System owner coordinating with storage team"
milestones:
  - "Confirm consistent backup design"
  - "Execute database and file storage recovery drill"
  - "Measure RTO, RPO, and verify post-recovery permissions"
due_rule: "Complete before the approved operational decision milestone"
closure_criteria: "Evidence passing REQ-REC-06 and related permission tests"
risk_acceptance:
  decision: "Undecided"
  authority: "Designated authority for system scope"
  conditions: "Must be explicitly stated if operation is permitted"
review_trigger: "Failed drill, backup architecture change, or new data store added"
~~~

Information on findings, actions, milestones, and status must be updated as evidence changes. Decision records must stay consistent with those updates. [NIST RMF: Authorize Step FAQs](https://csrc.nist.gov/CSRC/media/Projects/risk-management/documents/06-Authorize%20Step/NIST%20RMF%20Authorize%20Step-FAQs.pdf)

## 12. Monitor: keeping the basis for risk acceptance valid

Monitor tracks control status, system and environmental changes, performs necessary assessments, addresses findings, and updates risk records. This information supports ongoing operational decision-making. [NIST: Monitor](https://csrc.nist.gov/Projects/risk-management/about-rmf/monitor-step)

### 12.1. Setting metrics with clear scope and owners

The table below is an illustrative strategy for the record portal. Actual frequency must be chosen based on risk, operational capability, and applicable requirements.

| Monitoring item | Example scope and measurement | Illustrative frequency | Action when issues arise |
| --- | --- | --- | --- |
| Admin protection level | Reconcile all inventoried admin paths against applied auth policy | On every identity or admin path change | Block non-compliant paths and assess impact |
| Tenant isolation | Run mandatory cases across API, worker, file, and export in release scope | Every relevant release | Halt release or disable affected feature |
| Permission revocation latency | Measure from t0 to denial across selected nodes and conditions | Scheduled and after cache/permission changes | Investigate threshold breaches; assess risk of active sessions |
| Investigability | Check sample events against required fields, secret detection, and collection gaps | Scheduled and after log schema changes | Fix pipeline; restrict access to exposed data if any |
| Recovery | Drill with specified data scope, timestamps, and permission checks | Approved schedule and after major changes | Update findings, plans, and related decisions |
| Inherited controls | Verify provider service info and evidence remain applicable | Scheduled and upon change notices | Re-assess dependent and application parts |

A "100% test pass" metric requires a clear denominator: which requirement set, which paths checked, which version, and whether anything was skipped. Pass rate on a test suite alone does not prove coverage of all risks.

### 12.2. Changes requiring a return to the requirements chain

For example, the product team adds the ability to share export files with partners. This changes data flows and recipients; the team must review scope, data purpose, impact categorization if relevant, control selection, download requirements, and assessment evidence.

If switching identity providers, assumptions about authentication claims, keys, revocation, caching, and inherited controls must be re-verified. If upgrading libraries or changing file store policies, affected requirements and evidence must be identified before concluding old decisions remain well-founded.

Ongoing monitoring supports ongoing authorization when the organization establishes suitable mechanisms; a green dashboard does not replace the risk-acceptance role. When acceptance conditions no longer hold, information must be escalated to the authorizing authority to determine needed responses. [NIST SP 800-37 Rev. 2](https://csrc.nist.gov/pubs/sp/800/37/r2/final)

### 12.3. Handling system decommissioning

In the example, the life-cycle plan must also cover decommissioning the record portal: closing access paths, revoking service identities, handling data and copies per applicable policy, updating inventory, and transferring responsibility for retained records.

If the database is deleted while public export files or worker credentials remain active, risk management work is not finished. System closure evidence must reflect those dependencies and data flows.

## 13. Traceability matrix from risk to evidence

The illustrative table below connects parts of the lesson. "Linked" and "met" must be tracked separately: a requirement can have referenced evidence that shows failing results or has become outdated.

| Risk | Project requirements | Primary architectural locations | Required evidence | Operational review triggers |
| --- | --- | --- | --- | --- |
| R-01 | REQ-AUTH-01, REQ-SESSION-03 | Identity service, backend session and permission checks | MFA tests, direct API, old tokens post-revocation, cache states | Policy changes; revocation latency exceeds limit |
| R-02 | REQ-AUTHZ-02 | API, data access layer, worker, file store | Two-tenant tests across all inventoried flows; corresponding configs | New data paths or policy/permission changes |
| R-03 | REQ-DATA-04, REQ-AUDIT-05 | Export, event generation, pipeline, and audit store | Export schema reconciliation; log samples; read permission and secret checks | Schema changes; missing events; recipient expansion |
| R-04 | REQ-REC-06, REQ-AUTHZ-02 | Database backups, file store, config and key dependencies | Timed recovery reports, marker data, and permission tests | Failed drills; added data stores; backup architecture change |

A work management tool can store this matrix, provided bidirectional traceability is preserved:

- From a risk, locate related requirements, solutions, evidence, and decisions.
- From a code or configuration change, locate requirements, risks, and assessment conclusions needing review.

Without reverse links, operations may know a test failed without knowing which feature to halt or who must be notified.

## 14. Aligning RMF with the software development cadence

Projects need not wait until all features are finished to start collecting evidence. Below is an example integration into the record portal's SDLC:

| Stage | Security requirements work | Outputs serving RMF |
| --- | --- | --- |
| Initiation and business analysis | Identify data, impact, boundaries, actors, and risk scenarios | Context and categorization rationale |
| Design | Select controls, allocate responsibilities, specify requirements and failure behavior | Control set, requirements, architectural decisions |
| Development | Implement mechanisms, test at appropriate levels, link changes | Implementation description and initial technical evidence |
| Pre-operation assessment | Test representative flows on defined configuration, note limits and findings | Assessment report and remediation plan |
| Decision | Present residual risk, conditions, and treatment options | Authorizing authority decision |
| Operation and change | Track metrics, re-assess when needed, maintain valid records | New evidence and decision updates |
| Decommissioning | Revoke access, handle data and dependencies | Operational scope closure records |

For minor changes, the project may reuse still-valid evidence and assess only affected parts. To do so, it must explain why scope, versions, configurations, and assumptions still align; do not use document age as the sole criterion.

In the example, changing a UI button color may not affect tenant checks. Changing how tenant context passes to the worker directly impacts REQ-AUTHZ-02, even if the UI looks unchanged.

## 15. Mistakes that break the risk — requirement — evidence chain

| Mistake | Why the conclusion lacks grounding | How to handle in the learning scenario |
| --- | --- | --- |
| Copying the entire control catalog into the backlog | Scope, parameters, and responsibilities remain undefined | Select justified controls and specify concrete requirements |
| Marking "compliant" just for having a mapping table | Mapping does not prove implementation or effectiveness | Link to actual evidence and assessment results |
| Lowering impact level because encryption is deployed | Mixes potential harm with current control effectiveness | Keep categorization rationale; assess protection separately |
| Marking "not applicable" for unbuilt work | Conceals gaps and residual risk | Record finding, owner, remediation milestone, and needed decision |
| Assuming shared services protect the whole app | Misses API, worker, and system configuration duties | Specify inherited parts and application-owned parts |
| Using passing tests from differently configured environments | Evidence does not represent the decision target | Verify differences and collect additional needed evidence |
| Equating assessment pass with operational authorization | Bypasses authority and residual risk review | Keep assessment report and governance decision separate |
| Using POA&M as an automatic waiver | A plan is neither completed action nor risk acceptance | Track remediation and record decisions via proper authority |
| Monitoring only software vulnerabilities | Misses failures in permissions, logs, dependencies, and recovery | Monitor the objectives and conditions used to accept risk |

## 16. Practicing with a new feature

Suppose the record portal adds a "bulk approve" feature. Learners can apply this workflow on paper or in their requirements tool:

1. Describe actors, tenants, input data, and consequences of an erroneous bulk approval.
2. Check whether this addition changes categorization rationale, boundaries, or dependencies.
3. Select relevant controls and allocate responsibilities across identity service, API, worker, and audit.
4. Write requirements for execution permissions, object scope, failure states, audit data, and business recovery.
5. Define required evidence for authorized, cross-tenant, revoked-permission, and partial-success cases.
6. Record unevidenced limits, treatment options, and required decision-makers.
7. Set monitoring conditions alongside changes that force revisiting old requirements or conclusions.

The output should read as an argument: which objective is protected, which risk makes the requirement necessary, where the system enforces it, what the evidence proves, and who owns residual risk. When this chain is clear, RMF becomes a way to manage security work across the product life cycle.
