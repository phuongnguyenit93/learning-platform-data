# Terminology map and learning roadmap across the service lifecycle

Operational Readiness is the capability to prepare a service to be deployed, accepted, and operated safely in production. A service may function properly in a test environment yet still be unready for operations if ownership is unclear, normal operation is undefined, degradation goes undetected, incident instructions are missing, or capacity cannot meet real load.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, concepts of ownership, reliability targets, system capacity, observability, alerting, runbooks, and incident response are connected into an end-to-end lifecycle process. This lesson provides a terminology map and learning sequence so learners understand which question each concept answers, what evidence it needs, and how it relates to production deployment decisions.

## 1. Where does Operational Readiness sit in the service lifecycle?

The service lifecycle begins with identifying needs and owners, moves through design, build, testing, release preparation, operations, continuous improvement, and ultimately controlled decommissioning. Operational Readiness is not a task done solely on deployment day. Operational decisions must enter during design, be verified before production, and be updated as the service evolves.

```mermaid
flowchart LR
    A[Service inception] --> B[Design and define SLOs]
    B --> C[Build and integrate observability]
    C --> D[Load, fault, and recovery testing]
    D --> E[Operational Readiness Review]
    E -->|Sufficient evidence| F[Deploy and hand over]
    E -->|Missing critical controls| D
    F --> G[Operate and respond to incidents]
    G --> H[Review, improve, and change]
    H --> B
    H --> I[Controlled decommissioning]
```

In early stages, teams determine what the service does, whom it serves, outage impact, and who is accountable. During design, user expectations are translated into measurable indicators and targets. During build, telemetry, dashboards, alerts, recovery mechanisms, and operational guides are added. Before release, an Operational Readiness Review (ORR) inspects that evidence and clarifies residual risks. Post-deployment, live data and incidents continuously feed back into design, SLOs, and operational procedures.

### Operational Readiness and ORR

**Operational Readiness** is the state in which a service and its associated teams possess sufficient capability to run the service under expected conditions, recognize when it degrades, handle incidents, and recover according to committed service levels.

**Operational Readiness Review (ORR)** is a structured evaluation activity verifying that state. ORR focuses on evidence: are owners identified, are metrics measurable, do alerts lead to concrete action, are runbooks executable, and have load and failure scenarios been validated? ORR can be part of a Production Readiness Review (PRR); naming and review scope vary across organizations.

ORR does not automatically equal a release decision. Deployment decision-makers must still weigh risk levels, business impact, dependencies, and accepted exceptions. A good review outcome clearly documents evidence, conclusions, owners for open actions, and conditions to proceed.

## 2. Terminology map by capability group

The terms below are grouped by the operational question they answer. Some organizations use slightly different names or thresholds; what must stay consistent are definitions, measurement methods, accountable owners, and corresponding actions.

### 2.1. Service identity and ownership

| Term | Meaning | Questions to answer or common evidence |
|---|---|---|
| **Service** | A software capability provided to users or other services, with defined boundaries and operational behavior. | What does the service do, what interfaces does it expose, and what systems does it depend on? |
| **Service owner** | Individual or role holding ultimate accountability for the service's health, priorities, and lifecycle. | Are an accountable person/team, contact channels, and backups named? |
| **Operational owner** | Team or role coordinating daily operations; may overlap with or differ from the service owner. | Who watches dashboards, handles alerts, and maintains documentation? |
| **On-call** | Mechanism assigning responders to receive and act on alerts outside business hours or per rotation. | Is the schedule active, with backups and shift handoffs? |
| **Service catalog** | Registry recording services, owners, criticality, interfaces, and operational metadata. | Can service info be found and updated in one agreed place? |
| **Dependency map** | Map of components, services, vendors, or data the service relies on. | When a dependency fails, which features suffer cascading impact? |
| **Service criticality** | Importance tier of the service based on impact to users, revenue, operations, or organizational obligations. | Do response priority, recovery demands, and approval workflows match impact? |

Ownership must be practical. An `owner` field in a catalog is insufficient if the named person lacks coordination authority, contact channels, or clarity on what they must decide. For services spanning multiple teams, delineate accountability across development, platform, operations, and dependency providers.

### 2.2. Measuring reliability and service commitments

