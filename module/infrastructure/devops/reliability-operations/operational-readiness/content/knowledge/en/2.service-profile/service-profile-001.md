# Defining Service Purpose, Users, and Business Value

Before deciding whether a service is ready for production, the development team, operations team, and business owners must share the same understanding: why this service exists, who depends on it, and what happens if it stops working. If each team understands the service scope differently, an Operational Readiness Review (ORR) can easily focus on isolated technical details while missing the actual business journeys that need to be protected.

A service profile records that context using verifiable information. The profile helps define the right boundary to evaluate, who needs to participate in decisions, the impact of incidents, and the outcomes that operational metrics must protect. It is the starting point for establishing SLIs/SLOs, assessing capacity, designing alerts, preparing runbooks, and handing over on-call operational responsibilities.

## 1. What questions does a service profile answer?

Within Operational Readiness, a service is a capability that an organization provides and maintains for a group of users or consuming systems. A service can be implemented by an application, an API, a group of microservices, or a shared platform. Service boundaries should be defined by the capabilities and commitments delivered to users, not merely by the number of repositories or deployments.

An adequate service profile should answer six questions:

1. **Purpose:** What need or job does the service address?
2. **Users:** Who uses it directly, which systems call it, and which teams are affected when the service fails?
3. **Value:** What business outcome is created or protected by the service?
4. **Boundaries:** Where do the service's responsibilities start and end?
5. **Criticality:** Which journeys are affected, at what times, and with what consequences?
6. **Accountability:** Who owns business decisions, who holds technical responsibility, and who receives alerts or incidents?

A service profile is not a product marketing document or a full architecture specification. It must be concise enough for ORR participants to quickly grasp the context, while specific enough to link each statement to evidence such as API contracts, dependency diagrams, dashboards, business metrics, on-call schedules, and incident history.

## 2. Defining purpose from business needs

Service descriptions often start with technical functions, such as "provides a REST API," "consumes data from Kafka," or "persists information to PostgreSQL." These statements explain how the service is built, but do not explain why the organization needs to operate it.

Clarify three layers in sequence:

- **Need:** What job or task are users or processes trying to complete?
- **Capability:** What behavior or capability does the service provide to support that job?
- **Outcome:** When the service works properly, what do users or the business achieve?

You can use the following structure to write a purpose statement:

> For **[target users]** who need **[job or need]**, **[service name]** provides **[core capability]** to **[business outcome]**, within **[responsibility boundaries]**.

For example, instead of writing "Order Processing API receives requests and writes data to a database," you can write:

> The Order Processing Service accepts validated order placement requests, generates an order identifier, and orchestrates the initial state so customers can complete order placement while internal systems can continue processing orders consistently.

This description identifies the beneficiaries, capability, and outcome. Details about APIs, databases, and orchestration mechanisms are still required in technical documentation, but they do not replace the service's purpose.

### Defining scope boundaries

Purpose is only meaningful when readers know where the service's responsibility stops. Explicitly record:

- **Starting point:** What event or condition causes the service to assume processing responsibility?
- **Ending point:** What outcome is considered complete within the service's scope?
- **In-scope capabilities:** Behaviors, data, or commitments directly owned by the team.
- **Out of scope:** Responsibilities owned by other services, teams, or providers.
- **Operating conditions:** Usage channels, regions, time windows, peak seasons, or known limitations.

For example, with the order processing service, the starting point might be receiving an order placement request that has already passed cart validation. The ending point might be recording the order with a stable identifier and emitting the initial status event. Physical delivery belongs to the fulfillment system; card transaction authorization belongs to the payment gateway. Those two systems are dependencies or partners in the business flow, and do not automatically become internal responsibilities of the order processing service.

Do not expand the boundary just because a component appears in the same architecture diagram. Conversely, do not narrow the boundary to the point of excluding a step that users perceive as part of the same journey. Describe the boundary from the perspective of service contracts and operational responsibility, then verify it with the owners of related systems.

