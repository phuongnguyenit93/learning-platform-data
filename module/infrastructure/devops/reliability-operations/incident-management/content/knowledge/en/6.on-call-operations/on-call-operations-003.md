# Routing Alerts to the Right Team and Active On-Call Responder

## Learning Objectives

After this lesson, learners will be able to:

- Explain the end-to-end path from **monitoring signal → alert → routing policy → on-call schedule → recipient → incident process**.
- Build rules that select the right **service-owning team** based on metadata and support scope, without relying on a specific individual's name.
- Combine **impact severity, environment, support hours, primary/backup, and escalation policy** to decide whether to page, send a notification, or create a ticket.
- Handle alerts missing an owner, multi-team dependencies, shift changes, integration failures, or unresponsive recipients without dropping critical alerts.
- Test the path end-to-end, detect misroutes, and measure routing quality to improve runbooks and post-incident response.

This lesson belongs to the **On-Call Operations** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from **detection, impact classification, Incident Command, investigation, mitigation, and recovery verification** through **emergency communications, blameless postmortems, runbook improvement, and response drills**. Alert routing connects **failure detection systems** to **people capable of acting**; a flawed or slow bridge delays response even when monitoring detected the problem accurately.

## 1. What Is Alert Routing?

**Alert routing** is the process of using alert metadata and operational policy to determine:

1. **Which team** is responsible for initial intake of the affected service?
2. Does the signal require an **urgent page, a monitoring notification, or a ticket**?
3. **Which schedule** applies, and **who is currently primary and backup** at the time of the incident?
4. If nobody acknowledges or the recipient lacks capability, **where does it escalate**?
5. How do we prove delivery to the right place, **valid ACK**, and active coordination?

A rule emailing a group nobody monitors after hours provides no response path for a Sev1. Conversely, paging every engineer for every alert creates noise and degrades responsiveness to genuinely critical incidents.

### 1.1. Distinguishing Mechanisms

| Mechanism | Question it answers | Example |
| --- | --- | --- |
| **Alert rule** | When does a signal meet alert criteria? | Payment success rate drops within observation window |
| **Routing policy** | Which team and channel own this alert? | Production Payment API → Core Payment on-call |
| **Schedule resolution** | Who is on call right now? | An is primary, Chi is backup |
| **Notification escalation** | If unacknowledged by deadline, who is called next? | Page backup, then emergency intake lead |
| **Functional escalation** | ACKed, but need more permissions/expertise—who helps? | Summon Data Platform when database degrades |
| **Incident declaration** | When is formal incident response required? | Payment impact crosses Sev1 threshold |
| **Incident Command** | Who coordinates multiple teams, decisions, and update cadence? | IC assigns responder and communications roles |

**ACK only means a responder has confirmed initial intake accountability**, not that the system has recovered. Likewise, an alert logged as "sent" does not prove the on-call person received it and can act.

### 1.2. Overall Path

~~~mermaid
flowchart LR
    A["SLIs / metrics / logs / synthetic checks"] --> B["Alert rule"]
    B --> C["Normalize and validate metadata"]
    C --> D{"Routing policy"}
    D -->|"Urgent"| E["Owning team + on-call schedule"]
    D -->|"Non-urgent"| T["Ticket / tracking channel"]
    D -->|"Missing owner or config"| F["Accountable fallback"]
    E --> P["Active primary"]
    P --> Q{"Valid ACK?"}
    Q -->|"Yes"| I["Triage / open incident if needed"]
    Q -->|"No"| S["Backup / escalation tier"]
    S --> I
    F --> I
    I --> R["Mitigate / verify recovery / post-incident"]
~~~

This is an **accountability model**, not a representation of a specific product. Each step needs traceable telemetry: alert source, matched rule, chosen team/schedule, paged person, ACK timestamp, and linked ticket/incident.

## 2. Source of Truth for Service Ownership

To reach the **right team**, you must first know who owns the service. Avoid guessing from hostnames, free-text strings in messages, or whoever last fixed a bug.

### 2.1. Service Catalog and Owner Mapping

A **service catalog** or ownership registry should provide:

| Field | Meaning | Example value |
| --- | --- | --- |
| `service_id` | Stable service identifier | `payment-api` |
| `owning_team` | Team accountable for initial intake | `core-payment` |
| `environment_scope` | Covered environments | `prod`, `dr-prod` |
| `support_policy` | Support tier and committed hours | `payment-24x7` |
| `primary_schedule` | Reference to primary schedule | `core-payment-primary` |
| `backup_schedule` | Reference to backup schedule | `core-payment-backup` |
| `dependency_owners` | Specialist teams that may need to assist | `data-platform`, `network` |
| `runbook_url` | Intake and mitigation documentation | Managed internal link |
| `catalog_owner` | Person/team approving metadata | Service catalog maintainer |

These values are **illustrative**, not real team names. Change processes must update the catalog when services transfer ownership, split, or merge teams. A stable service ID keeps policies working across organizational changes.

### 2.2. Do Not Hardcode an Engineer Into Rules

Bad configuration example: "When Payment API fails, message An" because An is the most experienced engineer. Once An rotates off or goes on leave, the rule keeps paging the wrong person.

Proper design:

~~~text
Alert(service_id=payment-api, environment=prod, severity=sev1)
  → Catalog resolves owner = core-payment
  → Production critical policy = payment-24x7
  → Resolve schedule = core-payment-primary
  → Primary at page time = active on-call person on official schedule
  → If no ACK = scheduled backup → final escalation tier
~~~

Individual identities must be **resolved at page time**, honoring active swaps/overrides. Never copy static phone lists across multiple alert rules.

### 2.3. When an Alert Has No Owner

A Sev1 with a missing or nonexistent `service_id` **must never be silently dropped**. Policy must define:

- An **urgent fallback route** with an active schedule and accountable initial triage owner.
- An audit event explaining why no owner was found.
- A ticket to fix the source data/catalog with an assigned owner.
- A handover workflow to the proper team **with confirmed acceptance**.

Fallbacks must have **internal response expectations**, primary/backup coverage, and drills. An unmonitored shared inbox is not a valid fallback for critical alerts.

## 3. Standardizing the Alert Data Contract

Routing is unreliable if monitoring sources emit the same concept under varying label values, omit required fields, or leak sensitive data.

### 3.1. Core Fields

| Field | Purpose | Example / notes |
| --- | --- | --- |
| `alertname` | Condition or symptom type | `PaymentSuccessRateDrop` |
| `service_id` | Service catalog lookup key | `payment-api`, must be controlled |
| `environment` | Distinguishes production/staging/dev | `prod` |
| `severity` | Impact level per organizational rules | `sev1`, may adjust after triage |
| `region` / `cluster` | Failure scope if relevant | Only use to pick owner when ownership differs by region |
| `source` | Where detected | `prometheus`, `synthetic` |
| `starts_at` | When signal started | Timestamp with time zone / UTC |
| `alert_id` / `fingerprint` | Tracking and deduplication | Not equivalent to incident ID |
| `summary` | Description of impact or symptom | No tokens, PII, card data |
| `runbook_url` | Handling instructions | Must stay working and accessible |
| `dashboard_url` | Inspect impact severity | Should link to relevant service scope |

`owning_team` may appear in the alert, but must come from a **trusted source** or be validated against the catalog. An unmanaged workload must not be allowed to alter labels to redirect pages to another team.

### 3.2. Standardized Payload Example

~~~yaml
# Illustrative data; not a complete config for any paging tool.
alert_id: "evt-2026-1201-0042"
alertname: PaymentSuccessRateDrop
service_id: payment-api
environment: prod
region: ap-southeast-1
severity: sev1
source: synthetic-monitoring
starts_at: "2026-12-01T14:07:00Z"
summary: "Payment transaction success rate degraded"
runbook_url: "https://internal.example/runbooks/payment-success-rate"
dashboard_url: "https://internal.example/dashboards/payment-api"
~~~

**Severity reflects customer/business impact and risk**, not just CPU height or pod restart counts. Security signals, data-loss risks, or corrupted transactions may use dedicated emergency routes per policy.

