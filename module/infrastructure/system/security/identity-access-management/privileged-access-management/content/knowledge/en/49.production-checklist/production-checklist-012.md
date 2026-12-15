# SOC Alerts Enabled

## 1. Meaning of the Criterion in the Production Checklist

A Privileged Access Management (PAM) system may manage privileged accounts, grant just-in-time (JIT) access, rotate credentials, and record admin sessions—yet still allow dangerous activity to persist unnoticed if nobody receives and acts on signals. The **"SOC alerts enabled"** criterion confirms that critical signals have been converted into actionable alerts for the Security Operations Center (SOC).

This criterion spans both technical setup and operational accountability. Enabling a rule in a monitoring tool is insufficient to mark complete. You must prove activity is observed, data arrives, rules evaluate accurately, alerts reach the right shift, and responders can inspect evidence to decide next steps.

Within PAM scope, SOC alerts must help answer practical questions:

- Who is using special privileges, under which identity, and on which asset?
- Is the action within approved scope, timing, and purpose?
- Are there signs of abuse of admin accounts, service credentials, PAM admin rights, or non-PAM access paths?
- When suspicious activity occurs, who receives it and what actions can they take?
- If the monitoring pipeline breaks, does the organization know it lost visibility?

This lesson aims to build an evidence-backed acceptance gate for this criterion. Durations, priorities, and rule names here are design examples; operations teams must finalize them based on system criticality and staffing capacity.

## 2. Distinguishing Event, Log, Alert, and Incident

These concepts relate to each other without replacing one another.

| Concept | Role | Example in PAM | What Remains Unproven |
| --- | --- | --- | --- |
| Event | Something that happened at source | SSH session started, JIT lease granted, secret read | That data was shipped |
| Log | Record of an event or system state | Audit record of vault policy modification | That a detection rule and responder exist |
| Alert | Detection output needing review | Emergency account used on critical server | That an incident is confirmed |
| Incident | Case tracking response per incident workflow | Admin account compromised and accessed without authorization | That every alert of this type is an incident |

A successful admin login is normally an event to retain. It may generate an alert if paired with risk conditions, such as an unpermitted identity, out-of-scope asset, or session occurring past permission expiration.

Conversely, any use of a break-glass account typically alerts the SOC even when legitimate. The alert's value lies in someone verifying rationale, scope, usage duration, and post-use audit tasks—without waiting to prove malice first.

Do not equate alerting with blocking. PAM can deny a policy-violating request and simultaneously emit an alert. SOC also needs visibility into certain blocked attempts, especially repeated probes or highly sensitive targets.

## 3. Alert Pipeline Must Be Accepted End-to-End

A common pipeline looks like:

```mermaid
flowchart LR
    A["PAM and target systems"] --> B["Log collection and forwarding"]
    B --> C["Normalization and enrichment"]
    C --> D["Detection rules"]
    D --> E["SOC queue and notifications"]
    E --> F["Triage, investigation, response"]
    F --> G["Evidence and tuning"]
    B --> H["Telemetry health monitoring"]
    C --> H
    D --> H
    E --> H
    H --> I["Visibility loss alert"]
```

Using one exact architecture or product is not mandatory. An organization might use SIEM for collection/correlation, SOAR for orchestration, ticketing for case tracking, and paging for urgent alerts. What must be verified is that every link actually works.

A weak test sends a test ping into a chat channel and concludes "SOC receives alerts." That proves only part of the notification path. It does not prove PAM emits events, parsers preserve identities, rules see events, or investigation cases link the right sessions.

Full acceptance requires triggering an authorized test action at the source, tracing it across the entire chain, confirming on-duty receipt, and inspecting the evidence responders use to act.

## 4. Define Scope Before Writing Rules

### 4.1. Asset and Access-Path Scope

Scope must start from assets and privileges needing protection, not just logs currently easy to grab.

An example rollout scope includes:

- Vault storing production admin credentials.
- Admin accounts of the PAM platform itself.
- SSH and RDP sessions through the session broker.
- Short-lived cloud admin privileges.
- Service accounts and workloads permitted to fetch secrets.
- Break-glass accounts used when normal access paths fail.

