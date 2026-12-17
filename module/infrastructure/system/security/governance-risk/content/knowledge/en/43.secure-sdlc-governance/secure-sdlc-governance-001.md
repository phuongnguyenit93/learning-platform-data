# Security in planning: embedding security into project and product plans

In the Secure Software Development Life Cycle (Secure SDLC), planning is the phase where the organization defines what it will build or change, what objectives it serves, who is accountable, what resources are needed, and how to control risk. **Security in planning** means embedding information security and risk governance requirements into these decisions from the start, so that security becomes part of the scope, schedule, budget, architecture, and definition of done.

If a team only considers security right before the release date, many key decisions have already been locked in: which data is collected, which services are connected, which suppliers are selected, how access permissions are designed, and how much budget remains. At that point, making changes can delay the project or force the organization to accept risks without a thorough assessment.

In information security risk governance, planning needs to connect project objectives with assets, data, risk appetite, potential impacts, treatment options, and residual risk. The outcome is an actionable plan with clear ownership and evidence that leadership, development, operations, and audit teams can evaluate together.

## 1. Objectives of security planning

Security planning is not an isolated technical review. It is a governance activity designed to ensure the project can achieve its objectives within the risk limits accepted by the organization.

A sound security plan should answer:

1. Which systems, data, processes, and services does the project create or modify?
2. Which assets are critical, who owns them, and how does the organization depend on them?
3. What events could affect confidentiality, integrity, availability, privacy, or the organization's obligations?
4. Which security requirements must be met, who is accountable, and what evidence demonstrates the outcome?
5. What resources, skills, tools, time, and budget are needed to implement controls?
6. Which risks should be avoided, reduced, shared, or accepted; who holds the authority to decide?
7. What conditions must be met before moving to design, testing, release, and operations?

Planning creates alignment across business, product, engineering, information security, privacy, legal, procurement, and operations teams. If each group interprets scope or risk acceptance differently, the project may deliver functional features yet still fail security or audit requirements.

## 2. Defining context, objectives, and scope

Before establishing security requirements, it is necessary to understand what value the project intends to deliver and where the boundaries of the work lie. A scope that is too vague causes teams to miss dependent systems; a scope that is too broad makes the plan hard to estimate and assign.

### 2.1. Clarifying business objectives

Objectives should describe observable outcomes, such as shortening customer request handling time, supporting online payments, synchronizing data across branches, or replacing an end-of-support system. These objectives help determine the consequences if a service is disrupted, data is corrupted, or information is disclosed.

Avoid stating the objective merely as "build a new application" or "upgrade infrastructure." Specify the users, processes, services, and outcomes the project needs to protect.

### 2.2. Defining system boundaries

The planning scope should include components that are directly involved or could affect the outcome:

- Applications, APIs, background services, databases, and deployment infrastructure.
- User identities, service accounts, privileged accounts, and authentication mechanisms.
- Input data, generated data, derived data, replicas, and logs.
- Internal integrations and connections to partners, suppliers, and external services.
- Development, testing, staging, and production environments, and deployment pipelines.
- Business, operational, support, backup, recovery, and incident response processes.
- Legacy systems or existing services on which the project depends.

A simple context diagram can help the team see the boundaries clearly:

```mermaid
flowchart LR
    U[User] --> W[Application / service portal]
    W --> A[APIs and business services]
    A --> D[(Database)]
    A --> I[Integration provider]
    A --> ID[Identity provider]
    O[Operations team] --> W
    O --> A
    O --> D
```

The diagram above is only an example. The project should add data flows, administrative channels, monitoring components, secrets stores, backup platforms, and actual connections. Every component outside the boundary that still has an impact should be recorded as a dependency.

### 2.3. Identifying assets and owners

Assets are not limited to servers or devices. Assets can be customer data, encryption keys, source code, business models, authentication services, payment processes, privileged accounts, operational knowledge, or organizational reputation.

For each critical asset, record:

| Information | Question to answer |
|---|---|
| Asset | Which asset does the project create, use, or modify? |
| Owner | Who is accountable for its purpose, criticality, and usage decisions? |
| Custodian | Which team configures, operates, and maintains the asset? |
| Classification | What sensitivity level and protection requirements apply to the data or service? |
| Dependencies | Which systems, suppliers, or processes does the asset need to operate? |
| Lifecycle | How is the asset created, used, retained, shared, and decommissioned? |

The initial inventory may be incomplete. Record assumptions and assign someone to verify them, rather than treating unknown information as zero risk.

## 3. Identifying risks from the planning phase

Planning needs to produce a list of risk scenarios clear enough to analyze and assign ownership. A statement such as "there is a risk of attack" does not tell you what event could occur or which objective would be affected.

You can use the structure:

> Due to **[cause or condition]**, **[event]** may occur to **[asset, data, or process]**, leading to **[consequence to objectives or stakeholders]** within **[assessment period]**.

Example:

> Due to an intake API lacking rate limiting and object-level authorization checks, a user may gain excessive access to another person's records, leading to customer data exposure and incident handling obligations.

Common risk sources to examine include:

- Inadequate authentication, authorization, or session management design.
- Over-collected, misused, or inadequately controlled shared data.
- Vulnerabilities in source code, libraries, configurations, or third-party components.
- Exposed privileged accounts, secret keys, or certificates.
- Unavailable dependent services or supplier incidents.
- Changes that compromise data integrity or cause data disruption.
- Backup, recovery, and incident response that do not meet business needs.
- Uncontrolled release, approval, or change management processes.
- Lack of skills, documentation, or operational ownership.

Teams can use workshops, preliminary architecture reviews, data flow analysis, lessons learned from past incidents, and "what if...?" questions. In planning, the goal is to identify material scenarios and gaps needing clarification; deep technical analysis can continue in the design phase.

## 4. Assessing risks and linking to risk appetite

Not every risk requires the same level of investment. The team needs to estimate likelihood, impact, and the effectiveness of planned controls to determine priorities.

### 4.1. Assessing likelihood and impact

Likelihood describes the probability of a scenario occurring within a defined period. Impact describes the consequences if the event occurs. Impact should consider:

| Impact dimension | Example questions |
|---|---|
| Confidentiality | Which data could be accessed or disclosed without authorization? |
| Integrity | Which transactions, configurations, or records could be altered? |
| Availability | Which services would be disrupted and for how long? |
| Financial | What recovery costs, compensation, or revenue loss could arise? |
| Privacy | Could individuals suffer harm, lose control over their data, or face discrimination? |
| Legal and contractual | Which notification, retention, protection, or audit obligations are affected? |
| Reputation and customers | How might trust, continued service usage, or partner relationships degrade? |

The organization may use a qualitative 1–5 scale or quantitative methods if suitable data exists. If using a scoring matrix, preserve the component scores, scenario details, assumptions, and rationale. Do not let an aggregate score obscure a very-high-impact scenario.

### 4.2. Comparing against risk appetite and tolerance

Risk appetite is the amount and type of risk an organization is willing to accept to achieve its objectives. Risk tolerance specifies acceptable boundaries for a given scope or metric. Planning needs to understand these limits to know which requirements are mandatory, which risks must be reduced, and which cases require escalation for approval.

For example, an organization might accept brief disruption to an internal tool but not unauthorized access to customer data exceeding approved thresholds. Therefore, the project must set security requirements and release criteria aligned with the type of impact, not just an aggregate score.

### 4.3. Distinguishing inherent, current, and target risk

- **Inherent risk:** the baseline risk level before accounting for controls.
- **Current risk:** the current risk level after considering controls that are operating and verified.
- **Target residual risk:** the expected remaining risk level after completing planned treatment measures.

At the planning stage, many controls are still proposals. In that case, the team can estimate target residual risk to evaluate plan feasibility, but must not record it as current risk. Define how each measure will be verified before updating the risk status.

