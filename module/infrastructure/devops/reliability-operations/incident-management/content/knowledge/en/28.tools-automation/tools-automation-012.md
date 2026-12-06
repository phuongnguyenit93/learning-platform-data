# Evaluating Automation Benefits Based on Real Time and Risk

## Learning Objectives

After completing this lesson, learners can:

- Identify incident management tasks suited for automation based on frequency, actual human time spent, process stability, and risk.
- Measure baselines covering run frequency, person-minutes, elapsed time, human errors, wait times, and exception handling.
- Calculate net time saved after subtracting build, integration, testing, operational, maintenance, and review costs.
- Estimate break-even points based on frequency, adoption rate, and per-run time savings.
- Compare pre- and post-automation risk, identify failure modes, and specify required guardrails.
- Select the appropriate automation level: manual, read-only assisted, approval-gated, bounded autonomous, or fully autonomous.
- Design pilots with success criteria, stop conditions, audit trails, fallbacks, and accountable owners.
- Decide whether to continue, expand, narrow, or retire automation based on real data in **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Why Evaluate Both Time and Risk?

In incident management, automation can collect logs, group alerts, spin up incident channels, correlate dependencies, pause queues, throttle concurrency, or shift traffic. Each choice carries distinct benefits and risks.

A script that pulls dashboards and logs can save several minutes per incident while ensuring everyone shares the same evidence set. An automation that fails over a region automatically can shorten reaction time, yet if it triggers falsely or the receiving region lacks capacity, it can widen the outage.

Therefore, the question is not just "Can we automate this?" We must answer:

1. How often does the task happen, and how much human time does it actually consume?
2. What does automation reduce: manual effort, wait time, errors, or recovery duration?
3. What are the full lifecycle build and maintenance costs?
4. Which new failure modes and blast radius does automation introduce?
5. Can scope be bounded, actions reversed, and failures detected fast enough?
6. Which level of automation delivers net benefit while keeping risk within acceptable limits?

In **DEVOPS_INCIDENT_MANAGEMENT**, time and risk must be weighed together. A fast automation that raises the probability of a major outage can be a poor trade. A read-only evidence collector that runs a few seconds slower yet reduces mistakes and helps the IC make consistent decisions can deliver high value.

> **Principle:** Automate a task when its measurable lifecycle benefits outweigh added costs and risks, and when mechanisms exist to control, verify, and safely revert it.

### 1.1. Separating Three Types of Benefits

| Benefit type | Example | How to measure |
| --- | --- | --- |
| **Human time** | Fewer manual steps gathering logs, dashboards, and deployment metadata | Person-minutes per run |
| **Elapsed time** | Shorter wait for someone to run commands or assemble data | Time from trigger to evidence/action |
| **Quality and risk** | Fewer wrong-scope inputs, skipped steps, or stale metrics | Error rate, rework, false actions, incident impact |

Never add person-minutes and elapsed minutes as the same metric. A script running for 30 seconds while a responder waits 5 minutes represents two different quantities. Automation can free human time without shortening total incident duration.

### 1.2. Automation Does Not Mean Removing Humans from the Loop

Evidence gathering and normalization can be automated while the IC still decides severity, mitigation, and communications. Failovers can be proposed automatically while requiring an authorized human to approve before shifting traffic.

Choose the automation level based on the consequences if the system misinterprets, misexecutes, or loses observability.

## 2. Selecting Tasks to Evaluate

### 2.1. Frequently Repeated Tasks in Incident Response

- Grouping duplicate alerts and opening incident records.
- Gathering dashboards, logs, traces, and deployment/config metadata.
- Checking telemetry freshness and coverage.
- Constructing timelines from event timestamps.
- Computing error ratios, latency, and queue age.
- Correlating service, region, version, and dependencies.
- Sending templated updates with verified fields.
- Generating checklists/handoffs and next-update reminders.
- Pausing a queue or applying policy-based rate limits.
- Scaling capacity within approved bounds.
- Reconciling payment/order outcomes or listing `UNKNOWN` items.
- Generating post-incident reports and tracking action items.

High frequency does not automatically justify automation. A recurring task requiring nuanced judgment, unstable data, or hard-to-reverse side effects may belong strictly in decision support.

### 2.2. Breaking Tasks Into Smaller Sub-Steps

For example, "handling a payment timeout alert" breaks into:
1. Receiving the alert.
2. Confirming environment/service/region.
3. Pulling metrics and logs.
4. Checking telemetry freshness.
5. Calculating impact ratio.
6. Reconciling provider/ledger state.
7. Classifying `UNKNOWN` items.
8. Paging IC/payment owner.
9. Proposing mitigations.
10. Executing approved actions.
11. Verifying effective state.
12. Updating the incident record.

Steps 2–5 and 7–8 can be automated at an assistive level. Step 9 requires synthesizing context and judgment. Step 10 can be an approval-gated action. Step 11 can gather evidence automatically while the IC/owner decides whether the gate passed.

Do not evaluate the entire process as one monolithic "automate incident response" block. Evaluate individual tasks and the boundaries between observe, decide, and act.

### 2.3. Traits of Strong Automation Candidates