Document how each group is observed. PAM logs may capture grant requests yet lack proof of every target-side action. Direct logins can bypass brokers, so detecting bypasses often requires host, identity system, cloud control plane, or network logs.

Absence of target logs does not mean non-PAM access doesn't exist. If a critical access path lacks visibility, record it as an acceptance scope gap.

### 4.2. Distinguish Three Signal Categories

**Privilege usage signals:** who requested access, who approved, who started sessions, where secrets were fetched or credentials used.

**Control modification signals:** who added PAM admins, edited policies, relaxed approvals, changed audit destinations, or tampered with session recording.

**Monitoring health signals:** logs stopped arriving, parser errors, disabled rules, queued backlogs, or broken notification channels.

Monitoring only the first group misses someone with high rights altering the control layer itself. Monitoring business events without pipeline health checks turns "no alerts" into a false assumption of "no problems."

## 5. Minimum Risk-Based PAM Alert Catalog

The table below is a starting point for coverage design. Not every environment has all these features or data sources; map every row to real scope.

| Scenario | Required Signals & Context | Initial Handling Direction |
| --- | --- | --- |
| Break-glass usage | Identity, emergency account, asset, timestamp, rationale or incident ID if any | Confirm user, emergency need, and scope; track post-use review |
| PAM admin permission changes | Group/role change audit, actor, and recipient | Check approval and separation of duties; assess potential takeover |
| Weakening or disabling controls | MFA policy, approval, session recording, or log-forwarding changes | Verify valid change; determine duration and unprotected assets |
| Access outside JIT scope | Target access event, identity, lease, asset, and validity window | Check lease and ingestion lag; verify whether action genuinely exceeded rights |
| Direct access bypassing managed paths | Target login logs plus session records or approved exceptions | Confirm path, network source, and exception bounds |
| Anomalous secret retrieval | Human or workload identity, secret reference, count, and asset set | Check job behavior; assess credential leak or scope creep |
| Prolonged credential rotation failures | Rotation results, account, last success, and criticality | Route to PAM/SRE; assess stale credential risk and app impact |
| Repeated access denials | Auth/authz outcome, identity, source, and target | Separate misconfigs, stale jobs, and privilege probing |
| Usage of offboarded or revoked accounts | Usage logs and identity lifecycle status | Verify revocation across all systems; check active sessions or credentials |
| Loss of audit or session recording | Health events, collector status, write errors, or missed heartbeats | Restore visibility; identify blind window and affected scope |

Every alert needs business rationale. Fetching many secrets may be an approved deployment task, while one read of a highly sensitive secret by the wrong identity may deserve higher scrutiny. Never use raw volume as the sole trigger when sensitivity and scopes vary.

For command analytics, avoid relying solely on a list of "dangerous command names." A command's meaning depends on arguments, effective permissions, target asset, and session intent. A command-like string might merely appear inside a doc opened in session, while an equivalent action runs via a different binary.

## 6. Normalize Data So SOC Can Investigate

### 6.1. Identity and Timing Fields

A useful record lets responders stitch phases of the same activity without feeding real credentials into monitoring tools.

```json
{
  "event_id": "evt-demo-4821",
  "event_time": "2026-06-15T02:10:00Z",
  "ingest_time": "2026-06-15T02:10:08Z",
  "event_type": "privileged_session_started",
  "actor_id": "user-demo-17",
  "privileged_account_id": "acct-demo-04",
  "asset_id": "asset-demo-prod-02",
  "environment": "production",
  "session_id": "session-demo-771",
  "request_id": "request-demo-340",
  "lease_id": "lease-demo-085",
  "source_ip": "192.0.2.25",
  "outcome": "success",
  "asset_criticality": "high"
}
```

This payload illustrates an internal schema, not an API or format of a specific product.

Identifiers serve distinct roles:

- `actor_id` identifies the human or workload making the request.
- `privileged_account_id` identifies the privileged account used at the target.
- `session_id` ties events to a managed session.
- `request_id` ties to request and approval records.
- `lease_id` ties to temporary permission scope.
- `asset_id` preserves consistency when hostnames or network addresses change.

Never infer human identity solely from a shared account. Preserve the link chain from the PAM login user, approved request, issued credential or grant, to the target session. If the chain breaks, alerts must display an indeterminate status rather than misattributing a person.

### 6.2. Event Time, Ingest Time, and Late-Arriving Data

`event_time` records when activity occurred at source; `ingest_time` records when the collector received it. Their difference highlights pipeline lag, though clock skew also affects it.

Correlation rules must specify which timestamp is used, how much lateness is tolerated, and how out-of-order events are handled. For instance, a session-start event can arrive before the lease-grant record. Immediately alerting "unapproved access" just because the lease record is in transit floods SOC with false alarms.

A design may hold a pending context-enrichment state for a bounded window. Once time expires with data still missing, convert it into an alert or data-quality finding per agreed policy. Never let pending states hang indefinitely.

### 6.3. Controlled Enrichment

SOC needs asset criticality, owner, identity type, grant window, and linked change IDs. This typically comes from inventories, identity systems, or change management.

"Ticket present" does not prove an action was authorized. Check that the ticket matches the right person, asset, action, timeframe, and approval status. An existing yet expired ticket ID is not a reason to suppress alerts.

If enrichment fails or data goes stale, flag confidence clearly. Never turn missing values into `approved=true` or arbitrarily attach a lease to a session.

## 7. Design Rules as Operable Units

A production-ready rule needs more than a query expression. Rule documentation should lock down:

| Component | Details to Lock Down |
| --- | --- |
| Identity | Stable rule ID, version, and readable name |
| Objective | Risk the rule aims to detect |
| Data sources | Required sources, mandatory fields, and quality checks |
| Logic | Conditions, time windows, correlations, and missing-data handling |
| Scope | Assets, environments, identity types, and access paths |
| Priority | Impact, urgency, and rationale |
| Routing | Receiving team, shift schedules, primary/backup channels, escalation |
| Investigation | Runbook, related queries, and evidence links |
| Testing | Positive, negative, boundary, delayed, and failure cases |
| Lifecycle | Owner, review date, change history, and retirement criteria |

### 7.1. Logic Example for Detecting Out-of-Lease Access

The pseudocode below expresses business logic; it cannot be pasted directly into a SIEM.

```text
when a successful privileged action is observed on an in-scope asset:
    resolve the actor, target account and event timestamp

    if required identity or timestamp data is missing:
        create a data-quality finding
        route the unverified activity for risk-based review
        stop this authorization comparison

    obtain relevant lease and approved-exception records
    wait only within the documented late-arrival allowance

    if authorization data is unavailable:
        create an authorization-context-unavailable alert
        do not label the action as confirmed unauthorized
        stop this authorization comparison

    valid_lease =
        same actor
        and correct target account or permitted role
        and asset is within the approved scope
        and action is within the permitted capability
        and lease start <= event time < lease expiry
        and lease was not revoked before the action

    valid_exception =
        approved for this actor, asset, action and event time
        and not expired or revoked

    if not valid_lease and not valid_exception:
        emit an alert with the original event and comparison evidence
```

A session started inside a lease window does not mean all subsequent actions stay authorized. Know how the product enforces expiration, whether sessions close, whether retrieved credentials keep working, and whether targets observe subsequent commands.

When data sources supply only session-start events, the rule can conclude only within that event's scope. Never name or describe a rule as catching all post-expiry commands without corresponding data and enforcement.

### 7.2. Priority and Response Capacity

Severity expresses impact rating per organizational convention; priority governs triage order and operational handling. One scale may serve both, provided mapping is explicit.

Break-glass use on a critical asset may require immediate paging even without malicious signs. A rotation failure on a low-sensitivity account might queue for business hours, while the same failure on a critical recovery account needs higher priority.

