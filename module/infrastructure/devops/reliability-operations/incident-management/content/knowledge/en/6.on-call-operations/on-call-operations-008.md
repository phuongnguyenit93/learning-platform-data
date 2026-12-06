# Managing Changes to On-Call Schedules and Contact Information

## Learning Objectives

After this lesson, learners will be able to:

- Explain why changes to **on-call schedules** and **contact methods** directly affect incident response reliability.
- Distinguish **one-off overrides, shift swaps, temporary overrides, long-term rotation updates, service ownership transfers, and contact method updates**; understand the difference between updating schedules and handing over open incidents.
- Design a workflow covering **request → coverage/capability check → confirmation/approval → official source update → testing → notice/handover → audit trail**.
- Verify the right alert recipient at effective boundaries, including primary, backup, escalation, time zones, holidays, fallback channels, and out-of-sync integrations.
- Safely handle urgent shift changes, lost phones, broken accounts/MFA, offboarding staff, missing ACKs, or paging service outages.
- Manage contact information under principles of **accuracy, privacy, access control, and verification**; evaluate change quality using test cases and operational metrics.

This lesson belongs to the **On-Call Operations** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from **detection, impact severity classification, and Incident Command through investigation, mitigation, and recovery verification**, alongside **emergency communications, blameless postmortems, runbook improvements, and response drills**. When schedules or contact paths are wrong, the entire chain stalls even when monitoring detects failures immediately.

> **Operational principle:** "Updating a name in a calendar table" does not mean "alerts will actually reach a capable, available responder." A change only meets requirements when **accountability scope, effective timestamp, reachability, fallback path, and verification evidence** are all clear.

## 1. On-Call Schedules and Contact Info Are Two Distinct Layers

### 1.1. Four Questions That Must Be Answered

For a service requiring 24×7 response, tooling must resolve four distinct steps:

1. **Which service and team?** Service catalog plus routing policy determine the owning team.
2. **Who is accountable right now?** On-call schedules and overrides resolve primary and backup for that timestamp.
3. **How do we reach that person?** Paging systems fetch active contact methods, priority order, and fallback channels.
4. **Can that person actually respond?** Recipient must have skills, permissions, tools, working devices, and bandwidth; ACK and triage activity confirm intake.

~~~mermaid
flowchart LR
    A["Alert + service_id + severity"] --> B["Routing policy / service owner"]
    B --> C["Active primary/backup schedule"]
    C --> D["Individual responder contact profile"]
    D --> E["Provider sends notification"]
    E --> F{"Valid ACK?"}
    F -- "Yes" --> G["Triage / incident response"]
    F -- "No" --> H["Backup / escalation / fallback"]
    H --> G
~~~

Changing a **phone number** without altering the schedule keeps the same responder while updating their delivery channel. Changing the **on-call person** without checking the incoming responder's contact methods may pick the right name while failing delivery. Changing the **service owner** requires reviewing routing policies, schedules, runbooks, and production access together.

### 1.2. Related Concepts

| Object | Role | Managed source of truth |
| --- | --- | --- |
| **Service ownership** | Team accountable for service/environment | Approved service catalog |
| **Routing policy** | Selects team/schedule, page vs. ticket, no-ACK path | Alerting/paging platform, change-controlled config |
| **On-call schedule** | Primary/backup by hour, day, person, region | Official schedule with history/overrides |
| **Escalation policy** | Next person/tier upon non-response | Operational policy linked to schedule and impact |
| **Contact profile** | Delivery channels for an authenticated responder | Individual profile in paging/identity tool with access control |
| **Contact verification** | Proof a channel actually delivers and ACKs | Test notification or controlled verification event |
| **Incident assignment** | Active IC, technical lead, SMEs, communications | Official incident record/timeline |
| **Handover** | System state, risks, temporary configs, and open work | Handover record linked to incidents/changes/tickets |

**Schedule for new alerts** and **assignments in open incidents** are two separate states. Rotating a shift does not automatically transfer IC or technical responder roles on an ongoing outage.

## 2. Identifying Types of Changes to Manage

### 2.1. Classification Table

| Change type | Example | Primary risk | Scope to verify |
| --- | --- | --- | --- |
| **One-off override** | An busy Tuesday evening; Chi covers 18:00–23:00 | Override never expires, backup lost | Effective window, target schedule, expiry, assignee |
| **Shift swap** | An and Binh trade Week 2 ↔ Week 4 | One person double-booked, team loses coverage | Both shifts, rest gaps, roles, mutual confirmation |
| **Emergency replacement** | Primary sick, device lost, or network outage | Gap with zero responder | Backup/final tier, activation time, real ACK |
| **Long-term rotation edit** | Adding newcomer to rotation next month | Broken cadence, newcomer unready | Full forward horizon, holidays, fairness of load |
| **Primary/backup adjustment** | Chi moves to primary, An moves to backup | Same person twice, backup lacks access | Both roles, escalation, test notification |
| **Service ownership transfer** | Payment API moves from Core Payment to Payment Platform | Old policy keeps paging old team | Catalog, alert labels, schedules, runbooks, access, handover |
| **Contact methods update** | New phone, adding SMS/voice, changing identity email | Unverified channel, stale push token | Contact profile, priority order, delivery and ACK test |
| **Emergency directory update** | Changing final-tier contact or vendor contact | Call tree points to departed owner | Access controls, on-duty contact, fallback plan |
| **Staff onboarding/offboarding** | Joining or leaving the team | Departed member still paged; newcomer lacks access | Schedules, policies, contacts, access, ownership, docs |

