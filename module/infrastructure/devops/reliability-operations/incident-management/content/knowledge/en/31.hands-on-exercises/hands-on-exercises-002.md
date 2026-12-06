# Build a Service Catalog, Responsibility Matrix, and On-Call Escalation Tree

> **Chapter:** Hands-on Exercises  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Objective:** Build an actionable service catalog for incident response, define who owns each service and decision, and design an on-call escalation tree so alerts reach the right person, get acknowledged, and escalate on time. This exercise connects three components: **service catalog → responsibility → on-call dispatch**.

This lesson uses a fictional company providing a ticketing platform. Service names, teams, schedules, contact references, and thresholds in the examples are training data. Replace them with owner-approved details if applied in an organization. Do not store personal phone numbers, private emails, tokens, or sensitive contact details in public module documentation.

## 1. Learning Outcomes

After this exercise, you will be able to:

1. Build a service catalog with stable identifiers, tier/criticality, owners, dependencies, runbooks, dashboards, SLOs, and escalation policies.
2. Distinguish between service owner, technical owner, business owner, on-call responder, and incident commander.
3. Draw a dependency map to determine which services must be paged when a foundational component fails.
4. Create a RACI matrix for detection, triage, containment, recovery, communication, and incident closure.
5. Design a role-based contact directory and primary/secondary on-call schedules with clear coverage.
6. Build routing rules by service, environment, severity, and domain; handle alerts requiring multi-team coordination.
7. Distinguish ACK, ownership acceptance, investigation start, and alert resolution.
8. Design two-axis escalation: missed ACK and increasing impact.
9. Validate edge cases such as staffing gaps, leave, shift swaps, vendor unavailability, time zones, and paging provider outages.
10. Rehearse a call tree, measure response times, evaluate orphan alerts, and improve the process.

## 2. Fictional Scenario

The fictional company **Northstar Tickets** operates an online ticketing platform. Users search events, reserve seats, pay, and receive confirmations. When checkout fails, multiple teams may be affected simultaneously:

- Booking API fails to create orders.
- Identity Gateway fails to authenticate users or workloads.
- Payment Adapter fails to confirm transactions.
- Notification Worker fails to send confirmations.
- Data Export Job fails to generate end-of-day reports.

An alert containing only a pod or host name does not indicate who holds business accountability. A flat list of on-call names does not indicate who holds decision authority. Therefore, the organization needs a catalog with clear owners and dependencies, a responsibility matrix, and a testable on-call escalation tree.

### 2.1. Service Diagram

```mermaid
flowchart TD
    U[Customer] --> WEB[Web / Mobile]
    WEB --> ID[Identity Gateway]
    WEB --> BOOK[Booking API]
    BOOK --> PAY[Payment Adapter]
    BOOK --> DB[(Booking Store)]
    PAY --> PSP[External Payment Provider]
    BOOK --> Q[Event Queue]
    Q --> NOTIFY[Notification Worker]
    Q --> EXPORT[Data Export Job]
    ID --> IAM[Identity Platform]
    BOOK --> OBS[Telemetry Platform]
    PAY --> OBS
    NOTIFY --> OBS
```

The dependency map must represent both **runtime dependencies** and **operational dependencies**. For example, Booking API depends on Identity Gateway and Booking Store to serve requests; it also depends on the telemetry platform for responders to observe system health. If the telemetry platform fails, the service may keep running, but confidence in incident decisions drops.

## 3. Distinguishing Owner Types

| Role | Accountable / Responsible For | Not Granted by Default |
| --- | --- | --- |
| **Business Owner** | Business outcomes, customer priorities, commercial impact, and accepting business trade-offs | Modifying production config or accepting all security risks |
| **Service Owner** | Service lifecycle, SLOs, readiness, funding, and long-term remediation | Unilaterally approving every emergency action outside authority |
| **Technical Owner** | Architecture, implementation, dependencies, and technical debt | Representing business for all decisions |
| **Primary On-call** | Receiving pages, initial triage, updates, and initial technical coordination | Acting as Incident Commander for every incident |
| **Secondary On-call** | Backup, specialist support, or taking over when primary fails to ACK | Bypassing primary outside policy |
| **Incident Commander (IC)** | Incident coordination, priorities, role assignment, cadence, decisions, and authority-based escalation | Directly owning all technical remediation |
| **Security Incident Lead (SIL)** | Security scope, threat response, containment, and security evidence | Unilaterally deciding all business or data trade-offs |
| **Data Owner** | Data correctness, access permissions, reconciliation, and domain data handling | Accepting all privacy/legal obligations |
| **Communications Lead** | Messaging content, audience, cadence, and approved updates | Publishing unverified claims |
| **Vendor/Partner Liaison** | Point of contact and workflow for coordinating with vendors | Sharing raw evidence outside agreements |
| **Scribe** | Timeline, decision log, actions, owners, and evidence references | Overriding the IC on severity decisions |

One person may hold multiple hats during a minor incident if policy permits, but they must explicitly state which hat they are wearing at each point. In major incidents, separate roles to reduce conflicts of interest and cognitive load.

## 4. What Is a Service Catalog and Which Decisions Must It Support?

A service catalog is a structured record of services, owners, dependencies, criticality, operations, and escalation paths. A good catalog quickly answers:

- What does this service do and who uses it?
- Who is ultimately accountable for the service?
- Which team receives alerts first and which team backs them up?
- Which components does it depend on, and which services rely on it?
- Where are the runbook, dashboard, SLO, and recovery procedures?
- What data is processed and who is the Data Owner?
- Does the service require 24/7 coverage, specific RTO/RPO, or vendor support?
- When an alert is not acknowledged, whom does the paging system call next?
- Who has authority to accept residual risk or approve recovery?

The catalog is not an employee directory or full architecture document. It is an index linking to authoritative sources.

## 5. Designing the Service Catalog Schema

Use the following field groups. Organizations may rename fields, but must preserve semantics and validation rules.

