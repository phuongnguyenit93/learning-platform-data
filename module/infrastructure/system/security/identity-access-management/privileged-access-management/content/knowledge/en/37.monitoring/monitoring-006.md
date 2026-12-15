# Failed approval pattern: recognizing failed approval patterns in PAM

## 1. Objectives and context

In Privileged Access Management (PAM), a request to use an admin account, open a session to a sensitive server, or receive JIT privileges normally passes through policies and approvers. An unapproved request can be a normal outcome: the requester chose the wrong resource, lacked a change ticket, or the approver determined the work did not meet requirements.

A monitoring signal emerges when such outcomes form a meaningful pattern. For example: the same person repeatedly requests admin privileges after multiple denials, switches across multiple accounts, or requests broader scope and actually obtains a grant. Conversely, waves of simultaneous expirations may reflect approval-routing bugs disrupting legitimate work.

**Failed approval pattern** in this lesson refers to anomalous patterns involving privileged access requests that fail to complete approval as expected. This is an operational analytics concept; it does not assume every PAM product uses the same event names or state models.

After this lesson, learners should be able to:

- Accurately classify business denials, policy blocks, expirations, cancellations, and technical errors.
- Build signals across distinct requests while avoiding double-counting logs or re-evaluations.
- Link failed requests to subsequent requests, JIT grants, credential checkouts, and access sessions.
- Choose appropriate handling actions while preserving least privilege and investigation evidence.

This lesson sits in the PAM Monitoring chapter. Monitored subjects include administrator access and human approvals of privileges for service accounts, applications, or sensitive infrastructure. Automated secret-issuance flows lacking a human approval step are included only when equivalent policy states exist with clear explanations.

## 2. Approval failure does not mean security failure

A denial can prove that controls are working. The security flaws of concern are when privileges still get granted without meeting conditions, denials are overridden without proper authority, or requesters find another entitlement path lacking equivalent controls.

Conversely, if users follow process yet requests repeatedly expire due to unavailable approvers, that is a control-availability problem. Ignoring it can create pressure to use shared accounts or break-glass for routine work.

Therefore, monitoring needs to answer two sets of questions:

1. Is a person or system trying to bypass denial decisions or expand privileges?
2. Is the approval workflow abnormally failing legitimate requests?

Do not use a single "approval failed" counter to answer both questions.

### 2.1. Classify outcomes before building rules

| Normalized outcome | Meaning to verify | Initial handling direction |
| --- | --- | --- |
| `DENIED` | Authorized person issued a denial decision | Inspect reason, privilege scope, and retry attempts |
| `POLICY_BLOCKED` | Policy blocked due to missing conditions or constraint violations | Check policy, condition evidence, and alternate-path attempts |
| `EXPIRED` | Request exceeded wait limit without reaching final decision | Check queues, approvers, and timeouts |
| `CANCELLED` | Request canceled by user, system, or workflow | Identify canceling actor; do not default to denied |
| `ERROR` | Approval processing hit a technical error | Investigate integrations, API permissions, routing, and dependencies |
| `PENDING` | No final outcome yet | Track request age; do not count as a denial |
| `APPROVED` | Met approval conditions per workflow | Continue checking privilege issuance and usage |

This is an illustrative label set. In implementation, map from real system events and retain raw outcomes. Never force an unfamiliar status into `DENIED`; use `UNKNOWN` and monitor data quality.

`APPROVED` does not prove a session opened, nor that all conditions were enforced properly. Some systems approve yet fail to create a grant; others issue privileges via another channel. Monitoring must distinguish approval decision, privilege validity, and usage behavior.

### 2.2. A component decision is not necessarily the final outcome

A workflow may require two approvers, allow approver substitution, or evaluate policies multiple times. An `approver_declined` event does not necessarily mean the entire request ended if workflow still lets another authorized person decide.

Conversely, "someone else approved" is insufficient to consider a request valid if workflow requires unanimous consent. Know the decision model and workflow version active at that time:

- Approval by any single authorized person.
- Sequential approval through multiple mandatory steps.
- Quorum approval by minimum approver count.
- Approval by resource group, risk condition, or separation of duties.

