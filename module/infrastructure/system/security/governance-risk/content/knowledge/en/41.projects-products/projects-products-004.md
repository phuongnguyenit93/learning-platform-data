# Security review milestone

A project can finish on schedule, satisfy business requirements, and pass functional testing yet still introduce information security risk if design, configuration, or operational practices are insufficiently examined. For instance, a new application may process sensitive data without limiting access permissions; a supplier integration may transmit data over an unprotected channel; or a service may be ready to launch without monitoring and incident response plans.

A **security review milestone** is a checkpoint defined within a project or product lifecycle where accountable teams evaluate information security requirements, risks, controls, and evidence prior to permitting progression to the next phase. Review milestones provide an opportunity to catch issues when remediation costs and impacts are lower, while supplying the basis for decisions to proceed, proceed conditionally, defer, or halt.

A review milestone is not a single inspection at the end of a project. Risks evolve across the lifecycle: from ideation, requirements definition, design, development, testing, and deployment through operations and service retirement. Therefore, projects must establish milestones tailored to risk level, data nature, technology, suppliers, and degree of change. Each milestone requires clear objectives, criteria, participants, evidence, and decision authority.

## Learning objectives

After this lesson, learners will be able to:

- Explain the role of security review milestones in project and product governance.
- Distinguish security review milestones from security testing or release approvals.
- Identify project phases requiring reviews based on risk and change.
- Build entry criteria, exit criteria, and evidence for each milestone.
- Allocate responsibilities across product owners, projects, information security, operations, and stakeholders.
- Evaluate findings, residual risks, and conditions to continue a project.
- Manage exceptions, risk acceptance decisions, and remediation actions.
- Track post-release commitments and update reviews when products change.

## 1. What is a security review milestone?

A security review milestone is a control point within a project plan or product lifecycle where assessors determine whether current-phase information security requirements and risks have been adequately addressed. Results inform phase-transition decisions or authorize critical activities such as design approval, starting testing, production deployment, or product release.

A review milestone may combine several activities: document inspection, interviews, architecture assessment, threat modeling, configuration checks, test result reviews, contract reviews, or operational evidence verification. Scope depends on the milestone's objective and risk level.

### 1.1. Purpose

- **Early detection:** uncover security gaps before they become hard-to-change dependencies.
- **Risk alignment:** ensure project decisions weigh impacts on data, services, customers, and obligations.
- **Clarify accountability:** identify who resolves findings, who accepts risks, and who authorizes phase transitions.
- **Generate evidence:** retain records of requirements, assessments, tests, decisions, and conditions.
- **Manage change:** re-review when scope, architecture, data, or suppliers shift.
- **Support safe releases:** confirm prerequisites for deployment and operations are ready.

### 1.2. Distinguishing related activities

| Activity | Primary question | Output |
|---|---|---|
| Security review milestone | Does the project have sufficient basis to transition phases per information security criteria? | Review outcomes, findings, decisions, and conditions |
| Security testing | Which weaknesses exist in the component or system within testing scope? | Scan results, penetration tests, code or configuration tests |
| Architecture review | Does the design meet security principles and requirements? | Architecture feedback, risks, and design decisions |
| Threat modeling | Which assets, data flows, trust boundaries, and threats must be addressed? | Threat model and mitigation measures |
| Release approval | Does the product meet holistic release conditions? | Release decision per authority |
| Operational readiness review | Does operations have the capacity, processes, and tools to sustain the service? | Operational readiness sign-off and open conditions |

Activities may be organized within the same meeting or workflow, but objectives and criteria for each part must remain clear. A security testing report does not automatically prove all project risks are managed; a release approval minute does not replace technical evidence.

### 1.3. Milestones must be proportional to risk

A UI tweak handling no sensitive data may need only a light review. A new product storing customer data, connecting to payment systems, or granting suppliers production access requires deeper scrutiny. Review depth should be based on:

- Data sensitivity and volume.
- Criticality of the service to business operations.
- Access permissions and privilege levels.
- Complexity of architecture and integrations.
- Novel technologies or third-party components.
- Degree of deviation from approved designs.
- Legal, regulatory, contractual, and customer obligations.
- History of incidents, findings, and known weaknesses.

## 2. Integrating review milestones into the project lifecycle

