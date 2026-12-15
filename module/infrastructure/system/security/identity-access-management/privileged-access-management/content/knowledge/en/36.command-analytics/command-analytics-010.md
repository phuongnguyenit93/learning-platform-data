# Anomalous command detection

## 1. Objectives and scope

In Privileged Access Management (PAM), anomalous command detection identifies operations or sequences of operations that deviate from authorized purpose, typical working patterns, and the acceptable risk level of an asset. Subjects may be administrators, contractors, or service accounts operating on operating systems, databases, or infrastructure devices.

A syntactically valid command can still fall outside work scope. Conversely, a never-before-seen command may be a legitimate maintenance operation. Therefore, analytical output must answer simultaneously:

- Who initiated the operation, which account was used, and under what effective privilege did it execute?
- Which asset, data, or policy does the operation affect?
- What was the session approved to do, and during what time interval?
- How far does the behavior deviate from history and peer work groups?
- Is there sufficient evidence to investigate or intervene yet?

After this lesson, learners can design input data, combine rules with behavioral baselines, construct explainable alerts, and test detection mechanisms using simulated data.

The focus is controlling behavior within privileged sessions. Vaults, JIT/JEA, credential rotation, and session monitoring provide context or response measures; they do not by themselves prove every operation inside a session is appropriate.

## 2. Distinguishing anomaly, violation, and compromise indicator

These three concepts are related but not synonymous.

| Concept | Key question | Example in PAM | How results are used |
| --- | --- | --- | --- |
| Behavioral anomaly | Does the operation differ from typical working patterns? | A service account opens an interactive session for the first time | Enrich context and investigate |
| Policy violation | Does the operation violate policy or exceed granted scope? | A view-only config session modifies permissions | Apply defined violation-handling workflows |
| Compromise indicator | Is there evidence supporting a hypothesis of account or host compromise? | Changing permissions, accessing sensitive data, then connecting to an unapproved destination | Correlate multiple sources for incident investigation |

One behavior can belong to multiple categories. For example, a read-only account modifying configuration is a violation even if that operation appeared many times historically. Using history as the sole standard can cause the system to learn improper behavior as "normal."

Conversely, a first-time upgrade operation may have high rarity yet align with a change ticket, target the right host, and run inside a maintenance window. Rarity remains useful for observation, though by itself it is insufficient to conclude an attack.

Three states should be distinguished when checking scope: `MATCH`, `MISMATCH`, and `UNKNOWN`. Missing tickets, unsynchronized asset inventories, or unresolved commands must never be treated by default as approved.

## 3. Running scenario

An enterprise grants a JIT session to an operations engineer on `db-prod-02`. Request `CHG-2048` permits:

- Viewing database service status.
- Reading authorized operational logs.
- Not modifying configuration, access permissions, or exporting customer data.
- Using privileges from 02:00 to before 02:30 UTC.

During the session, the system observes these events:

| Time UTC | Normalized behavior | Context | Initial assessment |
| --- | --- | --- | --- |
| 02:05 | `service.status.read` | Right host, within scope | Matches request |
| 02:07 | `service.log.read` | Right operational log group | Matches request |
| 02:11 | `identity.permission.change` | Affects access permissions | Outside read-only scope |
| 02:12 | `sensitive_data.export` | Accesses customer data | Out of scope and high impact |
| 02:13 | `network.destination.connect` | Destination not in allowed list | Requires linking process and traffic |

The table describes analytical events, not a command sequence to run. Behavior names are an illustrative taxonomy created by an organization, not standard field names of every PAM product.

A single admin tool invocation is insufficient to infer that entire chain. Evidence is required on affected objects, execution outcomes, processes, and corresponding connections. If only command-input records exist, you can assert only intent or requested operation at the level observed by that source.

## 4. Collecting the right evidence layer

### 4.1. Data sources and observation limits

| Source | Value for analysis | Limitations to state explicitly |
| --- | --- | --- |
| PAM gateway or proxy | Sessions, access requests, target accounts, interactive data | Observes only access paths traversing that component |
| Screen or terminal recording | Session progression and displayed content | Does not fully replace process events or change outcomes |
| OS or endpoint audit | Processes, execution user, parent–child links, resource events per config | Detail depends on platform and collection policy |
| Database or device audit | Operations with resource-level semantics | May lack shell command representations |
| Tickets, JIT, JEA, and asset inventory | Purpose, granted privileges, duration, sensitivity | Data may be missing or sync slowly |
| Network telemetry | Connection destination, traffic direction, volume, and timing | Requires linking to process or session before attribution |