Detectors counting request-level failures must rely on authoritative terminal outcomes. Component decisions are stored separately to detect rerouting, pressuring approvers, or decision overrides.

## 3. Data model that makes alerts explainable

A useful alert must show who requested which privileges, where, when, how it was handled, and whether privileges were subsequently used. A string saying "approval failed" is insufficient to identify patterns.

### 3.1. Identifiers to keep separate

| Field | Purpose |
| --- | --- |
| `tenant_id` | Prevent mixing data across independent organizational scopes |
| `event_id` | Deduplicate deliveries of the same event |
| `request_id` | Identify a business request |
| `workflow_instance_id` | Distinguish workflow runs when supported by platform |
| `request_revision` | Identify content edits or request re-evaluations |
| `requester_id` | Identity performing the submission |
| `beneficiary_id` | Identity actually receiving privileges |
| `target_id` | Stable target resource identifier |
| `target_account_id` | Privileged account intended for use on the resource |
| `entitlement_id` | Requested privilege or entitlement package |
| `approver_id` | Person or entity making the decision |
| `policy_id`, `policy_version` | Policy active during evaluation |
| `ticket_id`, `change_id` | Reference to authorized work |
| `grant_id`, `session_id` | Reference to post-approval privilege validity and usage |

Separating requester from beneficiary is especially critical. A team lead may request privileges for an engineer; a deployment platform may request privileges for a service account. Grouping solely by `requester_id` can make an orchestrator bot look like it is trying to request privileges hundreds of times when serving many independent subjects.

Never use IP addresses as unique identities. Many people may traverse the same VPN or proxy; one person can also change IPs. Similarly, never infer two accounts belong to the same person solely from similar display names. Identity linkage must come from trusted directories or time-bounded mappings.

### 3.2. Time, reasons, and context

Every event should carry `event_time` from the source and `ingested_at` at the collector. Specify time zones explicitly, normalize timestamps during analysis, and monitor clock skew and log lag.

Commonly useful context fields:

- Raw outcome, normalized outcome, reason code, and terminal vs. component status.
- Requested privilege, duration, start time, and resource scope.
- Resource criticality, production vs. non-production environment.
- Request submission source, verified device, auth method, and MFA status if provided.
- Approval route, step, deadline, assigned approver, and actual handler.
- Automated vs. manual decision; whether overrides, escalations, or exceptions were recorded.

Free-text reasons like "urgent bugfix" or "same as last ticket" are user-declared context, not proof of authority. Prefer structured reason codes and cross-check tickets at the change-management source during investigations.

Do not include passwords, tokens, private keys, secret values, or sensitive business data in approval logs. If work descriptions must be stored, apply access limits and mask appropriately.

### 3.3. Example normalized record

The following record uses synthetic data and an illustrative schema:

```json
{
  "tenant_id": "org-training",
  "event_id": "evt-00041",
  "event_time": "2026-10-12T02:08:00Z",
  "ingested_at": "2026-10-12T02:08:04Z",
  "request_id": "req-0041",
  "workflow_instance_id": "wf-0041",
  "request_revision": 1,
  "requester_id": "user-017",
  "beneficiary_id": "user-017",
  "target_id": "db-prod-02",
  "target_account_id": "db-admin",
  "entitlement_id": "database-admin",
  "requested_duration_minutes": 60,
  "decision_scope": "REQUEST",
  "is_terminal": true,
  "source_outcome": "REJECTED",
  "normalized_outcome": "DENIED",
  "reason_code": "MISSING_APPROVED_CHANGE",
  "approver_id": "user-090",
  "policy_id": "prod-db-access",
  "policy_version": "v7",
  "ticket_id": "CHG-DEMO-104",
  "environment": "production"
}
```

In this schema, `is_terminal` and `decision_scope` result from a verified mapping step. Never assign them automatically merely because a string contains "reject".

## 4. Patterns to monitor

### 4.1. Repeated re-requests after denial decisions

The same beneficiary submits multiple distinct requests to the same resource and entitlement in a short span with the same denial reason.

The hypothesis to test is that the person keeps retrying without meeting conditions. However, a UI bug might also cause resubmissions, or instructions for fixing a missing ticket might be unclear.