Never equate **a personal contact update** with **a service ownership change**. Review rigor must match risk level.

### 2.2. Planned Changes vs. Emergency Changes

**Planned changes:** requested ahead of time, coverage checked, replacement accepts and approver signs off, updated before start time, delivery tested, then ticket closed.

**Emergency changes:** restore coverage immediately when an active responder becomes unavailable. An authorized **emergency override** per policy may be applied first, followed by retroactive review and documentation. Emergency processes never permit erasing history, using shared accounts, or skipping real human ACK.

## 3. Invariants That Must Never Break During Schedule Changes

A schedule can be syntactically valid yet operationally useless. Before approving, verify these **coverage invariants**.

### 3.1. Coverage and Qualified Responders

- Every moment within **committed support hours** has a valid primary.
- Backup/escalation paths match service tier and policy; never accidentally assign the same person as both primary and backup if doing so removes redundancy.
- Scheduled responders **know the service scope**, have runbooks, necessary production access, and working contact channels.
- Responders **accepted the shift or were assigned via confirmed mechanism**; never assume "listed name" equals availability.
- Two overlapping schedules or critical services do not stack onto one person simultaneously without load-sharing mechanisms.
- Rest intervals, holidays, night shifts, and health/workload caps follow applicable policy.
- Backup escalation remains functional if primary fails to ACK, multiple incidents coincide, or connectivity drops.

Example: Binh knows Payment API well yet lacks production log access, while An is backup but traveling with no pager reception. Editing the schedule to list "two names" does not establish **real response capacity**. Pick eligible staff or arrange a valid mentored pair.

### 3.2. Effective Timestamps and Time Zones

Changes must state explicitly:

- **Start time** and **end time** with time zone, e.g., `2026-12-04 18:00 +07:00`.
- Accountability role: primary, backup, final tier, or partial team slice.
- Service, environment, region/hours covered.
- Relation to base rotation: temporary override vs. permanent rotation change.
- Upon override expiration, which schedule resumes and whether re-verification is required.

Avoid vague phrases like "tomorrow night," "Monday morning," or "rest of this week" in official configs. In regions observing Daylight Saving Time (DST), local wall-clock times can repeat or vanish. Use **timestamps with offsets/UTC or explicit time zone rules** and test right across shift boundaries.

### 3.3. Invariant Verification Table

| Invariant | Failure example | Fix before applying |
| --- | --- | --- |
| **Primary always exists** | Override ends 22:00, new rotation starts 23:00 | Align boundaries or schedule interim coverage |
| **Backup truly independent** | Swap leaves An as both primary and backup | Pick a distinct backup with access and skills |
| **No impossible concurrent load** | Chi assigned two Sev1-critical services at once without help | Redistribute load, add backup, adjust plan |
| **Receiver holds permissions** | Newcomer lacks dashboard/cluster access | Complete onboarding or assign paired shift |
| **Contact devices work** | Push not logged in on new phone | Test push, SMS/voice, and ACK |
| **Schedules and policies stay synced** | Router still references legacy schedule | Update reference, test live route |
| **Emergency info stays protected** | Personal directory committed to public repo | Move to access-controlled store with auditing |
| **Open work retains owner** | Sev1 open yet nobody holds technical lead after shift change | Run dedicated IC handover with confirmed acceptance |

## 4. Roles and Change Permissions

Not everyone requesting a swap should directly edit every policy or another colleague's contact profile.

| Role | Typical rights / duties | Evidence |
| --- | --- | --- |
| **Requester** | States operational reason at needed level, timeframe, replacement, scope | Request with ID and timestamps |
| **Replacement responder** | Confirms availability, pager readiness, skills/access | Acceptance or ACK in workflow |
| **Schedule owner / on-call lead** | Checks coverage, conflicts, workload, and approves within bounds | Approval and schedule validation |
| **Paging administrator** | Executes controlled changes requiring elevated privileges | Audit event / config version |
| **Service owner / SRE lead** | Ensures support policy, backup, runbooks, and service accountability | Review for major scope changes |
| **Incident Commander** | Rules on role changes in open incidents and cross-shift handover | Incident timeline / assignments |
| **Contact profile owner** | Updates personal channels via authenticated flow | Change log, contact test |
| **Security / IT / Identity** | Manages auth, devices, offboarding, access, and sensitive data | Security control verification |

This table is a reference assignment model. Organizations must define who can **request, approve, edit directly, and audit**. A manager authorized to approve swaps does not automatically need read access to raw personal phone numbers; a paging admin does not automatically hold authority to assign shifts unilaterally.

### 4.1. Changes Warranting Extra Review

- Moving an entire critical service schedule to a new team.
- Removing the last responder with Sev1 privileges from a shift.
- Modifying escalation policies or final-tier routes.
- Altering multi-week coverage spanning holidays or time zones.
- Adding someone who has not passed readiness checks to independent rotation.
- Emergency changes executed during an active major incident.

Match approval weight to risk. Do not bury routine verified self-service contact updates in heavy bureaucracy; instead require **authentication and delivery testing**.

## 5. Planned Change Workflow

A clear workflow prevents "swapped in chat without updating the official schedule."

### 5.1. Request-to-Closure Lifecycle

