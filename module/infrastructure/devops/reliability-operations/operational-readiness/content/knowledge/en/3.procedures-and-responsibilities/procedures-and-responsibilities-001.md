# Assigning Responsibilities Across Development, Operations, Platform, Security, and Product

A service can have solid source code, sufficient infrastructure capacity, and numerous dashboards yet still not be production-ready if nobody knows what decisions they must make when a risk or incident occurs. The development team assumes operations will monitor it; operations thinks the platform team is responsible for alerting; the platform team waits for development to define thresholds; and the product team only knows the release date has been locked in. When responsibilities are unclear, gaps usually surface only when the service runs into trouble.

In the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, assigning responsibilities is part of operational readiness capability. Service ownership, SLI/SLOs, system capacity, alerting, runbooks, and incident response all require an accountable owner, implementers, and concrete coordination mechanisms. The goal is to enable teams to bring a service to production, accept operational handover, and improve reliability without leaving critical decisions unattended.

## 1. Why Clear Responsibility Boundaries Matter

Operating a service is cross-team work. Development understands application behavior and code changes; operations understands the production environment and on-call procedures; platform manages shared capabilities; security defines security requirements and risks; and product understands business goals and customer impact. Each perspective is necessary, yet no single team has enough information to make every decision on its own.

When responsibilities are undefined, organizations typically run into the following problems:

- There is no single accountable owner for the operational quality of the service.
- SLO criteria are agreed upon, but no team owns the measurements, dashboards, or actions when SLOs degrade.
- Alerts are configured but not tied to an on-call schedule or assigned to responders.
- Runbooks describe actions that the on-call team lacks permissions to execute or does not know when to escalate.
- Architecture, quota, or vendor changes are approved without assessing their impact on capacity and recovery plans.
- Security risks are discovered, but it is unclear who fixes them, who assesses impact, and who holds authority to accept residual risk.
- The product team locks in a release schedule while critical operational conditions remain unconfirmed.

Good assignment answers four questions for every critical activity: who is ultimately accountable, who directly executes it, who needs to be consulted, and who needs to be informed. The answers must map to verifiable outputs, such as a verified dashboard, a load test result, a rehearsed runbook, or a time-bound risk acceptance decision.

## 2. Key Roles in the Service Lifecycle

Team names and organizational boundaries vary across companies. An organization might have SRE, Cloud Engineering, DevSecOps, or a dedicated technical product team. Regardless of naming, responsibilities must be clearly distinguished by the capabilities and decisions each role holds.

### 2.1. Development

The development team is responsible for the behavior of the application it builds and changes to that application. Its scope typically includes:

- Designing and implementing features, error handling, compatibility, and behavior when dependencies are slow or unavailable.
- Writing appropriate tests, verifying data migrations, and assessing the impact of source code or application configuration changes.
- Adding instrumentation to measure business flows and emit logs and traces with enough context for investigation.
- Collaborating to define application-level SLI/SLOs, error thresholds, latency targets, and graceful degradation behaviors.
- Evaluating application capacity, connection pools, retries, timeouts, caches, queues, and processing limits.
- Preparing deployment, rollback, or roll-forward instructions; writing the application-related sections of runbooks.
- Participating in on-call or support according to the agreed model; diagnosing and fixing application defects during incidents.

Development cannot hand off all operational responsibility to the on-call team after merging code. Those who build the application must provide the knowledge, tooling, and technical support needed for the service to be operated. If the organization follows a "you build it, you run it" model, development's direct involvement is higher; even then, it still requires coordination with operations, platform, and security teams.

### 2.2. Operations

The operations team is responsible for production intake, monitoring, and operational coordination under the agreed support model. This role typically includes:

- Managing on-call processes, alert intake, severity classification, and escalation.
- Monitoring service health, SLI/SLOs, dashboards, error trends, and signals that may affect users.
- Creating or co-authoring runbooks, change procedures, maintenance plans, and recovery procedures.
- Coordinating production incidents, maintaining timelines, bringing in the right specialists, and providing operational status updates.
- Verifying that the on-call team has the access, communication channels, and information needed to handle situations.
- Organizing the Operational Readiness Review (ORR), verifying evidence, and confirming operational acceptance criteria.
- Tracking post-incident actions, readiness exceptions, and remediation due dates.

