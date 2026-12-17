# Threat modeling gate

In the Secure Software Development Life Cycle (Secure SDLC), project teams need to identify security risks during ideation and design rather than waiting until testing or operations to discover weaknesses. Threat modeling is a structured analysis activity to understand a system, identify assets needing protection, recognize threats and attack paths, assess risks, and determine appropriate requirements or treatment measures.

A threat modeling gate is a control checkpoint in the development process where a project must deliver threat modeling outputs of sufficient quality before advancing to the next major phase, such as design approval, implementation kickoff, release, or deploying high-impact changes to production. The gate verifies that significant risks have been identified, have owners, have treatment plans, and have explicit decisions regarding residual risk.

A gate is not merely a meeting or a sign-off form. It is a governance mechanism with criteria, evidence, decision-making authority, exception processes, and re-opening conditions when designs change. This lesson covers how to establish and operate a threat modeling gate in the Secure SDLC, from scoping, system modeling, threat analysis, and risk assessment to approval and action tracking.

## 1. Threat modeling and the threat modeling gate

**Threat modeling** is the process of examining a system from the perspectives of assets, threat actors, attack surfaces, trust boundaries, weaknesses, and potential consequences. Outputs typically include data flow diagrams, threat lists, attack scenarios, security requirements, mitigations, and residual risks.

A **threat modeling gate** is a decision gate in the SDLC. The gate verifies that threat modeling has been performed at a depth commensurate with the change's risk and that the results have been addressed per policy. An authorized authority reviews the evidence and decides whether to allow phase progression, require additions, set conditions, or deny progression.

The two concepts are related but serve different purposes:

| Activity | Primary question | Typical output |
|---|---|---|
| Threat modeling | How might the system be attacked or misused? | System model, threats, scenarios, requirements, and treatments |
| Security review | Does the design or implementation meet security requirements? | Comments, findings, recommendations, and disposition decisions |
| Security testing | Does the system have weaknesses verifiable by testing? | SAST, DAST, SCA, penetration test, and configuration test results |
| Threat modeling gate | Are the required evidence and decisions sufficient to advance phases? | Pass, conditional pass, rework, or exception decision |

Threat modeling does not replace security testing. A model may predict that an API is vulnerable to abuse due to missing access checks, yet testing is still needed to verify how the API actually handles requests. Conversely, a code scanner may flag an outdated library without understanding the business impact of the access path that library supports.

Gates should be applied according to risk level. A static UI change handling neither data nor authentication may need only brief screening. A service processing personal data, integrating payments, using administrative privileges, or exposing APIs to the Internet requires deeper analysis. The goal is depth proportionate to system impact and complexity.

## 2. Governance objectives of the gate

A threat modeling gate helps the organization:

- **Embed security into design decisions:** Identify issues before architecture and technical contracts become hard to change.
- **Clarify risks and accountability:** Specify assets, scenarios, risk owners, remediation teams, and risk-accepting authorities.
- **Turn threats into requirements:** Every material scenario must lead to a security requirement, control, remediation action, or justified decision.
- **Establish consistent stage-transition criteria:** Projects are evaluated against published criteria adaptable by risk classification.
- **Reduce late-stage rework costs:** Issues involving trust boundaries, authentication, authorization, storage, or data sharing are much harder to fix after release.
- **Produce audit evidence:** The organization can trace from architecture and threat scenarios to decisions, actions, tests, and approvers.
- **Maintain risk awareness across the lifecycle:** Threat models can be updated when features, integrations, data, suppliers, or deployment environments change.

The gate also links Secure SDLC with enterprise risk governance. Technical risks can be logged in backlogs or vulnerability management tools; risks affecting objectives, obligations, or risk appetite must be linked to the risk register and routed to the appropriate management level.

## 3. Position of threat modeling in the Secure SDLC

Threat modeling should start once the team has enough information about objectives, data, users, and planned architecture. Analysis continues as the design evolves and is revisited upon significant implementation or operational changes.

