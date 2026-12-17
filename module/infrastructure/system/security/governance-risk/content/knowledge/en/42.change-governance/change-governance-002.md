# Change advisory

A Change Advisory Board (CAB) is a cross-functional group that supports the assessment, coordination, and recommendation of changes with significant impact on services, systems, data, or the control environment. The CAB helps an organization evaluate changes from multiple perspectives—including business, architecture, operations, information security, privacy, compliance, and vendors—before deployment.

The CAB is a governance mechanism within change management. It helps decision authorities understand benefits, risks, dependencies, readiness, deployment approaches, and rollback capability. The exact structure and decision rights of a CAB depend on the enterprise's governance model. In some organizations, the CAB issues recommendations for the change authority to approve; in others, the CAB is delegated authority to decide on certain change categories within defined limits.

The CAB does not need to review every change. Repetitive, low-risk changes with pre-approved procedures can follow the standard change model. Normal changes with higher impact or uncertainty require risk-based assessment. Emergency changes may use an ECAB (Emergency CAB) or expedited workflow for rapid handling while still preserving decisions and evidence.

In information security risk governance, the CAB is especially valuable when a change may affect access permissions, data, security configurations, network connectivity, encryption, critical systems, vendors, monitoring capabilities, or recovery plans. The objective is to enable controlled change execution and ensure residual risk is understood before introducing changes into the operating environment.

## Purpose and value of the CAB

The CAB provides a forum for stakeholders to examine changes from a holistic viewpoint. The board can:

- confirm the objective, scope, and benefits of the change;
- review impact on services, assets, data, and users;
- assess information security, privacy, compliance, and operational risks;
- identify technical, vendor, deployment schedule, and concurrent change dependencies;
- verify testing, deployment, monitoring, and rollback plans;
- check resources, skills, support contacts, and communications;
- recommend conditions, mitigating measures, or deployment timing;
- identify issues requiring escalation and the authorized decision-maker;
- track post-deployment outcomes and lessons learned.

The CAB helps prevent siloed reviews where each team only evaluates its own domain. A firewall change may enable a new connection while expanding the access surface; a library upgrade may patch a vulnerability while affecting compatibility; a vendor change may lower costs while introducing data transfer risks and dependencies. Cross-functional discussion surfaces these effects prior to deployment.

The CAB also ensures changes are prioritized in alignment with risk and business needs. However, a meeting alone does not make a change safe. Decision quality depends on input information, evaluation criteria, participant competence, clear authority, and tracking post-approval conditions.

## CAB scope in information security

The following changes typically require CAB review or routing to a specialized authority:

- changes to architecture, network segmentation, firewalls, VPNs, DNS, or partner connections;
- changes to identity, authentication, authorization mechanisms, or privileged accounts;
- changes to encryption, certificates, keys, secrets, or key management mechanisms;
- deployment or modification of applications processing sensitive data;
- changes to cloud, storage, backup, logging, or monitoring configurations;
- changes to security platforms such as SIEM, EDR, IAM, WAF, or vulnerability management tools;
- changes to vendors, outsourced services, or sub-processors;
- changes to data flows, processing locations, API integrations, or sharing mechanisms;
- changes affecting RTO/RPO, DR plans, or business continuity;
- changes to critical control policies, standards, or procedures;
- changes that may affect legal, contractual, or certification obligations.

Scope must be defined in the change management policy. Minor changes should not all be routed to the CAB if doing so creates bottlenecks and delays critical changes. Conversely, high-risk changes must not be classified as minor simply because deployment time is short or few configuration lines are altered.

## Distinguishing standard, normal, and emergency changes

Change classification helps determine required assessment, approval, and evidence. Naming and definitions may vary by internal procedure, but a common model includes:

| Change Type | Characteristics | Governance Mechanism |
|---|---|---|
| Standard change | Repetitive, clear scope, low risk, pre-assessed and pre-approved; stable execution instructions | Executed per standard procedure, checking conditions and keeping records; no per-instance CAB re-approval required if within delegated scope |
| Normal change | Outside the standard category; requires impact and risk assessment and approval prior to deployment | Assessed by risk level; reviewed by CAB when meeting criteria or having cross-functional impact |
| Emergency change | Needs rapid deployment to resolve a severe incident, actively exploited vulnerability, or prevent major harm | Expedited/ECAB process, streamlined approval per authority, decision recorded, and post-deployment review |