~~~mermaid
flowchart TD
    A["Submit request / log scope and timestamps"] --> B["Check capability and coverage"]
    B --> C{"Conflicts or unmet invariants?"}
    C -- "Yes" --> D["Revise proposed schedule / find eligible person"]
    D --> B
    C -- "No" --> E["Replacement confirms and approver signs off"]
    E --> F["Apply to official schedule source"]
    F --> G["Check resolver and connected systems"]
    G --> H{"Resolution accurate?"}
    H -- "No" --> I["Rollback / activate fallback and fix"]
    I --> G
    H -- "Yes" --> J["Notify + hand over open items/risks"]
    J --> K["Confirm shift acceptance and close change with audit"]
~~~

### 5.2. Concrete Steps

**Step 1 – Record exact request.** Include ID, service, necessary operational reason (without demanding irrelevant private details), before/after primary & backup, start/end timestamps, time zone, change type, requester, and urgent contact path.

**Step 2 – Pre-approval checks.** Simulate schedule before/during/after change window; check gaps, overlaps, both primary and backup, skills, access, concurrent duties, and open incidents. High-risk changes require mitigation plans first.

**Step 3 – Replacement confirmation and approval.** Assignee confirms via documented mechanism; schedule owner approves per risk level. Do not mistake a chat emoji reaction for pager readiness if policy requires explicit confirmation.

**Step 4 – Update official source.** Use swap/override tools or versioned config to apply a timestamped change. Avoid editing multiple base rotations when a single shift override suffices.

**Step 5 – Verify schedule resolution.** Inspect resolved responders **before, during, and after override expiration**. If routing, schedules, and contact profiles live in separate systems, confirm they synced properly.

**Step 6 – Controlled contact test.** For significant changes, use test notifications/sandboxes or approved test channels to verify delivery to the right account/device and ACK behavior, including backup. Never cause production disruption or wake uninvolved people.

**Step 7 – Handover.** Share concise system state, risks, alert silences, temporary configs, incidents, and open tasks. Separate **new-alert ownership** from IC-coordinated active incidents.

**Step 8 – Confirm and close.** Receiver confirms scope, hours, and contact path; change record logs completion status, test evidence, approver, and rollback/reversion plan if anomalies arise.

### 5.3. When to Halt a Change

Do not proceed with independent handover if:

- Replacement has not confirmed or is unreachable.
- Primary/backup/coverage invariants fail policy.
- Incoming responder lacks mandatory access/skills and no supervised arrangement exists.
- Pager or device cannot receive alerts and no fallback exists.
- Schedule resolver fails to reflect the right person at effective boundary.
- A high-risk incident action is mid-flight where swapping would break control.

When halting, fall back to the **latest valid schedule or approved fallback route**, clearly logging who holds accountability. Never "save now and fix later" if doing so leaves Sev1s unrouted.

## 6. Updating Contact Channels Safely and Reliably

Contact channels matter as much as the schedule itself. Having the right name on the schedule still causes a no-ACK if the phone stays silent or the app signed out.

### 6.1. Comparing Contact Channels

| Channel | Strengths | Risks and what to test |
| --- | --- | --- |
| **Paging app push** | Fast ACK and rich alert context | Logged-out device, muted notifications, Do Not Disturb, offline |
| **Voice call** | Wakes responders when push misses | Wrong number, unknown-caller blocking, poor signal, roaming |
| **SMS** | Works on weak mobile data | Delivery lag, carrier filtering, no proof of reading/ACK |
| **Email** | Good for non-urgent details and records | Spam filters; unsuitable as sole Sev1 path unless guaranteed |
| **Chat / incident bridge** | Great for collaboration and context | Does not prove alert intake; shared failure domain with workspace |
| **Independent emergency channel** | Backup when primary paging or SSO fails | Directory must stay current, access-controlled, drilled, and human-verified |

**Delivery success ≠ human acknowledgment.** A provider reporting "sent" or "delivered" does not guarantee the responder heard it and took ownership. Require testing or identity-bound ACK per organizational rules.

### 6.2. Steps When Changing Phones or Contact Numbers

1. **Authenticate profile owner** via valid auth; update the right individual's profile.
2. **Register new channel** via official flow: app, voice number, SMS, or managed device.
3. **Verify new channel:** place test call/push/SMS or platform verification prompt; test ACK if sandbox available.
4. **Check priority order and fallback:** e.g., push first, voice fallback if unACKed, matching active policy.
5. **Test under real conditions:** notification permissions, silent/DND overrides, cellular/Wi-Fi, MFA, and battery settings per device policy.
6. **Remove old channel only after new channel passes** and old channel deactivation is safe. If old device was lost/stolen, revoke sessions and access **immediately per security policy** without waiting for new tests.
7. **Confirm and audit log** change: actor, timestamp, test outcome, remaining caveats, and follow-up owner.
8. **If currently on shift and unable to finish:** call backup for interim takeover, log schedule/override, and only resume once verified.

Never ask someone to post personal phone numbers, OTPs, or MFA tokens in public chat to "help set it up." Identity data and auth methods belong strictly in access-controlled official tools.

### 6.3. Data to Manage vs. Data Never to Copy Widely

