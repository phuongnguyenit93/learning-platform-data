# Project risk governance

Project risk governance is the system of roles, authorities, principles, processes, and oversight mechanisms that helps an organization identify, assess, treat, and monitor risks throughout the project lifecycle. For digital products, the governance scope also extends across the stages of ideation, design, development, release, operation, change, and product retirement.

Project risk governance ensures that decisions regarding scope, budget, schedule, architecture, data, suppliers, and releases are considered alongside their impact on information security, privacy, compliance, continuity, and business objectives. Risk does not belong solely to the project team or the information security team. Sponsors, product owners, project managers, risk owners, architects, development teams, operations, GRC, and suppliers all have appropriate responsibilities.

Within the **SECURITY_GOVERNANCE_RISK** module, project risk governance connects enterprise governance with concrete implementation work. Organizations must translate risk appetite into decision criteria, assign each risk to an owner and treatment measures, retain evidence, track residual risk, and ensure risk acceptance decisions are approved with proper authority. This approach enables projects to deliver products that meet business objectives while managing risks related to data, systems, networks, people, suppliers, and operations.

## 1. What is project risk governance?

Project risk governance is how an organization oversees and makes decisions regarding risks that could affect project or product objectives. It defines:

- who is responsible for managing the project and product;
- who owns each risk and control;
- who has the authority to decide on budget, scope, release, and risk acceptance;
- which criteria are used to evaluate risk levels;
- which risks must be reported or escalated;
- when a project is permitted to pass through a decision gate;
- what evidence must be retained to demonstrate decisions and controls;
- how actions, exceptions, and residual risks are tracked.

Governance answers the question "who decides, under what principles, and to what extent are they accountable?". Risk management answers "what could happen, to what degree, and how should it be treated?". The two activities must be combined. If there is only a risk assessment process without authority and oversight mechanisms, actions may be delayed or left unexecuted. If there is only an approval board lacking reliable risk information, decisions will lack a sound basis.

### 1.1. Distinguishing project risk and product risk

| Perspective | Project risk | Product risk |
|---|---|---|
| Subject | Time-bound effort to create a specific outcome | Product/service across its entire lifecycle |
| Objective | Achieving scope, schedule, budget, quality, and benefits | Maintaining value, security, compliance, experience, and operability |
| Timeframe | Typically focused from initiation to handover/project closure | Begins at ideation and continues through operations, changes, and product retirement |
| Typical risks | Schedule delays, budget overruns, resource shortages, scope creep, integration failures | Data breaches, vulnerabilities, fraud, service disruptions, product defects, supplier dependencies |
| Accountable roles | Sponsor, project manager, workstream owner, risk owner | Product owner, service owner, business owner, risk owner |
| Governance outcome | Decision to continue, adjust, pause, or close the project | Decision to release, change, restrict, maintain, or retire the product |

A project may conclude when the product is handed over, but product risks continue to exist. Therefore, the risk register, controls, exceptions, obligations, and treatment plans must be transferred to the operations/product owner.

### 1.2. Scope of risk

Project governance in this module examines risks related to:

- business objectives, strategy, and expected benefits;
- scope, schedule, cost, resources, and quality;
- architecture, technology, integration, and data;
- information security and privacy;
- legal, regulatory, licensing, and contractual obligations;
- suppliers, subcontractors, and the supply chain;
- deployment, operations, continuity, and recovery;
- people, capability, organizational change, and communication;
- dependencies, concentration risk, and cascading impacts.

## 2. Principles of project risk governance

An effective model needs to apply the following principles:

1. **Aligned with objectives:** assess risks by their impact on business outcomes and project objectives, not merely against a technical checklist.
2. **Early and continuous:** examine risks from ideation, update them upon changes, and maintain oversight after handover.
3. **Clear ownership:** every risk, action, and decision must have an accountable owner.
4. **Proportional:** the level of control and oversight corresponds to materiality, data, services, and exposure.
5. **Integrated into decision-making:** risks must substantively influence choices regarding architecture, priorities, budget, release, and operations.
6. **Evidence-based:** assessments and conclusions require traceable data, assumptions, and sources.
7. **Transparent:** record uncertainties, exceptions, disagreements, and limitations.
8. **Adaptable:** methodologies must fit sequential, agile, or hybrid delivery approaches.
9. **No transfer of accountability via contract:** outsourcing activities does not mean the organization is absolved of responsibility for managing its own risks.
10. **Learn from reality:** incidents, near misses, testing, audits, and customer feedback must update risk assessments.

## 3. Governance structure and roles

Project risk governance requires clear decision-making tiers. Structures may differ across small organizations, large programs, and enterprises with product portfolios, but responsibilities must be clearly delineated.

