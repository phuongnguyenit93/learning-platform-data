# What is operational readiness and why does it need to be evaluated?

A service may start successfully, pass functional tests, and finish deploying to production, yet still not be ready for operations. When an error occurs, nobody knows which team is responsible; alerts do not reach the right people; dashboards do not show that users are experiencing issues; runbooks lack recovery steps; or the system cannot handle actual traffic. Those gaps often surface only after the service has already impacted customers.

**Operational readiness** is the degree to which a service has sufficient people, processes, information, and technical capability to be introduced into production, monitored, supported, incident-handled, and recovered safely. A readiness assessment helps identify the prerequisites needed before release, clarifies remaining risks, and determines whether the service can be deployed or requires further remediation.

In the DevOps Reliability Operations module, this topic lays the foundation for evaluating pre-production readiness. The review scope spans from service ownership, SLIs/SLOs, and system capacity to observability, alerting, runbooks, and incident response. The results are compiled in an **Operational Readiness Review (ORR)** to support evidence-based deployment and operational handover decisions.

## 1. What does operational readiness include?

A service is operationally ready when the organization can clearly answer three questions:

1. **Who is responsible?** Are there an owning team, on-call responders, support tiers, and decision-making authority when an incident occurs?
2. **How do we know the service is healthy?** Are there metrics reflecting user experience, reliability targets, dashboards, and actionable alerts?
3. **What do we do when an incident occurs?** Are there procedures for diagnosis, impact mitigation, recovery, communication, and post-incident learning?

These three questions are interconnected. Having dashboards without anyone receiving alerts means detection does not lead to action. Having on-call responders without runbooks or required access permissions delays resolution. Having a runbook without ever testing recovery means the operations team has no evidence that those steps actually work.

Commonly evaluated aspects include:

| Aspect | What needs to be verified | Examples of evidence |
|---|---|---|
| Ownership and support | Owning team, support scope, on-call schedule, and escalation path are clear | Service catalog, responsibility matrix, on-call schedule, contact list |
| Architecture and dependencies | Critical processing flows, dependent components, and failure points that may affect the service are identified | Architecture diagram, dependency map, list of assumptions and limits |
| SLIs, SLOs, and reliability | Ways to measure service quality and targets aligned with business needs exist | SLI and SLO definitions, dashboards, error budget reports |
| Capacity and performance | System meets expected load, has headroom, and has a plan when demand increases | Load test results, capacity plan, resource limits and quotas |
| Observability | Logs, metrics, traces, and dashboards are sufficient to detect and isolate issues | Dashboards, sample queries, traces of critical flows |
| Alerting | Alerts reflect actionable issues with appropriate priority and recipients | Alert rules, alert history, routing, and runbook links |
| Runbooks and documentation | Common operations and failure scenarios have clear instructions | Troubleshooting runbooks, rollback procedures, recovery guides |
| Incident response | Team knows how to classify severity, coordinate, communicate, and recover | Incident procedure, escalation policy, drill results |
| Resilience and data protection | Backup, restore, failover plans, and appropriate recovery targets exist | Restore test results, DR plan, agreed RTO/RPO |
| Security and change management | Access permissions, secrets, auditing, and release processes are controlled | Access reviews, secrets management config, pipeline, rollback plan |

This list serves as an evaluation framework. The level of detail for each item depends on the service's criticality, the data it processes, user volume, blast radius upon failure, and business or regulatory requirements.

### Ownership must be clear before release

Every service needs an accountable team spanning from development to operations. Ownership should clarify:

- Which team is responsible for the correctness and reliability of the service.
- Who receives pages outside business hours and who serves as the next escalation tier.
- Who has authority to decide on a rollback, disable a feature, or switch to a fallback option.
- Which team manages each critical dependency and how to contact them when a dependency fails.
- Where operational documentation and configuration are stored, and who updates and reviews them periodically.

