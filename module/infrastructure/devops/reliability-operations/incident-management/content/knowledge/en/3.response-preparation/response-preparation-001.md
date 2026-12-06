# Service Cataloging and Operational Ownership Identification

> **Chapter:** Response Preparation  
> **Context:** Service Incident Management (DevOps Incident Management)

An alert about a spike in error rates is only truly useful when the on-call engineer knows **which service is affected, who has the authority to act, who to call if the first responder does not respond, and which systems may suffer cascading effects**. The service catalog and the mechanism for identifying operational owners are the preparation steps that turn monitoring signals into accountable response actions.

After this lesson, learners will be able to:

- Define the boundaries of a service that needs to be managed in the incident response workflow.
- Design a catalog record with sufficient information to identify impact, route alerts, and coordinate recovery.
- Distinguish between operational owner, on-call team, product owner, and Incident Commander.
- Establish primary owners, backups, escalation paths, and handoff rules.
- Maintain and test the catalog so that information remains usable during real incidents.

## 1. Why Prepare a Catalog Before an Incident Occurs?

Suppose at 02:15, the monitoring system reports that the failure rate of the payment flow has spiked to 30%. If the alert only contains a host name or container name, the on-call engineer may have to trace from the repository to the deployment team and then look for someone with rollback permissions. Meanwhile, other teams do not know whether to trigger a high-severity incident process or notify customer support.

A well-prepared catalog record immediately answers:

| Question during an incident | Information to find in the catalog |
| --- | --- |
| Which service is failing? | Stable service ID, human-readable name, environment, and scope of delivery |
| Which users or business operations are affected? | Business capability, criticality level, dependencies, and quality metrics |
| Who receives the first alert? | On-call route, active on-call schedule, and emergency paging channel |
| What if no one responds? | Backup person or team, escalation path, and escalation timeout |
| Who decides on emergency changes for the service? | Operational owner and clearly delegated decision-making authority |
| Where does the responder start? | Dashboards, logs, traces, runbooks, rollback guide, and recovery verification checks |
| Which other teams need to be pulled in? | Upstream/downstream dependencies and the owner of each dependency |

The service catalog is an **operational lookup source**; it does not detect incidents on its own and does not replace on-call schedules, monitoring systems, or runbooks. Its value lies in verified links to those systems.

## 2. Identifying the Right Unit to Include in the Catalog

### 2.1. Distinguishing Services, Technical Components, and Assets

- **Service:** A function with a definable output and quality expectation, such as "Ordering", "Payments", or "User Authentication". It may be a customer-facing service or an internal platform service.
- **Technical component:** An API, worker, job, database, queue, or Kubernetes cluster that contributes to delivering a service. One service may consist of multiple components.
- **Asset/Configuration Item (asset/CI):** A server, cloud account, certificate, source code repository, or managed configuration. These objects may reside in a CMDB or infrastructure inventory.
- **Business capability:** An outcome the organization needs, such as "complete order fulfillment"; it may be delivered jointly by multiple services.

Do not create a separate service record for every ephemeral pod; likewise, do not lump the entire platform into a single "Backend" record if on-call teams and recovery mechanisms differ. An appropriate service boundary has a relatively independent **output, measurability, accountable owner, and response workflow**.

### 2.2. Rules for Choosing Boundaries

Ask the following questions for each candidate:

1. When this component fails, can the **real-world impact** and how to verify recovery be clearly determined?
2. Is there **one primary operationally accountable team** and a clear on-call route?
3. Can dashboards, alerts, and runbooks be pointed to it?
4. Does it have a sufficiently independent deployment/recovery lifecycle for an on-call responder to act on?
5. Do sub-components share the same owner and response workflow, or should they be separated?

For example, "Checkout API" and "Checkout Queue Consumer" can be two components within the "Checkout" service if they share the same on-call team, the same SLO, and are recovered using one runbook. If the consumer processes asynchronously, has a separate operations team, and incidents exhibit different symptoms/remediation steps, splitting them into two service records and linking them is more useful.

**Pragmatic principle:** The catalog must be detailed enough to route to the right responder, yet stable enough not to change the service ID every time a container name, repository, or provider changes.

## 3. Designing Catalog Records for Response