| Role | Primary responsibilities |
|---|---|
| Board/Executive sponsor | Ensure project alignment with strategy, allocate resources, oversee material risks, and make decisions within authority |
| Steering committee | Review progress, benefits, dependencies, risks, issues, and decisions exceeding project authority |
| Project manager | Coordinate plans, dependencies, risk register, actions, reporting, and decision gates |
| Product owner | Accountable for prioritizing product value, requirements, and trade-offs within assigned scope |
| Business owner | Own business outcomes, business processes, and business risks |
| Risk owner | Assess, decide on treatment, and monitor a specific risk within authority |
| Control owner | Design/operate controls and provide evidence |
| CISO/security architect | Provide information security requirements, architecture, and assessments |
| Privacy/legal/compliance | Identify obligations, advise on application, and monitor compliance |
| Solution/data architect | Define architecture, data flows, dependencies, and design risks |
| Engineering/QA/DevOps | Build, test, deploy, and operate technical controls |
| Operations/service owner | Receive the service, manage operations, incidents, recovery, and post-handover risks |
| Procurement/vendor manager | Conduct due diligence, contracting, monitoring, and vendor change management |
| PMO/GRC | Provide methodology, aggregate portfolios, criteria, reporting, and support oversight |
| Internal audit | Independently evaluate how the organization governs projects, risks, and controls |

### 3.1. Risk owner and project manager are not the same role

The project manager coordinates the work and ensures risks are recorded, discussed, and tracked. The risk owner is accountable for the substance of the risk, selecting treatment within authority, and accepting residual risk if permitted. A project manager may concurrently act as the risk owner for certain risks, but should not by default own all project risks.

### 3.2. The Three Lines model

The Three Lines model helps distinguish direct management from specialist oversight and independent assurance:

- **First line:** project teams, product owners, business owners, engineering, and operations directly own activities, risks, and controls.
- **Second line:** GRC, risk management, CISO, privacy, and compliance establish methodologies, advise, monitor, and challenge.
- **Third line:** internal audit provides independent evaluation of governance, risk management, and controls.

~~~mermaid
flowchart TB
    G[Board of Directors / Executive Management]
    S[Steering committee / Sponsor]
    F1[First line: Project, Product, Engineering, Operations]
    F2[Second line: GRC, CISO, Privacy, Compliance]
    F3[Third line: Internal audit]
    G --> S
    S --> F1
    F1 <-->|Advise, monitor, challenge| F2
    F3 -.->|Independent assurance| G
    F3 -.->|Independent evaluation| F1
    F3 -.->|Independent evaluation| F2
~~~

Internal audit should not operate the risk register, approve designs, or take management responsibility for controls and then audit that same work.

### 3.3. Reference RACI

| Activity | Sponsor/SteerCo | Project manager | Product/business owner | CISO/GRC/Legal | Control owner | Internal audit |
|---|---|---|---|---|---|---|
| Approve charter and objectives | A | R | C | C | I | I |
| Define risk criteria | I | R | C | A | C | I |
| Identify and record risks | I | A/R | R | C | R | I |
| Design controls | I | C | A | C | R | I |
| Operate controls | I | C | A | C | R | I |
| Go/no-go decision | A | R | C | C | I | I |
| Accept residual risk | A per authority | C | R per role | C | C | I |
| Independent assessment | I | I | I | I | I | A/R |

The RACI must be tailored to the organizational structure and authority matrix. Do not use RACI to replace legal obligations or formal approval authorities.

## 4. Project risk governance framework

The organization should maintain a common set of rules, then tailor them to the scale and materiality of each project.

### 4.1. Project risk governance charter

The charter or project governance document should specify:

- objectives and expected outcomes;
- scope, boundaries, and assumptions;
- sponsor, steering committee, and decision-makers;
- project manager, product owner, and workstream owners;
- risk owner and control owner roles;
- criteria for assessing likelihood, impact, and priority levels;
- risk appetite, tolerance, and escalation thresholds;
- meeting and reporting cadence;
- decision gates and go/no-go criteria;
- exception and risk acceptance processes;
- evidence and record retention requirements;
- how risks are handed over to operations.

### 4.2. Policy and methodology

Project methodology must be consistent with enterprise ERM and information security policies. Elements that should be standardized include:

- definitions of risk, issue, assumption, dependency, and decision;
- risk statement structure;
- likelihood and impact scales;
- how inherent and residual risks are determined;
- how control effectiveness is evaluated;
- prioritization and escalation criteria;
- acceptance authority and validity duration;
- how risks are closed or transferred to operational activities.

### 4.3. Risk criteria and appetite

Risk appetite is the level of risk an organization is willing to accept in pursuit of its objectives. Tolerance is the acceptable boundary of variation around objectives or risk levels. Project risk criteria must translate these concepts into concrete thresholds.

For example:

- do not permit release with open critical vulnerabilities lacking approved treatment;
- do not introduce production data into test environments without valid justification and appropriate controls;
- do not accept missing mandatory obligations or licensing conditions;
- all privileged supplier access must have an owner and monitoring mechanism;
- critical services must demonstrate recovery capability against approved targets.

These are examples of internal criteria. Organizations need to define practical thresholds based on policy, obligations, and context; do not treat these examples as universal legal requirements.

## 5. Identifying risks in projects and products

Risks should be identified from multiple sources, not solely from an initial project kickoff workshop.

### 5.1. Identification sources

- business case, objectives, and assumptions;
- business requirements and product backlog;
- architecture, data flows, and threat models;
- asset inventory and data classification;
- integration, API, and interface designs;
- resource and capacity plans;
- suppliers, contracts, and subcontractors;
- legal, regulatory, and customer contractual requirements;
- testing, vulnerability scanning, and code review results;
- incidents, near misses, and lessons learned from prior projects;
- business impact analyses and recovery plans;
- changes in market, technology, and threats.

### 5.2. Risk statement structure

A clear description typically includes:

