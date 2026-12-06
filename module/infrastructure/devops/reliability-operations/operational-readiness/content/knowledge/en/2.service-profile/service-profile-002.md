# Scoping Components Under the Team's Operational Responsibility

In an Operational Readiness Review (ORR), one question must be answered clearly: **when a component in a production service fails, which team holds operational responsibility and which team provides support?** The answer cannot rely solely on who wrote the source code. A service also includes background processes, databases, queues, configurations, deployment infrastructure, observability systems, and dependent services. Each component needs an owner suited to the actual operational work that component demands.

Scoping operational responsibility helps the team know what to monitor, which alerts to receive, what access permissions they need, which runbooks to prepare, and who to coordinate with during an incident. The outcome of this lesson is a component inventory and a responsibility matrix clear enough to include in the service profile and use as evidence in an ORR.

## 1. Distinguishing service boundaries from responsibility boundaries

**Service boundaries** describe what constitutes the service and the path of a request: entry points, applications, background processes, data, integrations, and the hosting platform. This boundary answers "which components make up the service?"

**Operational responsibility boundaries** define which team is responsible for each activity in the production lifecycle: deployment, configuration, monitoring, alert handling, incident response, recovery, security, and capacity management. This boundary answers "who must act when operating that component?"

The two boundaries are related but do not necessarily overlap. The development team may own the code and behavior of an API, while the platform team operates the Kubernetes cluster where the API runs. For a managed database, the data team may own the database service and backups, while the application team owns the schema, queries, and application compatibility. Record each party's work explicitly instead of assigning an entire component to one team by name alone.

A component is considered to have an operational owner when you can identify:

- The team ultimately accountable when the component affects production.
- The on-call person or channel receiving alerts and taking incidents.
- The activities that team performs, along with work handed off to other teams.
- The access permissions, tools, and documentation needed to carry out responsibilities.
- Coordination contacts and escalation procedures when an issue exceeds their scope.

## 2. Principles for defining ownership

### Every responsibility must have one accountable owner

Multiple teams may participate in handling an issue, but each activity needs one ultimately accountable team or role (Accountable). Saying "teams share responsibility" is insufficient for routing alerts or making decisions during an incident. If multiple parties are involved, state clearly who coordinates, who executes, and who is consulted.

### Assign responsibility based on operational work

Do not infer ownership solely from repository names, org charts, or who originally created the component. Check who has the capability and authority to deploy, modify configuration, view telemetry, restore data, handle errors, and engage support. If a team is assigned responsibility without the necessary access or capability, that boundary is not viable.

### Separate service responsibility from platform responsibility

The service-owning team is typically responsible for application behavior, transaction completion, business errors, service SLIs/SLOs, and how the application reacts when dependencies fail. The platform team is typically responsible for the operability of shared platforms such as compute clusters, networking, deployment systems, or telemetry services. Actual scope depends on the organizational model; what matters is documenting the agreement between both sides.

### External dependencies still need an internal owner

A vendor may operate an external system, but the service-owning team must still manage the integration: support contact info, timeouts, retries, usage limits, error tracking, degraded-mode fallbacks, and communication during vendor outages. Never leave a critical dependency on a diagram without an internal team tracking its impact.

### Ownership must be maintained as the service evolves

Adding workers, migrating databases, switching vendors, or moving workloads to a new platform can all shift responsibilities. The inventory must be updated during architectural change processes and prior to every major operational handover.

## 3. Inventorying all components involved in production

Start from an actual usage flow and trace the request path to completion. Do not just read a list of repositories: one repository can produce multiple workloads, and one workload can depend on multiple independently managed services.

