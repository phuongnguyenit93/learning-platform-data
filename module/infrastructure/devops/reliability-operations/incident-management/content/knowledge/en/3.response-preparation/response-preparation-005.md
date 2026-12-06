# Preparing Contact Directories, On-Call Schedules, and Escalation Paths

> **Chapter:** Response Preparation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

At 02:17, payment transaction failure rates spike. An alert fires, yet nobody acknowledges: the on-call schedule points to someone who transferred teams, backup contacts sit in an outdated doc, and the manager does not know who has rollback rights. Operations loses precious minutes hunting for people before impact can be assessed, Incident Command organized, and the incident mitigated. Even great monitoring fails in response if it **cannot reach the right person, at the right time, over a working channel**.

Preparing contact directories, on-call schedules, and escalation paths means designing **the path from an incident signal to humans capable of taking action**. It covers service identifiers and owning teams, reliable contact data, confirmed on-call rotations, primary/backup paging rules, shift handoffs, Incident Commander (IC) mobilization paths, and fallbacks when communication tools fail. Those paths must be tested like any other component of service recovery capability.

After this lesson, learners will be able to:

1. Distinguish **operational directory**, **on-call schedule**, **paging route**, **functional escalation**, and **management escalation**.
2. Design contact records linking service IDs, owning teams, on-call roles, communication channels, and operational authority.
3. Build on-call rotations with primary, backup, shift-swap rules, and after-hours gap controls.
4. Design escalation chains for unacknowledged alerts, missing expertise, spreading incidents, or out-of-authority decisions.
5. Connect paging to severity triage, Incident Command, investigation, mitigation, communication, and recovery verification.
6. Validate availability and security of directories/rotations via drills, metrics, and blameless postmortems.

## 1. Five Concepts Commonly Confused

| Concept | Question it answers | Example | What not to assume |
| --- | --- | --- | --- |
| **Operational directory** | Which team/role is responsible and where do you find them? | Checkout belongs to Commerce Reliability; links to on-call channel and runbook | A name in a directory does not tell you who is on shift right now |
| **On-call schedule / rotation** | Who is covering the shift at a given time? | Commerce Primary covers 08:00 today to 08:00 tomorrow | Being listed on a schedule does not guarantee pages reach their device |
| **Paging route** | Which schedule/channel receives the alert? | Alert service_id=checkout-api → commerce-primary | Successful delivery to the tool does not mean a human acknowledged |
| **Escalation policy** | Under what condition do we call whom next, and when? | No ACK after 5 min → Commerce Backup; after 10 min → duty coordinator | Escalating does not automatically transfer long-term ownership |
| **Handoff** | At shift or team change, who confirmed taking responsibility? | Incoming on-call confirms receipt of open incidents | Reassigning a ticket name does not mean the new person knows the context |

Use consistent terminology across teams:

- **Primary on-call:** First person/route paged for a defined scope.
- **Secondary / backup on-call:** Person/route able to step in when primary is unresponsive, lacks permissions, or needs parallel help.
- **Acknowledgement (ACK):** The paged responder confirms **accepting responsibility to triage the alert**; ACK does not mean the issue is resolved.
- **Engagement:** The paged responder actively joins investigation/action with needed permissions and tools.
- **Functional escalation:** Engaging a team with specialized expertise or operational permissions, e.g., Checkout calling the database team.
- **Hierarchical / management escalation:** Engaging someone with coordination authority, resource allocation, or approval power, e.g., duty manager.
- **Incident declaration:** Deciding to activate the incident coordination workflow per policy; may happen before knowing root cause.
- **Incident Commander:** Coordinator of recovery objectives and roles in an incident, not automatically the deepest domain expert in every service.

**Operational ownership** is a team's stable accountability for a service; **on-call responders** rotate by shift. Directories must lead to the active on-call route rather than copying personal phone numbers into static documents.

## 2. Mapping the Path from Service to Actionable Responders

### 2.1. Start from Service ID, Not a Staff Roster

For every production service, the team must be able to answer:

1. What is the **service_id**, and is it used consistently across alerts, metrics, logs, traces, and the service catalog?
2. Which **primary operational owner team** is accountable for ensuring someone responds?
3. Which **primary** and **backup rotations** exist in the on-call tool?
4. Is the system supported **24/7** or within agreed hours? Outside hours, how are emergencies routed?
5. Which teams must join for specialized failures: database, network, identity, security, vendor, or payment data?
6. Who holds authority for **rollback, failover, disabling a payment method, or approving high-risk changes**?
7. When a service lacks a clear owner or its route fails, what is the arbitration and interim intake mechanism?

Assigning **one primary operational owner** prevents "everyone saw the alert and nobody acted". In multi-service incidents, each team remains accountable for its piece while the IC aligns teams toward restoring user experience.

### 2.2. Diagram of the Linking Chain

~~~mermaid
flowchart LR
    ALERT["Alert / user report"] --> LABEL["service_id + environment + region"]
    LABEL --> CATALOG["Service profile"]
    CATALOG --> ROUTE["Paging route"]
    ROUTE --> PRIMARY["Primary on-call rotation"]
    PRIMARY --> BACKUP["Backup rotation if needed"]
    BACKUP --> DUTY["Duty coordinator / manager"]
    CATALOG --> RUNBOOK["Runbook, dashboards, permissions"]
    CATALOG --> DEP["Dependencies and specialist teams"]
    DEP --> EXPERT["Supporting team on-call route"]
    DUTY --> IC["Incident Commander when needed"]
~~~

Every block must point to a **live source**. On-call links must open the current active shift rather than a screenshot of last week's schedule. Dependency support routes must be mutually confirmed between teams to avoid routing alerts to groups that reject ownership.

### 2.3. Defining Scope of Responsibility per Contact Role