Operations should not be treated as the owner of every production defect. When a bug lies in application logic, development must participate in diagnosis and remediation; when an issue lies in shared infrastructure, platform must take technical ownership. Operations typically coordinates the response and ensures incidents are handled according to process.

### 2.3. Platform

The platform team provides and operates shared capabilities that multiple services depend on. Depending on the organization, its scope may include:

- Compute infrastructure, containers, clusters, networking, storage, DNS, and load balancing.
- CI/CD platforms, registries, deployment mechanisms, configuration management, and standard deployment templates.
- Observability platforms such as metrics, logs, traces, dashboards, alert routing, and telemetry retention.
- Managing quotas, resource limits, autoscaling, scalability, and platform availability.
- Shared capabilities for backup, recovery, secret management, or identity integration within agreed boundaries.
- Guardrails, configuration templates, automation, and documentation that help service teams use the platform safely.

The platform team must publish support boundaries, service limits, change request processes, and platform incident channels. Development remains responsible for how the application consumes resources; operations remains responsible for coordinating the production service. Running a service on Kubernetes or in the cloud does not mean the platform team automatically owns all configurations and incidents of that service.

### 2.4. Security

The security team helps the organization identify, assess, and control security risks in design and operations. Responsibilities typically include:

- Defining security policies, standards, compliance requirements, and control criteria applicable to the service.
- Supporting threat modeling, data classification, attack surface assessment, and third-party dependency risk evaluation.
- Providing guidance on identity management, least privilege, secrets, encryption, audit logging, and data protection.
- Establishing or coordinating processes to detect, triage, and respond to security incidents.
- Evaluating vulnerabilities, scan results, security exceptions, and mitigations.
- Advising on security requirements during ORR and confirming controls within its domain of expertise.

Security cannot be the sole team responsible for protecting the system. Development must fix vulnerabilities in source code; platform must secure infrastructure and the platform; operations must control production access and handle alerts; and product or risk owners must participate in decisions when a business risk remains. Security provides expert assessments and recommendations; authority to accept risk must be clearly defined within the organization.

### 2.5. Product

The product team is responsible for the business goals, value, and impact of the service. This role typically includes:

- Defining users, critical business journeys, feature scope, and the level of impact if the service degrades.
- Agreeing with engineering teams on the service quality users need, such as transaction success rates or acceptable latency.
- Prioritizing work across features, reliability, security, capacity, and technical debt.
- Determining release timing, rollout scope, affected user cohorts, and business criteria to proceed with or halt a release.
- Coordinating communications to customers and stakeholders during service disruptions.
- Participating in impact assessments and accepting business risks within its delegated authority.

Product should not unilaterally decide to bypass a mandatory technical or security control just to hold a release date. Product decides business value and acceptable impact; specialist teams must still confirm safety conditions within their respective domains. If a mandatory criterion is not met, it must be escalated through the agreed risk governance process.

### 2.6. Service Owner

Beyond functional teams, every service needs a designated owner identified by a clear name or role. The Service Owner is responsible for ensuring someone owns decisions throughout the service lifecycle, maintaining ownership records, and coordinating to close gaps across teams.

The Service Owner may sit in development, operations, or a technical product unit depending on the organizational model. What matters is specifying what this person is authorized to coordinate, who their backup is, and when escalation is required. The Service Owner does not replace the expertise of functional teams and does not implicitly hold authority to accept every type of risk.

## 3. Using RACI to Clarify Who Decides and Who Executes

RACI is a way to represent responsibilities for each activity or decision:

| Code | Meaning | Question to Answer |
|---|---|---|
| **R – Responsible** | The person or team directly executing the work and producing the output | Who does this work? |
| **A – Accountable** | The person or team ultimately accountable for the outcome and decision within the activity scope | Who ensures this is completed and bears accountability if it falls short? |
| **C – Consulted** | Parties consulted before a decision is made or work is executed | Who provides expertise or input that shapes the outcome? |
| **I – Informed** | Parties notified of outcomes or changes | Who needs to know that it happened? |

Typically, each activity should have one clear A to prevent multiple teams from assuming another team will decide. There can be multiple Rs if the work requires collaboration. A can also be R in a small group. Every C or I entry should have a concrete purpose; putting every team on every row makes the matrix hard to use.