Not all information is needed on day one. You can start with the set of **mandatory fields for response**, then add fields for risk assessment and operational optimization.

| Information group | Core fields | Purpose during an incident |
| --- | --- | --- |
| Identification | **service_id**, name, description, environment, deployment region scope | Consistent lookup across alerts, logs, docs, and tickets |
| Impact | Functions/users served, criticality level, health indicators | Initial impact assessment |
| Ownership | **operational_owner_team**, accountable point of contact, supporting teams | Identify the party ultimately accountable for operability |
| On-call & escalation | **oncall_route**, backup route, escalation conditions and timeouts | Reach someone capable of handling issues after hours |
| Operations | Dashboards, logs/traces, **runbook**, rollback or failover guides | Shorten investigation, mitigation, and recovery time |
| System relationships | Outbound/inbound dependencies, third-party systems, team owning each dependency | Predict cascading impact and page the right teams |
| Governance | Authoritative data source, verifier, last verified date | Detect stale information and trace changes |

Extended fields that are often valuable:

- **SLI/SLO:** Experience measurement indicators and quality targets, such as request success rate or latency. Useful for detecting degradation and confirming recovery.
- **RTO/RPO:** Recovery time objective and acceptable data loss level for disaster recovery scenarios. These are distinct from SLOs and should not be used interchangeably.
- **Sensitive data and compliance obligations:** Classified at a level sufficient for response decisions; avoid storing secrets or access keys in the catalog.
- **Maintenance schedule and infrastructure dependencies:** Helps correlate incidents with planned changes.
- **Links to communication workflows:** Status update team, customer contact point, and status page if available.

### 3.1. ID Conventions and Authoritative Data

Each service needs a **unique, stable ID**, such as **checkout-api**, reused across metric labels, logs, tracing, alert rules, paging systems, and tickets. Display names may change without losing history. If an ID is used across multiple environments, environment labels such as **production** and **staging** must be added; alerts must specify both the service ID and the environment.

Links in the catalog should point to actively managed authoritative addresses. Do not manually copy an on-call schedule as a fixed individual's name: after every shift rotation or personnel change, the catalog will become wrong. The **oncall_route** field should lead to the active on-call schedule; the **operational_owner_team** field must still be the team with long-term accountability.

### 3.2. Classifying Criticality Levels

Service criticality (**service criticality**) is a planning attribute. It **does not automatically equal the severity of a specific incident**: a minor bug in a highly critical service may cause low impact, while a widespread outage on a standard service may require an emergency response.

The following reference classification can be used and adjusted to organizational policy:

| Tier | Reference criteria | Preparation expectations |
| --- | --- | --- |
| **C1 – Mission Critical** | Directly disrupts core transactions, security, or legal obligations with major impact | 24/7 routing when needed, drills, clear backups, periodic recovery testing |
| **C2 – Important** | Significantly degrades key functions or multiple other services | Committed on-call/escalation coverage, SLIs, and runbooks |
| **C3 – Supporting** | Limited impact, manual workarounds available, or flexible resolution timelines | Operational point of contact, appropriate monitoring, and clear resolution timelines |

Assess based on the number of affected users, revenue impact, data integrity, security obligations, cascading dependencies, and tolerable downtime. Record the **rationale for classification** so responders understand why, rather than simply tagging it "critical".

## 4. Defining Operational Owners and Authority

A service may have code contributions from many teams, but there must be **one primary operational owner team** responsible for ensuring someone responds and coordinates during an incident. "Owner" here means **verifiable accountability**, not necessarily the person who wrote the most code.

| Role | Primary responsibilities | Confusion to avoid |
| --- | --- | --- |
| **Operational owner** | Maintain operability, on-call schedule, dashboards, runbooks, recovery plans, and catalog record; ensure the right response team is paged | Not always the person currently on call or the commander of the entire incident |
| **On-call responder** | Receive alerts, verify, mitigate, execute actions within delegated authority, and escalate promptly | Not automatically solely responsible for all related services |
| **Product/business owner** | Determine customer impact, business priority, and risk-acceptance decisions within authority | Does not perform infrastructure operations in place of technical teams without permission/capability |
| **Incident Commander (IC)** | Coordinate recovery objectives, delegate tasks, maintain situational awareness, decide when to escalate, and organize communication per policy | Not synonymous with operational owner; one incident may affect multiple services |
| **Dependency team or vendor** | Handle the service portion within their ownership scope; provide facts, workarounds, and progress | Does not absolve the internal owning team of coordination responsibility |

