# Assessing Service Criticality and Disruption Impact

Before bringing a service into production, development and operations teams need to understand how critical the service is, who depends on it, and what happens if it stops working. A live payment API can halt customer transactions the moment it fails. An internal reporting aggregation service might allow staff to keep working with stale data for several hours. Both require responsible operations, yet their urgency, response procedures, and recovery resources differ.

**Service criticality** reflects how essential the service is to users, business processes, and other services. **Service disruption impact** describes the concrete consequences when the service stops working or degrades, evaluated across scope of impact and duration. Assessing both factors helps the organization establish priorities, support requirements, recovery objectives, and controls required prior to deployment.

In the DevOps Reliability Operations module, the service profile serves as input for evaluating operational readiness. The profile must state what the service does, who owns it, who uses it, critical dependencies, failure impact levels, and recovery requirements. This information helps the Operational Readiness Review (ORR) focus on real risks and make sound deployment and handover decisions.

## 1. Service profile and criticality

A **service profile** is a structured record describing a service from business and operational perspectives. It establishes a shared understanding among teams regarding service boundaries, responsibilities, users, dependencies, and support requirements. The profile should be stored where development, SRE, operations, security, and support teams can access it, with a designated owner responsible for keeping it current.

A baseline profile typically contains the following information groups:

| Information group | Content to record | Why it is needed |
|---|---|---|
| Service identification | Name, description, identifier, environment, and functional scope | Avoid confusion between services or components with similar names |
| Business purpose | Processes or business outcomes supported by the service | Understand what breaks if the service is unavailable |
| Users and dependents | Customers, employees, API-calling systems, support teams, and partners | Identify direct and indirect blast radius |
| Ownership | Owning team, contacts, on-call schedule, escalation path | Know who is accountable when service quality degrades |
| Service boundaries | Capabilities owned by the service, capabilities provided by other systems, APIs, and data flows | Accurately scope errors and cross-team responsibilities |
| Dependencies | Databases, message brokers, identity providers, external vendors, shared platforms | Identify failure points that can propagate |
| Data | Data types, sensitivity, integrity requirements, retention, and recovery | Assess consequences of data loss, corruption, or exposure |
| Criticality and impact | Criticality tier, disruption scenarios, scope, and severity | Prioritize response and reliability investments |
| Recovery objectives | RTO, RPO, maximum tolerable outage, and recovery plans | Translate business needs into verifiable technical requirements |
| Support and operations | SLIs/SLOs, dashboards, alerts, runbooks, backups, rollbacks, and DR | Confirm the service can be monitored and supported in practice |

A profile is not merely a list of technical assets. For example, writing "PostgreSQL, Kubernetes, Redis" indicates some technologies in use, but fails to explain which business flows those components serve, what consequences follow if they are lost, and which team can restore them.

### Distinguishing criticality from disruption impact

These two concepts are related yet answer different questions:

- **Criticality** answers: how essential is the service to the organization's operations and dependent parties?
- **Disruption impact** answers: in a specific failure scenario, who is affected, what cannot be performed, and how severe are the consequences?

A high-criticality service generally has the potential to create large impact when down. However, actual impact also depends on timing, duration, failure scope, and workarounds. A critical service might degrade only mildly if a fallback mode works well; a low-profile service can cause major impact if it is a shared dependency of many systems.

Evaluate a service based on the capability users receive, rather than looking solely at application names, system size, or resource consumption. A small component sitting in the path of every transaction can be more critical than a large server cluster running only overnight batch jobs.

## 2. Identifying which processes the service supports and who depends on it

The first step is understanding what value the service creates. The owning team should describe the service in business language: what tasks users perform, what outcomes must be produced, and which step the service participates in.

Instead of a generic description like "service processes requests," you can describe "service authenticates users before they access accounts and execute transactions." This framing makes clear that an outage affects not just one API, but can block multiple customer journeys.

### Identifying users and dependents

Service users can be humans or other systems. Consider at least:

- External customers and internal user groups.
- Web applications, mobile apps, API gateways, or direct-calling services.
- Business processes relying on the service's outputs.
- Partners, vendors, and integrated systems.
- Customer support, finance, operations, or compliance teams needing data from the service.

Do not simply count direct users. An internal API with few callers can still affect millions of customers if that caller is the order processing system. Trace backward from the service to end journeys and outcomes.

### Mapping dependencies

Dependencies typically span multiple layers:

1. **Direct technical dependencies:** databases, caches, queues, object storage, DNS, identity providers, and network platforms.
2. **Business dependencies:** other services requiring data or decisions provided by the service under review.
3. **Organizational dependencies:** platform operations teams, vendor management teams, change approvers, or off-hours support teams.
4. **Data dependencies:** input data sources, sync pipelines, storage systems, and data consumers.

A dependency diagram must show call direction, exchanged data, criticality, and behavior when a dependency is unavailable. Distinguish mandatory dependencies from dependencies that allow graceful degradation. If a service can switch to read-only mode when the write system fails, impact can differ significantly from a case where every request fails.

For example:

~~~mermaid
flowchart LR
    U["Customer"] --> APP["Sales Application"]
    APP --> PAY["Payment API"]
    PAY --> IDP["Identity Service"]
    PAY --> PSP["Payment Provider"]
    PAY --> DB["Transaction Database"]
    PAY --> MQ["Event Queue"]
    MQ --> ORD["Order Service"]
~~~

If the Payment API goes down, customers may be unable to complete transactions. If the event queue lags while the API still accepts requests, transactions may be recorded while order statuses update late. These two scenarios require different detection, notification, and recovery methods. Diagrams help identify relationships, yet still need verification through actual execution flows and fault testing.

## 3. Evaluating impact across multiple dimensions

No single metric captures the full impact of an incident. Review teams should examine the following dimensions and record evidence or assumptions for each assessment.

| Impact dimension | Questions to answer | Examples |
|---|---|---|
| Customers and users | Who cannot complete their work? How many people are affected? | Users cannot log in or place orders |
| Revenue and finance | Are transactions lost, delayed, refunded, or incurring costs? | Payment fails, orders are not recorded |
| Internal operations | Which teams cannot work? Is there a manual workaround? | Warehouse staff do not receive new order lists |
| Data | Is there risk of data loss, corruption, duplication, or inconsistency? | Payment status differs from order status |
| Legal and compliance | Are deadlines, reporting, retention, or data protection obligations violated? | Unable to retrieve records required during an audit |
| Safety and health | Could an outage endanger people or disrupt essential services? | Device monitoring system stops sending alerts |
| Reputation and trust | Will users lose trust or switch to another service? | Repeated outages during peak transaction hours |
| Systems and dependencies | Does the error cascade to other services or exhaust shared resources? | Simultaneous retries overload databases and dependent APIs |

Not every service impacts every dimension. Record "not applicable" where appropriate with a reason, rather than leaving blanks that make it unclear whether an aspect was reviewed.

### Assessing scope of impact

Scope of impact describes which parts of the service or user base are affected. Distinguish:

- **Entire service:** all requests or all users are affected.
- **Partial functionality:** only one API, feature, or journey fails.
- **Specific user segment:** for example, one region, tenant, app version, or customer tier.
- **Quality degradation:** the service still responds, but slowly, with stale data, or elevated error rates.
- **Subset of dependents:** some calling systems fail while others continue working.

Record both the percentage of users affected and the importance of that group. A bug affecting only a small percentage that completely blocks transactions for major enterprise customers may be more severe than a minor issue affecting many users.

### Assessing impact over time

Impact typically grows with outage duration. An internal report may tolerate a 30-minute delay, yet cannot tolerate wrong data during financial close. A login service can cause immediate impact the moment it stops because it blocks every downstream journey.

Ask questions at time horizons tailored to the service:

- What happens in the first few minutes?
- After 15 or 30 minutes, which user groups or processes begin feeling the impact?
- After several hours, is there a backlog of work, transactions, or data?
- If prolonged for a day, do significant financial, compliance, or reputational consequences arise?
- Are there peak periods or business deadlines that cause impact to escalate rapidly?

Time horizons must reflect business reality, not arbitrary generic templates. Analyze incident timing as well: a one-hour outage may have low impact overnight, yet be severe during trading hours or period-end close.

## 4. Classifying service criticality

Classification (service tiering) helps the organization apply support levels and reliability investments commensurate with failure consequences. Each organization may use its own tier names, levels, or rules. What matters is defining criteria consistently so teams share the same interpretation.

Example of a four-tier model:

| Reference tier | Characteristics | Typical operational expectations |
|---|---|---|
| **Tier 0 – Mission Critical** | Outage creates safety risk, severe compliance breach, halts core processes, or broadly impacts multiple essential services | Continuous support, rapid detection and escalation, verified redundancy and recovery plans |
| **Tier 1 – High Criticality** | Outage significantly impacts customers, revenue, or core operations; short fault tolerance | Clear on-call coverage, strict SLOs, complete runbooks, periodic load and recovery testing |
| **Tier 2 – Medium Criticality** | Impacts some processes, but can be deferred or worked around for a limited duration | Scheduled support coverage, alerting and recovery aligned with impact level |
| **Tier 3 – Standard** | Outage has limited impact, typically reworkable or tolerates longer delays | Designated owner, basic monitoring, appropriate backups and restore procedures |

This is only an example of tier organization. Do not assume Tier 0 is always the highest tier at every company; some organizations use Tier 1 for their most critical services. Tier definitions must be established in internal policy.

### Classification criteria

Use the following criteria to determine tiers:

- Essentiality of the business processes supported by the service.
- Severity when users cannot complete tasks.
- Number and type of users affected.
- Duration the organization can operate without the service.
- Availability of workarounds and how long they can be sustained.
- Potential for failures to cascade to other services.
- Sensitivity and integrity requirements of the data.
- Legal, contractual, safety, and customer commitments.
- Ability to detect, isolate, and recover from incidents.

Do not mechanically add up scores and treat the result as absolute truth. A particularly severe safety or compliance impact may require raising the tier even if other criteria score low. Every scoring rule should include thresholds, weights, exceptions, and designated approvers.

### Example assessment matrix

A straightforward method is scoring the severity of each impact dimension, then considering duration and scope:

| Level | Customer / Business | Operations and Data | Interpretation |
|---|---|---|---|
| Low | Minor inconvenience, few affected | Can be delayed or re-run without losing important data | Can be handled via standard support processes |
| Medium | A user group or single function is disrupted | Backlog builds, but workaround exists | Requires owner tracking and clear recovery deadline |
| High | Critical process stops, many customers or revenue affected | Risk of data loss, wrong transactions, or broad disruption | Requires priority incident response and escalation |
| Critical | Essential service cannot be delivered, major consequences or safety/compliance risk | Slow recovery could cause unacceptable damage | Requires emergency procedures and authorized leadership decisions |

For example, an error causing 2% of requests to fail may be rated High if that 2% consists entirely of high-value transactions or belongs to a single region with no fallback. Conversely, a high error rate in a reporting job may have Low impact if source data remains intact and the job can rerun before the business deadline.

## 5. Linking impact to recovery objectives

Impact assessment is only useful when translated into concrete recovery requirements. Two commonly used concepts are **RTO** and **RPO**.

- **RTO (Recovery Time Objective)** is the target duration to restore a service after a disruption. For example, a two-hour RTO means the organization aims to bring the service back to a usable state within two hours of the disruption time according to the agreed measurement method.
- **RPO (Recovery Point Objective)** is the maximum acceptable data loss, usually expressed as a data time window. For example, a 15-minute RPO means the recovery plan is designed to limit potential data loss to at most the last 15 minutes of updates.

RTO and RPO must derive from business needs and be validated by architecture, procedures, and drill results. Do not choose objectives simply because the current platform can meet them or because a figure is popular in the industry.

Related concepts:

- **MTPD / MTD (Maximum Tolerable Period of Disruption / Maximum Tolerable Downtime):** the maximum outage duration an organization can tolerate before consequences become unacceptable.
- **MAO (Maximum Acceptable Outage):** the maximum acceptable downtime, often used in business impact analysis.
- **RTO:** target recovery time, which must fall within the defined tolerance limit.
- **RPO:** acceptable data loss limit.

Terminology and definitions for MTPD, MTD, and MAO can vary across governance frameworks. Organizations must standardize terms and calculation methods. In principle, RTO should not exceed the maximum disruption window the business process can tolerate, and must leave buffer for detection, decision-making, and recovery verification.

Examples:

| Service | Impact if disrupted | Illustrative recovery requirements |
|---|---|---|
| Payment API | Customers cannot complete transactions; direct revenue impact | Short RTO, very low RPO; must verify transactions are neither duplicated nor lost in state |
| Authentication service | Multiple applications block user logins | Short RTO; fallback plan and safe controls during switchover |
| Management reporting system | Reports update late, while source transactions still process | Longer RTO acceptable; must ensure data is fully regenerated |
| Internal document repository | Staff struggle to access documents during outage | RTO/RPO depend on document criticality and alternative access methods |

Specific values must be agreed upon by business process owners, service owners, and stakeholders. The table above only illustrates the link between consequences and requirements, not default SLAs or standards.