**Due to [cause/condition], [event] may occur, leading to [consequence to objectives].**

For example:

"Due to customer data being synchronized to the test environment without a data masking process, personal information may be accessed by development team members outside the required scope, leading to a breach of data protection obligations and loss of customer trust."

This structure helps distinguish cause, event, and consequence. Avoid vague descriptions such as "security risk" or "possible schedule delay" without stating why, what event, and which objective is affected.

### 5.3. Common risk categories

| Category | Examples |
|---|---|
| Strategic/business | Project no longer aligns with strategy or fails to deliver expected benefits |
| Scope/requirements | Unclear requirements, continuous changes, or omitted critical requirements |
| Schedule/dependency | External dependency delays causing missed release milestones |
| Cost/resources | Budget overruns, skill shortages, or loss of key personnel |
| Architecture/technology | Architecture fails to handle load, integration errors, or end-of-support technology |
| Cybersecurity | Vulnerabilities, unauthorized access, malware, misconfiguration, or secret exposure |
| Privacy/data | Processing data for improper purposes, lacking legal basis, excessive retention, or improper data transfer |
| Compliance/legal | Failure to meet regulations, licenses, contracts, or notification obligations |
| Third-party | Supplier fails to meet controls, loses operational capability, or changes subcontractors |
| Operational/resilience | Missing runbooks, unrestorable backups, or insufficient monitoring |
| People/change | Lack of user adoption, insufficient training, or unclear accountability |
| Fraud/abuse | Fraud, feature abuse, transaction manipulation, or account abuse |
| Reputation/customer | Poor experience, complaints, loss of trust, or negative publicity |

### 5.4. Risk, issue, assumption, and dependency

| Term | Meaning | Example |
|---|---|---|
| Risk | Uncertain event that may affect objectives | Supplier may delay API delivery |
| Issue | Problem that has already occurred and requires handling | Current API delivery is already two weeks late |
| Assumption | Hypothesis currently used for planning | Supplier will support testing from the agreed date |
| Dependency | Outcome reliant on another activity or party | Integration testing requires partner environment |
| Decision | Choice that has already been made | Postpone release to complete security testing |

A risk can become an issue when the event occurs. Keeping these concepts separate prevents reporting from confusing uncertainties with materialized events.

## 6. Assessing and prioritizing risks

Risk assessment needs to combine likelihood, impact, exposure, control effectiveness, and timeframe.

### 6.1. Inherent and residual risk

- **Inherent risk:** the level of risk before accounting for controls.
- **Current risk:** the level of risk in the current context, considering existing and operating controls.
- **Residual risk:** the remaining risk after controls or treatment measures are applied.
- **Target risk:** the expected level of risk after planned actions are completed.

Having a remediation plan should not be treated as evidence that residual risk has decreased. Re-assess only when controls are implemented and effectiveness evidence exists.

### 6.2. Likelihood and impact

Likelihood may consider:

- frequency or historical data;
- exploitability and exposure level;
- complexity and prerequisites;
- degree of reliance on third parties;
- changes in technology and threats;
- detection and prevention capabilities.

Impact may consider:

- financial loss and remediation costs;
- customers and user experience;
- confidentiality, integrity, and availability of data;
- operations and downtime duration;
- legal, regulatory, and contractual consequences;
- human safety where applicable;
- reputation and strategic objectives.

### 6.3. Illustrative qualitative matrix

| Likelihood \ Impact | Low | Medium | High | Very high |
|---|---|---|---|---|
| Very low | Low | Low | Medium | High |
| Low | Low | Medium | High | High |
| High | Medium | High | High | Very high |
| Very high | Medium | High | Very high | Very high |

This matrix is an example only. The organization must define descriptions for each level, thresholds, aggregation methods, and corresponding actions. For mandatory obligations, treatment priority cannot rely solely on likelihood-impact scores.

### 6.4. Concentration and cascading risk

A project may introduce additional dependencies on shared platforms, suppliers, accounts, infrastructure regions, or shared services. Assess:

- how many components depend on the same point;
- if that point fails, which services are affected;
- whether propagation paths exist via permissions, data, or networks;
- whether redundancies are independent of common failure causes;
- whether alternatives and failover timeframes exist.

Concentration risk may not stand out when assessing individual components separately, yet can become material when aggregated at the portfolio level.

## 7. Managing the project risk register

The risk register is the central record for logging and tracking risks. It must support decisions and actions, not merely serve as a static listing.

### 7.1. Recommended data fields

| Field | Content |
|---|---|
| Risk ID | Unique identifier |
| Risk statement | Cause, event, and consequence |
| Category | Risk category |
| Project/product | Related project, product, or service |
| Asset/data/service | Affected assets, data, and services |
| Risk owner | Person accountable for the risk |
| Control owner | Person responsible for the control |
| Inherent rating | Inherent risk level |
| Existing controls | Controls currently in place |
| Control effectiveness | Assessment of control effectiveness |
| Current/residual rating | Current/residual risk level |
| Appetite/tolerance | Applicable acceptance threshold |
| Treatment | Avoid, reduce, transfer/share, or accept |
| Action/owner/due date | Action item, assignee, and deadline |
| Trigger/KRI | Condition or indicator to monitor |
| Dependency | Internal/external dependencies |
| Evidence | Evidence and storage location |
| Status | Current status and review date |
| Decision/reference | Decision, approver, and link to minutes |