Strong candidates typically show:
- Sufficient frequency or total person-hours.
- Relatively stable, describable procedures.
- Structured inputs and outputs.
- Verifiable outcomes.
- Few exceptions, or clean escalation to humans.
- Clear action scope and permissions.
- Safe testability and measurable baselines.

Warning signs requiring caution:
- Procedures vary wildly from incident to incident.
- Signals are frequently stale, missing, or conflicting.
- Decisions require business context unavailable to the system.
- Actions are irreversible or broad-impact.
- No way to detect when automation acts wrongly.
- No dedicated owner to maintain it.

## 3. Measuring Baselines Before Building Automation

### 3.1. Frequency and Actual Usage

Record:
- Weekly/monthly/annual task occurrences.
- Occurrences eligible for automation.
- Expected responder adoption rate for the planned automation.
- Exception rate requiring manual fallback.
- Breakdown by service, severity, region, and shift.

Do not count alert counts as incident counts if many alerts belong to the same incident. Do not count runbook steps as separate runs when executed together in one session.

### 3.2. Measure Person-Time, Not Just Command Runtime

For each run, separate:
- Time spent reading and picking sources.
- Time typing commands/parameters.
- Time inspecting outputs.
- Time fixing errors or re-running.
- Time coordinating/getting approvals.
- Time handling exceptions.
- Elapsed wait time for systems or other people.

For example, a task takes 12 elapsed minutes, yet the responder only acts for 4 minutes and waits 8 minutes. If automation only eliminates manual typing, maximum labor savings are near 4 minutes—not 12 minutes. If automation also delivers data earlier, there may be separate elapsed-time benefits; measure those separately.

### 3.3. Measure Variance

Do not rely on averages alone. Track:
- Median and p90/p95 durations.
- Re-run rates.
- Missing or bad input rates.
- Exception rates.
- Differences between business hours and off-hours on-call.
- Differences between well-instrumented services and telemetry-poor ones.

A task with a 3-minute median yet a 40-minute p95 due to frequent exceptions may need process cleanup before automation.

### 3.4. Document Baseline Quality

Every baseline figure needs:
- Clear task start/end definitions.
- Data source or measurement method.
- Sample size and observation window.
- Service/severity scope.
- Exclusions.
- Confidence level.

If a baseline comes solely from interviews, label it an `estimate`. Never present estimates as measured telemetry.

## 4. Calculating Net Time Saved

### 4.1. Basic Formulas

Over an evaluation period:

```text
gross_time_saved =
  eligible_runs
  * adoption_rate
  * (manual_person_time_per_run - automated_human_time_per_run)

net_time_saved =
  gross_time_saved
  - build_time
  - integration_time
  - test_and_review_time
  - maintenance_time
  - operational_overhead
  - exception_handling_overhead
```

All terms must share the same units, typically person-hours. Track elapsed-time savings separately if automation cuts wait times or time-to-evidence.

In the first period, build/integration costs dominate. In subsequent periods, one-time build costs drop out, while maintenance, testing, reviews, and operations persist.

### 4.2. Calculating Run-Based Break-Even

Where:
- `C` is total initial build/integration/testing cost.
- `M` is maintenance cost within the period.
- `S` is gross human time saved per automated run.
- `E` is average exception-handling overhead per automated run.
- `N` is eligible runs.
- `A` is adoption rate.

Then:

```text
net_savings = N * A * (S - E) - C - M
break_even_eligible_runs = (C + M) / (A * (S - E))
break_even_automated_runs = (C + M) / (S - E)
```

Here `S` is gross time saved per automated run, `E` is average exception overhead per automated run, `C` is upfront cost, and `M` is period maintenance cost. These formulas hold when `S > E`, costs share identical units, and adoption can be estimated. If `S <= E` or automation increases average handling time, there is no break-even under this model.

### 4.3. Do Not Claim Entire Incident Duration as Savings

If automation builds a dashboard in 20 seconds instead of a responder taking 4 minutes, you can record 3 minutes 40 seconds of person-time saved for that task. Never automatically claim "MTTR dropped by 4 minutes" if the incident still waited on a vendor, an IC decision, or business reconciliation.

To claim MTTR improvements, measure:
- Trigger-to-ack.
- Ack-to-evidence.
- Evidence-to-decision.
- Decision-to-action.
- Action-to-effective.
- Effective-to-recovered.

Automation may improve one segment of the chain; measure both that segment and overall incident outcomes.

### 4.4. Account for Adoption and Exceptions Accurately

Suppose 500 eligible runs occur, yet automation is used in only 80%:
- Eligible runs = 500.
- Adoption = 80%.
- Automated runs = 400.
- The remaining 100 runs earn zero automation time savings.

If 10% of automated runs fall back to manual handling, exception time must be subtracted from net benefit. Never treat all 400 runs as frictionless successes when exceptions occur.

## 5. Lifecycle Costs of Automation

### 5.1. Initial Build Costs

May include:
- Workflow and state model design.
- Writing code/scripts/configs.
- Connector/API integration.
- IAM, secrets, and permission design.
- Logging, metrics, alerting, and auditing.
- Security/privacy reviews.
- Documentation and training.
- Sandbox/staging testing.
- Game days and rollout.