Do not use shell history as the sole source. It does not cover all operations, may not be written promptly, and does not prove execution outcomes.

Not every operation creates a new process. Shell built-ins, scripts, long-running tools, database stored procedures, or API calls may require other audit sources. A single interpreter launch also does not reveal all content executed internally.

For PowerShell, Linux shells, SQL tools, or network device CLIs, provide normalizers tailored to each language and source. Never apply a single parser or single regex to all command forms.

### 4.2. Requester identity and execution identity

Keep separate:

- Human or workload requesting the session.
- Privileged account checked out or mapped.
- Effective identity at execution time.
- Workload, pipeline, or service identity initiating automated operations.

Storing only `root` or a shared admin account makes it hard for investigators to know who actually acted. Conversely, storing only the requester while omitting effective privilege changes conceals privilege-switching steps inside the session.

Link identity layers using evidence from PAM and target platforms. When deterministic mapping fails, record confidence explicitly; never join merely because two events share a similar username.

## 5. Designing normalized events

An analytical schema should preserve both source data and interpreted data. The example below is simplified and uses synthetic values:

```json
{
  "event_id": "evt-0104",
  "event_time": "2026-01-15T02:11:00Z",
  "ingest_time": "2026-01-15T02:11:03Z",
  "source": "endpoint-audit",
  "source_event_id": "host02-7781",
  "session_id": "pam-session-023",
  "request_id": "CHG-2048",
  "actor_id": "engineer-17",
  "privileged_account": "ops-admin",
  "effective_identity": "uid:0",
  "asset_id": "db-prod-02",
  "asset_tier": "critical",
  "process_instance_id": "host02-boot07-proc7781",
  "parent_process_instance_id": "host02-boot07-proc7700",
  "operation": "identity.permission.change",
  "target_class": "identity_policy",
  "command_redacted": "permission-tool <redacted-arguments>",
  "parser_status": "SUPPORTED",
  "approval_match": "MISMATCH",
  "result": "SUCCESS",
  "telemetry_confidence": "HIGH"
}
```

`process_instance_id` must sufficiently distinguish PID reuse on target hosts; a standalone PID is usually insufficient for long-term linkage. Exact key generation depends on the telemetry source, such as combining host, boot instance, and process start time.

Principles to uphold:

1. `event_time` reflects behavior time at the source; `ingest_time` reflects when the system received the event.
2. Store consistent timezones, known clock skew, and time-synchronization quality.
3. Every event must be traceable to its source record via a stable key.
4. `UNKNOWN`, `NOT_APPLICABLE`, `FAILED`, and `SUCCESS` carry distinct meanings; never replace missing values with success values.
5. Assign `SUCCESS` only when the source provides appropriate evidence. Entering a command does not prove the operation completed.
6. Source data must be preserved per evidence policy; normalized data can be regenerated and tagged with parser versions.
7. Duplicate detection must rely on source keys or appropriate identifiers. Never drop all identical commands because users can genuinely execute commands repeatedly.

The `operation` field in the example is a semantic classification result, not a string taken straight from the command and trusted blindly. If a parser does not support syntax or lacks context, leave status unresolved and lower certainty of related inferences.

## 6. Normalizing commands without losing meaning

### 6.1. Keep two representations for two purposes

Source representations support investigation and verification. Normalized representations support search, comparison, and feature generation. Never overwrite source representations with condensed fingerprints.

For example, fingerprints can be built from:

```text
executable_identity
+ subcommand
+ meaningful_option_names
+ target_resource_class
+ execution_context
```

Do not include timestamps, random request IDs, or temporary filenames in every fingerprint, as they make similar operations appear artificially "new." However, stripping all parameters is also wrong: parameters often decide read versus write, test versus production environment, or ordinary versus sensitive resources.

### 6.2. Do not equate tool names with behavior

Tools such as shells, service managers, or database clients serve many legitimate purposes. Detection based solely on executable name easily generates contextless alerts.

Analyze across layers:

- Executable identity: observed path and trust metadata actually supplied by the source.
- Command structure: subcommand, shell operators, parameters, and input data when reliably understood.
- Target object: target host, resource, data type, and environment.
- Privilege: effective identity and privilege-switching steps.
- Effects: change audits, child processes, resource accesses, or related connections.

Do not assume an executable is trustworthy just because its name matches a system utility.

### 6.3. Parser and decoding limits

Terminal input strings can include quotes, pipelines, redirections, variables, or multiple interpreter layers. Splitting tokens by whitespace does not accurately model shell syntax.

If data contains encoded or compressed representations, transformation for analysis must bound size, depth, and resources. Retain transformation trails. Never execute commands, scripts, or decoded content simply to find out if it is "malicious."

An encoded command is only a contextual signal. Legitimate administrative and automation tools may also use this representation. When semantics cannot be explained, report an analysis gap; do not automatically assign data-exfiltration or permission-modification behavior.

## 7. Building behavioral baselines

A baseline describes typical behavior within a defined context. Select sufficiently homogeneous scopes before computing statistics.

| Grouping dimension | How to use | Risk if omitted |
| --- | --- | --- |
| Administrator or workload | Compare with the same subject's history | Mixes automation with interactive operations |
| Job role | Compare with peer groups sharing similar duties | Database engineers compared against network admins |
| Asset type and sensitivity | Separate production, lab, identity-management hosts | Lab behavior dilutes signals on critical assets |
| Session type | Separate interactive, batch, pipeline, break-glass | Command frequencies lose common meaning |
| Operational window | Recognize maintenance or scheduled recurring tasks | False alerts on legitimate after-hours jobs |

Overly small groups yield few samples and unstable baselines. Overly broad groups mask anomalies. Hierarchical baselines can be used: the subject's own history if sample count suffices, then peer role on the same asset class, then broader levels; always record which data tier was used.

### 7.1. Useful features

- Command or operation type appearing for the first time for a subject.
- Asset, resource class, or connection destination never previously used.
- Ratio of permission-changing operations to total semantically resolved operations.
- Number of distinct assets touched within a session or time window.
- Transition chain from reading status to modifying permissions, then to sensitive data.
- Service account switching to interactive mode when policy allows only workloads.
- Operation rate or velocity deviating markedly from peer sessions.
- Activity continuing past granted duration or after privilege revocation, given timing and execution evidence.

"New for the user" and "rare in the group" are two distinct signals. An engineer new to a team often exhibits many personally new behaviors, yet those operations may be common within the assigned team.

### 7.2. Simple formula and how to read it

For a context group with `N` sufficient-quality sessions, let `n(c)` be the number of sessions where fingerprint `c` appears. An illustrative smoothed proportion is:

```text
p(c) = (n(c) + 1) / (N + 2)
rarity(c) = -ln(p(c))
```

This smooths the presence/absence rate of a fingerprint per session, not a probability distribution summing to 1 across all commands. Choosing the session unit prevents a script repeating a command thousands of times from dominating statistics. If choosing event units instead of sessions, redefine numerator and denominator accordingly.

For example, `N = 98`, `n(c) = 0` yields `p(c) = 0.01` and `rarity(c) ≈ 4.61`. This measures rarity in the selected sample, not the probability of a malicious command.

Low-sample baselines must carry a `LOW_SUPPORT` label. Do not handle new accounts by treating every first operation as a severe incident. Rely additionally on peer groups, granted privileges, and semantically clear rules.

### 7.3. Preventing baselines from learning bad behavior

Do not feed all new data into baselines immediately. Maintain update delays, baseline versioning, and rules for handling data under investigation. A compromised account may generate enough repeated activity for that behavior to become common in history.

Confirmed policy-violating data should never become a "legitimate" pattern simply because it occurred often. At the same time, track real changes such as new tool rollouts or operational schedule shifts so baselines do not remain stale indefinitely.

## 8. Combining detection layers

### 8.1. Policy-based rules

Explicitly explainable conditions usually fit well as a first layer:

- Operation modifies permissions while approval permits only reading.
- Target resource falls outside granted scope.
- Service account uses interactive access violating policy.
- Privileged operation occurs outside granted timeframe, with trusted timestamps.
- Modifying or requesting modification of logging mechanisms inside a session unapproved for that task.

Attempted modifications can still warrant alerting even if the operation fails. However, alerts must distinguish "attempted" from "successfully modified" so impact is not overstated.