Review milestones should be placed at pivotal decision points when sufficient information exists for assessment and before teams lock in hard-to-reverse commitments. Reviewing too early lacks designs or evidence; reviewing too late risks schedule delays or higher remediation costs.

### 2.1. Typical phases

| Phase | Information security focus | Example outputs |
|---|---|---|
| Ideation and initiation | Project classification, objectives, data, impact, and preliminary obligations | Initial risk assessment, review tier classification |
| Requirements and solution selection | Security, privacy, supplier requirements, and acceptance criteria | Security requirements, preliminary supplier assessment |
| Architecture design | Trust boundaries, data flows, authentication, authorization, and encryption | Architecture review, threat model |
| Development and configuration | Secure development workflows, secrets, dependencies, and change management | Code review results, configuration checks, component tracking |
| Testing and verification | Security testing, finding remediation, and control verification | Test reports, remediation evidence |
| Pre-deployment/release | Operational readiness, monitoring, response, backups, and risk sign-off | Release security decision, operational plan |
| Post-release | Real-world monitoring, incidents, changes, and open conditions | Monitoring reports, post-implementation review |
| Major changes or retirement | Change impact evaluation, data migration or deletion | Change review, exit/retirement evidence |

Not every project requires a separate meeting for every row in the table. Milestones can be combined when scope is small, provided major decisions retain appropriate criteria and evidence.

### 2.2. Placing milestones around decisions

Milestones should anchor to concrete decisions, such as:

- Prior to approving budget or selecting a supplier.
- Prior to locking architecture and data flows.
- Prior to introducing production data into test environments.
- Prior to opening connections with internal systems or third parties.
- Prior to deploying to production.
- Prior to expanding users, locations, or data types.

Crucially, the project team must know which milestones are mandatory, which conditions must be met, and who holds decision authority.

### 2.3. General workflow

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Define phase and scope"] --> B["Gather requirements and evidence"]
    B --> C["Assess risks and controls"]
    C --> D["Record findings and gaps"]
    D --> E["Propose remediation or conditions"]
    E --> F{"Meets phase gate criteria?"}
    F -->|Yes| G["Approve phase transition"]
    F -->|Conditionally| H["Approve conditions and deadlines"]
    F -->|No| I["Hold or adjust plan"]
    H --> J["Track and verify conditions"]
    I --> B
    G --> K["Archive records and continue project"]
    J --> K
</CodeBlock>

## 3. Scoping and classifying projects

Before designing milestones, understand what the project creates or modifies. Scope goes beyond the application name; evaluate data, processes, infrastructure, users, integrations, and suppliers.

### 3.1. Information to gather

- Business objectives and product owner.
- Scope of features, services, and users.
- Types of data collected, created, processed, shared, and stored.
- Legal entities, locations, and processing environments.
- Integrated internal and external systems.
- List of suppliers, libraries, SaaS services, and open-source components.
- Account types, privileged access, and remote access channels.
- Criticality and tolerable downtime.
- Legal, regulatory, contractual, and internal policy requirements.
- Known architectural decisions, assumptions, and dependencies.

### 3.2. Risk-based classification

Organizations can use a simple classification model:

| Level | Reference characteristics | Review approach |
|---|---|---|
| High | Processes sensitive data, critical services, broad privileges, key integrations, or high-impact novel tech | Multi-phase reviews with specialists, technical evidence, and appropriate senior sign-off |
| Medium | Processes internal or limited customer data, controlled integrations and access | Reviews at key milestones, checks on critical controls, and finding remediation |
| Low | Minor changes, low-sensitivity data, negligible access privileges, and easily reversible | Streamlined review confirming scope and baseline requirements |

Classification thresholds must be organizationally defined. A small project can still be high-risk if it processes highly sensitive data or grants access to critical systems.

### 3.3. Defining changes that trigger re-review

Initial classification is not permanently valid. Re-assessment must be triggered when:

- Adding data types or altering processing purposes.
- Changing architecture, platforms, storage regions, or data flows.
- Adding suppliers, subprocessors, or new integrations.
- Expanding access permissions, user groups, or service scope.
- Moving from test environments to production.
- Discovering critical vulnerabilities or experiencing an incident.
- Changing legal, contractual, or security criteria.
- Making major changes to deployment, operations, or recovery capabilities.

## 4. Designing criteria for each milestone

A review milestone can be structured around three criterion groups: entry criteria, assessment contents, and exit criteria. Criteria must be concrete, verifiable, and linked to risk.