| Term | Meaning | How to distinguish |
|---|---|---|
| **SLI (Service Level Indicator)** | Metric measuring an aspect of service quality perceived by users. | It is the measurement, e.g., successful valid request ratio or latency percentiles. |
| **SLO (Service Level Objective)** | Internal target for an SLI over a defined time period. | It is the target, e.g., 99.9% valid requests succeeding over a 30-day window. |
| **SLA (Service Level Agreement)** | Service agreement with customers or stakeholders, potentially carrying obligations and consequences if unmet. | It is a commitment/contract; do not treat SLA and SLO as two names for the same thing. |
| **Error budget** | Allowable failure margin under an SLO within a measurement window. | If an availability SLO is 99.9%, the theoretical error budget is 0.1% of measurement opportunities in that window. |
| **Availability** | Extent to which a service can perform required functions when requested. | Must define which requests count, what constitutes success, and the measurement window. |
| **Latency** | Time taken to process or respond to a request. | Inspect distributions and percentiles like p50, p95, p99 rather than averages alone. |
| **Traffic** | Volume of requests or workload passing through the service. | Helps understand current load, peaks, and growth trends. |
| **Errors** | Requests or tasks failing according to the service's definition. | Distinguish user errors, dependency errors, and internal errors to choose the right response. |
| **Saturation** | Degree to which resources or queues approach serving capacity limits. | Reflected via CPU, memory, connections, thread pools, queue capacity, or dependency limits. |

Good SLIs reflect what users care about. For instance, counting live processes does not prove users can complete checkout. A useful SLI might measure the ratio of valid payment transactions completing successfully over a time period. SLOs turn that measurement into a manageable target. SLAs may use the same class of indicators yet belong to customer agreements with their own scope, formulas, and exclusions.

Error budgets help teams balance velocity of change and reliability. When budget is ample, teams can keep experimenting within agreed limits. When budget runs dry or burn rate spikes abnormally, teams can dial down release risk and prioritize reliability fixes. Rules governing budget usage must be agreed by the organization; no single policy fits every service.

### 2.3. Observability and alerting

| Term | Meaning | Role in operations |
|---|---|---|
| **Observability** | Ability to infer a system's internal state from data it emits. | Helps operations answer what is happening and why. |
| **Telemetry** | Data emitted for observation, typically comprising metrics, logs, and traces. | Supplies evidence for dashboards, alerts, and incident investigation. |
| **Metrics** | Numerical measurements recorded over time. | Tracks trends, error rates, latency, and resource usage. |
| **Logs** | Contextual event records or messages. | Helps examine what a specific request or component did. |
| **Traces** | Execution path of a request across multiple components. | Pinpoints slow or failing hops in distributed flows. |
| **Dashboard** | View aggregating key metrics and system states. | Gives quick visibility to on-call responders and decision-makers. |
| **Alert** | Notification fired when a condition or symptom requires attention. | Must state severity, recipient, meaning, and next handling step. |
| **Alert fatigue** | Condition where on-call responders are overwhelmed by noisy, repeated, or unactionable alerts. | Signals a need to tune thresholds, group alerts, or fix routing. |

Metrics, logs, and traces complement each other. Metrics typically spot trends or symptoms; logs provide event detail; traces reveal a request's path across components. You do not need to collect all data at maximum verbosity: choose data useful for reliability goals, incident investigation, and cost control, while avoiding logging unnecessary sensitive data.

A good alert typically targets user-impacting symptoms or risks approaching impact, with clear recipients and next steps. A "CPU above 80%" alert can be useful in certain scenarios, yet alone it tells neither whether users are affected nor what on-call responders must do. Alert thresholds must be validated against real traffic and service behavior.

### 2.4. Capacity, fault tolerance, and recovery