## 5. Translating risks into security requirements

A plan can only be executed when risks are translated into clear requirements. Requirements should describe the desired outcome, applicable scope, accountable owner, and testing method.

| Requirement category | Considerations | Example testable requirement |
|---|---|---|
| Identity and authentication | User identification, strong authentication, session management, and service accounts. | Privileged accounts must use multi-factor authentication and be reviewed on an approved cycle. |
| Authorization | Least privilege, separation of duties, and object-level access control. | Users may only read records within their granted scope; APIs must verify permissions on every request. |
| Data protection | Classification, encryption, key management, masking, and data minimization. | Sensitive data must be encrypted in transit and at rest according to approved internal standards. |
| Application security | Input validation, error handling, API protection, library management, and code review. | Critical data-processing flows must have input validation and access control testing. |
| Logging and monitoring | Events to log, retention period, log protection, and alerting. | Privileged permission changes must be logged and trigger alerts to the responsible team. |
| Resilience | Backup, recovery, redundancy, and continuity. | The service must meet the business-owner-approved RTO/RPO in exercises. |
| Configuration and change management | Baselines, approvals, deployment controls, and rollback capability. | Production changes must link to a request, an approver, and test results. |
| Privacy | Purpose, basis for processing, minimization, retention, and individual rights. | Each personal data field must have a defined purpose and retention period. |
| Supply chain | Supplier assessment, third-party components, and security clauses. | External services must undergo risk review and approval before integrating real data. |

Requirements should avoid hard-to-verify phrases such as "good security," "adequate encryption," or "meets standards." Specifically state the subject, conditions, scope, and required evidence.

### 5.1. Categorizing requirements

In the backlog or requirements documentation, requirements can be categorized as:

- **Mandatory requirements:** derived from legal obligations, contracts, policies, or approved risk thresholds.
- **Risk mitigation requirements:** controls selected to reduce a scenario's likelihood or impact.
- **Operational requirements:** monitoring, backup, response, access reviews, and support.
- **Evidence requirements:** logs, test reports, approvals, and records to be retained as proof.

Categorization helps the team understand priority levels and how to respond when resources or schedules shift. Deferring a critical security requirement must be accompanied by an impact assessment and a decision from the appropriate authority.

## 6. Planning controls by risk level

When selecting measures, the team must identify which risk component a control addresses and how its effectiveness can be demonstrated.

### 6.1. Response options

- **Avoid:** modify or stop the activity generating the risk. For example, do not collect an unnecessary data type.
- **Reduce/mitigate:** add controls to lower likelihood or consequences. For example, multi-factor authentication, network segmentation, encryption, or backups.
- **Share/transfer:** allocate part of the consequences through appropriate contracts or insurance. Organizational oversight and governance responsibilities remain.
- **Accept:** retain the risk after assessment and approval by an authorized party.

Each option should be tied to an accountable owner, deadline, cost, completion criteria, and evidence. Risk acceptance should not be the default choice when planning time is lacking.

### 6.2. Control planning

A control plan should include:

| Field | Content |
|---|---|
| Risk scenario | ID and description of the addressed scenario. |
| Measure | Specific control or change to implement. |
| Control objective | Whether it reduces likelihood, impact, or both. |
| Owner | Person accountable for completion and coordination. |
| Resources | Staffing, tools, services, budget, and skills. |
| Timeline | Start date, dependencies, and due date. |
| Acceptance criteria | Measurable conditions confirming the control is achieved. |
| Evidence | Test results, configurations, logs, approvals, or reports. |
| Residual risk | Expected risk level after implementation. |
| Approver | Authorized authority for residual risk or exceptions. |

### 6.3. Prioritizing by risk and dependencies

Do not order all requirements solely by ease of implementation. A foundational control such as identity management may affect many features and need to be implemented first. A small requirement that protects sensitive data or prevents risk from exceeding appetite may also warrant high priority.