| Contact role | When to mobilize? | Responsibilities to clarify |
| --- | --- | --- |
| **Service primary** | On alerts or reports involving the service | ACK, verify impact, start runbook, decide whether to declare an incident |
| **Service backup** | Primary fails to ACK; lacks capacity; parallel work needed | Formally take over or assist, check status, continue timeline |
| **Domain SME / dependency team** | Signals or hypotheses require deep domain expertise | Verify domain portion, propose mitigations within authority |
| **Duty coordinator / manager** | Unclaimed alert, resource gap, ownership dispute, or management authority needed | Mobilize responders, clear bottlenecks, ensure continuous ownership |
| **IC / on-call IC** | Major incident or policy-mandated coordination | Maintain situational awareness, delegate, triage, set update cadence, coordinate handoffs |
| **Communications lead** | Broad internal or external updates required | Gather verified facts; publish on cadence per approval rules |
| **Security / privacy / legal** | Signs of breach, sensitive data, or specialized compliance duties | Execute dedicated workflow, coordinate with IC, preserve evidence |
| **Vendor liaison** | External dependency potentially impacting service | Open emergency ticket, supply needed technical facts, track response and workarounds |

One person may cover multiple roles in a small incident. When an incident spreads, **separate coordination from hands-on execution** to avoid disrupting analysis and recovery.

## 3. Designing a Searchable Operational Directory

### 3.1. Minimum Fields

| Data group | Suggested fields | Purpose |
| --- | --- | --- |
| Identification | **service_id**, display name, environment, description | Locate the right service from alerts |
| Ownership | **operational_owner_team**, supporting teams, record maintainer | Anchor long-term accountability |
| Emergency intake | **primary_route**, **backup_route**, coverage, rotation link | Reach whoever is on current shift |
| Escalation | No-ACK rule, next escalation route, fallback owner when unowned | Prevent alerts from dropping into a void |
| Incident Command | IC route link, activation criteria, communications route | Mobilize coordination in major incidents |
| Operations | Runbook, dashboards, logs/traces, required permissions | Help responders start work immediately |
| Dependencies | Service IDs, shared platform owners, vendor liaison | Pull in appropriate teams during investigation |
| Governance | Authoritative source, status, verification timestamp, verifier | Know whether the record is trustworthy |

For each role or team, list **standardized team name, mission scope, primary/backup emergency routes, collaboration channel, and how to locate the current on-call**. For external vendors, add **securely managed contract/support account ID**, support tier, and coverage hours; never place contract secrets in public pages.

### 3.2. Example Directory Record

This is **hypothetical** data illustrating structure; URIs and routes must be replaced with real sources in production.

~~~yaml
service_id: checkout-api
display_name: Checkout API
environment: production
criticality: C1
operational_owner_team: commerce-reliability
directory_maintainer: commerce-reliability

coverage:
  critical_incidents: 24x7
  routine_requests: business-hours
  timezone: Asia/Ho_Chi_Minh

contact_routes:
  primary_oncall: commerce/checkout-primary
  backup_oncall: commerce/checkout-secondary
  no_response_escalation: engineering/duty-coordinator
  incident_commander: incident-command/duty
  communications: incident-comms/duty

dependencies:
  - service_id: payment-adapter
    owner_team: payments-reliability
    oncall_route: payments/primary
  - service_id: order-database
    owner_team: data-platform
    oncall_route: data-platform/primary

resources:
  runbook: docs://runbooks/checkout-api
  service_dashboard: observability://services/checkout-api
  dependency_map: catalog://services/checkout-api/dependencies
  security_reporting: security://incident-intake

metadata:
  verified_at: "2026-11-20"
  verified_by_team: commerce-reliability
  lifecycle: active
~~~

**Key point:** The **primary_oncall** field is the ID of the rotation route, not the name of whoever was on call the day the doc was written. Personal names and phone numbers should live in an access-controlled paging tool. **verified_at** shows when metadata was reviewed; it does not replace querying the **live rotation**.

### 3.3. One Authoritative Source per Data Type

Organize as follows:

- **Service catalog** is authoritative for service_id, owning team, operational scope, and links.
- **On-call system** is authoritative for who is currently on shift, swaps, ACKs, and automatic escalations.
- **IAM system** is authoritative for operational permissions and access groups.
- **Runbook repository** is authoritative for mitigation steps and recovery checks.
- **Incident tracker** is authoritative for the active incident's IC, timeline, decisions, and action assignees.

If syncing via API or config, build detection for **non-existent IDs, unstaffed routes, departed owners, and broken links**. Avoid copying names/phone numbers from the on-call tool into Markdown, as they quickly go stale across shifts and turnover.

## 4. Designing Workable On-Call Schedules

### 4.1. An On-Call Schedule Is an Operational Commitment

An on-call schedule must clarify **coverage hours, accountable people, response expectations, paging methods, rotation times, backups, and operational permissions**. A schedule created in software where responders are untrained, lack dashboard access, or lack working alert channels is not ready.

Decide upfront:

| Decision | Verification question | Risk if missing |
| --- | --- | --- |
| **Coverage hours** | 24/7, business hours, or critical-only after hours? | Users assume support exists when nobody is listening |
| **Shift length** | Do daily/weekly shifts fit alert load and rest needs? | Fatigue, slow responses, or operator errors |
| **Standard time** | Which IANA timezone and exact handoff timestamps apply? | Time confusion across countries or DST transitions |
| **Backup responder** | Who can genuinely cover and is independent of primary? | Both routes resolve to one unavailable person |
| **Shift change** | When does the incoming responder confirm taking over open items? | Incidents fall between shifts |
| **Absences** | How are sudden illness/leave and emergency overrides approved? | "On-call on paper" yet unreachable |
| **Execution rights** | Can responders read logs, roll back, or call someone authorized? | ACK succeeds, yet impact cannot be mitigated |
| **Device / channel resilience** | Are phone, push, voice/SMS, network, and battery backed up? | Tool reports "sent" while responder remains unaware |