| Term | Meaning | Evidence to inspect |
|---|---|---|
| **Capacity planning** | Forecasting required resources based on current load, growth, and peak scenarios. | Load forecasts, resource limits, headroom, and scaling plans. |
| **Headroom** | Spare capacity buffer before hitting serving limits. | Spare margin under routine and expected peak loads. |
| **Load test** | Testing the system at expected or target load levels. | Throughput, latency, errors, and resources at tested load levels. |
| **Stress test** | Pushing the system beyond expected load to find breaking points and degradation modes. | Saturation points, overload behavior, and post-test recovery. |
| **Soak test** | Sustaining load over an extended duration to detect cumulative issues. | Memory leaks, performance drift, queue growth, or resource exhaustion. |
| **Autoscaling** | Automatically adjusting resource count or size based on load signals. | Trigger thresholds, scale-out latency, max limits, and scale-down behavior. |
| **Graceful degradation** | Maintaining core functionality when part of the system or a dependency degrades. | Which features are prioritized and which can temporarily disable or degrade quality. |
| **Failover** | Switching operations to a standby component or region when the primary fails. | Switchover scenarios, outage window, consistency, and drill results. |
| **Backup / restore** | Backing up data and restoring data from backups. | Restore test evidence, data scope, duration, and potential data loss point. |
| **RTO (Recovery Time Objective)** | Maximum target time to restore the service after disruption. | Agreed recovery duration and drill results. |
| **RPO (Recovery Point Objective)** | Maximum acceptable data loss, expressed as a time interval of data. | Backup/replication frequency and achieved recovery point in tests. |

RTO and RPO answer two distinct questions: how fast must we recover, and how much data loss can we tolerate? Having backups does not prove recoverability; teams must run restore tests and measure outcomes. Similarly, configuring autoscaling does not prove the system scales fast enough or that downstream dependencies hold enough capacity.

### 2.5. Operations and incident response

| Term | Meaning | How it is used |
|---|---|---|
| **Runbook** | Step-by-step operational guide for a specific scenario or recurring task. | States preconditions, check steps, commands/actions, expected outcomes, and rollback methods. |
| **Playbook** | Coordination guide for a broader process or scenario, typically covering roles and decisions. | Useful for incident response, drills, or cross-team coordination. |
| **Escalation** | Routing an issue to higher support tiers or teams with appropriate authority/expertise. | Must have trigger conditions, contact channels, and recipients. |
| **Incident** | Event degrading or threatening service quality that requires coordinated handling. | Records impact, timestamps, coordinator, actions, and recovery status. |
| **Severity** | Incident criticality level based on impact and blast radius. | Drives prioritization, update cadence, and resource mobilization. |
| **MTTD** | Mean time to detect an incident. | Indicates how quickly systems and processes notice problems. |
| **MTTR** | Mean time to recover or resolve an incident; what R stands for must be standardized. | Tracks recovery trends; does not replace analyzing individual incidents. |
| **Postmortem** | Post-incident analysis to understand root causes, contributing factors, and improvement opportunities. | Focuses on learning, owned action items, and completion tracking. |
| **Toil** | Repetitive, manual operational work reducible via automation or system improvements. | Tracked to lower team burden and reduce human-operation errors. |
| **Rollback** | Reverting a version or configuration to a prior state when a change causes issues. | Must know trigger conditions, execution steps, and safety limits of reverting. |

Runbooks typically answer "how do I perform this action?", whereas playbooks typically answer "how do we coordinate this situation?" The two documents can link together. A payment-outage playbook may specify the incident commander, communication channels, and severity escalation criteria, while linking to runbooks for inspecting queues or failing over to a backup provider.

### 2.6. Readiness evaluation and handover

| Term | Meaning | Meaning in ORR |
|---|---|---|
| **Readiness criteria** | Conditions that must be met before advancing to the next stage. | Establishes clear, verifiable evaluation standards. |
| **Evidence** | Documents, measurements, test logs, or observations proving a criterion. | Lets reviewers judge based on facts rather than assertions. |
| **Gap / finding** | Shortfall or discovery failing to meet a criterion. | Must record impact, severity, owner, and due date. |
| **Risk acceptance** | Authorized decision to accept a residual risk under defined conditions. | Must record accepter, rationale, scope, mitigations, and review deadline. |
| **Go / no-go** | Decision to proceed with or halt a deployment. | Grounded in agreed criteria, evidence, risks, and authority. |
| **Handover** | Transferring accountability, information, and required access to the receiving team. | Confirms operations knows how to monitor, handle, and contact support. |
| **Hypercare** | Period of heightened support immediately following a release. | Closely watches metrics, feedback, and emerging issues over a set window. |

A finding should never simply sit at status "open." It must describe the issue, impact if left unresolved, remediation action, accountable owner, deadline, and closure criteria. If a risk is accepted to proceed, that decision requires proper authority and must be logged for re-review.