### 3.3. Input Validation

- **Allowed values:** severity, environment, and event class must use an allowlist; `prod` and `production` must be normalized consistently.
- **Stable fields:** route by authoritative service/team, avoiding ephemeral request IDs, pod IDs, or IPs as owners.
- **Provenance of metadata:** record which system set severity, owner, and decision time; prevent arbitrary payloads from bypassing security policies.
- **Sensitive info:** strip tokens, passwords, personal data, and payment details from labels, URLs, or paging messages.
- **Missing fields:** flag invalid metadata, log the reason, and route to a risk-appropriate fallback; never downgrade a Sev1 to a ticket simply because a label is missing.

## 4. Rule Precedence Policy: Choosing the Right Path

One alert can match multiple conditions simultaneously such as "production", "payment", "sev1", and "security". You need a **clear, deterministic, testable precedence order**. For example:

1. **Approved special emergency routes:** security, data-loss risk, or emergency access.
2. **Owner by service and environment:** identifies the team accountable for initial intake.
3. **Policy by severity and time window:** page now, page during committed hours, or create ticket.
4. **Active on-call schedule:** resolves primary and backup at alert time.
5. **Fallback:** calls defined intake team if owner/schedule/route is invalid.
6. **Escalation:** handles no-ACK or responders needing extra support.

This is a **suggested order**; each tool implements route-matching semantics differently. Some stop at the first match; others evaluate multiple branches. During implementation, clarify **which rule wins, when matching stops, and when multiple teams are notified concurrently**.

### 4.1. Illustrative Routing Matrix

Suppose Payment API is owned by Core Payment; the shared database is owned by Data Platform.

| Alert / context | Initial receiving team | Delivery mode | Rationale |
| --- | --- | --- | --- |
| **Production** Payment API, Sev1 due to widespread payment failure | Core Payment on-call | Page primary; mobilize IC/backup per process | Customer-facing service is impacted |
| **Production** Payment API, Sev2 | Core Payment on-call | Page per support commitment | Needs prompt responder and backup |
| **Staging** Payment API, test failure with no production impact | Core Payment backlog | Ticket during support hours | No reason to wake someone after hours |
| Shared database degradation impacting multiple apps | Data Platform on-call and affected service owners | Page by severity; multi-team coordination | Needs infra owner and business-impact owners |
| Signs of secret leak tied to Payment API | Security on-call with Core Payment per policy | Dedicated emergency route | Preserve evidence, contain blast radius |
| Sev1 with invalid `service_id` | Incident intake / fallback on-call | Page fallback and open ticket to fix metadata | Never drop unowned critical alerts |
| Noisy metric without urgent action | Owner queue | Log event/ticket, do not page | Reduce alarm fatigue |

**Sev1/Sev2/Sev3 are illustrative severity tiers.** Organizations may use P0–P3 or other scales; distinguish impact severity from backlog priority.

### 4.2. Routing by Environment and Time Window

"A 24×7 service" does not mean every alert pages 24×7. A policy may distinguish:

- **Critical 24×7:** loss of critical functionality, data/security risk, major impact.
- **Operational hours:** non-urgent operational issues within windows like 08:00–17:00 per policy.
- **Asynchronous:** tickets for staging, performance tuning, or long-term work.

Support hours must specify time zone, weekends, holidays, and overrides. For international schedules, tooling must handle Daylight Saving Time (DST) and avoid ambiguous local timestamps.

## 5. Connecting Policies to Primary/Backup Schedules

**Routing selects the team**, while **schedule resolution selects the person**. These two steps can be maintained independently, provided they draw from the same approved source of truth.

Example Core Payment schedule running 09:00 Monday to 09:00 next Monday, Asia/Ho_Chi_Minh time zone:

| Week | Primary | Backup |
| --- | --- | --- |
| 1 | An | Chi |
| 2 | Binh | Dung |
| 3 | Chi | An |
| 4 | Dung | Binh |

If a Sev1 arrives at **21:07 ICT in Week 1**, the system calls An first, then Chi upon ACK timeout. If a new alert arrives after **09:00 ICT on the Week 2 handover**, the system must call Binh, with Dung as backup. An **open incident** is handed over via its own process and does not automatically switch owners merely because the schedule rolled over.