RACI is a tool to clarify responsibilities, not a replacement for approval workflows, access controls, or technical criteria. For a release decision, multiple independent confirmation gates may exist: operations confirms readiness, security confirms controls within security scope, and product decides release timing and business impact. Different decision authorities should not be collapsed into a single generic A that implies one team can override another team's domain sign-off.

### Reference RACI Matrix

The table below is an example for a service with separate product, development, operations, platform, and security teams. Organizations need to adapt it to their on-call model, criticality, and actual authorities. Each row has only one A to indicate the single point of ultimate accountability for that activity.

| Activity | Product | Development | Operations | Platform | Security |
|---|---:|---:|---:|---:|---:|
| Define business objectives and user journeys | A/R | C | C | I | C |
| Application design and behavior | C | A/R | C | C | C |
| Operate shared platform | I | C | C | A/R | C |
| Define security requirements and assess risks | C | R | C | R | A |
| Implement security controls in source code | I | A/R | C | R | C |
| Define SLI/SLO measurements and alert thresholds | C | R | A | R | I |
| Load testing and application degradation behavior | C | A/R | C | R | I |
| Manage platform quotas and capacity | I | C | C | A/R | C |
| Configure alerts, runbooks, and on-call schedules | I | R | A | R | C |
| Confirm operational readiness and accept handover | I | R | A | R | C |
| Decide release timing and business impact | A | C | C | I | C |
| Coordinate production deployment and rollback | I | R | A | R | C |
| Coordinate service incidents | I | R | A | R | C |
| Investigate and respond to security incidents | C | R | R | R | A |
| Communicate customer impact | A | C | R | I | C |
| Fix defects in the application | I | A/R | C | C | C |
| Fix defects in the shared platform | I | C | C | A/R | C |

For example, in the row "Confirm operational readiness and accept handover", operations is A because it is accountable for confirming production supportability. Development and platform are R for the evidence belonging to their systems; security is consulted on security controls. Operations being A does not mean operations must fix every technical gap itself.

In the row "Decide release timing and business impact", Product is A for the business decision. That decision still depends on mandatory readiness and security gates. If a gate is not met, the organization must use an approved exception or escalation process; a release schedule does not automatically grant authority to bypass controls.

### How to Build a Suitable Matrix

1. List the activities and decisions that genuinely matter across the service lifecycle, from design through incident handling and improvement.
2. Write the required output for each activity, such as load test results, an SLO dashboard, ORR minutes, or a risk acceptance decision.
3. Assign one A with sufficient authority and coordination capability. If no A can be found, that is a gap to resolve before the service depends on that activity.
4. Assign Rs who have the capability and time to execute. A team listed as R without access or capacity means the matrix exists only on paper.
5. Identify C and I parties based on actual need; agree on when to consult and how to notify.
6. Confirm the matrix with the involved teams, include it in service documentation, and review it when structure, dependencies, or support models change.

RACI should be written specifically enough that readers know what to do. "Operations is responsible for monitoring" is too broad; "the operations team maintains the SLO dashboard, verifies alert routing to the on-call rotation, and coordinates response when thresholds are breached" has clearer outputs.

## 4. Coordinating Responsibilities Across the Service Lifecycle

RACI is only useful when applied at actual coordination points. Work can be organized across the following phases.

### 4.1. Initiation and Scoping

Product describes goals, user journeys, criticality, and disruption impact. The Service Owner identifies participating teams, service boundaries, and key dependencies. Development proposes application architecture and behavior; Platform identifies platform capabilities; Security identifies initial security requirements; Operations advises on supportability and the on-call model.

Outputs of this phase should include the service owner, intended production scope, dependency list, criticality tier, service quality requirements, and risks needing clarification. If it is unclear which team owns a critical dependency, resolve it before that dependency becomes a bottleneck during the readiness review.

### 4.2. Design and Build

Development owns application design and quality. Platform provides deployment templates, resource limits, and shared capabilities. Security engages early to review threat models, data flows, permissions, and secrets. Operations defines how the service will be monitored, staffed on-call, and supported. Product confirms priority business flows and the quality level users need.

Decisions must be recorded when they affect operations, such as timeouts, retries, caching, queues, fallback mechanisms, schema migrations, and handling unavailable dependencies. Waiting until right before release to ask operations about runbooks or security about data permissions typically increases rework cost and puts the release schedule at risk.