Multi-timezone teams may use **follow-the-sun** (handing off across regions during local daytime). That makes **timezone-aware timestamps**, open incident status, and confirmed handoffs even more vital. Avoid ambiguous times like "8 AM" for distributed teams.

### 4.2. Primary, Secondary, and Backup Roles Must Be Independent

Example hypothetical schedule in Vietnam time:

| Time window | Primary | Secondary | Handoff condition |
| --- | --- | --- | --- |
| Mon 08:00 → Tue 08:00 | Responder A | Responder B | Responder B confirms backup readiness |
| Tue 08:00 → Wed 08:00 | Responder C | Responder D | A hands off open work to C |
| Wed 08:00 → Thu 08:00 | Responder B | Responder A | System updates per schedule, checks for shift collisions |

Names are illustrative placeholders. In real configurations, **secondary must not share a single point of failure** with primary—such as the same lone device, a locked account, or an unbacked communication path. Avoid assigning the same person as both primary and secondary on the same route if the goal is independent non-response backup.

Schedules also need rules for **holidays, unplanned leave, conferences, onboarding trainees, high incident volume**, and understaffed periods. If staffing cannot sustain 24/7, adjust support commitments or add real capacity; never advertise 24/7 if it cannot be delivered.

### 4.3. Confirmed Shift Handoffs

A minimum handoff answers:

1. Who are the incoming primary and backup, and when do their shifts start/end?
2. What incidents are open, including **severity**, IC, technical leads, and timeline links?
3. What mitigations are active: rollbacks, disabled features, traffic caps, failovers; their risks and reversal conditions?
4. Are there ACKed-but-unresolved alerts, queue backlogs, pending transactions, or changes requiring monitoring?
5. Which systems have scheduled maintenance, major changes, or ongoing vendor issues?
6. Who took over next, over which channel did they confirm, and at what timestamp?

**Never let incidents live only in the outgoing responder's memory.** During active emergencies, the IC sets handoff times for coordination and technical leads; incoming roles must **explicitly confirm**. Until incoming confirmation occurs, the outgoing responder or defined backup retains responsibility per policy.

### 4.4. Workload, Rest, and On-Call Quality

On-call quality suffers from wake-up frequency, duplicate alerts, night work, and high-touch shift ratios. Track pages per shift/person and recovery time, use automation to eliminate unactionable alerts, provide compensatory rest when needed, and train newcomers before solo rotations.

This is a **human-system reliability requirement**, not merely an HR perk. A rotation with 100% assigned slots that burns responders out with noisy pages will fail during real incidents.

## 5. Building Conditional Escalation Paths

### 5.1. Three Distinct Reasons to Escalate

| Situation | Escalation type | Example action |
| --- | --- | --- |
| **Nobody ACKs the alert** | Non-response escalation | Page secondary then duty coordinator on timers |
| **ACKed, but different expertise/permissions needed** | Functional escalation | Page data-platform to inspect DB; security for suspected data leak |
| **Major incident needing resources/decisions and comms** | Coordination / management escalation | Declare incident, mobilize IC, communications, and business owner |

Do not apply a single "wait 5 minutes then call the boss" chain to every case. When impact is severe or data loss is suspected, **page mandatory roles immediately**, even if primary already ACKed. Conversely, if primary ACKed and is resolving within their authority, do not keep paging higher levels just because a timer ticked.

### 5.2. Non-Response Escalation Workflow

Illustrative example for a service requiring 24/7 response:

| Time from alert | Condition | Route paged | Expected state |
| --- | --- | --- | --- |
| **T+0** | Alert routed | Primary on-call | Responder receives and verifies |
| **T+5 minutes** | No **valid ACK** | Secondary on-call; linked to same incident | Backup accepts accountability |
| **T+10 minutes** | Still unclaimed | Duty coordinator/manager, potentially alternate channel | Mobilizes capable responder |
| **Upon severe impact detection** | Major incident trigger or special risk | Activate IC and specialist routes **in parallel**, per policy | Multi-team coordination independent of single-route ACK |

The **5/10-minute marks are design examples only**, calibrated to service type, severity, tolerance window, team capacity, and support commitments. Non-urgent alerts can use slower cadences. Avoid ambiguous timers: specify whether clocks start at **alert ingestion, page dispatch, or impact onset**; these timestamps are not identical.

### 5.3. What Does a Meaningful ACK Mean?

A **meaningful ACK** confirms the responder saw the signal, understands scope, and will begin triage or proactively hand off. It does NOT mean:

- The service has recovered;
- Root cause has been identified;
- The acknowledger holds rights for every remediation;
- An IC or supporting teams are unnecessary;
- The ticket can be closed or the alert silenced.

Workflows should distinguish **delivered**, **ACK**, **engaged**, **mitigated**, and **resolved**. An ACKed alert making no progress, whose owner drops offline, or that exceeds technical capability must **escalate on progress criteria**, rather than being treated by tooling as "handled".

For example: primary ACKs at 02:19, yet after 10 minutes cannot inspect Order Database due to missing permissions. The responder must page data-platform and update the IC; **do not wait for automatic no-ACK escalation, since ACK already happened**.

### 5.4. Escalation Decision Tree

~~~mermaid
flowchart TD
    S["Alert with service_id, environment, impact"] --> P["Page primary on current schedule"]
    P --> A{"ACKed and claimed?"}
    A -->|"No, threshold exceeded"| B["Page secondary"]
    B --> C{"Claimed?"}
    C -->|"No"| D["Duty coordinator and backup contact channel"]
    C -->|"Yes"| E["Verify impact and capability to act"]
    A -->|"Yes"| E
    E --> F{"Major incident trigger / major risk?"}
    F -->|"Yes"| G["Declare incident, mobilize IC and required roles"]
    F -->|"No"| H["Owner investigates per runbook, keeps monitoring"]
    E --> I{"Lacks expertise, rights, or dependency failing?"}
    I -->|"Yes"| J["Functional escalation to right owner"]
    I -->|"No"| K["Continue handling within authorized scope"]
    D --> M["Duty coordinator mobilizes responder; confirm handoff"]
    M --> E
    J --> K