Naming an individual in a document does not replace team-level ownership. On-call schedules, access permissions, and escalation paths must work in practice, even when a team member is unavailable.

### Reliability targets must be measurable

A readiness assessment must identify what the service provides to users and how that quality is measured.

- **SLI (Service Level Indicator)** is a metric measuring an aspect of the service, such as successful request rate, latency, or availability.
- **SLO (Service Level Objective)** is an internal target set for an SLI over a defined time period.
- **SLA (Service Level Agreement)** is a service commitment to customers or consumers, often accompanied by terms and consequences if the commitment is not met.

An SLI must clearly define its calculation formula, data source, request scope, and handling of edge cases. An SLO must reflect realistic user expectations and the service's criticality. If you only measure CPU or memory without measuring outcomes users receive, the operations team may miss a failing service even while resource usage looks normal.

**Error budget** represents the allowable degradation corresponding to the SLO within an evaluation window. When the error budget is consumed rapidly, the team has grounds to prioritize system stability, slow down release velocity, or investigate root causes. How error budgets are used must be agreed upon beforehand so operational decisions do not rely on gut feeling.

### Observability and alerting must lead to action

Observability helps the operations team understand what is happening inside the system from external signals. Three types of data are commonly combined:

- **Metrics** show quantitative trends and states over time, such as error rate, latency, traffic, and resource utilization.
- **Logs** record events and processing context, helping trace the root cause of a specific request or error.
- **Traces** show which components a request passes through and how much time is spent at each step.

Dashboards should prioritize critical business flows and metrics directly tied to SLIs/SLOs. Alerts should fire when an issue requires human intervention, clearly indicating impact severity, the receiving team, and next steps. Overly sensitive or repeatedly firing alerts cause on-call fatigue; alerts based solely on resources without linking to service impact can generate excessive noise.

A valuable alert typically answers: what is abnormal, how severe it is, who needs to respond, which dashboard to check, and which runbook guides remediation.

### Runbooks and incident response must be usable

A runbook is a practical guide for a specific operational task or scenario. A good runbook clearly states:

- Symptoms or trigger conditions.
- Impact scope and initial checks.
- Ordered remediation steps, required access permissions, and expected results.
- How to verify the service has recovered.
- Conditions to halt, roll back, or escalate.
- Owning team, maintainer, and last reviewed date.

The incident response process must define severity classification, coordination roles, technical responders, communication leads, and escalation paths. After an incident, the team should record the timeline, impact, contributing causes, and actions to prevent recurrence. Scenario drills and runbook testing help uncover steps missing permissions, undocumented dependencies, or outdated assumptions.

## 2. Why evaluate readiness before production?

Pre-production evaluation helps uncover operational gaps while remediation costs and user impact remain low. It creates an evidence-based decision on risk and accountability, rather than relying on the feeling that "the build succeeded" or "the deploy finished."

### Reducing risk and limiting impact

A production failure can affect transactions, data, revenue, or customer trust. Reviewing dependencies, resource limits, backups, rollback capability, and recovery plans helps the team identify points that could cause major disruption in advance. Readiness does not eliminate all failures; it helps the organization detect earlier, respond in an organized way, and reduce both duration and blast radius.

### Ensuring clear accountability

When ownership and support paths are clear, incidents are not delayed by teams debating who should handle them. Development teams know their post-release responsibilities; operations teams know when to intervene and whom to contact; dependency teams know how to coordinate. Handover thus becomes an informed transfer of responsibility rather than merely sending a notification that the service is live in production.

### Protecting user experience and business goals

SLOs connect technical quality with user experience. Readiness assessment confirms the team knows how to measure availability, latency, and error rates for critical flows, while having alerts when quality degrades. This allows the organization to react before a minor issue escalates into a major incident or breaches service commitments.

### Verifying load capacity and recovery capability