| Component category | Examples to inventory | Operational questions |
|---|---|---|
| Entry points | DNS, CDN, WAF, load balancer, ingress, API gateway | Who manages routing, certificates, rate limits, and edge error handling? |
| Application components | API, web app, service, co-deployed libraries | Who releases versions, handles application errors, and owns service SLOs? |
| Background processes | Worker, consumer, scheduler, cron job | Who monitors backlog, retries, dead-letter queues, schedules, and stuck jobs? |
| Data and state | Database, object storage, cache, search index | Who manages schema, capacity, backups, restores, consistency, and data lifecycle? |
| Asynchronous messaging | Message broker, queue, event bus, topic | Who operates the broker; who owns producers, consumers, ordering, and poison-message handling? |
| Runtime platform | Kubernetes, VM, container runtime, service mesh | Who manages clusters, nodes, schedulers, policies, upgrades, and platform capacity? |
| Configuration and secrets | Environment variables, feature flags, secrets, certificates | Who approves changes, grants permissions, rotates secrets, and handles misconfigurations? |
| Software delivery | Repository, CI/CD, artifact registry, deployment pipeline | Who maintains pipelines, release permissions, rollbacks, and artifact integrity? |
| Observability and alerting | Logs, metrics, traces, dashboards, alert rules | Who ensures signals exist, thresholds are meaningful, and alerts reach the right on-call? |
| Security and continuity | IAM, audit logs, backup, restore, disaster recovery | Who handles access permissions, patches, restore testing, and recovery plans? |
| External dependencies | Payment API, email/SMS provider, SaaS, partner services | Who monitors status, manages support contracts, and triggers fallback plans? |

For each component, record at least its name and function, environment or workload using it, criticality, owning team, supporting teams, and links to evidence. If a component has multiple independently operated parts, split them into separate entries. For example, "message broker" and "service consumer" should not be merged if they are operated by two different teams.

### Trace both synchronous and asynchronous flows

An API may return success after writing an event to a queue, while a worker processes the event minutes later. If you only inventory the API, the team will miss the worker, queue, dead-letter queue, and message replay mechanisms. Similarly, a request may traverse CDN, WAF, ingress, and API gateway before reaching the application. These intermediaries may belong to other operations teams and can all cause disruptions.

Examine both normal paths and failure paths: timeouts, retries, failover, regional switchover, event replay, rollbacks, and data recovery. Components that only appear in failure scenarios still need to be recorded if they affect recoverability.

## 4. Classifying ownership models

Each component can be classified under one of the following four models to avoid confusing "service ownership" with "direct infrastructure operation."

| Model | Meaning | Example |
|---|---|---|
| Service team operates directly | The team owns both component behavior and assigned production operations | Application team manages API, workers, app config, and business error alerts |
| Service team owns, platform team operates | The service team is accountable for workload outcomes; the platform team operates the shared infrastructure layer | Application team owns deployment and API SLOs; platform team manages Kubernetes cluster |
| Dedicated team operates shared component | A platform, data, or security team owns the shared service; the application team manages integration and consumption | Data team operates database service; application team manages schema and queries |
| External vendor | The vendor operates the system; an internal team still owns integration risk and coordination | Vendor operates payment API; internal payments team monitors errors, timeouts, and degradation plans |

If a model has not yet been determined, mark the status as "unowned" and treat it as a readiness gap. Never arbitrarily assign a team just because that team sits closest to the component.

## 5. Building an activity-based responsibility matrix

The component list tells you what makes up the service; the responsibility matrix tells you who does what. Use RACI or an equivalent responsibility table:

- **R — Responsible:** directly performs the work.
- **A — Accountable:** ultimately accountable and ensures the work is completed. Each activity should have exactly one A.
- **C — Consulted:** consulted before or during execution.
- **I — Informed:** notified of results or changes.

The example below illustrates an order service running on Kubernetes, using PostgreSQL and a queue. Team names are illustrative; when applying this, replace them with your organization's actual teams and roles.

| Activity | Order Service Team | Platform Team | Data Team | Boundary Notes |
|---|---:|---:|---:|---|
| Fix business bugs in API and worker | A/R | I | C | Service team owns application behavior |
| Release application versions | A/R | C | I | Platform team supports deployment mechanisms if needed |
| Operate Kubernetes cluster and nodes | I | A/R | I | Service team still monitors workload health |
| Manage schema and migrations | A/R | I | C | Coordinate with data team to avoid impacting shared systems |
| Back up and restore PostgreSQL service | I | I | A/R | Service team must know RPO/RTO and verify app recovery capability |
| Monitor backlog and handle failed messages | A/R | C | I | Service team owns consumer logic; broker owner assists with platform incidents |
| Monitor shared broker health | I | A/R | I | If there is a dedicated messaging team, replace platform role with that team |
| Alert on API SLOs and order flow | A/R | C | C | Alerts must route to the service team's on-call schedule |
| Upgrade shared telemetry system | I | A/R | I | Service team still maintains its own dashboards and alert rules |
| Respond to service-wide incidents | A/R | R/C | R/C | Service team coordinates; specialist teams handle parts within their scope |