## 3. Identifying all users and stakeholders

"Users" are not only people logging into a UI. A backend service may have no direct user interface yet still serve multiple applications, automated processes, and operations teams. If the profile only lists "end users," the ORR team may miss critical consumers or people who must deal with the consequences when the service fails.

Distinguish the following groups:

| Group | How they interact with the service | What they need |
|---|---|---|
| End users | Execute journeys via web, mobile, devices, or support channels | Complete tasks, receive clear feedback, and get accurate data |
| Technical consumers | Call APIs, consume events, read data, or integrate via contracts | Stable interfaces, compatible schemas, handleable errors, and advance notice of changes |
| Operators | Monitor dashboards, receive alerts, run runbooks, and restore service | Reliable signals, appropriate access permissions, troubleshooting guidance, and escalation contacts |
| Business owners | Decide priorities, acceptable impact levels, and service criteria | Business outcomes, risk visibility, and information to make decisions during disruptions |
| Technical owners | Develop, deploy, maintain, and manage dependencies | Clear responsibility boundaries, observability, system capacity, and change processes |
| Support or compliance teams | Handle user reports, process data, or verify related obligations | Incident information, traceability, support procedures, and required evidence |

For each group, record at least four items: role or group name, how they use the service, which journey they depend on, and the consequences they face when the service degrades. If multiple applications call the same API, list the critical consumers instead of grouping them all under "internal systems."

Distinguish users from owners. The on-call operations team may be users of dashboards and runbooks, but may not have the authority to accept business disruption levels. Similarly, a product owner may be responsible for business outcomes without directly handling infrastructure failures. The profile must state these roles clearly so the ORR invites the right people and prevents situations where nobody takes ownership during an incident.

### Mapping users by journey

A user group may depend on multiple services within the same journey. Describe the flow in a way users recognize, for example:

1. Customer submits an order request from the application.
2. Order processing service receives and records the order.
3. Payment system confirms the transaction result.
4. Fulfillment system receives the order details to prepare delivery.
5. Customers and support staff look up order status.

For each step, record the responsible service, dependent consumers or systems, input/output data, and what happens if that step fails. This approach uncovers indirect dependencies, bottlenecks, and ownership gaps before moving into technical evaluation.

## 4. Expressing business value through observable outcomes

Business value is the result an organization gains when a service fulfills user needs. Phrases like "high performance," "good availability," or "modern system" describe technical attributes and are not enough to explain value. Connect service capabilities to user behaviors and outcomes that matter to the business.

There are three common value categories:

| Value category | Question to answer | Example outcomes |
|---|---|---|
| Growth and revenue | How does the service help customers complete transactions or use products? | Higher order completion rate, fewer abandoned transactions |
| Productivity and cost | Which manual steps or processing times does the service reduce? | Fewer support tickets, less manual reconciliation, shorter processing time |
| Risk and trust | What data, accuracy, or obligations does the service protect? | Fewer duplicate orders, maintained traceability, reduced state discrepancies |

A practical approach is to build a causal chain:

**Service capability → user behavior → business outcome → measurable indicator.**

For example:

| Capability | Supported behavior | Business outcome | Observable indicator |
|---|---|---|---|
| Record orders with a unique identifier | Customers submit order requests and receive confirmation | Orders are accepted consistently, reducing duplicate processing risk | Successful order recording rate; duplicate order rate |
| Provide latest order status | Customers and support staff look up progress | Users have clear visibility, reducing support inquiries | Status update latency; support contacts related to status lookups |
| Emit order events to downstream systems | Fulfillment systems receive work without re-entry | Processing continues automatically with minimal manual effort | Successful event delivery rate; age of pending events |

Business indicators and operational metrics are related but not identical. Order completion rate reflects the outcome of the entire journey and can be affected by the UI, pricing, inventory, or payment. Request success rate, latency, error rate, and queue age help evaluate the behavior of the service itself. ORR must determine which metrics reflect user experience, which metrics help operations teams diagnose root causes, and how they relate to one another.