| SDLC phase | Threat modeling activity | Evidence or decision |
|---|---|---|
| Ideation and requirements | Screen data, criticality, users, integrations, and impact | Decision on whether full threat modeling is required; initial scope |
| Architecture and design | Diagram data flows, trust boundaries, assets, threats, and security requirements | Threat model; security requirements; design approval gate |
| Implementation planning | Convert measures into tasks, assignees, and acceptance criteria | Security backlog; risk treatment plan |
| Development | Update when new components, endpoints, permissions, or data flows are added | Threat model version; change links |
| Testing | Verify measures and material scenarios | Test results; remediation evidence |
| Release | Review residual risks, exceptions, and release conditions | Release gate decision |
| Operations | Update following incidents, vulnerabilities, architectural changes, or new threats | Threat model re-review; improvement actions |
| Decommissioning | Review data, credentials, integrations, and assets to revoke | Deletion plan, access revocation, and connection closure |

A design gate typically checks analysis quality and completeness of security requirements. A release gate focuses on evidence that measures were implemented and tested, and open issues were resolved or accepted under proper authority. Do not rely on a single design approval to assume risks remain controlled across many subsequent changes.

## 4. When is threat modeling needed?

Organizations should define clear triggers. The following changes typically require assessment:

- New systems, services, or products.
- New APIs or changes to authentication, authorization, session management, and integrations.
- Processing personal data, sensitive data, financial data, or data with high protection needs.
- Changes to architecture, network boundaries, deployment models, or platform providers.
- Adding third parties, SDKs, libraries, analytics services, or data-sharing channels.
- Adopting new technologies such as AI, language processing, IoT devices, or new cloud services.
- Changes to privileged access, governance mechanisms, key management, or secrets.
- Expanding user audiences, transaction volume, or Internet exposure.
- Changes that could impact availability, integrity, or recovery of critical services.
- Incidents, vulnerabilities, or audit findings showing assumptions in a prior threat model no longer hold.

Not every commit needs a new threat modeling session. Organizations can use change triage to determine review depth:

| Change level | Example | Suggested handling |
|---|---|---|
| Low | Static content edits, no change to data flows, permissions, or runtime components | Record screening; full analysis unnecessary if criteria permit |
| Medium | Adding internal endpoints, schema changes, or limited integrations | Update relevant threat model sections and conduct targeted review |
| High | Exposing public APIs, handling sensitive data, altering authentication or trust boundaries | Full threat modeling and a gate with an appropriate independent reviewer |
| Very high | Changing critical service platforms, broad admin permissions, or large-scale data flows | Deep analysis, specialist consultation, independent verification, and authorized approval |

Classification must be based on impact and context. A small code change can still carry high risk if it alters data access permissions or authentication mechanisms.

## 5. Inputs to prepare

Threat modeling quality depends on input quality. Prior to an analysis session or gate, the project team should prepare:

1. **Objectives and scope:** Service name, business purpose, user groups, in-scope functions, and out-of-scope items.
2. **Current or planned architecture:** Application components, services, databases, infrastructure, platforms, and deployment environments.
3. **Data flows:** Sources, destinations, protocols, data types, storage locations, processing locations, and recipients.
4. **Assets to protect:** Data, credentials, keys, transactions, configurations, services, and critical functions.
5. **Actors and permissions:** Users, administrators, machine services, suppliers, partners, and permission levels of each group.
6. **Trust boundaries:** Network zones, tenants, organizations, environments, accounts, or components where trust levels change.
7. **Existing controls:** Authentication, authorization, encryption, logging, input validation, rate limiting, backups, and monitoring.
8. **Requirements and constraints:** Legal/contractual obligations, standards, policies, availability targets, and privacy requirements.
9. **Dependencies:** External APIs, libraries, cloud services, subprocessors, deployment pipelines, and legacy systems.
10. **Changes since previous version:** New components, flows, permissions, data, or assumptions.

If architecture details are incomplete, the team may begin with a preliminary model while documenting assumptions and unverified areas. The gate may request supplements if missing information materially alters conclusions.

## 6. Building the system model

A system model helps the team see what requires protection and how actors can interact with the system. Even a simple diagram is valuable if it accurately shows components, data flows, and trust boundaries.

### 6.1. Identifying assets and protection goals

Assets may include:

- Customer, employee, transactional, or business data.
- Credentials, tokens, encryption keys, service secrets.
- Payment, ordering, approval, or core business functions.
- Configurations, source code, build pipelines, and release artifacts.
- Logs, audit evidence, and monitoring data.
- Service availability and recovery capability.

For each asset, define the properties requiring protection: confidentiality, integrity, availability, authenticity, traceability, or non-repudiation where appropriate. Not all assets carry the same priority.

### 6.2. Drawing data flows

A Data Flow Diagram (DFD) typically shows:

- **External entity:** External users, systems, or organizations.
- **Process:** Components that process or transform data.
- **Data store:** Databases, file stores, caches, queues, or storage locations.
- **Data flow:** Data moving between entities, processes, and data stores.
- **Trust boundary:** Boundaries where permissions, trust levels, or administrative domains change.

Each flow should indicate data type, protocol, direction, authentication mechanism, encryption, and responsible party. If a diagram only shows system boxes without describing flows, teams can miss sensitive data passing through logs, queues, analytics tools, or auxiliary services.

### 6.3. Identifying trust boundaries

A trust boundary is a point where data or commands cross between zones with different control levels. Examples:

- Internet into an application zone.
- End user to an API.
- Application service accessing a database.
- One customer tenant to another tenant.
- Development, testing, and production environments.
- Internal system connecting to a supplier.
- Build pipeline receiving external code or artifacts.

At each boundary, ask: who can send data across the boundary; how is data validated and checked; where are permissions enforced; how are credentials protected; and are activities logged and monitored?

### 6.4. Example simple DFD

~~~mermaid
flowchart LR
    U["Customer"] -->|"HTTPS: order request"| W["Web / API"]
    W -->|"Processing command"| O["Order Service"]
    O -->|"Order data"| D[("Order Database")]
    O -->|"Payment request"| P["Payment Provider"]
    O -->|"Notification"| N["Notification Service"]
    A["Administrator"] -->|"Admin channel"| I["Identity Provider"]
    I -->|"Token / claims"| W
    W -.-> T1["Internet boundary"]
    O -.-> T2["Internal service boundary"]
    P -.-> T3["Third-party boundary"]
~~~

This diagram is a conceptual sketch. When used in a project, clearly depict boundaries using consistent zones or notation, and describe actual data, protocols, authentication, and auxiliary flows. An accurate diagram must be confirmed by the architecture owner and operations team.

## 7. Threat identification methods

No single method fits every system. Organizations may choose one primary method and combine other techniques.

### 7.1. STRIDE

STRIDE categorizes threats into six groups:

| Category | Meaning | Guiding question |
|---|---|---|
| Spoofing | Impersonating an identity | Can an actor impersonate another user, service, or system? |
| Tampering | Unauthorized modification | Can data, configurations, messages, or artifacts be altered? |
| Repudiation | Denying an action | Can an action be denied due to missing evidence or logs? |
| Information Disclosure | Exposing information | Can data be read, extracted, or shared without authorization? |
| Denial of Service | Disrupting service | Which components can be overloaded or rendered unavailable? |
| Elevation of Privilege | Gaining higher permissions | Can an actor bypass authorization or escalate privileges? |

STRIDE is often applied per component or data flow. For each component, ask relevant questions rather than mechanically forcing all six categories. For instance, for a customer data store, Information Disclosure and Tampering may be central; for authentication mechanisms, Spoofing and Elevation of Privilege may matter more.

### 7.2. Attack trees

Attack trees depict an actor's goal and the steps or conditions leading to it. The root node is the attack goal, and branches show paths to achieve it via AND/OR relationships.

For example, the goal "unauthorized access to customer data" could be achieved by compromising a staff account, exploiting an API missing permission checks, or directly accessing the data store due to misconfiguration. Each branch helps the team identify preventive, detective, and mitigating controls.

### 7.3. Misuse cases and abuse cases

A misuse case describes how a valid feature can be used improperly; an abuse case focuses on intentional harmful behavior. For example, a "download report" feature can be abused to download out-of-scope data or generate heavy load that degrades the service.

This technique helps business and design teams understand deviant behavior even if they are unfamiliar with security jargon.

### 7.4. Asset, actor, and attack-surface analysis

Teams can start from critical assets, list reachable actors, the permissions they hold, and the attack surface. This approach is helpful when systems have many components or when protecting high-impact assets must be prioritized.

### 7.5. Combining methods

A practical analysis session might:

1. Draw the DFD and trust boundaries.
2. Apply STRIDE to review each component and flow.
3. Use attack trees for high-impact goals.
4. Use misuse cases to discuss with business owners.
5. Cross-check against incident history, security requirements, and known weaknesses.

What matters is that outputs trace back to specific systems, flows, assumptions, and concrete treatment requirements.

## 8. Writing actionable threat scenarios

A threat should be described clearly enough for the team to understand what could happen and why. You can use the structure:

> Due to [cause or condition], [actor] can [perform action or exploit weakness] on [asset/component], leading to [consequence to objective].