| Store inside approved systems | Never put in broad runbooks / tickets |
| --- | --- |
| Stable responder ID, role, active schedule | Personal passwords, recovery codes, MFA tokens |
| Verified delivery channels and status | Broadly shared lists of personal phone numbers |
| Fallback channels, readiness state, support paths | Home addresses, family info, private data unneeded for response |
| Edit permissions, change history | Paging platform API keys |
| Next verification date, test results, owners | Logs containing customer PII or production secrets |

Manage contact details by **minimal collection, purpose limitation, role-based access, policy retention, and deletion/cleanup upon offboarding**. Operations teams need to know **how to reach the right role**, without exposing raw personal data unnecessarily.

## 7. Shift Swaps and Temporary Overrides

### 7.1. Swaps Must Check Both Sides

Suppose An and Binh swap two full-week shifts:

- Shift A: An primary, Chi backup.
- Shift B: Binh primary, Dung backup.
- After swap: Binh takes Shift A, An takes Shift B; backups stay if valid.

Never flip just one name field. Inspect **both timeframes**, planned leave, rest gaps between shifts, load balance, skills, access, overlapping duties, and mutual confirmation. If either party cannot cover one of the two shifts, adjust or reject the swap.

### 7.2. Partial-Shift Overrides

Suppose An has an urgent commitment 18:00–22:00 on Dec 4, and Chi covers that window.

| Window (ICT, illustrative) | Correct primary | Backup to verify | What to confirm |
| --- | --- | --- | --- |
| Before **18:00** | An | Chi | Base schedule remains active |
| **18:00–22:00** | Chi | An eligible backup **other than Chi** | Override does not eliminate backup |
| After **22:00** | An, if still available | Chi | Override expired, stops routing to Chi |
| Incident open at **21:59** | Whoever ACKed and IC assigned | Per coordination | Do not swap incident responder merely because override ended |

Distinguish **interim primary replacement** from **backup used on no-ACK**. If Chi steps up from backup to primary, assign a distinct backup or approved mechanism so redundancy remains intact.

### 7.3. Override vs. Rotation Edit

- **Override:** covers a short window or exception; explicit expiration, leaves base rotation untouched.
- **Swap:** exchanges accountability between specific blocks; requires mutual confirmation.
- **Rotation edit:** alters long-term cadence, roster, or cycle; assess multi-week impact and notify entire team.
- **Service ownership change:** beyond schedule updates, also update catalog, routing, runbooks, permissions, and operational links.

Maintain a **single source of truth** for schedules. Never keep a manual spreadsheet alongside an independent unsynced paging schedule—the two can return conflicting responders right during a Sev1.

## 8. Emergency Schedule Changes When an On-Call Responder Is Unavailable

Emergencies include sudden illness, lost phone, network outage, locked MFA, concurrent incidents, or exhaustion after prolonged outages.

### 8.1. Safe Emergency Workflow

1. **Detect unavailability:** responder notifies early if possible; if an alert goes unACKed, auto-escalation continues per policy.
2. **Maintain response accountability:** backup or final tier is paged and **confirms intake**; for open incidents, IC reassigns active roles.
3. **Assign an eligible replacement:** possesses access, skills, tools, and leaves no backup gap.
4. **Apply emergency override with start/end timestamps**, noting operational justification, policy approver, and executor.
5. **Verify immediately:** resolver picks right primary/backup, replacement receives notifications and can ACK.
6. **Notify relevant teams and update handover:** new alerts, open incidents, high-risk actions, next milestones.
7. **Post-stabilization review:** formalize records, fix device/access issues, adjust rest schedule if needed, run blameless learning review.

Never force someone reporting a medical or safety unavailability to keep holding the pager "until we find someone." Teams need staffing depth and workload governance to absorb emergencies.

### 8.2. When Neither Primary Nor Backup Is Available

When both scheduled responders are unavailable, a critical alert remains **unowned** until a valid responder confirms. Emailing a manager does not resolve it. Trigger the **staffed incident intake/emergency response route**, continue escalating, and announce interim accountability per policy.

If a team lacks enough qualified responders to sustain 24×7 coverage, report it as a **systemic operational risk** to the service owner/operations leadership to align commitments with resources—never mask gaps with unavailable names on a schedule.

## 9. Staffing, Access, and Service Ownership Changes

### 9.1. Onboarding Someone New Into the Rotation

Before approving independent on-call duty:

- Understands service architecture, dependencies, SLIs/SLOs, and severity policy.
- Holds read access to monitoring/logs/traces, runbooks, service catalog, and incident tools.
- Knows action boundaries, approval workflows, rollback steps, and SME paths.
- Completed shadow/paired shifts or drills per team program.
- Verified contact methods, pager, MFA, device, and fallback channels.
- Passed a scope-appropriate **page → ACK → triage → escalation → handover** drill.
- Has backup and mentor support on first shift if required by policy.

Never hand out broad production admin rights as a shortcut around structured training; permissions must match defined tasks under control.

### 9.2. Offboarding and Team Transfers

When an on-call member leaves the team or role:

1. Identify current and future scheduled shifts bearing their name.
2. Assign eligible replacements, backups, and active schedules; verify zero gaps remain.
3. Hand over open incidents/tickets/work with receiver confirmation.
4. Remove from routing/schedules and operational contact directories.
5. Revoke access per Identity/Security procedures; handle devices/auth channels per policy.
6. Run route tests and check emergency directories no longer point to departed staff.
7. Apply retention, protection, and cleanup policies for personal contact data.

