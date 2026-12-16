# Prioritizing Remediation Actions by Impact and Risk

## Objective

A reliability test cycle can uncover multiple issues simultaneously: rising p99 latency, queues failing to drain on time, memory climbing steadily in soak runs, failovers exceeding RTO, replica lag serving stale data, or confirmed transactions vanishing after recovery. Remediation capacity is always finite, so teams must pick the right issues to fix first, set urgency levels, assign owners, and prove fixes reduce risk.

Prioritization does not depend solely on error counts or ease of fixing. A rare defect that loses confirmed data, duplicates transactions, or blocks recovery can outweigh dozens of low-impact alerts. Conversely, a frequent alert with zero SLI impact, zero invariant violations, and reliable controls can be scheduled behind critical risks.

This lesson belongs to the **Reporting and Evaluation** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It guides how to turn test findings into assessable risks, score impact and likelihood, weigh blast radius and evidence confidence, prioritize remediation actions, define temporary mitigations, set owners/deadlines, and verify post-fix outcomes. The goal is creating a clearly ordered reliability improvement backlog tied to SLIs/SLOs, RTO/RPO, data integrity, and user impact.

## 1. Why Prioritize Remediation Actions?

A test report often lists findings of varying severity. Handling them in discovery order or by ease of reproduction can waste time on low-risk bugs while severe vulnerabilities persist.

Prioritization answers:
- Which issue can cause the greatest harm if triggered?
- Which issue currently affects users or SLOs?
- Which issue can lose data, create duplicates, or break invariants?
- Which issue can propagate across multiple services or dependencies?
- Which issue is likely to recur under normal operations?
- Which immediate mitigations are needed before a permanent fix?
- Who owns the work, when must it complete, and what evidence closes it?

Not every finding requires a code change. Some require configuration tuning, load limits, timeout/retry adjustments, capacity additions, runbook updates, improved observability, architectural changes, or time-bound risk acceptance. Decisions must rest on impact and evidence, with an owner and a verification method.

## 2. Starting from Evidenced Findings

Before ranking, standardize each finding into a traceable record. A single alert or anomalous chart is not automatically a confirmed defect.

At minimum, a finding needs:
- Unique Finding ID.
- Experiment ID, Run ID, and Fault ID if applicable.
- Affected service, journey, dependency, or resource.
- Reproduction conditions and workload profile.
- Observed behavior.
- Expected behavior or violated contract.
- Related SLI/SLO, RTO/RPO, or invariant.
- Evidence: metrics, logs, traces, transaction IDs, timelines, or reconciliation records.
- Data and environment scope.
- Confidence level of the conclusion.
- Limitations or unmeasured portions.

### Distinguishing Observation, Finding, and Risk

| Type | Meaning | Example |
|---|---|---|
| Observation | Observed telemetry/data | Queue oldest age rose from 2 to 18 minutes |
| Finding | Behavior failing a defined criterion | Accepted tasks failed to finish within deadline |
| Risk | Potential consequence if condition persists or recurs | Orders delayed, workflows expire, compensation required |

Do not leap straight from an observation to a critical risk without causal evidence. Risks can be recorded as hypotheses needing verification when evidence is incomplete.

## 3. Assessing Impact by User and Business Outcomes

Impact should be evaluated by what users or dependent systems experience, not solely by internal metrics.

### Impact Dimensions

1. **Availability:** can users execute operations?
2. **Latency:** do operations finish within committed bounds?
3. **Correctness:** are outcomes accurate and invariant-preserving?
4. **Durability:** does confirmed data survive restarts/failovers/restores?
5. **Freshness:** is read data fresh enough for decisions?
6. **Completion:** do asynchronous workflows finish before deadlines?
7. **Recovery:** do functions recover within RTO and data within RPO?
8. **Scope:** how many users, tenants, regions, services, or transactions are affected?

One issue can impact multiple dimensions. For instance, replica lag does more than serve stale reads; if consumers make write decisions from stale state, it can cause lost updates or invalid transactions.

### Scoping Impact