## 3. How concepts link into a chain of control

Terms hold value only when forming an operable chain. For example, an SLO is useless without a measurable SLI; an SLI is useless if telemetry is missing or wrong; an alert is useless without a recipient and a runbook; a runbook is useless if untested or if the on-call engineer lacks permissions to run it.

| Link | Control question | Verifiable evidence |
|---|---|---|
| Ownership | Who is accountable when the service degrades? | Service catalog, owner, on-call schedule, escalation channels. |
| Impact and targets | What must the service maintain for users? | Impact analysis, SLIs, SLOs, and measurement window definitions. |
| Observability | How does the team know the service's status? | Metrics, logs, traces, dashboards, and data quality checks. |
| Detection | Who gets notified when targets are at risk of breach? | Alert rules, routing tests, and alert history. |
| Diagnosis and handling | What must on-call responders do when an alert fires? | Tested runbooks/playbooks, access permissions, and escalation paths. |
| Capacity and recovery | Can the service handle expected load and failures? | Load/stress/soak test results, failover and restore drills. |
| Handover | Can the receiving team operate independently? | Handover records, responsibility sign-off, access permissions, and support schedules. |
| Learning | How do we prevent recurring problems? | Postmortems, improvement backlog, owners, and action statuses. |

When a link is missing, reviewers must assess the impact of that gap. Lacking a dashboard for a key metric can stop the team from spotting an SLO breach. Having alerts without an on-call responder can prevent detection from triggering a response. Having an untested runbook can cause instructions to fail under pressure. ORR must inspect the full chain to determine true readiness.

## 4. Learning roadmap across the service lifecycle

The sequence below helps learners build knowledge following natural dependencies across capabilities. Depth can be adjusted to each service's criticality and architecture.

### Stage 1: Define service, boundaries, and accountable owners

**Learning goal:** understand what value the service delivers, which user groups it serves, what it depends on, and who is accountable across its lifecycle.

**Practice tasks:** describe main functions, interfaces, data flows, critical dependencies, and outage impact; identify the service owner, operational owner, on-call team, and escalation channels.

**Outputs:** service profile in the service catalog, dependency diagram, responsibility assignments, and usable contact info.

**Stage gate:** someone outside the development team can accurately identify the owner and know whom to contact when the service has trouble.

### Stage 2: Define quality to protect and measurable targets

**Learning goal:** translate user needs into clearly defined SLIs and SLOs.

**Practice tasks:** pick critical user journeys; define success, errors, and latency; select measurement windows; set grounded SLOs; clarify SLAs or external commitments if any; define how to track error budgets.

**Outputs:** SLI/SLO list, formulas, data sources, evaluation windows, metric owners, and action rules when error budgets burn quickly.

**Stage gate:** two independent people can compute the same SLI from the same definition and tell whether the SLO is met or breached.

### Stage 3: Build observability and issue detection

**Learning goal:** ensure service state is trackable and major problems are detected promptly.

**Practice tasks:** choose metrics, logs, and traces supporting SLIs/SLOs; build dashboards for on-call use; design alerts around symptoms and impact; test the path from alert to the right recipient; verify data quality and avoid logging unnecessary sensitive info.

**Outputs:** dashboards, alert rules, routing configs, and evidence verifying alerts work.

**Stage gate:** the team can reproduce a degradation scenario and confirm alerts reach the right person with enough context to begin investigation.

### Stage 4: Validate capacity and recoverability

**Learning goal:** understand service limits and how the system behaves when load grows, dependencies fail, or data needs restoration.

**Practice tasks:** forecast load, define headroom and limits; run suitable load tests; check overload behavior and recovery time; verify autoscaling, rate limiting, or graceful degradation if present; test failover, backup, and restore against RTO/RPO requirements.

**Outputs:** test results with clear context and limits, capacity plan, rehearsed failure scenarios, and actions addressing weaknesses.

**Stage gate:** the team knows what load the system handles, how it degrades beyond limits, and whether it can recover within agreed targets.

### Stage 5: Prepare response and execute ORR

**Learning goal:** turn service knowledge into practical incident-handling capability and an evidence package for pre-production review.

**Practice tasks:** write and test runbooks; define severity levels, incident commander or coordination roles; establish playbooks and escalation; drill key scenarios; compile evidence against readiness criteria; record findings, owners, and due dates.