When prioritizing, consider:

- Severity and likelihood of the scenario.
- Legal, contractual, and internal policy obligations.
- Asset criticality and the number of affected individuals or customers.
- The breadth of components impacted by the control.
- Technical dependencies, procurement lead times, and staffing availability.
- Cost of delay and the duration the organization remains exposed to the risk.

## 7. Integrating security into plans, budgets, and schedules

If security does not appear in the project plan, it is easily treated as side work and cut when schedules slip. Planning must allocate explicit resources for secure design, architecture review, testing, remediation, and operations.

### 7.1. Estimating resources

Required resources may include:

- Information security, architecture, development, testing, operations, and privacy personnel.
- Tools for secrets management, source code scanning, composition analysis, security testing, and monitoring.
- Independent assessment services, penetration testing, or specialist advisory where appropriate.
- Test environments, synthetic data, and infrastructure for security testing.
- Time to remediate findings and retest.
- Training for developers, operators, and users.
- Incident response, backup, recovery, and post-release support resources.

Do not budget only for tool costs. Tools produce output, but people are still needed to interpret findings, verify, prioritize, and remediate.

### 7.2. Building security into the schedule

A reference schedule:

| Milestone | Security activity | Required output |
|---|---|---|
| Initiation | Define scope, assets, data, stakeholders, and risk owner. | Security scope and initial risk list. |
| Planning | Define requirements, risk appetite, resources, and acceptance criteria. | Security plan, backlog, and risk treatment plan. |
| Design | Review architecture, data flows, threat model, and controls. | Architecture decisions, control requirements, and issues to resolve. |
| Development | Follow secure coding practices, code review, and component management. | Check results and remediation records. |
| Testing | Execute security functional, integration, configuration, and penetration testing per scope. | Test reports, findings, and remediation verification. |
| Pre-release | Review go-live conditions, permissions, logs, backups, response, and residual risk. | Release approval record and risk acceptance if any. |
| Operations | Monitor, review access, patch, run exercises, and track KRIs. | Operations reports and updated risk register. |

Timing and depth of activities must match the scale, system type, and risk level. A minor change to an internal tool does not require the same process as a payment system or a service processing sensitive data; however, every project must still define an appropriate minimum security baseline.

### 7.3. Budgeting time for remediation

Testing can uncover defects close to the release date. If the schedule lacks time to fix and retest, the team may be forced to choose between releasing with unresolved risk or sudden delays. Planning should allocate time for:

- Triaging findings by severity and blast radius.
- Verifying exploitability and impact.
- Remediating, reviewing code, and updating configurations.
- Regression testing to avoid introducing new defects.
- Retesting and confirming evidence.
- Assessing residual risk and obtaining approvals when needed.

## 8. Roles and governance mechanisms

Security planning needs clear accountability on both the business and technical sides. The information security team advises and verifies; the product owner is accountable for objectives and priorities; leadership or delegated authorities decide on risks exceeding thresholds.

| Role | Responsibilities in planning |
|---|---|
| Project sponsor | Confirms objectives, scope, resources, and resolves priority conflicts. |
| Product owner / business owner | Defines needs, data, impact, and business acceptance criteria. |
| Project manager | Integrates security tasks into scope, schedule, budget, dependencies, and reporting. |
| Security lead | Guides risk assessment, defines requirements, reviews design, and tracks findings. |
| Architect | Embeds controls into architecture, data flows, identity, and integrations. |
| Development team | Estimates and implements security requirements, writes secure code, and fixes defects. |
| QA / test lead | Plans security testing and verification criteria. |
| DevOps / SRE / operations | Defines deployment, monitoring, backup, recovery, and response requirements. |
| Privacy / legal / compliance | Reviews processing purposes, privacy, obligations, and contracts. |
| Risk owner | Tracks scenarios, proposes responses, and reports residual risk. |
| Authorized approver | Approves exceptions or risk acceptance within delegated limits. |

