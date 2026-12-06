# Distinguishing runnable software from a sustainably operable service

An application that starts successfully, returns HTTP 200, and passes its functional test suite can still cause severe disruption when deployed to production. The database may exhaust connections under high load, queues may build up without anyone receiving an alert, certificates may expire, or the development team may not know whom to contact when the service fails at midnight.

That is the gap between **runnable software** and a **sustainably operable service**. The first state primarily proves that a software version works under tested conditions. The second state proves the organization can deploy, observe, support, change, and recover the service under real production conditions.

In Operational Readiness, the core question is not just "Does the application run?" but also "When load, errors, changes, or incidents happen, who will notice, decide, and recover the service; do they have sufficient information and tools to do so?" An Operational Readiness Review (ORR) gathers evidence to answer this question before release or service handover.

## 1. "Runnable" and "operable" are two different levels

A single successful startup confirms only a tiny slice of the system. It does not prove the system handles peak load, keeps working when a dependency slows down, recovers after losing a deployment zone, or has someone accountable when an alert fires.

| Aspect | Runnable software | Sustainably operable service |
|---|---|---|
| Startup and functionality | Process starts; main flows work in test environments | Appropriate health checks exist; failure behavior is defined; deployments are repeatable |
| Accountability | Development team knows the codebase | Clear service owner, operations team, on-call schedule, and escalation path |
| Reliability | Runs successfully in a single test | SLIs/SLOs, tracking data, and policies for handling reliability degradation |
| Capacity | Works with sample data and load | Expected load, resource limits, bottlenecks, and scaling plans have been tested |
| Observability | Has logs or a health endpoint | Metrics, logs, traces, dashboards, and alerts tied to user impact |
| Incidents | Developers can debug manually | On-call responders have runbooks, access permissions, coordination procedures, and recovery capability |
| Changes | Can deploy a new version | Rollout/rollback strategies, migration management, and risk controls are in place |
| Recovery | Can restart the application | Tested backups/restores, RTO/RPO, and plans for wide-scale failures |

Therefore, "production-ready" does not mean the service will never fail. It means risks are understood, ownership is assigned, detection mechanisms exist, and the team can respond, mitigate impact, and recover within agreed limits.

## 2. Evaluate the entire service, not just one application

A production service is a system comprising software, infrastructure, data, dependencies, people, and processes. An API may work well on its own yet still depend on a database managed by another team, external providers, message queues, identity systems, or customer support workflows.

When assessing readiness, define the service boundary and the critical flows users actually experience. For each flow, identify:

- Which users or systems depend on that flow?
- Which components fall within the team's boundary of responsibility?
- Which dependencies could cause the flow to fail or slow down?
- What will the impact be if each component fails, overloads, or becomes unreachable?
- Who has authority to decide on feature degradation, halting a rollout, or rolling back a version?

The scope of evaluation should reflect the risk of the release. A low-impact UI change may require different evidence than a payment, authentication, or critical data-processing service. However, every service needs an owner, observability, and an appropriate incident-handling path.

## 3. Ownership and operational accountability

Sustainable operations are impossible without identifying who is accountable. A generic team name or a chat channel does not replace clear accountability.

Minimum ownership details should answer:

- **Service owner:** the person or role ultimately accountable for the service's objectives, risks, and lifecycle.
- **Technical owner:** the team that understands the architecture, codebase, and configuration and can fix bugs.
- **Operations/on-call owner:** the team or on-call schedule receiving alerts and coordinating initial response.
- **Dependency owner:** points of contact for critical dependent systems, with contact details when incidents cross team boundaries.
- **Business/support contact:** point of contact for assessing customer impact, communicating status, and handling support requests.

These roles may be covered by the same team in small organizations, but responsibilities must still be documented explicitly. A service profile should list the service name, environment, owner, contact channels, on-call schedule, dependencies, dashboards, runbooks, repositories, deployment process, and links to related documentation.

On-call schedules must have coverage across the entire window the service is committed to support. Escalation paths must be defined for when the primary responder does not answer, when errors involve a dependency, or when management decision authority is needed. Before handover, verify that recipients have actual access to required systems; a list of names without access permissions will not help resolve an incident.

## 4. Defining reliability with SLIs and SLOs

Operational Readiness requires a consistent way to measure how well the service is performing. Three commonly used concepts are:

- **SLI (Service Level Indicator):** a metric measuring an aspect of quality experienced by users, such as successful request rate, latency, or data freshness.
- **SLO (Service Level Objective):** an internal target for an SLI over a defined time period.
- **SLA (Service Level Agreement):** a service commitment to customers or consumers, typically specifying scope and consequences when unmet.