A service that runs stably in a test environment can run into trouble when traffic grows, datasets expand, or an external dependency slows down. Load testing, limit verification, failover testing, and restore testing provide evidence of system behavior under adverse conditions. These results clarify headroom, bottlenecks, and whether recovery times are realistic.

### Speeding up incident resolution and reducing reliance on individuals

Well-prepared dashboards, logs, traces, and runbooks help on-call engineers isolate issues faster. Escalation processes and drills enable newer team members to participate in resolution without relying entirely on the memory of an engineer who built the system. The organization also retains knowledge after incidents through documentation and improvement actions.

### Making deployment decisions transparent

An ORR brings risks, evidence, and remaining open actions into a single discussion among stakeholders. Decision-makers can clearly see which criteria are met, which are missing, potential impact, and who owns remediation. If a residual risk is accepted, that decision must be documented with its rationale, approver, and review deadline.

## 3. How does an Operational Readiness Review (ORR) work?

An ORR is a structured review activity to confirm a service meets agreed operational criteria. Participants typically include the service-owning team, operations or SRE representatives, security, platform, and teams managing critical dependencies. Exact participants vary by architecture and risk level.

A typical ORR process consists of five steps:

1. **Define scope and criticality.** Clarify the service, business flows to protect, affected users, processed data, dependencies, and impact level if the service is disrupted.
2. **Prepare evidence.** Gather architecture diagrams, ownership details, SLIs/SLOs, dashboards, alert rules, load test results, backup/restore documentation, runbooks, and release plans.
3. **Review each criterion.** Compare evidence against agreed criteria. Clearly document gaps, risks, impact, and required additions; avoid marking items as passed just because a document exists.
4. **Make a decision.** Select a status matching the evidence and risk level. Record the decision-maker, rationale, deployment conditions, and open actions.
5. **Track and hand over.** Assign each action to an accountable team or owner, set due dates, verify on-call coverage and access permissions, and update review results when needed.

The decision flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Define scope and risk"] --> B["Collect evidence"]
    B --> C["Review readiness"]
    C --> D{"Are operational criteria met?"}
    D -->|"Met"| E["Ready: approve deployment as planned"]
    D -->|"Gaps remain but acceptable"| F["Ready with actions: record conditions, owner, and due date"]
    D -->|"Critical blockers exist"| G["Not ready: remediate and re-review"]
    F --> H["Track actions"]
    H --> C
    G --> H
    E --> I["Handover and post-release monitoring"]
~~~

### Decisions must come with clear conditions

Three statuses can be used to communicate ORR outcomes:

| Status | Meaning | How to handle |
|---|---|---|
| **Ready** | Critical criteria have supporting evidence | Can deploy as planned and maintain post-release monitoring |
| **Ready with actions** | Gaps remain with acceptable risk and existing controls | Clearly record action, owner, due date, risk accepter, and conditions to complete |
| **Not ready** | Blockers exist preventing safe support or recovery of the service | Defer the relevant deployment, resolve blockers, and re-review the required sections |

Ready with actions should not be used to legitimize a severe risk. For instance, having no accountable team or no way to receive and handle critical alerts is usually a blocker. A lower-impact documentation omission can be conditionally accepted if an owner, deadline, and interim risk controls are clearly defined.

## 4. Example: evaluating a payment API before release

Suppose a team is preparing to launch a new payment API into production. Functional tests all pass, but the ORR uncovers several questions lacking evidence:

| ORR question | Evidence to inspect | If evidence is missing |
|---|---|---|
| Which team is responsible when payments fail outside business hours? | Ownership, on-call schedule, and escalation path | Cannot confirm incidents will be acknowledged in time |
| How do we detect when users cannot complete payments? | SLI for transaction success rate, dashboards, and alerts | May only discover issues when customers report them |
| Can the system handle peak traffic? | Load test results and connection limits to dependencies | Bottlenecks and headroom are unknown |
| What happens if the payment provider is slow or unresponsive? | Timeouts, bounded retries, uncertain-state handling, and runbooks | Risk of holding requests too long or processing duplicate transactions |
| How do we recover if a release causes errors? | Rollback plan, data compatibility checks, and trigger criteria | Rollback may be unsafe or not fast enough |
| How do we restore data if recovery is needed? | Restore procedure and test results | Backups exist but recoverability is unproven |

