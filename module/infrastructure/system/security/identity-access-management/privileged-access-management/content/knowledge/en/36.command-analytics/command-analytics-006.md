# Heuristic analysis in privileged command analysis

## 1. Objectives and scope

In Privileged Access Management (PAM), a validly authenticated session can still contain behavior outside its approved purpose. Administrators may use the wrong account, perform operations beyond ticket scope, or run a legitimate tool in a risky manner. Compromised accounts may also pass through the exact PAM gateway and use familiar commands.

**Heuristic analysis** evaluates behavior using pragmatic indicators and inference rules. Rather than asking only "is this command on a denylist?", the system also asks: who ran the command, on which resource, at what time, for what purpose, following which operations, and what evidence confirms impact?

This lesson belongs to the Command analytics chapter, focusing on designing heuristics for privileged administrative activity, service accounts, and sensitive infrastructure. This approach supports privilege inventory, least privilege, JIT/JEA, session monitoring, and evidence retention. It does not replace those access control mechanisms.

After this lesson, learners can:

- Distinguish heuristics from keyword matching, authorization policies, and machine learning models.
- Turn discrete indicators into rules with explicit applicability conditions, evidence, and limitations.
- Design explainable scoring that avoids double counting and handles missing data.
- Interpret an alert by risk level, confidence, and execution status.
- Tune alerts based on operational feedback while preserving sufficient audit trails.

Field names, rule IDs, weights, and thresholds in this lesson are illustrative models. They are not default configurations or feature commitments of any specific PAM product.

## 2. What questions does a heuristic answer?

### 2.1. From a command sequence to a grounded hypothesis

Suppose an administrator opens a JIT session to check service status. Within the session, the system observes three groups of activity:

1. Checking processes and service status.
2. Requesting a change to a monitoring setting outside ticket scope.
3. An outbound connection appearing from the target host to a network destination unrecorded in the work record.

Keyword matching might ignore the first group or alert overly broadly on the second. Heuristics combine context to form a hypothesis: "the service-check session shows signs of exceeding purpose and weakening monitoring, alongside network activity requiring verification."

This hypothesis does not yet prove compromise or data exfiltration. It helps on-call responders prioritize investigation and know which evidence to verify next.

### 2.2. Distinguishing related mechanisms

| Mechanism | Key question | Typical output | Limitations to remember |
|---|---|---|---|
| Access policy | Is the subject allowed to perform the operation? | Allow, deny, require approval | Having privilege does not mean valid intent |
| Pattern or signature matching | Does the string or structure match a known pattern? | Match or no match | Easily loses context if matching text alone |
| Heuristic analysis | Is this set of indicators suspicious in the current situation? | Alert reasons, priority score, evidence | Depends on assumptions, data, and tuning |
| Statistical anomaly detection | How far does behavior deviate from baseline? | Deviation or anomaly level | Unusual behavior can still be legitimate |
| Machine learning model | How does the model score the input sample? | Label, score, or ranking | Requires separate data governance and evaluation |

Mechanisms can work together. A heuristic can use structured command matches or anomaly signals as inputs. Heuristics do not require machine learning.

A JEA-style privilege-limiting rule must enforce according to approved policy. A low heuristic score does not grant extra privileges and must never override an access denial decision.

## 3. Unit of analysis and input data

### 3.1. Choose the unit before writing rules

There are at least three units of analysis:

- **Event:** a command request, a process execution, or a policy decision.
- **Behavior window:** related events within a defined time period.
- **Session or task:** all activity tied to a PAM session, JIT grant, or automated job.

Event-level rules should not silently become account-wide rules. One person may have multiple concurrent sessions; a service account may also serve multiple workloads. Merging all activity by account name easily fabricates a sequence of behaviors that never occurred in the same task.

Correlation keys should prefer session ID, task ID, target host, and process identifiers when available. When inferred keys must be used, alerts must express the uncertainty of joining events.

### 3.2. Minimal event model

A normalized event can be described as follows:

```json
{
  "eventId": "evt-481",
  "eventTime": "2026-11-20T03:12:00Z",
  "ingestTime": "2026-11-20T03:12:02Z",
  "sessionId": "pam-session-042",
  "actorId": "user-ops-17",
  "privilegedAccountId": "svc-admin-09",
  "targetId": "production-node-07",
  "targetTier": "critical",
  "ticketId": "CHG-DEMO-42",
  "jitGrantId": "jit-grant-042",
  "observationStage": "execution_observed",
  "command": {
    "executable": "systemctl",
    "argumentsRedacted": ["status", "orders.service"],
    "parseQuality": "structured",
    "semanticAction": "service.status.read"
  },
  "execution": {
    "exitCode": 0,
    "outcome": "observed"
  },
  "telemetry": {
    "source": "endpoint-process",
    "coverage": "available"
  }
}
```

This is purely a teaching schema. A PAM source may not supply all these fields. Missing fields are not a reason to infer values from an account name or a similar text string.

Distinguish between:

- Logged-in actor versus privileged account used.
- Jump/bastion host versus host actually executing the command.
- Entered command versus observed process.
- Policy-denied request versus executed operation.
- Process exiting cleanly versus business state changing as intended.

### 3.3. Supplemental sources that change interpretation

| Source | Supplemental information | What should not be inferred |
|---|---|---|
| PAM session metadata | Subject, target host, approvals, session recording | An approved session does not mean every command fits purpose |
| Ticketing system | Scope, timeframe, approved tasks | Ticket existence does not prove matching content |
| JIT/JEA | Grant duration, role, allowed operation set | Having a grant does not prove all changes are approved |
| Endpoint audit | Processes, process trees, some execution states | Absence of events may result from missing telemetry |
| Service or application audit | Object changes, business outcomes | Must verify relationship to the exact session |
| Network metadata | Connection destination, timing, volume | A connection does not prove data contents were leaked |
| Operational schedule | Maintenance windows, batch jobs, time zones | After-hours does not automatically mean unauthorized |

Context quality is part of the analysis output. An alert missing a ticket should state "approval scope not yet evaluated," rather than labeling it "out of scope."

## 4. Normalizing commands without losing meaning

### 4.1. Why simple text matching easily fails

A tool name can appear in help output, printed text, or search command arguments. Commands can also run via shells, scripts, wrappers, aliases, or orchestration tools. The same string shown in a terminal does not necessarily represent the same executed action.

For example, reading service status and modifying service configuration may use the same executable. If a rule inspects only the executable name, the system conflates diagnostic tasks with state-changing tasks.

Conversely, permission changes can be performed through multiple tools. Searching for only one command name misses the same action in another form.

### 4.2. Three representation layers

Maintain relationships across three layers:

1. **Raw evidence:** record with provenance, timestamps, and appropriate access policies.
2. **Syntactic representation:** executable, arguments, shell operators, target scope, and parse quality.
3. **Inferred semantics:** status read, permission change, account management, monitoring change, data transfer, or unknown action.

Do not use the analyzer itself to execute command strings. Do not pass untrusted strings into a shell to "decode" or test them. Analysis must treat data as data, with size, depth, and time limits.

A terminal record might show only a script invocation without showing individual commands inside the script. In that case, the right conclusion is limited observation scope; do not assign detailed semantics without evidence.

### 4.3. Protecting sensitive data

Arguments, paths, and command outputs can contain credentials or personal data. Analysis workflows should:

- Prefer collecting only fields required for the use case.
- Redact or remove secrets before placing them into general search indices.
- Use references to protected evidence rather than copying full output into alerts.
- Control read access, retention, and retrieval of sensitive records.
- Retain resource identifiers needed for investigation without attaching secret contents.

If policy requires keeping raw evidence, storage requires a separate vault/store with strict controls. Do not broaden secret collection merely for heuristic convenience.

## 5. Designing an operable heuristic

A useful heuristic has more than "if A then alert B." It needs an explicit contract.

