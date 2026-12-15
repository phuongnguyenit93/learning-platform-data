# Unauthorized attempt count — Counting unauthorized privileged access attempts

In Privileged Access Management (PAM), a request to enter a server, retrieve a credential from a vault, elevate privileges, or execute an administrative task can be denied for failing policy. **Unauthorized attempt count** measures how many such attempts occur within a defined scope and time window.

A number such as "1,200 unauthorized attempts today" is useful only when readers know what the system counted: 1,200 log lines, 1,200 actual requests, or 1,200 sessions containing at least one blocked command? Three counting methods can yield vastly different numbers. This lesson builds an operationally usable definition for PAM, covers duplicate-log handling, walks through calculation examples, and shows how to use figures to investigate or improve access controls.

## 1. Learning objectives

After this lesson, you will be able to:

- Define the counting unit, time window, and scope for unauthorized attempt count.
- Distinguish authentication failures, authorization denials, step-up verification challenges, and technical errors.
- Design a traceable data flow from policy enforcement points to metric tables.
- Deduplicate events while preserving independent attempts, including rapid retries.
- Interpret counts alongside rates, telemetry coverage, and context from JIT/JEA, vaults, service accounts, and privileged sessions.
- Turn metric movements into actions with accountable owners and verifiable evidence.

## 2. Locking down definitions before building dashboards

### 2.1. Operational definition in this lesson

In this lesson, **an unauthorized attempt** is one distinct privileged access attempt, within reporting scope, that received an actual denial decision at an authorization policy enforcement point.

This definition has four conditions:

1. An attempt or request is distinguishable from other attempts.
2. The request belongs to the privileged access types being measured.
3. Evidence confirms an authorization decision of deny, rather than inferring from missing success logs.
4. Policy is in enforcement mode, not merely simulating or logging "would deny."

Dashboard metric names should clarify scope, such as **"PAM enforced authorization denials — production."** If an organization uses "unauthorized attempts" to include failed logins too, publish that broader definition and separate its components. Do not mix two meanings in the same time series without versioning the definition.

A blocked attempt proves only that the specific request was disallowed by policy at evaluation time. It does not prove the actor is an attacker, nor does it prove the policy itself is configured properly.

### 2.2. Counting units must have clear boundaries

| Unit | Example | Question the figure answers |
|---|---|---|
| Authorization attempt | One SSH session-open request is denied | How many requests received a deny decision? |
| Observation record | Gateway and connector both log one denial | How many records did the logging system collect? |
| Session | One session has three blocked commands | How many sessions contained at least one blocked action? |
| Principal | One service account is blocked 500 times | How many distinct principals encountered denials? |
| Resource | Ten servers are accessed without authorization | How many distinct resources were targeted? |
| Behavior cluster | One probing campaign across many resources | How many related activity groups require investigation? |

Companion units help explain counts, but do not replace one another. If one account fires 500 independent requests, unauthorized attempt count is 500; unique subject count may be just 1.

### 2.3. Choosing measurement granularity per PAM mechanism

| Control mechanism | Counted attempt | Boundary note |
|---|---|---|
| Privileged session opening | Connection request denied for lacking target entitlement | An already-open session does not mean all subsequent actions are allowed |
| Vault access | Secret read or checkout request denied | Never write secret values into metric data |
| JIT | Privilege activation request denied by policy engine | A request pending approval is not yet a final deny decision |
| JEA or command restriction | Request to execute an unpermitted command blocked | Distinguish session opening from in-session command execution |
| Privilege elevation | Administrative elevation request denied | Requires knowing enforcement point and actual outcome |
| Service account | Privileged API/service call denied under policy | Automated retries can generate multiple valid attempt units |

Do not blindly sum session-open denials, blocked commands, and secret checkout denials and label them "failed logins." If a combined total is needed, name it "total denied privileged requests," state the included request types, and enable slicing by type.

## 3. Authorization denials differ from authentication failures