The team can fill evidence gaps by verifying on-call schedules, running transaction flows under expected load, drilling dependency timeout scenarios, verifying retry behavior, and testing the restore procedure. If a critical criterion remains unproven, the ORR must record it as a risk or blocker rather than assuming the system will behave as expected.

Target numbers such as transaction success rate, latency, or recovery time must be determined by business requirements and service characteristics. Values suitable for an internal API may be insufficient for a payment flow or a high-customer-impact service.

## 5. What makes readiness evidence reliable?

An answer such as "already configured" or "the team is prepared" is not enough to prove readiness. Evidence should have the following characteristics:

- **Specific:** clearly identifies the service, environment, processing flow, and tested conditions.
- **Verifiable:** ORR participants can open dashboards, queries, test results, or source documents to confirm.
- **Current:** reflects the version of architecture, configuration, and processes about to be deployed to production.
- **Tested in practice:** critical operations such as rollback, failover, restore, and escalation have been drilled or verified in an appropriate environment.
- **Owned:** every gap and follow-up action has an owner and a due date.

For example, backup documentation only proves a procedure has been written down. A successful restore result with recorded data and duration provides the organization with evidence of recoverability. Similarly, creating an alert rule does not prove the on-call engineer will receive the alert; routing, access permissions, and actual response must also be verified.

## 6. Common misconceptions

**"The application runs, so it is ready."** Running only proves part of the behavior under tested conditions. Readiness also covers monitoring, support, load capacity, error handling, and recovery.

**"Having dashboards means sufficient observability."** Dashboards without metrics tied to user experience, data lacking context, or nobody monitoring them will not support effective incident handling.

**"Having backups means data is safe."** Backups must be protected, have appropriate retention periods, and be tested for restoration. A backup that cannot be restored does not meet recovery objectives.

**"If a runbook is written, it definitely works."** Runbooks can become outdated, lack access permissions, or omit a dependency. They need practical testing and updates after changes.

**"ORR is a form to request approval."** The form is just a recording medium. The value of an ORR lies in evidence quality, risk discussion, clear decisions, and post-review action tracking.

**"Passing ORR means there will be no incidents."** No process eliminates failures entirely. Readiness increases the ability to detect, respond, and recover, while helping the organization understand and accept residual risk.

## 7. Readiness is a capability to maintain

Operational readiness does not end on release day. Architecture, traffic, dependencies, on-call personnel, SLOs, and business requirements can all change. A previously ready service can become unsafe if runbooks go unmaintained, alerts become inaccurate, or traffic exceeds initial assumptions.

Readiness should be re-evaluated when significant changes occur, such as:

- Changes to architecture, deployment platform, or critical data flows.
- Adding external dependencies or changing providers.
- Sharp traffic increases, expanding service regions, or changes in service criticality.
- Changes to SLOs, security requirements, retention policies, or recovery targets.
- A major incident occurring or gaps discovered during a drill.

After release, the team continues monitoring SLIs/SLOs, alerts, error budgets, incidents, and actions committed during the ORR. That information feeds directly into the next evaluation.

## Conclusion

A service is operationally ready when the owning team can take clear accountability, measure service quality, detect issues, handle incidents, and recover using verified methods. Pre-production readiness assessment finds gaps before they affect users, while establishing a transparent basis for deployment and handover decisions.

An ORR is meaningful when every conclusion is backed by evidence, every risk has an owner, and every deployment condition is clearly recorded. This is the foundation for operating services in a controlled manner throughout their lifecycle, rather than focusing solely on deployment time.