| Component | Content to define |
|---|---|
| Objective | Behavior or risk to detect |
| Unit | Event, window, or session |
| Applicability conditions | Resource group, account type, operation stage |
| Required data | Fields and sources needed to reach a conclusion |
| Hit condition | Specific expression or event sequence |
| Exceptions | Scope, approver, and expiration |
| Evidence | Event ID, source, time, related references |
| Weight and group | Score contribution and double-count prevention |
| Limitations | What the rule has not proven |
| Action | Create alert, enrich context, investigate, or approved response |
| Governance | Owner, version, review date, and rollback plan |

### 5.1. Four evaluation states

Each rule should return one of four states:

- **HIT:** sufficient data and condition matched.
- **MISS:** sufficient data, rule applies, but did not match.
- **UNKNOWN:** missing data or insufficient parse quality.
- **NOT_APPLICABLE:** outside the rule's applicability scope.

Example for "operation outside approved window":

- Valid event time, approved schedule, and valid timezone conversion: can be `HIT` or `MISS`.
- Unable to load schedule: `UNKNOWN`.
- Task does not use this schedule type and has another defined approval type: `NOT_APPLICABLE`.

`UNKNOWN` must not be forced into `MISS`. If all rules return `UNKNOWN`, a score of 0 still does not mean the session is safe.

### 5.2. Distinguishing risk indicators from telemetry errors

Lost PAM records or audit source disruptions can be integration issues. They can also occur near monitoring-weakening behavior. The two situations need separate handling tracks.

A rule "audit modification request observed" relies on a specific event. A rule "telemetry not received within expected time" relies on coverage and source health. Do not use log absence alone to conclude someone disabled auditing.

You can emit a separate monitoring-health alert and link it to relevant sessions. Raise behavioral suspicion only when corroborating data exists.

## 6. Illustrative indicator catalog

The table below describes a hypothetical rule set. Weights are used consistently across this lesson's examples to illustrate coherence, not numbers calibrated for production environments.

| ID | Indicator | Score group | Weight | Key evidence |
|---|---|---|---:|---|
| H1 | Actor accesses privileged host never worked on in sufficient-coverage history | `context` | 10 | Actor, target host, history, and data scope |
| H2 | Operation occurs outside approved window | `context` | 10 | Event time and approved window with timezone |
| H3 | Understood action is outside approved work scope | `intent` | 25 | Semantic action and structured approval scope |
| H4 | Sensitive operation on especially critical object | `command` | 20 | Operation type, object, and criticality level |
| H5 | Request observed to weaken monitoring or protective controls | `control` | 30 | Operation event plus blocked or executed status |
| H6 | Sequence of staging, data collection, and related outbound transfer | `sequence` | 25 | Ordering, correlation keys, and data from relevant sources |
| H7 | Connection to destination not approved for current task | `egress` | 20 | Flow metadata, session mapping, and allowed destination list |
| H8 | Modifying operation rate spikes compared to peer tasks | `volume` | 10 | Measurement window and appropriate peer group |

### 6.1. Clarifications for each indicator

**H1 is not "first time = bad."** Newly assigned staff or a newly commissioned host can trigger this indicator. If history retains only one day due to storage failure, there is insufficient basis to call the target host new to the actor.

**H3 requires understanding approval content.** An overly broad free-text ticket description may be insufficient to automatically conclude out-of-scope action. When scope is unstandardized or conflicting, the rule returns `UNKNOWN` and shifts verification to investigation.

**H4 needs semantics and target object.** Reading routine metadata differs from modifying privileges on administrative accounts or credential vaults. Do not take a word appearing in output as evidence of a modification operation.

**H5 must specify the stage.** A policy-blocked request may still require investigating intent or operator error. However, alerts must never say controls were disabled when evidence shows only a denied request.

**H6 is not matching three random keywords.** Events must be linked by session or task, resource, and time. Log lag, two parallel sessions, or background processes can fabricate false chains if joined wrongly.