| Group | Field | Meaning |
| --- | --- | --- |
| Identity | service_id | Stable, unique ID used in alert labels |
| Identity | display_name, description | Human-readable name and purpose |
| Business | business_capability, business_owner_role | Business capability and accountable business role |
| Criticality | tier, criticality_rationale | Tier and classification rationale |
| Ownership | service_owner_team, service_owner_role, technical_owner_role | Owning team and roles |
| On-call | primary_schedule, secondary_schedule, escalation_policy | On-call schedules and escalation policy |
| Incident | incident_commander_pool, security_contact_role | Coordination and security roles |
| Data | data_owner_role, data_classification | Data accountability and classification |
| Dependency | depends_on, used_by | Runtime and operational dependencies |
| Operations | runbook_ref, dashboard_ref, slo_ref | Links to operational documentation |
| Resilience | rto_ref, rpo_ref, recovery_runbook_ref | References to approved recovery targets and guides |
| Support | support_hours, vendor_support_ref | Support hours and external partner references |
| Alerting | alert_labels, paging_policy_id | Labels and routing |
| Governance | lifecycle, last_reviewed, next_review_due | Lifecycle state and review schedule |

### 5.1. Service Identifiers

Use stable, lowercase, readable IDs that do not depend on team names or individual names. For example:

- `booking-api`
- `identity-gateway`
- `payment-adapter`
- `notification-worker`
- `data-export-job`

Avoid IDs like `team-a-service` if a service might transfer teams. Changing a display name should never alter the `service_id` or break dashboard/alert links.

### 5.2. Tier and Criticality

An illustrative model:

| Tier | Characteristics | Operational Guidance |
| --- | --- | --- |
| **Tier 0** | Control plane or foundational capability depended upon by many services | Dedicated coverage and escalation; tightly controlled changes |
| **Tier 1** | Core business journey with major impact if disrupted | 24/7 on-call per operational need; tested runbooks and recovery |
| **Tier 2** | Supporting capability with workarounds or tolerable latency | Business-hours coverage or risk-based on-call |
| **Tier 3** | Reporting/internal/low-criticality; can be deferred | Best effort or published support window |

Tiers are internal conventions, not universal standards. Classify services based on business impact, customer impact, dependency fan-out, data sensitivity, regulatory/contractual obligations, RTO/RPO, and workaround feasibility. Do not assign Tier 1 simply because a team wants fewer pages, or assign Tier 3 merely because a service has low traffic.

## 6. Example Service Catalog for Northstar Tickets

Below is mock data for practice. Team aliases and roles are not real contacts.

| service_id | Tier | Service Owner Team | Primary Schedule | Secondary Schedule | Business Capability |
| --- | --- | --- | --- | --- | --- |
| booking-api | Tier 1 | team-booking | sched-booking-primary | sched-platform-secondary | Create and manage bookings |
| identity-gateway | Tier 0 | team-identity | sched-identity-primary | sched-platform-secondary | Authenticate users and workloads |
| payment-adapter | Tier 1 | team-payments | sched-payments-primary | sched-platform-secondary | Authorize and confirm payments |
| notification-worker | Tier 2 | team-messaging | sched-messaging-primary | sched-platform-secondary | Send confirmations and notifications |
| data-export-job | Tier 3 | team-data-ops | sched-dataops-business-hours | sched-dataops-secondary | Reporting and data export |

### 6.1. Example YAML Record

A catalog record can be represented as follows:

```yaml
service_id: booking-api
display_name: Booking API
description: Creates and manages customer bookings
business_capability: ticket-booking
tier: tier-1
criticality_rationale:
  customer_journey: checkout
  workaround: limited
  dependency_fanout: high
ownership:
  business_owner_role: booking-business-owner
  service_owner_team: team-booking
  service_owner_role: booking-service-owner
  technical_owner_role: booking-tech-lead
  data_owner_role: booking-data-owner
on_call:
  primary_schedule: sched-booking-primary
  secondary_schedule: sched-platform-secondary
  escalation_policy: ep-tier1-service
incident:
  incident_commander_pool: pool-incident-commanders
  security_contact_role: security-incident-lead
  communications_role: incident-communications
data:
  classification: confidential-business
  systems_of_record:
    - booking-store
dependencies:
  runtime:
    - identity-gateway
    - payment-adapter
    - booking-store
    - event-queue
  operational:
    - telemetry-platform
operations:
  runbook_ref: docs/runbooks/booking-api
  dashboard_ref: dashboards/booking-api-overview
  slo_ref: slo/booking-api
resilience:
  rto_ref: continuity-plan/booking-api
  rpo_ref: continuity-plan/booking-store
  recovery_runbook_ref: docs/recovery/booking-api
support:
  support_hours: 24x7
  vendor_support_ref: partner-directory/payment-provider
alerting:
  required_labels:
    - service
    - environment
    - severity
    - domain
    - team
governance:
  lifecycle: active
  last_reviewed: 2026-11-15
  next_review_due: 2027-02-15
```

RTO/RPO values reference an approved continuity plan rather than being filled in with arbitrary numbers. When specific values exist, specify units, scope, and approval source. A service with multiple data stores may have different targets per data class.

### 6.2. Short Records for Remaining Services

```yaml
services:
  - service_id: identity-gateway
    tier: tier-0
    owner_team: team-identity
    primary_schedule: sched-identity-primary
    secondary_schedule: sched-platform-secondary
    depends_on: [identity-platform, key-management, telemetry-platform]

  - service_id: payment-adapter
    tier: tier-1
    owner_team: team-payments
    primary_schedule: sched-payments-primary
    secondary_schedule: sched-platform-secondary
    depends_on: [identity-gateway, external-payment-provider, event-queue]

  - service_id: notification-worker
    tier: tier-2
    owner_team: team-messaging
    primary_schedule: sched-messaging-primary
    secondary_schedule: sched-platform-secondary
    depends_on: [event-queue, notification-provider]

  - service_id: data-export-job
    tier: tier-3
    owner_team: team-data-ops
    primary_schedule: sched-dataops-business-hours
    secondary_schedule: sched-dataops-secondary
    depends_on: [booking-store, analytics-store, object-storage]
```

This short list is illustrative only; complete records must include all mandatory fields defined by the agreed schema.

## 7. Building an Actionable Incident Dependency Map

A dependency map must show dependency direction and dependency type, rather than merely listing related components.

