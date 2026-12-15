# Alerting on privilege escalation — Specifying privilege escalation alerts

## 1. Objective and scope

A privilege escalation alert warns of signs that an identity has gained additional sensitive access or control capabilities, beyond expected scope or through a risky path. The alert must indicate **which privilege increased, for whom, in which scope, based on what evidence, and what remains unknown**.

Within the **Monitoring and Detection** chapter of module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, this lesson turns information security objectives and threat models into verifiable detection, alerting, and acceptance requirements.

Contents cover evidence sources, effective permissions, event correlation, exception policies, latency, data quality, intake workflows, and detector recovery. This lesson neither treats every privilege grant as an attack nor treats an alert as a command to automatically grant or revoke permissions.

Rule IDs, thresholds, and schemas in this lesson are an **illustrative design** and must be tuned to actual risks, architecture, and operational capacity.

## 2. Running scenario and threat model

A learning platform serves multiple organizations; each organization is a `tenant`. The system has learners, tenant administrators, support staff, and a report-export service.

A support staff member should only read assigned data for a limited duration. A service should only create exports within an approved scope. Risk arises when those identities gain broad export capabilities, modify access controls, or access another tenant.

| Risk ID | Scenario | Consequence |
|---|---|---|
| R-01 | Self-granting or unauthorized granting of sensitive privileges | Escalation of access and control capabilities |
| R-02 | Privileges increasing indirectly via groups, roles, policies, or delegation | Detectors tracking only direct memberships miss it |
| R-03 | Expanding tenant, resource scope, or removing conditions | Access outside data boundaries |
| R-04 | Gaining new privileges and quickly using them for sensitive actions | Increased impact before operations can react |
| R-05 | Revocations overwritten, stale commands, or restores re-granting privileges | Privileges persist contrary to desired state |
| R-06 | Spoofed, missing, late logs, or wrong identities causing inaccurate alerts | Misses, misattribution, or disruption |
| R-07 | Overly broad exceptions, suppressions, or dedup hiding other changes | Loss of detection coverage |
| R-08 | Alerts failing to reach accountable owners or flawed auto-responses | Slow handling or self-inflicted outages |
| R-09 | Evidence and alerts exposing data or permissions of other tenants | Information leakage via the monitoring system itself |

Objectives must be specific—for instance: detecting when a principal gains `EXPORT_TENANT_DATA` or `MANAGE_ACCESS_POLICY` outside approved changes within the system's observed scope.

"Detect every escalation across the entire system" is not a verifiable requirement unless resources, identities, enforcement points, and change paths in scope are defined.

## 3. Properly understanding privilege increases

### 3.1. Privilege escalation takes many forms

| Form | Example | Evidence to examine |
|---|---|---|
| Increasing action capabilities | From reading reports to creating exports | Before/after action definitions |
| Expanding resources or tenants | From assigned course to entire tenant | Scope and permission conditions |
| Increasing administrative authority | Ability to edit roles or grant privileges | Control permissions and downstream grant paths |
| Increasing via inheritance | Adding a group into a privileged group | Membership graph and versions |
| Removing restricting conditions | Dropping expiration or resource constraints | Before/after policies |
| Increasing via delegation | A service permitted to act on behalf of a broader scope | Verified delegation chain |
| Re-granting after revocation | Stale command re-applying a removed assignment | Revision, `command_ref`, and revocation history |

Renaming a role does not prove privilege increase. Conversely, an unchanged `role_id` can still escalate privileges if the role's definition is expanded.

### 3.2. Configured permissions, effective permissions, and actual usage

Distinguish three layers:

1. **Configuration:** assignments, memberships, policies, or conditions changed.
2. **Effective permissions:** policy decision points allow additional capabilities in a defined context.
3. **Usage:** actions have been requested, allowed, or actually produced results.

A grant event may be newly COMMITTED without yet taking effect everywhere. An event allowing export does not prove data left the system. A denied event also does not prove the actor lacked newly added privileges.

Alerts must record the current evidence level, such as `CONFIGURATION_CHANGE`, `EFFECTIVE_ACCESS_VERIFIED`, or `SENSITIVE_ACTION_OBSERVED`, rather than collapsing into "attack succeeded."