~~~

Note: The diagram illustrates **decision paths**; in practice, impact checks, dependency paging, and IC activation can happen **in parallel**. Never wait out an entire no-ACK chain before checking severity.

### 5.5. Preventing Ping-Pong Between Teams

If Checkout fails because of Payment Adapter, the Checkout team remains the point of contact tracking the **checkout journey** until a confirmed handoff occurs. The Payment team is responsible for restoring the adapter. The IC (when active) coordinates both and records:

- who is Technical Lead for which issue;
- who holds mitigation decision authority;
- who monitors user impact and data;
- when and what the receiving team **confirmed**.

Never mark a ticket "assigned to Team B" and assume Team A's accountability ended. Handoffs must ensure **no ownership vacuum**.

## 6. Linking Contact Routes to Severity and Incident Command

Severity evaluates **real incident impact**, distinct from service criticality. Organizational policy must specify which contact combinations fire per impact tier. Example:

| Context | Coordination | Routes to consider | How to maintain contact |
| --- | --- | --- | --- |
| Alert solvable by one team, limited impact | Service on-call | Primary, backup if no ACK | Ticket and team channel |
| Incident requiring two+ teams | IC or designated coordinator | Affected service primary, dependency teams, IC | Shared incident channel and timeline |
| Widespread core journey outage | Major incident command | IC, technical leads, comms, business owner, dependencies | Explicit update cadence, impact & recovery tracking |
| Suspected security or data risk | Service policy + specialized workflow | Security/privacy/data owner, IC if needed, legal per rules | Access-restricted channel and evidence preservation |
| Vendor incident | Service on-call + vendor liaison, IC if big impact | Contracted vendor support, internal owner, mitigation team | Track both vendor updates and internal telemetry |

**Never let paging tools auto-decide incident severity from alert names alone.** Alert labels can pick initial routing, but declaring and updating severity must rely on user impact, data, scope, and policy.

### 6.1. Incident Commanders Need an On-Call Schedule Too

Technical services are not the only ones needing rotations. If the organization uses a major incident process, define:

- Who are the **primary/backup ICs** during support hours, and how to page if none is assigned yet?
- Who can **initialize an incident** before the IC joins?
- When an IC rotates off shift, who inherits the channel, status, severity, and pending decisions?
- If the initial IC was also doing technical work, when must they **hand off technical execution** to focus on command?
- When to pull in Communications Lead, Customer Support, Product/Business Owner, and specialist teams?

Workflows must not force responders to wait for an IC to appear before executing **pre-authorized safe impact mitigations**. Detectors are empowered by policy; the IC adds coordination capacity once mobilized.

## 7. Escalation Policies in Structured Documentation

The example below is an **illustrative YAML schema**, not a format natively parsed by a specific paging platform. Routes, timers, and timezones must be mapped and tested in your live tool.

~~~yaml
policy_id: checkout-production-page
service_id: checkout-api
environment: production
owner_team: commerce-reliability
coverage: 24x7
timezone: Asia/Ho_Chi_Minh

routes:
  primary: commerce/checkout-primary
  secondary: commerce/checkout-secondary
  duty_coordinator: engineering/duty-coordinator
  incident_commander: incident-command/duty
  payments_specialist: payments/primary
  data_specialist: data-platform/primary

acknowledgement:
  ack_required: true
  ack_meaning: accepted_for_triage_not_resolved
  notify_secondary_after_minutes_without_ack: 5
  notify_duty_after_minutes_without_ack: 10
  preserve_original_incident_reference: true

immediate_parallel_escalation:
  on_credible_major_impact:
    - incident-command/duty
    - incident-comms/duty
  on_suspected_payment_data_inconsistency:
    - payments/primary
    - data-platform/primary
  on_suspected_security_or_privacy_issue:
    - security/incident-intake

handoff:
  require_acceptance_by_next_responder: true
  include_active_incidents: true
  include_mitigations_and_pending_work: true

fallback:
  if_paging_unavailable:
    use: approved-emergency-contact-procedure
    owner: engineering/duty-coordinator

references:
  service_catalog: catalog://services/checkout-api
  runbook: docs://runbooks/checkout-api/high-error-rate
  dependency_map: catalog://services/checkout-api/dependencies
  recovery_check: docs://runbooks/checkout-api/verify

review:
  on_schedule_change: true
  on_team_transfer: true
  after_misrouted_incident: true
  verified_at: "2026-11-20"
~~~

### 7.1. Translating Configs into Paging Tools

Different on-call tools support varying escalation layers, repeat loops, simultaneous paging, overrides, ACK timeouts, and deduplication. Configurers must verify:

1. Does the route exist and link to an active staffed schedule?
2. When does the escalation clock start, and does it stop upon ACK?
3. If primary and secondary resolve to the same person on a shift, how does the tool handle it?
4. When a responder's account is disabled or they are on leave, does the fallback route work?
5. Alerts may fire in duplicates from multiple sources; do they trigger dozens of phone calls?
6. Who can edit policies, schedules, and overrides; are changes audited?
7. Does the tool clearly log **sent, delivered, ACKed, escalated, and closed** states for verification?
8. If the paging tool or SSO goes down, who can open the emergency directory and is there an out-of-band contact path?

Verify these behaviors with **controlled simulated events**, not merely by checking that the UI config looks tidy.

## 8. Escalation Map by Incident Type

Not all pages go to the same team. To shorten diagnosis, prepare a routing table by symptom alongside service IDs:

| Signal | First recipient | Additional teams / contacts likely needed | Notes |
| --- | --- | --- | --- |
| High 5xx on Checkout | Checkout primary | Payment, Identity, data-platform per telemetry | Do not assume a single dependency is guilty |
| DB commit errors or replication lag | Affected service owner | Database/data-platform primary | Confirm data state and failover rights before acting |
| DNS/TLS/network errors across services | Affected service owners | Network/platform primary, IC if wide scope | Likely a shared single point of failure |
| Queue age exceeds business deadline | Journey owner | Messaging/worker on-call | Distinguish "API accepted" from "task completed" |
| Auth or authorization errors | Service owner | Identity/platform; security if wrong permissions suspected | Never disable access controls casually |
| Suspected data loss/corruption, double charges | Service owner | Data owner, payments, security/privacy as needed | Preserve evidence, reconcile before retrying |
| Vendor reports outage | Integrated service owner | Vendor liaison, journey owner, IC if major impact | Measure impact on your own users |
| No claimer or ownership dispute | Initial detector | Duty coordinator/manager | Retain coordination until formal handoff |

Link this table to the **dependency map** and operational profiles, as architecture changes shift failure modes and specialist teams. Never turn this table into a static list of individual names.

## 9. Integrating Directories, Schedules, and Alert Routing

### 9.1. Alert Labels Sufficient to Find Owners

An alert should supply at least:

~~~yaml
# Illustrative alert payload
alertname: CheckoutJourneySuccessLow
service_id: checkout-api
environment: production
region: ap-southeast-1
journey_id: paid-checkout
impact_hint: user-journey-failure
owner_team: commerce-reliability
oncall_route_ref: commerce/checkout-primary
runbook_ref: docs://runbooks/checkout-api/high-error-rate
dashboard_ref: observability://services/checkout-api
~~~

Fields like **impact_hint** or alert severity only assist routing; **they do not replace incident severity decisions**. URIs are examples; substitute real URLs with appropriate permissions.

Never route critical alerts **solely** by host or pod names that change on deploys. If service_id is missing, define alias rules or an interim intake owner, then fix the source metadata.

### 9.2. Deduplicating Noise Without Hiding Incidents

One failure can trigger many signals: Checkout timeouts cause API 5xx, rising latency, queue slowdowns, and DB pool saturation. If each alert pages different teams independently, responders get flooded with calls.

Tooling should support:

- **Grouping / deduplication:** Group related alerts by service, environment, and meaningful symptom under one incident reference.
- **Controlled inhibition / suppression:** Suppress secondary alerts when the root source is known; never suppress user-outcome metrics that could hide incidents.
- **Rate limiting:** Prevent endless repeat pages while preserving paths for genuinely new issues or escalating impact.
- **Maintenance windows:** Silence only approved alerts during planned work, with explicit scope and end time.
- **Acknowledgement state:** Pause no-ACK steps per policy once claimed, while keeping support/IC escalation available.
- **Audit:** Record route, dispatch time, acknowledger, escalations, and subsequent state.

**Never mute pages just to keep dashboards clean.** Unactionable recurring pages indicate broken rules, thresholds, runbooks, or permissions that warrant post-incident fixes.

### 9.3. When Responders Lack Permissions or Tool Access

Suppose a responder ACKs an alert yet cannot open the DB dashboard due to changed permissions. Policy should guide them to:

1. Record the blocker and impact; never ask for or share passwords in chat.
2. Page the infrastructure owner or approved emergency access path.
3. If needed, invoke an audited, least-privilege **break-glass** mechanism.
4. Inform the IC how missing access affects recovery time.
5. After the incident, fix permissions or runbooks to prevent recurrence.

**ACKed but unable to act** is a readiness defect that must be measured.

## 10. Contacting Vendors and External Teams

Depending on third-party systems does not erase internal accountability. For every critical vendor, the directory should capture:

| Item | Minimum requirement |
| --- | --- |
| **Internal owner** | Person/team accountable for tracking impact and contacting vendor |
| **Service scope** | Endpoints, products, regions, and journeys using it |
| **Support channels** | Portal, emergency hotline/ticket, support hours, access policy |
| **Service level** | Contractual support commitments, response SLAs, and real limits |
| **Required info** | Incident ID, timezone-aware timestamps, scrubbed request IDs, errors, impact |
| **Backup contact** | Alternate channel if vendor portal/SSO fails |
| **Impact mitigation** | Backup provider, safe degradation, config rollback, feature disablement |
| **Decision maker** | Who can authorize switching vendors or altering risky transaction routes |

Never confuse **vendor ticket acknowledgement time** with **your service recovery time**. During a payment incident, a vendor may reply "investigating" while your on-call team must still quantify user impact, guide customers, and manage pending transactions. When contacting vendors, supply diagnostic data without sending card/account secrets or PII over insecure support channels.

### 10.1. When Multiple Parties Are Needed

If a payment provider fails while Order Database commits slow down, the IC can assign:

- Commerce on-call to measure prepaid journey impact;
- Payments on-call to investigate the adapter and coordinate with the vendor;
- Data-platform to check commits, replication, and consistency;
- Communications to update CS/customers based on verified facts;
- Scribe to log timeline, action assignees, and outcomes.

The directory must locate **both teams** and **live on-call routes** for every role. Listing a specialist's name in a wiki does not guarantee they are authorized or available after hours.

## 11. Communication Channels During an Incident

**Paging channels** wake responders and record ACKs. **Incident coordination channels** share facts, decisions, tasks, and timelines. **External communication channels** update users/partners under approval authority. Never use one group chat as a substitute for all three.

### 11.1. Channel Conventions

| Channel | Purpose | Evidence to preserve |
| --- | --- | --- |
| On-call / pager | Deliver alerts, ACKs, auto-escalations | Alert ID, dispatch time, route, ACK, and escalations |
| Incident bridge / chat | IC coordination, delegation, sharing findings | Who is doing what, when, hypotheses, and decisions |
| Incident tracker / timeline | Official source of truth for the incident | First impact, detected, declared, mitigation, recovered, closed |
| Dashboards / runbooks | Technical facts and execution guides | URLs, data timestamps, post-change state |
| Status page / customers | Verified external updates | Update text, timestamp, approver, next schedule |