Without 24/7 SOC staffing, do not design SLAs as if responders are always seated. State covered hours, on-call rotations, and off-hours paging mechanics. Uncovered hours form part of the go-live decision.

### 7.3. Grouping, Deduplication, and Exceptions

Collector retries or outage replays can deliver identical events repeatedly. Distinguish event-ID deduplication from grouping multiple events into one investigation case.

Grouping keys may combine rule ID, identity, and asset within a suitable window. Never collapse every account across an entire environment into one all-day alert where new incidents get buried. When a newer signal is more severe, grouped alerts must escalate priority or re-notify per design.

Exceptions need owners, rationales, scopes, and expiration dates. A change window may tune notification behavior for known work, yet should never mute all alerts on disabling audits or changing PAM admin rights.

Active exceptions do not mean deleting logs. Raw data, exception rationale, and evaluation outcomes must survive for post-audit.

## 8. Alert Payloads: Actionable Yet Minimizing Data Exposure

A good alert provides a readable summary alongside structured evidence.

```yaml
alert_id: alert-demo-104
rule_id: PAM-UNSCOPED-ACCESS
rule_version: "1.0"
title: Privileged access outside granted scope
priority: high
first_event_time: "2026-06-15T02:10:00Z"
detected_at: "2026-06-15T02:10:25Z"
actor_id: user-demo-17
asset_id: asset-demo-prod-02
session_id: session-demo-771
authorization_check: no_matching_authorization_after_wait
evidence_event_ids:
  - evt-demo-4821
assigned_queue: soc-production
runbook_id: RB-PAM-ACCESS-01
test_marker: false
```

This is an example alert payload, not proof of a confirmed incident.

Messages sent to chat or paging tools need only minimal details so responders grasp urgency and open the case safely. Sensitive details belong behind authenticated, authorized links—never public URLs or links embedding long-lived tokens.

Keep passwords, private keys, access tokens, secret contents, and full session transcripts out of notification payloads. Command lines can also hold sensitive data, requiring filtering policies and proper view controls. Filtering must not erase investigation trails; retain raw evidence in restricted stores and put only references in alerts.

SOC may need rights to view audits and session recordings without automatically needing rights to read all secrets or edit PAM policies. Design investigation rights per least privilege and audit evidence access itself.

## 9. Runbooks and Response Accountability

### 9.1. Steps Responders Must Execute

A runbook for an out-of-scope access alert may include:

1. Verify whether the alert stems from a registered test; still record test outcomes.
2. Check data sources, event timestamps, and identity-mapping quality.
3. Reconcile requests, approvals, leases, and exceptions at the action timestamp.
4. Identify assets, effective permissions, linked sessions, and before/after actions.
5. Contact owners or actors via verified channels rather than trusting an unverified chat reply.
6. Assess blast radius and decide whether to open or escalate an incident.
7. Execute authorized containment actions or escalate to authorized leads.
8. Save evidence, decisions, timestamps, and remediation tasks.

Runbooks must address missing data. If approval records are unreadable, responders need escalation steps rather than closing the alert as a false positive.

### 9.2. Who May Respond?

| Role | Primary Responsibility | Pre-Agreed Permissions |
|---|---|---|
| On-duty SOC | Intake, initial triage, preserve evidence links | View audits, create incidents, trigger escalations |
| Detection owner | Maintain rules, fix logic and data-quality issues | Edit rules via controlled change workflow |
| PAM owner | Inspect leases, sessions, vaults, and policies | Revoke or adjust within operational bounds |
| System/app owner | Assess asset and service impact | Coordinate isolation, recovery, or credential rotation |
| Incident lead | Coordinate major incidents | Authorize response per delegated authority |

Not every alert warrants auto-killing sessions or disabling accounts. Such actions can disrupt incident response, production jobs, or recovery. Enable automated responses only after locking scope, conditions, impact, approvals if needed, and rollback plans.

Revoking a lease does not always invalidate already-extracted credentials. Killing a broker session does not always close direct connections. Runbooks must verify actual target-side state and consider credential rotation or token revocation.

## 10. Pre-Go-Live Acceptance Testing