From critical journeys, the team can define appropriate SLIs, such as the proportion of valid requests handled successfully, response latency, data freshness, or event delivery time. An SLO is a reliability target agreed upon based on business needs, risk, historical data, and technical capability. Do not set SLO thresholds solely because a number is common in the industry; both business and technical owners must confirm the service level to protect.

Value can also be protective. An access control service may not directly generate revenue, yet it prevents unauthorized access and protects data. A reconciliation service may run on a schedule, yet if results are wrong or arrive late, finance teams must handle them manually. Such services still carry high criticality even if the number of direct users is low.

## 5. Linking purpose and value to service criticality

Criticality should be evaluated from the consequences to users and the organization when the service fails to meet its commitments. You cannot conclude a service is low-criticality merely because it is a backend service, receives few requests, or only runs on a schedule. A periodic job may govern reconciliation, financial close, or data synchronization across many systems.

When describing impact, consider:

- **Blast radius:** One user, a customer segment, an internal process, or multiple dependent services?
- **Severity of impact:** Are users experiencing slowness, unable to complete tasks, receiving incorrect data, or facing data loss risk?
- **Timing:** Does the impact appear immediately, accumulate over time, or only surface during an end-of-day process?
- **Substitutability:** Is there a verified fallback process, manual workaround, or alternative service?
- **Recoverability:** Can events be replayed, reconciled, or data restored without creating duplicate transactions?
- **Special requirements:** Are there data, security, audit, or business deadline obligations that must be met?

Describe specific degradation scenarios. "Impacts revenue" is too broad without specifying which journey is blocked and how impact is verified. A more useful description is: "When the order recording API is unavailable during sales hours, customers cannot complete checkout; requests already submitted without a response must be reconciled to avoid retries creating duplicate orders."

Criticality information helps the team decide which journeys require SLOs, which alerts must page the on-call responder, what redundancy levels to consider, and which incidents must be escalated to business owners. Criticality should not be just a High/Medium/Low label; record the rationale, scope, and who confirmed it.

## 6. Gathering evidence to build a reliable profile

A good profile reflects how the service is actually being used and operated. Do not rely solely on the author's memory or the original description in design docs. Cross-check multiple sources:

| Evidence source | What can it confirm? |
|---|---|
| Product documentation, business requirements, business processes | Needs, journeys, expected outcomes, and critical time windows |
| API contracts, event schemas, consumer lists | Who calls the service, exchanged data, and compatibility commitments |
| Architecture diagrams and dependency catalogs | Technical boundaries, upstream/downstream systems, and integration points |
| Dashboards, logs, traces, and usage metrics | Traffic patterns, common errors, latency, and actual behavior |
| Support tickets and incident history | User impact, detection methods, recovery times, and recurring issues |
| Discussions with business owners and operations teams | Criticality, fallback procedures, decision contacts, and on-call responsibilities |

When recording information, clearly distinguish between **confirmed**, **assumed**, and **unknown**. For instance, a consumer list from an integration contract may be confirmed, while whether a legacy consumer is still active requires checking telemetry or confirming with the owning team. Do not turn assumptions into facts just to complete a form.

If evidence conflicts, record the sources, timestamps, and who needs to confirm. For example, product documentation states the service only serves one application, whereas logs show multiple clients calling the API. This is a gap to resolve before finalizing the review scope, because API changes or disruptions could affect unaccounted consumers.

## 7. Process for building a service profile

You can follow these six steps in a working session among business owners, technical owners, and operations representatives.

### Step 1: Select the service and define initial boundaries

Record the service name, core capability, request entry points, and outcomes the service is responsible for delivering. List main deployment components and parts managed by other teams. If boundaries are not yet agreed upon, record the open questions to resolve instead of arbitrarily picking a boundary convenient for the development team.

### Step 2: Describe business journeys