Policy should require every escalation call to produce an **explicit owner** and a brief note in the incident tracker; never leave critical decisions trapped in private calls.

### 11.2. Communication Tools Can Fail Too

Suppose internal SSO goes down: responders cannot open on-call schedules, chat, or wikis behind SSO. Without a backup plan, an identity outage paralyzes incident response.

Controlled solutions include:

1. An access-controlled **minimal emergency directory** or backup contact route holding only essential info with clear update processes.
2. An approved **break-glass** access path with independent authentication/auditing proportional to risk.
3. An alternate communication channel without the same single point of failure as the primary, tested periodically.
4. Rules for using backups when primary sources are unreachable and **reconciling** afterward.
5. Policy-defined authority for activating backup paths.

**Never** dump personal phone numbers, emergency passwords, or access keys into an open wiki as a "backup". Emergency access must balance **availability, access control, security, and auditability**.

## 12. Protecting Directories and Personal Data

Response directories can hold sensitive data like phone numbers, shift schedules, locations, and names of privileged infrastructure operators. Handle this data per organizational privacy and security policy.

**Governance principles:**

- Store only fields **strictly necessary** to page people and identify roles; public views should favor **team names, route IDs, and links**.
- Keep personal contact details inside **access-controlled on-call/IAM tools**, not copied into broadly shared docs.
- Restrict access on a need-to-know basis with **audit logs** for sensitive changes and reads.
- Maintain **revocation and update** workflows when staff switch teams, leave, lose devices, or change numbers.
- Never embed passwords, tokens, API keys, card numbers, or customer PII in routes, message templates, or public runbooks.
- Align directory retention/sync policies with internal rules and applicable law.
- Distinguish **routine support contacts** from **emergency paging**; do not turn directories into a means to wake people arbitrarily outside commitments.

Routing quality depends on accurate data, yet exposing excessive personal info creates risk. Good design uses **role and route identifiers**, resolving to individuals only inside appropriately permissioned systems.

## 13. Testing Contact Paths Before Real Incidents

Do not wait for the first production outage to learn that a secondary route is empty or a phone silently drops calls. Test at multiple levels:

| Test tier | Goal | How to execute |
| --- | --- | --- |
| **Static data checks** | Every service_id has valid routes, owners, links; no empty shifts | Periodic validation between catalog and on-call tool |
| **Schedule rule checks** | Shifts cover support hours; primary and backup differ where needed | Check overlaps, holidays, overrides, timezones |
| **Controlled test pages** | Current on-call actually receives and ACKs via expected channel | Scheduled TEST-labeled page, avoiding false alarms |
| **No-ACK drills** | On non-response, system escalates to right people/timings | Scheduled drill or test environment |
| **Functional checks** | Acknowledgers can open dashboards, logs, runbooks, and hold rights | Tabletop or safe verification checks |
| **Shift-change checks** | Incidents and pending tasks survive rotations | Handoff drill with incoming confirmation |
| **Comms-outage checks** | Alternate paths work when paging, chat, or SSO fails | Controlled game day using break-glass rules |
| **Major incident checks** | IC/comms and dependency owners page in parallel | Multi-team tabletop on high-severity scenario |

### 13.1. Running a No-ACK Drill

1. Set time, observers, and notify relevant teams in advance, unless the organization runs **approved unannounced drills**.
2. Send a simulated alert to a test route mirroring production logic.
3. Log alert generation timestamp, page dispatch time, and recipients.
4. Simulate non-ACK per script; verify paging moves to secondary and then duty coordinator.
5. The responder opens the service profile, dashboards, and test runbook; verifies permissions, links, and reporting paths.
6. Test a case where primary ACKs yet needs **functional escalation** to a dependency team.
7. End the drill, confirm no lingering false alerts or confusing open tickets remain, and archive results.
8. Assign improvement actions with owners/due dates, then re-test failed branches.

**Never** intentionally ignore real production pages outside approved drill windows. Testing must never risk missing genuine outages.

### 13.2. Testing Edge Cases

Include these edge cases in test plans:

- shift handoff occurring right as an alert fires;
- sudden responder absence or last-minute swap;
- secondary resolving to the same person as primary;
- public holidays or DST timezone shifts for global teams;
- one person covering multiple routes during a broad outage;
- alert ACKed, then responder ends shift or loses connectivity;
- primary channel reports delivered, yet the device fails to ring;
- on-call/SSO account disabled;
- route left ownerless after an org reorg;
- vendor portal down requiring backup contact path;
- paging storm when a shared dependency fails;
- IC busy on another incident or unavailable.

These scenarios expose **organizational single points of failure** invisible from merely counting schedules.

## 14. Metrics for Governing Contact and Escalation Effectiveness

| Metric | Reference definition | How to use |
| --- | --- | --- |
| **Owner coverage** | Production services with confirmed owners / total production services | Spot orphaned services |
| **Primary/backup coverage** | In-scope services with two valid routes / total in-scope services | Spot pre-incident gaps |
| **Effective rotation staffing** | Support windows with ready primary and backup / total windows | Evaluate schedule health, including holidays |
| **Page delivery rate** | Pages confirmed delivered via expected channel / total valid pages | Catch paging provider/device issues |
| **On-time ACK rate** | Pages ACKed by accountable person within target / total pages needing ACK | Measure responsiveness |
| **Time to ACK** | ACK at – Page sent at, reported by percentile and severity | Separate route, shift, and channel delays |
| **Time to engagement** | Engaged at – Page sent at | Measure post-ACK delays from missing rights or context |
| **Accurate escalation rate** | Escalations reaching the right team per policy / total escalations | Catch bad metadata and routing |
| **Unowned / unclaimed count** | Incidents requiring manual hunting or bounced between teams | Prioritize owner assignment and handoff policy |
| **Confirmed handoff rate** | Shifts/incidents needing handoff with confirmed receiver and complete notes / total handoffs | Spot info-loss risks between shifts |
| **Directory freshness** | Records within verification window; working links/routes | Maintain data without relying on memory |