### 7.2. Risk statuses

The following statuses may be used:

- Identified: newly recognized;
- Assessed: evaluated;
- Treatment planned: plan established;
- In progress: currently being treated;
- Monitoring: under ongoing observation;
- Accepted: accepted under proper authority and conditions;
- Escalated: raised to a higher decision tier;
- Closed: eliminated or no longer applicable, with justification;
- Transferred to operations: handed over to an operational owner.

Do not close a risk merely because the project ends. If the risk persists in the product, it must be handed over with confirmed acceptance by the receiving owner.

### 7.3. Linking with issue, decision, and change logs

The risk register should link to:

- issue log to track materialized problems;
- decision log to record decisions and rationale;
- change log to track scope, design, and schedule changes;
- dependency register to track dependencies;
- control/evidence register to substantiate controls;
- project plan/backlog to tie actions to actual work.

## 8. Integrating risk into the project and product lifecycle

Risk governance must be embedded into each stage and decision gate. If assessed only right before release, many issues regarding architecture, data, and suppliers may already be expensive to fix.

~~~mermaid
flowchart LR
    A[Ideation / Business case] --> B[Initiation and planning]
    B --> C[Design / Architecture]
    C --> D[Development / Integration]
    D --> E[Testing / Security validation]
    E --> F[Go-live / Release]
    F --> G[Operations / Monitoring]
    G --> H[Change / Upgrade]
    H --> G
    G --> I[Product retirement / Exit]
~~~

### 8.1. Ideation and business case

At the initial stage, identify:

- objectives, benefits, and success criteria;
- expected data and user groups;
- required services, systems, and third parties;
- legal, contractual, and licensing obligations;
- impact if the product suffers a data breach or disruption;
- materiality and risk appetite;
- key assumptions and dependencies.

**Decision gate:** Is there sufficient basis to proceed with investment? Do material risks have owners and assessment plans?

### 8.2. Initiation and planning

Establish the charter, roles, risk criteria, security plan, data plan, supplier governance, and reporting cadence. Allocate resources for testing, independent assessment, vulnerability remediation, and recovery.

**Decision gate:** Are scope, resources, authorities, and accountabilities clear? Have dependencies that could impact the critical path been identified?

### 8.3. Design and architecture

Conduct threat modeling, privacy impact screening, data-flow mapping, security architecture review, and dependency assessment. Define trust boundaries, access permissions, encryption, logging, segmentation, and resilience.

**Decision gate:** Does the architecture meet security, data, and operational requirements? Are remaining design risks within limits or escalated to the appropriate tier?

### 8.4. Development and integration

Integrate secure coding, code reviews, secrets management, dependency checks, CI/CD, change control, and environment access controls. Track risks arising from API integrations, data, service accounts, and suppliers.

**Decision gate:** Have required controls been implemented? Have risks from external components and test data been addressed?

### 8.5. Testing and validation

Conduct functional, performance, security, privacy, recovery, and operational acceptance testing. Track defects, vulnerabilities, deviations, and exceptions; verify remediation evidence.

**Decision gate:** Are acceptance criteria met? Are there unresolved critical findings? Do residual risks have valid decisions?

### 8.6. Go-live and release

Verify readiness, access permissions, logging, monitoring, runbooks, backups, rollback, customer communications, and support. Ensure on-call staff, incident contacts, and suppliers are ready.

**Decision gate:** Is there sufficient evidence to release? Are go/no-go criteria met? Have authorized personnel approved all exceptions?

### 8.7. Operations and continuous improvement

Monitor metrics, incidents, changes, vulnerabilities, supplier performance, complaints, and emerging risks. Update the risk register and re-assess upon triggers.

**Decision gate:** Does the product continue operating within acceptable risk levels? Is there a need to restrict features, alter architecture, or strengthen controls?

### 8.8. Product retirement and transition

Plan for data return/deletion, access revocation, contract termination, service transition, mandatory record retention, and dependency handling. Verify that data copies and access permissions are properly handled.

**Decision gate:** Have obligations to customers, suppliers, and regulators been fulfilled? Do remaining post-retirement risks have an owner?

## 9. Stage gates and go/no-go decisions

A stage gate is a formal checkpoint before a project transitions to the next phase. Gates must rely on predefined criteria rather than a subjective feeling that the project is nearly done.

### 9.1. Contents to review

- phase objectives and exit criteria;
- open material risks;
- mandatory controls implemented;
- testing results and findings;
- legal, contractual, and data obligations;
- supplier dependencies and readiness;
- operational, monitoring, and incident response capabilities;
- rollback and recovery plans;
- exception/risk acceptance decisions;
- evidence and approvers.

### 9.2. Gate outcomes

| Decision | When to use | Action |
|---|---|---|
| Go | Criteria met and risks within limits | Proceed to next phase |
| Conditional go | Remaining conditions are controllable and permitted | Record conditions, owner, deadline, and triggers |
| Hold | Missing evidence or risks requiring prior resolution | Pause phase transition |
| Rework | Design/deliverables fail to meet requirements | Return for remediation and re-verification |
| No-go | Unacceptable risks or conditions | Do not release / do not proceed under current approach |
| Escalate | Issue exceeds the authority of the current board | Refer to the appropriate decision-making tier |