Standard change does not mean zero risk. It means the change has been pre-assessed, has standardized execution steps, clear scope and conditions, and can be executed repeatedly within approved boundaries. If conditions change—such as environment, access permissions, or system scope—reassessment is required and it may transition into a normal change.

Emergency change does not mean bypassing governance. When time does not permit a full meeting, the organization must have an authorized approver, record the emergency rationale, perform minimum risk assessment, establish monitoring, and schedule post-deployment review. Mandatory legal or contractual requirements must still be met.

## CAB membership and roles

CAB composition should reflect the scope of changes. Not every member needs to attend every session; subject-matter experts can be invited as needed or provide pre-meeting input.

| Role | Contribution to CAB |
|---|---|
| Change manager/CAB chair | Coordinates the workflow, validates records, sets the agenda, logs decisions, and tracks conditions |
| Change owner/requester | Presents objective, scope, plan, and dependencies, and owns deployment execution |
| Service/product owner | Assesses business impact, user impact, outage window, and priority |
| Operations/SRE | Assesses deployability, monitoring, support, rollback, and operational impact |
| InfoSec/AppSec | Assesses security risks, controls, vulnerabilities, access permissions, and evidence |
| Architecture/engineering | Assesses compatibility, dependencies, design, and technical impact |
| Privacy/legal/compliance | Assesses data, obligations, contracts, and notification requirements where applicable |
| Vendor management | Verifies responsibilities, change windows, and third-party coordination |
| Business continuity/DR | Assesses impact on service continuity and recovery capabilities |
| Change authority/approver | Makes decisions within delegated authority limits |

One member may hold multiple roles in a small organization, but conflicts of interest must be identified. The change requester should not be the sole assessor and approver of a high-risk change. The CAB needs sufficient independent perspective and domain expertise to challenge the implementing team's assumptions.

### Authority and accountability

Before operating a CAB, the organization must define:

- whether the CAB has advisory or approval authority;
- which change types fall under CAB remit;
- which change authority can approve by risk tier;
- which conditions require escalation to executive leadership;
- who holds authority to approve emergency changes;
- who accepts residual risk versus who only confirms technical feasibility;
- who is permitted to deploy after approval;
- who verifies outcomes and closes the change.

The CAB should not automatically assume authority to accept all risks. Residual risk acceptance must rest with the risk owner or an authorized person under the governance framework. Information security specialists can assess and recommend, but they do not replace the business accountability of the risk owner.

## Inputs to a change request

A change record/request must provide enough information for reviewers to understand what will change, why, where, when, and the consequences of success or failure. Depending on scale, the record may include:

- change ID, title, requester, and owner;
- business objective and execution rationale;
- description of current state and desired state;
- affected systems, environments, assets, data, and users;
- change classification and initial risk level;
- deployment scope, location, change window, and expected duration;
- architecture diagrams, data flows, and related dependencies;
- information security, privacy, and compliance assessment results;
- test results, reviews, and acceptance criteria;
- step-by-step deployment plan;
- communication and support plans;
- monitoring, verification, and rollback plans;
- residual risks, exceptions, and proposed risk acceptor;
- vendors or dependent teams needing coordination;
- post-deployment plan and change closure criteria.

Records must be up-to-date and correctly versioned. If design changes after CAB review, the change owner must determine whether the change alters risk or approval conditions. Material changes in scope, data, permissions, or timing may require reassessment and re-approval.

## Pre-CAB risk assessment

The CAB must receive a structured risk analysis rather than just a composite score. The assessment should identify:

1. affected assets, services, and data;
2. threats, weaknesses, or conditions capable of causing an incident;
3. likelihood or change exposure level;
4. impact on confidentiality, integrity, availability, privacy, and compliance;
5. dependencies, concurrent changes, and propagation potential;
6. existing controls and additional measures;
7. residual risk after controls;
8. deployment, monitoring, and rollback options;
9. the authority responsible for deciding or accepting risk.