### 5.1. Mandatory Invariants

- Throughout all committed hours, there is a **valid, distinct** primary and backup, or an approved alternative mechanism.
- Scheduled people genuinely possess skills, access, and functioning notification devices.
- Shift swaps, leave, special shifts, and effective timestamps are updated in the **official schedule source**.
- Private chat agreements do not replace pager config; personal phone numbers are not copied into alert rules.
- If the schedule cannot be queried or is empty, the system **logs an error and routes to an accountable fallback**.
- Both incoming and outgoing responders understand accountability for new alerts vs. open incidents.

**A primary who has ACKed can still summon backup immediately** when impact is severe or multiple incidents occur concurrently. That is resource mobilization, distinct from escalating because primary did not respond.

## 6. Illustrative Policy Configuration

The example below uses **pseudo-YAML** to illustrate structure; it is **not directly runnable syntax** for Alertmanager, PagerDuty, or another platform. In production, use your tool's actual schema and verify behavior when multiple rules match.

~~~yaml
# PSEUDO-CONFIG: for training only, do not deploy directly.
routing_policy:
  version: 1
  time_zone: Asia/Ho_Chi_Minh
  catalog_source: approved-service-catalog

  validation:
    required: [alertname, service_id, environment, severity]
    on_invalid_critical: emergency-intake-oncall
    on_invalid_routine: operations-triage-queue

  routes:
    - id: security-critical
      priority: 10
      match:
        signal_class: security-critical
      target: security-oncall
      notify_service_owner: true
      channel: page

    - id: payment-production-sev1
      priority: 20
      match:
        service_id: payment-api
        environment: prod
        severity: sev1
      team: core-payment
      primary_schedule: core-payment-primary
      backup_schedule: core-payment-backup
      channel: page

    - id: payment-production-sev2
      priority: 30
      match:
        service_id: payment-api
        environment: prod
        severity: sev2
      team: core-payment
      primary_schedule: core-payment-primary
      backup_schedule: core-payment-backup
      channel: page

    - id: staging-routine
      priority: 80
      match:
        environment: staging
        severity: sev3
      team_from_catalog: true
      channel: ticket

  fallback:
    critical: emergency-intake-oncall
    routine: operations-triage-queue

  escalation:
    first_page: "T+0m"
    no_ack_page_backup: "T+5m"
    no_ack_page_last_resort: "T+10m"
    last_resort: incident-escalation-lead

  audit:
    record_policy_version: true
    record_route_and_owner: true
    record_schedule_and_recipient: true
    record_delivery_ack_escalation: true
~~~

The **T+5/T+10 minute thresholds are for drills only** and must be calibrated by severity and real response capability. Special rules like security may require **Security as lead with the service owner supporting**, rather than spawning multiple independent coordination tracks.

### 6.1. Conceptual Routing Logic

~~~text
route(alert, now):
    normalized = normalize_and_validate(alert)
    if invalid:
        record_metadata_error(normalized)
        return fallback_for_risk(normalized)

    owner = catalog.lookup(normalized.service_id,
                           normalized.environment)
    if owner missing:
        record_owner_resolution_error(normalized)
        return fallback_for_risk(normalized)

    policy = choose_policy_by_precedence(normalized, owner)
    if policy missing:
        record_unmatched_policy(normalized)
        return fallback_for_risk(normalized)

    if policy.delivery_mode == "ticket":
        return create_ticket(owner.queue, normalized)

    schedule = resolve_schedule(policy, owner, now)
    if schedule missing or invalid:
        record_schedule_gap(normalized)
        return fallback_for_risk(normalized)

    page(schedule.primary, normalized)
    if no_valid_ack_at(policy.backup_deadline):
        page(schedule.backup, normalized)
    if no_valid_ack_at(policy.last_resort_deadline):
        page(policy.last_resort, normalized)

    record_route_decision(owner, policy, schedule, normalized)
~~~