Do not use conditional go to delay mandatory obligations or legitimize risks exceeding limits. Conditions must be specific, have an accountable owner, and include a verification method.

### 9.3. Example go-live criteria

- identity and privileged access controls have been verified;
- production data and test data are segregated;
- critical vulnerabilities are resolved or governed by a valid decision;
- critical logging and alerting are operational;
- backups and restores have been tested;
- runbooks and incident response contacts are confirmed;
- critical suppliers meet support conditions;
- notification and data protection obligations have been reviewed;
- residual risks are recorded and approved with proper authority.

## 10. Integrating information security into the delivery lifecycle

Security should not be merely a final check at the end of a project. Controls must be embedded into design, development, testing, deployment, and operations processes.

### 10.1. Security by design

Incorporate security requirements from the design stage:

- classify data and map data flows;
- define threat models and trust boundaries;
- design authentication, authorization, and privilege management;
- protect data in transit and at rest;
- manage keys, secrets, and certificates;
- segment networks and restrict communications;
- design logging, monitoring, and audit trails;
- define backup, restore, and resilience requirements;
- evaluate suppliers and software components.

### 10.2. Secure SDLC and DevSecOps

Activities that can be integrated include:

- static application security testing (SAST);
- software composition analysis (SCA);
- infrastructure-as-code configuration scanning;
- secret scanning in repositories;
- dynamic application security testing (DAST);
- manual reviews and authorized penetration testing;
- CI/CD permission controls;
- artifact signing and verification;
- change management, approvals, and rollback;
- post-release vulnerability tracking.

Using tools does not automatically prove a product is secure. Scope, configuration, result quality, false positive handling, ownership, and remediation timelines must be defined.

### 10.3. Data governance and privacy

For products processing personal or sensitive data:

- define processing purposes and roles;
- minimize data collection;
- determine applicable legal bases and obligations;
- restrict access permissions;
- control data sharing and transfers;
- define retention periods and deletion mechanisms;
- conduct impact assessments where required;
- manage data subject requests;
- preserve evidence and handle incidents.

### 10.4. Environment controls

Development, test, staging, and production environments require appropriate boundaries, permissions, and data. Production data should not be copied to less controlled environments without valid justification and appropriate safeguards.

## 11. Managing changes and decisions in projects

Changes to scope, architecture, schedule, data, or suppliers can alter risk. Change management processes must require impact assessment prior to approval.

### 11.1. Types of changes requiring assessment

- adding new features or integrations;
- altering data flows or processing purposes;
- changing permissions, roles, or accounts;
- changing suppliers or subcontractors;
- changing storage regions or processing locations;
- modifying architecture, technology, or platforms;
- altering release timelines;
- reducing testing scope or bypassing a control;
- modifying contract terms or SLAs;
- changing business objectives or customer segments.

### 11.2. Change assessment process

~~~mermaid
flowchart TD
    A[Change request] --> B[Classify and determine scope]
    B --> C[Assess business, security, privacy, compliance impacts]
    C --> D[Update risk register and dependencies]
    D --> E[Identify controls and test plan]
    E --> F[Approve per authority]
    F --> G[Implement and record evidence]
    G --> H[Post-change verification]
    H --> I[Update documentation and risk owner]
~~~

### 11.3. Decision log

For material decisions, record:

- Decision ID and date;
- context, problem, and options;
- risk information and assumptions;
- chosen option and rationale;
- rejected options and trade-offs;
- proposer and approver;
- conditions, duration, and review triggers;
- links to the risk register and evidence.

The decision log enables the organization to explain why an option was chosen, who held authority, and which risks were considered.

## 12. Risk treatment and risk acceptance in projects

After assessment, the risk owner must select an appropriate treatment:

- **Avoid:** alter or cease the activity to eliminate the risk;
- **Reduce:** lower likelihood or impact through controls;
- **Transfer/share:** share part of the risk via contracts, insurance, or other mechanisms, without eliminating total accountability;
- **Accept:** accept residual risk with proper authority and conditions.

### 12.1. Treatment plan

Each action should include:

- target risk and objective;
- concrete measures;
- control owner and assignee;
- budget, resources, and dependencies;
- start date and due date;
- success criteria;
- evidence to collect;
- expected residual risk;
- tracking and escalation mechanisms.

### 12.2. Risk acceptance conditions

An acceptance decision should specify:

- risk scenario and scope;
- inherent/current/residual risk levels;
- rationale for acceptance and alternatives considered;
- impact on appetite and tolerance;
- legal, contractual, and licensing obligations;
- compensating controls;
- risk owner and approver;
- duration, triggers, and review date;
- monitoring metrics;
- contingency plan if risk increases or conditions change.

### 12.3. Limits of risk acceptance

Risk acceptance is not a tool to bypass mandatory obligations, conceal deficiencies, or replace necessary remediation actions. If risk exceeds appetite, the approver must hold appropriate authority or escalate. Projects must not unilaterally decide to override legal conditions or mandatory gates.

### 12.4. Temporary risks during implementation

When long-term measures are incomplete, interim controls may be needed, such as restricting functionality, increasing monitoring, reducing privileges, requiring dual approval, or limiting user groups. Interim measures must have an owner, expiration date, and revocation criteria.

## 13. Managing suppliers and project dependencies