Do not count only coding hours. Automation needing broad permissions, many dependencies, or formal approvals incurs significant integration and governance effort.

### 5.2. Operational and Maintenance Costs

Each period, account for:
- Monitoring errors and alerts.
- Updating APIs/schemas/metric names.
- Rotating IAM/secrets/certificates.
- Re-testing when services change.
- Reviewing permissions and audit logs.
- Handling incidents caused by the automation.
- Supporting users and training.
- Testing fallback/manual procedures.
- Retiring the automation when workflows obsolete it.

Automation without an owner quickly becomes unmaintained production infrastructure.

### 5.3. Exception and Rework Costs

Track:
- Failed runs.
- Timed-out runs.
- Retried runs.
- False positives/false triggers.
- Manual overrides.
- Outputs needing manual correction.
- Incidents induced by automation.

If automation saves 5 minutes across 90% of runs yet costs 30 minutes cleaning up the remaining 10%, expected net benefit can be low or negative.

### 5.4. Opportunity Cost and Complexity

A new workflow can:
- Add another service requiring on-call support.
- Introduce credentials or access surfaces.
- Increase coupling across systems.
- Complicate incident debugging.
- Generate extra alerts/noise.
- Cause skill atrophy on manual procedures.

Include these costs in assessments even when exact hours are hard to quantify. Record them qualitatively and require owner sign-off.

## 6. Assessing Pre- and Post-Automation Risk

### 6.1. Risks in the Current Process

Examples:
- On-call types the wrong region.
- Skipping a verification step.
- Reading stale metrics.
- Slow manual execution when speed matters.
- Missing audit trails.
- Handoffs dropping context.
- Repeated manual edits causing config drift.

Document probabilities/frequencies and impacts from evidence where available. Never assume automation eliminates all human errors.

### 6.2. New Risks Introduced by Automation

Common failure modes:
- **False triggers:** bad signals kick off actions.
- **Wrong scope:** actions hit the wrong region/service/tenant.
- **Stale inputs:** automation acts on outdated data.
- **Duplicate execution:** retries run the same action twice.
- **Race conditions:** multiple automations mutate state simultaneously.
- **Partial failures:** some instances apply changes while others do not.
- **Dependency amplification:** automation sends extra traffic into a struggling dependency.
- **Credential misuse:** overly broad rights or leaked secrets.
- **Silent failures:** workflow reports success though state never changed.
- **Runaway loops:** triggers/actions cycle endlessly.
- **Audit gaps:** unable to tell who/which automation changed what.
- **Fallback failures:** manual paths atrophy and fail when needed.

Every automation warrants a failure-mode review scaled to its blast radius.

### 6.3. Expected Loss and Risk Reduction

When reliable data exists and consequences share a common unit:

```text
expected_loss = event_frequency * probability_of_harm * impact_per_harm

risk_reduction =
  expected_loss_before
  - expected_loss_after
```

For multiple failure modes, sum across modes. Ensure probabilities and impacts share identical time horizons and units.

For example, expected downtime minutes/year works if harm is measured in downtime. Convert to currency only using Finance/Business-owner-approved methodologies.

If probability data is insufficient, use a qualitative risk register (likelihood, severity, detectability) and state confidence levels. Never invent fake probabilities just to make formulas look precise.

### 6.4. Residual Risk Must Be Explicitly Accepted

Even with guardrails, residual risk remains. Record:
- Remaining failure modes.
- Likelihood and impact.
- Maximum blast radius.
- Detection methods.
- Stop/rollback paths.
- Accountable owner accepting the risk.
- Re-review triggers.

Never assume "we wrote tests" equals zero risk.

## 7. Selecting the Right Automation Level

### 7.1. Five Practical Levels

| Level | How it operates | Example |
| --- | --- | --- |
| **L0 – Manual** | Humans execute and decide | Selecting failover strategy when context is unclear |
| **L1 – Assisted/read-only** | Automatically collects, aggregates, checks, and recommends | Gathering metrics/logs, building timelines |
| **L2 – Approval-gated** | Prepares action; authorized human approves before execution | Proposing queue pause or traffic shift |
| **L3 – Bounded autonomous** | Acts autonomously within allowlists, limits, and verified preconditions | Restarting a worker pool within safe quotas |
| **L4 – Autonomous critical path** | System decides and acts autonomously across broad scope | Automated failover under multi-signal policy |

L4 is viable only when reliability, safety engineering, rollbacks, observability, testing, and governance are mature. Never choose L4 merely because a task happens often.

### 7.2. Choosing by Consequence and Reversibility

| Task traits | Typically suitable level |
| --- | --- |
| Read-only, easily verifiable output | L1 |
| Small impact, reversible, clear scope | L2 or L3 |
| High impact yet proven policy and fail-safes | L2/L3; L4 only after deep evaluation |
| Irreversible, financial/data/security consequences | L0/L2 with approval and specialist owner |
| Ambiguous context or missing signals | L0/L1, keeping humans in control |

Final levels depend on organizational policy and risk appetite.

### 7.3. Separating Observe, Decide, and Act

- **Observe:** gather signals, check freshness, compute metrics, and build evidence.
- **Decide:** determine severity, scope, hypotheses, and select actions.
- **Act:** mutate traffic, configs, data, workers, or dependencies.

