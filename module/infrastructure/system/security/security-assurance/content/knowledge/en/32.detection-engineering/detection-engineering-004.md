# Detection Rules: Designing Verifiable Detection Logic

## 1. What Is a Detection Rule?

In **Detection engineering**, a *detection rule* is an executable specification describing **signs to look for in observable data**, how to combine those signs, trigger conditions, and the context to include in alerts. Rules may execute in a SIEM, EDR, NDR, cloud monitoring platform, event-analysis tool, or stream processor.

In the **SECURITY_SECURITY_ASSURANCE** module, a detection rule also serves as an **evidence-backed control**: the organization must prove it chose the right behaviors to detect, log sources can observe them, logic processes accurately, alerts route to responsible owners, and detection capability persists after system changes. This forms part of continuously assessing whether the system meets security objectives, alongside risk management, security controls, testing, auditing, and finding remediation.

For example, the objective "detect clearing of Windows security logs" can be implemented as a rule looking for **Windows Security event ID 1102**. Yet search syntax alone is insufficient: if the event source is disabled or log forwarding breaks, the rule never sees the event; if nobody receives the alert, detection leads to no action.

After this lesson, learners can:

- Distinguish detection rules, detection hypotheses, signals, alerts, incidents, and preventive controls.
- Turn a risk or attack technique into detection conditions with clear input data, logic, and acceptance criteria.
- Author, test, tune, deploy, and monitor rules while controlling false positives and false negatives.
- Collect evidence on coverage, logic correctness, pipeline processing, and operational effectiveness for security assurance.

## 2. Where Does a Rule Fit in the Detection Chain?

A minimal chain includes:

```mermaid
flowchart LR
    A["System behavior"] --> B["Telemetry / logs"]
    B --> C["Collection and normalization"]
    C --> D["Detection rule"]
    D --> E{"Conditions match?"}
    E -->|Yes| F["Alert + context"]
    E -->|No| G["Continue monitoring"]
    F --> H["Triage / investigation"]
    H --> I["Incident or close alert"]
    I --> J["Tuning and regression testing"]
    J --> D
```

Distinct terms:

| Component | Function | Example |
|---|---|---|
| **Detection hypothesis** | Statement of risky behavior and expected evidence | "Privileged actors may clear Security logs to hide traces" |
| **Telemetry** | Events, fields, timestamps, provenance | Windows Security event 1102, executing account, originating host |
| **Detection rule** | Selection, correlation, and signal-enrichment logic | On receiving event 1102, generate a finding requiring investigation |
| **Signal / detection result** | Logic-match outcome for one evaluation | Event from host `HOST-01` matches rule |
| **Alert** | Object for human or system handling | Alert with priority, evidence, links to raw logs |
| **Incident** | Situation evaluated and managed per process | Log clearing combined with unauthorized login and privilege change |
| **Prevention control** | Measure blocking or reducing likelihood of behavior | Access control, log-config protection, tamper/delete prevention |

**A rule executing cleanly does not mean an entire attack technique is detected.** It detects only an observable subset of behaviors under defined conditions. Similarly, an alert does not automatically prove an intrusion; it must be analyzed with proper context.

## 3. Common Types of Detection Rules

| Type | Characteristic Condition | Strengths | Common Limitations |
|---|---|---|---|
| **Indicator matching (IOC)** | Known IP, domain, file hash, or artifact | Easy to interpret, useful while IOCs remain valid | IOCs rotate rapidly; matches may lack context |
| **Event/behavior matching** | Specific action like clearing audit logs or granting high privileges | Close to behavior, usually explainable | Requires granular log sources and normalized fields |
| **Threshold / aggregation** | Event count exceeding threshold in a time window | Catches abnormal frequency, cuts single-event noise | Thresholds depend on baselines; distributed events can slip through |
| **Sequence / correlation** | Multiple actions in order with join conditions | Adds context, detects behavior chains | Bad joins or dropped events cause false negatives |
| **Statistical / anomaly** | Deviation from baseline or probabilistic model | Finds rare behaviors lacking rigid signatures | Depends on data quality and explainability |
| **State / configuration change** | Control state transitions like disabling audit or altering policy | Useful for verifying security posture changes | Needs before/after state and approval context |