Explicitly record:
- One request, one tenant, or the entire service.
- One instance, one zone, or multiple regions.
- One operation type or the entire journey.
- One dependency or multiple downstream services.
- Brief or prolonged duration.
- Potential to spread under higher load or failover.

Do not use affected instance count as the sole proxy for impact. One instance handling all financial transactions for a tenant may matter more than many instances serving a minor feature.

## 4. Treating Data Integrity as a Separate Priority Factor

Data defects usually demand high priority because their consequences persist even after the service recovers.

Examples:
- Acknowledged writes lost after failover.
- One logical operation creating two payment effects.
- ACK sent before the business transaction commits.
- Stale events overwriting newer state.
- Reservations exceeding capacity.
- Unbalanced ledgers.
- Workflows left unresolved without a reconciliation procedure.
- Replicas converging to invariant-violating states.

For these findings, do not downgrade priority simply because occurrence rate in a single test run was low. Weigh data value, reversibility, business obligations, and detection latency.

### Classifying Data Consequences

| Category | Example | Evaluation Direction |
|---|---|---|
| Data loss | Confirmed transaction missing after restore | Assess RPO, durability, and recoverability |
| Duplicate side effects | Retries create double payment | Assess financial impact and compensation feasibility |
| Ordering violation | Old version overwrites new version | Assess invariants and aggregate scope |
| Stale read | Replica serves outdated data | Assess business decisions relying on that data |
| Partial workflow | Payment succeeds while order stays unupdated | Assess reconciliation and unresolved duration |
| Broken audit/provenance | Transactions untraceable | Assess investigability and audit retention obligations |

If data corruption is not yet proven, record the uncertainty and prioritize a bounded verification step. Neither claim unverified data loss nor ignore signs pointing toward data loss.

## 5. Evaluating SLI/SLO, RTO, and RPO Breaches

Objectives agreed before the test provide the primary baseline for ranking.

### SLI/SLO

Record:
- Which SLI was affected.
- Target and actual.
- Measurement window.
- Good/bad logical operation counts.
- Error budget consumed.
- Duration and scope of violation.
- Trend: improving, steady, or worsening.

A large or sustained SLO breach usually takes higher priority than a brief blip inside the error budget. However, error budgets never excuse violating hard constraints on data correctness, security, or durability.

### RTO/RPO

- RTO breaches show functionality recovers slower than required.
- RPO breaches show recovery points fail data-loss bounds.
- Passing RTO while failing RPO remains critical if confirmed data can be lost.
- Passing RPO while failing RTO can disrupt business operations excessively.
- Business recovery lagging technical recovery indicates bottlenecks in dependencies, backlogs, or reconciliation.

### Measuring Exceedance Gaps

Do not merely mark PASS/FAIL. Compute the gap:
- Absolute exceedance.
- Relative exceedance where meaningful.
- Violation duration.
- Affected user or operation count.
- Recurrence likelihood across workloads and topologies.

A 2-minute RTO overrun may be minor for a secondary function, yet critical for a hard-deadline journey. Business context governs interpretation.

## 6. Evaluating Likelihood and Recurrence

Impact measures consequence; likelihood measures how readily trigger conditions arise in real operations.

Consider:
- Trigger condition frequency.
- Incident and near-miss history.
- Normal and peak load levels.
- Dependency failure probability.
- Potential fault duration.
- Potential for retry storms or cascading failures.
- Sensitivity to clock skew, network jitter, or resource contention.
- Likelihood of appearing during rollouts, failovers, or backup restores.
- Detectability before impact spreads.

A qualitative scale can be used:
- **Rare:** occurs only under unusual, hard-to-meet conditions.
- **Unlikely:** possible, but requires multiple simultaneous conditions.
- **Possible:** conditions plausibly occur in operations.
- **Frequent:** reproduced or has recurring operational history.
- **Active:** evidence shows the issue is currently occurring in live operations.

Do not convert a single fault injection run into an exact production probability. Testing proves occurrence under constructed conditions; operational telemetry is needed to estimate real-world frequency.