Approval reconciliation should use structured scope sets: behavior, resource, identity, session type, duration, and additional conditions. A ticket containing the word "maintenance" does not grant permission to do everything.

### 8.2. Deviation detection

Deviation complements rules by catching behaviors not yet codified:

- New fingerprint in a group with sufficient sample size.
- Unusual spike in assets accessed within a window.
- Elevated ratio of sensitive operations compared to peer sessions.
- Sequence of operations differing from observed operational workflows.

Do not call a deviation model an absolute true/false classifier. Show investigators the historical window, sample count, and which factors raised the score.

### 8.3. Behavior sequence correlation

A notable sequence might consist of:

```text
permission change
    → sensitive data access
    → connection to unapproved destination
```

This chain only supports an investigative hypothesis. Events close in time may belong to separate tasks.

When correlating, prefer session keys, assets, identities, and process relationships. State the linkage type explicitly: certain from the same process, same session with multiple processes, or inferred from a time window.

A 5- or 10-minute window is an illustrative operational parameter, not a fixed standard. For long-running tasks, use different models and state-bounding mechanisms to avoid merging unrelated sessions.

## 9. Risk scoring and evidence quality

Keep risk score and telemetry confidence separate. A highly sensitive asset increases potential consequence without making parsers any more accurate.

Example illustrative additive scoring model:

| Signal | Example points | Applicability condition |
| --- | --- | --- |
| Outside approval scope | 40 | Sufficient data to conclude `MISMATCH` |
| Identified sensitive operation | 25 | Behavior and target object recognized |
| Rare behavior | 15 | Baseline has sufficient samples and fitting features |
| Critical asset | 10 | Managed asset catalog |
| Behavior chain backed by multiple sources | 20 | Sufficiently reliable context linkage |

Totals can be capped at 100, though scales must be calibrated to an organization's data and triage capacity. A score of 80 does not mean an 80% probability of compromise.

If one signal entails another from the same evidence, adding both can double-count. For example, "permission-modifying operation" and "command belongs to permission-modification group" may be one feature. Assess dependencies, cap per-group contributions, or apply precedence rules.

Missing telemetry requires a dedicated handling track. When audit sources lose data, the system must never display "no anomalies" as if fully observed. Retain risk levels from remaining evidence while raising data-health alerts and restricting high-evidence automated responses.

## 10. Example testable detection logic

The pseudocode below illustrates detecting sensitive operations out of scope or exhibiting novelty. This is not configuration for a specific product.

```text
function evaluate(event, approvalSnapshot, baseline):
    reasons = []
    dataIssues = []

    if event.parser_status != SUPPORTED:
        dataIssues.add("UNSUPPORTED_COMMAND_SYNTAX")

    if event.event_time_quality != TRUSTED:
        dataIssues.add("UNTRUSTED_EVENT_TIME")

    scope = compareApproval(
        actor = event.actor_id,
        account = event.privileged_account,
        asset = event.asset_id,
        operation = event.operation,
        target = event.target_resource,
        sessionType = event.session_type,
        eventTime = event.event_time,
        approval = approvalSnapshot
    )
    # compareApproval returns MATCH, MISMATCH, or UNKNOWN.
    # Validity intervals use [valid_from, valid_to).
    # Unresolved operations cause behavior comparison to return UNKNOWN.

    sensitive = event.operation in {
        "identity.permission.change",
        "security_logging.configuration.change",
        "sensitive_data.export"
    }

    risk = 0

    if scope == MISMATCH:
        risk += 40
        reasons.add("APPROVAL_SCOPE_MISMATCH")
    else if scope == UNKNOWN:
        dataIssues.add("APPROVAL_CONTEXT_INCOMPLETE")

    if sensitive:
        risk += 25
        reasons.add("SENSITIVE_OPERATION")

    rarity = NOT_EVALUATED
    if baseline.support == SUFFICIENT and event.fingerprint is known:
        rarity = baseline.rarity(event.fingerprint)
        if rarity >= configuredRarityThreshold:
            risk += 15
            reasons.add("RARE_FOR_PEER_CONTEXT")

    if event.asset_tier == CRITICAL and risk > 0:
        risk += 10
        reasons.add("CRITICAL_ASSET")

    policyViolation = (scope == MISMATCH)
    behavioralCandidate = sensitive
        and (rarity is evaluated)
        and (rarity >= configuredRarityThreshold)

    return {
        alert: policyViolation or behavioralCandidate,
        risk: min(risk, 100),
        reasons: reasons,
        dataIssues: dataIssues,
        scope: scope,
        ruleVersion: "demo-1"
    }
```