For example, detecting a single log-clear event uses event matching; detecting multiple failed logins in 10 minutes uses a threshold; detecting **multiple failed logins followed by a successful login on the same account** uses sequence/correlation.

Do not confuse tagging a technique in a framework like **MITRE ATT&CK** with proving coverage. A rule may relate to a behavior in the framework yet cover only one telemetry source, one platform, one variant, or a very narrow condition. When mapping techniques, document **rationale, system scope, and test evidence**.

## 4. From Risk to Detection Hypothesis

Start from an observable behavior rather than starting from a query statement. Every rule proposal should answer:

1. **What is the protected target?** Privileged accounts, sensitive data, app servers, encryption keys, or authentication services?
2. **How does the threat unfold?** Which action or operation sequence demonstrates a risk is occurring?
3. **Which source observes that behavior?** Security logs, audit APIs, IAM events, process events, DNS, network flows, or applications?
4. **Which fields make up the observable signs?** `event.action`, `event.code`, `user.id`, `source.ip`, `host.id`, `process.command_line`, timestamp, outcome...
5. **What distinguishes it from legitimate activity?** Approved changes, maintenance tasks, service accounts, authorized security tests.
6. **What timeliness and reliability levels are required?** Near real-time or batch, maximum allowed lag, who handles it?
7. **What outcome counts as passing?** Test data must trigger the alert; legitimate cases must not alert; raw logs must be queryable back from alerts.

Hypothesis template:

> If behavior **X** occurs on assets within scope **Y**, the system will emit events **Z**. When conditions **C** match within time window **W**, the rule must emit an alert with evidence **E** for team **R** to handle within time **T**.

This template forms a contract among risk owners, telemetry engineers, detection engineers, and SOC operators. When data is insufficient to verify the hypothesis, the accurate status is a **telemetry gap / coverage gap** to resolve—never pretend an empty rule completes a control.

## 5. Components of a Complete Detection Rule

A rule built for operations and auditing typically has far more than a search filter:

| Component | Question to Answer |
|---|---|
| **ID, name, version** | Identify and trace which rule ran at which point in time? |
| **Objective / hypothesis** | Which risky behavior needs detection? |
| **Scope and assets** | Which environments, host groups, tenants, and systems does the rule cover? |
| **Telemetry sources and schema** | Where are logs required from, how normalized, is coverage checked? |
| **Logic** | What are filter predicates, comparisons, correlations, grouping keys, and time windows? |
| **Thresholds and exceptions** | Trigger levels, allowlists, suppressions, noise-reduction rationale? |
| **Priority** | Are severity, confidence, and asset context differentiated? |
| **Output** | Which fields must the alert include for investigation? |
| **Owner and runbook** | Who receives, responds to, and maintains the rule? |
| **Tests and evidence** | Which inputs must match or not match, and did the last run pass? |
| **Lifecycle** | Approval, activation date, rollback, review schedule, and retirement criteria? |

Assigning a clear **owner** avoids situations where alerts exist yet nobody has authority to tune them, nobody takes responsibility when source data changes, and nobody revisits thresholds when system behavior evolves.

### 5.1. Data Preconditions

Before writing conditions, inspect the data contract:

- **Sources and coverage:** are logs enabled across all in-scope assets, and are new assets automatically registered as log sources?
- **Time:** store `event_time` and `ingested_at` separately, normalize to UTC, monitor clock skew and late arrivals.
- **Identity:** systems share `user.id`, `principal.id`, `host.id`, or define explicit identity-linking rules.
- **Normalization:** mapping fields like `EventID` to `event.code`, success/failure outcomes, and data types must remain consistent.
- **Completeness and deduplication:** missing required fields, duplicate ingestion, queue-full drops, and sampling can distort logic.
- **Data protection:** logs retain enough analytical detail without storing passwords, tokens, secret keys, or unnecessary sensitive payloads.