## 7. Using an Impact and Likelihood Matrix

A simple matrix helps align discussions. For instance, using a 1–5 scale for Impact and Likelihood:

| Score | Impact | Likelihood |
|---:|---|---|
| 1 | Negligible, no journey/invariant impact | Rare |
| 2 | Minor impact, clear workaround exists | Unlikely |
| 3 | Partial journey degradation or SLO affected | Possible |
| 4 | Critical journey disrupted, RTO/SLO may fail | Frequent |
| 5 | Data loss/corruption, hard invariant breach, or widespread | Active or clearly recurring |

A screening score can be calculated:

\[
Risk\ Score = Impact \times Likelihood
\]

On a 1–5 scale, scores range from 1 to 25. Teams can define internal bands, for example:
- 1–4: low.
- 5–9: medium.
- 10–16: high.
- 17–25: critical.

Bands are illustrative. Align them with your context and never treat scores as probabilities or exact scientific measurements. Two findings with identical scores may require different ordering if one involves data integrity or regulatory obligations.

### Do Not Let Multiplication Mask Hard Constraints

A finding with Impact 5 and Likelihood 1 may still require immediate priority if it causes irreversible data loss. Define override rules for:
- Acknowledged data loss or unbacked data-loss risk.
- Violations of financial or core business invariants.
- Split brain or stale writers creating unmergeable data.
- Mandatory RPO/RTO violations.
- Loss of control or inability to halt a fault.
- Widespread blast radius or safety hazards.

The matrix guides sorting, yet final prioritization requires explicit rationale.

## 8. Weighing Detectability and Evidence Confidence

A rare defect that is hard to detect can linger unnoticed. Detectability influences impact duration and recovery cost.

Ask:
- Does monitoring detect it before users report it?
- Are alerts actionable with proper severity?
- Are there direct metrics for invariants?
- Can logical operations be traced end-to-end?
- Did telemetry drop out precisely during the fault?
- Can retries be separated from logical completions?
- Does reconciliation run automatically?
- Is evidence sufficient to confirm root cause?

### Finding Confidence

Rate evidence:
- **High:** reproducible, corroborated by independent sources, transaction-level proof.
- **Medium:** supported by metrics/logs, missing partial traces or reconciliation.
- **Low:** single indirect signal or un-reproduced single observation.

Low confidence does not imply low risk. When potential consequences are severe, prioritize a short verification task before committing to large remediations. State what would raise or lower confidence.

## 9. Assessing Blast Radius and Propagation Potential

Blast radius is the scope of systems or users affected if the defect occurs or if a fix fails.

Evaluate:
- Direct and indirect dependent services and dependencies.
- Shared databases, queues, caches, or networks.
- Tenants, regions, and failure domains.
- Impact on control plane versus data plane.
- Retry amplification.
- Circuit breakers and bulkheads.
- Autoscaling or resource contention.
- Cascading failure potential.
- Rollback scope.

A defect in a shared identity provider or message broker can affect numerous journeys. A defect in an isolated worker may stay contained—unless the worker holds shared locks or processes a hot partition, widening actual blast radius.

### Cascading Impacts

Example of a slow dependency:
1. Requests hold connections longer.
2. Connection pools exhaust.
3. Request timeouts and retries surge.
4. Queue backlogs grow.
5. Workers retain resources longer.
6. Autoscalers add replicas while overloading the database further.
7. Other services sharing the database degrade.

Prioritization must account for both direct impact and propagation across dependency chains.

## 10. Distinguishing Remediation, Mitigation, and Risk Acceptance

Not every action eliminates the root cause.

- **Remediation:** fixes the root cause to prevent failures or durably reduce likelihood/impact.
- **Mitigation:** reduces temporary impact while awaiting remediation.
- **Detection improvement:** detects earlier or shortens time to diagnose.
- **Recovery improvement:** cuts recovery time or reduces potential data loss.
- **Risk acceptance:** explicit acceptance by authorized owners within a defined scope and timeframe.