### 4.1. Clarifying Responsibilities with RACI

In RACI: **R** (Responsible) executes, **A** (Accountable) is ultimately answerable, **C** (Consulted) provides input, and **I** (Informed) is kept updated. The table below is an example and must be adapted to the actual structure; each activity needs one clear **A**.

| Activity | Operational owner | On-call team | Business owner | IC |
| --- | --- | --- | --- | --- |
| Maintain catalog record, runbook, routing rules | A | R | C | I |
| Verify alert, gather initial signals | A | R | I | I |
| Approve emergency change plan within service scope | A | R | C | C |
| Assess customer impact and business priority | C | I | A/R | C |
| Coordinate multi-team incident and overall status updates | C | R | C | A |
| Track recurrence-prevention actions for the service | A | R | C | I |

During a simple on-call shift, one person may wear multiple hats. When an incident spreads, a **dedicated IC should be assigned** so engineers can focus on investigation. Permissions to perform rollbacks, isolate traffic, disable features, or change configurations need to be stated explicitly in runbooks and operational policies; do not infer them solely from the "owner" label.

### 4.2. Primary Owner, Backup, and Escalation

Every production service must be able to answer four questions:

1. **Who is paged first?** An on-call route tied to an active schedule and an alerting channel with acknowledgement.
2. **How long without a response before escalating?** A concrete threshold based on criticality and on-call policy.
3. **Who takes over next?** A backup on-call team or engineering manager capable of mobilizing responders.
4. **If there is a boundary dispute, who retains responsibility?** The owner of the alerting service continues coordinating until the new receiving party confirms handoff.

For example, an internal policy for a C1 service might be: the system pages the primary on-call route; if unacknowledged after **5 minutes**, it pages the backup route; if still unacknowledged after another **5 minutes**, it notifies the on-call manager and activates the incident process per policy. These thresholds are **design examples only** and must be adjusted to organizational capacity and support commitments. Measure acknowledgement rates and response times to see whether the escalation path actually works.

A group email address is usually fine for routine communication, but may be insufficient as an emergency paging channel. Test end-to-end from the alert event to the device and person on call, including holidays, after-hours periods, and scenarios where the responder does not respond.

## 5. Recording Dependencies to Know Who Else to Call

Incidents do not respect organizational boundaries. The catalog should describe at least **direct dependencies**, dependency direction, impact when a dependency fails, and owning teams. Distinguish between:

- **Upstream (callers/consumers):** Services that depend on the service under consideration; they may be affected when this service fails.
- **Downstream (callees/dependencies):** Services that the service under consideration needs to function; they may cause cascading failures.
- **Shared dependencies:** DNS, identity providers, network, cache, event platforms, deployment tools, and third-party services. An incident here can impact multiple teams.

Example dependency map for the ordering flow:

~~~mermaid
flowchart LR
    UI["Web / Mobile"] --> CHECKOUT["Checkout API"]
    CHECKOUT --> AUTH["Identity"]
    CHECKOUT --> PAY["Payment Gateway Adapter"]
    CHECKOUT --> STOCK["Inventory"]
    PAY --> PSP["Payment Provider"]
    CHECKOUT --> EVENTS["Order Events"]
    EVENTS --> NOTIFY["Notification Worker"]
~~~

If the Checkout API error rate spikes, the responder can check the status of Identity, Inventory, and Payment Gateway Adapter, and then contact the respective owners. Having a connecting edge **does not prove root cause**; it serves as a prioritized list of hypotheses and helps determine the blast radius. For critical dependencies, also record **typical symptoms, dependency mitigation methods** (circuit breakers, queues, degraded mode), and recovery conditions.

The catalog can link to an existing CMDB or architecture diagram; there is no need to duplicate every asset detail. In particular, for SaaS or external vendor services, **an internal owner** must still be designated—someone who holds the support contract, emergency contact path, impact-mitigation plan, and status-update responsibility.

## 6. Step-by-Step Cataloging Process