An SLI needs a clear measurement definition. For example, "availability" must specify which requests are counted, which are excluded, where measurement occurs, and where data comes from. If dashboards, reports, and operations teams use different calculation methods, SLOs cannot provide a reliable basis for decisions.

| Service or flow type | Usable SLIs | Details to clarify |
|---|---|---|
| Synchronous API | Successful request ratio; ratio of requests completing under a latency threshold | Which error codes count, whether p95/p99 or threshold ratio is measured, which traffic is excluded |
| Background processing | Job completion rate; age of oldest job in queue | When timing starts, how retries and dead-letter queues are handled |
| Data synchronization | Data lag or freshness; ratio of records synced on time | Data source, allowable delay, and how missing data is detected |
| Storage service | Read/write operation success rate; data durability by design | Data scope, observed errors, and recovery verification mechanisms |

SLOs must tie to user needs and technical capability. Do not pick a number simply because another service uses it. Targets must specify measurement windows, data sources, calculation formulas, and owners.

**Error budget** is the allowable amount of error or disruption corresponding to the SLO within a measurement window. For example, if a service sets a target of 99.9% valid requests succeeding per month, the remaining budget is 0.1%. The team can use this budget to balance release velocity with reliability. When the budget is consumed rapidly, agreed policies may require reducing release risk, prioritizing reliability fixes, or pausing non-essential changes.

Before putting a service into production, the team must prove that SLIs are measurable, SLOs have an accountable monitor, and action rules exist when targets are threatened. If historical data is insufficient, explicitly document that this is an initial target, how data will be collected, and when it will be reviewed.

## 5. System capacity and fault tolerance

Functional tests typically run with small datasets and low load. Production can bring traffic spikes, growing datasets, different query distributions, high concurrency, and dependencies with their own limits. Therefore, readiness must include evidence of system capacity and limits.

Capacity assessment should cover:

1. **Expected load:** average, peak, and burst traffic, concurrent users, data size, and growth rate.
2. **Load testing:** running workloads close to reality, measuring throughput, latency, error rate, CPU, memory, connection pools, I/O, and queue depth.
3. **Limits:** identifying thresholds for databases, external APIs, quotas, thread pools, file descriptors, storage, and shared resources.
4. **Headroom:** maintaining enough spare capacity to handle fluctuations and partial system failures; specifying conditions to scale or shed load.
5. **Degradation model:** defining behavior when dependencies slow down, time out, drop connections, or return continuous errors.

Fault tolerance must be designed intentionally. Timeouts prevent a request from waiting indefinitely. Bounded retries with backoff and jitter reduce pressure while a dependency recovers. Idempotency ensures safe handling when an operation may be resent. Circuit breakers, bulkheads, rate limiting, and load shedding can prevent failures from cascading across components. Unbounded retries or synchronized retries can trigger a retry storm and bring down a weakened system even faster.

For asynchronous processing, monitor queue depth, age of the oldest message, consumption rate, retry counts, and dead-letter queues. A worker that still returns healthy checks while its queue grows continuously cannot be considered a healthy service.

Data and disaster recovery plans require concrete targets:

- **RTO (Recovery Time Objective):** the target maximum time to restore the service after an incident.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, typically expressed as a time interval of data.

Backups are only initial evidence. The team must test restoration, verify data integrity, measure recovery time, and document required steps. If data migrations are involved, evaluate compatibility between old and new versions, migration duration, progress monitoring, and handling plans if migration fails.

## 6. Observability and actionable alerting

Observability enables operators to infer the internal state of a system from data it emits. Three signal sources commonly work together:

- **Metrics:** time-series numerical data such as request rate, latency, error rate, CPU, memory, queue depth, and connection usage.
- **Logs:** contextual events with timestamps, severity levels, service/version, and correlation IDs to trace a single request.
- **Traces:** the path of a request across multiple services or dependencies, helping pinpoint where latency or errors arise.

Dashboards should display the health of critical user flows and essential operational signals. Four commonly useful signal groups are latency, traffic, errors, and saturation. Not every infrastructure metric reflects user experience; technical metrics must be combined with service SLIs.

A good alert answers: what is abnormal, impact severity, who should receive it, what to do first, and which document guides remediation. Alerts should tie to symptoms or error budget burn rates, with appropriate thresholds and evaluation windows to avoid firing on brief noise. Informational alerts can be routed to dashboards or tracking channels instead of waking up on-call engineers.

Before release, test the end-to-end alerting path: the signal is emitted, the rule triggers, notification reaches the right person, the recipient can open dashboards and runbooks, and then acknowledge or escalate. Each alert needs an owner, and there should be a plan for when the notification system itself fails.