Example:
- Root cause: unbounded retries cause overload.
- Mitigation: apply immediate retry caps and backoff.
- Remediation: implement retry budgets, idempotency, and admission control.
- Detection improvement: alert on retry amplification and queue age.
- Recovery improvement: runbook for rate-limited backlog draining.
- Risk acceptance: used only when residual risk is understood, with owner, expiry date, and proper approval.

Never label a workaround a root-cause fix. Reports must separate actions reducing immediate risk from actions resolving underlying causes.

## 11. Ordering Remediation Actions by Priority

A practical ordering:

1. **Protect first:** address data-loss risks, invariant breaches, split brain, or uncontrolled faults.
2. **Restore critical services:** address findings causing key journeys to breach SLO/RTO or making primary dependencies unavailable.
3. **Contain propagation:** cap retries, concurrency, queue growth, resource contention, and blast radius.
4. **Cut recovery time:** fix backup/restore, failover, fencing, runbooks, and reconciliation.
5. **Improve observability:** add SLIs, alerts, trace correlation, and evidence capture for hard-to-detect risks.
6. **Optimize long-term:** trim resource waste, reduce flapping, and improve performance once high risks are controlled.

This sequence is a triage principle. If a finding causes an active outage, incident response and containment follow operational procedures ahead of completing full analysis.

### Decision Table

| Finding | Impact | Likelihood | Suggested Priority | First Action |
|---|---|---|---|---|
| Acknowledged writes lost post-failover | Critical | Possible | Urgent | Protect write path, verify durability and RPO |
| Retry storm overloads dependency | High | Frequent | Very High | Cap retries/concurrency, apply backoff |
| Queue oldest age breaches deadline | High | Possible | High | Throttle enqueue, scale drain capacity carefully |
| Memory climbs steadily in soak test | Medium/High | Possible | High if leak trend confirmed | Profile retained memory, inspect lifecycle |
| Alert threshold too noisy while SLI unaffected | Medium | Frequent | Medium | Tune rule and verify alert |
| Dashboard missing version label | Low/Medium | Frequent | Planned | Add metadata and correlation |

This table illustrates reasoning only. Actual priorities must reflect your system's targets, evidence, and scope.

## 12. Defining First Actions and Containment Measures

For high-risk findings, the first action should minimize harm while teams investigate root cause.

Examples:
- Data corruption: halt the faulty write path or switch to read-only per runbook; preserve copies and evidence.
- Retry storm: cap retries, add backoff/jitter, and enforce admission control.
- Queue backlog: rate-limit producers, isolate poison messages, and scale consumers within dependency capacity.
- Stale leader: fence the old writer and verify single-writer ownership.
- RTO failure: switch to verified recovery runbooks or narrow functional scope.
- RPO failure: adjust durability acknowledgment or replication policies after weighing latency/availability trade-offs.
- Memory leak: shorten inspection intervals, cap workload, or schedule temporary controlled restarts if permitted by runbook.

Containment requires:
- Exact scope.
- Executing owner.
- Activation and stop conditions.
- Side effects.
- Expiry timeframe.
- Rollback procedure.
- Evidence proving containment works.

Never apply a mitigation that risks data loss or widens blast radius just to turn a dashboard green.

## 13. Turning Findings into Completable Action Items

An action item must describe the expected outcome, not merely say “investigate” or “improve reliability.”

Each action needs:
- Action ID linked to Finding ID.
- Description of root cause or hypothesis.
- Required change.
- Risk reduced.
- Responsible owner.
- Priority and deadline.
- Dependencies and reviewer.
- Current mitigation.
- Acceptance criteria.
- Verification test scenario.
- Required evidence to archive.
- Rollback plan if changes cause regressions.

### Action Item Example

~~~yaml
finding_id: REL-F-017
action_id: REL-A-042
title: Prevent retries from creating duplicate payments on response timeout
priority: P0
owner: payments-platform
risk: Duplicate side effect after payment provider commits
mitigation:
  - Query state by idempotency key prior to retry
  - Temporarily cap retries on unknown-outcome errors