Automate `observe` first since side effects are minimal. `Decide` demands transparent policies and complete context. `Act` demands blast-radius guardrails.

### 7.4. Actions Requiring Tight Controls

Examples:
- Deleting/overwriting data.
- Replaying payments/refunds/captures.
- Altering schemas or running migrations.
- Shifting all traffic / failing over regions.
- Disabling security controls.
- Modifying IAM/credentials.
- Mass-retrying against overloaded providers.

These actions require approvals, idempotency, dry-runs, bounded scope, auditing, and verification; some must remain strictly manual.

## 8. Designing Automation Guardrails

### 8.1. Input Validation

Before executing:
- Incident ID and state are valid.
- Environment/service/region sit inside allowlists.
- Signals are fresh with sufficient coverage.
- Thresholds have versions and sources.
- Samples/denominators meet minimums.
- Zero hard safety blockers active.
- Caller holds matching permissions.

If inputs are missing or conflicting, fail closed on risky actions; never guess scope.

### 8.2. Idempotency and Concurrency Control

Automation requires:
- Idempotency keys per logical action.
- Locks/leases or compare-and-set to keep two runners from mutating concurrently.
- Bounded retries with backoff.
- Timeouts and cancellation.
- State machines tracking `requested`, `started`, `applied`, `verified`, `failed`.
- Detection of completed actions to prevent repeated side effects.

Never infinitely retry non-idempotent actions.

### 8.3. Blast-Radius Limits

Restrict:
- One region/cohort/worker pool at a time.
- Maximum traffic share.
- Maximum instance count.
- Concurrency/rate caps.
- Action duration.
- Self-retry limits.
- Parallel action limits.

Expand only after the previous gate passes with verified evidence.

### 8.4. Dry-Runs, Approvals, and Kill Switches

- Dry-runs reveal exact target scope.
- Approvals designate who holds authorization.
- Kill switches halt automation when signals or outputs look abnormal.
- Manual fallbacks allow teams to proceed when automation breaks.
- Rollbacks/compensations must be predefined whenever reversible.

Kill switches must be tested—not merely documented.

### 8.5. Observability and Auditing

Log:
- Trigger/source/time.
- Input snapshot and threshold version.
- Decision path.
- Actor/service identity.
- Approval and approver.
- Requested vs. applied action.
- `T_apply`/`T_effective`.
- Verification output.
- Retries/errors/overrides.
- Link to incident record.

Never log secrets or sensitive payloads.

### 8.6. Fail-Safe and Manual Fallbacks

When automation cannot determine state:
- Stop expanding actions.
- Never assume success.
- Hold or return to a safe state per policy.
- Notify IC/owner.
- Switch to tested manual procedures.
- Preserve evidence for investigation.

Fail-safe does not always mean "shut everything down"; safe state depends on the service and side effects.

## 9. Case Study 1: Automating Incident Evidence Collection

> **Figures below are hypothetical for training.** They illustrate the math, not universal benchmarks.

### 9.1. Baseline

An operations team gathers dashboards, deployment versions, error ratios, queue age, and top dependency errors whenever opening an incident.

In one year:
- 500 eligible runs.
- Human time per run: 8 minutes.
- Expected adoption rate: 80%.
- Automation writes evidence into the incident record; responder reviews: 1.5 minutes per run.
- Initial build/integration: 24 hours.
- Initial testing/security review/training: 6 hours.
- Maintenance and operational overhead: 5 hours/year.
- Average exception handling: 0.5 minutes per automated run.

### 9.2. Calculating Benefits

Automated runs:

```text
500 * 80% = 400 runs
```

Gross person-time saved before exceptions:

```text
400 * (8 - 1.5) minutes = 2,600 minutes
= 43.33 hours
```

Exception overhead:

```text
400 * 0.5 minutes = 200 minutes
= 3.33 hours
```

Net recurring time saved after maintenance and exceptions:

```text
43.33 - 3.33 - 5 = 35 hours/year
```

Net first-year time balance after build and test:

```text
35 - 24 - 6 = 5 hours
```

The automation breaks even in year one on person-time under this adoption assumption, yielding 35 hours/year in recurring savings before considering future cost changes.

### 9.3. Break-Even

Initial cost is 30 hours. Recurring maintenance/exception costs:
- Maintenance: 5 hours/year.
- Exceptions: 3.33 hours/year.
- Total recurring overhead: 8.33 hours/year.

Gross saving per automated run is 6.5 minutes; exception overhead per run is 0.5 minutes. Net saving per run before maintenance is 6 minutes.

Approximate first-year break-even runs:

```text
(30h + 5h maintenance) / (6 minutes per run)
= 35 / 0.1
= 350 automated runs
```

At 80% adoption, 350 automated runs equals roughly 438 eligible runs. The case projects 500 eligible runs and 400 automated runs, clearing break-even by 50 automated runs. This models person-time only; it does not yet count consistency, auditing, and faster evidence availability benefits.

### 9.4. Risks and Guardrails

Read-only automation:
- Read-only credentials.
- Service/region allowlists.
- Bounded time ranges and query caps.
- Freshness/coverage checks.
- No PII/secrets exported.
- Logs source, timestamp, and query version.
- Marks `UNKNOWN` if sources are stale or missing rather than filling zero.