A privileged access flow typically involves multiple steps: principal identification, authentication, policy evaluation, approval or step-up verification, and execution. Outcomes at each step carry distinct meanings.

| Observation | Include in this lesson's count? | Reason |
|---|---|---|
| Wrong password before authentication succeeds | No | This is an authentication failure; requires its own metric |
| Authenticated, lacking target server entitlement | Yes | Authorization decision denied and enforced |
| No active JIT grant at request time, system denies | Yes | Active authorization criteria unmet |
| JIT request waiting for human approver | Not yet | Intermediate state, no final decision yet |
| System prompts for step-up MFA | Not yet | Challenge itself is not a final denial |
| Challenge fails, then system records terminal deny decision | Depends on classification contract | Count only if this is an in-scope terminal authorization decision |
| Proxy times out and decision undetermined | Do not default into deny | Record error or unknown; lacks decision evidence |
| Audit-only policy logs "would deny," task still runs | No | Simulated violation, requires a separate metric |
| JEA blocks a command inside a validly opened session | Yes at command level | Opening a session and executing commands are distinct decisions |
| No successful connection log exists | Insufficient evidence | Cannot infer a denial from log absence |

Technical failures can cause systems to fail closed and block access, yet **technical block** should still be separated from **policy deny** if logs do not show a trustworthy policy decision. If an organization wants to report total blocked requests, publish that total alongside its underlying components.

Likewise, a user canceling their own request is not an authorization denial. An expired pending approval request should not automatically map to "under attack"; classification must reflect system semantics and the metric contract.

## 4. Formulas and denominators

### 4.1. Basic count

For a half-open window `W = [t0, t1)`, let `A(W)` be the set of distinct attempts whose decision timestamps fall inside the window. Let `eligible(a)` be the condition of belonging to reporting scope.

```text
UnauthorizedAttemptCount(W)
  = count of elements a in A(W) satisfying:
      eligible(a) = true
      event_kind = AUTHORIZATION
      decision = DENY
      is_terminal = true
      control_mode = ENFORCE
      record_state = VALID
```

The window `[t0, t1)` includes events at `t0` and excludes events at `t1`. Two adjacent windows thus never double-count boundary events.

`record_state = VALID` here is a data-quality label: the record has all mandatory fields, no unresolved conflicts, and passed deduplication. It does not mean the principal's action was authorized.

### 4.2. Deny rate

To compare periods with different access volumes, add:

```text
DenyRate(W)
  = UnauthorizedAttemptCount(W)
    / TerminalAuthorizationAttemptCount(W)
    × 100%
```

Under this lesson's contract, the denominator is terminal authorization attempts, in enforcement mode, within the same scope, with reliable outcomes `ALLOW` or `DENY`. `ERROR`, `UNKNOWN`, authentication events, and simulated decisions are excluded from this denominator and reported separately.

If the denominator is 0, the rate is **N/A**, not 0% by default. "Zero classified requests" differs from "requests occurred and none were denied."

When calculating module-wide rates, sum numerators and denominators of compatible groups before dividing. Do not take a simple average between a group with 2 requests and a group with 20,000 requests.

### 4.3. Companion metrics to include

- **Unique denied subjects:** distinct principals experiencing at least one denial.
- **Unique targeted resources:** distinct resources targeted by denied attempts.
- **Deny count by reason:** missing entitlement, expired grant, outside allowed hours, unpermitted command, or other normalized codes.
- **Unknown/error count:** unclassified requests/observations and decision-flow errors.
- **Telemetry freshness and coverage:** whether data is current and complete across expected scope.

A useful dashboard states not only what was counted, but also **which data is absent**.

## 5. Minimum metric contract

Before publishing metrics, PAM owners and data teams should align on a brief specification. Below is an illustrative contract, not a mandatory product configuration.