Example:

"Because the order lookup API only checks that the user is logged in without verifying ownership of each order, a customer can alter the order ID in the request to view another person's order details, resulting in exposure of personal and transaction data."

A useful scenario should:

- State the involved component, flow, or boundary.
- Indicate the actor or trigger condition.
- Describe the weakness or violated assumption.
- State the consequence to confidentiality, integrity, availability, or business objectives.
- Be linkable to a requirement, control, test, or treatment action.

Avoid overly broad statements like "the system could be hacked" or "risk of data leakage." These do not indicate where controls are needed or how to verify them.

## 9. Assessing and prioritizing risk

Threat modeling often produces many scenarios. The gate needs to distinguish which scenarios must be addressed immediately, which can be tracked, and which require escalation.

### 9.1. Considering likelihood and impact

Likelihood can be assessed based on exposure, difficulty of exploitation, prevalence of attack techniques, prerequisites, required privileges, and effectiveness of current controls. Impact may include:

- Disclosure, loss, or alteration of data.
- Account or administrative takeover.
- Service disruption and customer impact.
- Financial loss, response costs, and compensation.
- Legal or contractual violations.
- Reputational and trust impact.
- Impacts on human safety or essential services where relevant.

Do not treat a CVSS score as the entire risk level. CVSS describes technical vulnerability severity under one model; scenario risk also depends on environmental exploitability, assets, data, controls, and business consequences.

### 9.2. Inherent risk and residual risk

- **Inherent risk:** Risk level before accounting for control effectiveness.
- **Current risk:** Exposure considering controls currently operating with evidence.
- **Residual risk:** Remaining risk after treatment measures.
- **Target risk:** Expected risk level after completing selected actions.

Target risk is a projection, not proof that controls are working. Update residual risk only after appropriate verification of design, implementation, and operational effectiveness.

### 9.3. Using consistent prioritization criteria

Organizations may use a likelihood–impact matrix, scoring scales, or quantitative methods. Whichever method is used, publish definitions, thresholds, assessment timeframes, and decision authorities.

For example, a scenario may receive high priority if it:

- Impacts sensitive data or critical assets.
- Is exploitable from the Internet or a low-privilege account.
- Is not prevented or promptly detected by current controls.
- Could propagate across multiple tenants or systems.
- Violates obligations or exceeds approved risk appetite.

Gates should not rely solely on aggregate scores. A risk with legal consequences or human safety impact may require escalation even if probability is rated low.

## 10. Converting threats into requirements and treatment measures

Every significant scenario should be linked to one or more measures. They can be grouped into:

- **Preventive:** Stop events from occurring, such as resource ownership checks, MFA, encryption, and input validation.
- **Detective:** Recognize behaviors or anomalies, such as logging, anomalous access alerts, and abuse detection.
- **Response and recovery:** Reduce consequences, such as token revocation, component isolation, data recovery, and incident response procedures.
- **Governance:** Define responsibilities, approvals, reviews, exception management, and evidence.

Security requirements must have verifiable criteria. Examples:

| Scenario | Security requirement | Verification method |
|---|---|---|
| User views another person's orders | API must verify access rights per order object on the server side | Horizontal access testing using different accounts and order IDs |
| Stolen token is reused | Tokens must have expiration, scoped permissions, and revocation mechanisms | Expiration, revocation, and scope-limit testing |
| Sensitive data read in transit | Communication channels must use approved encryption configurations | TLS configuration checks and live connection testing |
| API abuse exhausts resources | Apply rate limits, quotas, or appropriate load controls | Load testing and alert verification |
| Unable to investigate admin actions | Log admin events with identity, timestamp, action, and target | Inspect logs, log access rights, and queryability |

Requirements must have owners and be placed in the team's work tracking system. Do not leave recommendations sitting only in meeting minutes without tracking IDs, deadlines, and completion criteria.

## 11. Threat modeling gate criteria

An effective gate clearly defines pass conditions. Organizations can group criteria into the following areas:

### 11.1. Scope and system model

- Analysis scope and critical components are defined.
- Assets, data groups, and protection objectives are recorded.
- DFD depicts key components, data flows, and trust boundaries.
- Important integrations, third parties, environments, and entry points are examined.
- Assumptions and unverified areas are documented with accountable owners.

### 11.2. Threat analysis