Several points are deliberately kept distinct:

- Scope violations can alert even when the command is not rare.
- Insufficient baseline samples skip rarity calculation rather than setting rarity to 0.
- `UNKNOWN` is never converted into `MATCH`.
- A critical asset label does not generate alerts without behavioral signals.
- `risk` serves prioritization in the illustrative model; alerting is a separate condition.
- Logic does not block commands on its own. Pre-execution blocking requires an enforcement point and separate policy.

In real deployments, `compareApproval` must use the approval version active when the event occurred. Do not use a ticket edited or extended afterward to retroactively legitimize behavior prior to the change.

### Minimal test dataset

Assume `configuredRarityThreshold` is set and all required inputs are present unless the table specifies otherwise.

| Case | Key facts | Expected outcome |
| --- | --- | --- |
| A | Read status, valid approval, not rare, standard asset | No behavioral alert |
| B | Modify permissions, out of scope, critical asset, not rare | Alert; score 75; violation and sensitive-operation reasons |
| C | Data export approved within scope, rare, critical asset | Behavioral candidate alert; score 50; violation not yet concluded |
| D | Unsupported parser, missing target so scope undetermined | Data issue present; insufficient grounds to conclude scope match |
| E | Modify permissions out of scope, insufficient baseline samples, standard asset | Alert; score 65; no rarity score needed |
| F | Out-of-scope operation requested yet execution failed | May still alert violation; content notes failed attempt |

Add tests right around expiration boundaries. With `[02:00, 02:30)`, a trusted event at 02:30 is no longer inside the window. If source clocks have significant skew, results must reflect uncertainty rather than delivering false precision.

## 11. Late, duplicate, and out-of-order data

Sequence detection relies on `event_time`, while monitoring latency via `ingest_time`. Two events arriving later did not necessarily occur later.

An operational pattern:

1. Deduplicate by appropriate source identifiers.
2. Place events into correlation state keyed by session and asset.
3. Wait within allowed latency tolerances per source characteristics.
4. When supplemental data arrives, update alerts or emit a linked update.
5. Upon state-retention expiration, close the window; overly late events follow defined supplemental workflows.

Watermarks are system estimates that most events before a point have arrived, not absolute guarantees no late data remains. Trade off detection latency against sequence completeness.

Do not delay all alerts waiting for correlation to complete. Clear policy violations can be alerted early, with evidence appended later. Nor should dozens of independent alerts be fired for one sequence when one case can be updated using a stable key.

When auditing drops mid-session, flag the missing interval. "No data-export events seen in that interval" differs from "proven no data export occurred."

## 12. Designing alerts operators can act on

A good alert states behavior, context, evidence, and unknowns. Example:

```yaml
alert_id: pam-ca-0042
title: Permission change outside read-only session scope
rule_id: PAM-CMD-SCOPE-01
rule_version: demo-1
session_id: pam-session-023
request_id: CHG-2048
actor_id: engineer-17
privileged_account: ops-admin
asset_id: db-prod-02
event_time: "2026-01-15T02:11:00Z"
observed_operation: identity.permission.change
observed_result: SUCCESS
approval_match: MISMATCH
risk_score: 75
telemetry_confidence: HIGH
reasons:
  - Granted scope permits only reading status and operational logs
  - Source event recorded a permission-change operation
  - Asset is classified critical
evidence:
  - event_id: evt-0104
    source_ref: endpoint-audit/host02-7781
unknowns:
  - Impact scope of the change not yet determined
recommended_next_step: Cross-check change audit and verify with session manager
```

Do not place credentials, tokens, or full customer data contents into alerts. Provide controlled links to protected raw evidence.

Alerts should contain rule version, baseline version, and scope snapshot used for evaluation. This lets investigators explain why an event was flagged at that time, even if policies or history have since changed.

## 13. Investigation and response by evidence level

### 13.1. Analysis sequence

Start with data quality before concluding behavior:

1. Check source identifiers, timing, collection scope, and potential duplicates.
2. Verify requester, execution account, and session linkage.
3. Read approvals active at behavior time, including valid scope changes.
4. Reconcile requested operations against outcome evidence.
5. Inspect preceding and following events in the same context.
6. Determine impact, decide response, and record handling rationale.