| Attribute | Illustrative value |
|---|---|
| Name | PAM enforced authorization deny count |
| Semantic version | `authz-attempt-v1` |
| Unit | One distinct terminal authorization attempt |
| Scope | Registered PAM enforcement points, production environment |
| Request types | Session open, secret read/checkout, JIT activation, command execution |
| Inclusion criteria | Terminal deny, enforced, valid record |
| Exclusion criteria | Authentication-only, dry-run, test, pending, intermediate challenge, unknown |
| Time | Decision timestamp; stored in UTC; displayed in published time zone |
| Deduplication | Event ID per source, then attempt ID per correlation contract |
| Late data | Provisional window before specified wait timeout closes |
| Owners | PAM operations owns metric; data team owns pipeline |
| Response | Drill-down to evidence and remediation tickets by severity |

If changing from counting logs to counting attempts, from one gateway to full infrastructure, or adding command blocking to scope, annotate the change on charts. A jump caused by expanding scope must not be presented as a new attack wave.

## 6. Event model and traceability

### 6.1. Required fields

| Field | Purpose |
|---|---|
| `source_system`, `source_event_id` | Identify one observation within source scope, preventing log re-ingestion |
| `attempt_uid` | Identify the authorization attempt after correlation |
| `parent_request_id` | Link sub-steps or child decisions under an explicit contract |
| `event_time`, `ingested_at` | Separate decision timestamp from ingestion timestamp |
| `environment`, `enforcement_point` | Identify scope and enforcement point |
| `subject_ref`, `subject_type` | Reference the human user, workload, or service account |
| `resource_ref`, `resource_tier` | Identify target and sensitivity tier |
| `action_class` | Classify session open, secret retrieval, privilege activation, or command execution |
| `event_kind`, `decision`, `is_terminal` | Identify event kind and final decision |
| `control_mode`, `enforcement_result` | Separate enforcement from simulation, record blocking outcome |
| `reason_code`, `policy_version` | Explain denial reason and active policy |
| `record_state`, `semantic_version` | Quality control and definition versioning |

Not every product supplies all these fields. When fields are missing, document the limitation. Do not synthesize a fake-precise correlation ID and claim full deduplication.

### 6.2. Illustrative event

```json
{
  "source_system": "pam-gateway-prod-a",
  "source_event_id": "evt-8f4c",
  "attempt_uid": "authz-req-2b17",
  "event_time": "2026-05-12T10:03:20Z",
  "ingested_at": "2026-05-12T10:03:23Z",
  "environment": "production",
  "enforcement_point": "session-gateway",
  "subject_ref": "subject-7c2e",
  "subject_type": "HUMAN",
  "resource_ref": "resource-db-admin-04",
  "resource_tier": "CRITICAL",
  "action_class": "SESSION_OPEN",
  "event_kind": "AUTHORIZATION",
  "decision": "DENY",
  "is_terminal": true,
  "control_mode": "ENFORCE",
  "enforcement_result": "BLOCKED",
  "reason_code": "ENTITLEMENT_MISSING",
  "policy_version": "policy-27",
  "record_state": "VALID",
  "semantic_version": "authz-attempt-v1"
}
```

Identifiers in this example are synthetic. In live data, never store passwords, tokens, private keys, secret contents, or full command lines that might contain credentials. Use references to access-controlled evidence when detailed investigation is needed.

If pseudonymizing principals, the mechanism must still support correlation across required reporting scopes. Keyed HMAC with proper key management behaves differently from unkeyed hashing of predictable usernames. Key rotations or normalization-rule updates must be accounted for when counting unique principals across periods.

## 7. Deduplicating without erasing real behavior

### 7.1. Transport-level duplicates

A collector may resend the same event after network loss or missing acknowledgment. If `source_system` and `source_event_id` match, it is usually the same observation retransmitted.

```text
ObservationKey = (source_system, source_event_id)
```

Do not assume `source_event_id` is globally unique across the enterprise. Two different systems can both emit sequence number `1001`.

If the same `ObservationKey` arrives with conflicting decision payloads, do not silently pick the newest record and call the data clean. Retain evidence, flag the conflict, and handle per source rules; affected metrics should display unconfirmed status.