- Analysis method fits system complexity and risk level.
- Material scenarios specify clear causes, actors, attack paths, and consequences.
- Risks to data, identity, permissions, configuration, availability, and supply chain are considered where relevant.
- High-impact scenarios are prioritized and analyzed in sufficient depth.

### 11.3. Treatment and verification

- Material scenarios link to requirements or treatment measures.
- Each action has an owner, deadline, and completion criteria.
- Critical requirements have testing or verification methods.
- Residual risk is assessed and checked against appetite, thresholds, and authority.
- Exceptions have rationale, expiration, compensating controls, and appropriate approvers.

### 11.4. Records and accountability

- Threat model includes version, date, scope, and participants.
- Risk owners, control implementers, and approvers are identified.
- Evidence traces to requirements, backlog, tests, and decisions.
- Re-review triggers upon changes are defined.

### 11.5. Gate outcomes

| Status | Meaning | Next conditions |
|---|---|---|
| Pass | Mandatory criteria met; residual risk within permitted limits | Proceed to next phase |
| Conditional pass | Actions remain that can finish post-gate with clear controls, deadlines, and owners | Proceed only within approved conditional scope |
| Rework | Missing critical information or measures; conclusions lack basis | Supplement, analyze, or revise design, then re-evaluate |
| Exception | Risk acceptance decision exists under proper authority and expiration | Monitor conditions, compensating controls, and expiration date |
| Reject / Hold | Risk or evidence fails stage-transition criteria | Halt progression until a new decision is made |

Conditional pass should not become a way to bypass severe risks. Conditions must be specific, suitably short-term, avoid unacceptable exposure, and include release-blocking mechanisms if incomplete.

## 12. Gate operating process

A practical process may include:

1. **Change registration:** Project owner describes the system, change, purpose, data, and target gate date.
2. **Risk screening:** Determine risk level and required threat modeling depth.
3. **Model preparation:** Engineering prepares architecture, DFD, trust boundaries, and asset list.
4. **Analysis session:** Stakeholders jointly identify actors, threats, scenarios, and assumptions.
5. **Risk assessment:** Estimate likelihood, impact, risk rating, and priority.
6. **Treatment definition:** Translate scenarios into requirements, controls, actions, assignees, and deadlines.
7. **Appropriate independent review:** Security specialist or designated reviewer checks completeness and consistency.
8. **Gate submission:** Compile threat model, requirements, action status, residual risk, and exceptions.
9. **Decision:** Authorized authority records pass, conditional pass, rework, exception, or hold.
10. **Tracking and updating:** Close actions, verify effectiveness, and update the threat model when changes occur.

~~~mermaid
flowchart TD
    A["Register system / change"] --> B["Screen risk level"]
    B --> C["Create DFD and trust boundaries"]
    C --> D["Identify threats"]
    D --> E["Assess and prioritize risks"]
    E --> F["Requirements / measures / owners"]
    F --> G["Submit gate evidence"]
    G --> H{"Meets criteria?"}
    H -->|Yes| I["Pass / Conditional pass"]
    H -->|Missing info| J["Rework"]
    H -->|Risk exceeds threshold| K["Hold / escalate"]
    J --> C
    K --> L["Treat or request authorized exception"]
    L --> G
    I --> M["Track actions and changes"]
~~~

The process should define response SLAs, submission channels, emergency handling, and delegates when approvers are unavailable. These provisions keep the gate workable within real development cadences.

## 13. Roles and responsibilities

Threat modeling is cross-functional. No single team holds complete knowledge of business, architecture, data, operations, and risk.

| Role | Responsibilities |
|---|---|
| Product owner / business owner | Explains objectives, data, customer impact, and priorities |
| Architect / technical lead | Provides architecture, DFD, trust boundaries, and design decisions |
| Development team | Analyzes flows, identifies weaknesses, implements requirements, and updates the threat model |
| AppSec / application security specialist | Guides methodology, challenges scenarios, checks quality, and advises on controls |
| Risk owner | Owns business risk, tracks treatment, and escalates to authorized levels |
| Control owner | Designs, implements, operates, and supplies control evidence |
| QA / security testing | Verifies requirements and controls through appropriate testing |
| Operations / SRE | Confirms monitoring, logs, recovery, operational access, and production conditions |
| Privacy / legal | Reviews personal data, purpose, obligations, and legal requirements |
| Gate approver | Decides stage progression based on authority and criteria |