A command failing due to insufficient privileges may prove least privilege prevented impact, yet still raises the question of why an out-of-scope operation was attempted. Do not close alerts merely because exit code was non-zero.

### 13.2. Tiered responses

| Verified condition | Appropriate configurable response |
| --- | --- |
| Rarity alone, no clear violation yet | Record, enrich context, route to investigation |
| Sensitive behavior needing actor verification | Require step-up authentication at supporting points or continued approval |
| Policy violation with sufficient evidence and authorized workflow | Restrict operations or terminate session at appropriate enforcement point |
| Signs of credential exposure or account compromise | Execute revocation, credential rotation, and related session/token handling workflows |
| Telemetry lost or untrusted | Monitoring-health alert; apply organization-approved access continuity policy |

Do not equate terminating a PAM session with stopping all processes or revoking all tokens on target systems. Nor equate changing a password with invalidating all authenticated sessions. Actual effectiveness of each measure must be verified across relevant systems.

For service accounts, credential rotation must coordinate with secret distribution mechanisms and dependent workloads to avoid operational outages. For break-glass, response paths must preserve system recovery capabilities per designed procedures.

Automated responses must have an owner, scope, trigger conditions, and recovery procedures. A single anomaly score should not become a default reason to kill a critical production job.

## 14. Reducing false alerts while preserving detection capability

### 14.1. Time-bounded and specifically scoped exceptions

An exception for a new tool rollout should bind to:

- Specific subject or workload.
- Permitted asset or asset group.
- Behavior type and purpose.
- Start and expiration timestamps.
- Accountable owner and related change request.

Avoid exceptions like "ignore all commands from admin accounts." A valid command during one maintenance window is not automatically valid across all assets and future times.

Exceptions can tune alert generation or routing without deleting source evidence. Other signals outside exception scope must still be evaluated.

### 14.2. Separating environment changes from dangerous behavioral shifts

New OS deployments, pipelines, or tools can shift fingerprints en masse. Reconcile against release schedules and change distribution across asset groups.

If only one account shows new behavior on an identity-management host outside rollout windows, that context differs from hundreds of hosts receiving standard tooling via an approved pipeline.

### 14.3. Learning from investigation outcomes

Assign sufficiently specific labels, such as:

- Confirmed violation.
- Legitimate activity within granted scope.
- Command misclassification.
- Incomplete approval data.
- Insufficient evidence to conclude.

Do not lump every closed alert into "false positive." An alert may accurately reflect an anomaly yet confirm legitimate activity; or be well-founded yet lack enough data to determine impact.

## 15. Protecting command data and evidence

Command lines can contain passwords, tokens, connection strings, customer names, or business data. The monitoring system itself can become a concentration point for sensitive data if collected and displayed without control.

Design for:

- Redacting sensitive data before entering general search indices or notifications.
- Separate authorization for raw records, redacted records, and evidence exports.
- Auditing access, decryption, or downloads of records.
- Retention policies aligned to each data class and investigative purpose.
- Encryption and integrity controls across collection streams and evidence stores.
- Separating asset operators from permission to alter or delete their own evidence.

Never use plain hashes as absolute anonymization for values with small guessable domains. If stable linkage is needed while limiting data exposure, choose appropriate mechanisms and govern keys, access rights, and retention periods.

When displaying commands in investigation UIs, treat content as untrusted data: encode output for display context, handle control characters, and prevent view or search buttons from accidentally executing commands. Sample commands in alerts must also never become directly runnable actions.

## 16. Evaluating detection effectiveness

Measure both analytical quality and collection health.

| Metric group | Example | Meaning |
| --- | --- | --- |
| Coverage | Share of critical assets with active audit sources | Shows what scope is genuinely observed |
| Completeness | Share of events missing identity, session, or target | Shows ability to explain behavior |
| Latency | Time from event occurrence to alert creation, by percentile | Shows response speed and late-data impact |
| Alert quality | Share of investigated alerts yielding useful conclusions | Shows proportion of valuable triage load |
| Detection capability | Share of test scenarios producing expected signals | Evaluated on labeled sets with known scope |
| Operational | Alerts per 100 peer sessions, handling time | Tracks load and changes as usage scales |