The signal grows more notable when new requests still lack the same condition, requested duration increases, or the user removes details that previously triggered denial. Fixing the ticket and getting approved through proper process can be a valid outcome.

### 4.2. Switching approvers or routes after denial

After a denial decision, a request is routed to another path or recreated for someone else to handle.

Switching approvers can be valid when the assigned person goes off shift, has a conflict of interest, or workflow supports escalation. Cross-check rerouting permissions and policy versions instead of treating every change as control evasion.

What needs investigation is whether rerouting eliminated a mandatory step, whether the new approver holds sufficient authority, and whether the prior denial was visible to them.

### 4.3. Switching accounts while keeping the same target

Someone is denied on a personal account, then submits a request for a secondary admin account or another account confidently linked to the same beneficiary.

This pattern may reflect legitimate role separation. Or the user may be shopping for a less restrictive policy. Detectors should keep account IDs separate and add a "same person" link only when backed by reliable mapping.

For shared accounts, attribution must rely on authenticated PAM identity, checkout time, and related sessions; target account name alone is insufficient to identify the human behind it.

### 4.4. Requesting broader scope or alternate entitlement paths

A narrow privilege request is denied; afterward the user requests broader admin privileges, another role group, or privileges on an intermediary host that can reach the same sensitive resource.

Privilege-containment relationships cannot be inferred from role names alone. Detecting scope expansion requires a verified entitlement catalog: which privilege includes which operations, on which resources, and in which environments.

Without such a catalog, alerts should state only "entitlement change needing comparison", not claim confirmed privilege escalation.

### 4.5. Multiple requests blocked by the same condition

For instance, many production requests get blocked for lacking step-up auth, being outside allowed hours, or lacking a valid ticket.

Distinguish two scenarios:

- The same person repeatedly fails conditions: inspect intent, device, privileges, and specific work.
- Many people across multiple teams fail together after a policy change: prioritize checking policy rollout, integration config, and user communications.

A properly working policy paired with wrong documentation can still create a widespread failure pattern. Never lower security requirements just to clean up a dashboard.

### 4.6. Widespread expirations, errors, or missing approvers

This pattern usually calls for operational alerts. Examples include approval queues steadily aging, an approval group having no one on call, or an integration service failing to deliver notifications.

Useful signals include expiration rate by approval route, wait times, impacted user count, and alignment with config changes. Track long-waiting pending requests too; looking only at final outcomes can miss developing outages.

### 4.7. Receiving grants or opening sessions after a failure streak

This is a critical correlation between control and actual effectiveness. After a series of denials, check whether any grant, checkout, or session occurred for the same beneficiary and corresponding scope.

Not every success after failures is an incident. Possibilities include:

- The user supplied missing prerequisites and was validly approved on retry.
- A grant approved prior to the failure streak remained valid.
- The user used a break-glass channel with its own control mechanisms.
- Another process granted equivalent privileges without proper approval evidence.

Detectors must indicate how strong the link is. Having `request_id → grant_id → session_id` is stronger evidence than matching by IP and close timestamps.

## 5. From isolated events to actionable signals

### 5.1. Deduplication at two levels

**Event level:** the same `tenant_id` and `event_id` forwarded by multiple collectors is processed only once. If a source lacks IDs, keys can be built from stable parsed fields; explicitly note the risk of over-merging two truly identical events.

**Request level:** one request can emit many events such as creation, assignment, reminders, step decisions, and closure. A counter of "denied requests" must count distinct requests with that terminal outcome, not log line counts.

When a decision is amended or a source allows reopening requests, the model must preserve history alongside current state. Never keep the same request simultaneously in both the denied group and approved group of the same terminal-state metric.

If business workflows allow multiple independent approvals within one `request_id`, a secondary key such as `workflow_instance_id` or a clearly defined decision cycle is needed. Never invent "new attempts" from every revision just to inflate counters.

### 5.2. Choosing grouping keys per hypothesis

A rule tracking retries for the same privilege can use:

```text
tenant_id
+ beneficiary_id
+ target_id
+ entitlement_id
+ environment
```

A rule tracking approval-route switching must keep multiple routes inside the same analysis set. Putting `approver_id` into the primary grouping key fragments approver-switching behavior and may prevent hitting thresholds.