For instance, "5 failed logins" breaks if one source emits `outcome: failure` and another uses `result: DENIED` while the pipeline normalizes only the first. This is a **data contract** failure causing false negatives even though rule syntax is valid.

### 5.2. Time and Computation Scope

A threshold or sequence rule must specify:

- Is the time window based on **event time** or **ingestion time**? *Sliding* or *tumbling* window?
- Is the grouping key `user.id`, `source.ip`, `device.id`, or a composite tuple?
- Are late-arriving events re-evaluated, or is there an *allowed lateness* interval?
- Once matched, does the rule re-trigger on subsequent runs, or is suppression/deduplication applied?
- Is data retention long enough for correlation windows and investigations?

When a threshold groups by `(user, source.ip)`, login attempts distributed across IPs may stay below threshold. Switching solely to `source.ip` may wrongly merge hosts behind a shared NAT. This is a **critical business decision** that must be reflected in the specification and test suite.

## 6. Example 1: Event Matching with Sigma

**Hypothesis:** clearing *Windows Security* logs is a sensitive activity needing investigation, particularly outside maintenance windows or by unexpected accounts.

**Windows Security Event ID 1102** indicates the Security audit log was cleared. A sample rule in **Sigma** format can express the basic condition:

```yaml
title: Windows Security Audit Log Cleared
status: experimental
description: >
  Detects Windows Security event ID 1102,
  requiring reconciliation against approved administrative activity.
logsource:
  product: windows
  service: security
detection:
  selection:
    EventID: 1102
  condition: selection
fields:
  - SubjectUserName
  - SubjectDomainName
  - SubjectLogonId
falsepositives:
  - Approved maintenance or incident handling activity
level: high
```

This is an **illustrative example of one input signal**. In real environments, implementers must verify field names, Sigma/backend converter versions, collection config, event formats, and post-conversion alert generation. Never assume every SIEM natively parses this YAML. Also verify logs ship fast enough to an independent store and are protected so an operator on the source host cannot easily delete collected copies.

The rule may also need:

- Attaching asset, owner, criticality, executing user, and raw logs to the alert.
- Reconciling maintenance tickets and approved activities, while **not ignoring every event from admin accounts** because privileged accounts can be compromised.
- Tracking event 1102 counts, log-forwarder health, and collection gaps.
- Defining a verification runbook: who cleared the log, on which host, and were there simultaneous unusual logins or privilege changes?

**Scope limitation:** event 1102 covers the **Windows Security log**, not all log types, all operating systems, or all evidence-destruction behaviors. The rule is one link in a detection strategy, not full coverage of the "all log deletion" risk.

## 7. Example 2: Authentication Threshold and Correlation

**Hypothesis:** multiple failed authentications followed by a success for the same account and source may indicate password guessing or an account under attack.

An experimental design sets these conditions:

- **10-minute** sliding window by UTC `event_time`.
- Group by `tenant_id`, `user.id`, and `source.ip`.
- **At least 5** failures followed by **1** success within the same window.
- Exclude records missing `user.id` or `source.ip` from correlation, while separately tracking missing-data rates.
- Generate **one alert per group and defined suppression interval**, keeping source event IDs for inspection.

These are **illustrative thresholds** that must be tuned per environment and tested. There is no basis for treating 5 attempts per 10 minutes as a universal security constant.

Vendor-neutral pseudocode expression:

```text
FOR EACH successful_login s:
    key = (s.tenant_id, s.user_id, s.source_ip)
    failures = events WHERE
        (tenant_id, user_id, source_ip) == key
        AND action == "login"
        AND outcome == "failure"
        AND event_time >= s.event_time - 10 minutes
        AND event_time <  s.event_time
        AND event_id is not duplicated

    IF count(failures) >= 5:
        EMIT alert(
            rule_id="AUTH-FAIL-THEN-SUCCESS",
            actor=s.user_id,
            source_ip=s.source_ip,
            success_event_id=s.event_id,
            failure_event_ids=ids(failures),
            first_seen=min(failures.event_time),
            last_seen=s.event_time
        )
```