When using precision, define "true positive" per goal: policy violation or compromise incident. Different goals have different denominators and labeling rules.

Recall can only be computed against a known positive behavior set within evaluation scope. Total missed incidents cannot be inferred solely from production alert lists.

When evaluating baselines, split data temporally to avoid using future information to predict the past. Event replay must use matching policy versions, baselines, and approval data; using current state fails to reproduce historical decisions accurately.

Evaluate human accounts, service accounts, production, and labs separately. An aggregate number can conceal a group suffering high false alerts or large blind spots.

## 17. Practical lab with simulated data

You do not need to run privileged commands to complete this exercise. Build a synthetic event table or process in memory.

### Step 1 — Define context

Prepare two asset classes, two subject types, and one read-only request:

- `db-prod-02`: critical asset.
- `app-lab-01`: test asset.
- `engineer-17`: human account.
- `svc-backup`: workload allowed only automated tasks.
- `CHG-2048`: read-only status and logs on `db-prod-02`, from 02:00 to before 02:30 UTC.

### Step 2 — Generate event set

The dataset must include at least:

1. One normal in-scope operation.
2. One out-of-scope permission change.
3. One novel operation with full separate approval.
4. One denied attempt at a sensitive operation.
5. One event with unsupported parser syntax.
6. One late-arriving record.
7. One duplicate resend sharing the same source identifier.
8. One interactive session of `svc-backup` violating session-type policy.

Each event needs sufficient data to distinguish which conclusions are supported and which cannot yet be made. Never fabricate `SUCCESS` for events lacking outcomes.

### Step 3 — Run detection

Reconcile approvals per dimension, calculate rarity only when baselines have sufficient samples, and group linked events into the same case.

Let the late-arriving record supplement the created sequence. Route the duplicate record through deduplication without increasing execution counts. Two events with identical commands yet different execution identifiers must still remain two distinct observations.

### Step 4 — Verify outcomes

Output must demonstrate:

- Out-of-scope permission changes are detected even if not rare.
- Newly authorized behavior is not automatically concluded a violation.
- Failed attempts are not described as successful changes.
- Unsupported parsers surface data-quality issues.
- Missing approvals do not turn into valid approvals.
- Late data can enrich cases while staying traceable.
- Duplicate data does not falsely inflate command velocity or sequence scores.
- Service account session-type violations carry their own reason, independent of command names.

Lab deliverables include event schema, scope definition, detection logic, expected-results table, and one alert with evidence references. Never place real secrets or production records into training data.

## 18. Common mistakes

| Mistake | Consequence | Design fix |
| --- | --- | --- |
| Rare commands always treated as malicious | Alerts pile up on new tasks or new staff | Combine approvals, roles, and peer groups |
| Searching only suspicious tool names | Ignores parameters and resources; many false alerts | Analyze semantics and observed effects |
| Trusting every operation inside an approved session | Misses scope creep after session entry | Check each behavior against privileges and purpose |
| Using substrings to determine granted scope | Confuses target objects, syntax, or intent | Use structured scope and appropriate parsers |
| Command appearing in recording means it succeeded | Misjudges impact | Separate request, execution, and outcome |
| Missing logs treated as no anomalies | Creates false sense of security | Monitor data health and flag visibility gaps |
| Learning baselines from all new data | Repeated improper behavior becomes normal | Govern updates, investigation labels, and baseline versions |
| Grouping sequences solely by temporal proximity | Misattributes across multiple tasks | Join sessions, processes, identities, and assets |
| High scores auto-kill every session | Can cause unintended outages | Define responses by evidence and enforcement points |
| Putting raw commands into broad notifications | Exposes secrets or business data | Redact data and control evidence access |

## 19. Key takeaways

Anomalous command detection in PAM must place operations in the context of identity, effective privilege, asset, purpose, and granted timeframe. Rarity surfaces what deserves review; policy defines what is permitted; target-platform evidence establishes what actually happened.

A useful mechanism must detect familiar violations, recognize novel behaviors, and honestly represent what telemetry has not yet observed. Alerts must be explainable, traceable, and support responses proportional to evidence strength.

Least privilege, JIT/JEA, vaults, and credential rotation limit or remediate risk. Command analytics adds visibility into how special privileges are used within each session, allowing organizations to audit usage and preserve evidence for investigation and compliance.