| Service | Runtime Dependencies | Operational Dependencies | Downstream Services |
| --- | --- | --- | --- |
| identity-gateway | Identity Platform, Key Management | Telemetry, DNS | booking-api, payment-adapter |
| booking-api | identity-gateway, payment-adapter, booking-store, event-queue | Telemetry, secrets delivery | notification-worker, data-export-job |
| payment-adapter | identity-gateway, payment provider, event-queue | Telemetry, secrets delivery | booking-api |
| notification-worker | event-queue, notification provider | Telemetry | Customer notification |
| data-export-job | booking-store, analytics-store, object storage | Scheduler, telemetry | Finance/Operations reports |

### 7.1. Distinguishing Mandatory vs. Degraded Dependencies

A service may depend on telemetry for observability yet continue serving requests if telemetry goes down. Conversely, the identity gateway may be a hard dependency for checkout. Tag dependency types:

- **Hard runtime:** journey cannot complete when the dependency fails.
- **Degraded runtime:** service operates with limitations or queues/workarounds.
- **Operational:** required for deployment, monitoring, paging, or recovery.
- **Business/data:** required for reconciliation, reporting, or downstream processes.
- **External/vendor:** operated by a partner with separate SLAs and escalation paths.

### 7.2. Blast Radius

When a dependency fails, use the catalog to identify affected downstream services and business capabilities. Document both dependency fan-out and failure modes:

- Identity Gateway failure: login, checkout, and service-to-service authentication may all be affected.
- Event Queue failure: checkout may still accept orders, while notifications and exports are delayed.
- Notification Provider failure: bookings may succeed while confirmations are delayed.
- Telemetry failure: services may still run, but detection and response confidence drop.
- Object Storage failure: data exports may fail without necessarily impacting checkout.

Do not infer downstream outages solely from dependency names; inspect timeouts, fallbacks, caches, queues, and actual user journeys.

## 8. Defining Ownership Across Multi-Team Dependencies

A service may require coordination across multiple teams. Distinguish:

- **Accountable owner:** person/role ultimately accountable for the outcome.
- **Operational responder:** person receiving the page and performing initial handling.
- **Technical contributor:** team with domain expertise for a specific dependency.
- **Decision authority:** person authorized to approve specific actions.
- **Consulted stakeholder:** team that needs to be consulted.
- **Informed audience:** team that receives status updates.

For example: when Booking API cannot create orders due to Payment Adapter, Booking on-call still receives the checkout journey alert and coordinates initial triage. Payment on-call is responsible for investigating the adapter. The Incident Commander maintains coordination cadence. The Data Owner confirms transaction states. Do not bounce alerts back and forth between teams just because symptoms appear at the caller.

### 8.1. Alert Ownership Rules

Every alert needs:

1. An accurate `service` label.
2. A primary team/route to receive the initial page.
3. A runbook or triage reference.
4. Severity and trigger conditions.
5. Specific actions the recipient can take.
6. A backup route if there is no ACK.
7. Dependency/partner escalation paths if needed.
8. An owner responsible for reviewing the alert when the service changes.

If the service or team cannot be determined from an alert, that is a telemetry or catalog quality defect that must be fixed.

## 9. Creating a RACI Responsibility Matrix

RACI answers who executes, who is ultimately accountable, who must be consulted, and who must be informed. Each activity should have one clear `A`. Avoid multiple `A`s that blur decision-making.

### 9.1. Sample RACI for the Incident Lifecycle

| Activity | IC | Service On-call | Service Owner | Security Lead | Data Owner | Comms Lead | Change/Risk Authority |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Receive page and technical triage | I | **A/R** | C | C | I | I | I |
| Declare incident | **A/R** | C | C | C | I | I | I |
| Assess service severity | **A** | R | C | C | C | I | I |
| Assess security scope | C | C | I | **A/R** | C | I | I |
| Service containment | **A** | R | C | C | I | I | C |
| Security containment | C | C | I | **A/R** | C | I | C |
| Approve emergency change | C | R | C | C | I | I | **A** |
| Restore service | C | R | **A** | C | C | I | C |
| Data reconciliation | I | C | C | C | **A/R** | I | C |
| Accept residual risk | C | I | C | C | C | I | **A/R** |
| Draft customer update | **A** | C | C | C | C | **R** | I |
| Service follow-up handoff | I | R | **A** | C | C | I | I |
| Security follow-up handoff | I | C | I | **A/R** | C | I | I |
| Data follow-up handoff | I | C | C | C | **A/R** | I | I |
| Close incident per policy | **A** | R | C | C/sign-off | C/sign-off | I | C |
| Post-incident review | **A** | R | R | R | R | C | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Each row has only one `A`; domain sign-offs are mandatory preconditions before the IC closes the incident and do not create an additional accountable owner for the closure decision. Change/Risk Authority represents the role empowered to approve emergency changes or risk acceptance under policy. If one person holds multiple roles, still record which capacity and authority are being exercised.

### 9.2. RACI Quality Checks

- Each activity has exactly one accountable owner or clear authority rule.
- Executors have the permissions and skills to perform the work.
- Approvers are not hidden behind a generic mailing list.
- Security, Data, Privacy, and Legal are involved when required by decision type.
- RACI covers after-hours operations and backups.
- Every role has a contact reference resolvable in the directory.
- Handoffs have both a sender and a receiver, not just "receiving team".

## 10. Designing a Role-Based Contact Directory

The directory must provide durable contact paths. Training documents and the service catalog should store **role aliases or group references**, never personal phone numbers.

Example role references:

| Role Reference | Purpose | Resolution Source |
| --- | --- | --- |
| pool-incident-commanders | Page IC when coordination is needed | Paging platform / protected directory |
| team-booking-oncall | Booking primary/secondary | On-call schedule |
| team-identity-oncall | Identity service responders | On-call schedule |
| team-payments-oncall | Payment responders | On-call schedule |
| security-incident-lead | Security incident lead | Security duty schedule |
| privacy-duty-contact | Procedural privacy consultation | Restricted duty directory |
| data-protection-owner | Data owner/approver | Data governance directory |
| incident-communications | Communications lead | Communications rota |
| vendor-payment-escalation | Partner support contact | Approved vendor directory |