**H7 does not prove data exfiltration.** An unapproved network destination needs checking; it could be a new backup system or an unupdated dependency. Concluding data transfer requires appropriate evidence of actual activity.

**H8 must compare matching work types.** A credential-rotation batch job differs from a manual support session. High frequency from a legitimate job should not be compared against an interactive user baseline.

## 7. Scoring while preserving explainability

### 7.1. Priority scores are not probabilities

Weighted summation helps queue triage. A score of 85 must not be interpreted as an "85% probability of compromise" unless a dedicated probability calibration process proves that.

In the illustrative model:

```text
group_score = min(group_cap, sum of weights of independent HITs in group)
window_score = min(100, sum of group_scores)
```

The `context` group has a cap of 15; other groups have caps equal to their corresponding rule weights in the table. Thus H1 and H2 hitting together contribute 15 instead of 20.

Each rule contributes only once within an evaluation window. Multiple events triggering the same rule should be retained as evidence without multiplying the score. If frequency is a needed signal, place it in a dedicated volume rule.

### 7.2. Preventing inflated scores

There are two types of duplication to handle:

1. **Event duplication:** one action resent by a source or copied by multiple collectors.
2. **Inference duplication:** one action described by multiple rules under different names.

Event IDs, source IDs, and stable keys handle the first type. Group caps and mutually exclusive contribution rules handle the second type.

For example, a request to change monitoring settings might simultaneously satisfy H4 and H5. If both describe the same action, this rule set keeps only the stronger contribution, namely H5. H4 may still be recorded as a supplemental reason without adding 20 points for the same evidence.

H6 might also use the same network event as H7. If the sequence score already includes egress risk, a double-count prevention convention is needed for that evidence. Rules in different groups should not be assumed independent by default.

### 7.3. Illustrative thresholds

| Score | Illustrative priority | Initial handling direction |
|---:|---|---|
| 0–19 | Low | Retain evaluation result; review data gaps separately |
| 20–39 | Medium | Enrich context or review via queue |
| 40–69 | High | Generate alert needing prompt investigation |
| 70–100 | Very high | Escalate to responder, inspect evidence, and select appropriate response |

Thresholds are not automatic session-termination decisions. A mandatory policy rule may block an operation even when the score is very low. Conversely, a high-score alert with uncertain data may require verification before intervention.

### 7.4. Confidence is a separate axis

Risk score and confidence must be presented separately:

- **Data coverage:** are sufficient sources and timeframes available for the rules used?
- **Parse quality:** do we know the real operation or only an unreliably parsed terminal string?
- **Correlation quality:** are there direct join keys or only time-based inference?
- **Confirmation level:** was the action requested, executed, or confirmed to change state?

Confidence does not need to be forced into a single number. A label with rationale such as "medium: connection mapped to session based on timing and target host" is usually more actionable than an unexplained number.

## 8. Time sequences and analysis windows

Sequence heuristics must define both relationships and timing.

Hypothetical example:

```text
A: staging operation observed involving a sensitive dataset
B: collection activity observed for that dataset
C: outbound transfer activity observed linked to the same task

Conditions:
- A occurs before B, B occurs before C by event time.
- Full sequence falls within the example's 15-minute window.
- Same task or verified process relationship.
- Compatible data scope and target host.
- Not part of a corresponding approved workflow.
```

The 15-minute mark is an illustrative choice, not a universal standard. A backup task may take longer; an interactive incident may unfold faster.

### 8.1. Event time differs from ingest time

If event B reaches the collection system before A due to network delay, ingest order does not reflect actual order. You must:

- Use event time alongside clock-synchronization quality metadata.
- Allow a late-event buffer suited to the source.
- Mark results provisional if the window has not stabilized.
- Update alert versions when late events change conclusions.
- Retain trails of previous evaluations so responders understand why scores changed.

If clocks are not reliable enough to confirm A preceded B, do not assert the full sequence. Emit a weaker hypothesis and state limitations explicitly.

### 8.2. Behavior crossing window boundaries