### 3.3. Computing deltas within evaluable scope

Conceptually modeled as:

```text
EffectiveAccess(subject, context, policy_revision)
    -> set of permitted capabilities within evaluation scope

AddedAccess = AccessAfter - AccessBefore
```

A capability comprises meaningful actions, resources, and conditions. Comparisons must use matching contexts and exact policy revisions at the relevant time.

This formula holds only within the evaluated scope. With conditional policies, explicit denies, or multiple permission sources, it cannot be replaced by adding role names. Analyzing a test set of resources does not prove all accessible resources were enumerated.

If before/after definitions are missing, the detector may emit a candidate alert and signal data degradation. Never interpret "unable to compute delta" as "no privilege increase."

### 3.4. Capabilities that open escalation paths need a separate label

A principal might lack data-read access yet gain permission to edit groups or delegations to reach that access themselves. That is a risky increase in control capability.

If detection relies on paths that could lead to sensitive privileges, label it explicitly as **capability to create an access path**, not evidence that target permissions were used. This classification helps recipients understand the exact level of certainty.

## 4. Data sources and trust boundaries

### 4.1. Minimum data map

| Source | Required data | Limitations |
|---|---|---|
| Authoritative permission source | Assignments, memberships, role/policy revisions, before/after or manifests | Shows configuration only; not guaranteed applied everywhere |
| Privilege change audit | Initiator, executor, subject, scope, `change_ref`, outcome | Must verify source and coverage |
| Approval workflow | Approved content, scope, timeframe, authorized approvers | Not merely a boolean `approved` flag |
| Identity and delegation | Stable principals, services, act-on-behalf chains | Do not treat self-asserted names as real identities |
| Enforcement/decision points | Revision used for decision, action, resource, outcome | ALLOW does not equal completed side effects |
| Business execution sources | Action results or data releases | Must have unambiguous state semantics |
| Resource inventory | Sensitivity levels and owners | Stale data skews impact |
| Pipeline health | Lag, gaps, heartbeats, schemas, checkpoints | No events does not prove no changes |

### 4.2. Who changed whose privileges?

Separate initiator, approver, executor, and subject. One service executing many commands does not mean that service initiated all changes.

Self-grant rules must rely on authoritative identity relationships between initiator and grantee, plus separation-of-duties policies. Comparing `executor_ref` with `subject_ref` can yield wrong conclusions when all commands flow through a shared service.

Never take actor, tenant, or role from unverified claims or client bodies as authoritative fields.

### 4.3. Correlating by scope

Joins require matching tenant, stable principal, resource scope, `change_ref`, and revision. Do not correlate solely by display name, raw email, or nearby timestamps.

A service operating across multiple tenants must be evaluated per permitted scope. Never merge behaviors from tenants A and B in ways that expose data of both to someone authorized only for A.

When pseudonymous references change keys or normalization rules, require approved versions and join rules. Do not assume two different refs are two different people, or two identical strings are always the same entity.

## 5. Detection pipeline and rule profiles

```mermaid
flowchart LR
    A[Permission and audit sources] --> N[Verify source and normalize]
    B[Approvals and identities] --> N
    C[Decisions and actions] --> N
    N --> S[State by revision and scope]
    S --> D[Permission delta and correlation]
    D --> R[Versioned rules]
    R --> Q[Alerts with evidence and quality]
    Q --> O[Routing and intake]
    N --> H[Track gaps and lag]
    S --> H
    R --> H
```

### 5.1. Contract of a rule

Each rule must document:

- Rule ID and version, owner, and addressed risks.
- Principal types, resources, and change paths in scope.
- Sources, fields, trust expectations, and required completeness.
- Trigger conditions, windows, event-time evaluation, and late-data handling.
- Impact level, confidence, and missing-data conditions.
- Exceptions, deduplication, suppression, and active durations.
- Evidence that must accompany alerts.
- Intake routes, playbooks, and tests.

This is a behavioral specification, not merely a query inside a monitoring tool.

### 5.2. Missing-data states