### 10.1. Minimum Directory Fields

- Stable `role_id` / `group_id`.
- Purpose and support scope.
- Primary schedule and backup schedule.
- Official contact channel.
- Fallback / out-of-band channel.
- Coverage hours and time zone.
- Escalation rules.
- Authority and decision limits.
- Owner of the directory entry.
- Last verified date and next review date.

Do not record personal phone numbers, home addresses, private messaging accounts, or sensitive data in the catalog. The paging platform or protected directory is the authoritative source for resolving who is currently on duty.

## 11. Scheduling Primary and Secondary On-Call

An on-call schedule must provide continuous coverage matching service requirements, not just list names for a sample week.

### 11.1. Scheduling Rules

1. Identify approved service tier and support hours.
2. Assign primary and secondary responders for every interval.
3. Check time zones, daylight saving time if applicable, holidays, and leave calendars.
4. Ensure shift-change handoffs exist.
5. Verify responders have required devices, access, and runbooks.
6. Maintain a swap/override process with approver auditing.
7. Verify schedules have no unintentional gaps or overlaps.
8. Verify that secondary responders can receive pages and take over.
9. Define backups for paging provider or SSO outages.
10. Rehearse test pages and confirm ACKs.

### 11.2. Sample Weekly Schedule

| Service | Window | Primary | Secondary | IC Pool | Coverage |
| --- | --- | --- | --- | --- | --- |
| booking-api | Mon 00:00–Sun 24:00 UTC | sched-booking-primary | sched-platform-secondary | pool-incident-commanders | 24x7 |
| identity-gateway | Mon 00:00–Sun 24:00 UTC | sched-identity-primary | sched-platform-secondary | pool-incident-commanders | 24x7 |
| payment-adapter | Mon 00:00–Sun 24:00 UTC | sched-payments-primary | sched-platform-secondary | pool-incident-commanders | 24x7 |
| notification-worker | 08:00–20:00 UTC | sched-messaging-primary | sched-platform-secondary | pool-incident-commanders | Extended hours |
| data-export-job | Mon–Fri business hours | sched-dataops-business-hours | sched-dataops-secondary | pool-incident-commanders | Business hours + batch escalation |

This table omits individual names. Actual schedules must be managed in a paging/on-call platform to handle swaps, absences, ACKs, and auditing.

### 11.3. Coverage Checks

A valid schedule must answer:

- Who is primary at any specific UTC timestamp?
- If primary takes unexpected leave, who is authorized to swap shifts?
- If primary does not ACK, is secondary paged automatically?
- If neither ACKs, which duty management group receives the escalation?
- Who covers the service during holidays?
- During shift overlap, who serves as incident lead?
- How can test pages be sent without triggering false incidents?

## 12. Building the On-Call Escalation Tree (Call Tree)

A call tree defines how alerts flow from the system to accountable responders, and then to backups/escalations.

```mermaid
flowchart TD
    A[Alert rule fires] --> B[Alert router]
    B --> C{Service and domain labels}
    C --> D[Primary service on-call]
    C --> S[Security on-call if security signal]
    D --> E{ACK within policy window?}
    E -- Yes --> F[Responder triages and updates]
    E -- No --> G[Secondary on-call]
    G --> H{ACK within next window?}
    H -- Yes --> F
    H -- No --> I[Service escalation manager]
    I --> J[Incident Commander pool]
    F --> K{Severity or blast radius increases?}
    K -- Yes --> J
    K -- No --> L[Work incident and communicate]
    S --> J
    J --> M[Add specialist roles as needed]
```

A call tree must have two independent branches:

- **No-ACK escalation:** the paged responder fails to acknowledge within the policy window.
- **Impact escalation:** evidence shows severity, blast radius, or risk type increasing, even if a responder has already ACKed.

An ACK does not prevent impact escalation. Conversely, an unacknowledged alert does not automatically prove higher severity; it indicates a response coverage problem.

## 13. Defining ACK, Engage, and Resolve

| State | Meaning | Evidence |
| --- | --- | --- |
| **Delivered** | Paging system sent the notification | Delivery event |
| **ACKed** | A responder confirmed receipt of the page | ACK event tied to actor |
| **Engaged** | Responder opened the incident/task, checked signals, and posted status | Incident note/timeline |
| **Owned** | A person/role holds coordination responsibility for the workstream | Owner field and handoff |
| **Mitigated** | Impact-reduction measure applied and verified | Change/evidence reference |
| **Resolved** | Recovery criteria met per defined gates | Recovery gates |
| **Closed** | Incident closed per policy; residuals assigned to owners | Closure record |

ACK does not mean resolved. An ACK message like "seen" without an owner, ETA, or next update may not qualify as engaged.

### 13.1. Useful ACK Template

```text
ACK: INC-2026-041
Responder role: booking-primary
Time: 2026-12-01T09:14:00Z
Status: Engaged
Initial scope: checkout requests in region-a
Next action: verify payment-adapter dependency and synthetic result
Next update: 09:20Z
Escalation needed: Security review requested for authorization signal
```

Do not put phone numbers or personal data into the timeline. The paging system maintains actor identity and delivery audit logs.

## 14. Designing an Escalation Policy

The durations below are training examples. Real thresholds must reflect severity policy, service tier, support contracts, coverage, and responder actionability.

| Level / Condition | Step | Recipient | Purpose |
| --- | --- | --- | --- |
| SEV-1 production | Immediate | Primary + IC pool in parallel; Security if security domain | Start rapid coordination |
| SEV-1 no ACK | After 2 minutes | Secondary + duty manager | Ensure human acknowledgment |
| SEV-1 still no ACK | After 5 minutes | Engineering escalation manager | Add authority |
| SEV-1 impact keeps rising | Upon confirmation | Business owner + Communications + domain leads | Coordinate decisions and messaging |
| SEV-2 production | Primary first | Primary service on-call | Triage per runbook |
| SEV-2 no ACK | After 5 minutes | Secondary on-call | Backup |
| SEV-2 exceeds impact threshold | Upon confirmation | IC pool + dependency owner | Elevate response |
| SEV-3 | Per support window | Service team queue/on-call per policy | Scheduled handling |
| Security/privacy signal | Per security policy | Security on-call; Privacy/Legal as needed | Determine scope and obligations |