### 7.2. Multi-layer observation duplicates

Gateway, policy engine, and connector can all log the same denial. Even after transport deduplication, three observations exist for one attempt.

```text
Gateway observation   -\
Policy observation    -+-> attempt_uid = A01 -> one denied attempt
Connector observation -/
```

Merge only when the correlation contract proves they represent the same decision or attempt at the measured unit. A workflow-wide trace ID is not necessarily an attempt ID: one workflow may contain one session-open decision and multiple command-execution decisions.

Correlation rules must distinguish:

- Repeated observations of the same decision.
- Intermediate steps of the same attempt.
- Distinct child decisions within one business request.
- Genuine retries creating new attempts.

### 7.3. Retries are new attempts when newly evaluated

A service account sending 100 secret-read requests, each individually evaluated and denied, produces 100 attempts. Do not collapse them into one merely because subject, resource, and action match within one minute.

You can build an **incident group** to investigate those 100 events as one cluster. Cluster count and attempt count must still remain separate.

Conversely, a collector resending one log 100 times does not create 100 attempts. When lacking reliable IDs to separate these two cases, disclose data limitations and separate estimated counts from confirmed counts.

### 7.4. Do not arbitrarily collapse by session

An open privileged session may validly start yet have three distinct command requests blocked. Under unit `COMMAND_EXECUTION`, the count is 3. Using session ID as the unique key would drop two attempts.

Similarly, one policy failing multiple conditions on the same request does not necessarily generate multiple attempts. Multiple reasons can attach to one attempt or a primary reason can be selected per contract, but total reasons must not automatically equal total attempts.

## 8. Data processing flow

```text
Logs from PAM enforcement points
  -> verify source and normalize schema
  -> store raw observations under appropriate access controls
  -> deduplicate by ObservationKey
  -> correlate observations into attempts
  -> classify terminal / enforce / deny / scope
  -> update canonical attempts table
  -> aggregate by time windows and bounded dimensions
  -> dashboards, alerts, evidence links
```

The canonical attempts table must hold one row per `attempt_uid` per semantic version. It must preserve references back to the source observations that produced that row.

Illustrative pseudocode:

```text
for each observation:
    validate required fields and trusted source
    if invalid:
        route to data-quality handling
        continue

    if same observation key already exists:
        compare payload or stable decision fields
        if conflicting:
            mark conflict; preserve evidence
        continue

    store observation
    correlate using the approved source-specific contract
    if attempt identity or final decision is unresolved:
        retain as unresolved; do not manufacture a deny
        continue

    upsert canonical attempt with source references
    recompute affected event-time aggregates when required
```

A pipeline that merely increments a counter on each log arrival struggles to correct late events, re-delivered records, or reclassified decisions. Therefore, traceable event or attempt tables form the reporting foundation; streaming operational counters serve as a supplementary view.

## 9. Counting example from raw data

Suppose reporting covers production during UTC window **`[10:00, 10:15)`**, measuring only enforced authorization decisions. The simulated observations below have an explicit attempt-correlation contract.

| Observation | Attempt | Content | Handling |
|---|---|---|---|
| O01 | A01 | Gateway logs terminal deny at 10:01 | One denial |
| O02 | A01 | Redelivery of exact event in O01 | Drop transport duplicate |
| O03 | A01 | Connector confirms same O01 decision | Attach evidence to A01, do not increment count |
| O04 | A02 | Terminal deny at 10:02 | One denial |
| O05 | A03 | New retry, terminal deny at 10:02:05 | Another denial |
| O06 | A04 | Wrong password, stopped at authentication | Route to auth metric |
| O07 | A05 | Step-up verification required at 10:04 | Intermediate state |
| O08 | A05 | Terminal allow after verification at 10:05 | One allow in denominator |
| O09 | A06 | Would deny, policy in dry-run | Route to simulation metric |
| O10 | A07 | Source error, decision undetermined | One unknown/error case |
| O11 | A08 | Deny in test environment | Outside production scope |
| O12 | A09 | Terminal deny at 10:10 | One denial |
| O13 | A10 | Terminal deny at exactly 10:15 | Belongs to next window |
| O14 | A11 | Terminal allow at 10:12 | One allow in denominator |