remediation:
  - Persist idempotency results durably
  - Reconcile provider transactions prior to replay
acceptance:
  - One logical payment produces at most one provider effect
  - Retries after timeout return the persisted result
  - Reconciliation detects zero duplicates
verification_run: REL-DR-RETRY-03
status: OPEN
~~~

This is an illustrative example, not configuration for a specific system. Owners and acceptance criteria must be confirmed by accountable teams.

## 14. Setting Deadlines by Risk Level and Exposure Window

Deadlines must reflect how long the organization can tolerate the risk, not just technical complexity.

Reference taxonomy:
- **P0 / Immediate:** risk causing severe active impact or threatening data loss/hard invariants. Immediate containment; remediation per incident plan.
- **P1 / Urgent:** core journeys, SLO/RTO/RPO breached, or high recurrence likelihood. Short-term mitigation and near-term deadline.
- **P2 / Planned:** moderate impact with workarounds and limited spread. Scheduled in sprint/maintenance window.
- **P3 / Backlog:** minor improvements, low impact, no target breaches. Tracked and addressed as capacity allows.

This taxonomy is illustrative; organizations may use different severity labels. Record mitigation expiry dates and review dates if actions remain open.

### Exposure Window

A risk grows more urgent if:
- Peak traffic is approaching.
- A dependency has upcoming maintenance.
- A software version nears end-of-support.
- Backups/restores have gone untested for a long time.
- A major campaign or batch job is scheduled soon.
- Multiple findings share a single root cause.

Reassess priorities whenever context shifts, not only when the initial report is issued.

## 15. Managing Dependencies and Grouping Findings with a Shared Root Cause

Multiple findings can stem from one common root cause. Fixing symptoms individually wastes effort without removing the underlying risk.

Example:
- Timeouts across multiple services.
- Rising retry rates.
- Prolonged queue backlogs.
- Exhausted connection pools.
- Inflated RTO due to slow draining.

These findings may all trace back to one slow dependency or missing admission control. Steps:
1. Group findings by dependency/root cause.
2. Establish causal chains via timelines and traces.
3. Separate symptoms from causes.
4. Choose remediation that eliminates multiple risks at once.
5. Retain test cases for each symptom to prevent regressions.
6. Verify downstream services suffer no regressions from the fix.

Do not merge two findings simply because they coincided. Require causal evidence or explicitly note the hypothesis under test.

## 16. Prioritizing by Certainty and Verification Value

Sometimes potential impact is severe while evidence remains thin. In such cases, the first action may be a bounded verification test rather than a sweeping change based on assumptions.

Examples:
- A transaction appears missing after failover, yet whether the caller received success is unknown.
- Memory climbs in a soak test, yet whether heap is leaked or validly cached is unclear.
- An alert claims a dependency is down while requests still complete via fallback.
- Replication lag is high, yet whether acknowledged writes were lost is unverified.

Prioritize verification tasks by:
- Severity if the hypothesis holds true.
- Speed and safety of verification.
- Strength of evidence obtainable.
- Which decisions depend on the outcome.
- Risk of waiting longer.

Verification must never delay containment when strong evidence already signals severe danger.

## 17. Verifying Fixes and Closing Findings

A finding should close only once acceptance criteria pass and evidence is archived. Merging a commit or completing a deployment does not prove risk decreased.

### Verification Workflow

1. Link action to Finding ID.
2. Record new build/config/schema versions.
3. Rerun the scenario that uncovered the defect.
4. Run regression tests on related paths.
5. Measure affected SLIs/SLOs, RTO/RPO, or invariants.
6. Check side effects and post-run data state.
7. Compare before/after under equivalent conditions.
8. Verify whether mitigations can be lifted or must remain.
9. Document residual risk.
10. Owner/reviewer approves and closes the finding.

### Before/After Comparison