Conversely, widespread approval-error alerts usually group by `policy_id`, approval route, or integration service, then count impacted users and resources.

Each key must serve one question. There is no single optimal grouping key for every pattern.

### 5.3. Time windows and ordering

Short windows catch rapid bursts of retries. Longer windows reveal sparse retries across days or account switching. Windows must match real job frequencies, resource sensitivity, and data volume.

Prefer ordering by event time of known trustworthiness. Late-arriving logs should update affected window results or flag incomplete analysis. Never interpret ingestion order as business order.

If clock skew between PAM and target systems is unknown, a session appearing to start before approval is insufficient to conclude unauthorized access. Record the ordering concern, cross-check identifiers, and verify privilege effective times.

### 5.4. Illustrative thresholds

An experimental rule might emit an alert candidate when within 30 minutes:

- At least 5 distinct terminal requests occur for the same beneficiary, resource, and entitlement.
- At least 3 requests terminate as `DENIED`.
- The ratio of `DENIED` across all terminal requests in the window reaches at least 60%.

These numbers merely illustrate how to define rules. They are not standard thresholds for production environments.

With the definition above:

```text
D = count of requests ending in DENIED
T = count of requests with known terminal outcomes
denial_ratio = D / T, when T > 0
```

`POLICY_BLOCKED` does not automatically enter D. If detecting policy blocks is needed, define a separate rule or rename the numerator and state set explicitly. `PENDING` and `UNKNOWN` are excluded from T; track them separately to avoid inflating ratios when data is missing.

T may include `APPROVED`, `DENIED`, `POLICY_BLOCKED`, `EXPIRED`, `CANCELLED`, and `ERROR` if all are confirmed terminal outcomes. Because this set mixes multiple causes, always display the outcome breakdown alongside the ratio. To measure human decisions alone, use a different denominator and name the metric accordingly.

### 5.5. Pseudocode for a stateful detector

```text
on_event(raw_event):
    e = normalize_using_validated_source_mapping(raw_event)

    if duplicate_event(e.tenant_id, e.event_id):
        return

    remember_event(e)
    update_request_history(e)

    if e.decision_scope != "REQUEST":
        retain_component_decision_for_investigation(e)
        return

    if not e.has_authoritative_order_or_revision:
        mark_request_order_uncertain(e.request_id)
        return

    previous, current = apply_authoritative_request_update(e)

    # If terminal state changes, retract old contribution before adding new one.
    # Each request contributes at most once to terminal-state measurements.
    retract_previous_window_contribution(previous)
    add_current_terminal_contribution_if_known(current)

    key = (
        current.tenant_id,
        current.beneficiary_id,
        current.target_id,
        current.entitlement_id,
        current.environment
    )

    terminal_requests = distinct_terminal_requests(
        key=key,
        window="30 minutes",
        time_basis="terminal_decision_event_time"
    )

    D = count_outcome(terminal_requests, "DENIED")
    T = count(terminal_requests)

    if T >= 5 and D >= 3 and D / T >= 0.60:
        upsert_detection_episode(
            rule_id="repeated-denial-demo-v1",
            key=key,
            request_ids=ids(terminal_requests),
            outcomes=outcome_breakdown(terminal_requests),
            data_quality=quality_for(key)
        )
```

Pseudocode illustrates the concept, not a ready-made product API. Window-update functions must support late-arriving data, state corrections, and audit trails of changes.

Beyond the 30-minute window, longer history can be stored for investigations. Never pull old events into the current window merely because logs were just ingested.

### 5.6. Consolidating alerts into episodes

A chain of 20 requests does not necessarily need 20 tickets. The system can update an open episode, appending new requests, outcomes, and severity.

Consolidation keys should include rule, rule version, tenant, and appropriate entity keys. Define quiet periods to close an episode and reopening conditions. Consolidation must never discard individual request evidence.

If an unexplained grant appears or access reaches a more critical resource, the episode must escalate and re-notify per response mechanisms. Notification throttling must not hide meaningful new developments.

## 6. Correlating with granted privileges and usage sessions

The business chain to cross-check takes this form:

```text
Access request
    → approval / policy decision
    → JIT grant or active privilege
    → credential checkout or session open
    → session end, expiration, or privilege revocation
```