Window results:

```text
Raw observations                        = 14
Unique enforced terminal DENY attempts  = 4  (A01, A02, A03, A09)
Unique enforced terminal ALLOW attempts = 2  (A05, A11)
Terminal authorization denominator      = 6
Deny rate                               = 4 / 6 ≈ 66.7%
Unknown/error attempts                  = 1  (A07, reported separately)
```

Counting log lines containing `deny` produces wrong numbers because O02, O03, O09, O11, and O13 are not handled identically to O01. Counting unique subjects also cannot replace attempt counts, especially when A02 and A03 are retries from the same account.

Suppose A12 arrives later: a deny decision occurred at 10:12 but reached the collector at 10:22. Under event-time reporting and allowed late-data rules, the window must revise to **5 denies / 7 terminal decisions ≈ 71.4%**. Dashboards must indicate the window was updated, rather than silently treating both versions as final.

## 10. Illustrative aggregation query

The SQL example below uses PostgreSQL syntax and assumes table `pam_authz_attempts` is already the normalized attempts table. The pipeline must guarantee uniqueness of `attempt_uid` within table scope and definition version; this query does not perform raw log correlation itself.

Timestamp columns use timezone-aware types. Timestamps in the example are simulated data.

```sql
WITH eligible_terminal AS (
    SELECT
        attempt_uid,
        decision,
        action_class,
        reason_code
    FROM pam_authz_attempts
    WHERE decision_time >= TIMESTAMPTZ '2026-05-12 10:00:00+00'
      AND decision_time <  TIMESTAMPTZ '2026-05-12 10:15:00+00'
      AND environment = 'production'
      AND event_kind = 'AUTHORIZATION'
      AND control_mode = 'ENFORCE'
      AND is_terminal = TRUE
      AND record_state = 'VALID'
      AND semantic_version = 'authz-attempt-v1'
      AND decision IN ('ALLOW', 'DENY')
), totals AS (
    SELECT
        COUNT(*) AS terminal_attempts,
        COUNT(*) FILTER (WHERE decision = 'DENY') AS denied_attempts
    FROM eligible_terminal
)
SELECT
    denied_attempts,
    terminal_attempts,
    ROUND(
        100.0 * denied_attempts / NULLIF(terminal_attempts, 0),
        2
    ) AS deny_rate_percent
FROM totals;
```

For the example dataset before A12 arrives late, expected output is:

```text
denied_attempts | terminal_attempts | deny_rate_percent
4               | 6                 | 66.67
```

For reason breakdown, keep the same filters and group by `action_class`, `reason_code`. An attempt with multiple reasons must be represented under an agreed rule; if exploding one row into multiple reasons, group sums can exceed total attempts and this must be stated explicitly.

Do not use `COUNT(DISTINCT attempt_uid)` as a band-aid for data bugs. It may hide duplicate records, yet fails to resolve one attempt appearing with both allow and deny, or one ID reused across two different decisions. Those issues must be resolved prior to aggregation.

### Reconciling excluded data

Alongside the metric query, store counts of excluded observations by category: transport duplicate, out of scope, dry-run, authentication-only, non-terminal, missing fields, conflicts, and unhandled late arrivals. Categories require priority rules if summing into a non-overlapping reconciliation.

Do not expect "total logs minus all excluded groups" to always equal attempt count: multiple valid logs may belong to one attempt. Reconciliation must separate the **observation** layer and the **attempt** layer.

## 11. Time windows, late-arriving data, and coverage

### 11.1. Event time vs. ingestion time

Event time answers "when did the decision occur?"; ingestion time answers "when did the reporting system learn of it?" Using ingestion time for behavioral reporting dumps a backlog of old events onto the moment a collector reconnects.

For near-real-time visibility, track both:

- Aggregate behavior by event time.
- Monitor ingestion lag via `ingested_at - event_time`, accounting for source clock skew.
- Label windows still open to late arrivals as provisional.
- Maintain mechanisms for revising aggregates, backfilling, and recording report updates.

An internal policy example might set a 15-minute late-data wait window. This is an operational choice driven by source traits and reporting needs, not a default threshold for every PAM. Events arriving after the wait window still require policy handling: revising historical reports, logging an adjustment, or sending to a reconciliation queue.

Watermarks indicate pipeline processing progress under contract, not absolute proof that every source has finished sending logs.

### 11.2. Coverage requires a denominator

"Received logs from 80 enforcement points" does not indicate coverage without knowing how many points are in scope. Track:

```text
SourceCoverage
  = in-scope enforcement points with compliant telemetry
    / total enforcement points requiring monitoring
```

Define "compliant," such as having a fresh heartbeat and evidence of an active audit stream. A collector heartbeat alone does not prove authorization events are being captured completely.

Coverage by enforcement-point count also does not equal risk coverage. Losing logs from one gateway serving critical assets can matter more than losing logs from multiple test sources. Dashboards should identify missing points and sensitivity of associated assets.

### 11.3. Zero is not always good news

An unauthorized attempt count of 0 may be caused by:

- Zero denied requests occurred within observed scope.
- Zero administrative activity occurred during the period.
- The audit pipeline stopped receiving data.
- Policies were switched to audit-only or overly permissive rules.
- Access is taking routes outside PAM, absent from current telemetry.

This metric measures **observed** denials, not all unauthorized access attempts across the entire infrastructure. Assessing PAM bypasses requires additional evidence from target resources, networks, or other authorized monitoring systems.

## 12. Interpreting numbers in a PAM context

### 12.1. Increase due to improved controls

After rolling out least privilege, previously permitted actions may start getting blocked. Early spikes in denials can reflect functioning controls, unadjusted legacy workflows, or both.

Cross-check rollout timestamps, `action_class`, and `reason_code`. Do not conclude a policy is wrong merely because counts increased, nor conclude the system is safer merely because more requests were blocked.

### 12.2. Increase due to integration bugs or retry storms

A workload repeatedly calling the vault with an expired grant can generate thousands of denials. Common signatures include few subjects, same target, same action and reason, starting right after a config or credential-lifecycle change.

Appropriate action is verifying workload owner, grants, credential rotation timing, and retry policy. Stopping unneeded retries or fixing valid configuration reduces counts, whereas granting broad permissions just to make dashboards look nicer does not solve the issue securely.

### 12.3. Increase due to behavior needing investigation

A principal probing multiple sensitive resources outside work scope, repeatedly activating rights, or attempting commands outside JEA sets warrants review. Priority rises with supporting evidence such as unusual access origins, nearby credential changes, or a notable `ALLOW` following a series of `DENY` events.

An `ALLOW` after `DENY` could be a validly approved JIT grant. It could also be an erroneous policy change. Correlate events with approvals and policy versions rather than treating temporal sequence alone as proof of intrusion.

### 12.4. Drop due to lost control effectiveness

Sharp drops in denials paired with rising allow rates, narrowed policy scopes, or silent enforcement points must be investigated. Lowering denial counts is not a standalone goal; the goal is smooth legitimate access while out-of-policy access is properly controlled.

## 13. Actionable dashboards and alerting

### 13.1. A decision-ready information set

An operational screen can display:

1. Denials per window, alongside scope and provisional/final status.
2. Deny rate with numerator, denominator, and unknown/error counts.
3. Trends by `action_class`, `reason_code`, and `resource_tier`.
4. Distinct subjects and resources involved; access-controlled drill-down.
5. Data freshness, missing sources, and policy changes near fluctuations.

Do not rely solely on a "top denied users" leaderboard to judge individuals. A misconfigured service account may top the chart yet cannot be compared directly against a human user making rare administrative requests.

### 13.2. Choosing bounded aggregation dimensions