### 8.1. Example RACI assignment

RACI distinguishes who performs the work (Responsible), who is ultimately accountable (Accountable), who is Consulted, and who is Informed. Each activity should have one clear Accountable role.

| Activity | Product owner | Project manager | Security lead | Dev/QA/Ops | Risk owner / delegated authority |
|---|---|---|---|---|---|
| Define objectives and scope | A | R | C | C | I |
| Identify and analyze risks | C | R | R | C | A |
| Define security requirements | A | R | R | C | I |
| Estimate resources and schedule | C | A/R | C | R | I |
| Implement controls | I | C | C | A/R | I |
| Verify testing | C | I | C | A/R | I |
| Accept residual risk | C | R | C | I | A |

This is an example to adapt to actual organizational structure. Avoid marking everyone as Accountable or leaving no one ultimately accountable. If legal or internal governance rules require a different approver, the matrix must reflect the proper authority.

## 9. Supplier and third-party component governance

Many projects use cloud services, identity platforms, open-source libraries, partner APIs, or outsourcing vendors. Using external services does not remove the organization's responsibility for data and business outcomes.

During planning, determine:

- What data the supplier processes and for what purpose?
- Which environments or accounts the service can access?
- Are there subprocessors or different storage regions?
- What are the authentication, encryption, logging, and incident notification mechanisms?
- What are the availability, backup, recovery, and support commitments?
- How is data returned or deleted when the contract ends?
- Are there appropriate audit rights, evidence sharing, or independent assessments?
- Is there an alternative or exit plan for supplier dependencies?

Supplier review should take place before finalizing design or signing irreversible commitments. Contracts and data processing agreements should define responsibilities, incident notification, audit rights, retention, deletion, and support for individual rights requests where applicable.

For third-party software components, the project should maintain a dependency inventory, track versions and sources, check vulnerabilities, licenses, and update plans. Critical components need an owner and a process to handle supplier end-of-support.

## 10. Security and privacy in data requirements

Planning must specify what data is collected, its source, purpose, recipients, retention period, and how individuals can exercise their rights. These decisions affect architecture, cost, and risk.

Questions to ask:

- What data is strictly necessary to deliver the functionality?
- Can synthetic, mock, or de-identified data be used in testing?
- Have the processing purpose and appropriate legal/business basis been defined?
- Do privacy notices accurately reflect the operations?
- Is data shared with suppliers or transferred across borders?
- Have retention periods, deletion, anonymization, and replica handling been defined?
- Is a privacy impact assessment needed before deployment?
- Does the process for handling access, correction, or deletion requests have an owner?

Data minimization reduces the surface requiring protection. For example, if a system only needs to verify that a customer is eligible for an offer, it may store only the verification result or minimal attributes instead of copying the entire profile to a new system, provided that aligns with the purpose and applicable obligations.

## 11. Establishing decision gates and go/no-go criteria

Decision gates (security gates) are checkpoints before a project moves to the next phase. They help ensure critical security matters are reviewed at the right time.

| Gate | Check questions | Evidence |
|---|---|---|
| Planning exit | Are scope, assets, risks, requirements, roles, and resources clear? | Security plan, risk register, backlog, and RACI. |
| Design approval | Do the architecture and data flows address material risks? | Architecture diagrams, threat model, design decisions, and impact assessments. |
| Build completion | Have controls been implemented according to requirements? | Code review results, configurations, component checks, and build logs. |
| Test exit | Have required security tests passed? How are open findings handled? | Test reports, remediation tickets, and retest results. |
| Release approval | Have permissions, configs, monitoring, backups, response, and residual risk been approved? | Release checklist, test results, operations plan, and risk acceptance decisions. |
| Operational handover | Does the operations team have docs, access, alerts, runbooks, and contacts? | Handover sign-off, runbooks, monitoring configuration, and drill results. |

### Go/no-go criteria