Projects and products frequently depend on software vendors, cloud providers, identity services, APIs, data providers, consultants, testing firms, or operational partners. Supplier risks must be assessed prior to selection and continuously monitored throughout the lifecycle.

### 13.1. Pre-engagement due diligence

Assessments may evaluate:

- criticality of the service;
- data and access permissions;
- financial and operational capacity;
- information security and privacy controls;
- assurance reports/certifications;
- data processing locations;
- subcontractors and downstream dependencies;
- SLAs, support, and incident notification;
- resilience and exit strategies;
- audit rights and rights to receive evidence.

### 13.2. Contracts and accountability

Contracts must clarify:

- services and scope;
- security, data, and access obligations;
- information security controls;
- incident notification and coordination;
- audit rights and evidence provision;
- subcontractors and change notifications;
- SLAs, support, and recovery;
- data return/deletion;
- liability upon breach;
- transition and termination.

### 13.3. Dependency tracking

The project manager and product owner need visibility into which dependencies lie on the critical path, who provides them, whether alternatives exist, and what conditions turn a dependency into a risk. A single external service may simultaneously impact multiple workstreams or products.

## 14. Managing risk across delivery methodologies

Sequential (waterfall), agile, or hybrid methodologies all require risk governance. Recording mechanisms and review cadences may vary.

### 14.1. Waterfall

In sequential models, risks can be reviewed at phase gates such as requirements, design, build, test, and release. Avoid assuming that approval of one phase remains valid when requirements or architecture change.

### 14.2. Agile

In agile, risks can be integrated into:

- refinement and acceptance criteria;
- sprint planning;
- daily coordination when blockers arise;
- sprint reviews;
- retrospectives;
- backlog and release planning;
- change-driven security/privacy reviews.

Major risks must still be tracked at the program or product level and not disappear inside small sprint tasks.

### 14.3. DevSecOps and continuous delivery

For frequent deployments, use automated checks, policy-as-code, pipeline gates, telemetry, and rollback mechanisms. Changes exceeding thresholds or impacting critical data/architecture still require appropriate evaluation and approval.

### 14.4. Do not equate speed with risk acceptance

Organizations can optimize processes for rapid release while still defining minimum controls, stop conditions, evidence, and accountability. An automated gate is only valuable if its rules are sound, data sources are reliable, and results are monitored.

## 15. Project governance metrics and reporting

Metrics must help decision-makers see risks, trends, and actions. Avoid reporting solely the count of open risks.

| Category | Example metric | Usage |
|---|---|---|
| Exposure | Count of open high/very high risks | Track exposure levels |
| Treatment | On-time action completion rate | Assess treatment progress |
| Residual risk | Count of residual risks exceeding appetite | Escalation and decision-making |
| Security | Vulnerabilities by severity and age | Prioritize remediation |
| Delivery | Count of blockers and delayed dependencies | Assess schedule impact |
| Change | Count of material changes without risk assessment | Enforce change governance |
| Supplier | Percentage of critical suppliers assessed | Track coverage |
| Evidence | Percentage of gates with complete evidence | Evaluate readiness |
| Resilience | Restore/rollback test pass rate | Assess recovery capability |
| Acceptance | Count of expiring/overdue risk acceptances | Review authority and conditions |
| Quality | Count of repeat findings or post-release defects | Measure control effectiveness |

### 15.1. Steering committee dashboard

A periodic report may include:

- status of objectives, budget, schedule, and benefits;
- top risks and changes since the prior period;
- issues and blockers impacting the critical path;
- risks exceeding appetite or requiring decisions;
- overdue actions and owners;
- gate status and missing evidence;
- supplier dependencies;
- critical vulnerabilities/findings;
- recent scope changes and decisions;
- decisions or resources needed from the steering committee.

### 15.2. Early warning indicators

KRIs should tie to triggers and actions. Examples:

- rising count of overdue critical vulnerabilities;
- percentage of access tickets lacking approval exceeding threshold;
- suppliers failing to deliver reports on time;
- rising count of out-of-process production changes;
- failed recovery tests;
- project reliance on a single specialist;
- forecasted costs exceeding tolerance;
- rapidly rising post-release defect rates.

An indicator without an owner, threshold, and action is merely data, not an early warning mechanism.

## 16. Governance evidence and records

Project decisions require evidence for subsequent inspection. Records may include:

- project charter and business case;
- governance charter and authority matrix;
- risk register and issue/dependency logs;
- workshop minutes and risk assessments;
- threat models, privacy assessments, and architecture reviews;
- control requirements and acceptance criteria;
- test reports, vulnerability scans, and remediation results;
- supplier contracts, due diligence, and assurance reports;
- stage gate minutes and go/no-go decisions;
- risk acceptance and exception records;
- decision log and change log;
- operational, monitoring, backup, and restore evidence;
- handover plans and receiving owner confirmations.

### 16.1. Evidence quality

Evidence must be relevant to objectives, clearly sourced, accurate in scope and period, complete, accurate, timely, and traceable. A slide stating "security review completed" does not replace an assessment report, findings list, and remediation evidence.

### 16.2. Version management

Architecture documents, risk registers, decisions, and evidence require version numbers, editors, effective dates, and change histories. When a decision is amended, retain a trace of the prior version and rationale for change.

### 16.3. Record security