Labels such as environment, `action_class`, normalized `reason_code`, and `resource_tier` are well suited for aggregation. High-cardinality fields like user ID, request ID, IP address, or raw command text belong in the event store for drill-down, not arbitrarily placed into time-series metric labels.

Do not let `reason_code` become free-form text containing usernames, secret paths, or command arguments. Beyond data bloat, those values can leak sensitive information.

### 13.3. Combining absolute thresholds and context

Illustrative rules requiring tuning in production environments:

```text
If 5-minute denials spike sharply above corresponding baseline
and meet a meaningful minimum volume
and telemetry from relevant sources is fresh:
    generate signal for root-cause triage

If denials target critical assets
under organization-defined risk conditions:
    route via dedicated priority queue, even at low counts

If data is stale or conflicts are high:
    raise data-quality alert
    display behavioral metric caveats
```

No universal "100 attempts equals an attack" threshold exists. The baseline of a low-change system differs from that of a heavily automated workload infrastructure.

Rates also need minimum-volume context: 1 deny out of 1 request is 100%, vastly different in scale from 10,000 denies out of 10,000 requests. For ultra-sensitive assets, even a single attempt may warrant investigation in its own context.

### 13.4. Reducing alert fatigue

Notifications for the same subject, action, and target in a short span can be grouped, appending additional occurrences to the same ticket. Grouping alerts must never alter underlying attempt counts.

A useful alert needs the time window, deny count, denominator, primary action/reason, affected assets, telemetry status, and link to evidence. Never include credentials or secret contents in notifications.

## 14. Runbook for investigating an unusual spike

### Step 1 — Verify data trustworthiness

Check scope, window, late-data status, newly onboarded sources, and definition versions. Confirm the figure counts attempts, not raw logs or alert counts.

Check decision conflicts, redelivered events, clock skew, and missing sources. If data is unreliable, open a telemetry-repair track while preserving relevant observations.

### Step 2 — Narrow the behavior cluster

Inspect `action_class`, `reason_code`, `subject_type`, `resource_tier`, and start timestamp. Distinguish a retrying workload from multiple principals probing many targets. Check matching policy updates, JIT grants, credential rotations, or integration changes.

### Step 3 — Verify business context and active permissions

Reconcile entitlements, JIT approvals, JEA limits, target resources, and validity windows. For service accounts, identify the workload owner and credential provisioning flow; never treat service accounts as ownerless entities.

For break-glass, reconcile activation, duration, and approval evidence under dedicated workflows. Do not unconditionally allowlist all break-glass activity merely because it is emergency access.

### Step 4 — Select evidence-backed action

| Evidence-backed finding | Illustrative action |
|---|---|
| Workload using expired grant, legitimate need persists | Fix privilege request flow or credential lifecycle within needed scope |
| User picked wrong target | Retrain on target catalog and access request workflows |
| Policy mapping mismatch against approved requirement | Fix mapping under change control, log change, and re-verify |
| Activity misaligned with duties, paired with risk signals | Escalate to authorized investigation and response workflow |
| Pipeline re-ingesting logs or mis-correlating | Fix data processing, recompute window, and log revision |

Do not automatically disable accounts, terminate sessions, or widen permissions solely from a count. Those actions must follow appropriate authority and response procedures.

### Step 5 — Close the feedback loop

Record root cause, handling decision, ticket, assignee, change timestamp, and post-remediation evidence. Re-check denies, allows, unknowns, and impact on valid administrative tasks.

If denials drop because a retry storm was fixed while total requests also dropped, that differs from a drop caused by granting new permissions. Reports should explain the mechanism of change rather than posting only a percentage improvement.

## 15. Practice with simulated data

Exercises do not require attempting unauthorized access against live infrastructure. Use synthetic events or an authorized lab environment to verify measurement logic.

### Part A — Build contract and dataset

Write a short contract using this lesson's definition. Create observations O01–O14 from the example section, including source ID, attempt, event kind, decision, mode, environment, and both timestamps.