Release criteria should be agreed upon before testing, avoiding threshold changes simply because a deadline is approaching. A set of criteria may include:

- No critical security findings remain without an approved treatment plan.
- Mandatory requirements for authentication, authorization, data protection, and logging are verified.
- Vulnerabilities and exceptions have owners, deadlines, and appropriate decisions.
- Backups, recovery, and response plans meet business requirements.
- Production access is granted according to the least-privilege principle.
- Operators have received sufficient documentation and rehearsed required scenarios.
- Residual risk is within accepted limits or approved by the authorized authority.

Go/no-go must be evidence-based. Holding a meeting or marking a checklist item done does not by itself prove a requirement is met.

## 12. Records and evidence to produce in planning

Planning records help teams coordinate and help the organization demonstrate that decisions were well-founded. Depending on project scale, some documents can be combined, but core content must remain traceable.

| Record | Content | Purpose |
|---|---|---|
| Security scope | Boundaries, components, environments, and dependencies. | Avoid missing assets or connections. |
| Asset/data inventory | Assets, data, owners, classification, and data flows. | Identify objects needing protection. |
| Initial risk register | Scenarios, likelihood, impact, controls, and owners. | Prioritize and track risks. |
| Security requirements | Security requirements and test criteria. | Turn risks into concrete tasks. |
| Security plan | Activities, resources, schedule, dependencies, and outputs. | Integrate security into the overall plan. |
| RACI | Responsible, Accountable, Consulted, and Informed roles. | Clarify authority and accountability. |
| Supplier assessment | Data, services, controls, contracts, and third-party risks. | Manage external dependencies. |
| Privacy assessment | Purpose, data types, impact, and individual rights. | Embed privacy by design. |
| Gate criteria | Phase transition and release conditions. | Ensure evidence-based decisions. |
| Risk acceptance record | Residual risk, rationale, approver, and expiration. | Substantiate risk acceptance decisions. |

### 12.1. Traceability

Link requirements to risks, controls, implementation tasks, test cases, and evidence. Example:

| Risk ID | Requirement | Task | Test | Evidence |
|---|---|---|---|---|
| R-01: unauthorized record access | REQ-AUTH-04: enforce per-record authorization | TASK-218: add API authorization check | TEST-AUTH-31: attempt out-of-scope record access | Test report and commit link |
| R-02: deployment secret exposure | REQ-SEC-09: store secrets in centralized vault | TASK-231: move keys out of app config | TEST-SEC-18: check pipeline and release package | Scan results and pipeline configuration |
| R-03: untimely recovery | REQ-BCP-02: meet approved RTO/RPO | TASK-245: configure and drill recovery | TEST-DR-07: recovery exercise | Drill report and actual elapsed time |

Identifiers in the table are illustrative. Projects should use consistent IDs across their work tracking system and evidence repository. When a requirement changes, links must be updated so reviewers know which risks and tests are affected.

## 13. Practical example: security planning for a customer service portal

An enterprise is preparing to build an online portal for customers to submit support requests, upload documents, and track resolution status. The project integrates with a customer management system, an email service, and a cloud provider.

### Step 1: Define objectives and scope

The objective is to let customers submit and track requests, reduce handling time, and provide communication history. Scope includes the web frontend, APIs, database, file storage, authentication, email, and CRM integration.

Critical assets include customer records, attachments, communication history, support staff accounts, API access keys, and portal availability.

### Step 2: Identify risk scenarios

| ID | Scenario | Consequence |
|---|---|---|
| R-01 | Because the API does not check per-record authorization, a customer could view someone else's requests by changing a reference ID. | Exposure of personal data and communication contents. |
| R-02 | Because support staff have broad access and accounts are inadequately protected, a compromised account could be used to download customer data. | Data exposure, response costs, and impact on trust. |
| R-03 | Because file storage allows broader access than necessary, attachments could be accessed without authorization. | Disclosure of customer documents and internal information. |
| R-04 | Because the portal depends on an email provider, a prolonged outage could prevent timely notifications. | Customers miss updates and support workflows slow down. |
| R-05 | Because test data is copied from production without minimization, customer information could appear in development environments. | Expands sensitive data footprint and increases exposure risk. |