**Note:** this is logical pseudocode, not directly runnable SPL, KQL, SQL, or EQL. Actual implementations must handle late arrivals, per-key state storage, alert dedup, and memory limits.

Synthetic dataset:

| UTC Time | User | IP | Outcome |
|---|---|---|---|
| 10:00:00 | `alice` | `198.51.100.24` | failure |
| 10:01:00 | `alice` | `198.51.100.24` | failure |
| 10:02:00 | `alice` | `198.51.100.24` | failure |
| 10:03:00 | `alice` | `198.51.100.24` | failure |
| 10:04:00 | `alice` | `198.51.100.24` | failure |
| 10:04:30 | `alice` | `198.51.100.24` | success |

For these six events, the expected outcome is one alert linking all event IDs. If `alice`'s 5 failures came from one IP and the success came from another, this rule **does not fire** per specification. That could still be genuinely dangerous; build another rule or correlation strategy if that risk is in scope.

**Potential false positives:** users forgetting passwords, buggy app retries, shared egress/NAT, authorized penetration testing. **Potential false negatives:** attacks distributed across IPs, staying under threshold, succeeding after the window, missing logs, or inconsistent identifier fields. Tuning must account for these rather than automatically silencing "annoying" alerts.

## 8. Signal Enrichment and Exception Handling

Accurate information at detection time helps analysts decide faster and more accurately. Examples:

| Additional Context | Value in Triage |
|---|---|
| Asset criticality | Prioritize identity-management hosts or machines handling sensitive data |
| Account type and role | Distinguish service accounts, standard users, and administrators |
| Change schedule / maintenance window | Check whether activity was approved for the right scope and time |
| Historical activity | Compare against baseline for the same user, host, IP, or app |
| MFA outcomes and device posture | Adds context, yet never treat MFA success as absolute proof of safety |
| Telemetry gaps | Warn responders that inference confidence may be low |

Enrichment must be traceable to **source, timestamp, and quality**. For instance, an "admin accounts" list refreshed last week may not reflect current privileges; evaluating a historical alert requires context as of the event time rather than blindly applying current state.

**Allowlists and suppressions** are risk-bearing logic changes requiring:

1. Explicit rationale, narrow scope across identity/asset/action, and approver.
2. Expiration date or review cycle; no uncontrolled wildcards.
3. Tests verifying genuinely dangerous cases are still detected.
4. Metrics on suppressed alerts and coverage impact.
5. Change history for rollback if gaps emerge.

Do not "optimize" by filtering out all events from privileged accounts, internal IPs, or critical services. Those entities generate frequent legitimate activity yet are also high-value attack targets.

## 9. Severity, Confidence, and Investigation Priority

**Severity** is potential impact if the detection is accurate; **confidence** is certainty that the signal reflects the target condition; **priority** can combine severity, confidence, asset value, and operational context.

Examples:

- Rule detects Security log clearing on a test machine during an approved maintenance window: behavior is confirmed, yet investigation priority can be adjusted with context.
- Same behavior on a critical identity system, from an unusual account, outside change schedules: priority should be higher.
- An IOC matching an IP on a generic threat feed: may require extra context, since IPs can be shared or feeds stale.

Do not set `high` on every alert and leave operations to sort them out. Nor should confidence be treated as an exact probability without calibrated data backing that probabilistic meaning.

A useful alert must contain at least: `rule_id`, `rule_version`, `event_time`/evaluation time, asset, subject, matching condition, related log IDs, severity, enrichment context, evidence query link, receiving person/team, and runbook link.

## 10. Testing Detection Rules

Every rule needs a test plan grounded in explicit **acceptance criteria**. Distinguish multiple testing layers:

| Test Layer | Question | Evidence Examples |
|---|---|---|
| **Schema / static validation** | Are metadata, syntax, fields, conditions, and IDs valid and consistent? | Linter/validation results, parser/backend versions |
| **Unit / fixture tests** | Does the rule match positive events and reject negative events per predefined tables? | Fixture suite, expected/actual outputs |
| **Integration tests** | Does data flow cleanly from agent to pipeline, normalizer, and detector? | Event IDs traced end-to-end, health dashboards |
| **Adversary / purple-team validation** | Does a controlled test activity produce expected telemetry, alerts, and context? | Approved scenario, timeline, outcomes |
| **End-to-end response** | Are alerts routed, acknowledged, and handled within SLA? | Ticket/case, assignee, response times |
| **Regression tests** | After tuning or schema/backend changes, do previously detected cases still pass? | Before/after comparisons and deployment history |

For the correlation rule in Section 7, a minimum fixture suite should include:

| Test Case | Input | Expected Output |
|---|---|---|
| **Positive** | 5 failures + 1 success, same grouping key within 10 minutes | Emit 1 alert retaining all 6 event IDs |
| **Below threshold** | 4 failures + 1 success | No alert |
| **Wrong identity** | 5 failures for `alice`, success for `bob` | No alert |
| **Wrong source** | 5 failures from IP A, success from IP B | No alert under this rule |
| **Outside window** | 5 failures more than 10 minutes before success | No alert |
| **Duplicate event** | 4 valid failures plus 1 duplicate-ID record | Must not count as 5 |
| **Late arrival** | A failure arrives after the success in the pipeline | Behaves per defined event-time/allowed-lateness policy |
| **Missing user ID** | `user.id` missing on failures | Does not mis-group accounts; emits missing-data metric |
| **Repeated matching** | Two evaluation passes over the same event set | Does not emit duplicate alerts outside policy |
| **Approved activity** | Legitimate event set matching an approved exception | Cuts noise within exact scope while retaining audit trail |

Test using **synthetic events, replays, or authorized actions in controlled environments**. Record inputs and outputs without putting real passwords, real tokens, or sensitive content into test suites.

### 10.1. Measuring Detection Quality

Two common definitions:

\[
\mathrm{Precision} = \frac{TP}{TP+FP}
\qquad
\mathrm{Recall} = \frac{TP}{TP+FN}
\]

Where:

- `TP` (*true positive*): rule accurately alerts on a case truly inside detection scope.
- `FP` (*false positive*): rule alerts on a case outside the defined target.
- `FN` (*false negative*): target case missed by the rule.

For instance, if a **labeled test set** has 18 TP, 42 FP, and 12 FN, then precision = 18 / 60 = **30%** and recall = 18 / 30 = **60%** on that dataset. These metrics **do not automatically reflect real-world rates** when test data differs from production. You cannot determine true recall solely from investigated alerts, because incidents that failed to alert may remain unknown.

Also track:

- **Time to detect:** from behavior milestone (or first observable milestone) to alert creation, consistently defined.
- **Alert volume/rate:** alerts per day, source, asset, and rule.
- **Duplicate rate:** repeated alerts adding no actionable information.
- **Telemetry health:** ingest lag, reporting source rate, missing required field rate.
- **Investigation effort:** triage time and proportion of alerts with sufficient context.
- **Validation coverage:** how many hypotheses/variants were tested in which environments.

A silent rule is not necessarily a good rule: telemetry may have stopped, schema mappings changed, or logic narrowed too far. Every critical rule should have a **health check independent** of alert volume.

## 11. Deployment and Operational Lifecycle

Detection rules should be managed as controlled changes:

```mermaid
flowchart TD
    A["Risk / hypothesis"] --> B["Design and required data"]
    B --> C["Write rule + test fixtures"]
    C --> D["Review logic, privacy, operational impact"]
    D --> E["Static, unit, integration testing"]
    E --> F{"Criteria met?"}
    F -->|No| C
    F -->|Yes| G["Versioned deployment"]
    G --> H["Monitor effectiveness and telemetry"]
    H --> I{"Drift / high FP / FN / environment change?"}
    I -->|Yes| J["Tune, review, regression test"]
    J --> E
    I -->|No| K["Periodic review"]
    K --> H
```

Workflows can be organized with Git and CI/CD:

1. **Proposal and review:** document hypothesis, log needs, logic, priority, owner, impact, and evidence in the change description. Security/detection reviewers inspect coverage-reducing exceptions.
2. **Pre-deployment testing:** structure checks, target-backend syntax, positive/negative fixtures, pipeline integration, and controlled detection scenarios.
3. **Phased deployment:** use observation/shadow mode or small-group rollout if supported, measuring alert volume and latency. Record the running rule version.
4. **Continuous monitoring:** detect disabled rules, query execution errors, permission errors, missing source data, unrouted alerts, quota/cost spikes, and field-mapping shifts.
5. **Controlled tuning:** compare before/after results, update tests, approve allowlists, note behaviors that may no longer be detected.
6. **Rollback / retirement:** plan restoration of stable versions; when deleting a rule, document accepted risk, replacement controls, or why the objective no longer applies.

Separately govern **enabling/disabling rules**, **changing severity**, **editing filters**, **adding exceptions**, and **changing alert recipients**, since each can nullify a control without touching core SQL/Sigma logic.

### 11.1. Cross-Platform Rules and Compatibility

A rule expressed in Sigma, pseudocode, or a vendor language does not guarantee identical behavior after translation to another backend. Aspects requiring retesting:

- Differences in null handling, case sensitivity, wildcards, regex, and string matching.
- Selected time fields and window evaluation semantics.
- Data types for IP/username/event code; normalization and field aliases.
- Execution of joins, aggregations, sequences, and late-arriving events.
- Query limits, quotas, schedules, indexing latency, and memory caps.
- Backend suppression, dedup, and alert-generation mechanics.

Therefore, **testing on the target backend** is mandatory before declaring a rule ready. Successful syntax conversion is only part of verification.

## 12. Detection Rules from a Security Assurance Perspective

In security assurance, "we wrote 100 rules" does not directly prove detection capability. Traceability from security objective to execution evidence is required:

| Evidence Layer | What Must Be Proven? | Example |
|---|---|---|
| **Risk → objective** | Why detect this behavior? | Privileged account abuse scenario and log-tampering risk |
| **Objective → rule** | What slice of risk does the rule address? | Security event 1102 condition and Windows host scope |
| **Rule → telemetry** | Do sources supply sufficient, covered, protected data? | Host inventory, collector health, schema contract |
| **Logic → expected result** | Does logic work accurately in described scenarios? | Positive/negative fixtures and test outcomes |
| **Deployment → actual operation** | Is the rule enabled, right version, error-free, and not disabled out-of-band? | Config export, health/status, change history |
| **Alert → response** | Do responsible teams receive and act on alerts? | Cases/tickets, triage times, runbooks |
| **Finding → remediation** | Are weaknesses or false negatives fixed and retested? | Finding, commit, regression tests, closure approval |

**Design evidence** shows the rule should work; **operational evidence** shows the rule actually works in the live system at the assessment point. Both belong in assurance reports.

A rule profile may include:

```yaml
# ILLUSTRATIVE DESIGN TEMPLATE, not directly runnable SIEM config
id: DET-WIN-LOG-CLEAR-001
name: Windows Security audit log cleared
owner: Detection Engineering
risk_reference: RISK-AUDIT-TAMPERING
hypothesis: >
  Clearing Windows Security logs on monitored assets
  must be detected for investigation.
scope:
  platform: Windows
  required_logsource: Windows Security
required_event:
  event_code: 1102
  fields: [event_time, host_id, actor_id, event_id]
logic:
  type: event_match
  condition: "event_code == 1102"
  evaluation_mode: near_real_time
alert:
  severity: high
  route_to: Security Operations
  runbook_ref: RUNBOOK-LOG-TAMPERING
tests:
  positive: event_1102_from_monitored_host
  negative: event_4624_from_monitored_host
  integration: forwarded_1102_creates_alert
change_control:
  review_required: true
  regression_required: true
  rollback_version_tracked: true
```

Identifiers like `RISK-AUDIT-TAMPERING` and `RUNBOOK-LOG-TAMPERING` in the example are hypothetical values; map them to real organizational records when applying. Templates do not replace test contents or vendor deployment configurations.

### 12.1. How to Audit a Detection Rule Control?