### 4.3. Testing and Readiness Preparation

Development provides functional, integration, fault, and load test results; Platform provides evidence on quotas, scaling, and infrastructure availability; Security provides control review results and open exceptions; Operations checks dashboards, alerts, on-call schedules, and runbooks; Product confirms business criteria and rollout scope.

The ORR gathers this evidence to assess whether the service can be deployed and supported safely. Each gap needs a risk rating, an accountable owner, a mitigation, and a due date. Operations coordinates the readiness review without replacing the technical owner of each piece of evidence.

### 4.4. Release and Handover

Before release, teams confirm the version, configuration, rollout plan, halt criteria, rollback or roll-forward plan, and who holds decision authority. Operations confirms operational acceptance conditions; Development is ready to support application behavior; Platform is ready to support infrastructure and pipelines; Security confirms mandatory controls; Product decides release timing and scope in accordance with agreed gates.

Handover is a confirmed transfer of information, access, procedures, and support responsibilities. Merely sending a documentation link or adding a team name to an on-call roster is not enough to prove the receiving team is ready. The receiving team must confirm they can locate documentation, access tools, receive alerts, and execute the agreed steps.

### 4.5. Operations and Continuous Improvement

Operations monitors production signals and coordinates response. Development fixes defects and improves the application; Platform addresses platform issues and improves guardrails; Security monitors risks, vulnerabilities, and security events; Product prioritizes work based on user impact and business goals. The Service Owner tracks cross-team actions and ensures significant changes trigger a readiness re-evaluation.

Operational outcomes must feed back into development. SLO breaches, noisy alerts, hard-to-use runbooks, dependency incidents, or rollbacks are all inputs to improve design and support models.

```mermaid
flowchart TD
    A[Product defines goals and user impact] --> B[Service Owner aligns teams and dependencies]
    B --> C[Development designs the application]
    B --> D[Platform defines platform capabilities]
    B --> E[Security defines control requirements]
    B --> F[Operations defines the support model]
    C --> G[Prepare readiness evidence]
    D --> G
    E --> G
    F --> G
    G --> H[ORR reviews evidence and gaps]
    H --> I{Mandatory gates met?}
    I -->|Not met| J[Assign owner, mitigate, and resolve gaps]
    J --> G
    I -->|Met or exception approved| K[Product decides release scope and timing]
    K --> L[Operations accepts and coordinates operations]
    L --> M[Monitor SLI/SLOs, alerts, and incidents]
    M --> N[Cross-team analysis and improvement]
    N --> B
```

## 5. Decision Authority, Escalation, and Risk Acceptance

Responsibility assignment must go hand in hand with decision authority. A team cannot be held accountable for an outcome if it lacks execution permissions or cannot request support from dependency owners.

| Decision Type | Typically Suitable Owner | Parties to Coordinate With |
|---|---|---|
| Feature scope, priority, and customer impact | Product | Development, Operations, Security |
| Application design and behavior | Development | Platform, Operations, Security, Product |
| Shared platform, quota, or network changes | Platform | Operations, Development, Security |
| Security standards and exception evaluation | Security | Development, Platform, Operations, risk owner |
| Operational acceptance, on-call schedule, and service incident coordination | Operations | Development, Platform, Product |
| Acceptance of residual business impact | Risk owner authorized by the organization, often Service Owner or Product Owner | Security and engineering teams evaluate and recommend |
| Halting or proceeding with release when mandatory conditions are unmet | Per the organization's go/no-go and escalation mechanism | Operations, Security, Development, Platform, Product |

The owners in the table are examples; the organization must specify actual authorities. In particular, the person who evaluates a risk is not necessarily the person authorized to accept it. Security can determine severity and propose mitigations, whereas accepting a business risk belongs to the role authorized for the service or data.

### Escalation Procedure for Disagreements

When teams disagree on readiness level or how to proceed, follow this sequence:

1. **Describe the facts and evidence:** state clearly which criterion is unmet, what data supports that assessment, and the affected service scope.
2. **Identify the decision owner:** find the person authorized for the type of risk or change under review.
3. **Propose options:** fix before release, narrow rollout scope, disable a feature, add monitoring, cap traffic, or postpone the release.
4. **Assess residual risk:** specify impact on users, data, security, SLOs, capacity, and recoverability.
5. **Record the decision and expiration:** log the approver, conditions, mitigations, owner, expiration date, and mandatory re-evaluation triggers.
6. **Track and close actions:** the Service Owner or designated coordinator follows up until the risk is resolved or the decision is reviewed again.