Select one or a few of the most critical journeys supported by the service. Describe the starting conditions, involved steps, success outcomes, and how users perceive failures. Ask explicitly whether the journey has time constraints or peak periods.

### Step 3: List users and consumers

Combine stakeholder interviews with integration contracts, logs, and access metrics. Clearly list direct users, technical consumers, support teams, and decision owners. Identify contacts for critical consumers to communicate changes or coordinate incidents.

### Step 4: Connect capabilities to value and impact

For each core capability, write the outcome it produces, observable indicators, and consequences if the outcome is not achieved. Identify failure modes such as unavailability, slow responses, stale data, incorrect data, or duplicate processing. Flag impacts that require confirmation from business owners.

### Step 5: Confirm accountability and evidence

Explicitly assign the business owner, technical/service owner, and primary operations or on-call team. Attach sources for key facts: journey documentation, contracts, dashboards, incident history, or approved decisions. Record assumptions and open questions along with who is responsible for resolving them.

### Step 6: Use the profile as input for ORR

Map each critical journey against readiness evidence: SLIs/SLOs, dashboards, alerts, runbooks, capacity, security, backups, and incident response procedures. If the profile identifies a critical consumer without a support contact, that is an issue to resolve before handover. If the impact of losing a dependency is unknown, add analysis rather than assuming low risk.

## 8. Example: profile for an order processing service

The example below illustrates how to turn a functional description into actionable information for an ORR. Team names, systems, and indicators are illustrative; an actual project must replace them with verified data and owners.

| Profile field | Illustrative content |
|---|---|
| Service name | Order Processing API |
| Purpose | Accept valid order requests, generate stable order IDs, and initialize the order processing lifecycle |
| Direct users | Customers placing orders via web or mobile |
| Technical consumers | Sales application, payment system, fulfillment system, and notification service |
| Business owner | Team responsible for sales processes or e-commerce |
| Technical owner | Team developing and owning the order processing service |
| Operations team | Application or platform on-call team per the agreed support model |
| Core value | Enables customers to complete orders and allows downstream systems to process the same order consistently |
| Critical journey | Submit order request → receive confirmation → look up initial status |
| Start and end points | Starts upon receiving an order request that passed input validation; ends when the order is recorded and initial status is published per contract |
| Key dependencies | Identity service, pricing and inventory check, payment gateway, database, and event messaging system |
| Failure impact | Customers cannot place orders or do not know if requests were recorded; unsafe retries may create duplicate orders; fulfillment lacks data |
| Required evidence | Order recording success rate, duplicate order rate, response latency, pending event age, dashboards, and reconciliation procedure |

From this profile, the ORR team can ask concrete questions:

- When customers retry a request due to a timeout, does the service guarantee idempotency to avoid creating duplicate orders?
- If the database or event messaging system is unavailable, how are recorded orders recovered and replayed?
- Do dashboards distinguish errors in the order processing service from errors in the payment gateway or inventory system?
- Which alerts must page the on-call responder immediately because the ordering journey is blocked?
- Who has authority to decide whether to continue, pause, or rate-limit traffic when risks threaten transactions?
- Is there a reconciliation process for submitted requests where clients never received a response?

These questions stem directly from the purpose, users, and value documented in the profile. They keep subsequent ORR stages focused on real risks rather than checking a generic configuration list detached from business journeys.

## 9. Service profile template

The table below can serve as a discussion framework or be converted into a form in a service management system. Not every service needs the same level of detail; keep the fields that help establish accountability, impact, and operational evidence.

| Field | Information to record |
|---|---|
| Name and short description | Consistent name and a one-sentence description of the core capability |
| Business purpose | The need addressed and the outcome users receive |
| Service scope | Starting point, ending point, in-scope capabilities, and out-of-scope parts |
| Users and consumers | Roles, applications, or systems using the service; journeys they depend on |
| Owners | Business owner, technical/service owner, operations team, and escalation contacts |
| Critical journeys | Steps, success conditions, critical timing, and failure visibility |
| Value and indicators | Business outcomes, measurable indicators, and links to SLIs/SLOs |
| Criticality | Scope, severity, and timing of impact; substitutability or recoverability |
| Dependencies | Upstream/downstream systems, vendors, and integration contracts |
| Operational context | Traffic patterns, peak hours, processing windows, regions, and special conditions |
| Evidence | Links to docs, dashboards, contracts, incident history, and verified decisions |
| Assumptions and open questions | Unverified items, responsible owners, and verification deadlines |