This matrix does not replace the incident response process. It helps teams agree beforehand on who coordinates, who operates on components, and who needs to be notified. If the organization has a dedicated incident commander, document that role in the incident process and link to it from the matrix.

## 6. Example: defining boundaries for an order service

Suppose the ordering flow consists of an API receiving requests, PostgreSQL storing orders, a queue publishing events, and a worker sending details to a payment provider. The responsibility map can be described as follows:

| Component | Operational Owner | Service Team's Work | Coordinating Parties |
|---|---|---|---|
| Order API and worker | Order Service Team | Releases, error monitoring, retry handling, maintaining runbooks and SLOs | Platform team supporting runtime |
| Kubernetes cluster | Platform Team | Monitors pod status, resource requests/limits, and workload impact | Platform team handles nodes and cluster |
| PostgreSQL service | Data Team | Manages schema, migrations, queries, and compatibility checks | Data team handles backups, restores, and database operations |
| Shared queue | Platform or Messaging Team | Manages consumers, idempotency, retry policy, and dead-letter handling | Broker owner handles capacity and broker health |
| Payment API | External vendor; service team is internal contact | Monitors error rates, timeouts, rate limits, fallbacks, and engages support | Vendor handles incidents on their side |
| Order flow dashboards and alert rules | Order Service Team | Defines signals, thresholds, alert routing, and updates runbooks | Platform team operates telemetry collection system |

Suppose the queue backlog grows rapidly and orders are processed slowly. The service team receives an alert from the order processing latency SLI and checks consumer throughput, application errors, and the dead-letter queue. If metrics show the broker is unavailable, the service team escalates the incident to the broker owner via the agreed channel while continuing to coordinate customer impact and checking worker recovery capability. Thus, boundaries are defined per layer of work, while incidents still have one clear coordinating owner.

## 7. Documenting ownership into a verifiable profile

Do not let the matrix exist only in someone's personal notes. The service profile should include a searchable inventory with at least the following fields:

| Field | Information to record |
|---|---|
| Component ID and name | Stable name for linking with diagrams, alerts, and tickets |
| Role in the service | What the component does and which flows use it |
| Environment and criticality | Production/staging, deployment region, failure impact level |
| Operational owner | Ultimately accountable team |
| Responsible contacts | On-call channel, support team, and escalation path |
| Scope of responsibility | Deployment, configuration, monitoring, response, recovery, security, or capacity |
| Dependencies and interfaces | Upstream/downstream components, APIs, or relevant operational agreements |
| Evidence | Repository, pipeline, dashboard, alerts, runbook, on-call schedule, backup/restore docs |
| Confirmation date and confirmer | When teams agreed on ownership |

Evidence must be accessible during an incident. A team name in a table is not enough without an active on-call schedule, contact channel, or escalation procedure. A runbook is also insufficient if the assigned team lacks permissions to execute its steps.

During an ORR, the profile can be cross-checked against these sources:

- Service catalog or service profile: service name, owner, criticality, and support channels.
- Architecture diagrams and dependency maps: workloads, data flows, integrations, and shared components.
- Repositories and pipelines: code-maintaining teams, release permissions, rollback procedures.
- Dashboards and alert rules: operational signals, alert recipients, and runbook links.
- Runbooks and on-call schedules: remediation steps, access permissions, on-call responders, and escalation paths.
- Data records: backup policies, restore test results, RPO/RTO, and responsible owners.
- Vendor contracts or documentation: SLAs, support channels, service limits, and plans for vendor outages.

## 8. How to run an ownership confirmation session

A short review session with relevant teams can follow this sequence:

1. **Select a critical business flow.** Start from a user action and trace requests, data, events, and dependencies until completion.
2. **Cross-check against production.** Inspect actually deployed workloads, jobs, resources, and services; update components missing from diagrams.
3. **Split components by operational unit.** Separate parts that have different owners, on-call schedules, change procedures, or recovery mechanisms.
4. **Assign owners per activity.** Ask who releases, who receives alerts, who troubleshoots, who restores, and who escalates. Record one Accountable owner for each activity.
5. **Verify execution capability.** Confirm the team has appropriate access, tools, runbooks, and on-call coverage. Test a sample alert or run a handover drill if needed.
6. **Resolve gaps.** Document missing owners, overlapping responsibilities, unowned dependencies, and decisions requiring management sign-off.
7. **Confirm and update the profile.** Team representatives confirm scope; update the service catalog, diagrams, matrix, and evidence links.