**Never let paging integrations rely on an individual's departing account** or unowned personal API tokens; integrations must use approved service identities.

### 9.3. Changing Ownership of an Entire Service

Swapping responders inside a team differs from transferring **team accountability**. Moving Payment API from old team to new team requires checking:

| Component | Requirement |
| --- | --- |
| Service catalog | New owner, dependency contacts, environment scope updated |
| Alert routing | Rules select new team; no hardcoded legacy team names left |
| Schedules / escalation | New team's primary, backup, final tier staffed and tested |
| Runbooks / monitoring | Dashboards, alert IDs, state, and safe actions accessible |
| Production access | Grant/revoke role-based permissions at effective timestamp |
| Open incidents / tickets | Explicit handover of who continues, IC, comms |
| Contacts / call tree | Validated emergency channels and contacts |
| Cutover / rollback | Timestamped with time zone, success criteria, staffed fallback |

Never flip the catalog and "hope the new team's schedule picks it up." An **ownership migration** requires a cutover plan and end-to-end tests.

## 10. Effective State and Cross-System Synchronization

Real environments often span **HR/calendars**, **scheduling tools**, **paging providers**, **alert routers**, **service catalogs**, and **incident platforms**. Changes can propagate slowly or hit caches.

### 10.1. Source of Truth and Sync Flow

~~~mermaid
flowchart LR
    R["Change request + approval"] --> S["Official schedule source"]
    S --> P["Paging schedule / override resolver"]
    C["Service catalog / routing policy"] --> P
    I["Verified contact profile"] --> P
    P --> A["New alert: resolve responder at effective boundary"]
    P --> T["Test route + ACK"]
    A --> L["Audit / incident response"]
    T --> L
~~~

**Sync only succeeds when observed behavior matches.** An API returning HTTP 200 for an update does not guarantee router caches refreshed or the provider accepted the new contact profile.

### 10.2. Timestamps Easily Confused

- **Request time:** when the swap request was submitted.
- **Approval time:** when the authorized approver signed off.
- **Configuration updated time:** when tooling saved the schedule/override.
- **Effective time:** when the incoming responder actually assumes calendar duty.
- **Notification event time:** whether the alert fired/sent before or after the effective boundary.
- **ACK time:** when the resolved person actually accepted accountability.

If an alert fires at 08:59 yet the provider retries delivery at 09:01 across a 09:00 shift change, do not assume it is a brand-new alert for the next shift. Inspect IDs, initial page timestamp, and incident state to separate retries from new events. **New-alert intake** and **active incident responders** follow separate rules.

### 10.3. When Updates Save Yet Paging Remains Out of Sync

- Never announce "swap complete" purely from looking at a calendar UI.
- Inspect the schedule resolver/preview **before, during, and after** the override window.
- Confirm end-to-end route from policy to schedule; run controlled test notifications when feasible.
- If integration fails, **keep a verified active route with a real owner** and document interim fallback/owner.
- If rollback is needed, restore a verified valid config and recheck live state; never roll back onto someone who left or lacks access.
- Open a ticket for sync lag, checking integration/credentials/caching within authorized scope.

Avoid manually patching multiple disconnected UIs to "hotfix" state without tracking, as subsequent syncs can silently overwrite and invert changes.

## 11. Templates for Schedule and Contact Changes

### 11.1. Change Request Record (Hypothetical Data)

~~~yaml
# PSEUDO-DATA: illustrative change record, not live runnable config.
change_id: "ONCALL-CHG-2026-042"
change_type: temporary_primary_override
service_id: payment-api
environment: prod
team: core-payment

window:
  start: "2026-12-04T18:00:00+07:00"
  end: "2026-12-04T22:00:00+07:00"
  time_zone: Asia/Ho_Chi_Minh

before:
  primary: engineer-an
  backup: engineer-chi

after:
  primary: engineer-chi
  backup: engineer-binh

request:
  requested_by: engineer-an
  replacement_accepted_by: [engineer-chi, engineer-binh]
  approval_role: core-payment-oncall-lead
  approved: true
  reason_category: planned_unavailability

validation:
  coverage_no_gaps: true
  primary_backup_distinct: true
  responders_capable_and_authorized: true
  schedule_resolution_checked: true
  test_notification_ack_checked: true
  after_override_reverts_as_expected: true

communication:
  handover_required: true
  active_incident_owner_changed: false
  notify: [core-payment-oncall, incident-intake]

audit:
  keep_previous_and_new_assignment: true
  keep_timestamp_and_approver: true
  retain_test_evidence_in_approved_system: true
~~~

Identifiers `engineer-an`, `engineer-chi`, and `engineer-binh` are **hypothetical**. Change records do not need personal phone numbers; paging tooling resolves contact methods securely from access-controlled profiles.

### 11.2. Markdown Request Template

~~~markdown
# ON-CALL CHANGE REQUEST — <change ID>

- Service / environment / team:
- Type: override / swap / rotation / contact / owner migration / emergency
- Primary/backup scope and related escalation paths:
- Effective window: <YYYY-MM-DD HH:mm UTC offset> → <YYYY-MM-DD HH:mm UTC offset>
- Before / after responders (by official identity):
- Operational reason; urgency level:
- Replacement confirmation status:
- Coverage checks: primary, backup, overlaps, skills, permissions:
- Open incidents / risks / work needing handover:
- Approver and approval timestamp:
- Link to change in official system:
- Schedule resolution check results before/during/after:
- Test notification/ACK result or reason skipped:
- Fallback contact path and owner if test fails:
- Receiver confirmation and timestamp:
- Rollback / expiration plan:
- Post-change verification and closure status:
~~~