Project records may contain sensitive data, vulnerabilities, credentials, or architecture details. Enforce access controls, encryption where appropriate, data minimization, and retention periods per policy.

## 17. Handover from project to product/operations

A project should not be closed merely because development tasks are finished. Confirm that the receiving unit has sufficient capability and information to manage risks post-handover.

### 17.1. Handover contents

- inventory of assets, data, services, and integrations;
- open risk register and new owners;
- controls, configurations, and operational evidence;
- active vulnerabilities, exceptions, and risk acceptances;
- contracts, suppliers, and support contacts;
- runbooks, monitoring, and incident response procedures;
- backup, restore, DR, and BCP plans;
- legal, contractual obligations, and deadlines;
- change, patching, and maintenance plans;
- knowledge transfer, training, and review schedules.

### 17.2. Handover criteria

The recipient must confirm they:

- understand the risks and controls;
- have necessary access and tools;
- possess operational resources;
- have received records and evidence;
- know existing exceptions, conditions, and expiration dates;
- have monitoring and escalation processes;
- agree to assume accountability.

### 17.3. Do not transfer risk merely by changing status

Changing a risk record from "Project" to "Operations" does not automatically create an owner. Require confirmation by the recipient, defined scope of responsibility, and handover records. Risks without a confirmed recipient must be escalated before closing the project.

## 18. Example: online payment platform deployment project

An enterprise deploys a new online payment platform integrating with banks, an identity provider, and cloud services. The product processes customer and transaction data.

### 18.1. Objectives and scope

The objective is to release the platform within approved timelines and budget, support secure transactions, meet applicable obligations, and maintain recovery capabilities. Scope covers web/mobile apps, APIs, identity systems, cloud infrastructure, bank integrations, and support operations.

### 18.2. Key risks

| Risk ID | Risk description | Owner | Key measures |
|---|---|---|---|
| PR-01 | Due to partner API changes near release date, integrations may fail and disrupt transactions | Integration lead | Contract tests, sandbox, version pinning, fallback |
| PR-02 | Due to unreviewed privileged access, unnecessary accounts may access production | IAM owner | PAM, approval, periodic review, session logging |
| PR-03 | Due to transaction data copied to test, sensitive data may be improperly accessed | Data owner | Data masking, synthetic data, access restriction |
| PR-04 | Due to the identity provider being a shared dependency, their outage may disrupt logins and response | Service owner | Dependency mapping, fallback, break-glass access |
| PR-05 | Due to incomplete recovery testing, the service may fail to meet recovery targets | Operations owner | Restore tests, DR exercises, recovery evidence |

### 18.3. Decision gate

Before go-live, the steering committee requires:

- confirmation of integration and security testing;
- resolution of critical vulnerabilities;
- review of privileged access and supplier accounts;
- verification that test data is appropriately handled;
- completion of restore testing;
- confirmation of incident response and support contacts;
- approval of remaining residual risks with proper authority.

If restore testing is incomplete, the release decision must evaluate materiality, obligations, interim measures, and acceptance authority. Do not mark "passed" simply because a release date was committed.

### 18.4. Post-release

The product owner takes over the risk register, tracking metrics, incidents, and suppliers. Open risks transfer to the service owner with remediation deadlines, triggers, and evidence. The project closes only after handover is confirmed.

## 19. Example: cloud migration project

An organization migrates business systems from an on-premises data center to the cloud. The project carries risks around data residency, tenant configuration, administrative access, supplier dependency, downtime, and rollback capability.

Governance steps:

1. inventory systems, data, owners, and criticality;
2. identify obligations by legal entity, customer, contract, and location;
3. map dependencies and shared responsibilities;
4. assess architecture, segmentation, identity, and encryption;
5. perform due diligence on suppliers and subcontractors;
6. build migration, backup, and rollback plans;
7. test performance, security, and recovery;
8. define cutover criteria and stop conditions;
9. approve residual risks and monitoring plans;
10. hand over to operations and verify legacy data deletion when conditions are met.

A cutover decision must evaluate data, services, security, and recovery capability together. Successful data replication alone does not prove the application operates securely or can roll back.

## 20. Governing multi-workstream projects and programs

A program may comprise multiple interdependent projects. Risks at a workstream level can propagate to schedule, cost, or controls across the entire program.

### 20.1. Risk hierarchy

- **Workstream risk:** affects a specific work group or component.
- **Project risk:** affects overall project objectives.
- **Program risk:** affects outcomes across multiple linked projects.
- **Portfolio risk:** affects investment portfolios, capabilities, or strategic goals.
- **Product/service risk:** persists within operations and the product lifecycle.

### 20.2. Aggregating without double counting

If multiple workstreams rely on a single supplier, represent one common cause and its consequences across each branch. Avoid treating every dependency record as independent events if they stem from one scenario.

### 20.3. Dependency management

The dependency register can record:

- providing and receiving parties;
- deliverable required;
- needed-by date;
- acceptance criteria;
- owners on both sides;
- risk if delayed or unmet;
- fallback options;
- status and evidence.

## 21. Managing incidents and emerging risks during project execution

When an incident occurs, the project must coordinate with the organization's incident response process. The project manager does not replace the incident commander or response team in making technical containment decisions.

### 21.1. Principles