### 4.1. Entry criteria

Before starting a review, sufficient information is needed to understand the subject:

- Confirmed project description and scope.
- Business, technical, and product owners.
- Data classification and preliminary data-flow diagram.
- Current architecture or design.
- List of integrations and suppliers.
- Information security requirements and relevant obligations.
- Identified risks and prior decisions.
- Document versions under review.

If inputs are missing, the review team must log the missing items, providers, and deadlines. Never conclude an area carries no risk merely because information is absent.

### 4.2. Assessment criteria

Depending on the phase, evaluate:

| Domain | Review questions |
|---|---|
| Governance | Are owners, approvers, and risk management mechanisms established? |
| Data | How is data classified, purpose-limited, protected, and retained? |
| Identity and access | Are users, services, and privileged accounts properly authenticated and authorized? |
| Architecture | Have trust boundaries, data flows, and integration points been analyzed? |
| Development | Are source code, secrets, dependencies, testing, and changes securely managed? |
| Infrastructure | Are configurations, segmentation, patching, encryption, and logging appropriate? |
| Suppliers | Have service scope, access rights, responsibilities, and evidence been evaluated? |
| Testing | Are findings triaged, remediated, or accepted under proper authority? |
| Operations | Are monitoring, incident response, backup, recovery, and support in place? |
| Compliance | Have applicable obligations and contractual commitments been identified? |

### 4.3. Exit criteria

Review outcomes must indicate:

- Evaluated scope and version.
- Checked criteria and referenced evidence.
- Findings, severity, and impact.
- Unresolved gaps and assumptions.
- Remediation actions, owners, and deadlines.
- Residual risks and treatment approaches.
- Phase-transition or release conditions.
- Reviewers, approvers, and decision date.

## 5. Lifecycle review milestones

### 5.1. Initiation and requirements discovery milestone

At initiation, the goal is to establish preliminary risk levels and security requirements needed in project scope. Waiting until project end to ask about data, obligations, or access permissions risks locking in designs.

Questions to inspect:

- Which business objective does the product solve?
- Does it involve personal, sensitive, or critical data?
- Who owns the data and service?
- Are suppliers or third parties involved?
- Which critical processes does the service impact?
- Are there specialized obligations or commitments?
- Which initial risks require deep analysis?

Outputs may include project classification, preliminary risk assessment, high-level security requirements, stakeholder list, and a milestone review plan.

### 5.2. Requirements and supplier selection milestone

Security requirements must enter requirements docs, selection criteria, and acceptance terms. When procuring external services, execute due diligence commensurate with risk.

Items to examine:

- Authentication, authorization, encryption, and logging requirements.
- Retention, export, return, and deletion of data.
- Processing locations and supplier access rights.
- Incident notification, timelines, and coordination mechanisms.
- Assurance evidence, audit rights, and finding remediation.
- Subprocessors and supply chain changes.
- SLAs, business continuity, and exit plans.

Outputs may include approved security requirements, supplier assessments, required contract clauses, and unresolved pre-selection risks.

### 5.3. Architecture and design review milestone

This is the moment to examine how the solution handles trust boundaries, data, identities, integrations, and threat scenarios. Teams can utilize threat modeling, architecture reviews, and data-flow analysis.

Items to check:

- Component diagrams, network zones, and trust boundaries.
- Data flows and ingress, transit, storage, or egress points.
- Authentication, authorization, and session management mechanisms.
- Protection of APIs, keys, tokens, and secrets.
- Encryption in transit and at rest, alongside key management.
- Logging, monitoring, and traceability.
- Environment segregation and least privilege principles.
- Risks from third-party components and integrations.
- Redundancy, backup, and recovery plans.

Outputs include design feedback, threat models, architectural decisions, additional requirements, and tracked risks. If unaddressed risks remain, explicitly document their impact on subsequent design choices.

### 5.4. Development and configuration milestone

During development, the team reviews implementation of approved requirements:

- Code review and change approval processes.
- Static code analysis or appropriate security checks.
- Management of libraries, dependencies, and open-source components.
- Secrets, keys, and credential management.
- Branch, pipeline, and deployment permission protections.
- Secure configuration for apps, infrastructure, and cloud services.
- Segregation of test data and production data.
- Vulnerability tracking and component updates.