Store raw observations separately from correlated attempts. A01 must retain three observation references yet yield only one attempt. A02 and A03 must remain two attempts despite sharing subject and resource.

### Part B — Compute baseline results

Apply filters and generate the report for `[10:00, 10:15)` UTC. Expected outcomes are 4 denies, 2 allows, denominator 6, and rate roughly 66.7%. Unknown/error A07 must remain visible in data-quality or processing status, never vanishing from all reports.

### Part C — Test error-prone edge cases

| Data change | Expected outcome |
|---|---|
| Re-send O01 10 more times with same observation key | Deny count stays 4 |
| Add a real retry with new attempt ID, denied inside window | Deny count rises to 5, denominator to 7 |
| Add a connector observation for A02 | Deny count unchanged if proved same decision |
| Change A06 from dry-run to a new enforced attempt with block evidence | New enforced attempt counted at its timestamp; do not alter historical simulation to fake enforcement |
| Add deny at exactly 10:15 | Current window unchanged |
| Receive A12 late with event time 10:12 | Revise window per late-data policy |
| Remove all allows and denies from window | Deny count 0, denominator 0, rate N/A |
| Same observation key but payload flips from deny to allow | Flag conflict, do not silently pick one side |
| One session has three distinct commands blocked by JEA | Three attempts at command level, not collapsed by session |

Rows represent independent scenarios against the baseline dataset unless a lab explicitly specifies cumulative stacking.

### Part D — Write an interpretation

Write three sentences for an on-call operator: observed figures, data limitations, and next action. Example:

> Within the 15-minute window, PAM recorded 4 authorization denials out of 6 classified terminal decisions, corresponding to 66.7%. One additional request has an undetermined decision; the window remains provisional. Prioritize checking retry cluster A02–A03 and reconciling source data for A07 before concluding the cause of fluctuation.

This is a verifiable interpretation; it neither labels every denial an attack nor conceals undetermined data.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting every line containing "denied" | Duplicate logs, mixed dry-run, wrong scope | Normalize decisions and count by attempt |
| Using same subject + target within one minute as key | Loses retries or repeated probing | Use source-contract attempt identifiers |
| Mixing authentication failure with authorization deny | Unclear which control has an issue | Separate metrics, publish combined definition if needed |
| Using total sessions as denominator for command-level denies | Mismatched unit rate, hard to interpret | Keep numerator and denominator at same decision unit |
| Dropping errors/unknowns without displaying them | Creates false sense of completeness on dashboards | Report data gaps and quality separately |
| Averaging group rates | Misweights groups with unequal traffic | Sum numerators, sum denominators, then divide |
| Setting governance goal to reduce denies to 0 | Encourages loosening policies or disabling logs | Evaluate control effectiveness alongside valid task flow |
| Putting raw commands or secret paths in metric labels | Data bloat and potential info exposure | Use normalized actions/reasons and evidence references |
| Failing to mark rollouts or coverage expansions | Confuses scope changes with behavioral anomalies | Annotate changes on time series |
| Treating deny logs as proof all access routes are blocked | Misses PAM bypass paths | Evaluate coverage and target-side evidence |

## 17. Self-check questions

1. One attempt produces three logs from gateway, engine, and connector—how many are counted? What conditions allow merging them?
2. Why should 500 individually evaluated retries not be collapsed into one attempt?
3. Why does audit-only "would deny" not prove access was prevented?
4. How should a validly opened session with three blocked commands be represented?
5. If zero terminal requests occur in a window, why is deny rate `N/A`?
6. How should denials dropping to 0 while a gateway stops logging be interpreted?
7. When a deny event arrives late, how should historical data and report status change?
8. What evidence must be reviewed before attributing a denial spike to an attack?

Unauthorized attempt count is useful when every number traces to a defined unit, an enforced decision, and an explicit observation scope. In PAM operations, use it to spot mismatches between access permissions, policies, and behavior; then combine data quality, business context, and session evidence to choose the right action.