- prioritize protecting people, data, and services;
- activate approved response processes and contacts;
- preserve evidence and record timelines;
- assess impact on objectives, schedule, and release;
- determine notification obligations;
- update the risk register and decision log;
- re-evaluate gates and go-live conditions;
- document lessons learned and preventive actions.

### 21.2. Post-incident

After stabilization, analyze root cause, impact, control effectiveness, and recurrence risk. If the incident alters assumptions or risk levels, update plans, architecture, backlog, and acceptance criteria.

## 22. Common pitfalls

- **Creating the risk register only at kickoff:** risks are not updated as changes occur. Review at every gate, sprint, and trigger.
- **Project manager owning all risks:** lacks specialist accountability from business, security, and operations. Assign true risk owners.
- **Security review at the end of the project:** late architectural findings incur high remediation costs. Integrate security/privacy from design.
- **Measuring only schedule and budget:** overlooks data, supplier, and recovery risks. Maintain a balanced dashboard.
- **Lacking gate criteria:** go-live decisions driven by schedule pressure. Establish criteria and evidence upfront.
- **Confusing issues with risks:** materialized problems hidden inside risk lists. Separate the issue log.
- **Vague risk descriptions:** omitting cause, event, and consequence. Use the structured risk statement format.
- **Unsubstantiated scoring:** using matrices without defined scales. Establish criteria and data sources.
- **Treating plans as controls:** residual risk rated lower before actions complete. Verify effectiveness.
- **Improper risk acceptance authority:** projects self-approving beyond appetite. Enforce authority matrices and escalation.
- **Ignoring subcontractors:** assessing only direct suppliers. Map the broader supply chain.
- **Overlooking concentration risk:** multiple services relying on one platform. Assess common causes and alternatives.
- **Neglecting change management:** architecture or data changes without updating risk assessments. Enforce change impact reviews.
- **Closing projects without handover:** open risks left without a recipient. Require confirmed transition.
- **Double counting risks:** multiple workstreams logging the same root cause as separate events. Link scenarios and dependencies.
- **Using finding counts as KPIs:** incentivizes logging defects instead of reducing risk. Measure remediation effectiveness and exposure.

## 23. Project risk governance checklist

Before initiation:

- objectives, benefits, scope, and assumptions are clear;
- sponsor, steering committee, project manager, and product owner are assigned;
- risk criteria, appetite, tolerance, and escalation are defined;
- legal, contractual, and data obligations are screened;
- critical suppliers and dependencies are identified.

During design and implementation:

- risk register has owners and is kept current;
- threat models, privacy reviews, and architecture are evaluated;
- controls are integrated into the backlog and delivery pipeline;
- material changes undergo impact assessments;
- testing and remediation evidence is retained;
- risks exceeding thresholds are escalated.

Before go-live:

- gate criteria are met with evidence;
- critical findings are addressed;
- access permissions, logging, and monitoring are ready;
- backup, restore, rollback, and response are tested;
- obligations and suppliers are confirmed;
- residual risks are approved with proper authority;
- operations confirms readiness to accept handover.

At project closure:

- open risk register and exceptions are handed over;
- operational owner confirms acceptance;
- assets, data, contracts, and records are updated;
- monitoring, maintenance, and review plans are scheduled;
- lessons learned are documented.

## 24. Project risk report template

~~~text
Project/Product:
Reporting period:
Sponsor:
Project manager:
Product owner:
Overall status:
Top risks:
Risk ID:
Risk statement:
Risk owner:
Inherent rating:
Current/residual rating:
Appetite/tolerance status:
Existing controls:
Treatment/action:
Action owner:
Due date:
KRI/trigger:
Evidence/reference:
Decision required:
Approver:
Dependencies/issues:
Stage-gate readiness:
Open exceptions/acceptances:
Next review date:
~~~

This template must be adapted to the organization's governance methodology and reporting requirements. Reports should focus on decisions required and changes since the prior period, rather than copying the entire risk register.

## 25. Project risk governance quality check questions

1. Are project risks and product risks clearly distinguished?
2. Are the roles of sponsor, project manager, product owner, risk owner, and control owner clear?
3. Are assessment criteria and risk appetite translated into decision thresholds?
4. Are risks identified from business case through operations?
5. Do risk statements specify cause, event, and consequence?
6. Are inherent, current, residual, and target risks differentiated?
7. Do actions have owners, deadlines, evidence, and triggers?
8. Do stage gates have clear go/no-go criteria and authority?
9. Are security, privacy, compliance, and third-party risks integrated into the delivery lifecycle?
10. Do material changes undergo impact assessment before approval?
11. Do risk acceptances have proper authority, duration, and conditions?
12. Are dependencies and concentration risks evaluated?
13. Do metrics have owners, thresholds, and actions when breached?
14. Are evidence and decisions traceable?
15. Do open risks have receiving owners after handover?

If a material question lacks an answer or evidence, record the gap, assignee, and completion deadline before drawing conclusions about readiness.

## Conclusion

Project risk governance embeds risk management into decisions across the project and product lifecycle. An effective model clarifies roles and authorities, translates risk appetite into criteria, identifies and evaluates risks using evidence, ties actions to owners, enforces stage gates, and tracks changes. Information security, privacy, compliance, suppliers, and resilience must be integrated from ideation through operations. When a project concludes, remaining risks must be handed over with confirmation to the product or service owner so governance continues throughout the lifecycle.