### Do not confuse SLOs with RTO and RPO

These objectives complement each other yet serve different purposes:

- **SLO** describes the service quality to maintain during normal operations, such as request success rate or latency over a measurement window.
- **RTO** describes the target time to recover after a disruption occurs.
- **RPO** describes the amount of data that may need to be recreated or accepted as lost after recovery.

A service with a 99.9% SLO does not automatically map to a specific RTO number. SLOs are measured over a time window and reflect an error budget; RTO/RPO support planning recovery from an incident. All three must align with service criticality and user expectations.

## 6. Impact assessment process

An assessment can be structured in the following steps:

1. **Define service scope.** Select the service and version under evaluation; identify functions, environments, boundaries, and owners. Avoid merging multiple services with different impact levels into one profile with unclear accountability.
2. **Describe processes and outcomes to protect.** Identify user journeys, business processes, business deadlines, and critical outputs provided by the service.
3. **List users and dependencies.** Identify direct callers, downstream systems, vendors, data, and shared platforms. Check both technical and organizational dependencies.
4. **Build disruption scenarios.** Consider complete outages, partial degradation, high latency, corrupted or lost data, dependency failures, overload, and deployment zone failures.
5. **Assess impact by scope and duration.** For each scenario, record who is affected, which functions fail, consequences across time horizons, and feasibility of workarounds.
6. **Determine criticality and recovery objectives.** Apply agreed classification criteria; propose appropriate RTO, RPO, support requirements, and SLOs.
7. **Confirm and approve.** Service owners, business representatives, and operations confirm assumptions, evidence, tier, and residual risks.
8. **Update profile and re-review.** Store results, review date, approvers, and change conditions that trigger the next review.

Workflow:

~~~mermaid
flowchart TD
    A["Identify service and owner"] --> B["Clarify business processes"]
    B --> C["Map users and dependencies"]
    C --> D["Build disruption scenarios"]
    D --> E["Assess scope, severity, and timing"]
    E --> F["Classify criticality"]
    F --> G["Propose RTO, RPO, and operational requirements"]
    G --> H{"Confirmed by owner and business?"}
    H -->|"Yes"| I["Update service profile"]
    H -->|"Not yet"| J["Add evidence / clarify assumptions"]
    J --> E
    I --> K["Submit to Operational Readiness Review"]
~~~

### Distinguishing facts, assumptions, and evidence

Assessment results must show the basis for each statement:

- **Evidence:** measured data, test results, contracts, approved procedures, or owner confirmation.
- **Assumptions:** unverified beliefs, such as "the vendor will recover within 30 minutes" or "the team can process manually for one hour."
- **Gaps:** missing data, unclear owners, or untested procedures.
- **Accepted risk:** residual consequences understood and accepted by an authorized party, with conditions or expiration dates.

Never turn assumptions into facts in the profile. If the number of affected users is unknown, record that data is missing and assign an action to collect it. If a manual workaround has never been rehearsed, do not use it as the sole basis to lower criticality.

## 7. Example: criticality analysis for a payment API

Suppose an e-commerce platform is preparing to release a new Payment API. The API receives payment requests from applications, calls a payment provider, stores transaction status, and publishes events to the order service.

**Purpose and dependencies:** The API sits on the checkout completion journey. Direct users are web and mobile applications; end-impacted parties are customers, support teams, and finance. Dependencies include the identity service, payment provider, transaction database, and message broker.

**Disruption scenarios and consequences:**

| Scenario | Immediate impact | Impact if prolonged | Evidence / questions to verify |
|---|---|---|---|
| API unresponsive | Customers cannot complete payments | Transactions and revenue lost or delayed; support tickets rise | Failed transaction rate, peak traffic, dashboards |
| Payment provider fails | Unable to confirm transaction status | Ambiguous transaction states may arise, requiring manual reconciliation | Timeouts, idempotency, status queries, and reconciliation process |
| Transaction database disconnected | Cannot write or read payment status | Risk of inconsistency between payment and order state | HA architecture, backups, restore tests, failover tests |
| Message broker lags | Order events delayed even though payment processed | Backlog grows; downstream systems display stale state | Queue depth, dead-letter queue, replay, and alerts |
| Deployment zone fails | Subset of requests fails or latency rises | Customers in that zone experience prolonged impact | Traffic zoning, failover, and cross-zone data checks |

From these facts, the organization might classify the API as high criticality or the equivalent tier under its internal taxonomy. However, the official tier must be confirmed by business process owners and service owners based on transaction volume, customer commitments, tolerable outage duration, and substitutability.