**Outputs:** ORR package, runbooks/playbooks, on-call schedules, drill logs, risk register, and traceable review decision.

**Stage gate:** reviewers can inspect evidence, understand residual risks, and identify who holds deployment decision authority.

### Stage 6: Deploy, hand over, and provide hypercare

**Learning goal:** bring the service into production with agreed accountability and response plans.

**Practice tasks:** confirm go/no-go; verify release and rollback plans; hand over access, dashboards, alerts, runbooks, and dependencies; confirm operations team acceptance; watch metrics and feedback during hypercare.

**Outputs:** release decision record, handover record, rollback plan, on-call roster, and hypercare exit criteria.

**Stage gate:** the receiving team can monitor and handle anticipated scenarios, while emerging issues are clearly logged and coordinated.

### Stage 7: Operate, learn from incidents, and improve

**Learning goal:** maintain readiness as load, architecture, teams, and dependencies change.

**Practice tasks:** track SLIs/SLOs and error budgets; review noisy alerts; update runbooks as procedures evolve; analyze incidents; track postmortem actions; review capacity and run recovery drills periodically.

**Outputs:** service health reports, prioritized improvement backlog, updated operational docs, and latest drill evidence.

**Maintenance condition:** major changes in architecture, load, dependencies, criticality, or ownership must trigger a review of affected readiness criteria.

### Stage 8: Controlled decommissioning

**Learning goal:** retire the service without losing data, disrupting dependents, or leaving operational accountability ambiguous.

**Practice tasks:** identify users and dependent systems requiring migration; plan data archival or deletion per policy; revoke access and resources; turn off alerts, on-call schedules, and related infrastructure after confirming zero traffic; update the service catalog.

**Outputs:** decommissioning plan, migration/dependency confirmations, data records, resource revocation log, and closed service status.

**Completion condition:** no unhandled users or dependencies remain, data is managed as required, and operational accountability is cleanly closed.

## 5. End-to-end example: checkout service in an e-commerce system

Suppose an e-commerce platform has a `checkout` service receiving orders and coordinating with payment, inventory, and order database services. A deployment might pass functional tests yet remain unready for production if nobody knows who handles payment failures or the system cannot tell which transactions were recorded.

| Capability | How it applies to `checkout` | Evidence to include in ORR |
|---|---|---|
| Ownership | Commerce team owns the service; Payments team owns the payment gateway; cross-team on-call and escalation exist. | Service profile, dependency diagram, on-call schedule, and escalation directory. |
| SLIs/SLOs | Measure ratio of valid checkout requests completing successfully and checkout journey latency. | Query definitions, metric sources, measurement windows, and approved targets. |
| Observability | Track checkout volume, error rate, p95 latency, vendor errors, and queue status. | Dashboards, cross-service trace samples, and data checks. |
| Alerting | Alert when checkout failure rate or latency crosses defined thresholds; route to the right on-call responder. | Alert configs, routing test, and remediation guides. |
| Capacity | Load test at expected peak events; verify connection limits to database and vendors. | Load test results, headroom, limits, and scaling plans. |
| Resilience | Define handling when the payment provider is slow or unresponsive; prevent duplicate orders/transactions on retry. | Failure scenarios, retry/idempotency test results, and recovery guides. |
| Incident response | Playbook for widespread payment outages and runbook to inspect stuck transactions. | Drill logs, tested runbooks, and role assignments. |
| Handover | Operations team knows how to read dashboards, determine impact, and contact the right dependency team. | Handover records, access permissions, and receiving-team sign-off. |

Numeric targets in an ORR must come from the service's requirements and data. As an illustrative example, the team might set a 99.9% SLO for valid checkout requests succeeding over 30 days and a p95 latency target matching user journeys. This is not a universal default for all systems. Teams must define how invalid requests are excluded, how vendor timeouts are treated, and how retried transactions avoid being counted as multiple separate transactions.

If testing shows `checkout` meets its SLO at normal load yet queues grow unboundedly when the payment provider slows down, ORR must log this as a fault-tolerance risk. The team may need queue bounds, timeouts, controlled retries, explicit transaction states, or manual handling fallback. Whether to proceed with deployment depends on impact severity, mitigations, risk accepter, and agreed go/no-go criteria.