The gate approver need not be the threat model author. Separating authoring, reviewing, and approving roles improves defect detection. In small projects, one person may hold multiple roles, provided conflict-of-interest handling and alternative review mechanisms are documented.

## 14. Integrating the gate into Agile and CI/CD

In Agile environments, threat modeling can be executed per architectural slice or feature group. Teams need not wait until the entire system is complete to begin analysis.

Integration approaches:

- Bring questions on data, identity, permissions, integrations, and trust boundaries into backlog refinement.
- Add security acceptance criteria to user stories affecting assets or permissions.
- Require threat model updates when adding endpoints, data types, or suppliers.
- Link threat scenarios to backlog items and test requirements.
- Use pipelines to verify automated evidence such as SAST, SCA, secret scanning, IaC scanning, and deployment configurations.
- Place manual gates or specialist approvals on high-risk changes.
- Track open actions across sprints so they are not lost during team handoffs.

CI/CD can automatically check technical conditions, but cannot autonomously decide all business risks. For example, a pipeline can confirm no secrets are detected in a repository, yet cannot verify whether a data processing purpose is valid or whether a risk acceptance was properly authorized.

For small changes, a short screening template can confirm no changes to data, permissions, boundaries, or dependencies. If material changes occur, the system should require a threat model update before passing the gate.

## 15. Managing exceptions and residual risk

Not every risk can be eliminated before release. However, accepting risk must be controlled:

- Clearly describe the risk scenario and scope.
- State why it remains unresolved and which options were evaluated.
- Assess residual risk and impact if the event occurs.
- Record compensating controls, exposure limits, and added monitoring.
- Designate an accountable owner and authorized approver.
- Define exception expiration, review date, and invalidation conditions.
- Specify conditions requiring release halt or rollback.

Project teams must not self-accept risks beyond their authority. If risk exceeds appetite or involves mandatory obligations, escalate or require design changes. Exceptions must not last indefinitely; if conditions shift or compensating controls fail, re-evaluate immediately.

## 16. Evidence and records to retain

Gate records must enable others to understand what was analyzed, who participated, what the decision was based on, and which actions remain open.

A record package may include:

- System ID, project, version, and threat modeling scope.
- Business description, assets, data groups, and protection goals.
- Architecture diagrams, DFDs, trust boundaries, and assumptions.
- Analysis methodology, actor list, and threat scenarios.
- Likelihood, impact, priority, and inherent risk assessments.
- Security requirements, treatments, backlog links, and assignees.
- Review, testing, verification results, and implementation evidence.
- Residual risks, exceptions, approvers, and expiration dates.
- Gate decision, date, decision-maker, and progression conditions.
- Update history and reasons for threat model changes.

Records should be stored in a managed system with access control and change history. Diagrams may contain sensitive architectural details, so restrict access, protect sharing, and follow organizational retention schedules.

## 17. Practical example: order lookup API

An enterprise develops an API for customers to check order status. The API accepts an order ID from the app, authenticates users via an identity provider, reads data from the order service, and returns status, truncated delivery address, and transaction details. The service also calls a notification provider to send order updates.

### 17.1. System description and assets

Key assets include:

- Customer identifiers and account information.
- Order IDs, status, addresses, and transaction details.
- Access tokens and service credentials.
- Order service, order database, and notification service.

Trust boundaries include Internet/API, app to internal services, internal services to database, and connections to the notification provider.

### 17.2. Threat scenarios

| ID | Scenario | Impact | Illustrative priority |
|---|---|---|---|
| TM-01 | Users alter order IDs to read others' orders because the API lacks ownership checks | Exposure of personal and transaction data | High |
| TM-02 | Stolen tokens are reused due to long lifetimes and lacking revocation mechanisms | Account access takeover | High |
| TM-03 | High-rate API requests exhaust resources | Disruption of order lookup | Medium to high |
| TM-04 | Notification provider service secret is exposed | Sending spoofed notifications or out-of-scope access | High |
| TM-05 | Logs record full addresses and transaction details | Sensitive data exposure via logging systems | Medium to high |

Priority levels in the table are illustrative. Real projects must evaluate based on data, deployment context, existing controls, and approved risk criteria.

### 17.3. Requirements and treatments