Analyze **by service, alert type, time window, and severity**; never compare major outages directly against routine alerts out of context. The ultimate goal is not "fastest ACK at all costs" but **reaching the right person, starting effective action, and reducing user impact**. Fast ACKs blocked by missing permissions point to access and runbook gaps.

**Never use KPIs to blame individuals.** In postmortems, ask: did the schedule have a gap, did the phone fail to ring, did policy fail to escalate, or were permissions missing? Improvement actions target systems and working conditions.

## 15. Real-World Scenario: Payment Incident at 02:17

### 15.1. Context

A platform has **Checkout API**, **Payment Adapter**, **Order Database**, and **Notification Worker**. Checkout belongs to Commerce Reliability, Payment Adapter to Payments, and order data to Data Platform. In production from 02:17:

- Prepaid order completion rate drops from 98% to 71% in one region.
- Payment Adapter timeouts rise for an unknown reason.
- Support receives reports of customers charged without an order ID.
- Commerce primary fails to ACK because their device did not receive the page.
- Secondary holds rollback rights for Checkout, but lacks permissions to change Payment Adapter config.

### 15.2. Illustrative Response Milestones

| Time | System / actor | How policy operates |
| --- | --- | --- |
| **02:17** | Journey and service_id alert triggers Commerce primary | Alert includes impact, environment, dashboard, and runbook |
| **02:22** | Hypothetical 5-minute no-ACK threshold expires | Secondary receives page, ACKs, and opens incident record |
| **02:24** | Secondary verifies affected transactions | Signs of data risk trigger incident declaration without knowing root cause |
| **02:25** | Duty IC paged; Payments and Data Platform paged in parallel | Coordination and functional escalation driven by impact, not just no-ACK |
| **02:29** | Payments checks provider; Data Platform checks commits and pending txns | Tasks delegated by authority under one timeline |
| **02:34** | Technical leads evaluate rollback/provider switch per runbook | Avoid retrying unclear payments; define verification checks |
| **02:43** | Mitigation works; new order completion improves | Announce "recovering", continue reconciling old transactions |
| **03:05** | End-to-end tests and data/backlog checks pass | Confirm recovered scope, downgrade/close per policy |
| **Post-incident** | Owners audit on-call route, device delivery, and runbooks | Fix communication pipeline failure; blameless postmortem |

All times are for exercise purposes, **not universal SLA targets**. Severity must reflect actual impact and risk. Primary failing to ACK warrants checking **delivery paths, device settings, and secondary paths**, rather than blaming the engineer.

### 15.3. What If ACK Is Misunderstood?

Suppose secondary ACKs at 02:22 and then discovers they lack access to inspect payments. If tooling stops escalating immediately upon ACK, the incident stalls. The right workflow has secondary **retain initial coordination**, log the blocker, and page Payments; when the IC joins, the responder hands off context and keeps watching Checkout. **Never drop accountability before a new receiver confirms.**

### 15.4. Communication in This Scenario

An initial update might read:

> Since approximately 02:17, some customers using prepaid payment in the affected region may be unable to complete orders. The response team is checking transaction status and payment dependencies; root cause is not yet confirmed. Customers with uncertain transaction outcomes should not retry payment before checking status. Next update per published schedule.

Updates must be approved by the right comms role and sent via official channels. Responders supply facts; **IC and Communications** align messaging. Never publish private directories, sensitive details, or unproven conclusions.

### 15.5. From Contact to Recovery

Directories and schedules are only **the starting line**. Once the right people are mobilized, the team must:

1. Verify impact via checkout completion rate and customer reports.
2. Assess severity and open Incident Command if appropriate.
3. Investigate using traces, metrics, logs, and dependency maps.
4. Mitigate safely with proper approvals and rollback criteria.
5. Confirm the **payment journey** succeeds with no double charges, and handle pending transactions and backlogs.
6. Log routing/schedule defects in the postmortem and fix runbooks, alerts, and rotas.

An on-call route succeeds technically only when it brings **capable actors into recovery on time**, not merely by firing a notification.

## 16. Building from Scratch: Step-by-Step

### Step 1 — Gather Services and Risk Profiles

From the production service catalog, list services needing urgent on-call, critical journeys, deployment regions, and key dependencies. Separate 24/7 services from business-hours services; clarify exceptions.

**Output:** Service inventory with required coverage, service_id, and confirmed owners.

### Step 2 — Standardize Contacts by Role

Assign each service one primary operational owner and primary/backup routes; specify required domain specialists, duty coordinator, IC, communications, and security/data paths. Never use an individual name as sole owner.

**Output:** Role-based directory with authoritative sources and access links.

### Step 3 — Design Shifts and Handoffs

Pick rotation patterns, support windows, backups, leave handling, overrides, and peak-event rules. Verify access permissions, devices, and newcomer onboarding. Define handoffs for open incidents.

**Output:** Staffed schedules with real accountability and handoff guides.

### Step 4 — Write Escalation Policies

Define no-ACK rules, timers, secondary/manager paging; and conditions for **parallel** SME, IC, comms, or specialist activation. Clarify declaration authority, unowned-service fallback, and post-ACK responsibility.

**Output:** Escalation policy reviewed with stakeholders.

### Step 5 — Connect Alerts and Documentation

Sync service_id, environment, and routes with alerts. Alerts must link directly to service profiles, schedules, dashboards, runbooks, and dependency maps. Verify deduplication, inhibition, and ensure no alerts hit empty routes.

**Output:** Audited path from alert → right human → operational tools.

### Step 6 — Validate Backup Paths and Security

Design intake when primary, paging provider, chat, SSO, or vendor portals fail. Test break-glass access and maintain minimal emergency directories per privacy policy.

**Output:** Executable emergency contact plan.

### Step 7 — Drill and Maintain Through Change