### 14.1. Escalation Stop Conditions

- Recipient confirms ACK/engaged.
- Clear owner takes over.
- Incident Commander assumes role when required by policy.
- Paging platform logs delivery and escalation.
- If primary channel fails, tested fallback is used.
- Stop paging the entire list once an owner has accepted, unless policy requires parallel response.

### 14.2. Escalation Must Not Depend on a Single Individual

If one person is primary for multiple Tier 1 services, the schedule may be unsustainable. Evaluate concurrent pages, sleep/fatigue, incident overlap, specialist coverage, and limits on simultaneous incidents one responder can coordinate.

## 15. Routing Alerts by Labels

Alert routing requires consistent labels. Reference label set:

| Label | Example | Purpose |
| --- | --- | --- |
| service | booking-api | Identify service |
| team | team-booking | Team receiving page |
| environment | production | Separate prod/staging/lab |
| severity | critical/warning/info | Response level |
| domain | reliability/security/data | Select specialty |
| customer_impact | high/medium/low/unknown | Classify impact |
| region | region-a | Scope isolation |
| runbook | booking-api-triage | Handling guide |
| escalation_policy | ep-tier1-service | Paging policy |

Do not use high-cardinality labels like order ID, request ID, email, user ID, or raw IP as metric or alert labels. Those values belong in access-controlled logs/traces with appropriate retention.

### 15.1. Alertmanager Routing Example

This is an illustrative notification routing configuration. It does not replace on-call schedules or ACK-aware escalation in a paging platform.

```yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - matchers:
        - environment="production"
        - domain="security"
      receiver: security-oncall
      continue: true

    - matchers:
        - environment="production"
        - severity="critical"
      receiver: incident-commander-pool
      continue: true

    - matchers:
        - environment="production"
        - team="team-booking"
      receiver: booking-oncall

    - matchers:
        - environment="production"
        - team="team-payments"
      receiver: payments-oncall

    - matchers:
        - environment="staging"
      receiver: staging-triage

receivers:
  - name: platform-oncall
  - name: security-oncall
  - name: incident-commander-pool
  - name: booking-oncall
  - name: payments-oncall
  - name: staging-triage
```

This is a routing skeleton for illustration and cannot send notifications on its own because receivers only have logical names. Production configs require real receiver integrations, securely managed secrets, and routing tests. Route order matters; `continue: true` allows alerts to match subsequent routes—for example, a critical security signal pages both Security and the IC pool. Test label combinations to prevent dropped or duplicate pages.

### 15.2. Alertmanager Is Not a Paging Schedule

Alertmanager handles grouping, waiting, repeating, and routing. Determining who is currently on call, handling ACKs, no-ACK timeouts, and escalating from primary to secondary typically belong in a paging/on-call platform or incident management system. Do not simulate ACK escalation solely with repeat notifications—repeated alerts do not know whether a responder has taken ownership.

## 16. Routing Matrix for Sample Services

| Alert | Service | Severity | Domain | Primary Route | Parallel Route |
| --- | --- | --- | --- | --- | --- |
| Checkout success ratio breach | booking-api | critical | reliability | team-booking primary | IC pool |
| Identity token validation spike | identity-gateway | critical | security | team-identity primary | Security on-call + IC pool |
| Provider authorization failures | payment-adapter | warning/critical by impact | reliability/security | team-payments primary | Security if compromise signal |
| Notification backlog | notification-worker | warning | reliability | team-messaging primary | Booking informed if customer impact |
| Export job missed deadline | data-export-job | warning | data | team-data-ops schedule | Data Owner |
| Audit source missing | telemetry-platform | critical if coverage affects response | security/observability | platform on-call | Security on-call + IC pool |

Severity must be assessed by alert policy or responders based on impact. Do not classify every payment error as a security incident; look for signals of identity misuse, credential compromise, or unauthorized activity.

## 17. Coverage for Vendors and External Dependencies

Services relying on vendors need contact references and escalation contracts:

- Vendor service/status page.
- Purchased support tier and support hours.
- Case/incident submission portal.
- Contractual response targets and severity mapping.
- Customer/partner account owner.
- Fallback verification channel.
- Shareable data scope and disclosure limits.
- Bridge call procedure and time zone.
- Escalation rules when a vendor is unresponsive.
- Internal owner continuing the incident if the vendor is unavailable.

Vendor support never replaces internal incident ownership. The company remains responsible for managing user impact and deciding mitigations on its own systems.

## 18. Shift Handoff Procedure

Handoffs should be concise while preserving full context:

1. Open Incident IDs and current severity.
2. Affected services, regions, customer journeys, and dependencies.
3. Current state: detected, investigating, contained, recovering, or monitoring.
4. Verified facts, hypotheses, and unknowns.
5. Actions taken, executors, and change references.
6. Residual risks, temporary controls, and deadlines.
7. Firing/silenced alerts and reasons.
8. Next update, next action, and escalation triggers.
9. Who currently serves as IC/SIL/Ops/Data/Comms lead.
10. Receiving responder confirms takeover.

Do not simply post a chat link and log off. The outgoing responder must verify the incoming responder has seen the incident and knows what comes next.

### 18.1. Handoff Template

```text
SHIFT HANDOFF
Incident: INC-2026-041
Service: booking-api
Severity: SEV-2
Current state: contained; recovery validation ongoing
Impact: checkout completion reduced in region-a
Verified: payment provider 503 rate elevated; no confirmed data exposure
Unknown: partner-side recovery ETA
Actions: traffic shifted to approved fallback; queue preserved
Current owners: IC=pool-incident-commanders; Ops=team-booking
Next action: validate pending payment outcomes with Data Owner
Next update: 09:30 UTC
Escalate if: completion SLI remains below agreed threshold or cross-tenant signal appears
Receiving responder: booking-secondary
Accepted at: [UTC timestamp]
```

## 19. Directory Governance and Access Control

Contact directories and on-call schedules can contain sensitive personnel data. Design role-based permissions:

| Data | Who Needs Access | Control |
| --- | --- | --- |
| Service owner role/team | Employees and responders | May reside in internal catalog |
| Schedule alias | Responders and authorized users | Directory permission |
| Current on-call person | People needing to page/respond | Paging platform |
| Personal phone number | Authorized systems/roles only | Protected directory; never export to Markdown |
| Vendor contact | Partner liaison, relevant incident roles | Approved partner directory |
| Security duty contact | Security / authorized incident roles | Restricted directory |
| Swap/absence history | Schedule owner/admin | Audit and retention |

Publicly readable catalogs in repositories should contain aliases only. Do not store personal phone numbers, home addresses, family details, detailed leave calendars, or tokens in YAML/Markdown. Directory updates require auditing, ownership, and an offboarding process.

## 20. Checking On-Call Readiness

Assigning someone as primary without access permissions or runbook familiarity does not create real coverage.

Checklist for each schedule:

- [ ] At least one primary and backup meeting coverage requirements.
- [ ] On-call responder has ACKed a test page within the check period.
- [ ] Access to dashboards, logs, runbooks, and incident tools verified.
- [ ] Break-glass process approved and understood.
- [ ] Knows how to engage IC, Security, Data Owner, and vendors.
- [ ] Paging device and connectivity tested.
- [ ] Procedure exists for SSO or paging platform outages.
- [ ] Shift handoff process established.
- [ ] Concurrency limits and backups exist for simultaneous incidents.
- [ ] Training provided for service and dependency changes.

Readiness must be checked periodically and after every schedule, permission, or service ownership change.

## 21. Exercise A — Build a Service Catalog

### 21.1. Task

Create a catalog for Northstar Tickets' five services:

- `booking-api`
- `identity-gateway`
- `payment-adapter`
- `notification-worker`
- `data-export-job`

Each record must include:

1. `service_id`, `display_name`, `description`.
2. Business capability and tier.
3. Criticality rationale.
4. Business owner role, service owner team, technical owner role.
5. Primary/secondary schedules and escalation policy.
6. Incident commander pool and security contact role.
7. Data owner role, classification, and systems of record.
8. Runtime/operational dependencies.
9. Runbook, dashboard, SLO, and recovery references.
10. Support hours, vendor reference, RTO/RPO sources.
11. Required alert labels.
12. Lifecycle, last reviewed, and next review due.

### 21.2. Template

```yaml
service_id: ""
display_name: ""
description: ""
business_capability: ""
tier: ""
criticality_rationale:
  customer_journey: ""
  workaround: ""
  dependency_fanout: ""
ownership:
  business_owner_role: ""
  service_owner_team: ""
  service_owner_role: ""
  technical_owner_role: ""
  data_owner_role: ""
on_call:
  primary_schedule: ""
  secondary_schedule: ""
  escalation_policy: ""
incident:
  incident_commander_pool: ""
  security_contact_role: ""
  communications_role: ""
data:
  classification: ""
  systems_of_record: []
dependencies:
  runtime: []
  operational: []
operations:
  runbook_ref: ""
  dashboard_ref: ""
  slo_ref: ""
resilience:
  rto_ref: ""
  rpo_ref: ""
  recovery_runbook_ref: ""
support:
  support_hours: ""
  vendor_support_ref: ""
alerting:
  required_labels: [service, environment, severity, domain, team]
governance:
  lifecycle: active
  last_reviewed: ""
  next_review_due: ""
```

### 21.3. Catalog Validation

- No duplicate `service_id` values.
- Every owner/team/schedule/policy reference resolves.
- No active service lacks a primary or backup meeting coverage requirements.
- Dependency references point to registered services or external dependencies.
- No unexplained dependency cycles.
- Tiers have rationale, not just labels.
- Runbook/dashboard/SLO references are accessible to responders.
- RTO/RPO cite approved sources.
- Sensitive data is not copied into the catalog.
- Valid `last_reviewed` and `next_review_due` dates exist.

## 22. Exercise B — Build RACI and Decision Authority

### 22.1. Task

Use these roles: IC, Service On-call, Service Owner, Security Lead, Data Owner, Communications Lead, Privacy/Legal, Vendor Liaison, and Scribe.

Create a RACI for these activities:

- Declare incident.
- Severity assessment.
- Security scope assessment.
- Containment.
- Emergency change approval.
- Customer data reconciliation.
- Service restore.
- Customer/status-page communication.
- Vendor escalation.
- Residual risk acceptance.
- Handoff.
- Closure.
- Post-incident review.

### 22.2. Mandatory Questions

1. Who is authorized to declare an incident after hours?
2. Who can approve disabling payment integration?
3. Who verifies pending transactions are not lost or duplicated?
4. When unauthorized access to personal data is suspected, who engages Privacy/Legal?
5. Who decides whether customer communication has sufficient evidence?
6. Who assumes ownership when the Service Owner is absent?
7. If Security and the Service Owner disagree on reopening traffic, who is the escalation authority?
8. Who records the decision log and who confirms handoff?
9. Which decisions require dual approval?
10. Which RACI paths need tabletop testing?

Do not resolve disagreements by making everyone `A`. Specify decision authority by decision type and define the escalation mechanism.

## 23. Exercise C — Design Call Tree and Escalation

### 23.1. Task

Design routing for these alerts:

| Alert | Suggested Labels | Required Outcome |
| --- | --- | --- |
| Booking checkout SLI breach | service=booking-api, severity=critical, domain=reliability | Booking primary + IC pool |
| Identity suspicious token use | service=identity-gateway, severity=critical, domain=security | Identity primary + Security + IC pool |
| Payment provider latency | service=payment-adapter, severity=warning, domain=reliability | Payments primary |
| Notification backlog | service=notification-worker, severity=warning, domain=reliability | Messaging primary |
| Export deadline missed | service=data-export-job, severity=warning, domain=data | Data Ops schedule + Data Owner |

Define:

- ACK window per severity.
- No-ACK escalation recipient.
- Parallel notifications when needed.
- Impact escalation triggers.
- When to page the IC pool.
- Fallback if the paging platform or SSO fails.
- Stop conditions for paging/repeats.
- Required audit fields.

### 23.2. Sample Escalation Table