### Step 3: Translate into requirements and tasks

| Risk | Security requirement | Planning task |
|---|---|---|
| R-01 | Check ownership and access scope on every API reading or modifying records. | Add cross-record access tests to the definition of done. |
| R-02 | MFA for staff accounts; role-based permissions; privileged account reviews. | Estimate identity integration, access logging, and access revocation workflow. |
| R-03 | Private file storage, time-limited access, and permission checks on download. | Design secure link issuance mechanism and expiration testing. |
| R-04 | Monitor email delivery, retry queues, and alternate support channels. | Define SLAs, alerts, and supplier coordination responsibilities. |
| R-05 | Use synthetic or de-identified data in test environments. | Add test data requirements and check data-loading pipelines. |

### Step 4: Estimate resources and schedule

The project manager coordinates with the security lead and engineering teams to schedule architecture review, threat modeling, authorization testing, file storage configuration review, supplier testing, and response drills. The budget accounts for finding remediation time, testing tools, and post-release operational support.

### Step 5: Define release conditions

Before go-live, the team requires cross-record access tests to pass, staff accounts to be protected, file storage to be non-public, logs and alerts to be operational, backup procedures to be verified, operators to receive runbooks, and all residual risks to be addressed or approved.

### Step 6: Record residual risk

Suppose the email provider lacks a complete backup channel at release time. The risk owner must record the impact, known incident frequency, existing mitigations, deadline to complete redundancy, and alert thresholds. The authorized authority decides whether to release under those conditions or delay. The decision must be stored with evidence and a review date.

This example shows how security planning establishes connections among risks, requirements, tasks, testing, and release decisions. Teams can track security progress directly in project management tools rather than waiting for a summary report at the end of the lifecycle.

## 14. Tracking security planning progress and effectiveness

Metrics help the project manager and leadership see whether the security plan is on track. Distinguish performance indicators (KPIs) from risk indicators (KRIs).

| Metric | Type | Meaning |
|---|---|---|
| Percentage of security requirements with owners and test criteria | KPI | Measures requirement readiness. |
| Percentage of critical risks with treatment plans and due dates | KPI | Measures treatment plan completeness. |
| Number of overdue severe findings | KRI | Signals unresolved risk may persist. |
| First-pass security test pass rate | KPI | Helps track implementation quality; read alongside test coverage. |
| Number of security exceptions nearing expiration | KRI | Indicates risk acceptance decisions need review. |
| Percentage of supplier dependencies assessed | KPI | Measures supply chain review coverage. |
| Number of scope changes introducing new risks | KRI | Signals planning assumptions may no longer hold. |
| Recovery exercise target pass rate | KPI/KRI | Measures ability to meet recovery requirements and uncovers gaps. |

Each metric needs a numerator, denominator, data source, reporting frequency, owner, and action threshold. For instance, "percentage of completed security requirements" must clarify which requirements count, which status qualifies as complete, and what evidence confirms it.

Do not use defect counts alone to judge security quality. Rising findings may result from better testing; falling findings may result from narrowed testing scope. Read metrics together with coverage, risk severity, and multi-period trends.

## 15. Managing changes during project execution

Planning relies on assumptions about scope, architecture, data, suppliers, and operations. These assumptions may change during development. Every significant change must be reviewed for security impact.

Changes that should trigger review include:

- Adding new data types or processing purposes.
- Exposing APIs or services to external networks.
- Changing suppliers, libraries, or infrastructure platforms.
- Adding user roles or privileged access.
- Modifying authentication, encryption, or key management architecture.
- Changing data flows, storage regions, or recipients.
- Shortening testing windows or skipping a decision gate.
- Changing RTO/RPO or service criticality.