Outputs enter the incident record for responder review; automation never changes severity or runs mitigations on its own.

### 9.5. Case 1 Conclusion

Strong candidate for L1 due to high frequency, stable procedure, verifiable outputs, and low side-effect risk. After piloting, measure adoption, exception rates, person-time, and evidence errors before expanding across services.

## 10. Case Study 2: Should Regional Failover Be Fully Automated?

> **Frequencies, durations, and costs below are hypothetical for training.**

### 10.1. Baseline and Time Benefits

Suppose:
- 4 failover candidates per year.
- Responder spends 10 minutes verifying, preparing, and shifting traffic.
- Automation cuts human hands-on time to 2 minutes.
- Gross person-time saved: 4 × (10 − 2) = 32 minutes/year.

Projected costs:
- Build/integration/security review: 80 hours.
- Testing/game days: 20 hours.
- Maintenance/on-call reviews: 16 hours/year.

On person-time alone, full automation never breaks even within any reasonable horizon under these numbers. However, if automation cuts elapsed downtime during a major outage, separate benefits may apply; measure them explicitly instead of assuming.

### 10.2. Real-World Risks

A bad failover can:
- Shift load to a region lacking headroom.
- Break session/state consistency.
- Trigger retry storms.
- Cause split-brain or write conflicts.
- Prolong DNS/connection draining.
- Divert traffic when the source region merely suffered telemetry loss.
- Prevent safe failback to the original region.

A single health signal or alert is insufficient to trigger full regional failover.

### 10.3. Appropriate Automation Level

Consider L1/L2:
- Automatically gather health, capacity, replication lag, and dependency signals.
- Generate a dry-run traffic shift plan.
- Check capacity headroom and data replication.
- Propose a small canary shift.
- IC/authorized owner approves the action.
- Automatically verify traffic distribution and halt if guardrails breach.

Consider L3/L4 only after extensive game days, failure-mode reviews, verified rollback/failback, and risk-owner approval. Under current baselines, full automation lacks economic justification on person-time.

### 10.4. Case 2 Conclusion

Infrequent, high-impact task with complex dependencies. Automating evidence gathering and proposal generation delivers value; fully automating traffic shifts lacks adequate risk/benefit justification.

## 11. Decision Model: Automate, Assist, or Keep Manual

### 11.1. Candidate Scoring Criteria

Score each criterion 1 to 5 with supporting evidence:
- Frequency.
- Current person-time.
- Process standardization.
- Input signal reliability.
- Output verifiability.
- Reversibility.
- Blast radius.
- Failure detection and stop speed.
- Build/maintenance cost.
- Expected adoption.

Never sum scores mechanically to bypass risk reviews. One hard safety concern can disqualify full automation even when total benefit scores high.

### 11.2. Benefit vs. Risk Matrix

| | Low, controllable risk | High or uncertain risk |
| --- | --- | --- |
| **High benefit** | Bounded automation pilot | Assist/approval-gated; mitigate risk first |
| **Low benefit** | Automate only if cheap and easy to maintain | Keep manual or drop the idea |

### 11.3. Decision Questions

1. Does the task occur often enough to repay build/maintenance?
2. Does it genuinely cut person-time or merely shift effort to reviews/exceptions?
3. Does it cut critical incident elapsed time?
4. Are inputs fresh, complete, and semantically stable?
5. Are outputs independently verifiable?
6. Are actions reversible/idempotent with bounded blast radius?
7. If automation goes wrong, how fast can we detect and stop it?
8. Who owns and accepts residual risk?
9. Does a tested manual fallback exist?
10. Is there pilot evidence before expanding?

### 11.4. Decisions Must Be Recorded

- Decision: `MANUAL` / `ASSIST` / `APPROVAL-GATED` / `BOUNDED-AUTO` / `FULL-AUTO`.
- Included and excluded scope.
- Baseline/time horizon.
- Net time benefit and assumptions.
- Pre/post risk and residual risk.
- Guardrails, approvals, and kill switches.
- Owner, reviewer, and risk approver.
- Pilot success/stop criteria.
- Review date and retirement criteria.

```mermaid
flowchart TD
    A[Select task and automation boundary] --> B[Measure baseline: frequency, person-time, elapsed time]
    B --> C[Estimate build, test, maintenance, and exception costs]
    C --> D[Assess pre/post risk and failure modes]
    D --> E{Sufficient net benefit and credible evidence?}
    E -- No --> F[Keep manual or improve process]
    E -- Yes --> G{Residual risk acceptable?}
    G -- No --> H[Lower automation level: assist/approval-gated]
    G -- Yes --> I[Select L1-L4 level and guardrails]
    H --> J[Shadow mode and bounded pilot]
    I --> J
    J --> K{Success metrics met, stop gates clean?}
    K -- No --> L[Stop/rollback, manual fallback, and review]
    K -- Yes --> M[Expand safely and re-measure]
    M --> N[Review lifecycle cost, risk, and retirement]
```

## 12. Piloting, Measuring, and Expanding

### 12.1. Run Shadow Mode First