Assessors can sample high-risk rules and perform a verification sequence:

1. Read objectives and scope from risk records; determine which scenarios are covered and which are not.
2. Pick an in-scope host/account; verify the log source emits events and is collected completely.
3. Verify deployed rule logic matches the approved version, including thresholds and exceptions.
4. Inspect controlled test results across matching and non-matching cases; check alert latency.
5. Trace an alert to its runbook and a triage outcome or handling drill.
6. Review changes, telemetry error alerts, and open findings during the assessment period.

If evidence is missing for one link, the report should precisely describe the **assurance gap**: e.g., rule logic is valid yet source coverage is verified for only a subset of assets. Never mark "fully controlled" merely because a rule appears enabled on a dashboard.

## 13. Common Design Errors and Fixes

| Error | Consequence | Fix |
|---|---|---|
| Starting from prebuilt queries without hypotheses | Many rules with unclear risk alignment | Document hypothesis, scope, and requirements first |
| Assuming "logs in SIEM" means adequate visibility | Missing fields or partial source loss | Test data contracts, monitor health per source |
| Setting thresholds by gut feel without fixtures | High noise or misses near boundary | Build baselines, test boundaries, tune with approval |
| Grouping by IP or user ignoring NAT/identity | Wrongly merging or splitting behavior chains | Pick keys by objective and validate on real data |
| Unlimited suppression | Dangerous behaviors silently dropped | Narrow scope, approver, expiry, and regression tests |
| Testing only queries, not the pipeline | Rule passes on CSV yet yields no real alerts | Integration tests across telemetry, scheduler, and routing |
| Measuring success by alert increase/decrease | Unclear whether noise dropped or visibility died | Combine labeled precision, validation, and health |
| Not retesting after app schema changes | Rule fails to match or matches wrongly | Track schema drift, CI, and periodic fixture replay |
| Missing owner/runbook | Alerts go unhandled or rules rot | Assign accountable owners and on-call workflows |
| Failing to record versions, inputs, and test outputs | Assurance conclusions are non-reproducible | Version rules, fixtures, backends, and results |

## 14. Practical Exercise: Designing a Rule for Admin Privilege Changes

Hypothetical context: an organization uses an identity management service emitting `role.grant` audit events whenever an admin role is assigned. Security wants alerts when privileged roles are granted **outside an approved change request**.

**Implementation tasks:**

1. Describe hypothesis, assets, tenant scope, and which roles count as privileged.
2. List required audit event fields: `event.id`, `event.time`, `tenant.id`, `actor.id`, `target.user.id`, `target.role`, `outcome`, `request.id`.
3. Design a rule matching successful privilege grant events; verify valid change references against a source carrying validity times and approval metadata.
4. Assign priority and runbooks for approved vs. unapproved cases. Do not blindly exclude all changes performed by administrators.
5. Create at least 5 tests: unauthorized grant; grant with timely approval; grant with expired ticket; failed event; event missing `target.role`. State alert expectations and error-data metrics.
6. Describe end-to-end verification: generate an authorized synthetic event, collect logs, run rule, open alert, trace back to raw logs, archive test case.
7. Propose periodic monitoring reports: source coverage, rule health, alert latency, active exception counts, regression results.

**Completion criteria:** a reader can point to rule logic, data sources and preconditions, expected outcomes per fixture, operational owner, and evidence enabling an independent reviewer to reproduce the conclusion. If the platform lacks sufficient approval details, record it as a **gap** and design compensating controls before interpreting the rule as separating legitimate from unauthorized grants.

## 15. Takeaways

A detection rule is a **testable detection specification**, not just a search expression. A rule's security value derives from the linked chain:

**Risk → hypothesis → telemetry → detection condition → alert → triage → response → continuous testing and monitoring.**

In security assurance, you can claim a rule helps satisfy an objective only with **sufficient evidence of design, source data, logic correctness, deployment state, and alert-handling capability**. Rules must evolve as systems, threat landscapes, user behaviors, or observation conditions change; any adjustment that could reduce coverage requires verification and approval history.
