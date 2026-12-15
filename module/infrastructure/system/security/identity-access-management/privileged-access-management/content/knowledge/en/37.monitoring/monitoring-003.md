# Detecting atypical account usage

## 1. Objectives and scope

In Privileged Access Management (PAM), a successful login only tells you that the system accepted authentication proof. It does not indicate whether the operator is genuinely the authorized actor, is performing the approved work, or is using privileges within scope.

**Atypical account usage** is account usage that deviates from expected behavior in a specific context. Context includes account type, human or workload using it, target asset, timestamp, access source, access method, privilege level, and approved task.

This lesson helps you:

- Define "normal" for admin accounts, service accounts, and emergency accounts.
- Select anomaly signals meaningful for PAM.
- Connect login data, vault, JIT/JEA, administrative sessions, and target system audits.
- Distinguish rare but valid behavior, policy violations, and signs of account compromise.
- Design alerts with evidence, verification methods, and actions aligned to operational impact.

Account names, IP addresses, timestamps, and thresholds in examples are synthetic data. Illustrative thresholds must be calibrated against real environments; they are not default thresholds of a PAM product.

## 2. Understanding what "atypical" truly means

### 2.1. Different from habit does not equal compromised

A database administrator who normally works daytime hours yet logs in at 02:00 to restore service can be completely valid. Conversely, exporting sensitive data during normal business hours from the right admin workstation can still be privilege abuse.

Three questions must be separated:

| Question | Primary basis | Meaning for handling |
|---|---|---|
| Does behavior differ from expectation? | Individual baseline, workload baseline, peer role group, and context | Forms a hypothesis to verify |
| Is the behavior permitted? | Policy, grant, ticket, asset scope, and validity duration | Determines whether privilege usage is authorized |
| Is there evidence of account takeover or harm? | Auth event chain, device, target actions, and investigative evidence | Determines severity and response measures |

The three answers can differ. A very common behavior can still violate policy; newly seen behavior is insufficient on its own to conclude an attack.

For example, a service account logging in interactively every week does not become permitted simply because the baseline records it as "frequent". If policy prohibits interactive login, the policy rule must still detect it. Baselines must never turn repeated violations into authorized permissions.

### 2.2. Account, identity, and operator are distinct entities

One person may have a regular account, a dedicated admin account, and temporary cloud roles. A shared admin account may be checked out via the vault by multiple people. A workload may use multiple credentials during rotation.

Therefore, "who did it?" cannot be answered by the `username` field alone.

A PAM traceability chain can be:

```text
Authenticated individual identity
  → entitlement request and approval
  → JIT grant or credential checkout
  → PAM session
  → effective account/role on target asset
  → audited action on target
```

Each arrow needs linking evidence. Knowing only that the target account is `admin-db` is insufficient to attribute responsibility to a specific person. If linkage is uncertain, the alert must reflect certainty level instead of filling in a person's name automatically.

For service accounts, the equivalent chain is workload → runtime environment → credential/role → resource → activity. The "account owner" is the person responsible for managing it, not automatically the person directly triggering every workload event.

### 2.3. Compare at the right unit

Common observation units include:

- A single event, such as a login or secret read.
- A session, such as all admin activity after a grant is issued.
- A time window per account, such as distinct target assets within 15 minutes.
- An identity chain, such as the same person using multiple roles across multiple systems.
- A workload, such as a backup job on declared replicas.

If statistics aggregate only by username, activity spanning multiple roles can be fragmented. If all accounts of one person are merged, differences between regular and privileged access can be obscured. Detection design must preserve both root identities and verified links.

## 3. Building expectations before scoring anomalies

### 3.1. Separate allowed constraints from observed behavior

A monitoring profile should have two layers:

1. **Allowed constraints:** which person or workload may use the account, which targets can be accessed, which session types are valid, which access path is mandatory, which privileges are granted, and for how long.
2. **Observed behavior:** typical usage times, commonly accessed asset sets, typical volume of secrets read, concurrent sessions, and typical operation groups.

The first layer comes from policy and entitlement-granting workflows. The second layer is built from sufficiently trustworthy data. Never use observed behavior to automatically expand allowed constraints.