For example, the approval store is unreachable. The detector does not know whether the change was approved.

Distinguish `APPROVAL_MATCHED`, `APPROVAL_NOT_MATCHED` after qualifying verification, and `APPROVAL_UNKNOWN` due to missing or failing sources. Sensitive privilege increases can still trigger alerts with insufficient context per policy, but never assert "unapproved" when unverified.

If a policy snapshot is stale, record `BASELINE_STALE`. If a revision is missing, record `REVISION_GAP`. These flags assist triage and can trigger separate health alerts.

Missing data must never make the system silently report green.

## 6. Illustrative rule catalog

### 6.1. PE-01 — Sensitive privilege increase outside approved content

Conditions:

1. A committed change or verified effective privilege exists.
2. The delta includes a sensitive capability in the catalog, such as exporting tenant data or editing access controls.
3. Change content does not match a valid approval within the checked scope.

Approvals must match subject, scope, privileges, conditions, expiration, and relevant versions. Matching `change_ref` or `role_id` alone is insufficient if the underlying content was altered.

If approval sources are insufficient, generate an alert with undetermined context per policy rather than automatically treating it as approved or concluding unapproved.

### 6.2. PE-02 — Self-escalation or separation-of-duties violation

Detects an initiator receiving additional sensitive capabilities, or an approval relationship violating defined separation-of-duties policies.

Emergency exceptions require records, scope, expiration, and separate workflows. Never allow blanket exceptions such as "ignore all changes by the admin group."

Two distinct accounts are not necessarily two independent people. Rules must use system-verified identity relationships and record limitations when that data is unavailable.

### 6.3. PE-03 — Indirect escalation or broad-blast-radius changes

Triggers when role definitions, nested groups, resource policies, or delegation chains add sensitive capabilities.

Alerts need a manifest or description of the affected set, before/after versions, and completeness level. If large scopes require batch processing, maintain a PENDING/PARTIAL status and track to completion.

Do not silently evaluate only the first 500 principals and report the rest of the system as clean. An early alert can be emitted for a risky change, followed by supplemental scope-evaluation results.

### 6.4. PE-04 — New privilege followed by sensitive usage

Example window is **10 minutes in event time**:

```text
sensitive privilege increase
    + same subject and tenant
    + action within expanded scope
    + sensitive execution result observed within 10 minutes
    -> correlated alert
```

Distinguish "export request accepted" from "data released." Alerts record the specific evidence type.

This correlation raises concern; it does not prove malicious behavior. A legitimate change may be used immediately. Approvals and context remain inputs to triage, not reasons to ignore all other evidence.

### 6.5. PE-05 — Privilege reappearing after revocation

Detects sensitive privileges re-granted via stale commands, rolled-back revisions, or restore states conflicting with authoritative revocations.

Requires history and current permission state. If old privileges are used after revocation without proving a re-grant occurred, use a separate signal type such as `POST_REVOCATION_PRIVILEGE_USE` rather than claiming a new mutation happened.

Cache staleness is acceptable only within freshness contracts. Exceeding limits must trigger policy alerts rather than being ignored indefinitely as "eventual consistency."

### 6.6. PE-06 — Privilege state increased without standard change path

Reconciliation detects that a permission source or enforcement point gained sensitive capabilities without linking to standard audits/commands within the defined scope.

This may indicate bypasses, instrumentation bugs, or pipeline gaps. Alerts state possibilities and evidence quality; never attribute to a human actor if only a system connection account is known.

Rules require sufficiently independent reconciliation sources and defined coverage. Comparing two copies fed from the same event-dropping producer does not prove absence of bypasses.

## 7. Time, ordering, and correlation

### 7.1. Preserve both event time and processing time

Event time is when behavior was recorded by an authoritative source. Processing time describes when the pipeline ingested, evaluated, or generated alerts.

Required milestones include:

```text
t_occurred      : qualifying behavior actually recorded by source
t_available     : required evidence ready for detector
t_alert_created : detector creates alert
t_delivery_ack  : intake route acknowledges notification receipt
t_human_ack     : accountable person acknowledges handling
```

When a rule needs multiple events, the qualifying behavior timestamp is when the condition set formed, not automatically the first event.