Shadow mode:
- Automation reads inputs and generates proposals.
- Executes zero live actions.
- Compares outputs against human responder decisions.
- Logs false positives/negatives, missing signals, and latency.
- Evaluates coverage across services/regions.

Shadow mode exposes logic flaws before permitting side effects.

### 12.2. Pilot in a Small Scope

Pick:
- One service or one queue.
- One region or cohort.
- One on-call group.
- A bounded window with active owner tracking.
- Reversible, bounded actions.

Set stop conditions upfront. Never expand scope just because the first few runs worked.

### 12.3. Success Metrics

Track:
- Adoption rate.
- Person-minutes saved per eligible run.
- Elapsed time to evidence.
- Exception/override rate.
- False positive/negative rates.
- Action success and verification success.
- Incidents caused or amplified by automation.
- Maintenance hours.
- Manual fallback frequency.
- Risk/control findings.

Never treat total run counts as a success metric. An automation running often while emitting bad outputs adds negative value.

### 12.4. Stop, Roll Back, or Narrow

Halt a pilot on:
- Wrong-scope actions.
- Hard safety/security/data triggers.
- Stale telemetry or missing coverage.
- Retry loops or duplicate execution.
- Inability to verify effective state.
- False actions breaching guardrails.
- Maintenance cost exceeding benefit.
- Owner or fallback becoming unavailable.

After stopping, preserve evidence, restore manual procedures, and review before re-enabling.

## 13. Governance, Ownership, and Long-Term Operations

### 13.1. Ownership

Every automation needs:
- Product/service owner.
- Technical owner.
- On-call owner.
- Security/IAM reviewer.
- Risk approver for high-impact actions.
- Runbook and manual fallback owner.

Never list "platform team" generically without named accountable individuals.

### 13.2. Permissions and Secrets

- Least privilege.
- Separate read-only and mutating identities.
- Credential rotation.
- Short-lived credentials where supported.
- Audit logs.
- Approved secret stores.
- Never log tokens/payloads.
- Periodic access reviews.

### 13.3. Versioning and Change Management

- Version workflows and thresholds.
- Review when metrics/schemas/APIs change.
- Retest prior to production rollouts.
- Maintain rollback versions.
- Record change history.
- Notify on-call whenever automation behavior changes.
- Retire deprecated connectors/dependencies.

### 13.4. Periodic Reviews

On a recurring schedule:
- Run tests/chaos/game days within safe scopes.
- Test the kill switch.
- Verify manual fallbacks.
- Review false triggers and exceptions.
- Measure actual maintenance hours.
- Confirm owners and permissions.
- Re-benchmark benefits against updated baselines.

Previously useful automations can become obsolete as workflows or services evolve. Maintain retirement plans rather than keeping dead automation running forever.

## 14. Automation Assessment Templates

### 14.1. Decision Record Template

```text
AUTOMATION CANDIDATE:
SERVICE / INCIDENT WORKFLOW:
TASK BOUNDARY:
DECISION OWNER / RISK APPROVER:

BASELINE
- Eligible runs per period:
- Manual person-time per run:
- Elapsed time per run:
- Rework / exception rate:
- Evidence source and sample size:

PROPOSED AUTOMATION
- Automated steps:
- Human review/approval:
- Expected human time per run:
- Adoption assumption:
- Scope and exclusions:

LIFECYCLE COST
- Build/integration:
- Test/security/training:
- Maintenance per period:
- Operational overhead:
- Exception/fallback handling:

TIME BENEFIT
- Gross time saved:
- Net recurring time saved:
- First-period net:
- Break-even runs/date:
- Elapsed-time benefit (measured separately):

RISK
- Existing failure modes:
- New automation failure modes:
- Blast-radius limit:
- Reversibility/idempotency:
- Expected loss before/after (if evidence supports):
- Residual risk and approver:

GUARDRAILS
- Input validation/freshness:
- Allowlist/scope:
- Approval:
- Rate/concurrency limits:
- Kill switch:
- Audit/verification:
- Manual fallback:

PILOT
- Shadow mode duration:
- Success metrics:
- Stop conditions:
- Owner:
- Review date:

DECISION
- MANUAL / ASSIST / APPROVAL-GATED / BOUNDED-AUTO / FULL-AUTO
- Rationale:
- Next review / retirement condition:
```

### 14.2. YAML Template

```yaml
automation_assessment:
  id: "incident-evidence-collector"
  purpose: "TRAINING_ONLY"
  scope:
    services:
      - "checkout-api"
    actions:
      - "read-only evidence collection"
    excluded:
      - "severity decision"
      - "traffic or data mutation"
  baseline:
    eligible_runs_per_year: 500
    adoption_rate: 0.80
    manual_person_minutes_per_run: 8
    human_review_minutes_per_automated_run: 1.5
  lifecycle_cost_hours:
    build_and_integration: 24
    test_security_training: 6
    annual_maintenance: 5
  exception:
    minutes_per_automated_run: 0.5
  risk:
    input_freshness_required: true
    read_only_identity: true
    pii_export: false
    max_scope: "allowlisted service and region"
    manual_fallback: "incident evidence checklist"
  controls:
    dry_run: true
    audit_log: true
    kill_switch: true
    bounded_queries: true
  pilot:
    mode: "shadow_then_assisted"
    success:
      - "verified evidence completeness"
      - "net person-time saved"
      - "exception rate within approved limit"
    stop:
      - "wrong scope"
      - "stale input presented as valid"
      - "sensitive data exposure"
  decision:
    level: "L1_ASSISTED_READ_ONLY"
    owner: "named service owner"
    risk_approver: "designated role"
```