| Condition | Action | Recipient | Expected Outcome |
| --- | --- | --- | --- |
| SEV-1 declared | Page immediately | Primary + IC pool; Security if relevant | Coordinator and responder engaged |
| Primary no ACK in 2 minutes | Page secondary | Secondary schedule | Backup takes responsibility |
| No ACK in 5 minutes | Escalate duty manager | Engineering duty manager | Authority handles coverage |
| Impact expands | Parallel page domain owners | Dependency/service owners | Increased handling capacity |
| Security signal confirmed | Page Security Lead | Security on-call | Scope/containment has an owner |
| Vendor intervention needed | Open case via approved channel | Vendor liaison | Partner case ID and ETA |

Durations are lab assumptions. Do not use them as default production policy.

## 24. Exercise D — Test Routing and No-ACK

Run a tabletop or test page in a paging sandbox environment. Do not send test pages to staff outside the agreed scope.

### 24.1. Test Cases

| ID | Setup | Expectation |
| --- | --- | --- |
| RT-01 | Booking SEV-2 alert | Booking primary receives page |
| RT-02 | Primary ACKs on time | Secondary is not paged by no-ACK rule |
| RT-03 | Primary does not ACK | Secondary receives page after timeout |
| RT-04 | Primary and secondary do not ACK | Duty manager/IC escalation receives page |
| RT-05 | Alert `domain=security, severity=critical` | Security and IC both receive page |
| RT-06 | Staging alert | Production on-call is not paged |
| RT-07 | Invalid service label | Alert lands in owned triage queue; not dropped |
| RT-08 | Paging provider failure | Fallback contact process activates |
| RT-09 | Shift swap during open incident | Incoming shift ACKs handoff |
| RT-10 | Two concurrent incidents on same team | Backup and concurrency handling active |

### 24.2. Test Evidence

- Alert ID and labels.
- Notification delivery timestamp.
- Primary/secondary ACK timestamps.
- Escalation event.
- Actual recipient per schedule.
- Route result and receiver.
- Handoff/ownership event.
- Time from firing to engaged responder.
- Any route misses, duplicates, or stale schedules.

Do not store phone numbers or screenshots containing personal contact info in submissions. Use event IDs and role aliases.

## 25. Exercise E — Cross-Service Incident Drill

### 25.1. Scenario

During peak hours, checkout completion drops. Booking API sees increased 5xx responses, Payment Adapter shows high latency, and Identity Gateway logs many token validation failures. Notification backlog begins to rise. A security alert indicates an unusual principal, though compromise is not yet confirmed.

### 25.2. Injects

| Time | Inject | Competency Demonstrated |
| --- | --- | --- |
| T+0 | Booking checkout SLI breach | Catalog lookup and primary routing |
| T+3 | Booking Primary has not ACKed | Secondary escalation |
| T+5 | Payment Adapter p95 increases | Dependency owner paged |
| T+7 | Identity token anomaly | Security route and IC parallel page |
| T+10 | IC pool already has two open incidents | Backup IC and workload management |
| T+13 | Payment vendor support unresponsive | Partner escalation and workaround |
| T+17 | Notification queue rises | Distinguish downstream delay from booking failure |
| T+22 | Data Owner discovers pending transactions | Data workstream and reconciliation |
| T+27 | Communications needs customer impact | Approved facts and update cadence |
| T+35 | Primary returns without taking handoff | Confirmed ownership transition |
| T+45 | Checkout recovers, security investigation open | Separate service and security states |
| T+55 | Close incident and review on-call route | Handoff, residuals, action items |

### 25.3. Roles

- **IC:** coordinates incident and decides escalation.
- **Booking on-call:** handles checkout symptoms.
- **Payment on-call:** investigates provider/dependency.
- **Identity on-call:** verifies token validation.
- **Security Lead:** assesses suspicious principal and containment.
- **Data Owner:** reconciles pending transactions.
- **Communications:** issues internal/customer updates per approval.
- **Scribe:** logs timeline, decisions, ACKs, and ownership.
- **Vendor Liaison:** opens case and maintains partner contact.

### 25.4. Outputs

1. Service catalog and dependency map.
2. RACI with decision authority.
3. Alert routing matrix.
4. Call tree and escalation policy.
5. ACK/delivery/engagement timeline.
6. Handoff record between primary and secondary.
7. Incident timeline and decision log.
8. Approved customer/internal updates.
9. Post-incident review with action items.
10. List of route misses, stale owners, schedule gaps, and coverage risks.

## 26. Measuring Catalog and On-Call Quality

| Metric | Measurement | Meaning |
| --- | --- | --- |
| Catalog completeness | Valid required fields / total required fields | Metadata completeness |
| Owner resolution rate | Services with resolvable owner role / active services | Ability to locate accountable owner |
| On-call coverage | Intervals with valid primary + backup / required coverage | Schedule gaps |
| Test page success | Test pages ACKed on time / total test pages | Paging readiness |
| Time to ACK | Firing to ACK | Receipt responsiveness |
| Time to engage | Firing to responder taking action and posting update | Response initiation |
| No-ACK escalation success | Successful backup escalations / no-ACK tests | Call tree accuracy |
| Routing accuracy | Alerts reaching right team/domain / total test alerts | Label and route quality |
| Orphan alert rate | Alerts lacking owner/runbook / total actionable alerts | Operational debt |
| Stale schedule rate | Schedules overdue for review / total schedules | Risk of outdated contacts |
| Handoff acceptance | Handoffs confirmed by receiver / total handoffs | Ownership clarity |
| Concurrent incident coverage | Concurrent incidents with sufficient IC/responder capacity | Response load resilience |

Do not optimize `time-to-ACK` in isolation by encouraging fake ACKs. Measure `time-to-engage`, triage quality, and outcomes. A fast ACK with no action can delay real escalation.

## 27. Service Catalog Change Management

The catalog changes whenever a service changes owner, tier, dependencies, SLO, vendor, or support hours. Every change requires:

1. Service owner proposes and explains the change.
2. Identify affected alert labels, routes, schedules, and RACI.
3. Review with dependency/downstream owners.
4. Update runbook/dashboard/recovery refs.
5. Check coverage and escalation.
6. Approval by authorized role.
7. Test routing before deploying change to production.
8. Record version, effective date, and change reference.
9. Notify affected teams.
10. Schedule post-change review.