For example, opening an administrative port for remote vendor support can shorten incident resolution time but increases production exposure. The CAB must examine MFA, individual accounts, source access restrictions, time-bound privileges, session logging, per-session approval, and post-support revocation. If controls are not ready, scope may be limited or the change deferred.

A low risk score must not be used to bypass a mandatory obligation. If a change introduces legal, contractual, or licensing conditions, specialist confirmation must be obtained prior to approval.

## Aspects to review in the CAB

### Business and service impact

Identify which services are affected, which user groups are impacted, acceptable outage duration, deployment timing, and notification methods. For critical services, consider business calendars, peak seasons, dependencies, and manual operating fallbacks.

### Information security

The CAB must review changes to access permissions, attack surface, configurations, encryption, logs, monitoring, vulnerabilities, and response capabilities. Security changes can also create new risks: overly strict firewall rules can disrupt services; agent updates can degrade performance; unsynchronized key rotations can break integrations.

### Privacy and data

Changes may add data categories, purposes, recipients, processing locations, or retention periods. Determine whether data inventory/ROPA updates, notices, contracts, impact assessments, or individual rights mechanisms are required.

### Compliance and contracts

Changes must be checked against policies, standards, legal obligations, and vendor terms. If a change affects SLA commitments, processing locations, audit rights, or incident notification timelines, appropriate review is required.

### Deployability and recoverability

Evaluate resources, deployment team capability, dependencies, change windows, testing, backups, rollback, monitoring, and support contacts. Rollback options must be technically feasible without causing data loss or inconsistent states.

## CAB workflow

A CAB workflow can be structured in the following steps:

1. **Intake:** the change owner creates the request and provides minimum required information.
2. **Screening:** the change manager checks completeness, classifies the change type, and determines whether CAB review is needed.
3. **Specialist assessment:** business, technical, information security, privacy, compliance, and operations teams review relevant portions.
4. **Agenda preparation:** the change manager compiles the record, risks, open questions, and decisions required.
5. **Deliberation:** the CAB reviews benefits, risks, dependencies, timing, testing, rollback, and conditions.
6. **Decision:** approve, approve with conditions, request more information, defer, or reject per authority.
7. **Planning:** the change owner updates the plan and confirms pre-deployment conditions.
8. **Deployment:** execute strictly within the agreed scope, timing, approvers, and method.
9. **Verification:** verify outcomes, monitoring, impacts, and success criteria.
10. **Post-implementation review:** record deviations, incidents, lessons learned, and follow-up actions; close the change when criteria are met.

~~~mermaid
flowchart TD
    A[Create change request] --> B[Screen and classify]
    B --> C{CAB needed?}
    C -->|No, pre-approved standard| D[Check conditions and schedule]
    C -->|Yes| E[Business, technical, and security review]
    E --> F[Prepare CAB package]
    F --> G[Deliberate and decide]
    G --> H{Outcome}
    H -->|Approved| I[Deploy per plan]
    H -->|Conditional| J[Complete conditions and confirm]
    J --> I
    H -->|More info/Deferred| K[Update package or schedule]
    K --> E
    H -->|Rejected| L[Close request and record rationale]
    D --> I
    I --> M[Verify and monitor]
    M --> N[Post-implementation review and close]
~~~

Processing turnaround must align with risk level. Do not wait for a scheduled meeting if a change can be reviewed asynchronously and specialists have adequate information. Conversely, rapid decisions must not lose traceability of the approver, rationale, and conditions.

## How the CAB makes decisions

The CAB should use predefined outcomes:

| Outcome | Meaning | Required Action |
|---|---|---|
| Approved | Package and conditions met; change permitted within approved scope and window | Change owner confirms readiness and executes |
| Approved with conditions | May deploy after completing specific conditions | Record verifier, evidence, and condition deadline |
| More information required | Insufficient information to assess | Specify questions, provider, and deadline |
| Deferred | Unsuitable timing, resources, or dependencies | Define conditions and re-review date |
| Rejected | Risk or impact unacceptable, or proposal fails requirements | Record rationale and alternative options if any |
| Withdrawn | Requester withdraws the change | Record status and withdrawal reason |

Decisions must tie to a specific scope. Approving one change does not imply approving related changes or permitting scope expansion during deployment. If critical conditions are not met, the change owner must halt and resubmit for evaluation.