### 14.3. Risk Register Template

| Failure mode | Likelihood/evidence | Impact | Detection | Guardrail | Owner |
| --- | --- | --- | --- | --- | --- |
| Wrong region | No baseline yet | High | Scope validation | Allowlist + dry-run | Platform owner |
| Stale metric | Monitor in pilot | Medium/High | Freshness check | HOLD on stale | Observability owner |
| Duplicate action | Retry behavior | High | Idempotency/audit | Action key + lock | Automation owner |
| Partial rollout | Propagation delay | High | Runtime verification | Bounded rollout | Service owner |
| Credential misuse | Threat review | High | IAM audit | Least privilege | Security owner |

## 15. Postmortems and Automation Improvement

### 15.1. Retrospective Questions

- Did the baseline represent real frequencies and times?
- Did adoption match assumptions?
- Were savings person-time or only elapsed time?
- Were exceptions/rework overlooked?
- Were build/maintenance/security costs counted?
- Did automation genuinely cut MTTR or only shorten one step?
- Were input freshness/coverage sufficient?
- Were there false triggers, wrong scopes, duplicate actions, or partial failures?
- Did guardrails and the kill switch work?
- Were manual fallbacks kept ready?
- Did an owner accept residual risk?
- Should automation be downgraded or retired?

Never conclude "automation failed because someone misconfigured it." Inspect whether signal contracts, permissions, state machines, tests, ownership, and rollout controls were sufficient for safe operation.

### 15.2. Verifiable Improvement Actions

| Finding | Improvement | Verification method |
| --- | --- | --- |
| Inflated time savings | Separate person-time from elapsed time | Before/after time studies |
| Low adoption | Improve UX/on-call workflow integration | Track eligible vs. actual runs |
| High exceptions | Categorize exceptions and add manual branches | Pilot exception metrics |
| Stale inputs trigger actions | Freshness/coverage gates | Inject stale telemetry |
| Wrong scope | Allowlists and dry-runs | Region-mismatch tests |
| Duplicate execution | Idempotency/locking | Replay same trigger |
| Partial actions | Runtime verification | Delay propagation |
| Missing fallback | Maintain manual runbooks | Blind game days |
| Maintenance exceeds benefit | Simplify or retire | Lifecycle cost review |
| Unaccepted risk | Assign risk approver | Governance review |

### 15.3. Automation Evaluation Game Day

In sandbox/staging:
1. Run automation in shadow mode.
2. Inject stale and missing inputs.
3. Alter scope/region in payloads.
4. Send repeated triggers to verify idempotency.
5. Time out API dependencies.
6. Create partial failures where one instance keeps old config.
7. Pull the kill switch.
8. Switch to manual fallback.
9. Measure person-time, elapsed time, exceptions, and evidence quality.
10. Review blast radius and residual risk.
11. Update decision records and owners.

Never test failovers, payment replays, or production data mutations without approved authorization, scope, stop conditions, and rollbacks.

## 16. Pre-Automation Evaluation Checklist

- [ ] Task boundary clearly defined.
- [ ] Eligible frequency and adoption measured or labeled estimates.
- [ ] Baseline person-time and elapsed time separated.
- [ ] Median/p95 and exceptions/rework examined.
- [ ] Build, integration, testing, security, training, and maintenance costs counted.
- [ ] Net recurring and first-period benefits calculated.
- [ ] Break-even assumptions documented.
- [ ] MTTR claims not extrapolated solely from task savings.
- [ ] Pre/post risk and failure modes assessed.
- [ ] Input freshness, coverage, scope, and semantics validated.
- [ ] Actions have idempotency, timeouts, bounded retries, and concurrency controls.
- [ ] Blast radius and allowlists bounded.
- [ ] Approvals, dry-runs, kill switches, and audits included as needed.
- [ ] Effective state verified post-action.
- [ ] Manual fallback has an owner and is tested.
- [ ] Residual risk accepted by an accountable owner.
- [ ] Pilot defines success metrics and stop conditions.
- [ ] Review dates and retirement criteria defined.

## 17. Self-Check Exercises and Suggested Answers

**Exercise 1 – Task frequency.** A task occurs twice a year, saving 3 minutes each time. Should you spend 40 hours building automation?

**Hint:** Unjustified on person-time. Six minutes/year never repays 40 build hours unless independently proven major risk-reduction or elapsed-time benefits exist.

**Exercise 2 – Person-time vs. elapsed.** A task lasts 12 minutes, with 4 minutes hands-on and 8 minutes waiting. Automation eliminates only typing. How much person-time is saved?

**Hint:** At most 4 minutes per run, not 12 minutes. Measure elapsed-time benefits separately.

**Exercise 3 – Gross savings.** 400 automated runs save 6.5 minutes per run. Gross savings?

**Hint:** 2,600 minutes = **43.33 hours**.