### Step 1 — Discover Services Actually Running

Build a candidate list from deployment systems, code repositories, API gateways, service discovery, cloud infrastructure, APM dashboards, DNS, and architecture documentation. Cross-check with business teams to find low-change yet critical services, cron jobs, or third-party integrations that are easily missed.

The output must be **a list of services**, not merely a list of servers. For each candidate, identify whether it is production or non-production, which users/capabilities it serves, and how its health is measured.

### Step 2 — Confirm Boundaries and Service IDs

Interview the development team or people who know the system: "When this fails, who is affected?", "Which team recovers it?", "Can it be tested independently?". Merge or split records according to the criteria in Section 2. Use stable IDs and standardize environment names and component relationships.

### Step 3 — Assign Confirmed Owners

Propose one primary operational owner team for each service, and confirm with team representatives and the accountable manager. Record supporting teams and dependency owners. Services **without an owner** must be placed on a risk register with an assigned person to resolve them; never quietly set "DevOps", "Platform", or "Unknown" as the default owner if that team has not accepted it.

### Step 4 — Connect to On-Call Schedules and Escalation Rules

Link the record to the on-call management system, defining primary/backup and escalation thresholds. Verify whether actual on-call responders have access to dashboards, logs, infrastructure, and mitigation tools. For services supported only during business hours, explicitly record the **coverage window**, after-hours emergency handling, and decision-makers.

### Step 5 — Link Response Documentation

Each record should point to:

- Dashboards that show symptoms and impact levels.
- Runbooks for initial investigation, mitigation, rollback/failover, and recovery verification.
- Log/trace sources and how to query them by service ID, environment, and request ID.
- Dependency diagrams and points of contact for related systems.
- Communication guides for updating status to customers or business units.

Store **links and access permissions**, not passwords, tokens, or sensitive personal data directly inside the catalog.

### Step 6 — Test Using a Hypothetical Scenario

Pick a service and simulate an event: "In production, 20% of requests return 5xx for 10 minutes at 02:00". Hand the alert to someone outside the build team and ask them to use the catalog to:

1. Identify the service ID and affected parties.
2. Find the on-call route, page the responder, and check the backup branch.
3. Open dashboards/runbooks with appropriate access permissions.
4. Identify at least two dependencies worth checking.
5. Point out who decides on mitigation and who coordinates if the incident spans multiple teams.
6. Propose signals to observe before declaring the service recovered.

If the participant cannot find a piece of information within an acceptable time, that is a **catalog quality defect** to fix immediately.

### Step 7 — Publish, Sync, and Maintain

Choose **one authoritative data source** and an update owner. That source could be a Git-reviewed config file, a service catalog system, or a CMDB with appropriate fields. When multiple systems are needed, clearly define the authoritative source for each attribute: catalog for owners and metadata, on-call system for current rotations, dashboards for real-time metrics.

Integrate catalog updates into workflows for creating services, transferring team ownership, changing on-call rotations, deploying to new regions, and retiring services. When a service is decommissioned, mark its lifecycle status, retain history for postmortems, and remove obsolete alert routes per policy.

## 7. Example Service Record Template

The example below is **illustrative data** for a hypothetical service; paths and team names must be replaced with real organizational sources. The YAML structure is a reference schema only and does not imply any specific tool natively parses all these fields.

~~~yaml
service_id: checkout-api
display_name: Checkout API
description: Accepts and confirms order creation requests
lifecycle: production
environment: production
regions:
  - ap-southeast-1

business_capability: Order completion
criticality: C1
criticality_reason: Failures on checkout can directly block transactions

operational_owner_team: commerce-reliability
product_owner_team: commerce-product
supporting_teams:
  - platform-runtime

oncall:
  primary_route: commerce/checkout-primary
  backup_route: commerce/checkout-backup
  escalation_after_minutes: 5
  manager_escalation_after_additional_minutes: 5
  coverage: 24x7

observability:
  health_indicator: checkout_success_rate
  availability_slo: "99.95% over a 30-day window"
  dashboard: catalog://checkout-api/dashboard
  logs: catalog://checkout-api/logs
  traces: catalog://checkout-api/traces