Logs, metrics, and traces must avoid recording secrets, tokens, credentials, or unnecessary personal data. Access permissions and telemetry retention periods must also align with security and operational requirements.

## 7. Runbooks and incident response capability

Runbooks turn operational knowledge into instructions that on-call engineers can follow under pressure. A useful runbook typically includes:

- Symptoms and alerts leading to the document.
- Potential user impact and how to determine blast radius.
- Dashboards, log queries, and traces to inspect.
- Ordered diagnostic steps with expected outcomes.
- Safe mitigation actions, halt conditions, and rollback steps if applicable.
- How to contact the owner or dependency owner and escalation criteria.
- Criteria to confirm service recovery, plus post-recovery monitoring steps.

Steps that modify data or affect users must explicitly state required permissions and execution conditions. Do not embed passwords, tokens, or access secrets directly in runbooks.

The incident response process must define severity classification, the incident coordinator, technical responders, and communication leads. During major incidents, an Incident Commander helps coordinate decisions and keep the response team focused; a communications lead updates stakeholders on an agreed cadence. Incident logs should record timestamps, impact, decisions, actions, and outcomes to support handovers and post-incident analysis.

Runbooks must be rehearsed. A document never used by on-call responders may lack access permissions, have outdated commands, or miss a critical dependency. Tabletop exercises, failover drills, or controlled recovery tests help reveal such gaps before a real incident occurs.

## 8. Deployment, change management, and security

An operationally ready service needs processes for introducing changes into production and handling failures caused by changes. Processes should clarify approvers, preconditions, rollout monitoring, halt criteria, and rollback methods.

Canary or progressive delivery limits blast radius during release. Blue-green deployments can support switching between two environments if infrastructure and data permit. Feature flags allow disabling a risky feature without redeploying, though flags must have owners and cleanup plans. Rollback must be checked against data migrations: is the old version still compatible with the new schema, and is any data irreversible?

Security requirements are also part of operability:

- Production access follows least-privilege principles, with provisioning and revocation processes.
- Secrets are stored and rotated via proper secret management mechanisms, never embedded in source code or logs.
- Mechanisms exist to update patches, vulnerable dependencies, and certificates before they impact the service.
- Sensitive operations have audit trails and accountable reviewers.
- Data is classified, protected, retained, and deleted per applicable requirements.

The team must know who is authorized to perform production actions, how emergency access is controlled, and how access is verified after handover. Emergency procedures must leave an audit trail and be reviewed after use.

## 9. Conducting an evidence-based Operational Readiness Review

An ORR is a structured evaluation session to determine whether a service is ready for a specific release or handover scope. It is not a meeting to merely read through a checklist. Every conclusion must be tied to verifiable evidence, an owner, and an update timestamp.

### Preparation before the review

The service owner defines the release scope, critical user flows, changes compared to the previous version, and notable risks. The team prepares relevant documents and evidence, such as:

- Architecture diagrams, service boundaries, and dependencies.
- List of owners, on-call schedules, escalation paths, and support channels.
- SLI/SLO definitions, dashboards, and test or operational data.
- Load test results, capacity limits, and scaling plans.
- Alert configurations, notification test results, and runbooks.
- Deployment, rollback, migration, and change management plans.
- Backup/restore test results, RTO/RPO, and incident drills if applicable.
- Security assessments, access permissions, and open risks.

Each piece of evidence should indicate scope, execution date, accountable owner, and a link to the original source. Screenshots without context or a statement saying "tested" are usually insufficient for evaluation. Reviewers need access to source data or re-verifiable results.

### Review contents

An ORR session can follow this sequence:

1. **Confirm scope:** version, environment, user flows, consumer groups, and service criticality.
2. **Confirm ownership:** who is accountable, who is on call, how to contact, and how to escalate.
3. **Evaluate reliability:** SLIs/SLOs, dashboards, alerts, error budgets, and known risks.
4. **Evaluate capacity and recovery:** load results, limits, dependencies, backup/restore, and degradation plans.
5. **Evaluate operations:** runbooks, incident response, access permissions, deployment, rollback, and support.
6. **Record decisions:** open issues, impact level, mitigations, owners, and due dates.

| Assessment domain | Questions to answer | Examples of evidence |
|---|---|---|
| Ownership | Is there an accountable owner and an active on-call schedule? | Service catalog, roster, escalation test |
| SLIs/SLOs | Can user-experienced quality be measured? | SLI/SLO definitions, dashboards, and data |
| Capacity | Can the service handle expected load and are its limits known? | Load tests, capacity estimates, quotas, and headroom |
| Observability | Can on-call responders detect failures and determine scope? | Metrics, logs, traces, dashboards, alert tests |
| Incident response | Can issues be mitigated and recovered following a process? | Runbooks, incident roles, drills |
| Change/release | Can changes be released safely and halted or rolled back when needed? | Release plan, rollback evidence, migration plan |
| Recovery/security | Are data, access permissions, and recovery operations controlled? | Restore tests, RTO/RPO, access reviews, audits |