Run controlled test pages, no-ACK drills, handoffs, and multi-team incidents. Update rotas on personnel moves, owner transfers, new regions, vendor changes, or service updates. Post-incident, evaluate real paging timelines and fix delay sources.

**Output:** Drill logs, metrics, and owned/dated action items.

## 17. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Storing only the "best engineer's" phone number | They go on leave or resign; nobody responds | Assign team owner and shift rotations with capable backups |
| Primary and backup are the same person | Backup tier has zero value | Auto-check schedules, enforce independent backups |
| Route lacks support hours or staffed shift | Pages fall into a black hole | Confirm real coverage and after-hours rules |
| Using only group chat for emergency paging | Messages get buried, ACKs unmeasurable | Use paging systems, backup channels, and test them |
| Treating ACK as resolved | Alerts go silent with nobody working them | Separate delivered, ACK, engaged, mitigated, resolved |
| No-ACK escalates, yet major incidents still wait | Delays mobilizing IC and key teams | Add parallel triggers based on impact/risk |
| Tossing tickets to another team without handoff | Ownership disputes, lost context | Require receiver confirmation, keep timeline and interim owner |
| Updating schedules only in static files | Actual shifts drift from directory | Use live on-call source linked from catalog |
| Never testing permissions, runbooks, or devices | Responder ACKs yet cannot act | Drill functional access and comms paths |
| Too many noisy pages | Alert fatigue, higher miss rate for real issues | Tune alerts to impact, deduplicate, review post-incident |
| Copying personal phones/secrets into wikis | Data leaks, stale records | Restrict access in comms tools; docs reference route IDs |
| No contact path when SSO/pager fails | Infrastructure outage paralyzes response | Controlled break-glass and emergency directory, tested regularly |

## 18. Practical Exercise

**Context:** A medical booking platform includes Appointment API, Identity, Slot Database, Payment Adapter, and Notification Worker. Appointment API has 24/7 on-call. Identity belongs to another team; Payment Adapter calls an external provider. A weekend release is planned; shifts rotate at **08:00 Asia/Ho_Chi_Minh**. Current gaps exist:

- Appointment primary and secondary were accidentally assigned to the same person on Saturday night.
- An engineer who switched teams is still listed as Identity owner.
- Slot Database only has business-hours contacts, with no after-hours emergency path.
- Payment provider has a support portal but no backup contact.
- All directories and schedules sit strictly behind internal SSO.
- Once a page is ACKed, the tool stops escalating even if the responder lacks operational permissions.

**Tasks:**

1. Identify which gaps can leave alerts **unclaimed**, which cause **ACKed yet unactionable** stalls, and which create **simultaneous comms loss**.
2. Create sample directory entries for the three most critical services: service_id, owner, primary/backup routes, coverage, and dependency teams to page. Do not include personal phone numbers.
3. Design a weekend rotation with independent primary and secondary, including permissions and the 08:00 handoff. Explain unplanned-leave handling.
4. Draw an **escalation policy** from alert to primary, secondary, duty coordinator; pick **hypothetical** timers and justify them.
5. Define when to page **IC, Security, Data Platform, or vendor** immediately rather than waiting out no-ACK timers.
6. Propose handling if SSO goes down during a severe auth outage, detailing an audited break-glass plan.
7. Outline an **ACKed yet needing functional escalation** scenario and cross-team handoff.
8. Plan a tabletop with injects: alert during shift change, primary loses network, vendor portal down, duplicate charges appear, and responder lacks permissions. Specify data to record.
9. Propose at least five KPIs covering coverage, ACK, engagement time, accurate routing, handoff quality, and access readiness.
10. Write two post-drill improvement actions with **owner, due date, completion evidence** in a blameless postmortem spirit.

**Self-check hints:** Primary matching secondary defeats backup independence. Stale Identity owner misroutes pages even if paging works. Missing after-hours Slot Database coverage can block Appointment API recovery. When SSO fails, emergency access paths must be prepared beforehand. For duplicate charges, mobilize data and payments early; never retry without knowing real state. An ACK does not prove permissions or capability to act.

## 19. Pre-Production Acceptance Checklist

- [ ] Every in-scope service has a **stable service_id**, confirmed primary operational owner, and easily searchable directory record.
- [ ] **Primary, secondary, coverage, and escalation paths** are role-defined; routes are non-empty and independent where required.
- [ ] Emergency contact fields resolve to **active schedules**, not static staff lists.
- [ ] Support windows, timezones, holidays, sudden swaps, and **confirmed handoff rules** are clear.
- [ ] Mechanisms exist for **no-ACK**, **ACKed without progress**, and missing expertise/permissions.
- [ ] Criteria exist to page **IC, communications, security/privacy, data owner, dependency teams, and vendors** by impact/risk.
- [ ] Responders have working links to **dashboards, logs/traces, runbooks, dependency maps, and recovery verification**.
- [ ] Alert labels route accurately by **service_id, environment, and route**, with noise reduction and ACK/escalation auditing.
- [ ] Controlled **backup channels** and emergency access exist if SSO, chat, or paging tools fail.
- [ ] Personal data, permissions, and emergency channels are securely governed; no secrets in widely shared directories.
- [ ] Tested via **controlled live pages, no-ACK drills, shift swaps, functional escalations, and major incidents**.
- [ ] Metrics track **route coverage, time to ACK, time to engagement, misrouting rate, and handoff quality**.
- [ ] Directories and schedules are **updated and re-verified** after org, config, or incident changes.
- [ ] Gaps become improvement actions with **owners, due dates, and verification tests**, blamelessly.

**Key takeaway:** The goal is not merely "having a directory and schedule", but ensuring that **from an impactful signal, you reach the right person, they confirm accountability, hold the permissions and tools to act, know when to pull in extra teams/IC, and hand off without losing context**. Testing that chain upfront helps teams detect, triage, coordinate, mitigate, and verify recovery faster when production breaks.