### 11.3. Sample Shift Coverage Acceptance

> **Confirming ONCALL-CHG-2026-042 – Production Payment API.** Taking primary from **18:00 to 22:00 ICT on 2026-12-04**; verified paging device, dashboard access, runbooks, and active schedule. Backup during this window is Binh, confirmed. I take new alerts during this window; open incidents remain per IC assignment unless separately handed over. If unable to receive pages, I will trigger backup immediately per policy.

Confirmation messages should carry only **accountability details**, never requiring public exposure of personal phone numbers.

## 12. Case Study: Shift Change During an Active Sev1

**Hypothetical context:** Core Payment operates Payment API 24×7. Outgoing shift ends **09:00 ICT**, primary **An**, backup **Chi**. Incoming shift has primary **Binh**, backup **Dung**. A Sev1 is active for falling payment success; **Ha is IC** and **An is technical lead**. Schedule owner receives notice An must leave right at 09:00.

### 12.1. Timeline

| Time (ICT) | Event | Decision / verification |
| --- | --- | --- |
| **08:40** | An reports inability to continue past 09:00 | Verify Binh/Dung availability, permissions, and active channels |
| **08:45** | Schedule owner checks upcoming schedule and approves proper assignees | Prevent primary/backup collision; inspect open-incident participants |
| **08:50** | Test resolver at 08:59/09:00/09:01 and contact profiles | Ensure new alerts route accurately |
| **08:53** | IC Ha asks An to hand over technical state | Cover SLIs, actions, feature flags, data risks, hypotheses |
| **08:57** | Binh confirms receiving technical context; Dung confirms backup | Eligible for new alerts, continue incident per role split |
| **09:00** | New shift takes effect, Binh receives new alerts | Pager routing hits right person, change evidenced |
| **09:02** | Ha announces technical lead moves from An to Binh after Binh ACKs task | **Separate incident role transfer**; not implied solely by schedule |
| **09:08** | Error rate drops after workaround, yet transaction backlog persists | Do not close incident before data verification |
| **09:15** | Binh and SMEs update progress and reconciliation plan | IC keeps update cadence, backlog owner clear |

If a new Sev1 fires at **09:01**, it routes to Binh per active schedule; if it is a retry of an 08:58 alert, handling depends on existing ACK/incident state. Never blindly reroute notifications between An and Binh without checking IDs and active ownership.

### 12.2. Branch A: Binh Lacks Sufficient Production Permissions

Schedule change cannot count as successful. Assign an authorized responder or approved supervised pairing, explicitly recording who holds technical lead, who receives pages, who holds execution rights, and the approval path. Binh must never borrow An's account to run a rollback.

### 12.3. Branch B: Chi Is Already Primary on Another Shift

Schedule owner inspects workload and **incoming shift backup**. Never double-book one person across two critical roles if responsiveness cannot be sustained. Adjust backup or trigger fallback path; retest resolver before marking the change complete.

### 12.4. Branch C: Binh Loses Phone at 08:58

Binh reports inability to receive pages; revoke at-risk device sessions per security policy. Team mobilizes an eligible replacement or independent channel, logs emergency override, and confirms a real person holds accountability. Never simply tell them "try another phone" without verifying.

### 12.5. Branch D: Schedule Looks Right Yet Pages Still Go to An

Inspect routing policy, schedule references, overrides, cache/sync, notification retries, and alert creation time. Use a verified interim route, log the discrepancy, fix root cause, and retest end-to-end. **Never wipe An from every schedule** while An may still hold technical lead on an older incident.

Scenarios and timestamps are **illustrative data**, not descriptions of a live system.

## 13. Testing Schedule and Contact Changes End-to-End

### 13.1. Simulate First, Then Run Controlled Live Tests

**Logic testing:** feed mock schedules and timestamps to verify primary/backup resolution, routes, overrides, and expirations. Sends zero real pages.

**End-to-end testing:** use test notifications or marked test flows with participant consent. Trace from alert/router through schedule, contact method, delivery channel, and **valid ACK**. Test fallbacks without waking uninvolved people or adding production load.

### 13.2. Test Matrix

| ID | Scenario | Pass criteria |
| --- | --- | --- |
| **C01** | Override swaps primary for fixed window | Before/during/after boundaries resolve right primary and backup |
| **C02** | Override expires | Reverts cleanly to valid base rotation without lingering |
| **C03** | Swap two shifts between two engineers | Both shifts updated, zero conflicts or duplicate person |
| **C04** | Primary and backup accidentally same person | Validation blocks or forces alternative |
| **C05** | Replacement lacks production permissions | Blocked from independent duty; qualified arrangement made |
| **C06** | Replacement has not confirmed swap | Request stays incomplete, current owner retains coverage |
| **C07** | Phone number and push device change | New channel verified; old contact safely retired |
| **C08** | Phone lost while on shift | Emergency coverage activated, old session/device handled per security |
| **C09** | On-call sick suddenly, backup takes interim | Real ACK and bounded override with expiry logged |
| **C10** | Alert fires right on shift transition | Deterministic rule assigns new alert vs. existing incident |
| **C11** | Schedule updated yet router caches old schedule | Discrepancy caught, fallback used, synced and retested |
| **C12** | Paging provider fails delivery | Independent fallback reaches real person, not just "sent" |
| **C13** | Shift spans two time zones with DST | Zero accidental gap or repeat hour; timestamps resolve cleanly |
| **C14** | Person leaves team yet remains in final tier | Schedule/contact/access updated and tested unroutable |
| **C15** | Service ownership migrates to new team | Catalog, policy, schedules, rights, runbooks, handover all align |
| **C16** | Two Sev1s active at shift change | IC and technical responders confirmed separately; zero lost owners |
| **C17** | Contact profile updated yet untested | Change remains unverified; monitoring/fallback active |
| **C18** | Old notification retries past shift change | Old retry not mistaken for new alert; timeline preserved |
| **C19** | Emergency directory loses access | Authorized roles can still use backup path without leaking data |
| **C20** | Rolling back a bad schedule edit | Restores coverage to actually available responders; retested |