### Decision criteria

The CAB or change authority may consider:

- benefit and necessity of the change;
- residual risk against appetite and thresholds;
- fulfillment of mandatory obligations;
- testing quality and evidence;
- feasibility of deployment and rollback;
- readiness of operations and support teams;
- dependencies and concurrent changes in the same window;
- impact on customers, data, and services;
- ability to detect, respond, and recover if an incident occurs.

If critical information is missing, the appropriate outcome is typically to request more information or defer. Do not assume that absence of findings equates to low risk.

## Emergency CAB and emergency changes

An Emergency CAB (ECAB) is an expedited review mechanism for changes needed to resolve incidents, stop exploitation, remediate critical vulnerabilities, or restore services. Membership should be limited to individuals able to evaluate and decide rapidly while preserving perspectives on business, operations, information security, and related impacts.

An emergency workflow may include:

1. clearly documenting the emergency reason and consequences of delay;
2. describing the minimum necessary change;
3. identifying affected systems, data, and users;
4. performing a rapid risk assessment covering risks of changing versus risks of not changing;
5. identifying the authorized approver;
6. preparing post-deployment checks, monitoring, and recovery options;
7. notifying relevant stakeholders;
8. deploying and recording actual actions taken;
9. conducting a post-implementation review within the internally mandated timeframe.

During an active incident, immediate containment actions may be needed to reduce damage. Organizations should pre-authorize emergency response powers for the incident commander or delegated roles. Immediate containment actions can be logged under the incident response process and reviewed afterward; necessary containment must not be delayed solely to wait for a regular CAB meeting.

Following an emergency change, inspect actual configurations, services, permissions, logs, alerts, and side effects. If a temporary change was applied, it must have an expiration date, owner, and plan to transition to a permanent solution or revert.

## Controlling conflicts of interest and discussion quality

The CAB must foster an environment where assumptions are challenged and risks are presented honestly. Guiding principles include:

- requesters must disclose interests and schedule pressures that may bias decisions;
- specialists have the right to provide independent risk opinions within their domain;
- approvers should not rely solely on the deployment team's assessment;
- significant dissenting opinions must be recorded;
- mandatory requirements must not be waived by internal voting;
- risks exceeding authority must be escalated;
- absent members or members lacking relevant expertise must not be counted as having concurred.

Not every decision requires unanimous consensus. The process must define who holds final decision authority and how disagreements are resolved. Approvers must weigh specialist advice, rationale, and residual risk, then take accountability for the decision within their authority scope.

## Minutes, records, and traceability

Every CAB decision requires a record so others can understand why a change was approved, deferred, or rejected. Records should retain:

- change request ID and record version;
- objective, scope, systems, and timing;
- change classification and risk level;
- participants, roles, and specialist input;
- reviewed documents, test results, and evidence;
- questions, assumptions, open points, and dissenting views;
- decision outcome, decision-maker, and rationale;
- approval conditions, verifiers, and deadlines;
- deployment schedule, actual outcome, and incidents occurred;
- post-implementation review results and follow-up actions.

Minutes do not need a verbatim transcript of the entire discussion. Record key issues, decisions, rationale, accountabilities, and conditions accurately. If decisions are made via email or workflow rather than a meeting, equivalent details must still be recorded.

## Deployment tracking and post-implementation review

Approval marks the start of the deployment phase, not the end of governance accountability. The change owner must ensure:

- deployment stays within approved scope and window;
- implementers possess appropriate permissions and competence;
- pre- and post-deployment checks are executed;
- monitoring detects errors or unintended impacts;
- rollback is triggered when stop criteria are breached;
- stakeholders are notified as required;
- deployment evidence and outcomes are retained.

A post-implementation review (PIR) assesses whether the change met objectives, caused incidents, satisfied CAB conditions, and introduced new risks. PIR is particularly valuable for major changes, high-risk changes, emergency changes, failed changes, or disruptive changes.

PIR content may include:

- outcomes against objectives and success criteria;
- actual duration and disruption level;
- defects, incidents, rollbacks, or workarounds;
- effectiveness of controls and monitoring;
- impact on data, access permissions, and dependencies;
- whether approval conditions were completed;
- lessons learned, root causes, and improvement actions.