| Metric | Before Fix | After Fix | Acceptance |
|---|---:|---:|---|
| Duplicate payment effects | 2 in fault run | 0 | 0 duplicates |
| Recovery time | 34 minutes | 16 minutes | <= 20 minutes |
| Oldest queue age | 28 minutes | 6 minutes | <= 10 minutes |
| p99 latency | 3.2 seconds | 1.7 seconds | <= 2 seconds |

Values are illustrative. Comparisons must keep workloads, datasets, build contexts, and measurement windows equivalent. If conditions differ, disclose them and avoid attributing the entire improvement to the fix.

### Finding Statuses

- OPEN: newly logged.
- TRIAGED: impact/risk classified.
- MITIGATED: temporary mitigation in place.
- IN_PROGRESS: remediation underway.
- READY_FOR_VERIFY: change deployed, awaiting test.
- VERIFIED: acceptance criteria met.
- ACCEPTED_RISK: approved with owner and expiry/review date.
- CLOSED: workflow and evidence complete.
- REOPENED: defect recurred or new evidence shows risk persists.

Do not jump straight from OPEN to CLOSED merely because a single retry failed to reproduce it.

## 18. Tracking Residual Risk and Risk Acceptance

Post-remediation, residual risk may remain. For example, RTO passes yet RPO holds only for one failure type; external dependencies lack testing; or new metrics exist in only one region.

Residual risk records should state:
- What risk remains.
- Which scenarios remain untested.
- Current impact and likelihood.
- Active mitigations.
- Authorized approver.
- Expiry or review date.
- Triggers forcing re-evaluation.
- Supporting evidence.

Risk acceptance does not convert FAIL into PASS. The test report retains FAIL or PARTIAL while documenting the residual risk decision separately.

## 19. Reporting the Reliability Improvement Backlog

The backlog should tell readers what comes first and why.

Recommended fields:
- Finding ID and Action ID.
- Title and impact description.
- Service/journey/dependency.
- Severity, impact, likelihood, and confidence.
- Related SLI/SLO/RTO/RPO/invariant.
- Priority and rationale.
- Owner, reviewer, and deadline.
- Mitigation and remediation.
- Inter-action dependencies.
- Acceptance criteria.
- Verification run/evidence.
- Status and updated timestamp.
- Residual risk.

### Summary Reporting

Aggregate counts can track:
- Findings by P0/P1/P2/P3.
- Data-integrity-related findings.
- Findings breaching SLO/RTO/RPO.
- Overdue findings.
- Findings under temporary mitigation.
- Findings awaiting verification.
- Risk acceptances nearing expiry.
- Root causes spanning multiple services.
- Rate of actions verified successfully.

Do not report only closed finding counts. A shrinking backlog achieved by merging or accepting risks may not signify improved reliability.

## 20. Practical Example: Choosing Fixes After a Reliability Test Cycle

A load and dependency-fault test uncovers four issues:

| Finding | Evidence | Impact |
|---|---|---|
| F-01: Payment retry after timeout creates duplicates | Two provider transactions for one logical payment ID | Financial data corruption |
| F-02: Queue backlog drains slowly | Oldest age 25 minutes, deadline 10 minutes | Delayed workflow completion |
| F-03: Memory climbs during soak test | Post-GC heap rises over multiple cycles | Restart/OOM risk |
| F-04: Dependency alert fires too sensitively | Alert firing while fallback still meets SLI | Operational noise |

### Ranking Approach

**F-01** receives urgent priority because it causes duplicate side effects. First action blocks blind retries and looks up state by idempotency key. Remediation persists outcomes durably, checks provider transactions, and retests faults injected post-commit/pre-response.

**F-02** receives high priority because workflows miss deadlines. Mitigation rate-limits producers or tunes consumer concurrency within dependency capacity. Remediation investigates bottlenecks, partition skew, or retry amplification. Verify using goodput and oldest age, not queue depth alone.

**F-03** is prioritized by growth rate and headroom. If retained heap climbs toward OOM within expected operational lifetimes, escalate urgency. Inspect heap profiles, object retention, and resource lifecycles over multiple cycles; never diagnose a leak solely from non-shrinking RSS.