Do not rely solely on clean tool scans. Examine scan scope, configs, versions, exclusions, and finding handling. Architectural or business logic risks may evade automated tools.

### 5.5. Testing and verification milestone

Before deployment, assess evidence demonstrating key controls were tested. Depending on the product, this may include:

- Authentication and authorization testing.
- Data processing and input validation testing.
- API and integration testing.
- Configuration, segmentation, and attack surface checks.
- Scoped vulnerability and penetration testing.
- Secrets and key management checks.
- Logging, alerting, and response workflow checks.
- Backup, restore, and redundancy testing.

Findings must be classified by severity, exploitability, impact, scope, and mitigability. Closing findings requires verification evidence; do not rely solely on a "fixed" status updated by a developer.

### 5.6. Pre-deployment and release milestone

The pre-release milestone verifies whether the product is ready for live deployment within approved scope. This is typically a milestone with clear decisions requiring coordination across product, project, security, operations, and risk owners.

Items to confirm:

- Release scope matches the reviewed scope.
- Critical findings are resolved or governed by valid decisions.
- Production configurations and deployment rights are inspected.
- Monitoring, alerting, logs, and response contacts are ready.
- Backups, recovery, and rollback plans are defined.
- Operational and support documentation is finalized.
- Suppliers and integrations meet conditions.
- Notification obligations and related commitments are reviewed.
- Residual risks, conditions, and durations are recorded.

Outputs are security recommendations or decisions serving the release process. Holistic release approval still follows the organization's project/product governance mechanism.

### 5.7. Post-release milestone

Post-release, real-world risks may diverge from assumptions. Monitor:

- Emerging vulnerabilities and component updates.
- User behavior and anomalous access.
- Incidents, alerts, and response times.
- Control effectiveness and open exceptions.
- Changes in suppliers, data, features, or configurations.
- SLA compliance, backups, and recovery capability.
- Remediation actions committed prior to release.

Post-release reviews confirm approved conditions were genuinely executed and uncover issues visible only in live environments.

## 6. Process for executing a security review milestone

Milestones need a unified workflow so project teams know what to prepare and assessors know how to draw conclusions.

### 6.1. Preparation

1. Identify milestone name, phase, and supported decision.
2. Confirm scope, product version, and changes since the last review.
3. Determine risk level and applicable criteria.
4. Designate reviewers, owners, and decision authorities.
5. Distribute input lists, evidence requirements, and preparation deadlines.
6. Define handling of sensitive info and record access permissions.

### 6.2. Assessment

Reviewers check evidence against criteria, interview relevant roles, and verify unclear points. Distinguish:

- Items backed by sufficient evidence.
- Items claimed but lacking evidence.
- Items not yet implemented.
- Items justified as not applicable.
- Items inconclusive due to missing info.

### 6.3. Recording findings

Each finding should include:

- ID and description.
- Linked criterion or requirement.
- Observed evidence.
- Condition or root cause.
- Impact and risk scenario.
- Severity rating and rationale.
- Recommended action.
- Assignee and deadline.
- Verification status.

Findings must be written clearly enough for the project team to understand the problem and define actions. Avoid vague entries like "strengthen security" without stating what fell short and what evidence supports the claim.

### 6.4. Decision-making at the milestone

Outcomes can be categorized as:

| Outcome | Meaning | Conditions |
|---|---|---|
| Pass | Meets phase-transition criteria | Complete evidence, no blocking issues remaining |
| Pass with conditions | May proceed under approved conditions | Clear conditions, assignee, deadline, and verification method |
| Hold | Not permitted to transition or release | Severe gaps remain or essential basis is missing |
| Rework | Must revise design, scope, or implementation and re-review | Rework plan and next review date established |
| Not applicable | A criterion does not apply to the specific scope | Rationale and confirmation by authorized role |

Status names may vary per internal workflows. Defining conditions clearly is essential to avoid differing interpretations across teams.

### 6.5. Post-decision tracking

All conditions must be logged in an action list with owners, deadlines, and closure evidence. If conditions become overdue or risk rises, escalate and re-evaluate the decision. Never allow a "pass with conditions" decision to turn into an indefinite approval.

## 7. Finding severity criteria and handling

Finding severity must reflect impact, exploitability, scope, and mitigability. A simple model can divide into:

| Level | Reference characteristics | Handling approach |
|---|---|---|
| Critical | Can lead to severe unauthorized control, major data exposure, or critical service disruption; practically exploitable | Typically requires halting transition/release until fixed or under exceptional authorized decision |
| High | Major impact on data, privileges, or services; key controls ineffective | Must fix before milestone or evaluate and approve conditions at appropriate tier |
| Medium | Significant impact but limited scope or exploitability | Establish treatment plan, deadline, and mitigation measures |
| Low | Limited impact with suitable compensating controls | Track and address per schedule |
| Observation | Improvement opportunity or issue not constituting a finding under current criteria | Record and consider during continuous improvement |

Severity definitions must align with organizational risk methodology. Do not rely solely on CVSS scores or a scanner tool to determine overall severity; examine product context, data, privileges, and exploitability.

### 7.1. Distinguishing technical severity and business risk

A vulnerability with a high technical score may pose low exposure if the component is unreachable externally and backed by verified safeguards. Conversely, a medium technical flaw can create high risk if it exposes critical data in production.

Therefore, assessment must combine:

- Technical severity.
- Exploitability and exploit prerequisites.
- Exposure level.
- Asset value and sensitivity.
- Impact on customers and operations.
- Compensating controls and effectiveness evidence.
- Relevant obligations and commitments.

### 7.2. Finding closure conditions

A finding should close only when:

- Cause or condition is addressed per plan.
- Change is deployed across the exact target scope.
- Re-testing or independent verification passes.
- Evidence is archived and linked to the finding ID.
- Residual risk is evaluated.
- Accountable person confirms the result.

If only a future fix plan or commitment exists, status must show in-progress or conditionally accepted—not closed.

## 8. Managing residual risks and exceptions

Not every risk can be eliminated prior to release. However, residual risks must be understood, evaluated, and handled under proper authority.

### 8.1. Risk acceptance record contents

- Linked risk ID and finding.
- Accepted product, system, data, and scope.
- Cause, event, and consequence.
- Existing controls and effectiveness evidence.
- Alternatives considered.
- Rationale for requesting acceptance.
- Residual risk level and assessment limitations.
- Proposer, reviewer, and approver.
- Conditions, compensating controls, and expiration.
- Events triggering re-evaluation.

### 8.2. Acceptance authority

A project manager or product owner may be accountable for delivery and product outcomes, yet does not inherently hold authority to accept all information security risks. Adhere to the organization's authority matrix, risk appetite, and policies.

Risks with major impact involving sensitive data, mandatory obligations, or critical services may require higher-tier approval and consultation with legal, compliance, or security leadership.

Internal risk acceptance decisions do not automatically waive legal obligations or contractual commitments. If a mandatory requirement goes unmet, address it per policy and consult authorized parties.

### 8.3. Compensating controls

Compensating controls are alternative or supplemental measures reducing risk when primary controls cannot yet be deployed. For instance, if centralized monitoring integration cannot finish pre-release, the team might enforce staffed manual monitoring, limit user scope, and increase review frequency short-term.

Compensating measures require:

- Target objective and risk addressed.
- Scope and limits.
- Operator and monitor.
- Frequency and pass criteria.
- Evidence to retain.
- Application duration and termination criteria.

Do not treat a temporary measure as equivalent to a long-term control without evaluating effectiveness.

## 9. Milestone evidence and records

Milestone records help others understand which criteria the project was evaluated against and what evidence backed the decision. Records also form the basis for tracking conditions and supporting audits.

### 9.1. Baseline record set

| Record | Contents |
|---|---|
| Project info | Objectives, scope, owners, version, and timeline |
| Risk classification | Risk rating, determining factors, and assessment date |
| Security requirements | Relevant functional and non-functional requirements |
| Architecture and data | Component diagrams, data flows, trust boundaries |
| Threat model | Assets, threats, weaknesses, and mitigations |
| Supplier assessment | Scope, rights, data, evidence, and residual risk |
| Test results | Reports, scope, findings, exceptions, and verification |
| Findings list | Severity, owner, deadline, and status |
| Decision | Milestone outcome, approvers, and conditions |
| Remediation plan | Actions, deadlines, resources, and closure evidence |
| Operational readiness | Monitoring, response, backups, support, and rollback |
| Post-release review | Incidents, metrics, changes, and open conditions |

### 9.2. Evidence quality

Evidence must:

- Have clear source and version.
- Match target scope and timeframe.
- Be complete enough to substantiate conclusions.
- Be verifiable or reproducible where appropriate.
- Be protected from unauthorized access or alteration.
- Link to criteria, findings, and decisions.

For example, an authentication config screenshot only shows state at one instant. Evaluating operational controls may require account scopes, applied policies, change logs, and test results. Test reports must also state version, environment, scope, and exclusions.

### 9.3. Version and change management

Each milestone must record the reviewed product version and documentation. If the team alters architecture or scope post-approval, determine whether the change invalidates prior conclusions. Retain old records for traceability—do not overwrite history.

## 10. Roles and responsibilities

Milestones require cross-functional coordination. Clear assignments avoid scenarios where information security shoulders all decisions while business and technical owners evade risk accountability.

| Role | Common responsibilities |
|---|---|
| Project sponsor | Secure resources, handle escalated issues, and oversee objectives |
| Product/business owner | Define goals, data, impacts, and accept business outcomes |
| Project manager | Embed milestones in schedules, coordinate inputs, track actions, and report progress |
| Architect | Supply designs, explain trust boundaries, and resolve architectural issues |
| Development team | Implement requirements, fix bugs, and provide technical evidence |
| Information security | Define criteria, advise on risks, execute or coordinate reviews |
| Operations/SRE | Evaluate monitoring, response, backups, recovery, and supportability |
| Legal/compliance | Review obligations, contracts, and compliance issues |
| Procurement/vendor management | Coordinate due diligence and terms with external parties |
| Authorized approver | Decide phase transitions, exceptions, or risk acceptance per policy |

### 10.1. Illustrative RACI

| Activity | Product owner | Project manager | Information security | Engineering/Operations | Approver |
|---|---|---|---|---|---|
| Classify project | A | R | R/C | C | I |
| Define requirements | A | R | R/C | R/C | I |
| Prepare evidence | C | A/R | C | R | I |
| Assess and log findings | C | C | A/R | C | I |
| Remediate | A | R | C | R | I |
| Assess residual risk | A/R | C | R/C | C | I |
| Milestone decision | C | R | C | C | A |
| Track conditions | A | R | C | R | I |

R = Responsible (executes), A = Accountable (ultimately accountable), C = Consulted, I = Informed. This is an illustrative model; organizations must adjust to their structure, authority matrix, and risk levels. Approvers must be designated before the milestone occurs.

## 11. Managing exceptions and scope changes

Projects may need to alter plans due to technical dependencies, business needs, or new findings. Any change affecting risk must be evaluated prior to implementation.

### 11.1. Exception record

An exception must document:

- Unmet criterion or control.
- Rationale and scope.
- Resulting risk and potential impact.
- Compensating measures.
- Assignee and approver.
- Expiration date and long-term remediation plan.
- Monitoring evidence and revocation conditions.

### 11.2. Changes after passing a milestone

If architecture changes, a new supplier is added, or new data is introduced after passing a milestone, the team must re-evaluate scope and criteria. Do not assume old approvals cover new changes.

A change impact assessment mechanism can determine:

1. Modified components and assets.
2. Affected trust boundaries and data flows.
3. Related requirements and controls.
4. New risks or increased risk ratings.
5. Evidence needing updates.
6. Re-review milestones and approval authorities.

### 11.3. Expiration conditions

Exceptions and risk acceptances require expiration dates or review conditions. Upon expiration, if actions remain incomplete, re-assess and obtain decisions per authority. Do not auto-renew merely because the project remains active.

## 12. Practical example: pre-release security review milestone for an app

An enterprise develops a customer record management application. The app runs on cloud infrastructure, integrates a notification service, and lets support staff access certain data to handle requests.

### 12.1. Classification and scope

The project is classified as high-risk for processing customer data, external integrations, and remote support. Pre-release review scope covers:

- Web application and APIs.
- Customer database.
- Login and authorization mechanisms.
- Notification service.
- Support accounts and supplier access rights.
- Logs, monitoring, backups, and recovery.

### 12.2. Pre-release criteria