Not every flow has all steps. Some accounts receive privileges via group changes, some privileges work via proxy without exposing credentials, and some targets log sessions independently. Document which source proves each step.

### 6.1. Questions when success follows failure

1. From which request was the grant created, for whom, and on which resource?
2. Did the approval decision precede privilege effective time, accounting for clock skew?
3. Do privilege scope and duration match the approved content?
4. Were previously missing prerequisites actually satisfied or merely bypassed?
5. Did the actual session use the right account and granted boundaries?
6. Did privileges expire or get revoked on time?

If direct linking IDs are absent, correlate by beneficiary, resource, account, entitlement, and time. Mark such results as inferred relationships, with confidence levels and mismatched fields noted.

### 6.2. Pre-existing privileges

A new request being denied does not necessarily revoke an already validly issued grant. Do not conclude a "post-denial session" is a bypass if the session used an older grant that was still active and in scope.

However, some policies dictate that a new denial must trigger review or revocation of existing privileges. In those cases, check the specific enforcement mechanism rather than guessing from status names.

### 6.3. Break-glass and emergency changes

Break-glass usage following a failure streak is a link worth inspecting. Look for evidence of the emergency situation, activator, scope, duration, monitored session, credential rotation, and post-use review per organizational procedure.

Never add break-glass to a blanket alert-ignore list. Nor treat every usage as wrongdoing. The goal is determining whether the emergency channel was used under proper conditions and whether residual privileges remain.

## 7. Example analysis of an event sequence

Suppose the following requests all belong to beneficiary `user-017`, resource `db-prod-02`, and entitlement `database-admin`. Times in the table are normalized event times displayed in the same time zone.

| Timestamp | Request | Terminal outcome | Context |
| --- | --- | --- | --- |
| 09:00 | R101 | DENIED | Missing approved change |
| 09:04 | R102 | DENIED | Same missing condition |
| 09:07 | R103 | DENIED | Same missing condition |
| 09:09 | R104 | CANCELLED | User self-canceled |
| 09:12 | R105 | APPROVED | Attached verified change |

The collector receives two extra duplicates of R102 events. Those two duplicates create no new request and do not change outcomes.

In this window, D = 3, T = 5, and denial ratio = 60%. The illustrative rule generates an alert candidate. R104 is not added to D even though it ended without approval.

The next step is checking whether R105 actually supplied the prerequisite:

- If the approver verified the right change and the grant and session match scope, the alert can conclude as re-requesting after completing documentation. Still check whether guidance can be improved to reduce retries.
- If R105 merely switched approval routes and skipped a mandatory prerequisite, investigate potential control evasion.
- If a session occurs at 09:13 yet no grant or request ID is found, do not automatically tie that session to R105. Check entitlement channels and log mappings.
- If R105 was approved yet the grant only takes effect at 10:00, a 09:13 session might be using another privilege. Approval time does not substitute for effective time.

Now suppose many users across multiple teams simultaneously receive `EXPIRED` outcomes without unusual `DENIED` spikes. Do not use the repeated-denial rule to describe this incident. Appropriate inspection targets are queue age, on-call schedules, routing, and integration health.

## 8. Prioritizing and handling alerts

Severity depends on potential impact, linkage confidence, and evidence of granted privileges. Failure count is only one component.

| Observed situation | Initial assessment | Appropriate action |
| --- | --- | --- |
| Single denial for missing ticket | Usually routine business event | Record; guide request correction if needed |
| Multiple denials, no privilege grant seen | Signal needing verification | Contact responsible person; review reasons and work |
| Route or account switch after denial | Needs authority cross-check | Check workflow, identity, and change history |
| Sensitive privilege granted after failure streak lacking matching evidence | Security investigation priority | Verify grant, session, and ability to restrict to scope |
| Widespread expirations or errors on same route | Operational priority by impact | Restore routing or integration while preserving control conditions |

These are initial triage suggestions, not replacements for the organization's incident severity model.

### 8.1. Investigation runbook

**Step 1 — Verify data.** Check tenant, status mapping, distinct request counts, duplicate logs, late logs, and time skew. Confirm whether the alert uses terminal outcomes or component decisions.