This is **pseudocode**: in reality, sending pages, receiving ACKs, and triggering escalations happen asynchronously. Handle idempotent retries, late ACKs, duplicate events, network issues, and the fact that notification receipt time may differ from send time.

## 7. When to Escalate and When to Open an Incident

### 7.1. Escalation Due to No ACK

| Elapsed time from first page | Condition | Illustrative action |
| --- | --- | --- |
| **T+0** | Alert meets paging criteria | Page scheduled primary |
| **T+5 min** | No valid ACK | Page backup, log timestamp and contact |
| **T+10 min** | Still no ACK | Page final escalation tier or intake |
| **Immediately on ACK** | Responder accepts accountability | Triage, assess impact, follow runbook |
| **During incident** | Severe impact or exceeds one person's capacity | Mobilize IC/SME/backup, assign roles and communicate |

Procedures must clarify **who is actually accountable** when a late ACK arrives—e.g., primary ACKs after backup already took over. Responders and IC (if present) announce assignments to avoid two people making conflicting changes.

### 7.2. ACKed, Yet Still Must Summon Support

Scenario **missing access permissions**: primary ACKs within one minute but lacks rights to execute the approved mitigation. The "no ACK" timer will not trigger backup. Primary must proactively call an authorized person per the runbook or specialist route.

Scenario **multi-service Sev1**: primary ACKs immediately, yet needs a coordinator, database responder, and stakeholder comms lead. IC can be activated as soon as impact meets criteria, **without waiting for escalation timers to expire**.

Scenario **ACKed then unreachable**: tooling showing ACK does not guarantee response progress continues. Define how to detect an unresponsive responder and perform a confirmed handover to backup.

## 8. Reducing Noise: Dedup, Grouping, Silencing, and Inhibition

One database outage can generate hundreds of alerts from APIs, queues, workers, and infrastructure. Sending each alert as an independent page creates noise, while grouping everything too broadly can mask a new Sev1.

| Mechanism | Objective | Risk |
| --- | --- | --- |
| **Deduplication** | Prevent endless duplicate pages for the same alert | Overly broad dedup key drops distinct events |
| **Grouping/correlation** | Bundle related signals for the responder | Merges independent incidents, hides owners |
| **Silencing** | Temporarily mute alerts per approved scope/duration | Silence expires with no cleanup or blocks critical alerts |
| **Inhibition** | Suppress child alerts when a representative parent alert exists | Accidentally hides customer-impact signals |

Practical rules:

- Pages must carry an **expected action** and runbook. Do not wake responders with non-actionable notifications.
- Deduplicate on stable attributes, e.g., alert class + service + environment + appropriate scope; avoid volatile request IDs.
- Preserve the ability to **escalate notification urgency** if a new Sev1 appears or impact widens within a group.
- Every silence requires an **owner, reason, scope, expiration**, and approval log.
- Do not inhibit application alerts simply because a database alert fired if doing so leaves nobody accountable for payment user experience.
- Prefer routing accurately to the right team and person over broadcasting "just to be safe"; strengthen fallbacks and metadata validation instead of broadcasting.

## 9. Handling Complex Scenarios

### 9.1. A Multi-Team Incident

Payment API times out calling the shared database. Logical flow:

1. Alert for Payment API impact reaches **Core Payment** first.
2. Primary verifies failed transactions, logs symptoms and start time.
3. With evidence implicating the database, summon **Data Platform on-call** to accept a specific investigation item.
4. If impact is severe enough, activate an **IC** to assign roles, align goals, and set update cadence.
5. Core Payment keeps verifying the payment journey; Data Platform verifies the database platform; teams hand over work items once the receiver **confirms accountability**.

Do not auto-route every application alert to the database team merely because connection symptoms appear; that can erase visibility into user impact.

### 9.2. Unclear Owner or Unmatched Rule

- Log alert/metadata and why no route matched.
- Route critical alerts to an **accountable, staffed fallback route** with sufficient triage context.
- Never downgrade Sev1 to a low-urgency queue just due to missing metadata.
- Open a ticket to fix the catalog/producer, add tests, and re-verify after the fix.
- If label tampering is suspected, verify source authenticity and prevent untrusted payloads from crossing security boundaries.