Readiness exceptions should not exist indefinitely. If an exception expires without remediation or re-approval, readiness status must be re-evaluated per organizational procedure. Mandatory controls required by policy or law must follow their corresponding approval mechanisms and cannot be waived via a note in ORR minutes.

## 6. Incident Coordination: Checkout Latency Spike Example

Suppose after a release, p99 latency of the checkout service spikes sharply, transaction success rate drops, and an SLO alert fires. Teams must coordinate according to their agreed roles.

**Operations** receives the alert, determines severity, opens an incident channel, designates an incident commander per procedure, and maintains the timeline. It establishes initial blast radius, checks dashboards, and ensures the relevant groups are paged in.

**Development** inspects recent changes, traces, and logs for the checkout flow to determine whether the new version introduced slow queries, excessive retries, or long-held connections. Development proposes a rollback, feature flag toggle, or application fix; actions affecting production are coordinated with the incident commander.

**Platform** checks CPU, memory, networking, connection limits, cluster health, managed database service, or shared observability platform. If the root cause lies in quotas or infrastructure, platform investigates and executes remediation within its authority.

**Security** joins if there are signs of attack, resource abuse, unauthorized access, or data leakage. Security guides evidence preservation and coordinates the security incident response process when needed.

**Product** assesses affected user journeys, business priority, and customer messaging. Product helps decide whether to temporarily disable a feature or limit rollout due to business impact, based on technical input and agreed decision authority.

The incident commander maintains coordination cadence, clarifies who is handling each workstream, and prevents teams from executing conflicting actions. The coordinator does not have to be the person who directly finds the root cause. Once the service recovers, teams collaborate to finalize the timeline, perform root-cause analysis, define corrective actions, and update runbooks, alerts, or readiness criteria.

If investigation reveals potential unauthorized data access, the security incident response process must be triggered in parallel. Restoring latency does not mean the security incident is closed; the two tracks may have different accountable owners, completion criteria, and notification obligations.

## 7. Tying Responsibilities to Evidence in Operational Readiness Review

ORR needs to verify both technical content and coordination capability. Each criterion should have an owner, implementers, and verifiable evidence. The following table provides a reference structure for preparing a review:

| Readiness Item | Typically Suitable Owner | Required Evidence |
|---|---|---|
| Service ownership and dependencies | Service Owner | Owner directory, dependency diagram, support boundaries, and on-call schedule |
| SLI/SLOs and critical journeys | Operations with Product | SLI definitions, SLO targets, dashboards, measurement windows, and breach actions |
| Application instrumentation | Development | Metrics, logs, traces, and tests confirming useful telemetry |
| Application capacity | Development | Load test results, limits, overload behavior, and load-shedding plans |
| Platform capacity | Platform | Quotas, capacity, autoscaling, infrastructure limits, and failover test results |
| Alerting and on-call | Operations | Alert rules, routing, notification test results, on-call rotation, and escalation path |
| Runbooks | Operations with Development and Platform | Scenario-based instructions, access permissions, drill results, and recovery criteria |
| Security controls | Security with Development and Platform | Threat model, assessment results, access permissions, secrets, audit logs, and approved exceptions |
| Release plan | Development and Operations | Version, rollout plan, halt criteria, rollback/roll-forward, and decision makers |
| Support handover | Operations | Acceptance record, receiving team sign-off, support channels, and open action list |
| Impact and communications | Product | User scope, update channels, and business criteria for degraded operation |

Reviewers should ask for concrete evidence rather than simply asking "is it done?". For example, confirming alerts work requires test results from the rule reaching the right on-call responder; confirming backups requires restore test results and data verification; confirming runbooks requires knowing who tested them and which steps still face access gaps.

Criteria can be categorized as mandatory, due before a specific milestone, or acceptable via approved exception. For every exception, records must state who is accountable, who accepted it, its expiration, and the mitigation. Operations coordinates the record; each team remains owner of the accuracy of the evidence it provides.

### Cross-Team Handover Checklist

Before accepting production handover, the Service Owner and involved teams should confirm:

- [ ] Service Owner, backup, and owners for critical dependencies are assigned.
- [ ] On-call team, communication channels, escalation path, and out-of-hours support scope are defined.
- [ ] Operations has access to required dashboards, logs, traces, deployment tools, and runbooks.
- [ ] SLI/SLOs, alert thresholds, and monitoring responsibilities are agreed upon.
- [ ] Load test results, resource limits, and degradation behavior have been reviewed.
- [ ] Mandatory security controls are verified; exceptions have an approver and expiration date.
- [ ] Release plan, halt criteria, and rollback or recovery steps have clear executors and decision makers.
- [ ] Runbooks and incident procedures have been tested to an appropriate scope.
- [ ] Open actions have priorities, owners, due dates, and mitigations.
- [ ] Receiving operations team confirms acceptance of documentation, access, and support responsibilities.

A checklist is only a reminder. Every checked box must be backed by verifiable evidence or confirmation; completing a form must not be used as a proxy for actual operational capability.

## 8. Common Mistakes When Assigning Responsibilities

**"Everyone is responsible" yet no one is A.** When issues arise, teams wait on each other to decide. Designate one ultimate accountable owner for each activity and specify the executors.

**Assigning responsibility without authority or resources.** The on-call team is accountable for handling issues but lacks access; development is expected to fix bugs without allocated support capacity; platform owns quotas but is not notified of traffic increases. Verify permissions, capacity, and escalation paths at the same time responsibilities are assigned.

**Treating RACI as a static name plate.** Responsibilities shift when architecture, dependencies, on-call schedules, or organizational models change. Review RACI whenever changes impact operations.

**Bringing Operations in too late.** If operations is invited only at the final ORR meeting, gaps in telemetry, access, on-call rotations, and runbooks may already be too expensive to fix. Involve Operations starting in the design phase.

**Treating Security as solely responsible for all security.** Security sets standards and assesses risk, but system-owning teams must implement and maintain controls within their scope.

**Treating Platform as the fixer for every production issue.** Platform owns shared infrastructure; service teams still own how their application uses the platform and its business behavior.

**Letting release dates dictate readiness.** Business goals drive priorities, but they do not substitute for evidence of capacity, recoverability, monitoring, and security controls.

**One-way handover.** Development sends documentation and steps back from support responsibility before operations confirms intake readiness. Handover must have two-way confirmation and clear post-go-live technical escalation.

**Failing to close the post-incident feedback loop.** If post-incident actions lack owners and due dates, the same alerting, runbook, or access gaps will recur. Track actions through verification.

## 9. Example Service Responsibility Agreement

A concise responsibility agreement can be stored alongside the service profile. The example below illustrates fields to define; placeholder team and owner names must be replaced with actual organizational details:

```yaml
service: checkout
service_owner: checkout-service-owner
business_owner: checkout-product-owner
teams:
  development:
    responsibility: application_behavior_and_fixes
    support: application_on_call
  operations:
    responsibility: production_acceptance_and_incident_coordination
    support: primary_on_call
  platform:
    responsibility: shared_runtime_and_platform_capacity
    support: platform_on_call
  security:
    responsibility: security_requirements_and_incident_advice
    support: security_escalation
  product:
    responsibility: business_priority_and_customer_impact
    support: business_contact
decisions:
  operational_readiness: operations_owner
  application_release: development_release_owner
  business_go_live: product_owner
  security_exception: authorized_risk_owner
handover:
  runbook: required
  alert_delivery_test: required
  on_call_confirmation: required
  open_actions_need_owner_and_due_date: true
```

Values such as `application_on_call` or `authorized_risk_owner` are illustrative labels, not real contact addresses or individual names. Production records should point to where on-call schedules, contact methods, and backups can be looked up. Avoid storing secrets or credentials in responsibility assignment documents.

When a service changes vendors, architecture, data, or support models, the Service Owner must revisit this agreement. If a new team becomes an operational dependency, its owner, support channel, incident responsibilities, and related readiness evidence must be defined before the change is considered complete.

Effective responsibility assignment makes ownership concrete: every activity has a decision maker, executors, evidence, and an escalation path. When development, operations, platform, security, and product understand their boundaries, ORR can reach evidence-based decisions and production handover can proceed with clear support accountability throughout the service lifecycle.