The change management process should require the proposer to describe the rationale, scope, impact, new risks, controls to update, and approver. If a change increases risk beyond appetite, escalate to the appropriate authority before implementation.

## 16. Common pitfalls

**Introducing security too late.** Once designs and contracts are locked in, changes become costly. Identify risks and requirements from initiation.

**Handing security solely to the security team.** The security team cannot unilaterally decide business objectives, access permissions, data retention periods, or risk acceptance. Product owners, engineering, and risk owners must participate.

**Writing untestable requirements.** Phrases like "good security" do not specify pass conditions. Requirements must state scope, expected behavior, and evidence.

**Failing to allocate remediation time.** Testing finds issues, but without time in the schedule to fix them, release decisions lack solid footing. Plan for remediation and retesting.

**Treating tools as complete controls.** Having a scanner does not mean vulnerabilities are managed. People are needed to verify, prioritize, remediate, and track results.

**Overlooking suppliers and data.** Risks may reside in external services, data copies, or partner processes. Bring dependencies into scope.

**Accepting risk without proper authority.** Project teams should not self-accept risks exceeding thresholds. Decisions require an authorized approver, rationale, and expiration.

**Failing to update plans when scope changes.** Old risk registers and requirements may no longer reflect the new system. Re-review upon significant changes.

**Missing evidence.** Without approvals, test results, and operational records, the organization cannot easily prove requirements were met. Define evidence storage locations right in planning.

## 17. Security in planning checklist

### Scope and context

- [ ] Business objectives, users, and outcomes to protect are clear.
- [ ] System boundaries, environments, and integrations are defined.
- [ ] Critical assets, data, owners, and dependencies are inventoried.
- [ ] Suppliers and third-party components are identified.
- [ ] Assumptions and unverified information have assigned owners.

### Risks and requirements

- [ ] Material risk scenarios are described by cause, event, and consequence.
- [ ] Likelihood, impact, and assessment period are substantiated.
- [ ] Relevant risk appetite and tolerance are defined.
- [ ] Security and privacy requirements are translated into test criteria.
- [ ] Planned controls are linked to scenarios and risk reduction goals.

### Resources and accountability

- [ ] Security lead, risk owner, business owner, and approvers are identified.
- [ ] RACI or equivalent responsibility assignment is agreed upon.
- [ ] Staffing, skills, tools, budget, and remediation time are allocated.
- [ ] Security activities are integrated into the schedule and backlog.
- [ ] Supplier dependencies and necessary contract terms are reviewed.

### Decision gates and evidence

- [ ] Planning, design, test, release, and handover gates have clear criteria.
- [ ] Go/no-go conditions are agreed upon before testing.
- [ ] Requirements link to risks, tasks, tests, and evidence.
- [ ] Processes for residual risk acceptance and exceptions have clear authority.
- [ ] Storage locations for records, logs, approvals, and test results are defined.

### Tracking and change

- [ ] KPIs/KRIs have definitions, sources, owners, and action thresholds.
- [ ] Periodic reviews of risks and security requirements are scheduled.
- [ ] Changes in data, architecture, suppliers, or scope trigger a review.
- [ ] Operational handover, monitoring, backup, and response plans are prepared.

## 18. Connecting planning to subsequent Secure SDLC phases

Planning lays the foundation for later phases. Security requirements defined in planning are elaborated in design, implemented in development, verified in testing, checked before release, and maintained in operations.

When moving to design, the team brings along the asset inventory, risk scenarios, requirements, assumptions, and approved decisions. When moving to build and test, each requirement must have a verification method. When preparing for release, the team needs test evidence, finding statuses, operations plans, and residual risk decisions. Once in operations, monitoring outputs and incidents must feed back to update the risk register and product plan.

Security in planning succeeds when the team knows what it is protecting, why controls are needed, who is accountable, what resources are required, and what conditions permit moving forward. This approach helps the project balance business goals with information security risks while producing transparent records for governance and audit decisions.