### 10.1. Prepare a Controlled Test Run

Before testing, define authorized accounts and assets, owners, test windows, actions, blast limits, and stop criteria. Never run destructive actions or use unnecessary production secrets just to fire rules.

Tag tests clearly enough to correlate evidence without letting tagged events silently drop. SOC must know it is a test during triage, while the alert pipeline still runs through the exact steps under acceptance.

Lock milestones to record upfront:

- Timestamp of action at source.
- Timestamp collector and monitoring received data.
- Timestamp rule emitted alert.
- Timestamp notification sent or delivery confirmed if supported.
- Timestamp responder acknowledged and began triage.
- Timestamp test handling finished.

An HTTP 200 webhook response proves only that an intermediary received a payload. Never substitute it for proof that an accountable responder saw and acknowledged the alert.

### 10.2. Reference Test Matrix

| Test Case | Action or Condition | Observable Outcome |
|---|---|---|
| Positive | Use break-glass account within test scope | Alert lands in right queue, right priority; responder verifies per runbook |
| Negative | Valid session, right user, right asset, right lease | No out-of-scope violation alert fires; audit stays complete |
| Boundary | Events before, at, and after lease expiration | Matches defined time rules; no timezone skew |
| Late arrival | Lease record arrives after access event | Handled within allowance; neither hangs indefinitely nor makes false certainty |
| Missing context | Approval or enrichment source unavailable | Displays missing-context status and routes properly |
| Duplicate | Resend identical event due to retry | No useless duplicate cases; receipt trail retained per design |
| Repeated activity | Multiple distinct events for one identity | Groups properly; new or escalating risk still surfaced |
| Pipeline failure | Interrupt one source or collector in test env | Health alert fires; visibility-loss window identified |
| Delivery failure | Primary notification channel fails in approved test | Failure detected, bounded retry or backup channel triggers; no silent loss |
| Outside hours | Trigger test per agreed on-call schedule | Right on-call person receives and acknowledges |
| Evidence access | Responder opens linked audit or session | Accesses right evidence under granted permissions, no secret leaks |
| Recovery | Data stream restored and replayed | No lost events, no duplicate alert storms; old vs. new activity distinguished |

Testing rules with simulated events verifies logic yet cannot replace source-level testing. Replaying data directly into SIEM can still miss PAM export failures.

Likewise, passing on one server class does not prove coverage across all assets. Sample across distinct connectors, network zones, identity types, access paths, and criticality tiers.

### 10.3. Evaluate Latency Stage by Stage

Measure using:

```text
Ingest latency = ingest_time - event_time
Detection latency = alert_created_at - event_time
Notification latency = notification_sent_at - alert_created_at
Human acknowledgment time = acknowledged_at - notification_sent_at
Time to action = first_response_action_at - event_time
```

Interpret these numbers only when systems run controlled clocks and timestamp semantics are clear. Investigate negative numbers or wild swings before aggregating metrics.

For example, an organization might target creating urgent alerts within two minutes and on-call acknowledgment within five more minutes. These are illustrative targets, not mandatory standards. For high-risk actions, total time to response matters most; a fast rule with nobody acknowledging fails operational need.

Never let one best-case run represent operational readiness. Observe under high load, shift handovers, delayed data, and primary-channel outages within acceptance scope.

## 11. Monitoring the Monitoring Pipeline Itself

A common pitfall is a dashboard showing zero alerts while collectors actually stopped shipping logs. Visibility health signals must therefore be tracked separately from business alert counts.

Checks should cover:

- Latest event or heartbeat timestamp per in-scope source.
- Collection lag, dropped events, and parser errors.
- Anomalous volume shifts relative to source behavioral baselines.
- Queued backlogs, retries, and storage limits.
- Disabled rules, config edits, execution errors, or skipped evaluations.
- Notification delivery outcomes, connector auth errors, and invalid recipients.
- Evidence readability after permission or retention changes.

For quiet systems, zero business events over an hour may be normal. Heartbeats or active health probes are more reliable than forcing a universal "at least one log per minute" threshold.