### 9.3. Service Ownership Transfer

When transferring Payment API from Team A to Team B, announce the effective timestamp and verify:

- Catalog, routing policy, primary/backup schedules, runbooks, escalation, and production access.
- Accountability for open incidents, active silences, and follow-up work.
- Test alerts around both sides of the cutover timestamp; test fallback if the new team is not ready.
- Post-handover audit to ensure no legacy rules still hardcode Team A members.

### 9.4. Alerts Reaching the Wrong Person After Shift Handover

Check timestamps and time zones, active overrides, schedule caches, retries of older notifications, whether the alert fired before or after handover, and open-incident status. Do not simply swap a phone number and stop: **find why it misrouted** and retest around the shift boundary.

### 9.5. Paging Provider or Network Failure

Systems must maintain an appropriate alternative notification path: who initiates the call tree, a sufficiently independent backup channel, how receipt by a real person is verified, and where temporary logs are kept. Never store personal phone numbers, tokens, or secrets in public runbooks; use access-controlled directories.

## 10. Testing Routing: Simulation and End-to-End

**Syntactically valid config does not prove routing is right.** Schedules may be empty, responders may lack access, escalations may point wrong, or devices may fail to receive notifications.

### 10.1. Two Testing Layers

**Logic testing / simulation:** feed synthetic alerts and timestamps to verify expected route ID, team, schedule, delivery mode, and recipient. Sends no real pages.

**Controlled end-to-end testing:** emit marked test events through the real integration, confirming the router selects the right rule, notifications reach the right account/device, ACK works, and backup triggers when primary simulates no-ACK. Execute within authorized scope without disrupting real shifts.

### 10.2. Recommended Test Matrix

| Test | Condition | Expected result |
| --- | --- | --- |
| R01 | `payment-api/prod/sev1` during business hours | Pages Core Payment primary |
| R02 | Same Sev1 alert at 02:00 ICT | Still pages if critical 24×7 |
| R03 | `payment-api/staging/sev3` | Ticket in right queue, no after-hours page |
| R04 | Primary does not ACK before timeout | Backup paged, escalation logged |
| R05 | Neither primary nor backup ACKs | Final escalation tier triggered |
| R06 | Override or shift change just took effect | New alert goes to incoming responder |
| R07 | Unregistered `service_id`, Sev1 | Emergency fallback and metadata fix ticket |
| R08 | Missing/invalid severity | Validator logs error, preserves high-risk handling path |
| R09 | `signal_class=security-critical` | Routes to Security and relevant owner |
| R10 | Multiple repeated alerts from same cause | Dedup/grouping works; new Sev1 still stands out |
| R11 | Two rules match simultaneously | Follows defined precedence and multi-route behavior |
| R12 | Paging provider outage | Backup channel reaches a real recipient |
| R13 | Team ownership transfer at effective timestamp | Routes before/after timestamp per approved catalog |
| R14 | Notification retry after ACK | Does not spawn harmful duplicate handling, audit preserved |
| R15 | Platform failure affecting multiple products | Owners assigned per item and IC activated if needed |

### 10.3. Evidence to Retain

- Test alert ID, severity, environment, timestamp with time zone.
- Service catalog, routing policy, and on-call schedule versions.
- Matched rule, team, schedule, actual recipient, and delivery state.
- ACK/escalation timestamps, corresponding ticket or incident link.
- Discrepancies between expected and observed results; fix owner and retest outcome.

Never intentionally break production just to prove routing without approval; prefer notification tests and simulations in safe environments.

## 11. Measuring Routing Quality

A system reporting "notification sent" for 100% of alerts can still delay response if routed to the wrong person. Also track:

| Metric | Meaning | What to investigate |
| --- | --- | --- |
| **Valid route rate** | Alerts resolving to a valid rule/owner/schedule or target ticket | Missing metadata, stale catalog |
| **First correct owner** | Alerts reaching the right initial accountable team upon review | Overly broad rules, outdated ownership |
| **Fallback rate** | Share of alerts hitting the backup/intake fallback path | Incomplete catalog, broken schedules |
| **Time to acknowledge (TTA)** | Page to valid ACK; track median/P95 | Slow delivery, wrong person, overload |
| **No-ACK escalation rate** | Pages escalating to backup/final tier | Unfeasible schedule, device delivery failure |
| **Misroute / off-hours noise** | Pages to wrong team, wrong hours, or non-actionable | Wrong severity/rule, duplicate notifications |
| **Coverage gaps** | Committed minutes lacking valid primary/backup | Leave, overrides, understaffing |
| **Policy change quality** | Share of changes passing simulation and testing | Recurring errors at ownership/shift changes |

Illustrative formula:

~~~text
First correct owner (%) =
    Reviewed alerts routed to the right accountable team on first attempt
    -------------------------------------------------------------------- × 100
                   Total alerts evaluated for ownership
~~~

Agree on the denominator, avoiding evaluating only Sev1s while ignoring misrouted routine shifts. Slice by service, team, severity, time window, and week; use data for **system improvement**, not individual blame.

### 11.1. Monitoring the Routing System Itself

Alert when:

- A critical service loses an owner or primary/backup during committed hours.
- Paging/API system returns errors or notification queues back up.
- Fallback route rate spikes unexpectedly.
- Critical silences expire overdue, rules change unreviewed, or catalog sync fails.
- Active schedule resolution fails or misrouted pages spike.

Alerts about a **broken paging provider** must not travel solely through that provider. Use an independent monitoring path and fallback channel.

## 12. Change Control for Rules and Ownership

A tiny change like renaming an environment can prevent a Sev1 from matching policy. Manage routing like production config with versioning, review, testing, and rollback.

1. **State purpose of change:** which services, severities, hours, and teams are affected.
2. **Confirm owner and schedule:** does the receiving team have access, primary/backup, runbooks, and contact channels?
3. **Assess in-flight impact:** open alerts, incidents, silences, and retrying notifications.
4. **Run test matrix:** normal routes, exceptions, fallback, security, after-hours, and shift-boundary cases.
5. **Apply under control:** record version, approver, and effective timestamp.
6. **Test end-to-end:** verify the actual responder receives notification and ACKs in test.
7. **Monitor post-change:** misroutes, fallback, TTA, and coverage gap signals.
8. **Rollback if needed:** restore a verified policy version while confirming the previous team still has valid schedules and rights.
9. **Update docs:** catalog, runbooks, on-call guides, and incident lessons learned.

For open incidents, **policy changes do not replace ownership handover**. The IC decides who retains tasks and transition timing.

## 13. Case Study: Right Team, Wrong Person

**Hypothetical context:** Core Payment owns production Payment API. Shift handover is at **09:00 ICT**. After handover, **Binh is primary and Dung is backup**, yet a legacy rule still pages **An**, who just went off shift. At **09:12 ICT**, payment success drops sharply, meeting Sev1 criteria.

### 13.1. What Happens with Misconfiguration

| Time (ICT) | Event | Impact |
| --- | --- | --- |
| **09:12** | Sev1 alert arrives with `service_id=payment-api` | Identifies right team Core Payment |
| **09:12** | Rule calls An due to hardcoded recipient | Active responder Binh is not notified |
| **09:17** | An does not ACK; backup also misconfigured | Loses mobilization time |
| **09:22** | Final tier locates and calls Binh | Responder engages late |
| **Post-incident** | Review of rules and schedules uncovers legacy config | Corrective fix and retest scheduled |

### 13.2. Behavior When Routing Works Properly

1. Alert is normalized and looks up catalog, resolving `core-payment`.
2. Production Sev1 policy selects the team's on-call schedule.
3. At **09:12 ICT**, resolver picks **Binh primary, Dung backup** per active shift.
4. Binh ACKs and triages. Upon confirming widespread transaction impact, Incident Command triggers and dependent teams are paged based on evidence.
5. Responders mitigate via runbook; IC coordinates and updates; both verify payment outcomes, data, and backlog before closing.
6. Blameless postmortem analyzes alert → route → recipient → ACK → mitigation, adding tests **before and after shift handover** to prevent recurrence.