Fixed windows easily miss sequences spanning two sides of a time boundary. Sliding windows or per-session state reduce this issue, but require bounds on memory, state retention, and handling of very long sessions.

Closing a window also does not mean deleting evidence. Evaluation data and audit-retention data have distinct lifecycles and must be managed separately.

## 9. Evaluation flow and pseudocode

An operational flow may include:

```text
Ingest events
  -> validate sources and deduplicate resent records
  -> normalize, redact sensitive data, record parse quality
  -> attach privilege, ticket, resource, and task context
  -> evaluate HIT / MISS / UNKNOWN / NOT_APPLICABLE
  -> prevent double counting, compute score and confidence
  -> create or update alerts with evidence
  -> responder or approved playbook handles
  -> feedback supports tuning and auditing
```

The following pseudocode illustrates result organization; it is not a complete command analysis engine.

```text
evaluate(window, ruleSetVersion, contextSnapshot):
    events = deduplicate(window.events)
    facts = normalizeWithoutExecution(events)
    results = []

    for rule in loadRules(ruleSetVersion):
        if not rule.applies(facts, contextSnapshot):
            results.add(rule.result(NOT_APPLICABLE))
            continue

        if not rule.hasRequiredInputs(facts, contextSnapshot):
            results.add(rule.result(UNKNOWN, reason = "missing inputs"))
            continue

        result = rule.evaluate(facts, contextSnapshot)
        results.add(result)  // includes state, evidence IDs, and limitations

    hits = uniqueRuleHits(results)
    contributions = resolveOverlappingEvidence(hits)
    groupScores = sumWithGroupCaps(contributions)
    score = min(100, sum(groupScores))
    confidence = describeConfidence(facts, results, contextSnapshot)

    return assessment(
        score = score,
        confidence = confidence,
        reasons = results,
        telemetryGaps = collectUnknownReasons(results),
        evidenceRefs = collectEvidenceReferences(results),
        ruleSetVersion = ruleSetVersion,
        contextVersion = contextSnapshot.version
    )
```

Key implementation requirements:

- The same dataset, rule version, and context snapshot must yield reproducible results.
- Resending the same event must not inadvertently generate extra scores or new alerts.
- Bound input sizes, analysis depth, and per-session state.
- A failing source must emit a quality indicator, not silently convert all rules to `MISS`.
- Record which rules ran and which could not run.
- Separate analytical outcomes from response actions to govern intervention authority independently.

## 10. Scoring example and alert interpretation

### 10.1. Context

A JIT session on a production host was approved to inspect service status. The approved window has ended, yet the session remains active due to a mismatch between provisioning and session-termination mechanisms.

The system observes:

- Operation time outside window: H2 hits, 10 points.
- Monitoring change request outside approved action set: H3 hits, 25 points.
- Endpoint records monitoring control change request: H5 hits, 30 points.
- Flow metadata firmly joined to the task shows connection to an unapproved destination: H7 hits, 20 points.
- No evidence yet of a complete data-collection sequence: H6 receives no points.

Assuming evidence suffices to evaluate the above rules and H3 has an explicit approval scope, the total score is:

```text
context: H2 = 10
intent:  H3 = 25
control: H5 = 30
egress:  H7 = 20

Total = 85/100
```

If H4 also hits for the same monitoring change request, its contribution is excluded due to action overlap with H5. The score remains 85.

H6 could be `UNKNOWN` if telemetry needed to evaluate sequences is missing. If sufficient data exists and no matching sequence occurred, H6 is `MISS`. Simply adding zero points does not itself distinguish these two states.

### 10.2. What conclusions are permitted?

The alert can state:

> Session has priority score 85 under the illustrative rule set. Indicators include out-of-window operation, out-of-scope work request, request affecting monitoring, and connection to an unapproved destination. Actual monitoring status and connection purpose require verification.

It should not state:

> Attacker disabled monitoring and exfiltrated data.

The second sentence goes beyond the evidence. Observing a request does not prove a change succeeded; a connection does not prove content was transferred.

### 10.3. What if data is missing?