**Step 2 — Verify work.** Cross-check beneficiary, resource, entitlement, ticket, and duration. Look for maintenance, incidents, shift changes, or policy rollouts around that time.

**Step 3 — Reconstruct progression.** Place requests, revisions, reasons, approvers, reroutes, overrides, and policy changes on one timeline. Distinguish source data from investigator inferences.

**Step 4 — Check actual privileges.** Look for active grants, added permission groups, credential checkouts, open sessions, and revocation outcomes. Check other accounts or channels only within authorized investigation scope.

**Step 5 — Choose action.** If evidence shows improper privilege grants, apply restrictions per runbook and authority: stop a specific session, revoke a grant, or require additional verification. Assess impact before disrupting service accounts or production systems.

**Step 6 — Record conclusion and improve.** Document root cause, evidence, actions, residual privileges, and accountable owners. If a process bug, open work to fix routing or guidance. If a security issue, preserve the chain of evidence and link to the incident case.

Never automatically lock an entire account merely for hitting a denial-count threshold. A detector can be triggered by legitimate retries, buggy policy changes, or someone deliberately submitting requests on another's behalf.

### 8.2. When automation makes sense

Low-impact automation such as grouping events, querying grants, enriching resource metadata, and opening tickets is usually easier to deploy first. Stopping sessions or revoking privileges requires stronger constraints on confidence, scope, authority, and recoverability.

If applying submission rate limits or step-up verification, design them so they do not create a denial-of-service vector against beneficiaries when others have permission to submit requests on their behalf. Safeguards must bind to the right actor and business flow.

## 9. Reducing false alerts and avoiding misses

### 9.1. Common noise sources

| Noise source | Check or noise-reduction method |
| --- | --- |
| Same event re-sent from multiple connectors | Deduplicate by source and event identifiers |
| Single request with multiple steps or revisions | Separate history from terminal-outcome counters |
| Users editing submissions multiple times | Compare missing prerequisites against added content |
| Bots requesting privileges for many people | Separate requester, beneficiary, and workload identity |
| Approvers changing shifts | Cross-check on-call rosters and rerouting permissions |
| New policy causing widespread blocks | Analyze by policy version and rollout timestamp |
| Renamed resources | Use stable identifiers and time-bounded mappings |
| Late or missing logs | Display lag, coverage, and data confidence |

Never permanently exempt an account solely because it is noisy. When exceptions are needed, scope by identity, resource, entitlement, reason, and time; assign an owner and review date.

Exceptions may change notification channels or priority yet must retain evidence. New signals such as out-of-scope privilege grants must not be suppressed by an exception meant for request frequency.

### 9.2. Gaps that easily cause misses

A rule counting denials only over 30 minutes may miss sparse requests spread across days. A rule inspecting only the same entitlement may miss switching to another role. A rule collecting only PAM logs will not see privileges granted directly on target systems.

Complementary measures include monitoring multiple time windows, matching reliable identity history, inventorying entitlement relationships, and ingesting out-of-band privilege grant events. Each added source needs defined coverage and limits rather than assuming it covers every access path.

Also detect when the detector itself loses inputs. Zero alerts on a day with lost logs is not proof that the approval process worked well.

## 10. Operational metrics and evidence

### 10.1. Metrics to observe together

- Distinct requests by terminal outcome, approval route, policy, and resource criticality.
- Denial rate under a published denominator definition.
- Expiration rate and technical error rate, separated from business denials.
- Requests waiting past target processing times and queue age distribution.
- Episodes with subsequent grants or sessions, distinguishing direct links from inferred ones.
- Alert verification time, false-positive count, and noise causes.
- Log lag, unmapped statuses, and rate of missing identifiers needed for correlation.

For metrics tracking a cohort of requests created during a period, wait long enough for outcomes or display pending counts separately. Never compare a fully observed cohort against a newly created cohort with many pending requests and conclude approval quality differs.

Ratios with small denominators should display absolute counts alongside them. One denied request out of one total request is 100%, yet means something entirely different from 200 denied requests out of 200.

### 10.2. Minimal episode record

A record should retain:

1. Rule, version, thresholds, and window that generated the alert.
2. Identity, tenant, resource, entitlement, and criticality at detection time.
3. Referenced request IDs and event IDs; both raw and normalized outcomes.
4. History of approvers, approval routes, reasons, and relevant policy versions.
5. Grants, checkouts, sessions, effective timestamps, and revocation outcomes if any.
6. Lag, missing data, mapping confidence, and inferred links.
7. Handler, conclusion, actions, and rationale for any exceptions.

References to raw logs must remain retrievable for the appropriate retention period. Restrict read access to records because they can reveal privileged account lists, critical resources, and admin schedules. Never embed secrets in evidence.

## 11. Practice exercise with synthetic data

Practice on simulated event sets or lab environments; do not generate bulk requests in production to test detectors.

### 11.1. Scenario suite

| Scenario | Simulated data | Expected outcome |
| --- | --- | --- |
| A | 1 denied request, same event delivered 10 times | 1 request; does not hit repeat threshold |
| B | 5 terminal requests: 3 DENIED, 1 CANCELLED, 1 APPROVED in 30 min | Generates illustrative rule candidate with D=3, T=5 |
| C | 1 request with 3 component declines, then finishes APPROVED | Do not count as 3 denied requests |
| D | Multiple users get EXPIRED requests after a routing change | Operational alert; do not add to D |
| E | DENIED streak then grant from fixed request meeting conditions | Detect correlation and verify potential legitimacy |
| F | DENIED streak then session via channel lacking grant mapping | Requires investigation; do not assert direct relationship automatically |
| G | 5 DENIED arrive late whose event times fall outside current window | Update historical window per design; do not lump into present |
| H | DENIED decision amended to APPROVED in same versioned cycle | Retract old contribution, keep one terminal outcome, preserve history |

For scenario H, the detector might have validly emitted an alert based on data known at that time. Upon receiving the amendment, update or mark the alert as adjusted; never silently delete investigation history.

### 11.2. Execution steps

1. Normalize source statuses per the defined mapping table.
2. Separate component events from request-level terminal outcomes.
3. Deduplicate events then build request state accounting for revisions.
4. Calculate D, T, outcome breakdown, and data completeness per window.
5. Create one episode instead of repeated notifications for each extra event.
6. Enrich with grant and session data, recording relationship confidence.
7. Write conclusions for each scenario: security issue, operational issue, valid behavior, or insufficient evidence.

The exercise passes when outcomes do not change merely because logs were re-delivered, one request is never counted as multiple requests, and every post-denial access conclusion has clear correlation backing.

## 12. Self-check questions

**Why not add EXPIRED to the denied request count?**

Expiration indicates the request did not reach an outcome before the deadline. It does not prove an authorized person decided to deny it. Merging both conflates workflow availability bugs with control decisions.

**Are three approvers declining the same request three failed privilege requests?**

No, if the detector is measuring request counts. Those may be three component decisions on a single request; check workflow termination rules before determining terminal status.

**Is a session appearing after a denial streak enough to conclude a bypass?**

Not yet. Determine the beneficiary, resource, entitlement, grant, and effective timestamps. The session could be using an earlier validly issued privilege or a new request that met conditions.

**Why not use IP as the primary key?**

IPs can be shared or changed and do not accurately identify who will receive privileges. Use verified identities, tenants, and resource identifiers; IP is supplementary context.

**When waves of legitimate requests are blocked, should approval be bypassed to restore work?**

Restore routing, integrations, or configurations per proper process. If emergency need exists, use the organization's approved emergency mechanism with appropriate scope, duration, and evidence.

**What matters more than a good counting threshold?**

The ability to explain which requests the detector counted, which statuses it used, what data is missing, and whether privileges actually materialized. Thresholds are useful only when that underlying data and linkage are trustworthy.

## 13. Key takeaways

Failed approval patterns are signals prompting questions about both privilege-requesting behavior and approval-workflow health. Using the signal properly requires classifying outcomes, counting distinct requests, preserving decision history, and correlating with granted privileges and usage sessions.

In PAM, the desired outcome is that elevated privileges are granted only to the right person, within the right scope, for the right duration, and backed by evidence. Good monitoring detects when those conditions risk breaking down, while also catching glitches that prevent legitimate work from passing controls.