**Exercise 4 – Exception overhead.** 400 runs incur 0.5 minutes of exception handling per run. Cost?

**Hint:** 200 minutes = **3.33 hours**.

**Exercise 5 – Net recurring.** Gross 43.33 hours, exceptions 3.33 hours, maintenance 5 hours/year. Net recurring?

**Hint:** 43.33 − 3.33 − 5 = **35 hours/year**.

**Exercise 6 – First-year balance.** Net recurring 35 hours, build 24 hours, testing 6 hours. First-year net?

**Hint:** 35 − 24 − 6 = **5 hours**.

**Exercise 7 – Adoption.** 500 eligible runs with 60% adoption. Expected automated runs?

**Hint:** 500 × 0.60 = **300 runs**. The remaining 200 earn zero automation savings.

**Exercise 8 – Break-even.** Upfront + maintenance cost is 35 hours; net saving per run before maintenance is 6 minutes. How many runs break even?

**Hint:** 35 hours / 0.1 hours per run = **350 runs**.

**Exercise 9 – False triggers.** Automation auto-fails over based on a single latency alert. Risks?

**Hint:** False triggers can shift traffic when the target region lacks capacity or telemetry glitched. Requires multi-signal confirmation, capacity gates, scope, approval, and staged shifts.

**Exercise 10 – Read-only automation.** Collecting logs/metrics containing PII. Can you use broad credentials for convenience?

**Hint:** No. Enforce least privilege, aggregated/pseudonymized outputs, restricted evidence links, and auditing.

**Exercise 11 – Idempotency.** Workflow times out and retries a refund action. What is needed?

**Hint:** Logical operation idempotency key, state checks, bounded retries, and reconciliation before retrying side effects.

**Exercise 12 – Partial failure.** 8/10 instances get the new config while two retain the old config. Can automation report success?

**Hint:** No. Verify effective state across the entire scope, flag partial failure, and stop expansion.

**Exercise 13 – Stale inputs.** 10-minute-old metrics drive scaling/failover. Guardrail?

**Hint:** Freshness/coverage validation; stale inputs trigger `HOLD`/stop rather than assuming old values reflect current state.

**Exercise 14 – High frequency, high risk.** A frequent task can irreversibly delete data. Should it be fully automated?

**Hint:** Never decide by frequency alone. Keep manual or approval-gated with dry-runs, scope limits, backups, audits, and specialist sign-off.

**Exercise 15 – MTTR claims.** Automation trims 5 minutes off evidence gathering. Can you claim MTTR dropped 5 minutes?

**Hint:** Not yet. Measure full incident timelines—decisions, dependency waits, action/effective/recovery phases—before claiming MTTR drops.

**Exercise 16 – Maintenance costs.** Automation saves 20 hours yet takes 25 hours/year to maintain. Decision?

**Hint:** Net time benefit is minus 5 hours before other factors; simplify, cut maintenance, or retire unless risk/quality benefits justify it.

**Exercise 17 – Risk expected loss.** Frequency 2 events/year, 10% chance of harm per event, 5 hours downtime impact. Expected downtime loss?

**Hint:** 2 × 10% × 5 = **1 expected downtime hour/year** under stated independence and impact assumptions.

**Exercise 18 – Residual risk.** Automation has a kill switch that has never been tested. Can the guardrail be considered ready?

**Hint:** No. Kill switches and manual fallbacks must be tested in safe environments.

**Exercise 19 – L1 vs. L2.** Automation aggregates metrics and recommends pausing a queue. Which level?

**Hint:** Gathering/recommending is L1; executing after an authorized human approves makes the action L2.

**Exercise 20 – L3 bounded.** When can a reversible action run at L3?

**Hint:** When scope allowlists, reliable triggers, idempotency, rate limits, observability, stop/rollbacks, owners, and pilots are proven.

**Exercise 21 – Zero adoption.** Automation saves 10 minutes per run, yet on-call ignores it because it sits outside the incident tool. Issue?

**Hint:** Low actual adoption; base benefit on real usage and fix integration/UX before projecting savings.

**Exercise 22 – Risk vs. time.** Failover automation saves 32 minutes/year with a massive blast radius. What to pick?

**Hint:** Never fully automate for tiny time savings. Choose assisted/approval-gated and prove risk controls.

**Exercise 23 – Retirement.** Workflow APIs changed, the old automation has no owner, and metrics drifted. Action?

**Hint:** Disable under a change plan, retain manual fallback, audit dependencies, and retire once zero callers remain.

**Exercise 24 – Decision record.** An automation shows 35 hours/year recurring net, 5 hours year-one net, read-only, 80% adoption, low exceptions. Suitable level?

**Hint:** L1 assisted/read-only is well suited to pilot and measure further. Never infer authority to mutate production from time savings alone.

---

**Remember:** **Evaluating automation benefits based on real time and risk** requires measuring frequency, person-time, elapsed time, adoption, exceptions, and lifecycle costs. Calculate net savings after build/testing/maintenance; assess failure modes, blast radius, reversibility, and residual risk. Automate `observe` first, approval-gate impactful actions, and increase autonomy only when pilots prove guardrails hold. If benefits fail to cover costs or risks remain uncontrolled, keep it assisted/manual or skip building it.