During the review session, ask scenario-based questions rather than just "which team owns this component?":

- When the API returns 5xx errors, who receives the first alert and who has permission to roll back?
- When workers stop consuming from the queue, who checks the consumer and who checks the broker?
- When the database runs out of storage, who scales resources and who addresses the data or queries driving growth?
- When a secret expires, who gets notified, who rotates it, and who confirms the application picked up the new secret?
- When an external vendor has an outage, who activates the fallback and who updates stakeholders?
- When data recovery is needed, who performs the restore, who validates business correctness, and who authorizes bringing the service back online?

These questions uncover gaps between ownership on paper and actual ability to act.

## 9. Completion criteria and gaps that must be addressed

Ownership scoping can be considered ready for ORR when:

- All components affecting production appear in the inventory and dependency map.
- Every component has an operational owner or a clear description of the external owner plus an internal contact managing the dependency.
- Critical activities have one Accountable owner; responsible, consulted, and informed roles are clear.
- Alert-receiving teams have appropriate on-call schedules, contact channels, access permissions, and runbooks.
- Responsibilities among service teams, platform teams, and specialist teams have no unresolved gaps or overlaps.
- Evidence exists to verify owners and responsibility scope; relevant teams have confirmed.

The following situations must be recorded as blockers or risks requiring decisions prior to deployment:

- A critical production component has no owner or nobody knows who to contact during an incident.
- Alerts go to a team that is not on call or lacks permission to remediate.
- Data recovery responsibility exists, but it is unclear who executes, who validates results, or there is no restore test evidence.
- A critical dependency has no internal contact, support channel, or failure plan.
- Multiple teams claim responsibility without a clear coordinator and decision authority.
- The accountable team lacks access, tools, or capability to execute the runbook.

If accepting a time-bound gap, the profile must specify the risk acceptor, mitigation actions, due date, and milestone before which it must be closed. Never mark a component as "owned" merely because an assignment ticket was created.

## 10. Common pitfalls

**Listing only repositories.** Repositories do not fully reflect running workloads, jobs, queues, data, and infrastructure. Inventory from production flows and cross-check against deployed resources.

**Equating developers with operators across all layers.** Application teams may own service behavior without having admin privileges on clusters or database services. Break down responsibilities by activity and agree on handoff points.

**Writing "Platform owns everything."** The platform team can operate infrastructure, but usually cannot decide on business errors, data correctness, or how the application degrades gracefully. Keep service responsibilities with the team that understands service behavior.

**Calling an external dependency "out of scope."** Vendors operate their systems, yet the internal team must still manage impact, alerts, fallbacks, and support communications.

**Having an owner without ability to act.** If the team does not receive alerts, lacks access, or has an unusable runbook, ownership exists only on paper. Verify the path from alert to actual action.

**Failing to update after changes.** New components or vendor changes can invalidate an old matrix. Tie owner and dependency map updates into the service change process.

## 11. Inventory template for ORR

You can use the condensed table below as a starting point; each row represents a component or operational unit with a distinct owner.

| Component | Related role/flow | Operational owner | Activities owner is accountable for | Support/escalation team | Alerts and runbooks | Evidence/confirmation |
|---|---|---|---|---|---|---|
| Order API | Receive and create orders | Service Team | Releases, app errors, SLOs, rollbacks | Platform Team | API 5xx alert; API runbook | Dashboard, pipeline, on-call schedule |
| PostgreSQL | Store order state | Data Team | Backups, restores, database operations | Service Team | Capacity alert; DB runbook | Backup policy, restore results |
| Queue consumer | Process order events | Service Team | Consumer lag, retries, dead-letter, replay | Messaging Team | Backlog alert; worker runbook | Queue dashboard, replay guide |

Before finalizing the profile, replace examples with actual components and team names, add any missing workloads, and obtain confirmation from owners. This inventory serves as input for the ORR decision: whether the team knows what it is operating, has sufficient capability to handle issues, and can reach the right people when the service experiences an incident.