### 13.3. Retaining Audit Evidence

A complete change record preserves:

- Change ID, service/team/environment, timestamps with time zone, change type, and scope.
- Before/after assignees, primary/backup/final tier, and acceptance/approval status.
- Evidence of coverage/skill/permission checks.
- Config/override ID in official system and version reference.
- Resolver output **before, during, and after** effective window.
- Test notification/ACK results if run; tester, timestamps, pass/fail details.
- Links to handovers and open-incident ownership if applicable.
- Post-change monitoring, fallback/rollback plan, and closure actor.

Keep raw contact info strictly inside properly permissioned systems. Test reports can record **channel ID, delivered/ACK state, and timestamps** without exposing phone numbers.

## 14. Monitoring Schedule and Contact Health

Do not wait for an outage to discover broken on-call channels. Proactively detect:

- **Coverage gaps:** committed windows missing valid primary/backup.
- **Unqualified coverage:** newcomer unverified or access permissions expired.
- **Unverified contacts:** missing required methods, failing tests, or logged-out apps.
- **Unapproved changes:** overrides created without receiver confirmation or expiration.
- **Catalog/routing/schedule drift:** referenced team or schedule no longer exists.
- **Sync lag:** saved updates not yet reflected in live resolver.
- **Rising no-ACK escalation rate:** signals bad contacts, responder overload, broken devices, or noisy alerts.
- **Repeated emergency overrides:** indicates staffing, shift workload, and backup issues.
- **Stale directories:** departed staff still listed or channels overdue for verification.

### 14.1. Reference Metrics

| Metric | Measurement | Action when degrading |
| --- | --- | --- |
| **Coverage health** | Supported minutes with valid primary/backup / total committed minutes | Fix rotation/overrides, arrange backup |
| **Schedule-change verification rate** | Changes requiring test with pass evidence / total in-scope changes | Enforce verification gate before closing changes |
| **Contact verification freshness** | Responders with verified channels within policy window / total responders | Run controlled tests, update stale profiles/devices |
| **First-correct-recipient rate** | Pages hitting right active person on first attempt / evaluated pages | Inspect routing, schedules, cache, time zones |
| **Wrong-recipient pages** | Pages hitting someone not accountable at fire time | Audit overrides, swaps, retries, ownership |
| **Change propagation latency** | Time from approved save until live resolver reflects change | Inspect integrations and caching |
| **No-ACK escalation rate** | Share of pages escalating to backup/final tier | Review workload, contacts, reachability |
| **Emergency replacement rate** | Share of urgent last-minute shift replacements per period | Review staffing, rest, schedules, tooling |
| **Handover acknowledgment** | Transitions with confirmed receiver within SLA | Enforce handover requirements and alerts |
| **Aging overrides** | Expired, unowned, or unreviewed overrides | Clean up stale configs and restore base policy |

Examples:

~~~text
Coverage health (%) =
    Total minutes with valid primary and backup in committed hours
    -------------------------------------------------------------- × 100
                   Total committed support minutes

Schedule-change verification rate (%) =
    In-scope changes with passing test evidence
    ------------------------------------------- × 100
      Total changes requiring testing per policy
~~~

**Define denominators transparently:** never skip holidays, nights, or emergency changes simply because they are harder to check. Equally, never evaluate individuals by swap frequency; rest needs, illness, load, and tooling quality are systemic factors.

### 14.2. Blameless Postmortems When Schedule/Contact Gaps Slow Response

After a mispaged or unACKed incident, ask:

- Which person did routing, catalog, and schedule resolve at the exact event timestamp?
- Were effective boundaries, UTC offsets, and overrides unambiguous and accurate?
- Had the replacement confirmed permissions and working devices?
- Did checks cover shift boundaries and post-save cache sync?
- When the provider reported sent, did the responder actually receive it?
- Did backup/final tier fire, ACK, and hand over cleanly?
- Were contact updates verified alongside fallback paths?
- Did pager overload or understaffing prevent sustained monitoring?
- Which automated check or alert on the on-call system itself could have caught this sooner?

Outputs must be **action items with owners, deadlines, and verification criteria**—e.g., fix policies, add validators, alert on coverage gaps, improve contact verification, or drill emergency replacements. Never blame someone for losing a phone or sudden illness.

## 15. Comprehensive Practice Exercise

### 15.1. Context