**F-04** enters alert-improvement planning. Tune thresholds, durations, and symptom signals without blinding detection of genuine dependency outages. Test both real failure scenarios and healthy fallbacks to check false positives/negatives.

### Sample Action Plan

| Order | Action | Owner | Acceptance |
|---:|---|---|---|
| 1 | Prevent duplicate payments and reconcile transactions | Payments team | One logical payment produces at most one provider effect |
| 2 | Restore backlog drain within deadline | Messaging team | Oldest age and goodput meet targets |
| 3 | Identify and resolve memory retention | Runtime team | Post-GC heap remains stable across soak window |
| 4 | Tune dependency alert | SRE team | True failures alert; healthy fallback emits no false alerts |

Owners here illustrate functional roles. Real projects must assign specific individuals/teams and deadlines.

## 21. Common Pitfalls

**Ranking by occurrence frequency.** Rare bugs can inflict catastrophic harm. Weigh impact and hard constraints.

**Ranking by ease of fixing.** Quick small wins may not reduce the largest risk. Protect data integrity and critical journeys first.

**Relying solely on Risk Score.** Multiplication can mask hard invariants. Apply overrides and rationale.

**Treating one fault injection run as production likelihood.** Tests prove possibility under constructed conditions. Combine with history and telemetry.

**Conflating observations with root causes.** Anomalous metrics do not prove causality. Record findings, hypotheses, and confidence separately.

**Missing owners or deadlines.** Findings sit idle without turning into action. Every action needs an accountable owner and due date.

**Writing only “investigate.”** Provides no concrete closure criteria. State questions to answer and evidence to produce.

**Treating mitigation as remediation.** Temporary throttling does not eliminate root causes. Record expiry dates and root-fix plans.

**Closing findings on deploy.** Fixes may miss fault paths or introduce regressions. Rerun scenarios and reconcile.

**Accepting risk without expiry.** Risks get forgotten. Attach owners and review dates.

**Misdiagnosing memory leaks.** Runtime may retain RSS or committed heap legitimately. Examine retained heap, trends, and resource ownership.

**Inspecting only aggregate metrics.** Single tenants or partitions may suffer disproportionately. Stratify by journey, region, and dependency.

## 22. Checklist for Prioritizing Remediation Actions by Impact and Risk

### Standardizing Findings

- [ ] Finding has an ID, Run ID, and related scenario.
- [ ] Observations, findings, and risks are separated.
- [ ] Expected behavior and violated contracts are documented.
- [ ] Evidence cites sources and clear limitations.
- [ ] Service, journey, dependency, and blast radius are identified.

### Assessing and Prioritizing

- [ ] Availability, latency, correctness, and durability impacts are weighed.
- [ ] Data loss, duplicates, stale writes, and invariant violations are reviewed separately.
- [ ] SLIs/SLOs, error budgets, RTO, and RPO are cross-referenced.
- [ ] Likelihood reflects trigger conditions and operational data.
- [ ] Confidence and detectability are recorded.
- [ ] Risk score serves only as screening support, not replacing judgment.
- [ ] Hard constraints have override rules.
- [ ] Findings have an explicit priority order and rationale.

### Acting and Verifying

- [ ] Containment and remediation are separated.
- [ ] Each action has an owner, deadline, and dependencies.
- [ ] Acceptance criteria are measurable and linked to findings.
- [ ] Test scenarios and required evidence are specified.
- [ ] Rollback/mitigation expiry is defined.
- [ ] Fixes are verified via equivalent runs.
- [ ] Data invariants and side effects are reconciled.
- [ ] Residual risk has an owner, approval, and review date.
- [ ] Findings close only after verification PASSes.
- [ ] Backlog and statuses are updated with full traceability.

Prioritizing remediation actions by impact and risk ensures teams direct finite capacity toward issues capable of causing the greatest harm to users and data. When findings carry evidence, impact spans journeys and invariants, likelihood reflects operational context, hard constraints are protected, and each action pairs an owner with acceptance criteria, the reliability backlog becomes an executable, verifiable improvement plan rather than a mere alert list.