Condensed data structure example:

~~~yaml
service:
  name: "Order Processing API"
  purpose: "Accept and record orders to initialize the processing lifecycle"
  scope:
    starts_when: "Receiving an order request that passed input validation"
    ends_when: "Order is recorded and initial status is published"
  owners:
    business: "[confirmed team or role]"
    technical: "[confirmed service-owning team]"
    operations: "[confirmed on-call and support team]"
  users:
    - "Customers via web/mobile"
  consumers:
    - "Sales application"
    - "Fulfillment system"
  critical_journeys:
    - "Submit order request and receive confirmation"
  business_outcomes:
    - outcome: "Orders are recorded consistently"
      indicators:
        - "Order recording success rate"
        - "Duplicate order rate"
  dependencies:
    - "Identity service"
    - "Payment gateway"
    - "Database"
  open_questions:
    - "Confirm reconciliation process on client timeout"
~~~

This is an example of how to organize information, not a mandatory schema for every system. Values in square brackets must be replaced with actual team or role names. Do not fill in individual names, SLO thresholds, or support commitments without confirmation.

## 10. Completion criteria before ORR

A profile can be considered sufficient for ORR when the team can clearly answer the following:

- Can the service's purpose be explained in one or two sentences tied to business needs and outcomes?
- Have the starting point, ending point, and responsibilities outside the service boundary been defined?
- Are direct users, technical consumers, and groups affected during incidents listed?
- Do critical journeys have owners and descriptions of consequences when degraded or failed?
- Is business value connected to observable indicators, providing a basis to discuss required SLIs/SLOs?
- Are there clear business owners, technical/service owners, and operations or escalation contacts?
- Have key dependencies and evidence sources been documented?
- Do assumptions, unknowns, and discrepancies have assigned owners responsible for verification?

If a criterion is not yet met, clearly record the gap, impact level, and owner responsible for resolving it. A profile that is honest about unknowns helps ORR participants make better-informed decisions than a formally complete profile filled with unverified assumptions.

## 11. Common mistakes when creating a profile

**Describing only technology.** A list of frameworks, databases, and cloud services is useful for architecture, but fails to state who depends on the service or the consequences of failure. Add needs, journeys, and business outcomes.

**Listing only end users.** Internal APIs, scheduled jobs, and event streams also have consumers. Cross-check integration contracts, telemetry, and owning teams to find actual consumers.

**Equating value with availability.** Availability is an operational attribute. Value may be completing transactions, accurate data, reduced manual work, or risk control. State the outcome to protect first, then choose appropriate reliability metrics.

**Failing to distinguish owners from operators.** On-call responders can detect and resolve incidents, but do not have authority to accept business risk. The profile must clearly indicate who decides and who executes.

**Ignoring cumulative impact.** A nightly job may not cause immediate errors yet gradually delay data, causing reports or reconciliations to miss deadlines. Consider both when errors occur and when consequences surface.

**Listing dependencies without responsibilities.** Naming an upstream system is not enough. You need to know the owning team, relevant contracts, how errors are detected, and coordination channels when incidents propagate.

**Setting targets without basis.** Do not copy a generic SLO threshold across all services. Use journeys, impact levels, historical data, and owner agreements to define targets.

Once purpose, users, and business value are established with evidence, the team has a shared foundation to evaluate every aspect of operational readiness. Every SLI/SLO, alert, runbook, capacity plan, and handover decision can then be explained through the journeys to protect, the people affected, and the outcomes the service commits to deliver.