Core Payment runs a fixed schedule for production Payment API: **An primary and Chi backup** for Friday 18:00–22:00; **Binh primary and Dung backup** from 22:00 onward. An reports unavailability from 19:00 to 22:00. Chi agrees to take primary during that window, yet cannot simultaneously serve as backup. Additionally:

- A Sev2 incident is open; current IC is Ha, technical responder is An.
- Chi recently changed devices and has not tested paging app push notifications yet.
- Binh is scheduled primary on another critical service from 20:00 to 21:00.
- Dung has full permissions and can cover backup if confirmed.
- Schedule and router systems may exhibit sync lag.

### 15.2. Questions

1. From **19:00–22:00**, how should primary and backup be arranged?
2. Who must confirm the shift change and who approves it?
3. What must be verified on Chi's contact profile before granting primary?
4. At which timestamps must the schedule resolver be tested?
5. Does the open Sev2 automatically transfer technical responder from An to Chi?
6. If the router still pages An at 19:05, what must happen to ensure active handling?
7. If Chi loses their phone at 20:30, what steps does emergency replacement require?
8. What details belong in the change record without exposing personal data?

### 15.3. Suggested Answers

**1.** Chi can serve as primary 19:00–22:00 **only once contacts work and permissions are verified**. Assign a backup **distinct from Chi**, such as Dung if confirmed available and free of conflicting overload. Binh has a 20:00–21:00 conflict, so avoid defaulting backup onto Binh without careful feasibility check.

**2.** An requests, Chi and incoming backup confirm, schedule owner or authorized role reviews/approves. If using emergency override, log exception type and post-incident review.

**3.** Test new device, MFA/SSO, push, SMS/voice per policy, fallback channel, and ACK via controlled test. If unverified, do not assign Chi independently; arrange an eligible substitute.

**4.** Test at minimum before **19:00**, during **19:00–22:00**, and after **22:00**; add 20:00/21:00 checks if backup changes around the conflict. Use timestamps with time zone and verify live router/pager state.

**5.** No. Reassigning active incident responders requires **IC Ha coordinating and incoming assignee confirming**. Changing who gets new pages does not automatically swap technical lead.

**6.** Inspect schedule/override source, policy reference, caches, and alert timestamp; use a verified interim path with an active responder, then fix and retest. Log routing defect without ignoring the page.

**7.** Chi reports unavailability, lost device is handled per Security, call backup/final tier, and apply emergency override to an eligible person. Verify live notification/ACK, hand over incident, and log before closing change.

**8.** Log change ID, role IDs, timestamps, confirmers/approvers, coverage checks, test status, and ticket links. Exclude personal phone numbers, OTPs, tokens, home addresses, and secrets from shared records.

### 15.4. Evaluation Criteria

Passing answers demonstrate:

- Zero **primary or backup gaps** during committed hours.
- Incoming responder has **access, skills, tested contact paths, and confirmed accountability**.
- Correct schedule source, effective windows, and boundary verification.
- Separation between **changing page recipients** and **handing over open incidents**.
- Readiness for provider/device failures and sync lag.
- Audit trail, safe rollback to valid config, and personal data protection.
- Zero unauthorized production actions and zero closing incidents merely due to shift rollover.

## 16. Pre-Closure Checklist for Schedule/Contact Changes

### Request and Review

- [ ] Has change ID, change type, service/team, roles, start/end timestamps with time zone.
- [ ] Replacement and backup confirmed; approved per policy.
- [ ] Impact on alert routing, escalation, and open incidents reviewed.
- [ ] Checked overlaps, rest intervals, holidays, and responder workload.
- [ ] Zero coverage gaps and zero unqualified/unauthorized assignments.

### Schedules and Contacts

- [ ] Updated **official schedule source**, not merely chat messages.
- [ ] Primary/backup verified before, during, and after override window.
- [ ] Incoming responder's contact profile verified required channels.
- [ ] Fallback channel works; never relying solely on an untested device/provider.
- [ ] No personal phone numbers, OTPs, or tokens stored in unauthorized locations.
- [ ] Verified router/pager sync and controlled test notification/ACK where in scope.
- [ ] If checks failed, rolled back/fell back to an available responder with clear ownership.

### Handover and Post-Change

- [ ] Incoming responder holds system snapshot, risks, open work, and escalation paths.
- [ ] Open incidents have explicit IC/technical responder/comms owner, separately handed over if needed.
- [ ] New alerts post-cutover route to the right scheduled person.
- [ ] Audit trail captures who edited, who approved, when, what was tested, and outcomes.
- [ ] Temporary overrides carry expirations and post-expiry checks.
- [ ] Discovered defects have tickets and fix owners.
- [ ] Post-incident/drill, updated runbooks and applied blameless postmortem learnings.

## Summary

Managing schedule and contact changes ensures **zero gap between alerting systems and capable human intake**. Schedules must reflect the **right primary/backup at every effective timestamp**; contact profiles must maintain channels that **genuinely deliver and accept ACKs**; both require appropriate skills, permissions, backup, and escalation paths.

A reliable workflow follows **clear request → coverage and readiness checks → confirmation/approval → official source update → boundary tests → confirmed handover → audit and monitoring**. During urgent changes, prioritize restoring confirmed human coverage first and audit afterward. Using lessons from mispages, no-ACKs, broken overrides, and failed contacts, teams harden routing, runbooks, schedules, access, and drills—sustaining Incident Command, mitigation, and safe recovery verification.