For example, PE-04 has a grant at minute 0 and a sensitive action at minute 9. You cannot demand that correlated alert appear 60 seconds after the grant before the action occurred. However, PE-01 or PE-03 may already qualify for early alerting from the configuration change.

### 7.2. Separating latency types

| Metric | Conceptual formula | What it indicates |
|---|---|---|
| Collection | `t_available` minus qualifying event milestone | Source and pipeline lag |
| Evaluation | `t_alert_created` minus `t_available` | Detector latency once inputs are complete |
| Notification delivery | `t_delivery_ack` minus `t_alert_created` | Intake route latency |
| Human acknowledgment | `t_human_ack` minus `t_delivery_ack` | Responsiveness of accountable people |
| Total observable | `t_delivery_ack` minus qualifying event milestone | Time from signal to intake route |

Cross-system subtractions require adequate clock quality. If clocks are untrustworthy, flag measurement bounds; never adjust timestamps to make metrics hit targets.

Measuring from `t_available` while ignoring hours of undelivered logs makes the detector look fast while real detection remains late. Report both source lag and evaluation latency.

### 7.3. Late events and revisions

In this example, PE-04 allows late event additions up to **2 minutes** behind defined event-time progress. Beyond that, data is not silently dropped: it enters retroactive processing or policy-governed result updates.

Define what constitutes sufficient input and when approval mismatch is concluded. Late approvals or source errors must never turn into certain proof of "unapproved."

State stores apply revisions within source scope. Old events may be needed to reconstruct history, but must never overwrite newer current state simply because they arrived later.

### 7.4. Preventing double-counting and grouping alerts

Redelivered identical events keep the same `event_id`. New events, different changes, or different actions must still be recognized.

Finding keys can be based on tenant, subject, `change_ref`, `rule_id`, `rule_version`, and evidence type. Related events can update the same finding per contract, with appended history.

Do not deduplicate solely by role name or "same tenant within an hour." That hides multiple distinct principals, scopes, or privilege increases.

When upgrading rules, new evaluation results should link versions and prior findings where appropriate. Never masquerade as an old run or blast identical notifications without meaningful changes.

## 8. Exceptions, suppression, and alert quality

### 8.1. Approvals must match exact content

A valid exception needs scope, principal, privileges, expiration, approval source, and owner. It is not merely a string "maintenance" in a message.

For example, an exception for a service deploying role revision 8 in tenant A does not cover:

- Revision 9 adding different privileges.
- Tenant B.
- Another principal.
- Times after the exception expires.
- A sensitive action outside approved scope.

The system evaluates exceptions at event time and matching version. What downstream responses should do must still inspect current state.

### 8.2. Suppression does not erase evidence

Repeated notifications for the same finding can be throttled or rerouted within an approved window. Events and evaluation results must still be retained per policy.

Suppressions need an authorized person, referenced rationale, expiration, and scope. Upon expiration or new signs such as sensitive privilege usage, the system re-evaluates per contract.

Do not let operators or producers arbitrarily add an "ignore" label and skip all rules. Suppression and rule edits are administrative actions requiring audit.

### 8.3. Impact and confidence are two dimensions

| Situation | Potential impact | Evidence certainty | How to express |
|---|---|---|---|
| Platform-wide admin privilege verified increased, no matching approval | Very high | High if sources and scope are complete | Admin privilege increase outside verified content |
| Sensitive role changed, full affected set not yet computed | Potentially very high | Partial | Candidate with scope still under evaluation |
| Permission source differs from audit, pipeline has gaps | High depending on privilege | Insufficient to conclude root cause | Privilege change lacking complete evidence chain |
| Approved change matching exact content, no other signs | Per granted privilege | Clear change evidence, low anomaly signal | Record or handle per corresponding policy |
| Self-asserted actor naming another person, unverified source | Undetermined | Low | Do not attribute principal from self-asserted data |

Never downgrade impact to low simply because data is missing. Express potential impact and certainty separately so recipients pick appropriate next steps.

## 9. Alert contract and evidence protection

### 9.1. Illustrative schema