### Post-review decisions

Outcomes must clearly express the conditions for release:

- **Go:** evidence meets the requirements of the evaluated scope; remaining risks are within acceptable levels.
- **Conditional Go:** release is allowed once specific conditions are met or temporary controls approved by an authorized person are in place. Each condition must have an owner, due date, and verification method.
- **No-Go:** essential capabilities are missing or unacceptable risks remain, such as having no on-call responder, inability to detect severe failures, lack of a suitable data recovery plan, or no safe rollback method.

"Conditional Go" should not be used to defer critical issues indefinitely. If a risk is accepted, the decision must record who accepted it, why, under what scope, what mitigations exist, and when it will be reviewed again. Once conditions are fulfilled, verify the evidence and update the decision.

An ORR can be reconvened when architecture changes significantly, ownership transfers, critical dependencies change, scale expands, or after an incident reveals operational assumptions no longer hold. Review depth should be proportional to the scale of change and potential impact.

## 10. Example: an ordering API returns HTTP 200 but is not ready

Suppose an ordering API deploys successfully to staging. The health endpoint returns 200, and order-creation tests all pass. However, as the team prepares for ORR, they discover:

- There is no formal on-call schedule; database error alerts go only to a development team channel.
- Dashboards track request rate and CPU, but lack order-creation success rate or p95 latency.
- Database connection pools have not been tested at expected peak load.
- When the payment service is slow, the API retries multiple times without consistent limits.
- Runbooks do not explain how to determine whether an order was created when a response timed out.
- Database backups are configured, but there is no restore evidence or measured recovery time.

Functionally, the application is running. Operationally, the team cannot reliably tell whether customers can place orders, on-call responders lack clear handling paths, and a slow dependency could trigger cascading load. The ORR should therefore issue a **No-Go** for full release.

The team can address these gaps by establishing ownership and an on-call schedule, adding SLIs for the order-creation flow, running load tests and checking connection limits, designing controlled retries with idempotency keys, writing runbooks to look up order state, and conducting a restore test. Only after re-inspecting this evidence does the ORR have grounds to reconsider a release decision.

This example illustrates that readiness depends on the ability to protect user experience when the system operates outside ideal conditions. A green endpoint cannot represent the overall health of a service.

## 11. Common mistakes

- **Equating health checks with readiness:** health checks may only confirm that a process is alive. Distinguish liveness, readiness, and metrics reflecting service quality.
- **Measuring too many metrics while missing user metrics:** dozens of infrastructure dashboards do not replace SLIs for critical flows.
- **Alerts without recipients:** alerts must have an owner, routing channel, severity level, and handling instructions.
- **Runbooks existing only on paper:** access permissions must be checked and runbooks rehearsed with actual on-call responders.
- **Having backups without testing restores:** recoverability cannot be concluded without verifying restored data and recovery duration.
- **Failing to identify dependencies:** outages in external systems can render a service unavailable even when its own source code has not changed.
- **Accepting risks without expiration:** open issues need an owner, due date, mitigation, and closure criteria.
- **Treating ORR as a one-time formality:** readiness evolves alongside architecture, traffic, teams, and dependencies; evidence must be maintained.

## 12. Practical criteria to conclude a service is operable

Before release or handover, the team should be able to demonstrate the following:

1. An owner, on-call responders, and escalation path are identifiable throughout the service's support window.
2. Critical user flows, dependencies, and the impact when each component fails can be described.
3. Clear SLIs/SLOs, reliable data sources, and action rules for target degradation are in place.
4. Evidence exists regarding load, limits, headroom, and behavior when dependencies slow down or disconnect.
5. Dashboards, logs, traces, and alerts enable on-call responders to detect and isolate issues.
6. Verified runbooks, an incident response process, and required access permissions are ready.
7. Safe mechanisms exist to deploy, halt rollouts, roll back, and handle migrations.
8. Backup/restore plans, appropriate RTO/RPO, and tested recovery evidence are available.
9. Open risks are documented, assigned, and have clear acceptance decisions.

When this evidence exists and has been reviewed by accountable parties, the team can make deployment decisions based on actual risk. The goal of Operational Readiness is to ensure a service is handed over with the accountability, signals, processes, and recovery capability needed to keep serving users after release day.