Do not transfer ownership simply by editing one line in the catalog without handing over paging schedules, access permissions, vendor contacts, and incident history.

## 28. Common Design Anti-Patterns

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Catalog lists only service names | Cannot locate owners or runbooks | Add ownership, ops refs, and schedules |
| Personal names in alert labels | Routing becomes stale quickly; exposes data | Use team/schedule aliases |
| Every alert goes to one shared team | Alert fatigue; lack of domain expertise | Route by service/domain/severity |
| Primary only, no backup | Missed ACK becomes a response gap | Secondary and escalation policy |
| Treating ACK as resolved | Alert stops while nobody investigates | Separate ACK, engaged, owned, mitigated, resolved |
| Using Alertmanager as paging schedule | Lacks reliable ACK-aware escalation | Integrate a paging platform |
| One person on-call for too many Tier 1 services | Concurrent incidents go unhandled | Capacity/rotation review |
| Multiple `A`s in RACI | Unclear decision authority | One accountable owner per decision |
| Vendor treated as sole owner | Organization loses coordination control | Internal service owner retains accountability |
| Skipping holiday/swap testing | Schedule coverage gaps | Coverage simulation |
| Personal contacts stored in repo directory | Data exposure and rapid staleness | Protected directory + role aliases |
| Outdated service dependencies | Inaccurate blast radius | Change-driven dependency review |
| No fallback when SSO/paging fails | Unable to reach on-call | Out-of-band contact plan |
| No route-miss testing | Alerts silently dropped | Unknown-label route and orphan queue |

## 29. Pre-Go-Live Readiness Review Template

The Service Owner must confirm:

- [ ] Unique `service_id` and description exist.
- [ ] Tier/criticality has rationale and business approval.
- [ ] Business, service, technical, and data owners assigned.
- [ ] Primary/secondary schedules meet coverage requirements.
- [ ] IC/Security/Communications contacts resolve.
- [ ] Dependency map includes upstream/downstream and vendors.
- [ ] Runbook, dashboard, SLO, and recovery procedures accessible.
- [ ] Alert labels include `service/team/environment/severity/domain`.
- [ ] Routing matrix tested.
- [ ] No-ACK escalation tested.
- [ ] Test page and fallback channels work.
- [ ] RACI/decision authority approved.
- [ ] Data classification and privacy contact defined.
- [ ] RTO/RPO cite approved sources.
- [ ] Handoff and post-incident review have owners.
- [ ] Catalog has `last_reviewed` and `next_review_due` dates.

Do not mark a service production-ready if any critical item is unmet without an exception approved by an authorized role.

## 30. Deliverables and Rubric

### 30.1. Required Artifacts

1. Service catalog for five services.
2. Dependency map covering runtime, operational, and external dependencies.
3. RACI matrix and decision authority.
4. Role-based contact directory schema.
5. Primary/secondary schedules and coverage map.
6. Routing matrix and sample notification configuration.
7. No-ACK/impact escalation policy.
8. Test page and routing test results.
9. Tabletop incident timeline.
10. Post-incident review with action owners and acceptance tests.

### 30.2. Rubric

| Competency | Weight | Proficient When |
| --- | ---: | --- |
| Catalog and criticality | 20% | Stable IDs, complete metadata, tier backed by rationale |
| Dependency/ownership | 15% | Correct dependency direction; resolvable owners |
| RACI/authority | 15% | Every decision has a clear accountable owner and approval path |
| On-call coverage | 15% | Primary/secondary, time zones, absences, and handoffs addressed |
| Routing/escalation | 20% | Alerts route accurately; ACK/no-ACK and impact escalation tested |
| Tabletop/handoff | 15% | Roles, timeline, decisions, and action items are clear |

Mandatory conditions: no personal contacts in submissions; no paging real staff outside approved sandbox/test windows; no active service left without an owner or fallback escalation.

## 31. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Alert missing `team` label | Rule omits label or service metadata fails to resolve | Route to orphan-alert queue and fix rule |
| Alert reaches wrong team | Stale catalog owner or wrong route order | Check labels, route matching, and catalog version |
| Primary misses page | Schedule gap or device/integration failure | Check delivery events and backup route |
| Primary ACKs with no updates | Weak ACK semantics | Require `engaged` status, owner, and next update |
| Secondary paged too early | Misconfigured timeout or time zone/schedule | Check ACK timer and schedule effective time |
| Two teams think the other owns it | Unclear caller/callee ownership | Apply service owner and dependency RACI |
| Security not paged | Missing `domain` label or route stops early | Check security matcher and parallel route (`continue: true`) |
| Alertmanager sends duplicates | Misconfigured grouping/repeat/`continue` | Check grouping keys, sibling routes, and paging integration |
| Vendor unresponsive | Wrong contact/tier/time zone or incomplete case info | Use approved escalation path; keep internal owner |
| Schedule has gaps | Unapproved swap or uncovered holiday | Review coverage report and backups |
| Nobody takes IC | IC pool lacks coverage or overloaded concurrently | Duty manager fallback and backup IC |
| Handoff loses context | Chat transcript sent alone | Use structured handoff and receiver ACK |

## 32. Key Takeaways

A service catalog is only useful when it helps on-call responders quickly identify **the service, accountable owner, required specialists, and decision approvers**. It must contain stable IDs, rationale-backed tiers, owners, dependencies, runbooks, dashboards, SLOs, recovery references, and schedules. RACI separates execution from ultimate accountability and decision authority. Call trees must route by service/domain/severity and include primary, secondary, no-ACK escalation, impact escalation, and fallbacks. ACK only confirms page receipt; `engaged`, `owned`, `mitigated`, `resolved`, and `closed` are distinct states. On-call schedules require continuous coverage, handoffs, readiness testing, and access governance. Directories store role aliases while personal contacts stay in protected systems. Finally, test routing via sandbox/tabletop drills, measure time-to-engage and orphan alerts, and update the catalog after every service change—so when an incident strikes, the right people are paged, empowered to act, and aligned on who holds responsibility.