All names, times, and events are **hypothetical**. Lesson: "reaching the right team" is not enough; the path must reach the **right accountable person at the moment response is needed**, backed by reliable backup and escalation.

## 14. Practice Exercise: Designing a Policy

Assume:

- **Core Payment:** owns Payment API; production Sev1/Sev2 supported 24×7.
- **Data Platform:** owns shared database; 24×7 critical incident rotation.
- **Security:** emergency path for intrusion and secret exposure.

Hypothetical time is **23:30 ICT**, Core Payment has **An primary and Chi backup**.

| Alert | Input data | Question |
| --- | --- | --- |
| **A** | `payment-api/prod/sev1`, many payment failures | Who receives first, and what if no ACK? |
| **B** | `payment-api/staging/sev3`, a test job fails | Page after hours? |
| **C** | `payment-api/prod/security-critical`, suspected key leak | Which teams join, who coordinates? |
| **D** | `service_id=unknown/prod/sev1` | How do we avoid dropping the incident? |
| **E** | `payment-api/prod/sev2`, many database connection errors | Who is intake owner and supporting team? |

### 14.1. Suggested Answers

**A:** Catalog resolves Core Payment; primary An is paged. On no-ACK timeout, page Chi then final escalation tier. Once Sev1 impact is verified, activate IC.

**B:** Ticket to Core Payment's staging queue within committed hours; do not wake anyone after hours without an urgent exception.

**C:** Per security policy, summon Security and Core Payment in their respective roles; keep sensitive details out of broad notifications. When opening an incident, establish an IC and mitigation owner.

**D:** Validate metadata, route Sev1 to staffed emergency fallback, then verify owner and open a ticket to fix label source/catalog.

**E:** Core Payment receives Payment API symptoms; summons Data Platform with database evidence; IC coordinates if impact widens.

Learners should also submit a **routing diagram with backup/escalation** and at least **one test case around shift handover**. Evaluation checks route selection, schedules, active recipients, escalation reasoning, and verification evidence—not just team names.

## 15. Checklist for Reliable Routing

### Metadata and Ownership

- [ ] Critical services have a stable `service_id`, approved owner, and clear support hours.
- [ ] Alerts include service, environment, severity, and signals; label validation and normalization exist.
- [ ] Policies use catalog/schedules, never hardcoded individual names.
- [ ] Critical severities missing an owner or rule have a staffed fallback path.

### Policy, Schedules, and Escalation

- [ ] Rule precedence when multiple routes match and multi-team fan-out behavior are documented.
- [ ] Page/ticket routing by severity, environment, and support hours is verified.
- [ ] Resolver uses actual primary/backup, factoring overrides, leave, time zones, and handovers.
- [ ] No-ACK timeouts, final escalation tier, and functional escalation even after ACK are defined.
- [ ] Dedup, grouping, and silences have guardrails so new critical alerts are not masked.
- [ ] Role separation exists for Incident Command, technical responders, and communications lead.

### Testing, Observability, and Improvement

- [ ] Simulated normal routes, wrong owners, missing metadata, off-hours, shift changes, security, and multi-team cases.
- [ ] Controlled end-to-end notification tested, observing real recipient and ACK.
- [ ] Fallback channel exists if paging provider fails.
- [ ] Audit log captures alert, route ID, policy version, owner, schedule, recipient, delivery, and escalation.
- [ ] Track misroutes, fallback rate, first correct owner, TTA, noise, and coverage gaps.
- [ ] Every owner/rule change has review, tests, and rollback; use blameless postmortems to fix systemic causes.

## Summary

Reliable routing builds a verifiable decision chain: **standardized alert → right catalog owner → severity- and hours-appropriate policy → active primary/backup schedule → real recipient → escalation and Incident Command when needed**.

Routing quality is measured by **meaningful signals reaching the right accountable person capable of acting**; a "notification sent" status is insufficient. Every misroute, drill, and real incident is an opportunity to update catalogs, rules, schedules, runbooks, and fallbacks—shortening mobilization time, reducing noise, and supporting mitigation, communications, recovery verification, and useful postmortems.