```json
{
  "alert_id": "alert_6c2e",
  "finding_ref": "finding_34b8",
  "rule_id": "PE-04",
  "rule_version": "3",
  "evaluation_mode": "LIVE",
  "tenant_ref": "ten_opaque_a",
  "subject_ref": "principal_support_17",
  "change_ref": "change_82e1",
  "added_capability_ref": "capability_manifest_04f",
  "evidence_level": "SENSITIVE_ACTION_OBSERVED",
  "impact": "HIGH",
  "confidence": "HIGH",
  "approval_status": "NOT_MATCHED",
  "data_quality": {
    "revision_state": "COMPLETE_IN_SCOPE",
    "approval_source": "AVAILABLE",
    "late_data_state": "WITHIN_POLICY"
  },
  "evidence_manifest_ref": "evidence_295d",
  "created_at": "2026-11-27T09:15:30Z",
  "routing_policy_version": "routing_12",
  "playbook_ref": "playbook_privilege_review_v2"
}
```

`NOT_MATCHED` in this example is a qualifying check outcome per contract, not the default when the approval store is unreachable.

### 9.2. Alerts suffice for action without containing all data

Recipients need to know which privilege increased, subject, scope, timestamps, evidence type, approval status, and conclusion limits.

Full details belong in an authorized store. Never put tokens, cookies, secret keys, exported data payloads, or full sensitive diffs in notifications.

References do not grant access. Anyone holding `alert_id` or `evidence_manifest_ref` must still be authenticated and authorized by tenant, role, and detail level.

Free-text messages or reasons from sources are untrusted data. Render safely; never execute content or take arbitrary response commands or playbook links from log strings.

### 9.3. Finding history

When new evidence arrives, severity can be escalated, triage status updated, or scope appended via sourced update events.

Never retroactively rewrite an initial data-deficient alert as if full data existed from the start. Keep evaluation versions, addition timestamps, and links to evidence.

## 10. Routing, intake, and response

### 10.1. Lifecycle from alert creation to handling

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> QUEUED
    QUEUED --> DELIVERY_ACCEPTED
    DELIVERY_ACCEPTED --> ACKNOWLEDGED
    ACKNOWLEDGED --> TRIAGED
    TRIAGED --> INVESTIGATING
    TRIAGED --> CLOSED_WITH_REASON
    INVESTIGATING --> CLOSED_WITH_REASON