Monitoring failure alerts must not depend wholly on the component being monitored. If SIEM goes down, a rule running strictly inside SIEM cannot report that outage. Define external checks and supplemental alerting commensurate with service criticality.

Upon detecting log loss, work does not end at reconnecting pipelines. Pinpoint the blind window, affected assets, replayable data, and privileged actions requiring post-audit. If evidence cannot be recovered, document that limit in records.

## 12. Reducing Noise Without Losing Necessary Signal

Noisy rules waste triage time; rules silenced by overly broad exceptions lose detection capability. Both require governance with clear data and rationale.

When an alert is deemed noisy, classify the cause:

| Cause | Tuning Direction |
|---|---|
| Wrong parser or identity mapping | Fix input data and retest relevant historical data |
| Late-arriving leases | Tune correlation logic and bounded allowances |
| Legitimate unmodeled automation | Add exact workload identity, scope, and schedule |
| Thresholds unfit for asset | Group by criticality and justified baselines |
| True business exception | Record owner, scope, rationale, and expiration |
| Hard-to-use runbook or missing view rights | Fix operational conditions instead of merely lowering severity |
| Duplicate target with another rule | Review coverage, consolidate alerts, log change decision |

Never whitelist entire admin groups simply because they trigger frequent alerts. Those identities carry the highest blast radius when compromised or misused.

Every rule or exception edit needs versioning, review, and regression tests on critical cases. When changing PAM, connectors, event schemas, JIT mechanics, or inventories, re-evaluate dependent rules.

A rule emitting zero alerts over long spans does not prove good health. Verify the rule still runs, sources still feed it, and controlled positive tests still trigger it.

## 13. Evidence Package for Completion Sign-Off

The acceptance gate should produce a traceable evidence package rather than a screenshot of an enabled rule switch.

A minimum package may contain:

1. List of in-scope assets, identity types, access paths, and data sources.
2. Risk-to-rule mapping matrix highlighting coverage gaps or exclusions.
3. Rule IDs, versions, priority configs, and owning teams.
4. Shift schedules, receiving teams, escalations, and backup channel test results.
5. Runbooks plus proof responders can open linked audits and sessions.
6. Test IDs, test actions, timestamps, event IDs, alert IDs, and case IDs.
7. Outcomes for positive, negative, boundary, and critical failure tests.
8. Latency, acknowledgment, and response outcomes from drills.
9. Exception list, owners, deadlines, and approved compensating controls.
10. Reviewer, sign-off date, system versions, and retest schedule.

Sample acceptance record:

```text
Criterion: SOC alerts enabled for break-glass use
Scope: Inventoried emergency accounts for production server group
Rule: PAM-BREAKGLASS-USE, version 1.3
Test: TEST-PAM-SOC-014
Source event: evt-demo-4821
Alert: alert-demo-104
Handling case: case-demo-031
Outcome: Accurate identity, asset, time; evidence links accessible
Notification: Primary shift received; backup channel tested separately
Acknowledgment: Assigned responder acknowledged
Runbook: Verified user and logged post-use audit plan
Open exceptions: None in this acceptance scope
Reviewer: SOC representative and PAM owner
```

These IDs illustrate evidence formatting only. Real records must point to real outputs with proper access controls, retained per organizational retention policy.

## 14. Go-Live Checklist for "SOC Alerts Enabled"

### 14.1. Data and Coverage

- [ ] Scope of protected assets, identities, and access paths defined.
- [ ] Necessary PAM and target sources collected.
- [ ] Identity, asset, session, request, and lease fields verified per source capability.
- [ ] Event time, ingest time, and timezones handled consistently.
- [ ] Critical risks have documented rules or compensating measures.
- [ ] Coverage gaps not masked by a blanket completion label.

### 14.2. Detection and Routing

- [ ] Rules have IDs, versions, owners, priorities, and missing-data rules.
- [ ] Late-arriving, duplicate, and repeated events handled properly.
- [ ] Exceptions have scopes, owners, and expirations.
- [ ] Alerts land in the right queues and on-call teams.
- [ ] Emergency channels, escalations, and backup paths tested.
- [ ] Mechanisms exist to detect rule, collector, and delivery failures.