| Scenario | Measure | Verification evidence |
|---|---|---|
| TM-01 | Verify order ownership server-side; do not trust client-supplied object IDs | Horizontal access tests across multiple accounts and order IDs |
| TM-02 | Time-bound tokens, least-privilege scopes, revocation, and anomalous use detection | Expiration/revocation tests; config and log reviews |
| TM-03 | Rate limits, quotas, timeouts, and load monitoring | Load tests; alert threshold and response verification |
| TM-04 | Manage secrets in a vault, rotate regularly, and restrict provider permissions | Configuration evidence, access permissions, and secret scan results |
| TM-05 | Strip or mask unnecessary data in logs; restrict log access | Log sample inspection, retention policy, and access controls |

### 17.4. Gate decision

Suppose before release, the team implemented ownership checks, rate limiting, and log masking. Testing confirms critical requirements operate; the provider secret is stored in a vault with restricted permissions. However, a scheduled secret rotation action remains open.

The approver must assess remaining exposure, deadline, monitoring, and authority. If policy allows conditional pass, the decision must record the owner, due date, monitoring conditions, and consequences if overdue. If residual risk exceeds limits or conditions are unsafe, the gate must hold release for remediation or escalation.

This example shows the gate checks both threat model content and how the organization handles results. A thorough threat list is insufficient without requirements, owners, evidence, and decisions.

## 18. Metrics for tracking the gate

Metrics help detect bottlenecks and governance quality:

| Metric | Meaning |
|---|---|
| Percentage of in-scope changes screened | Measures trigger coverage |
| Percentage of threat models completed before gate | Measures process compliance |
| Percentage of high-risk scenarios with actions and owners | Measures ability to turn analysis into treatment |
| Number of overdue actions | Detects backlog and prolonged exposure |
| Average time from submission to gate decision | Evaluates operational responsiveness and bottlenecks |
| Percentage of conditional passes closed on time | Tracks quality of release conditions |
| Number of expired unreviewed exceptions | Detects risk accepted past due dates |
| Percentage of major changes triggering re-review | Measures threat model maintenance |
| Number of incidents tied to known scenarios | Evaluates predictive power and treatment effectiveness |

Do not game metrics by reducing threat model counts or downgrading classifications. Examine scenario quality, coverage, post-release issue rates, and control effectiveness together.

## 19. Common mistakes

- **Doing threat modeling only before release:** Architectural fixes have already become costly.
- **Treating the gate as a rubber-stamp formality:** Lacking criteria, evidence, or clear authority.
- **Drawing diagrams without trust boundaries:** Missing where data crosses different trust zones.
- **Listing overly generic threats:** Impossible to convert into concrete requirements and tests.
- **Using only one tool or method:** Missing scenarios outside that method's coverage.
- **Relying solely on CVSS:** Ignoring context, assets, exploitability, and business impact.
- **Leaving actions unassigned:** Recommendations go unimplemented or forgotten in the backlog.
- **Accepting risk outside authority:** Decisions misaligned with risk appetite and delegated limits.
- **Failing to update when architecture changes:** Threat models rapidly become stale.
- **Treating conditional pass as unconditional pass:** Open actions go untracked and risks linger.
- **Failing to verify controls with evidence:** Assuming control design equals control operation.
- **Failing to protect threat model records:** Diagrams and architectural details shared beyond need-to-know.

## 20. Self-check

Before submitting a threat modeling gate, ask yourself:

1. Are scope, objectives, assets, and data groups defined?
2. Does the DFD depict key components, data flows, and trust boundaries?
3. Have users, administrators, machine services, and third parties been considered?
4. Do scenarios state clear causes, actors, attack paths, and consequences?
5. Does the analysis method fit system complexity and risk level?
6. Are critical risks prioritized and linked to security requirements?
7. Do actions have owners, deadlines, and verification methods?
8. Have residual risks and exceptions been routed to the right authority?
9. Does the gate have traceable decisions, conditions, and evidence?
10. Are triggers defined to update the threat model when the system changes?

**Applied exercise:** A team adds a report-sharing feature for enterprise customers. Users can create share links so colleagues can view reports; links can be sent via email and accessed from the Internet. Identify assets, components, and trust boundaries; draw a simple DFD; apply STRIDE to identify at least five scenarios; write scenarios using the cause–actor–action–consequence structure; propose security requirements and verification methods. Finally, define pass/conditional pass/rework criteria for the gate and specify who holds authority to accept residual risk.

A threat modeling gate works when it converts system and threat understanding into requirements, actions, evidence, and accountable decisions. When integrated across the Secure SDLC, the gate helps engineering detect risks early, helps leadership understand residual risk, and enables the organization to trace why a change was allowed to advance to the next stage.