```

Real implementations need delivery failure states, retries, and escalations. `DELIVERY_ACCEPTED` only means the intake route accepted it, not that a human read or handled it.

The system must assign owners per scope and severity. Customer-managed tenants may have different routes than shared infrastructure; never send tenant B evidence to someone authorized only for tenant A.

### 10.2. Budgets and notification delivery failures

Example under published load:

- At least 99% of high-privilege alerts with complete inputs are created within **60 seconds from `t_available`**.
- At least 99% of those alerts are acknowledged by the intake route within **30 seconds of creation**.
- Collection lag, undelivered alerts, and alerts unacknowledged by accountable humans are tracked separately.

These thresholds do not promise humans resolve incidents in 90 seconds. Nor do they hide source latency.

Notification retries need bounds, backoff, and anti-duplication. Provide escalation paths when primary routes fail, without broadcasting sensitive data broadly to compensate for outages.

### 10.3. Response playbooks

A playbook may require:

1. Verifying source, scope, data quality, and rule version.
2. Checking approval contents, effective permissions, and related actions.
3. Determining what privileges the subject currently still holds.
4. Selecting impact-limiting actions per policy while preserving necessary recovery paths.
5. Collecting minimum evidence and reconciling post-response.
6. Recording conclusions, certainty levels, and impacts.

Do not revoke all of an actor's privileges for a low-confidence alert. Never blindly revert an old event if doing so re-grants permissions revoked later.

### 10.4. If automated responses exist

Automated responses need separate requirements for authority, scope, trigger conditions, state freshness, idempotency, and stop conditions.

Alerts are signals, not credentials or administrative commands. Response services must re-verify current state and permissions before acting, authenticate the alert source, and retain evidence.

Replaying historical data must never dispatch isolation or revocation commands on the LIVE path unless explicitly authorized by a dedicated workflow.

## 11. Verifiable security requirement set

The following requirement set applies to the illustrative platform.

| ID | Requirement and measurable criteria | Risk | Enforcement point, owner |
|---|---|---|---|
| PD-01 | Each rule has risk, scope, sources, fields, confidence, window, owner, playbook, and tests; sensitive-capability catalog is versioned | R-01, R-02, R-03 | Rule catalog and design; security team |
| PD-02 | Deltas use versioned privilege definitions and contexts; missing baselines or insufficient scope are flagged rather than interpreted as no increase | R-02, R-06 | Policy projection, graph/state store; authorization team |
| PD-03 | Alerts separate initiator, executor, and subject from trusted data; join by tenant, principal, scope, and revision; never attribute from self-asserted names | R-06, R-09 | Normalizer, identity resolver; identity team |
| PD-04 | Detects direct grants, indirect role/policy/membership changes, scope expansions, and re-grants after revocation within published scope | R-01, R-02, R-03, R-05 | PE-01, PE-03, PE-05, PE-06; detection team |
| PD-05 | Approvals match exact subject, privileges, scope, expiration, and version; source errors yield UNKNOWN, never default MATCHED or NOT_MATCHED | R-01, R-06, R-07 | Approval matcher; change management team |
| PD-06 | PE-04 correlates sensitive actions within 10 minutes in event time, distinguishing ALLOW decisions from execution results; late data has windows and separate handling | R-04, R-06 | Correlator and business sources; detection team |
| PD-07 | Redelivered identical events do not multiply findings; dedup/suppression does not hide distinct principals, scopes, or independent changes; all exceptions have scope and expiration | R-06, R-07 | Dedup, exception registry; detection ops team |
| PD-08 | Under published load, 99% of high-privilege alerts with complete inputs are created within 60 seconds; ingestion lag and total latency reported separately | R-04, R-08 | Evaluator and metrics; platform team |
| PD-09 | Under published load, 99% of high-privilege alerts are accepted by intake route within 30 seconds of creation; owners, error states, and escalation exist | R-08 | Routing, delivery queue; operations team |
| PD-10 | Alerts carry `rule_version`, change/evidence refs, evidence type, impact, confidence, and data quality; omit secrets and full sensitive payloads | R-06, R-09 | Alert serializer and evidence store; data team |
| PD-11 | Querying alerts/evidence, changing rules/exceptions, and responding are authorized; knowing a reference is insufficient to read or edit data | R-07, R-09 | API, IAM, and admin audit; authorization team |
| PD-12 | Monitor sources, lag, revision gaps, failing rules, state stores, routing, and reconciliation freshness; reconcile config/audit at least every 5 minutes in normal operations | R-05, R-06, R-08 | Health signals, PE-06, reconciler; operations team |
| PD-13 | Replay/restore preserves IDs, versions, and logical ordering, tagged HISTORICAL; never routed automatically to LIVE response paths | R-05, R-08 | Replay pipeline and runbooks; platform team |
| PD-14 | Automated responses, if present, verify source, current state, permissions, scope, and anti-repeat; never treat alerts as grant/revoke commands | R-06, R-08 | Response service; security and authorization teams |

PD-04 requires a map of observed change paths and uncovered parts. PD-08 measures once rules have complete inputs, not replacing source and total-latency requirements.

PD-12 running reconciliation every 5 minutes does not make all rules 60-second realtime rules. Clearly specify streaming paths, periodic paths, and their respective limits.

## 12. Acceptance matrix and evidence

Testing uses synthetic tenants, principals, privileges, and resources in controlled environments. Test sets need both risk scenarios and legitimate control cases.

| Case | Conditions and actions | Expected outcome | Requirement |
|---|---|---|---|
| AT-01 | Direct grant of sensitive capability outside approved content | Alert with exact subject, scope, delta, and approval status | PD-01, PD-04, PD-05 |
| AT-02 | Escalation via role definition, nested groups, or removing scope conditions | Indirect path detected with version and evaluation scope | PD-02, PD-04 |
| AT-03 | Role rename or metadata refactor with no effective privilege increase | Does not conclude privilege escalation solely from name change | PD-02 |
| AT-04 | Initiator grants self privileges via shared service executor | PE-02 uses initiator/subject accurately; does not blame every command on the service | PD-03, PD-04 |
| AT-05 | Accurately approved change; control case with same `role_id` but different scope | Valid case not flagged unapproved; scope-mismatched case detected | PD-05 |
| AT-06 | Approval store fails or baseline policy missing | Explicit UNKNOWN/INCOMPLETE quality; no silence or false assertion | PD-02, PD-05 |
| AT-07 | Grant followed by sensitive action within 10 minutes; control case where request was only accepted | Alert distinguishes evidence types; does not call every request released data | PD-06 |
| AT-08 | Action event arrives before grant event; late events inside and outside 2-minute window | Correlated per policy; overly late data takes retroactive path without silent drops | PD-06, PD-13 |
| AT-09 | Redelivered events, two distinct subjects, and two independent changes in same tenant | Accurate dedup; no accidental suppression of distinct findings | PD-07 |
| AT-10 | Exception expires or scope changes; supplemental sensitive usage occurs | Re-evaluated per contract; does not drop all rules for maintenance | PD-05, PD-07 |
| AT-11 | Published load with targeted lag injected separately at source, evaluator, and routing | Latencies measured separately; failing segment identified without masking lag via evaluator metrics | PD-08, PD-09, PD-12 |
| AT-12 | Intake route fails, delivery callback times out, human does not ack | Bounded retry/escalation; delivery ack not confused with human ack | PD-09 |
| AT-13 | Stale command or snapshot causes privilege to reappear after revocation | PE-05 preserves accurate history/revisions; old events do not overwrite current state | PD-04, PD-13 |
| AT-14 | Permission source changes while standard events are missing | PE-06 or gap alert names source and bounds without fabricating actors | PD-04, PD-12 |
| AT-15 | Tenant A opens tenant B alert/evidence; log content contains markup or spoofed instructions | Access blocked, data rendered safely, instructions never executed | PD-10, PD-11 |
| AT-16 | Unauthorized changes to rules or suppressions | Blocked; legitimate changes are versioned and audited | PD-01, PD-07, PD-11 |
| AT-17 | Restore state store and replay historical alongside LIVE data | Proper lane separation and IDs; historical data triggers no LIVE responses or double-counts | PD-13 |
| AT-18 | Spoofed, duplicate, or stale alerts sent to response service | No privilege changes without valid source, state, scope, and authority | PD-14 |
| AT-19 | Sensitive role affects huge number of principals, evaluation unfinished | Initial alert states completeness level; tracks remaining batches rather than claiming all checked | PD-02, PD-04 |
| AT-20 | Heartbeat or reconciliation job stops while no new events arrive | Degraded signal emitted; silence not treated as zero risk | PD-12 |

Evidence should include permission snapshots and revisions, sanitized approvals, input events, rule outputs, alerts, delivery histories, and test reaction outcomes. A dashboard screenshot alone cannot prove accurate deltas and scopes.

Control sets need legitimate escalations, non-escalating actions, role renames, multiple tenants with identical principal names, and incomplete data. Do not test only obvious positive cases.

## 13. Measuring effectiveness without creating false coverage

### 13.1. Coverage layers

Separate:

- Source coverage: which change paths and actions emit signals.
- Semantic coverage: which privileges, scopes, and conditions can be evaluated.
- Rule coverage: which risks have implemented and verified logic.
- Operational coverage: whether alerts reach the right people and get acknowledged and handled.

A rule passing on sample data does not prove every service logs completely. A lossless pipeline also does not prove rules understand inherited permissions properly.

### 13.2. False positives and false negatives

Precision and recall are meaningful only on labeled sets with clear definitions. Results from one test set cannot be generalized into detection capability across all real-world behaviors.

An alert closed as an authorized change does not always mean the rule was wrong; the rule may be designed to require review of all high-privilege changes. Distinguish "detect escalation needing review" from "conclude malicious behavior."

Missed cases, missing data, and inconclusive alerts must be recorded separately. Never treat "attack unconfirmed" as definitive proof of no attack.

### 13.3. Metrics without data leakage or resource exhaustion

Aggregate by `rule_id`, version, evidence type, impact, confidence, and pipeline status across approved dimensions.

Never use `subject_ref`, `change_ref`, emails, or diff contents as unbounded metric labels. Details should be queried through authorized, resource-bounded stores.

## 14. Operations, rule changes, and recovery

### 14.1. Releasing rules

Tie rules to risks, schemas, and source versions. Run regression tests on synthetic or authorized data, reviewing exceptions and control cases.

An observation phase before enabling automated responses can illuminate behavior if planned. Activation criteria, owners, and phase end conditions must be explicit; never leave rules permanently unmonitored.

When changing versions, preserve history to explain old alerts. Do not interpret PE-03 v1 outcomes under v4 logic without flagging it as a re-evaluation.

### 14.2. When detectors degrade

Pinpoint failures in sources, schemas, identity resolvers, baselines, correlators, rules, routing, or query permissions. Report degraded status and the unmonitored risk slice.

Never mute all alerts to reduce noise when a single source fails. Never default to substituting self-asserted data for trusted data just to keep the detector producing results.

Backlogs, quarantined events, and auxiliary evidence have separate permissions and retention limits; never let them become forgotten stores of sensitive data.

### 14.3. During restore or replay

Restore checkpoints, revisions, identity relationships, and rule versions consistently. Build isolated projections and reconcile before switching to LIVE service.

Historical data retains distinct tags and action lanes. Significant findings discovered retroactively must be routed with true behavior timestamps and explicit lateness—never disguised as brand-new events.

Before responding, verify current permissions. An old grant in historical data may already be revoked or superseded; replay is no reason to undo newer valid state.

## 15. Common design mistakes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Alert only when seeing string "admin" | Misses scopes, policies, and indirect privileges | Capability catalog, versions, and deltas |
| Every grant is a confirmed attack | Draws conclusions beyond evidence | Separate changes, anomalies, and triage verdicts |
| Unchanged `role_id` means no escalation | Role definitions can expand | Semantic and version comparisons |
| Client-sent actor is the incident culprit | Misattribution, trivial spoofing | Authoritative identities and delegations |
| Approval source error means approved | Lets risky changes slip through | Explicit UNKNOWN and degraded handling |
| Same tenant means merge into one alert | Hides independent subjects and scopes | Contracted finding keys and suppressions |
| ALLOW treated as data exported | Confuses decisions with side effects | Classify evidence types |
| Measure only from detector data arrival | Hides hours of ingestion lag | Separate source, evaluation, delivery, and total latencies |
| Delivery success means human handled | Leaves accountability gaps | Explicit intake statuses and owners |
| Alert acts as revocation command | Spoofed, late, or duplicate data corrupts privileges | Verify authority, state, and anti-repeat |
| Replay uses LIVE lane without distinction | Re-triggers actions on stale behavior | Retroactive mode and controlled impact |
| No alerts means no privilege escalation | Sources may be missing or rules broken | Separate health, gaps, and coverage tracking |

## 16. Applied exercise

A system alerts only when a new role's name contains "admin." It does not read role-definition versions. Actor comes from client request bodies; approval service failures default to pass. Alerts in the same tenant are merged over one hour, and every alert automatically removes the role. After a restore, old data is replayed down the LIVE response path.

Design:

1. A risk table and source scopes to observe.
2. Definitions for direct escalation, indirect escalation, scope expansion, and re-grant after revocation.
3. Three rules specifying sources, windows, completeness requirements, exceptions, and concrete evidence.
4. An alert schema distinguishing impact, confidence, approval status, and data quality.
5. Six measurable requirements covering correlation, latency, deduplication, authorization, and recovery.
6. A test suite covering risk cases, legitimate cases, failing sources, and replay without causing improper privilege changes.

When self-evaluating, check whether alerts explain which privilege increased, for whom, in which scope, and how strong the evidence is. Good detection both enables timely action by owners and preserves strict boundaries on data, authority, and conclusion limits.