| Domain | Criterion | Evidence |
|---|---|---|
| Access | Role-based permissions, privileged accounts restricted and suitably authenticated | Permission matrix, configs, verification results |
| Data | Data classified, transmitted, and stored per requirements | Flow diagrams, encryption configs, sharing checks |
| API | Appropriate authentication, authorization, and input controls | API test results and configs |
| Components | Dependencies managed and critical findings resolved | Component inventory, scan results, update plan |
| Monitoring | Key events logged and alerts routed to proper contacts | Log configs, test alerts, handling procedures |
| Recovery | Backups and appropriate recovery capabilities exist | Backup reports, restore test results |
| Suppliers | Support rights, incident notification, and duties defined | Supplier assessment, contracts, access logs |
| Operations | Contacts, support docs, and rollback plans exist | Runbooks, on-call roster, deployment plan |

### 12.3. Illustrative review outcome

The review team discovers supplier support accounts hold broad access rights without auto-expiration. Additionally, privileged login alerts have not been tested end-to-end from log source to on-call staff.

The team evaluates:

- Support accounts could access customer data beyond business needs.
- Lacking expiration increases exposure duration if privileges go unrevoked.
- Untested alerts could delay detection of anomalous access.

Required pre-release actions may include scoping permissions, enforcing per-session approvals, setting timeouts, enabling logging, and verifying revocation. Operations must test alerts end-to-end from source to recipient and log evidence.

### 12.4. Milestone decision

If findings are resolved and verified, the team may propose pass. If one low-severity finding remains with approved compensating controls, pass with conditions may be proposed per workflow. If broad support access persists without proper controls, the milestone may hold until remediated.

Authorized personnel inspect evidence, residual risks, and conditions before deciding. Minutes must specify the evaluated app version to prevent applying conclusions to a different release.

### 12.5. Post-release

During monitoring, the team inspects support permissions, alerts, incidents, and open actions. If the supplier alters support mechanisms or the app adds new data types, evaluate impact and potentially trigger a supplemental review milestone.

## 13. Metrics for tracking milestone effectiveness

Metrics tell the organization whether review milestones execute on time and yield useful outcomes. Combine schedule, quality, and risk metrics.

| Metric | Meaning | Note |
|---|---|---|
| % of projects classified prior to design | Early integration of information security | Define in-scope projects |
| % of milestones completed on time | Integration into project schedules | On-time completion does not equal sufficient depth |
| % of findings verified pre-release | Finding remediation level | Segment by severity and exclude open exceptions |
| Open critical findings at release | Residual risk at deployment | Inspect individual findings and decisions |
| % of overdue conditions | Post-approval commitment fulfillment | Track owners and escalate |
| % of major changes re-reviewed | Maintaining relevance | Clearly define what constitutes a major change |
| Post-release incidents linked to known findings | Signal on review and fix quality | Analyze root cause; avoid inferring solely from correlation |

Do not make low finding counts the sole objective. If reviewers feel pressured to suppress findings, issues may be downplayed or skipped. The goal should be accurate identification, proper remediation, and real risk reduction.

## 14. Common mistakes when implementing security review milestones

| Mistake | Consequence | Mitigation |
|---|---|---|
| Reviewing only at project end | Architectural flaws are hard and costly to fix | Place milestones from initiation to operations |
| One checklist for all projects | Mismatched to risk level and scope | Classify and tailor criteria |
| Milestones detached from decisions | Results do not affect schedule or scope | Define supported decisions and authority |
| Vague criteria | Teams do not know what passes | Write verifiable criteria |
| Reviewing only documents | Misses implementation and operational reality | Combine technical checks, data, and evidence |
| Relying on a single tool's output | Misses architectural or business logic risks | Combine diverse methods and expertise |
| Unassigned finding owners | Remediation stalls | Assign owners and deadlines |
| Improper risk acceptance authority | Decision invalid under internal governance | Define authority matrix before milestones |
| Conditional pass without tracking | Conditions become forgotten commitments | Maintain tracking lists, alerts, and escalation |
| Scope shifts without re-review | Prior conclusions become stale | Tie reviews to change management |
| Not recording versions | Unclear which release conclusions cover | Record product and document versions |
| Skipping post-release reviews | Fails to spot operational risks | Monitor and re-evaluate upon events |

## 15. Security review milestone record template