response:
  runbook: docs://runbooks/checkout-api
  rollback_guide: docs://runbooks/checkout-api#rollback
  recovery_check: docs://runbooks/checkout-api#verify
  communication_guide: docs://incidents/communication

dependencies:
  downstream:
    - service_id: identity
      owner_team: identity-operations
    - service_id: payment-adapter
      owner_team: payments-reliability
    - service_id: inventory
      owner_team: fulfillment-platform
  upstream:
    - service_id: storefront
      owner_team: web-platform

catalog_maintainer: commerce-reliability
last_verified_on: "2026-11-20"
~~~

**How to read the record when an alert arrives:** Use **checkout-api** and **production** to open the right profile; use **primary_route** to page the on-call team; check the **dashboard**, logs, and runbook; if no one acknowledges within the specified threshold, escalate to **backup_route**; cross-check the three downstream dependencies to narrow hypotheses; use **recovery_check** to confirm recovery. The **last_verified_on** field indicates when metadata was reviewed, not proof that the current on-call schedule is accurate; the on-call schedule must be queried from the live operational system.

### 7.1. When Data Is Incomplete

Do not delay the entire catalog just because all dependencies or SLOs are not yet documented. You can mark unverified fields as **needs completion**, along with an assignee and due date. However, a record considered **production response-ready** must at minimum have a **service ID, accountable owner, active alert-receiving route, backup route, and how to start investigation**. If these are missing, treat it as an active operational risk and establish an approved interim plan.

## 8. Practical Scenario: After-Hours Payment Incident

**Context:** At 02:15, an alert from **checkout-api** in production reports a 5xx error rate above 25% for 10 minutes. Support receives multiple complaints of "unable to place orders".

| Illustrative time | Action based on the catalog | Expected outcome |
| --- | --- | --- |
| 02:15 | Alerting system attaches service_id and environment, routing to **commerce/checkout-primary** | Alert reaches the right on-call schedule |
| 02:17 | On-call acknowledges; opens dashboard, logs, traces, and runbook | Understands impact and gathers signals |
| 02:20 | Checks **payment-adapter**, **identity**, **inventory**; contacts owners of dependencies showing anomalies | Forms evidence-based hypotheses, avoiding gut-feel blame |
| 02:23 | Given major impact, declares an incident per policy and assigns an IC | Establishes a coordinator, comms point, and recovery objective |
| 02:30 | Authorized team applies mitigation described in the runbook; IC logs action timestamps and updates status | Reduces impact and keeps event timeline clear |
| Post-mitigation | Monitors transaction success rate, latency, and tests ordering flow from a user perspective | Confirms the service **has actually recovered**, not just that processes are running |
| Post-incident | Owner updates dependencies/runbook, participates in a blameless postmortem, assigns preventive actions | Improves readiness for next time |

Timestamps in the table only illustrate progression, not SLA commitments. If the primary on-call route does not acknowledge, the escalation process in Section 4.2 must trigger **without relying on finding acquaintances in chat**.

The scenario also highlights the difference between the **owner of the affected service** and the **owner of the technical cause**. If the cause lies in the Payment Gateway Adapter, the checkout team must still monitor impact on the ordering flow and coordinate communication until an explicit handoff occurs; the payments team is responsible for restoring the portion within their scope.

## 9. Quality Controls and Catalog Lifecycle

A catalog is only trustworthy when it is used and kept up to date. The following controls can be applied:

| Trigger point | Control | Evidence |
| --- | --- | --- |
| **New service creation** | Confirmed owner, service ID, alert routing, and initial response guide before accepting critical traffic | Reviewed record, successful test alert route |
| **Team or rotation change** | Outgoing and incoming teams confirm accountability, access permissions, and effective date | Change record/minutes, successful test page to new route |
| **Architecture change** | Update dependencies, telemetry emission points, and recovery plans | Updated dependency diagram and runbook |
| **Post-incident** | Audit who received alerts, actual escalation path, and missing lookup info | Improvement action with owner and due date |
| **Periodic review** | Owning team confirms service still runs, access remains sufficient, links work, and backups are valid | New verification date, test results |
| **Service retirement** | Confirm no remaining traffic/dependencies, archive history, and retire old alert routes | Retired status and recorded approval |

Metrics for tracking catalog quality may include:

- **Ownership coverage:** Production services with confirmed owners / total production services.
- **Routing coverage:** Production services with tested primary and backup routes / total production services.
- **Guide coverage:** Critical services with accessible runbooks and recovery verification steps / total critical services.
- **Metadata freshness:** Percentage of records reviewed within the scheduled period and broken-link rate.
- **Reachability:** Percentage of test pages acknowledged within the target timeframe.
- **Discrepancies found during incidents:** Number of times alerts went to the wrong team, ownership was unclear, or missing dependencies delayed investigation.

Ratios with clear denominators help surface problems early. Do not optimize purely for record count: a catalog that is 100% "owner filled" yet fails to reach anyone at 02:00 is still a failure.

### Common Pitfalls

1. **Using a person's name as the sole owner:** Data goes stale when staff take leave or switch teams. Solution: stable owning teams and shift-based on-call schedules.
2. **Putting everything under a generic "DevOps" team:** Unclear who understands the system well enough to decide on recovery. Solution: one primary owner per service, with DevOps/Platform playing a supporting role where appropriate.
3. **Having an owner without operational permissions:** Alert recipients cannot view logs or execute the runbook. Solution: test access permissions during drills.
4. **Catalog has only technical dependencies, lacking business impact:** Hard to triage incident severity and prioritize. Solution: link services to business capabilities and user indicators.
5. **Dependency map drawn once and abandoned:** Misleads responders after refactorings. Solution: require updates on architecture changes and cross-check with telemetry.
6. **Assuming vendors take care of everything:** No one internally contacts support or updates customers. Solution: assign an internal owner for external integrations.
7. **Confusing criticality with severity:** Every failure of a C1 service gets assigned the same incident level. Solution: use criticality for preparation; use **ongoing impact** and triage policy to assess severity.

## 10. Applied Exercise

**Prompt:** A platform has three services: **Identity** (login), **Checkout** (ordering), and **Email Notification** (post-order notifications). Checkout calls Identity; Email Notification consumes order events. Currently, Checkout has dashboards but no backup on-call; Email Notification has a repository but no one has accepted ownership. At midnight, checkout failure rate spikes by 15% and the email queue backs up.

Complete the following:

1. Create minimal records for the three services, identify upstream/downstream relationships, and note **unverified** information.
2. Identify the two response-readiness gaps that must be addressed first, who is responsible for resolving them, and how to test after fixing.
3. Propose how to determine the owner for Email Notification without automatically assigning it to whoever holds the repository or a generic operations team.
4. Explain why you cannot conclude that the Email Notification failure caused Checkout to fail merely because both alerts fired at the same time.
5. Describe the evidence needed to confirm that Checkout and Email Notification have recovered from a user perspective or business outcome.

**Self-check hints:** Missing backup on-call on Checkout and unconfirmed owner on Email Notification are the two direct gaps. Record ownership based on confirmed operational accountability, use metrics and traces to test causality; a pod status of "Running" is insufficient to prove transactions and notifications are working properly.

## 11. Acceptance Checklist for a Response-Ready Service

- [ ] Has a stable **service_id**, brief description, environment, and served user group/business capability.
- [ ] Has **one confirmed primary operational owner team**, along with responsibility handoff rules.
- [ ] Has **primary and backup on-call routes**; successfully tested paging within the published support window.
- [ ] Has **escalation conditions and timeouts** when an alert is not acknowledged.
- [ ] Has **dashboards, logs/traces, and runbooks** accessible to on-call responders.
- [ ] Has **mitigation/rollback** options aligned with permissions and **recovery verification** via SLIs or synthetic transactions.
- [ ] Has **criticality level with classification rationale**, and a clear way to assess real incident impact.
- [ ] Has **critical dependencies, dependency-owning teams, and vendor contact plans** when needed.
- [ ] Has an **authoritative data source, maintainer, verification date**, and update process on changes.
- [ ] At least one person outside the service's build team has **successfully tested lookup and simulated the response path**.

When this checklist has verifiable evidence, the operations team has the foundation to receive alerts, determine impact levels, organize Incident Command, coordinate mitigation, and confirm recovery. Gaps uncovered during drills or postmortems must feed back into updating the catalog, on-call schedules, and runbooks so future responses are faster and more consistent.