## 6. Minimum evidence package to prepare for ORR

ORR should apply criteria tailored to the service's criticality and architecture. The table below is a reference framework to organize reviews; each row must be adapted into verifiable questions tied to concrete evidence.

| Inspection group | Review question | Examples of evidence |
|---|---|---|
| Identity and ownership | Are owner, operations team, contact channels, and service boundaries clear? | Service catalog, dependency diagram, on-call schedule. |
| Service targets | Do SLIs/SLOs reflect critical journeys and are they measurable? | Metric definitions, dashboards, measurement history, or test results. |
| Observability and alerting | Can on-call responders recognize user-impacting symptoms? | Metrics/logs/traces, dashboards, alert tests, and routing. |
| Capacity | Have expected load, peak load, and dependency limits been tested? | Load test results, capacity estimates, headroom, and limits. |
| Recoverability | Have critical failure and recovery scenarios been tested? | Failover outcomes, restore tests, RTO/RPO, and open actions. |
| Incident response | Can on-call responders triage, coordinate, and handle situations? | Severity model, playbooks, runbooks, drills, and escalation. |
| Release and rollback | Can releases proceed safely and roll back when needed? | Release plan, halt criteria, rollback test, or equivalent evidence. |
| Handover | Does the receiving team have enough access, knowledge, and support to take over? | Handover records, owner/on-call confirmation, and access list. |
| Residual risk | Do findings have severity, owners, deadlines, and proper acceptance decisions? | Risk register, review records, and authorized decisions. |

One way to categorize review outcomes is across three statuses:

- **Ready:** critical criteria have passing evidence; accountability and operational plans are clear.
- **Ready with actions:** bounded actions remain, with accountable owners, completion deadlines, mitigations, and authorized acceptance to proceed.
- **Not ready:** critical gaps remain that could prevent the service from being detected, handled, or recovered as required.

Status names may differ across organizations. What matters is agreeing on classification criteria before the review. Never turn a small count of findings into an automatic excuse to deploy: a single finding around data loss or having no on-call responder can outweigh many minor documentation gaps.

## 7. Common misconceptions

**Having a health check means the service is ready.** A health check only reports certain technical conditions at check time. It does not prove user journeys work, dependencies respond, load capacity suffices, or operations can handle incidents.

**Having dashboards means having observability.** Dashboards may display inaccurate data, lack context, or omit links to user goals. Inspect telemetry quality, traceability, and whether on-call responders can use data to make decisions.

**Having alerts means all incidents will be detected.** Alerts may miss critical symptoms, page the wrong people, or generate excessive noise. Test alerts end-to-end and evaluate their impact on on-call teams.

**Having a runbook means incidents will be resolved.** Outdated documentation, missing access permissions, or unpracticed procedures may fail during an incident. Runbooks need an owner, review date, and verification results.

**Having backups means recovery is guaranteed.** Only restore testing tells whether data is readable and recovery time meets targets.

**ORR is a formal sign-off meeting.** ORR must produce evidence-backed, explainable decisions. If criteria are vague, findings lack owners, or risks lack accepters, review results fail to support deployment decisions.

**SLO and SLA are the same.** An SLO is an operational target for a metric; an SLA is an agreement with customers or stakeholders that may carry breach consequences. Both concepts relate yet serve different purposes and scopes.

## 8. How to use the map and roadmap when learning or reviewing

When learning a term, tie it to four things: the operational question it answers, required data or documentation, the accountable owner, and the action taken when results fall short. This approach avoids memorizing definitions without knowing how to apply them.

When preparing a specific service, follow the lifecycle stages and produce corresponding outputs. Use the terminology table to align vocabulary across development and operations, use the chain of control to spot missing links, and use the ORR evidence package to structure reviews. If a service is already running in production, the roadmap still applies by assessing current state, logging gaps, and prioritizing improvements by risk.

When architecture or operating conditions change, revisit affected evidence. Switching payment providers can impact dependency maps, timeouts, SLIs, alerts, and runbooks. Multiplying expected traffic several times over can require capacity testing, SLO adjustments, or revised recovery plans. Changing owning teams can require updating on-call schedules, escalations, and handovers. Readiness is thus a continuously maintained capability, not a single checkbox ticked before release day.