The team may propose a short RTO, very low RPO, transaction success rate monitoring, and business-flow alerting. To prove readiness, they must test database failover, verify behavior on vendor timeouts, validate duplicate request handling, and rehearse reconciliation. If these tests have not been executed, the profile must record them as gaps to address before the readiness decision.

### Comparison with a reporting service

An internal reporting aggregation service might use the same database or message broker without sitting on the transaction path. If reports are delayed by a few hours, staff can continue working from the source transaction system and rerun the job after recovery. This service can be classified lower than the Payment API, provided source data remains safe and business deadlines allow.

This example shows criticality does not depend merely on technology or system size. It depends on capability, users, consequences, and substitutability.

## 8. Using the service profile in Operational Readiness Review

The service profile helps ORR understand the risks that need to be managed before moving a service to production. Criticality classification should directly shape review depth:

- Mission-critical services require clear evidence of on-call coverage, escalation, redundancy, failover, backup/restore, and response drills.
- High-criticality services require SLIs/SLOs, user-impact alerting, runbooks, and tested recovery plans.
- Services tolerating longer outages still need owners, monitoring, backups, and support procedures aligned with commitments.

ORR must examine whether proposed targets are achievable. If the profile lists a 30-minute RTO while restore procedures take three hours and no failover exists, the service lacks evidence of meeting its target. If the profile rates impact as low because a manual workaround exists, yet the team has not identified who executes it or tested the procedure, that assumption must be resolved.

A high criticality rating does not automatically mean "Not ready." It indicates that higher levels of control and evidence are required. The readiness decision must be based on whether the service satisfies corresponding requirements and whether residual risks have been accepted with proper authority.

## 9. Sample content for a service profile

You can use the following structure to start a profile. Illustrative values must be replaced with verified data from the actual service.

~~~yaml
service:
  name: payment-api
  purpose: Process payment requests for orders
  owner_team: commerce-payments
  users:
    - web-store
    - mobile-store
  business_processes:
    - checkout
    - payment-confirmation
  dependencies:
    - identity-service
    - payment-provider
    - transaction-database
    - event-broker

criticality:
  tier: tier-1
  rationale: "Disruption blocks customer transaction completion"
  impact_dimensions:
    customer: high
    financial: high
    operational: medium
    compliance: "assess-required"

disruption:
  scenarios:
    - api-unavailable
    - payment-provider-timeout
    - transaction-database-unavailable
    - event-delivery-delayed
  maximum_tolerable_disruption: "business-approved"
  recovery:
    rto: "business-approved"
    rpo: "business-approved"

operations:
  support_model: "on-call"
  slo_reference: "documented-separately"
  runbook: "documented"
  last_reviewed: "YYYY-MM-DD"
  approved_by: "service-owner-and-business-owner"
~~~

This is an illustrative template, not a mandatory schema or configuration for direct deployment. Do not populate tiers, RTO/RPO, or control statuses with assumed values without approval and evidence. Organizations should standardize data fields, enum values, document reference conventions, and update workflows according to their service management system.

## 10. When should it be re-evaluated?

Criticality and impact can change even when source code does not. A service that grows its customer base, becomes a dependency for more applications, or begins handling sensitive data may require a higher criticality tier.

Re-evaluate the profile when:

- The service takes on additional business processes or critical functions.
- User volume, traffic, or served geographic scope changes significantly.
- Technical dependencies or vendors are added, removed, or changed.
- Data types, security requirements, contracts, or compliance obligations change.
- Workarounds, RTO, RPO, or SLO targets change.
- A major incident occurs, a drill fails, or larger-than-expected impact is discovered.
- Owning teams, on-call models, or support capabilities change.

The profile should record the last review date, confirmer, and next scheduled review time. After every incident, compare actual impact against predicted scenarios to refine classification, recovery targets, and operational plans.

## Conclusion

Determining criticality and disruption impact begins with understanding which processes the service supports, who uses it, which systems depend on it, and how consequences evolve across scope and duration. The service profile must store this information alongside evidence, assumptions, owners, and recovery objectives so teams can make consistent decisions.

When criticality is accurately defined, the organization has a solid basis to prioritize resources, set appropriate SLOs and RTO/RPO targets, prepare risk-aligned alerts and runbooks, and conduct focused ORRs. The profile must be updated as the service and business operations evolve so deployment and handover decisions always reflect current context.