### 14.3. People and Response

- [ ] Shift or on-call schedules cover required protection windows.
- [ ] Recipients can acknowledge and overdue alerts escalate.
- [ ] Runbooks cover verification, triage, escalation, and evidence retention.
- [ ] Evidence viewing rights support investigation needs.
- [ ] Authority for revocation, session closure, credential rotation, or isolation predefined.
- [ ] Response actions weigh service impact and recoverability.

### 14.4. Acceptance and Maintenance

- [ ] Tested end-to-end from source action to final responder.
- [ ] Positive, negative, and boundary cases verified.
- [ ] Data loss and notification-channel failure tests executed as planned.
- [ ] Latency and acknowledgment results compared against agreed targets.
- [ ] Evidence package and accountable acceptance lead assigned.
- [ ] Review schedules, retests, and exception expirations tracked.

If a critical production access path fails to alert or lacks accountable intake, the criterion fails for that scope. Where organizational process allows conditional go-live, records must state open risks, risk acceptors, compensating controls, and remediation deadlines—never renaming gaps as "complete."

## 15. Practice Scenario

A team puts an SSH broker into production. The SIEM dashboard shows login logs, an "admin access" rule is enabled, and a test webhook sent cleanly. The team wants to mark "SOC alerts enabled."

During an off-hours break-glass test, the event lands in the log store yet triggers no paging. Investigation finds the rule filters only brokered sessions while emergency accounts connect directly to hosts. The chat channel receiving the test webhook is disconnected from on-call schedules. SOC also lacks access to target host audits.

Three distinct problems need fixing:

1. **Coverage:** add proper sources and logic for break-glass paths, linking human users to accounts and assets.
2. **Routing:** lock queues, responders, escalations, and test off-hours paging using a real event.
3. **Investigability:** grant proper evidence read rights and walk the runbook with real on-call responders.

Post-fix, the team reruns a positive case, a valid-session case, and a collector-outage case. Acceptance relies on event IDs, alert IDs, responder receipt times, evidence retrieval checks, and case records—never reusing the prior test webhook result.

### Self-Check Exercises

**Question 1:** Does a rule firing zero alerts in thirty days prove the environment is safe?

No. Confirm sources still feed data, rules still evaluate, and controlled positive tests still fire. Silence can mean zero matching activity, or a broken monitoring pipeline.

**Question 2:** Should presence of a change ticket ID in a secret-fetch request automatically suppress alerts?

Never on ticket existence alone. Reconcile actor, asset, action, timeframe, and approval status. Signals of audit tampering or privilege expansion may still require review inside change windows.

**Question 3:** SOC receives alerts in seconds, yet nobody acknowledges off-hours. Does the criterion pass?

No, if protected scope requires off-hours response. Working alert transport does not replace acknowledgment ownership, escalations, and ability to act.

**Question 4:** Detection rule finds no lease, yet the lease API is down. Can unauthorized access be confirmed?

Insufficient basis. Surface indeterminate authorization status, assess risk, and route per runbook. Never turn missing data into definitive proof of violation or default permission.

**Question 5:** Why test both collector outages and alert-delivery outages?

These create different blind spots. Broken collectors starve rules of data; broken delivery leaves existing alerts unseen by responders. Acceptance must verify detecting and recovering both.

## 16. Closure Conditions

"SOC alerts enabled" can be checked off when the organization proves a complete chain: critical privileged activity emits suitable telemetry, rules turn telemetry into context-rich alerts, alerts reach accountable people, and responders can investigate and act within authority.

Evidence must cover both normal operation and monitoring-path failures. Rules, shift schedules, evidence permissions, runbooks, and health checks must be maintained together as PAM or infrastructure evolves. This criterion confirms detection and intake are accepted within published scope; it does not replace privilege inventory, least privilege, JIT/JEA, vaulting, rotation, or other preventive controls.