The following structure can be used to prepare and document a milestone:

    PROJECT / PRODUCT ID:
    MILESTONE NAME:
    PHASE:
    REVIEWED VERSION / SCOPE:
    PRODUCT OWNER:
    PROJECT MANAGER:
    REVIEWER:
    AUTHORIZED DECISION-MAKER:

    1. OBJECTIVES AND SCOPE
       Business objective:
       Systems / data / users:
       Integrations / suppliers:
       In-scope items:
       Excluded items and rationale:

    2. RISKS AND REQUIREMENTS
       Risk classification:
       Key risk scenarios:
       Security requirements:
       Relevant obligations and commitments:

    3. CRITERIA AND EVIDENCE
       Checked criteria:
       Referenced evidence:
       Evidence scope / limitations:
       Inconclusive items:

    4. FINDINGS
       ID / description:
       Severity:
       Impact:
       Action:
       Owner:
       Deadline:
       Verification evidence:

    5. RESIDUAL RISK
       Risk rating:
       Compensating controls:
       Conditions / duration:
       Re-review triggers:

    6. DECISION
       Pass / Pass with conditions / Hold / Rework:
       Rationale:
       Approver:
       Decision date and version:

    7. TRACKING
       Open actions:
       Assignee:
       Checkpoint:
       Status and closure evidence:

The template must be tailored to organizational workflows and authority matrices. Never record assumptions as facts; unverified items must explicitly assign an owner and deadline.

## 16. Checklist for milestone participants

Before the milestone:

- Are product scope and version defined?
- Are risk level and applicable criteria agreed upon?
- Are required documents, diagrams, and evidence ready?
- Are reviewers and approvers designated?
- Do prior-milestone findings have statuses and owners?

During the milestone:

- Does evidence match target scope and timeframe?
- Are criteria consistently applied?
- Are any items claimed without verification?
- Do findings describe specific impacts and risks?
- Are dissenting views and assumptions recorded?

After the milestone:

- Does the decision state approver and version?
- Do conditions have assignees, deadlines, and verification methods?
- Is residual risk updated?
- Do scope changes trigger supplemental reviews?
- Are records traceable and appropriately protected?

## 17. Self-check

### Question 1

A project completed penetration testing with zero critical findings. Why is a pre-release security review milestone still required?

**Hint:** Penetration testing covers only the tested scope and timeframe. The milestone also inspects requirements, data, architecture, suppliers, access rights, monitoring, backups, response, obligations, and residual risks. Test results alone do not prove all release conditions are met.

### Question 2

A minor product change adds a customer data export feature to a new supplier. Must risk level and review milestones be re-evaluated?

**Hint:** Likely yes. Even with a minor UI or feature change, new data flows and processors can alter scope, obligations, access permissions, and risks. Conduct a change impact assessment to determine the appropriate review depth.

### Question 3

The project team proposes "pass with conditions" due to an unresolved medium finding. What info is needed prior to approval?

**Hint:** Include finding description, impact, residual risk, compensating measures, assignee, deadline, verification criteria, re-review triggers, and authorized approver. Verify whether conditions align with appetite and applicable obligations.

### Question 4

After architectural approval, the team switches authentication providers and moves data to another region. Can old architectural conclusions still be used?

**Hint:** Do not assume so. Changing suppliers and data locations can impact trust boundaries, access rights, obligations, contracts, and data flows. Assess impacts, update evidence, and execute a supplemental review milestone based on risk level.

### Practical exercise

Select a hypothetical project such as an HR app, customer portal, payment platform, or data storage service. Design three review milestones: initiation, design, and pre-release.

| Element | Requirement |
|---|---|
| Classification | Determine risk level and deciding factors |
| Milestones | State the decision each milestone supports |
| Criteria | Define entry conditions, check items, and outputs |
| Evidence | List documents, configs, logs, or test results |
| Roles | Assign preparers, reviewers, and approvers |
| Findings | Define classification, tracking, and verification |
| Decisions | Define pass, pass with conditions, or hold conditions |
| Changes | State events triggering re-review |

Upon completion, check whether someone outside the project can understand what each milestone decides, what evidence supports the decision, and who owns the residual risk.

## Key takeaways

Security review milestones are checkpoints with clear goals and criteria within the project or product lifecycle, verifying whether security risks and requirements are sufficiently handled to transition phases. Milestones must be tailored to risk levels, anchored to decisions, and backed by owners, evidence, and approval authority. Reviews should span initiation through operations and re-trigger when scope or context shifts. Findings and residual risks require actions, deadlines, and verification mechanisms; conditional approvals must never become indefinite commitments.