Building baselines for account behavior and paying special attention to privileged accounts and critical assets is also emphasized in [general guidance on event logging and threat detection from ASD's ACSC and partner agencies](https://www.cyber.gov.au/publication/best-practices-for-event-logging-and-threat-detection). The design and examples below are illustrative models for the PAM lesson.

### 3.2. Profiling by account type

| Account type | Expectations to describe | Signals to watch |
|---|---|---|
| Individual admin | Assigned person, admin workstation, on-call shift, asset group, PAM method | New device with new target; privilege used outside validity period |
| Shared vault-managed admin | Checkout user, issuance interval, brokered session, target account | Target activity unlinked to a valid checkout or session |
| Service account | Workload, owner, node or runtime environment, targets, protocols, job schedule | Interactive login; credential used from undeclared workload |
| Automation/deployment account | Pipeline, runner, environment, jobs, and deploy scope | Production privileges used outside approved jobs |
| Break-glass | Activation criteria, authorized personnel, assets, notifications, and post-use review | Any usage requires inspection; missing incident linkage raises priority |

Do not apply an admin's "business hours" baseline to a backup account running at night. Do not apply a "single source machine only" baseline to an autoscaling workload without considering workload identity and deployment configuration.

### 3.3. Choosing history and peer groups

No single history length fits every account. Consider operational cycles:

- Daily tasks need data representing workdays, weekends, and shifts.
- Month-end tasks must be recognized by business schedule rather than treating remaining days as substitutes.
- New or rarely used accounts may lack sufficient history to calculate rarity reliably.
- Events during a period under investigation should not automatically be learned as normal behavior.

When individual history is sparse, reference a peer group sharing the same role, asset type, and environment. A peer group of "all admins" is usually too broad: application administrators need not share the same access patterns as identity-system administrators.

Baselines must store version, observation period, sample count, separately handled maintenance windows, and change approvers. A "first seen" label only means not seen in the observed dataset; it does not prove it never happened previously.

### 3.4. Managing legitimate changes

An infrastructure migration can generate a wave of new access sources and assets. Before the change window, operations can declare expected scope: which workloads move, which targets change, which timeframe applies, and which approval evidence relates.

Exceptions must be narrow, owned, and time-bound. Do not disable an entire rule for an account merely for one legitimate maintenance event. Behavior exceeding approved assets, times, or operations still needs evaluation.

Do not automatically update a baseline immediately after an un-triaged alert. If someone is misusing an account, uncontrolled learning can reduce detection sensitivity for future occurrences.

## 4. Data needed for accurate PAM context

### 4.1. Sources play complementary roles

| Data source | Questions it helps answer | Limitations to record |
|---|---|---|
| IdP/MFA | Which identity authenticated, from which device, via which method? | MFA success does not prove all subsequent actions are valid |
| Vault | Which person or workload requested a secret, when, for which account? | Checkout does not prove where the credential was used |
| JIT/JEA and approval systems | Which privileges, targets, commands, or tasks were granted? | Having a grant is not enough; check whether grant covers actual actions |
| PAM session broker | Which session connected to target, starting and ending when? | Some access paths outside the broker may not appear |
| OS, DB, or cloud audits | What operations did the effective account/role execute on the target? | Granularity depends on configuration and system capabilities |
| EDR, device management, inventory | Is the source machine managed, and is the target asset critical? | Information can be stale or have incomplete coverage |
| Tickets, on-call schedules, automation schedules | Does activity match approved work? | An existing ticket for the wrong target or expired window is not proof of authorization |

A PAM session may use a valid access path while actions inside still exceed the task. Conversely, not finding a PAM session may be due to lost logs, bad mapping, or ingestion lag. Both situations must be distinguished.

### 4.2. Normalizing an event for correlation

The example below is a custom-designed schema for this lesson, not a mandatory format of a specific product:

```json
{
  "event_id": "evt-0073",
  "event_time": "2026-11-26T19:10:00Z",
  "ingest_time": "2026-11-26T19:10:04Z",
  "event_type": "privileged_action",
  "tenant_id": "org-lab",
  "source_system": "database-audit",
  "actor_identity_id": "person-042",
  "account_id": "db-admin-17",
  "account_type": "human_privileged",
  "source_asset_id": "admin-ws-09",
  "source_ip": "192.0.2.19",
  "target_asset_id": "prod-db-02",
  "target_criticality": "critical",
  "pam_session_id": "pam-s-091",
  "grant_id": "jit-g-231",
  "ticket_id": "CHG-218",
  "action_category": "database_export",
  "outcome": "success"
}
```

In this example, the event timestamp corresponds to 02:10 on November 27 in UTC+7. Storing standardized time with timezone offsets enables cross-source comparison; investigation UIs can additionally display the shift's local time.

Points to preserve during normalization:

- Tenant/domain identifiers and stable account IDs to avoid merging identical usernames.
- Occurrence time and ingestion time to evaluate late-arriving events.
- Executing account and root identity, if linking evidence exists.
- Grants, sessions, and tickets as independent identifiers.
- Unknown states for missing data; never turn missing values into "allowed".

Do not write passwords, secret contents, access tokens, or private keys into analytics events. If credential cross-referencing is needed, use credential identifiers or versions provided by the management system.

### 4.3. Checking data quality before concluding

Suppose the target audit has an event at 02:10 while the PAM log for the same session arrives three minutes late. A rule looking up the session the instant the target audit arrives will produce false conclusions if "not yet found" is treated as "absent".

Track collector operational status, ingestion lag, clock sync, mapping completeness, and coverage scope. When data is insufficient, emit a preliminary alert and re-evaluate when logs arrive, while also opening a separate collection-quality alert.

Do not delay all high-severity alerts waiting for perfect data. Directly observed destructive actions must be handled per corresponding playbook. Waiting and re-evaluating is intended for conclusions depending on unarrived data, such as the absence of a session record.

## 5. Types of atypical account usage to monitor

### 5.1. Time, frequency, and duration

Signals may include access outside on-call shifts, sharp increases in checkouts, more concurrent sessions than expected, unusually long session durations, or activity after grant expiration.

Place signals in context:

- Nighttime access during an assigned shift can be normal.
- A job retrying after an outage can increase authentication counts.
- An open session does not mean privileges remain effective; check target activity and actual revocation capability.
- Activity after grant expiration is a policy question; do not wait for it to become rare in a baseline.

When multiple sequential jobs share one service account, concurrent session counts can rise if switched to parallel execution. Verify configuration changes instead of dismissing alerts with a generic "because of automation" explanation.

### 5.2. Access source and access path

Monitor new source machines, unmanaged devices, direct access paths instead of mandatory brokers, or credential usage from a different environment.

An IP address is not a user or workload identifier. VPNs, NAT, proxies, dynamic addresses, and newly spun-up runners can cause IPs to change. If using IP geolocation or "impossible travel", consider IP source trustworthiness and whether traffic routes through intermediate infrastructure.

In PAM, combining "unmanaged machine + direct access to sensitive target + lacking covering grant" usually holds more investigative value than merely "never-before-seen IP".

### 5.3. Target assets and privilege scope

An account that normally administers application servers suddenly accessing identity systems or secret stores may warrant higher priority than accessing another server in the same application group.

Track both target count and target type. When accessing many targets in a short time, count distinct assets after deduplicating events. An approved configuration management tool may touch many hosts; an account tasked with handling one ticket on one target has different expectations.

Privilege changes to examine include receiving an unused privileged role, adding admin group members, modifying access policies, or using privileges outside the granted set. Existing privileges in a system are not necessarily appropriate for the current task.

### 5.4. Usage method and activity type

A service account using non-interactive authentication yet showing an interactive shell session is a sign worth checking, even when time and source machine are familiar.

Other notable shifts include:

- Deployment account using privileges to edit identity policies.
- Backup account performing admin operations outside backup functions.
- Database admin account performing bulk data exports differing from the approved task.
- An identity sequentially reading many secrets unrelated to its managed asset set.
- Emergency account used for routine maintenance.

Do not infer interactive login solely from a missing field or account name. Clear data describing session type, protocol, or activity is needed; when absent, document the observation limitation.

### 5.5. Behavioral sequences matter more than isolated signals

Example:

```text
New admin source
  → off-shift credential checkout
  → access never-assigned production target
  → privilege modification
  → data export
```

Each individual event might have a valid explanation. When linked to the same actor, session, and timeframe, investigative urgency increases.

Do not score the same underlying characteristic multiple times. "New IP", "new ASN", and "new country" might all stem from one VPN change; they are not three independent pieces of evidence of account takeover.

## 6. Combining policy, baselines, and operational context

### 6.1. Three complementary detection layers

**The policy layer** looks for disallowed conditions: service account interactive logins, activity beyond expiration, wrong-target access, or bypassing mandatory PAM paths.

**The behavioral layer** looks for notable differences: new targets, increased frequency, unusual times, or rare operation types relative to an appropriate profile.

**The correlation layer** connects them with asset criticality, device posture, authentication evidence, privilege changes, and approved work.

Do not require all three layers to trigger before alerting. One clear violation on a critical asset can suffice to open an investigation. Conversely, multiple weak rare signals do not automatically conclude account takeover.

### 6.2. Checking grants against actual scope

An appropriate grant must be verified against at least:

- Granted actor or workload.
- Allowed effective account or role.
- Specific target asset or asset set.
- Permitted operations or privilege set.
- Effective time, expiration time, and revocation state.
- Session linkage when supported by the PAM mechanism.

For example, a ticket allowing health checks on `prod-db-01` does not cover exporting data from `prod-db-02`. Checking only `ticket_id != null` or `grant_id != null` will miss this case.

JEA restricts allowed operations at the task level, yet a JEA session still needs auditing to confirm actual tasks. JIT reduces privilege lifetime; it does not prove every action within the grant window matches intent.

### 6.3. Risk scoring as a prioritization tool

An illustrative formula can be used:

```text
priority_score =
    policy_evidence
  + behavioral_evidence
  + asset_impact
  + correlated_evidence
```

Each component needs a definition, cap, and rationale. Alerts must answer where the score came from. Never use a total number to mask the difference between "missing logs to verify" and "audit proves action exceeded grant".

Priority score is not compromise probability without a calibrated probabilistic model. A score of 80 does not mean an 80% probability of account takeover.

Represent separately:

- **Impact severity:** what consequences the asset and operation could cause.
- **Evidence confidence:** whether data is sufficient, linkage is certain, and events are verified.
- **Handling priority:** how fast response is required per playbook.

Missing data may lower conclusion confidence while still requiring high handling priority when the asset is highly sensitive.

## 7. Vendor-neutral rule design example

### 7.1. Specify before writing queries

Suppose an organization wants to detect individual admin accounts using privileges on a new target outside their on-call shift, without a verified covering grant.

The rule contract should state:

| Component | Illustrative example |
|---|---|
| Target subjects | Accounts classified by inventory as individual human admin |
| Evaluation unit | Privileged action event, linked to session if available |
| History | 28 days of sufficient data, excluding periods under investigation |
| Behavioral condition | Target unseen in history and outside assigned shift |
| Entitlement condition | No grant covering actor, target, action, and time |
| Missing data handling | Preliminary alert or enrichment queue; do not conclude "bypass" |
| Grouping | Same account, target, session, and investigation window |
| Output | Reasons, data quality, raw events, and verification steps |

The 28-day history window is merely a choice for the example. If an account is used quarterly, this window does not represent its behavior.

### 7.2. Correlation pseudocode

The following describes logic, not code directly runnable in a SIEM:

```text
ON privileged_action(event):
    IF event.account_type != "human_privileged":
        RETURN

    context = resolve_identity_asset_schedule_and_baseline(event)
    grant_result = find_grant_covering(
        actor=event.actor_identity_id,
        account=event.account_id,
        target=event.target_asset_id,
        action=event.action_category,
        time=event.event_time
    )

    IF grant_result == DENIED_BY_COMPLETE_RECORDS:
        emit_policy_alert(event, context, "activity_outside_grant")

    IF context.identity_link != VERIFIED:
        emit_correlation_gap(event, "actor_not_verified")
        RETURN

    IF context.baseline_state != READY:
        evaluate_cold_start_policy_rules(event, context)
        RETURN

    IF context.target_is_new AND context.outside_assigned_shift:
        IF grant_result == VALID:
            record_anomaly_with_approved_context(event, context)
        ELSE IF grant_result == UNKNOWN_DATA_GAP:
            emit_preliminary_alert(event, context, "grant_not_yet_verified")
        ELSE:
            emit_prioritized_alert(event, context, "new_target_outside_shift")
```

The three grant states have different meanings:

- `VALID`: found an eligible record covering the action.
- `DENIED_BY_COMPLETE_RECORDS`: data is confirmed complete within the check scope and no matching entitlement exists, or evidence shows the entitlement already expired.
- `UNKNOWN_DATA_GAP`: missing data, failing source, or uncertain linkage prevents verification.

In real deployments, "complete data" needs explicit criteria; it cannot be inferred merely from a query returning zero rows. Recording an anomaly with a valid grant also does not exempt other rules, such as dangerous actions or signs of device compromise.

### 7.3. Operating rules with late-arriving data

Alerts can be held in a preliminary state for a delay based on source ingestion metrics, then re-evaluated. When supplementary data arrives, update the same alert and keep change history instead of generating duplicate alerts.

Distinguish:

- When the event occurred.
- When the system detected it.
- When supplementary evidence appeared.
- When the analyst made a decision.

Use stable event keys to deduplicate records. When grouping multiple events into one alert, retain the raw event list so investigators can inspect sequence and scope.

If updating baselines on an event stream, control update ordering: un-evaluated new data must not make itself "familiar". Backfilling late events must also preserve proper baseline reference timestamps.

## 8. Alerts must contain enough information for on-call action

An alert saying only "abnormal login" shifts all context-building work onto the on-call analyst. A useful PAM alert should include:

- Root identity, effective account, account type, and mapping confidence.
- Source asset, target asset, environment, and criticality.
- Timeline using both event time and ingestion time.
- Specific indicators: new compared to which baseline, which threshold exceeded, which constraint violated.
- Session, grant, ticket, and scope check results.
- Log health, lag, missing sources, and assumptions.
- Raw evidence via access-controlled links.
- Account owner, relevant operations team, and handling playbook.

Illustrative synthetic alert payload:

```yaml
alert_id: PAM-ANOM-071
rule_id: human_privileged_new_target_outside_shift
rule_version: '1.2'
account_id: db-admin-17
actor_identity_id: person-042
identity_link: verified
target_asset_id: prod-db-02
event_time: '2026-11-26T19:10:00Z'
priority: high
compromise_status: unconfirmed
reasons:
  - target_not_seen_in_baseline
  - outside_assigned_shift
  - observed_action_not_covered_by_grant
evidence:
  event_ids: [evt-0073]
  pam_session_id: pam-s-091
  grant_id: jit-g-231
  ticket_id: CHG-218
  baseline_version: human-admin-2026-11-v3
data_quality:
  target_audit: healthy
  pam_events: healthy
  grant_records: complete_for_window
next_action: verify_change_scope_and_observed_database_action
```

These fields are design examples. The `high` label indicates investigation priority under the example rule, while `unconfirmed` reminds handlers that account compromise has not been concluded.

Alert records should not contain credentials or full exported data contents. Authorized investigators access sensitive evidence in the appropriate repository.

## 9. Evidence-based triage and response

### 9.1. Confirm events and traceability path

First, verify the event belongs to the right tenant, account, and target; whether timestamps are skewed or duplicated; and whether parsers misclassified session type.

Next, build the chain from identity to target activity. A broker session and a DB event sharing the same account name are insufficient to assert the same session if multiple people share the account. Session IDs, connection metadata, timeframes, and sufficiently reliable links are needed.

If results are only time-based correlations, explicitly note uncertainty. This is especially important with shared accounts.

### 9.2. Cross-check approved work

Check tickets, shifts, assignees, targets, operations, and durations. Confirm with the responsible person over a channel trusted by the organization; never send questions solely into the suspect session itself.

A person saying "yes, that was me" supports investigation but does not replace evidence of approved scope. Legitimate users can still make wrong operations, and their devices can still be compromised.

During emergency maintenance, check how the emergency process was triggered and documented. Do not assume all off-hours access is valid merely because an outage occurred the same day.

### 9.3. Choose actions by impact and feasibility

| Situation | Illustrative response direction |
|---|---|
| One rare signal, in-scope grant, trusted device | Record, verify context, and monitor further |
| Session not yet found due to delayed PAM source | Enrich data, update preliminary alert, and fix collector error |
| Action exceeding grant in production | Contact on-call, check session, and execute approved playbook |
| Multiple pieces of evidence of account takeover | Restrict privileges, block sessions, or isolate source per response authority |
| Service account suspected of credential exposure | Assess dependencies, rotate credentials safely, and verify workload recovery |
| Break-glass used | Notify designated point of contact immediately, verify purpose and post-review |

Terminating a PAM session does not always guarantee all target sessions, tokens, or established connections become invalid. Similarly, changing a password does not automatically invalidate all active tokens. Check specific revocation mechanisms and re-read states on relevant systems.

For critical service accounts, immediate locking can disrupt a chain of applications. Playbooks must balance ongoing risk against operational dependencies, specify decision-makers, and define recovery paths. Never lock accounts en masse based solely on one feature like a new IP.

### 9.4. Preserve evidence and close investigation

Retain raw events, session metadata, grants, rule versions, baselines, and decision history. Record who executed response actions, when, and post-action verification results. If rotation was performed, store credential IDs or versions rather than secret values.

Investigation outcomes should clearly separate:

- Valid but new: approved change, expectations need adjustment.
- False positive due to logic or data: parser, mapping, baseline, or ingestion needs fixing.
- Policy violation: process remediation or privilege reduction needed, not necessarily compromise.
- Confirmed incident: escalate to incident response and determine impact scope.
- Insufficient evidence: record rationale, missing data, and follow-up owner.

Never close as "benign" simply because no extra evidence was found while log sources were missing data.

## 10. End-to-end scenario: off-shift DB administration

### 10.1. Initial expectations

In the simulated model, `person-042` uses `db-admin-17` through PAM from a managed admin workstation. Normal duties are health checks on `prod-db-01`. On-call shifts are declared in the scheduling system.

Ticket `CHG-218` grants status-check privileges on `prod-db-01` from 01:50 to 02:20 UTC+7. The grant does not authorize data exports from `prod-db-02`.

### 10.2. Observed event sequence

| Time UTC+7 | Event | Meaning to verify |
|---|---|---|
| 02:05 | Auth from known admin workstation | Familiar source reduces one hypothesis, does not confirm task |
| 02:07 | PAM session opened linked to grant `jit-g-231` | Evidence of access path through PAM |
| 02:10 | Audit records data export activity on `prod-db-02` | Target and action fall outside described grant scope |
| 02:11 | Rule links identity, session, grant, and target audit | Alert has scope evidence, not just time anomaly |
| 02:14 | On-call team confirms ticket does not cover this activity | Violation handling and further origin verification required |

The timestamp 02:10 is not the decisive evidence. The key signal is the specific activity on a target not covered by the grant. Nor should it be ignored merely because the session went through PAM and MFA succeeded.

### 10.3. Two different outcome paths

If verification shows the administrator selected the wrong target with no signs of compromise, the organization still needs to address operational consequences, check effective privileges, and improve JEA limits or target mapping.

If additional evidence appears—such as operations unrecognized by the user, signs of device compromise, or role usage from another source—investigate for compromise and expand inspection scope.

Both outcomes can start from the same alert. Monitoring's value is surfacing evidence and accurate priority, not pre-assigning cause.

### 10.4. If grant data is incomplete

Suppose the entitlement collector loses connection during that exact window. Target audit still proves data export activity, yet concluding "no grant" lacks basis.

The alert should show "privilege scope unverified", along with the failing source. On-call continues checking the action on the critical asset and queries grant records at the authoritative source. When the source recovers, re-evaluate the alert and keep conclusion history.

## 11. Reducing noise while maintaining detection capability

Common noise causes must be addressed specifically:

| Cause | Appropriate adjustment |
|---|---|
| Shift rotation | Use verified on-call schedules instead of fixed hours |
| Autoscaling runners or nodes | Use workload identities, environments, and deployment scopes |
| VPN/proxy IP changes | Analyze IP source at the right layer and add device identifiers |
| Credential rotation | Link credential versions to the same account or workload |
| Asset migration | Cross-check inventory, tickets, and change windows |
| Job retries or backfills | Check job ID, expected schedule, and actual increase |
| New account, few samples | Switch to policy rules and role profiles; flag cold start |
| Late or duplicate logs | Evaluate event time, ingestion status, deduplicate, and update alerts |

Exceptions should be structured with actor, target, operation group, validity window, reason, approver, and review date. Never use an exception like "all activities by admin-db are valid".

Multiple events in the same session can be merged into one case to reduce notification volume. However, do not merge to the point of hiding severe actions or out-of-scope assets. A new privilege-modification action within the same session must still be added to priority and evidence.

Noise is reduced via better context. Disabling rules just to lower alert counts does not prove better monitoring capability.

## 12. Testing and measuring operational effectiveness

### 12.1. Synthetic scenario suite

Use synthetic logs or authorized environments to test designs without creating dangerous operations in production.

| Test case | Expected result |
|---|---|
| Admin accesses new target within in-scope ticket | Records novelty, attaches approval context; does not conclude violation |
| Same account accesses target outside grant | Generates policy alert with cross-check evidence |
| Service account has confirmed interactive session event | Triggers rule dedicated to this account type |
| Valid workload moves to newly declared node | Evaluates by workload identity instead of IP alone |
| PAM log arrives after target audit | Preliminary alert updates when data completes, without duplicates |
| Identical account names across two tenants | Does not merge into the same actor |
| New account without history | Applies policy rules and flags missing baseline |
| Break-glass with valid incident ticket | Still generates usage notification and requires post-review |
| Account exceeds privileges in a frequently repeated pattern | Still detected by policy even though baseline sees behavior as common |

Also test explainability: can the on-call analyst tell why the alert fired, open evidence, and see missing data?

### 12.2. Metrics to read together

Useful metrics include privileged account coverage, rate of events linked to identity/session, ingestion lag, alerts by account type, triage time, and rate of outcomes clearly classified.

Precision can be calculated on alerts evaluated with consistent labels:

```text
precision =
  number of alerts confirmed as matching detection goal
  / total classified alerts in evaluation set
```

Define "detection goal" first: policy violations and account compromise are two different goals. Do not lump every valid anomaly into one label to compare across teams.

Recall cannot be inferred from emitted alert counts alone. Labeled event sets, authorized simulations, or independent verification sources are needed to learn which cases should have been detected yet were missed.

Decreasing alert counts while collectors lose data is a warning sign. Always read alert metrics alongside coverage and pipeline health.

## 13. Self-check questions

1. An admin logs in off-hours from a managed machine with MFA and a ticket. What else must you check before closing the alert?
2. Why should a new IP not be treated as independent evidence of a new person or workload?
3. A service account has logged in interactively many times in history. Does the baseline make this behavior permitted?
4. Is a query finding no PAM record enough to prove an account bypassed PAM?
5. A valid grant permits status checks only on host A. Does it cover exporting data from host B?
6. Why does a high priority score not mean an equally high percentage probability of compromise?
7. When should a change be learned into a baseline, and when should it be kept out of the learning set?
8. After changing the password of a suspected compromised account, why must active sessions and tokens still be checked?

Verification hint: answer in terms of actor, privilege scope, time, observed action, and data confidence. A good answer states clearly what is known, what is missing, and what evidence is needed for the next decision.

## 14. Key takeaways

Monitoring atypical account usage in PAM requires combining permitted policy, observed behavior, and evidence on target assets. Baselines help surface differences yet never replace least privilege, entitlement approval, or JIT/JEA checks.

A valuable alert must trace from identity or workload to effective account, session, grant, and operation, while transparently showing uncertain links. Actions like locking accounts, terminating sessions, or rotating credentials must be selected based on evidence, impact, and actual revocation capability.

The goal is to help on-call teams detect out-of-scope privilege usage, prioritize investigations, and store auditable evidence—even when activity goes through a successfully authenticated PAM access path.