If the ticket cannot be retrieved, H3 becomes `UNKNOWN`. If the flow cannot be firmly joined to the task, H7 also lacks grounds to `HIT`. The score might drop to 40 from H2 and H5, yet the output must include the data gaps.

Do not automatically downgrade handling priority solely because the score dropped from lost telemetry. Urgent investigation may still be needed based on H5, resource criticality, and monitoring disruption. That is an explainable operational decision, not altering scores to hide missing data.

## 11. From alerts to PAM response

Heuristics are valuable when supporting clear decisions.

### 11.1. Contents of a useful alert

An alert should contain:

- Actor, privileged account, session or task, and target host.
- Score, priority level, and confidence rationale.
- Triggered rules, execution status, and relevant `UNKNOWN` rules.
- Ticket, JIT grant, approval window, and context version.
- Brief timeline with evidence references.
- Conclusion limitations and next verification steps.
- Rule-set version, evaluation time, and assigned responder or system.

An evidence hash can assist integrity verification, but by itself does not prove initial collected data was complete or from the right source. Access governance, record provenance, clock synchronization, and handling history are all needed.

### 11.2. Choosing responses by impact

Responses may include requesting purpose confirmation, switching to live monitoring, requiring additional approval, pausing an operation, or terminating the session per approved playbook.

Before terminating a session, evaluate operational impact: is this an interactive user or a service account; is the task holding transactions or performing recovery; is there a controlled fallback access path?

For service accounts, immediately revoking privileges or rotating credentials can impact multiple workloads. Decisions must consider dependency scope, service-continuity plans, and actual urgency.

If grounds exist that a credential was exposed, vault and credential-rotation workflows are part of the response. A standalone heuristic does not by itself prove a credential was exposed.

### 11.3. Connecting to least privilege and JIT/JEA

Feedback from analysis can indicate that:

- A role grants too many privileges compared to routine work.
- JIT grants outlast work windows.
- A JEA command set or endpoint needs narrowing.
- Shared accounts make accountability insufficiently clear.
- Unstructured tickets make scope evaluation difficult.

These findings support improving privilege design. Never automatically strip privileges simply because a user rarely used them during a short observation window; consider duties, operational cycles, and contingency scenarios.

## 12. Tuning to reduce noise without creating blind spots

### 12.1. Common sources of false alerts

| Legitimate scenario | Why it easily triggers heuristics | Improvement approach |
|---|---|---|
| Rollout across many new hosts | H1 and H8 spike | Add rollout scope, account type, and task ID |
| Backups to new infrastructure | H6 or H7 triggers | Approve specific destination, schedule, and task flow |
| After-hours incident response | H2 and H3 may trigger | Record time-bounded emergency approval mechanism |
| Monitoring system maintenance | H5 triggers | Reconcile change scope and confirm restoration |
| Bulk credential rotation | H8 spikes sharply | Compare against jobs of the same type instead of manual sessions |

Do not solve noise by exempting all administrative accounts or ignoring every session with a ticket. Broad exemptions remove detection for the exact behaviors needing monitoring.

An exception should specify actor or workload, resource set, action type, time window, approval reference, owner, and expiration date. Upon expiration, the system returns to normal evaluation.

### 12.2. Workflow to operationalize rules

A suitable sequence:

1. Write hypothesis and define required data.
2. Run on authorized historical data.
3. Test legitimate scenarios, suspicious scenarios, and missing-data scenarios.
4. Run in observe-only mode to measure alert volume.
5. Tune conditions and time-bounded exceptions.
6. Route to triage queues with explicit playbooks.
7. Add automated responses only when evidence, impact, and approval authority fit.
8. Monitor post-change and maintain rollback options.

Do not merely raise thresholds to reach a desired alert count. That approach can dull sensitivity to rare yet severe behaviors. Fix noise causes, event grouping, and context quality first.

### 12.3. Measuring effectiveness properly

You can track:

- Alerts per thousand sessions or tasks, broken down by work group.
- Percentage of investigated alerts yielding useful outcomes, with explicit label definitions.
- Time from event to alert and from alert to responder pickup.
- `UNKNOWN` rate and data coverage by source.
- Duplicate alert rate, active exceptions, and overdue exceptions.
- Detection capability across tested scenarios within observation scope.
- Impact of responses on legitimate operations.

If 30 out of 100 investigated alerts are confirmed as actionable behavior, precision under that label definition is 30%. Uninvestigated alerts must not automatically be counted as false positives.

Recall of all bad behavior cannot be inferred solely from existing alert counts. Estimating it requires labeled scenario sets or soundly grounded evaluation methods; undetected incidents by definition never appear in queues.

## 13. Practical lab with synthetic data

This lab requires only descriptive data. There is no need to run commands altering real systems.

### 13.1. Prepare three sessions

**Session A — valid inspection**

- Actor holds a JIT grant within the exact window.
- Runs service status read operations within ticket scope.
- No sensitive changes or unusual network activity per complete-coverage sources.

Expected: applicable rules with sufficient data return `MISS`; out-of-scope rules return `NOT_APPLICABLE`. A score of 0 does not replace telemetry health checks.

**Session B — multiple combined signals**

- Use the context and evidence from the 85-point example.
- Contains monitoring change request and unapproved connection.
- Keep request, execution, and impact confirmation states distinct.

Expected: H2, H3, H5, and H7 hit; score 85. If H4 uses the same action as H5, H4 adds nothing. Alerts do not conclude data transfer without evidence.

**Session C — missing context**

- Event exists requesting a monitoring change.
- Ticket cannot be retrieved.
- Insufficient network data to join activity to the session.

Expected: H5 may `HIT` if evidence meets conditions; H3 and H7 are `UNKNOWN`. Output must record data gaps rather than describing the session as safe.

### 13.2. Test evaluation resilience

Modify data sequentially:

1. Resend the same event ID three times: scores and alert counts must not increase due to resent duplicates.
2. Send events in reversed ingest order: sequences are evaluated using event time and chosen latency limits.
3. Add a parallel session by the same actor: must not be wrongly merged into one behavior sequence.
4. Trigger both H1 and H2: the `context` group contributes at most 15.
5. Set a narrow exception for the exact maintenance task, then expire it: verify both validity window and return to evaluation.
6. Flip one request to `policy_denied`: alert must reflect the operation was blocked, assigning no actual impact.
7. Drop the audit source: display coverage issue without inferring monitoring was disabled.

Lab deliverables should include a rule-results table, score contributions, `UNKNOWN` reasons, timeline, and alert description. The goal is enabling someone else to reproduce conclusions from the exact same data.

## 14. Design mistakes to avoid

- **Using command name as final conclusion:** ignores arguments, target, and execution state.
- **Using account as sole correlation key:** merges activity across multiple people or workloads.
- **Adding points per log record:** lets resent sources and repeated operations inflate false risk.
- **Treating missing data as absence of behavior:** turns lost telemetry into "clean" outcomes.
- **Creating non-expiring exceptions:** preserves blind spots longer than operational need.
- **Equating alerts with compromise proof:** causes overreactive playbook responses.
- **Storing all output for investigative convenience:** increases exposure risk of secrets and sensitive data.
- **Auto-intervening based solely on score:** ignores confidence, policy, and service impact.
- **Omitting rule versions:** cannot explain why the same session previously had a different score.
- **Measuring only alert count:** cannot tell whether the system became more useful or merely quieter.

## 15. Operational principles

Heuristic analysis in PAM turns command events into contextualized, explainable assessments with clear limitations. Quality lies not in creating vast numbers of rules, but in identifying actions accurately, joining tasks properly, managing missing data, and preserving evidence for every conclusion.

An actionable result must answer: what was observed, why it is notable within this work scope, how certain it is, what remains unknown, and who holds authority to decide the next step. Maintaining those answers enables heuristics to support both early detection and improvements in least privilege, JIT/JEA, and PAM auditability.