Do not close a change merely because a deployment script finished executing. Service state, technical criteria, and safety conditions must be verified as met.

## Metrics for evaluating CAB effectiveness

Metrics must measure speed, decision quality, and operational outcomes. Reference metrics include:

| Metric | Meaning | Note |
|---|---|---|
| Change success rate | Share of changes meeting objectives without rollback or causing defined incidents | Must define success and observation window |
| Change-caused incident rate | Level of unintended post-deployment impact | Categorize by severity and change type |
| Emergency change rate | Reliance on emergency process | Sustained high rates may indicate weak planning or change control |
| Request-to-decision lead time | Governance turnaround speed | Analyze by type and risk level; do not optimize by skipping review |
| Package rejection/return rate | Input quality and guidance to change owners | Analyze reasons for missing information |
| On-time PIR completion rate | Post-deployment verification rate | Prioritize high-risk and emergency changes |
| Overdue approval condition rate | Compliance with CAB decisions | Track owners and escalation mechanisms |
| Unapproved change rate | Process adherence | Distinguish valid emergencies from unauthorized changes |

Do not judge a CAB solely by the number of changes approved or meeting duration. A CAB that approves fast while many changes trigger incidents is not effective. Conversely, an overly slow process may incentivize teams to bypass controls. Speed must be balanced with review quality and real-world outcomes.

## Example: remote administrative access configuration change

An operations team proposes expanding remote administrative access for a vendor to support a payment platform after hours. The change shortens incident resolution times but increases production exposure.

The change owner submits a record detailing systems, accounts, support hours, connection sources, data, and the vendor. Information security assesses risks such as vendor account compromise, out-of-scope access, and lack of traceability. Operations confirms connectivity impacts and the rollback plan; vendor management verifies personnel and support contacts; the service owner evaluates business need.

The CAB requires the change to apply only to individual accounts, enforce mandatory MFA, time-bound access, source IP restrictions, per-session approval, session logging, and access revocation after support ends. The team must test in non-production, verify alerts, and provide evidence prior to deployment. The CAB grants conditional approval; the authorized approver confirms all conditions are satisfied.

Post-deployment, operations verifies access, logs, alerts, and service impact. PIR confirms timely revocation, no out-of-scope access, and support procedures working as intended. If logs are found not forwarding to monitoring, the change must be handled per approval conditions and risk reassessed before continued use.

This example shows the CAB does not merely decide yes or no on a change. It defines how to bound risk, required pre-deployment evidence, approval conditions, verifiers, and post-change monitoring.

## Common mistakes

- **Routing every change to the CAB:** creates bottlenecks and reduces time spent on critical changes.
- **No classification criteria:** high-risk changes get handled as minor or standard.
- **CAB as an announcement meeting:** lacks analysis, challenge, decisions, or accountable owners.
- **Packages missing risk and rollback:** members lack sufficient basis to assess impact and recoverability.
- **Confusing CAB with the risk owner:** an advisory group is asked to accept risk instead of the authorized owner.
- **Requesters self-approving:** lacks challenge and conflict-of-interest control.
- **Approvals without conditions:** residual risks or missing evidence go untracked.
- **Scope creep post-approval:** deployment differs from the evaluated record.
- **Abusing emergency changes:** emergency workflows become a way to bypass normal controls.
- **Skipping post-implementation review:** errors, uncompleted conditions, and lessons go unrecorded.
- **Measuring only approval speed:** ignoring incidents, rollbacks, and decision quality.
- **Not managing concurrent changes:** multiple standalone changes create unintended combined impact.

## CAB self-assessment

Before concluding that a change has been properly governed, confirm that the change was classified correctly; objective, scope, systems, and data were described; risk and impact assessments were substantiated; relevant specialist teams were consulted; the decision-maker held proper authority; approval conditions and verifiers were explicitly recorded; testing, deployment, monitoring, and rollback plans were feasible; emergency changes had rationale and PIR; actual execution did not exceed approved scope; evidence and minutes are traceable; and post-deployment outcomes were verified. If you cannot point to who decided, based on what information, what residual risks remain, and who tracks conditions, the CAB decision lacks sufficient basis to ensure the change is controlled.
