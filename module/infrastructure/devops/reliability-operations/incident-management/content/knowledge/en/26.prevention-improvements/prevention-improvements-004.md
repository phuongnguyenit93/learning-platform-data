# Setting Verifiable Acceptance Criteria for Corrective Actions

After a payment incident, an engineering team creates an action item: "Fix retries to prevent duplicate transactions." The ticket is assigned, code merges, unit tests pass, and status moves to `Done`. Yet when the provider times out after already capturing funds, the service still does not know whether the transaction succeeded or failed. The client retries with a fresh request, creating a second payment effect. The team completed the coded change described, yet **the risk the action was meant to eliminate remains**.

The flaw lies in the acceptance criteria. "Fix retries" fails to specify which state must be protected, which fault conditions must be tested, which side effects are forbidden, and what evidence proves correct behavior. An action can be reliably verified only when its criteria answer:

1. **Which behavior or state must hold true after the change?**
2. **Under what conditions and across what scope?**
3. **Which thresholds, deadlines, or invariants must be maintained?**
4. **What must never happen?**
5. **What evidence proves it?**
6. **Who confirms it, and what residual risk remains?**

Strong acceptance criteria turn a corrective proposal into a **testable contract among implementer, system users, and verifier**. They prevent situations where code merges while user journeys still fail, dashboards look green because telemetry is missing, or a mitigation lowers load while breaking transaction correctness.

This lesson belongs to the **Prevention and Improvements** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command through investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvements, and response drills.

**After this lesson, you can:**

- Turn a risk statement into outcomes, invariants, and acceptance criteria.
- Write criteria with triggers, scopes, conditions, thresholds, and observable results.
- Separate implementation checklists, functional acceptance, and effectiveness evidence.
- Design test matrices covering happy paths, negative paths, boundaries, concurrency, and partial failures.
- Select appropriate metrics, denominators, cohorts, time windows, and no-data behavior.
- Verify changes across correctness, performance, security, operations, and rollout.
- Gather evidence, record residual risk, and make transparent `Done`/`Not Done` decisions.

## 1. Action Acceptance Checks Outcomes, Not Steps Completed

An action can produce multiple deliverables: code, configs, dashboards, alerts, runbooks, and training. Deliverables show what the team built; acceptance criteria determine **whether those deliverables achieve the corrective objective**.

| Concept | Question | Example |
|---|---|---|
| **Task/checklist** | Which steps did the team execute? | Added metric, wrote alert rule, merged PR. |
| **Implementation complete** | Where was the change deployed? | Alert deployed in regions A and B. |
| **Acceptance criteria** | What behavior/outcome must be true? | Alert fires when a logical payment breaches its deadline, and stays silent on request retries if the operation finishes on time. |
| **Effectiveness evidence** | Did actual risk drop? | Timeout-after-capture game day creates zero duplicate effects; overdue unknowns are detected within target. |
| **Residual risk** | What can still happen? | Prolonged provider outages can keep operations pending, requiring reconciliation. |

### 1.1. Example: "Add Alert" Is Not Acceptance

Checklist:

- [ ] Create Prometheus rule.
- [ ] Add dashboard.
- [ ] Notify on-call.

Acceptance:

- When a logical operation remains pending past the defined business deadline, the alert fires within the approved detection target.
- The alert includes service, provider, region, operation class, and runbook link without sensitive data.
- When operations complete on time, the alert does not fire.
- When telemetry lacks samples, the system flags no-data/coverage gap rather than reporting healthy.
- Alert tests verify routing to the right rotation and confirm responders can locate evidence.

### 1.2. Criteria Must Tie Directly to the Targeted Risk

If the risk is duplicate payments, acceptance must check **at-most-one side effect** across retries, timeouts, and duplicate callbacks—checking HTTP 200 alone is insufficient. If the risk is tenant starvation, acceptance must measure per-tenant fairness—higher total queue throughput does not prove starvation ended.

## 2. Start from the Risk Statement and Outcome

Before writing criteria, revisit the risk statement:

> When **[trigger]**, due to **[weakness]**, the system can **[failure/propagation]**, causing **[user/business impact]** across **[scope]**.

Then translate it into an outcome:

> After the change, when **[relevant condition]** occurs, the system must **[desired safe behavior]** within **[scope/bounds]**, preserving **[invariant]**, and producing **[evidence]** for verification.

### 2.1. Example: Turning Risk into Outcome

**Risk:** When the provider times out after capture, the payment service may not know the final state and users may retry, causing duplicate charges.

**Desired outcomes:**

- Every logical payment operation keeps a stable reference across retries.
- Timeouts after submission are never treated as certain failure.
- Operations move to pending/unknown and enter reconciliation.
- One logical operation creates at most one payment effect.
- Users see accurate status without prompts to resubmit while outcome is unclear.

### 2.2. Outcomes Must Be Observable

Avoid vague outcomes:

- "System is more stable."
- "Safe retries."
- "Sufficient monitoring."
- "Better runbook."

Replace with observable ones:

- Attempts per logical operation never exceed budget.
- Duplicate payment effects equal zero across defined test scenarios.
- Pending operations past deadline are detected and assigned a reconciliation owner.
- Alerts route to the right rotation within the target time.
- Responders complete runbook steps in a game day without performing unsafe actions.

## 3. Distinguishing Acceptance Criteria from Effectiveness Measures

These two layers complement each other:

| | Acceptance Criteria | Effectiveness Measure |
|---|---|---|
| **Goal** | Verify the change meets defined requirements. | Verify the control reduces risk under real/representative conditions. |
| **Timing** | Prior to / at release and acceptance. | Post-rollout, during game days, and in ongoing operations. |
| **Example** | Retry policy honors deadlines and idempotency. | Provider latency spikes while zero duplicates appear and checkout keeps SLO. |
| **Evidence** | Unit/integration/contract tests, reviews, deployments. | Game days, production metrics, audits, recurrence/impact trends. |

### 3.1. Acceptance Can Pass While Effectiveness Still Needs Observation

Integration tests may prove a code path creates no duplicates. Yet real traffic brings older client versions, multiple regions, and varying provider behavior. Therefore:

- Acceptance verifies the defined test scope.
- Rollout validation verifies deployment across target scope.
- Effectiveness review confirms the control continues working under real load.

Do not hold tickets open indefinitely waiting for a rare incident to recur. Accept using tests and leading indicators, then track lagging outcomes periodically.

### 3.2. Never Swap Out Acceptance Criteria After a Test Fails

If initial criteria cannot be met, stop and record a decision:

- Which condition failed?
- Must the risk statement be updated?
- What limits does the current approach have?
- Must scope or design change?
- Who holds authority to approve changes?
- How is residual risk managed?

Never lower thresholds or delete negative tests merely to close a ticket.

## 4. Anatomy of a Strong Acceptance Criterion

A testable criterion usually includes:

1. **Trigger/precondition:** starting condition.
2. **Scope:** service, route, tenant, region, version, or cohort.
3. **Action/behavior:** what the system or operator must do.
4. **Expected result:** target state or outcome.
5. **Threshold/time bound:** limit, deadline, latency, or detection window.
6. **Guardrail/invariant:** what must never be violated.
7. **Evidence method:** test, metric, log, audit, or exercise.
8. **Pass/fail rule:** clear rule for the verifier.

### 4.1. Sentence Template

> **When** [trigger] on [scope], the system must [behavior] within [time/threshold], while preserving [invariant/guardrail]. Criterion passes when [measurable result] is confirmed via [evidence] in [environment/window].

### 4.2. Concrete Example

> When the provider returns 429 or times out on a payment request, the service retries only classified transient errors, never exceeds the logical operation's retry budget, and keeps the same idempotency reference. When the provider may have captured funds before the response timed out, the operation enters pending/unknown and undergoes reconciliation; tests must prove one logical operation creates zero duplicate effects.

### 4.3. Do Not Pack Multiple Independent Pass/Fail Checks into One Criterion

If one sentence bundles retry budget, dashboard, alert, runbook, training, and rollback, verifiers struggle to pinpoint what failed. Split into distinct outcome criteria, while keeping them under the same action when all are required for the deliverable.

## 5. Writing Given–When–Then to Eliminate Ambiguity

`Given–When–Then` specifies behavior in context:

- **Given:** initial state and preconditions.
- **When:** event/trigger occurs.
- **Then:** observable outcome.

Example:

~~~gherkin
Feature: Idempotent payment submission

Scenario: Provider captures payment but response times out
  Given a logical payment operation has a stable idempotency key
  And the provider may have committed the capture
  When the response times out before the service receives confirmation
  Then the operation is recorded as pending or unknown
  And the service does not create a new logical payment operation
  And reconciliation can query the final provider outcome
  And no second payment effect is created for the same operation
~~~

### 5.1. Write Scenarios Around Behavior, Not Implementation

Scenarios should not force specific classes, methods, or database tables unless those are part of an external contract. Acceptance should describe behavior meaningful to users and the system. Design reviews and implementation tests verify internal structure.

### 5.2. Every `Then` Needs Evidence

| `Then` | Suggested Evidence |
|---|---|
| Operation recorded as pending/unknown | Integration test + durable state query. |
| No new logical operation | Trace/reference assertion. |
| Reconciliation can query outcome | Provider sandbox contract test. |
| No second payment effect | Provider/mock ledger + idempotency assertion. |

### 5.3. Scenario Outlines for Multiple Variants

~~~gherkin
Scenario Outline: Retry policy respects provider response
  Given a payment operation has a stable reference
  When the provider returns <response>
  Then retry behavior is <behavior>
  And the operation state is <state>

Examples:
  | response        | behavior              | state       |
  | HTTP 429        | respect Retry-After   | retryable   |
  | connect timeout | bounded retry         | unknown     |
  | validation 400  | do not retry          | rejected    |
  | HTTP 503        | bounded backoff       | retryable   |
~~~

Values and mappings in examples must reflect real provider contracts. Never assume every 503 is safe to retry or every timeout means the request never committed.

## 6. Defining Scope and Cohorts Before Picking Thresholds

A threshold without scope invites misinterpretation. Specify:

- Service, API, route, or user journey.
- Region/zone.
- Tenant tier or customer cohort.
- Client/app version.
- Dependency/provider.
- Environment (unit, staging, sandbox, canary, production).
- Workload mix and traffic level.
- Data state/transaction type.

### 6.1. Example

Insufficient:

> Payment success rate must exceed 99%.

Clearer:

> For logical payment operations in the checkout journey, segmented by provider and region, the share reaching final successful outcome within the business deadline must meet the approved SLO across measurement windows with minimum sample coverage. Pending/unknown never counts as success; no-data must be reported separately.

### 6.2. Do Not Let Aggregates Mask Broken Cohorts

If 99% of traffic in region A succeeds while 1% in region B fails 100%, aggregate success still hovers near 99%. Acceptance must inspect the cohorts targeted by the risk statement.

### 6.3. Cohorts Need Enough Samples

For low-traffic tenants, a single error swings percentages wildly. Define:

- Minimum sample count.
- Minimum observation window.
- Confidence intervals or low-volume handling.
- Fallback from ratios to counts/oldest age under low samples.
- No-data state.

Never declare "100% success" from a single sample.

## 7. Choosing the Right Metrics and Denominators

Metrics must match the entity at risk. In business workflows, distinguish **request, attempt, and logical operation**.

### 7.1. Request Success Differs from Logical Operation Success

One logical payment operation may involve three HTTP attempts. Two attempts time out, and the third succeeds. The request-level error rate is 2/3, yet the logical operation may succeed on time. Conversely, HTTP 200 might only confirm request receipt, not payment capture.

### 7.2. Denominators Must Match Numerator Units

Example:

\[
\text{Logical success ratio}=
\frac{\text{Logical operations reaching final success within deadline}}
{\text{Eligible logical operations in cohort}}
\]

Never divide successful attempts by logical operations. Never count one operation multiple times because of retries.

### 7.3. Pending/Unknown Is Not Success

Define states explicitly:

- Accepted/received.
- In progress.
- Pending/unknown.
- Final success.
- Final failure.
- Rejected before processing.
- Cancelled/expired.

For user-outcome metrics, handle pending/unknown per contract: as not-yet-final, overdue failure, or a dedicated bucket. Never treat HTTP 202/accepted as business success.

### 7.4. Denominator Exclusions

Document:

- Requests/operations excluded for invalid input?
- Are internal health checks included?
- Are synthetic probes mixed into production user metrics?
- Are user-cancelled operations excluded?
- Which key deduplicates duplicate events?
- How do late-arriving outcomes update measurement windows?

Every exclusion needs justification—never tweak exclusions arbitrarily to inflate ratios.

## 8. Selecting Justified Thresholds and Time Windows

A criterion like "latency under 500 ms" needs a basis: SLO, business deadline, baseline, capacity test, or contract. Thresholds should never be chosen merely to pass easily.

### 8.1. Sources for Thresholds

- SLOs/SLIs agreed upon by service owners and business.
- Customer or provider contracts/SLAs.
- Business deadlines (payments, orders, settlements, notifications).
- Capacity/load tests on representative workloads.
- Production baselines and normal variance.
- Security, privacy, and data-integrity policies.
- Approved recovery time/point objectives.

### 8.2. Percentiles vs. Aggregates

For latency, p95/p99 reveal tail behavior better than means. Still, percentiles need adequate samples within the same cohort and window. Under very low volume, report counts, ranges, or no-data rather than interpreting p99 from a handful of requests.

### 8.3. Time Windows

Match windows to the failure mode:

| Failure Mode | Suitable Window / Observation |
|---|---|
| Burst / queue spike | Seconds/minutes, oldest age, growth rate. |
| Payment/order deadline | Aligned with business deadline and logical lifecycle. |
| Memory leak | Hours/days under steady load and peak cycles. |
| Cache stampede | TTL expiry/burst window, origin requests, cache state. |
| Data reconciliation | Settlement/business cycle, late-arriving records. |
| Failover | Time to detect/switch, stabilization, consistency window. |

### 8.4. Avoid Short Windows That Hide Regressions

A 30-second test can pass before memory leaks or backlog growth appear. Run soak/load tests or repeated cycles when risk accumulates over time.

### 8.5. Hysteresis and Alert Recovery

When acceptance includes alert thresholds, specify:

- Trigger threshold.
- Evaluation window.
- Persistence/`for` duration.
- Clear/recovery threshold.
- Cooldown/suppression.
- No-data behavior.

Test both alert firing and clean resolution without endless flapping.

## 9. No-Data, Telemetry Coverage, and Unknown States

Missing data does not mean a healthy system. A metric can vanish because a service stopped emitting, a collector broke, or a label changed.

### 9.1. Telemetry Acceptance

- Metrics emit samples whenever expected workload exists.
- Label dimensions stay stable without unbounded cardinality.
- Collector/exporter failures emit dedicated signals.
- No-data renders as `unknown`/coverage gap.
- Dashboards display sample counts and last-seen timestamps.
- Alert tests cover absent and stale metrics.

### 9.2. Example

Insufficient:

> Alert if payment failure rate exceeds 2%.

Clearer:

> Within provider/region cohorts having sufficient samples, if the logical payment failure/overdue ratio exceeds the approved threshold over the evaluation window, the alert must fire. If sample counts fall below floor or metrics stop updating within the freshness window, emit a coverage/no-data warning rather than showing 100% success.

### 9.3. Never Coerce Unknown into Pass or Fail Arbitrarily

`Unknown` is a meaningful state. For payments, orders, or data pipelines, define:

- Who owns `unknown` states?
- When does it become overdue?
- What is the reconciliation/inquiry mechanism?
- When does it transition to final failure or success?
- Is manual review needed?
- What do users see?

Acceptance must verify state transitions and audit trails, not just error totals.

## 10. Test Matrix: Happy Paths, Negative Paths, and Failure Boundaries

A single test rarely proves a corrective action. Use a test matrix covering the conditions that caused the incident plus variants that could defeat the control.

### 10.1. Test Categories

| Category | Purpose | Example |
|---|---|---|
| **Happy path** | Normal behavior still works. | Single successful payment. |
| **Negative path** | Reject invalid inputs/behaviors. | Invalid payment request does not retry. |
| **Boundary** | Test limits. | Attempts exactly equal to budget; deadline at edge. |
| **Concurrency** | Test contention/parallelism. | Two requests with same idempotency key. |
| **Retry/replay** | Test repetition and delivery semantics. | Duplicate callbacks; retry after timeout. |
| **Partial failure** | Part succeeds while part fails. | Provider captures yet response drops. |
| **Dependency failure** | External component fails/slows/drops. | 429, 503, connection reset, DNS failure. |
| **Recovery** | Restoration and reconciliation. | Provider recovers; pending operation resolves. |
| **Regression** | Existing behavior stays unbroken. | Checkout latency and other providers keep SLO. |
| **No-data/observability** | Check telemetry gaps. | Stale metrics, exporter down. |

### 10.2. Matrices Must Trace to the Failure Timeline

Follow the incident sequence:

1. Client sends payment request.
2. Gateway forwards request.
3. Provider receives and captures.
4. Response times out.
5. Client/gateway retries.
6. Service records uncertain state.
7. Callback or status inquiry arrives late.
8. Reconciliation writes final state.

At each step ask: what can fail before/after commit? Could the request resend? Could side effects repeat? Is state durable? Is evidence sufficient?

### 10.3. Do Not Test Only the Exact Incident Error

Even if the incident started with a provider timeout, retry-policy fixes must test 429, 503, connection reset, slow responses, duplicate callbacks, and partial commits. Testing one symptom misses the failure mechanism.

## 11. Acceptance for Prevention Actions

Prevention actions cut likelihood or eliminate weaknesses. Acceptance must prove the trigger/vulnerability is controlled within scope.

| Action | Suggested Acceptance |
|---|---|
| Retry budget | Attempts/logical op stay within budget across all test response classes; deadline propagation preserved. |
| Idempotency | Same logical key across retries/duplicates produces at most one side effect; replays keep state valid. |
| Config validation | Out-of-policy configs blocked pre-deploy with clear errors and owners. |
| Schema compatibility | Old/new clients run concurrently during rollout without losing fields/state. |
| Query/index fix | Execution plans and latency on representative load/data meet guards; correctness unchanged. |
| Bounded queue | Producers cannot build backlogs past bound; admission responses have explicit semantics. |
| Tenant fairness | One tenant's burst never pushes other tenants past fairness/deadline criteria. |

### 11.1. Test Invariants, Not Just Implementation

Example invariants:

- One logical payment operation never produces two capture effects.
- An order has only one valid final state.
- Tenant A cannot consume worker capacity reserved for Tenant B.
- Event replays never multiply side effects.
- Production configs always conform to approved policy.

Test invariants across layers: unit, integration, contract, concurrency, migration, and end-to-end.

### 11.2. Prevention Can Still Need Rollout Guards

Pre-deploy acceptance can pass while production rollout triggers regressions. Add:

- Canary scope and sample requirements.
- Stop/rollback thresholds.
- Compatibility checks.
- Config snapshots and rollback steps.
- Designated rollout owner.

## 12. Acceptance for Mitigation and Containment Actions

Mitigation cuts blast radius or consequences when faults happen. Criteria must prove **failures can still occur while remaining bounded**.

| Action | Suggested Acceptance |
|---|---|
| Bulkhead | Saturation of dependency A never exhausts pool/worker budget for dependency B. |
| Circuit breaker | Past trip threshold, calls are throttled; half-open probes run safely; recovery avoids thundering herds. |
| Rate/concurrency limit | Excess load is rejected/deferred per policy; accepted core load stays within SLO. |
| Bounded queue | Queue size/age stays bounded; backpressure and DLQ behavior are clear. |
| Graceful degradation | Secondary features degrade while core journeys and data invariants hold. |
| Failover | Traffic shifts within threshold; target has capacity; data consistency meets approved RPO/RTO. |
| Rollback | Previous version/config restores cleanly; schema/data compatibility prevents data loss. |

### 12.1. Measure Rejected and Deferred Demand Too

A rate limiter can make accepted-request latency look great by rejecting half the users. Acceptance must check:

- Goodput.
- Rejected/deferred demand.
- Queue age.
- User journey outcomes.
- Fairness by tenant/priority.
- Data correctness.

### 12.2. Mitigations Must Not Break Core Invariants

Stale caches cut latency yet must not serve outdated payment/order state where contracts require freshness. Degraded modes need explicit rules per data class.

## 13. Acceptance for Detection and Alerting Actions

Detection actions must verify both **signal correctness and operational actionability**.

### 13.1. Signal Correctness

- Metrics count the intended entity (request, attempt, or logical operation).
- Numerators and denominators match scope.
- Labels cover service, region, provider, and tenant class appropriately.
- Late/duplicate events do not double count.
- Thresholds cite sources and time windows.
- No-data/stale samples are detected.

### 13.2. Alert Actionability

- Severity and owner/rotation assigned.
- Context sufficient for triage.
- Runbook link and first checks attached.
- Zero PII or secrets in payloads.
- Sensible deduplication/grouping.
- Explicit clear conditions and recovery behavior.
- Alert tests verify notification routing.

### 13.3. Precision and Coverage

Alerts can be overly noisy (false positives) or overly loose (missing impact). Include:

- Positive cases that must fire.
- Negative cases that must stay silent.
- No-data/stale tests.
- Sample coverage checks.
- Paging policies/notification targets.
- Tuning/rollback plans.

Never promise an absolute zero false-positive rate without data; define review targets and windows instead.

## 14. Acceptance for Recovery and Data Correctness

Recovery actions must prove accurate final state, not just that services respond.

### 14.1. Data Invariants

Examples:

- Zero duplicate transactions/charges.
- Zero lost accepted operations.
- Valid order state transitions.
- Ledger reconciles with provider records.
- Tenant isolation preserved.
- Replay/reprocessing creates no duplicate side effects.

### 14.2. Reconciliation Acceptance

- Every unknown operation has a stable reference.
- Status inquiries enforce timeout/retry budgets.
- Final states update idempotently.
- Mismatches are quarantined/escalated.
- Audit trails capture source, timestamp, and decision.
- Backlogs track oldest age and owner.
- Manual interventions carry approval and evidence.

### 14.3. Recovery Completion Differs from Service Health

Database CPU returning to normal does not prove all orders/payments resolved. Check:

- User-facing journeys.
- Remaining pending/unknown logical operations.
- Data reconciliation.
- Backlog/queue draining.
- Cohort/region/version coverage.
- Downstream consistency and side effects.

## 15. Acceptance for Runbooks, Training, and Operational Readiness

A runbook may exist yet remain unfindable or unsafe to run. Training may occur without proving competence.

### 15.1. Runbook Acceptance

- Clear trigger and scope.
- Preconditions/permissions listed.
- Commands state expected outputs and side effects.
- Abort/rollback conditions included.
- Escalation owner listed.
- User/data recovery verification steps included.
- Links to dashboards/alerts work.
- Responders execute it successfully in exercises.

### 15.2. Training / Exercise Acceptance

- Scenario simulates a relevant failure mechanism.
- Participants have explicit roles and decision authority.
- Rubric grades triage, communication, containment, and verification.
- Hazardous steps run in sandboxes/safe environments.
- Gaps spawn new owned actions.
- Retests verify improved capability.

### 15.3. Do Not Verify Competence via Attendance

Headcount is an output, not proof of capability. Observe that responders:

- Recognize impact.
- Pick the right escalation/IC.
- Avoid blind retries/rollbacks.
- Preserve data invariants.
- Verify recovery.
- Log timelines and communicate per policy.

## 16. Acceptance for Rollout, Canary, and Rollback

An action can pass tests yet fail in rollout due to config drift, traffic mix, data volume, or client versions differing from test environments.

### 16.1. Rollout Acceptance

- Canary scope defined by region, tenant, or percentage.
- Sample size sufficient to judge.
- User/business SLIs watched alongside dependency/resource signals.
- Stop conditions and rollback thresholds clear.
- Designated on-call/decision owner during rollout.
- No expansion when telemetry coverage is insufficient.
- Rollback plan and data/schema compatibility verified.

### 16.2. Stop / Rollback Conditions

Examples:

| Signal | Action |
|---|---|
| Logical success SLI breaches error-budget guard | Pause rollout, evaluate rollback. |
| Duplicate effect or data invariant violation | Stop immediately, trigger incident/data-safety procedure. |
| Pool saturation or queue oldest age crosses guard | Do not expand cohort; inspect capacity/mitigation. |
| Canary telemetry no-data | Halt expansion due to insufficient evidence. |
| Error/latency spike with low samples | Hold canary, gather more evidence per policy. |

Thresholds require service/business owner approval per SLO and risk. Examples above are not universal defaults.

### 16.3. Rollback Acceptance

Do not test only the rollback button:

- Are prior versions/configs still deployable?
- Are schemas backward-compatible?
- Can old versions read newly written events/messages?
- How are in-flight operations handled?
- Can feature flags disable at the exact scope?
- Does rollback risk data loss or duplicates?
- Post-rollback, are user journeys and data state verified?

### 16.4. When Rollback Is Unsafe

If migrations are irreversible or data formats incompatible, acceptance must define forward-fix, restore/reconcile, and decision authority. Never mark "rollback supported" without testing it.

## 17. Acceptance for Security, Privacy, and Access Control

Corrective actions can touch telemetry, logs, runbooks, automation, or permissions. Verify no new risks appear.

### 17.1. Security Acceptance

- Only authorized services/roles access data and operations.
- Least privilege preserved.
- Zero secrets/tokens in logs, metric labels, traces, or tickets.
- Audit events record actor, action, timestamp, and result.
- Automation cannot run destructive commands out of scope.
- Break-glass access carries expiry and review.

### 17.2. Privacy / Data Minimization

- Zero raw PII in metric labels.
- Logs/traces keep only necessary fields.
- Retention aligns with policy.
- Per-tenant dashboards enforce access control.
- Evidence links do not widen viewing permissions.

### 17.3. Automation Acceptance

For runbook automation or remediation bots:

- Dry-run/preview displays targets and impact.
- Scope allowlists enforced.
- Confirmation/approval matches hazard level.
- Automation retries/idempotency defined.
- Recovery paths exist for timeouts/partial execution.
- Complete audit trails.
- Working abort/kill switches.

## 18. Test Data and Verification Environments

Acceptance is credible only when data and environments represent the failure mechanism adequately.

### 18.1. Test Data

- Reflects production volume/cardinality.
- Includes edge cases and malformed records.
- Includes tenant skew/hot keys where relevant.
- Includes late, duplicate, and out-of-order events.
- Includes pending, unknown, and partial-commit states.
- Anonymized or synthetic per policy.

### 18.2. Environment Parity

Document differences among:

- Unit/local.
- Integration tests.
- Contract sandboxes.
- Staging/pre-production.
- Canary.
- Production observation.

Passing staging with 100 operations does not prove queue fairness at 10 million events or production provider quotas. When production cannot be mirrored, document limitations and add canary/guarded rollouts.

### 18.3. Do Not Use Production Data Recklessly

Protect live data:

- Never run destructive tests against live customer records.
- Use sandbox/synthetic accounts for payments.
- Mask/tokenize data where needed.
- Require approvals and blast-radius guards for production experiments.
- Archive test evidence without copying secrets or PII.

## 19. Flaky Tests, Test Quality, and False Confidence

A single passing run is not always sufficient evidence. Flaky tests mask defects or train teams to ignore failures.

### 19.1. Criteria for Trustworthy Tests

- Deterministic or bounded variance.
- Proper setup/teardown and isolation.
- Independent of test execution order.
- Test timeouts/retries do not hide system bugs.
- Assertions check outcomes/invariants.
- Failure outputs supply enough context for triage.
- Clear ownership and maintenance cadence.

### 19.2. When a Test Is Flaky

- Record flaky rate and failure patterns.
- Never just bump retries to turn CI green.
- Separate environment instability from product defects.
- Enforce a quarantine policy with owner and expiry.
- Never skip tests protecting data or security invariants.
- Open an action to fix the root cause of flakiness.

### 19.3. Acceptance for Test Suites

An action adding tests should specify:

- Which scenarios are covered?
- Which assertions prove invariants?
- Which pipeline stage runs the tests?
- Can they reproduce the historical regression?
- Do they trigger whenever relevant code/configs change?
- Do failures block releases per policy?

### 19.4. Do Not Confuse Code Coverage with Risk Coverage

High line/branch coverage does not prove critical failure modes were tested. Track coverage by **risk scenarios and invariants**:

- Retry after timeout.
- Duplicate callbacks.
- Partial commits.
- Queue saturation.
- Tenant starvation.
- No-data/collector outages.
- Rollbacks after schema migrations.

## 20. Test Matrix for Payment Timeout Actions

Assume the corrective action implements stable idempotency references + durable pending state + reconciliation.

| Scenario | Expected Behavior | Invariant / Evidence |
|---|---|---|
| Provider success response | Operation final success. | One logical operation, one effect. |
| Provider 429 | Honor `Retry-After`/budget. | No retry storm. |
| Connect timeout before reaching provider | Retry per policy. | Stable reference unchanged. |
| Response timeout after capture | State pending/unknown. | No new operation created. |
| Duplicate callback | Callback handled idempotently. | Final state intact; no duplicate effects. |
| Callback arrives before response | State machine handles out-of-order. | No regression of final state. |
| Provider status lookup unavailable | Bounded inquiry retry; stay unknown. | Never guess failed/success. |
| Reconciliation replay | Safe repeated state updates. | Idempotent updates. |
| DB write fails after provider capture | Recovery path keeps reference and reconciles. | Transaction never lost. |
| Duplicate client submit | Same logical key deduplicated. | Zero duplicate charges. |
| Region failover | Operation queryable in other region per contract. | Consistency/audit invariants. |
| Telemetry absent | No-data/coverage alert. | Never show false healthy. |

### 20.1. Illustrative Acceptance Criteria for the Matrix

1. Stable reference persists across retries, callbacks, and reconciliation.
2. Every timeout possible after provider commit records pending/unknown.
3. One logical operation creates at most one payment effect across defined scenarios.
4. Final states cannot be overwritten by stale callbacks.
5. Reconciliation enforces bounded retries, an owner, and an audit trail.
6. Unknown operations past deadline are detected by provider/region.
7. Missing telemetry never counts as success.

## 21. Collecting Evidence and Preserving Traceability

Evidence should allow reviewers to reconstruct why each criterion passed.

### 21.1. Evidence Package

A package can contain:

- Action ID and source finding.
- Acceptance criteria version.
- Test plan/scenario IDs.
- Environment, build/config version, and test data references.
- Expected vs. actual results.
- Access-controlled logs, traces, and dashboard links.
- Test outputs and failure/exception lists.
- Rollout/rollback records.
- Game day reports.
- Verifier/approver and timestamps.
- Residual risks and limitations.

### 21.2. Traceability Matrix

| Risk / Finding | Acceptance Criterion | Test / Evidence | Result | Verifier |
|---|---|---|---|---|
| Retry amplification | Attempts/op within budget | Retry matrix test | Pass/Fail | Payment owner |
| Duplicate effect | One logical op, at most one effect | Timeout-after-capture test | Pass/Fail | Data owner |
| Unknown state | Pending/unknown persisted durably | DB/integration assertions | Pass/Fail | Payment reviewer |
| Delayed detection | Overdue alert routes accurately | Alert test / game day | Pass/Fail | SRE |
| Recovery gap | Reconciliation resolves final state | Replay/reconcile test | Pass/Fail | Reliability lead |

### 21.3. Version Your Evidence

When acceptance criteria or implementations change, record versions/revisions so everyone knows which test validated which revision. Never attach an old screenshot to a new ticket without noting build and config versions.

### 21.4. Evidence Retention

Per organizational policy:

- Store durable links.
- Maintain access controls.
- Never attach secrets or PII.
- Record timestamps and verifiers.
- Keep retrievable for audits or repeat incidents.

## 22. Pass, Fail, Blocked, and Not Applicable

Not every check yields a binary pass/fail. Distinguish results cleanly:

| Result | Meaning | Handling |
|---|---|---|
| **Pass** | Evidence fully meets the criterion. | Verifier confirms. |
| **Fail** | Result fails requirements or violates invariants. | Keep action open, fix, retest; may need an incident. |
| **Blocked** | Cannot test due to dependency/environment/approval. | Log blocker, owner, next review, and risk. |
| **Not applicable** | Criterion does not apply to approved scope. | Log rationale and approver; never skip unilaterally. |
| **Inconclusive** | Insufficient evidence/samples to conclude. | Gather more data or expand tests. |
| **Waived/accepted risk** | Authorized decision to accept unmet/skipped criterion. | Risk record with expiry/review and residual impact. |

### 22.1. Inconclusive Is Not Pass

With low sample counts, dropped telemetry, or unrepresentative test environments, the result is `inconclusive`. Never use "saw no errors" as proof if the test could not detect errors.

### 22.2. N/A Requires Justification

A criterion can be `N/A` when approved scope excludes it—for instance, a region not using that provider. Log scope and rationale; never mark `N/A` merely because no test environment exists yet.

### 22.3. Waivers Do Not Alter Technical Facts

If business accepts a risk, the criterion still did not pass. Record the waiver/accepted risk, approver, and expiry separately. Never flip the test result to `Pass`.

## 23. Sign-Off and Verification Authority

Implementers, reviewers, verifiers, and risk approvers can be distinct roles. Sign-offs must match real authority.

### 23.1. Who Confirms What?

| Sign-Off | What It Confirms |
|---|---|
| **Implementer** | Change executed and evidence supplied. |
| **Technical reviewer** | Design/code/config meets contracts and engineering standards. |
| **Test verifier** | Test cases and outputs meet acceptance. |
| **Service owner** | Change fits operational scope and service SLOs. |
| **Business owner** | User/business behavior and trade-offs approved. |
| **Data owner** | Data invariants, reconciliation, retention, and audits pass. |
| **Security/privacy** | Access, secrets, privacy, and audit controls pass. |
| **Risk owner** | Residual risk recorded and accepted per policy. |

### 23.2. Sign-Offs Are Not Rubber Stamps

Every sign-off attaches to:

- Approved criterion or decision.
- Evidence link/version.
- Scope/environment.
- Signer.
- Timestamp.
- Limitations or exceptions.

"Approved" without scope and evidence is insufficient for audits.

### 23.3. Separate Verifier from Implementer on High-Risk Actions

For data integrity, payments, security, or destructive automation, assign an appropriately independent verifier. Not every unit test needs a board; independence should match the consequence of flawed acceptance.

## 24. Illustrative PromQL for Acceptance and Effectiveness

Metric names below are **hypothetical**. Verify instrumentation, counter semantics, label cardinality, sample coverage, and denominators before use.

### 24.1. On-Time Logical Payment Success

~~~promql
sum by (provider, region) (
  rate(logical_payment_operations_total{
    final_outcome="success",
    within_deadline="true"
  }[5m])
)
/
clamp_min(
  sum by (provider, region) (
    rate(logical_payment_operations_eligible_total[5m])
  ),
  0.000001
)
~~~

Numerators and denominators must share logical-operation cohorts and event-time semantics. Never put attempt counters in the numerator and operation counters in the denominator.

### 24.2. Duplicate Effects

~~~promql
sum by (provider, region) (
  increase(payment_duplicate_effects_total[1h])
)

sum by (provider, region) (
  increase(payment_logical_operations_total[1h])
)
~~~

Acceptance may require zero duplicate effects in test cohorts. Production alerting must factor in data completeness and reconciliation lag; zero duplicate samples does not prove instrumentation is complete.

### 24.3. Overdue Pending / Unknown

~~~promql
sum by (provider, region) (
  payment_operations{state="unknown", overdue="true"}
)

max by (provider, region) (
  payment_unknown_oldest_age_seconds
)
~~~

Separate current gauges from cumulative counters. Oldest age must reset/update accurately as operations reconcile.

### 24.4. Alert Coverage and No-Data

~~~promql
max by (service, region) (
  time() - last_successful_telemetry_timestamp_seconds
)

sum by (service, region) (
  synthetic_journey_checks_total{outcome="success"}
)
/
clamp_min(
  sum by (service, region) (
    synthetic_journey_checks_total
  ),
  0.000001
)
~~~

The first query illustrates ingestion freshness; the second is meaningful only when samples exist. Add dedicated rules for missing series and schedule/collector failures. `clamp_min` avoids division by zero yet does not replace no-data handling.

### 24.5. Queue Fairness

~~~promql
max by (tenant_tier) (
  queue_oldest_pending_age_seconds
)

sum by (tenant_tier) (
  rate(queue_completed_jobs_total[5m])
)

sum by (tenant_tier) (
  rate(queue_admission_rejections_total[5m])
)
~~~

Fairness acceptance must pair oldest age, throughput, rejected demand, and workload mix. A low-volume tenant with high oldest age can still starve even when aggregate throughput looks strong.

## 25. SQL for Auditing Acceptance and Evidence

Queries use a **hypothetical PostgreSQL schema**:

- `acceptance_criteria`: `criterion_id, action_id, criterion_text, scope, threshold, required, status, approved_by`.
- `acceptance_runs`: `run_id, criterion_id, environment, build_version, started_at, finished_at, result, sample_count, evidence_uri, verifier, verified_at`.
- `action_items`: `action_id, title, state, due_at, completed_at`.

### 25.1. Criteria Without Acceptance Results

~~~sql
SELECT
    c.action_id,
    c.criterion_id,
    c.criterion_text,
    c.scope,
    c.required,
    c.status
FROM acceptance_criteria c
WHERE c.required = TRUE
  AND c.status NOT IN ('pass', 'waived')
ORDER BY c.action_id, c.criterion_id;
~~~

`waived` requires a separate risk-acceptance record and valid approver; never treat waivers as technically passed.

### 25.2. Passing Criteria Missing Evidence or Verifier

~~~sql
SELECT
    c.action_id,
    c.criterion_id,
    r.run_id,
    r.result,
    r.evidence_uri,
    r.verifier,
    r.verified_at
FROM acceptance_criteria c
JOIN acceptance_runs r
  ON r.criterion_id = c.criterion_id
WHERE r.result = 'pass'
  AND (
      r.evidence_uri IS NULL
      OR r.verifier IS NULL
      OR r.verified_at IS NULL
  );
~~~

This is an exception report. Evidence may reside in an external system, yet must carry a retrievable URI/reference and appropriate permissions.

### 25.3. Actions Marked Done with Unpassed Required Criteria

~~~sql
SELECT
    a.action_id,
    a.title,
    a.state,
    COUNT(*) FILTER (
      WHERE c.required = TRUE
        AND c.status <> 'pass'
    ) AS required_criteria_not_passed
FROM action_items a
JOIN acceptance_criteria c
  ON c.action_id = a.action_id
WHERE a.state = 'done'
GROUP BY a.action_id, a.title, a.state
HAVING COUNT(*) FILTER (
    WHERE c.required = TRUE
      AND c.status <> 'pass'
) > 0;
~~~

Waived criteria must be reported separately rather than hidden under `pass`. Extend real queries with waiver/approval logic matching your schema.

### 25.4. Test Evidence Lacking Samples or Scope

~~~sql
SELECT
    c.action_id,
    c.criterion_id,
    r.run_id,
    c.scope AS required_scope,
    r.environment,
    r.sample_count,
    r.result
FROM acceptance_criteria c
JOIN acceptance_runs r
  ON r.criterion_id = c.criterion_id
WHERE r.sample_count IS NULL
   OR r.sample_count = 0
   OR r.environment IS NULL;
~~~

This is a preliminary check. Accurate scope matching requires structured scope columns (region, provider, tenant cohort, version) rather than plain text.

## 26. Acceptance Plan Template

~~~yaml
action_id: ACT-PAY-042
title: 'Ensure payment timeouts do not create duplicate effects'
source:
  incident_id: INC-PAY-184
  finding_id: FIND-07
risk:
  statement: >-
    Timeout after provider capture can leave operations in unknown state;
    fresh retries can create duplicate payment effects.
  scope:
    service: payment
    journey: checkout
    providers:
      - provider-a
    regions:
      - region-a
outcome:
  - 'Stable reference across retries and callbacks'
  - 'Pending/unknown reconciled to final state'
  - 'At most one payment effect per logical operation'
criteria:
  - id: AC-01
    name: 'Stable reference'
    when: 'Retry or repeated callback'
    expected: 'Reference remains unchanged per logical operation'
    test:
      - 'Duplicate client submit'
      - 'Retry after timeout'
    required: true
  - id: AC-02
    name: 'Timeout after capture'
    when: 'Provider captured yet response timed out'
    expected: 'Operation transitions to pending/unknown'
    test:
      - 'Fault injection after provider commit'
    required: true
  - id: AC-03
    name: 'No duplicate effect'
    when: 'Retry, replay, or duplicate callback'
    expected: 'One logical operation creates no second effect'
    test:
      - 'Concurrency test'
      - 'Duplicate callback replay'
    required: true
  - id: AC-04
    name: 'Overdue detection'
    when: 'Unknown operation breaches deadline'
    expected: 'Alert fires for right provider/region and routes accurately'
    test:
      - 'Alert rule test'
      - 'On-call notification exercise'
    required: true
guardrails:
  - 'Never log payment tokens or raw PII'
  - 'Reconciliation retries enforce a budget'
  - 'No-data never counts as success'
environment:
  - 'Integration test'
  - 'Provider sandbox'
  - 'Controlled game day'
evidence:
  test_report: ''
  provider_ledger: ''
  dashboard: ''
  alert_route: ''
  game_day: ''
signoff:
  technical_reviewer: ''
  data_owner: ''
  service_owner: ''
  verifier: ''
residual_risk:
  description: 'Prolonged provider outages can still keep operations pending'
  owner: 'Payment risk owner'
  review_at: ''
~~~

This is a reference acceptance plan template, not a runtime config. Thresholds, scopes, environments, and test data must match real provider contracts and policies.

## 27. Process for Designing Acceptance from Finding to Sign-Off

~~~mermaid
flowchart TD
    A["Incident finding + evidence"] --> B["Risk statement + intended outcome"]
    B --> C["Define scope, cohort and invariants"]
    C --> D["Write measurable acceptance criteria"]
    D --> E["Build test matrix and evidence plan"]
    E --> F["Run tests in representative environment"]
    F --> G{"All required criteria pass?"}
    G -->|"No"| H["Fail / inconclusive / blocked"]
    H --> I["Fix, gather evidence or approved re-scope"]
    I --> D
    G -->|"Yes"| J["Review rollout and operational readiness"]
    J --> K["Verifier / approver sign-off"]
    K --> L["Record residual risk and handoff"]
    L --> M["Monitor effectiveness after rollout"]
~~~

### 27.1. Steps

1. Review incident/finding and inspect evidence.
2. Write risk statement and intended outcome.
3. Choose scope/cohorts, environments, and invariants.
4. Write criteria with triggers, behaviors, thresholds, and guardrails.
5. Build a test matrix and assign evidence owners.
6. Run tests in a representative environment.
7. Record `Pass`/`Fail`/`Blocked`/`Inconclusive`/`N/A`/`Waived` per criterion.
8. Fix and retest on failure; any criterion changes need a decision trail.
9. Check rollout, rollback, security, and operational readiness.
10. Collect verifier/approver sign-offs.
11. Record residual risk, handover, and effectiveness review.

### 27.2. Do Not Wait Until the End to Plan Testing

Write acceptance criteria before implementing. Prepare test data, sandboxes, telemetry, and verifiers early. Waiting until code is done to hunt for provider sandboxes or data approvers traps actions in `Verifying` for weeks.

## 28. Case Study: Verifying a Payment Timeout Action

### 28.1. Incident Context

The payment provider slowed for 12 minutes. Gateway and workers retried across layers; outbound pools saturated. Some transactions captured yet responses timed out. On-call cut concurrency and rolled back a config, leaving 640 logical operations `unknown`.

**Hypothetical signals:**

| Metric | Baseline | Incident |
|---|---:|---:|
| Logical payment operations/s | 250 | 270 |
| Provider attempts/s | 260 | 1,080 |
| Attempts/logical operation | 1.04 | 4.0 |
| Checkout on-time success | 99.7% | 82% |
| Unknown outcomes | 3 | 640 |
| Outbound pool pending | 2 | 180 |

### 28.2. Action

**ACT-PAY-042:** Ensure payment timeouts create no duplicate effects and unknown outcomes can reconcile.

**Risk:** Timeout after provider capture leaves operations `unknown`; fresh client retries create a second payment effect.

**Outcome:** Stable reference, durable pending/unknown state, idempotent reconciliation, overdue detection, and runbook.

### 28.3. Acceptance Matrix

| Criterion | Test | Expected Result | Evidence |
|---|---|---|---|
| Stable reference | Duplicate client submit | Same logical key/reference | Integration traces |
| Timeout before provider commit | Connection timeout | Bounded retry per policy | Test report |
| Timeout after capture | Drop response post-commit | Pending/unknown, no new operation submitted | Provider sandbox ledger |
| Duplicate callback | Replay callback repeatedly | Final state stays intact | Event replay assertions |
| Callback out of order | Callback arrives before response | State machine keeps valid final state | State transition audit |
| Reconciliation retry | Provider lookup briefly unavailable | Retry budget, stays unknown | Worker metrics/logs |
| No duplicate effect | Combined retry/replay scenarios | At most one effect per logical op | Ledger comparison |
| Overdue alert | Unknown breaches deadline | Alert hits right provider/region/rotation | Alert test |
| No-data | Exporter/collector stops sending | Coverage warning, no false success | Telemetry test |
| Operational readiness | On-call runs scenario | Follows runbook, no blind user retries | Game day report |

### 28.4. Illustrative Test Results

| Criterion | Result | Notes |
|---|---|---|
| Stable reference | Pass | Same key across 3 retries. |
| Timeout before commit | Pass | Retries within budget. |
| Timeout after capture | Pass | Pending/unknown persisted durably. |
| Duplicate callback | Pass | Callback replay idempotent. |
| Callback out of order | Fail | Old callback could overwrite final state. |
| Reconciliation retry | Pass | Bounded retries and audit trail. |
| No duplicate effect | Inconclusive | Sandbox ledger missed several race conditions. |
| Overdue alert | Pass | Routed to right rotation in test. |
| No-data | Pass | Missing collector produced coverage warning. |
| Operational readiness | Blocked | Runbook exercise had no on-call shift participation yet. |

### 28.5. Acceptance Decision

The action is **not eligible for Done** because:

- Out-of-order callbacks still fail.
- Duplicate-effect evidence lacks sufficient race/sample coverage.
- The runbook exercise is incomplete.

Next steps for the team:

1. Fix state transitions so stale callbacks cannot overwrite final state.
2. Expand concurrency and duplicate-callback tests.
3. Run ledger reconciliation in a qualifying sandbox.
4. Hold the on-call exercise.
5. Have the verifier re-confirm criteria.

Never flip `Fail` to `Pass` just because most tests are green. If business needs a limited rollout first, obtain a separate decision/risk acceptance with scope, guards, approver, and expiry.

### 28.6. Post-Rollout

Monitor:

- Attempts per logical operation.
- Duplicate effects / reconciliation mismatches.
- Unknown oldest age.
- On-time checkout success.
- Alert coverage / no-data.
- Provider, region, and client cohorts.

Production trends supplement effectiveness evidence; they do not replace mandatory pre-release acceptance tests.

## 29. Common Mistakes When Writing Acceptance Criteria

| Mistake | Why Insufficient | Fix |
|---|---|---|
| **"Code merged."** | Proves implementation only. | Add behavior assertions and evidence. |
| **"Better latency."** | Lacks metric, scope, threshold, samples. | Choose SLI/percentile/window per SLO. |
| **Testing happy paths only.** | Misses incident triggers and partial failures. | Add negative, boundary, concurrency, replay cases. |
| **Using request success for logical success.** | Retries/202 can mask business failures. | Define logical operations and final outcomes. |
| **Undefined denominator.** | Ratios suffer double counting or bad exclusions. | Define numerator, denominator, exclusions. |
| **No-data treated as healthy.** | Telemetry loss hides outages. | Dedicated no-data/coverage states. |
| **Unsegmented cohorts.** | Aggregates mask broken regions/tenants/clients. | Scope per risk statement. |
| **Arbitrary thresholds.** | Passing tests fail to protect users/SLOs. | Anchor in SLOs, contracts, baselines, capacity. |
| **Measuring resources only.** | Green CPU never proves user journeys/data work. | Add business/data outcomes. |
| **Ignoring side effects.** | Mitigations can cause duplicates, staleness, rejections. | Guardrails and negative assertions. |
| **Retrying flaky tests until green.** | Hides product defects. | Track flaky rate; quarantine with owner and expiry. |
| **Equating code coverage with risk coverage.** | High line coverage misses key failure modes. | Build matrix by failure mechanisms/invariants. |
| **Missing verifier.** | Implementer grades all own criteria. | Assign risk-appropriate verifier. |
| **Recording waivers as Pass.** | Falsifies acceptance state. | Track `Waived`/`Accepted Risk` separately. |
| **Omitting residual risk.** | `Done` creates illusion all risk vanished. | Risk register, owner, review date. |

## 30. Quick Runbook for Acceptance Criteria Authors

~~~text
1. SOURCE
   Link incident, finding, risk statement and evidence.

2. OUTCOME
   State the user/service/data behavior that must become true.

3. SCOPE
   Define service, journey, provider, region, tenant, version,
   environment and workload.

4. INVARIANTS
   List what must never happen: duplicate, loss, stale state,
   cross-tenant access, unbounded retry or unsafe rollback.

5. METRICS
   Define numerator, denominator, exclusions, threshold,
   sample size, time window and no-data behavior.

6. TEST MATRIX
   Happy, negative, boundary, concurrency, replay,
   partial failure, recovery and regression.

7. EVIDENCE
   Assign test, dashboard, audit, game day and evidence owner.

8. PASS / FAIL RULE
   Define required, optional, N/A, blocked and waiver handling.

9. SIGN-OFF
   Technical, service, business, data, security and verifier
   according to risk and decision rights.

10. RESIDUAL RISK
    Record limitations, owner, temporary guard and review date.

11. ROLLOUT
    Define canary, stop conditions, rollback and monitoring.

12. EFFECTIVENESS
    Review production outcomes and control drift after release.
~~~

### Acceptance Checklist

- [ ] Criterion links to a specific risk/finding?
- [ ] Outcome describes observable behavior?
- [ ] Triggers, preconditions, and scope are clear?
- [ ] Thresholds and time windows cite sources?
- [ ] Numerators, denominators, and exclusions are consistent?
- [ ] Pending, unknown, and no-data states are defined?
- [ ] Invariants and forbidden side effects are listed?
- [ ] Test matrix covers negative, boundary, concurrency, and partial-failure cases?
- [ ] Test data and environments are sufficiently representative?
- [ ] Rollout, rollback, and security guards are tested?
- [ ] Evidence includes versions, links, and verifiers?
- [ ] `Pass`, `Fail`, `Blocked`, `Inconclusive`, `N/A`, and `Waived` are distinguished?
- [ ] Residual risk and ongoing owner are recorded?
- [ ] Sign-offs match decision authority?

## 31. Self-Check Exercises and Answers

### Exercise 1 — Checklist or Acceptance?

Are "create dashboard and merge alert rule" acceptance criteria?

**Answer:** No. Those are deliverables/checklist items. Acceptance must define accurate signals, thresholds, routing, no-data behavior, and test outcomes.

### Exercise 2 — Rewriting Vague Criteria

How should "safer retries" be rewritten?

**Sample answer:** Per logical operation, retries apply only to approved transient errors, stay within attempt/time budgets, and preserve a stable idempotency key; timeout-after-commit transitions to pending/unknown and reconciliation determines final outcome.

### Exercise 3 — Request vs. Logical Operation

A payment takes three attempts and finally succeeds. What should the business-success denominator count?

**Answer:** Eligible logical operations, counted once each. Attempt counters track retry amplification separately.

### Exercise 4 — HTTP 202

HTTP 202 is returned. Can the payment count as successful?

**Answer:** Not by default. 202 typically means accepted/queued; final business outcome depends on contract.

### Exercise 5 — No-Data

Failure metrics vanish and the dashboard displays 0%. Does acceptance pass?

**Answer:** No. Missing/stale metrics must appear as no-data/coverage gaps, never false success.

### Exercise 6 — Aggregate Masking

99% of region A traffic is healthy while 1% in region B fails completely. Aggregate stays near 99%. What is missing?

**Answer:** Acceptance segmented by the risk statement's region/cohort, minimum sample counts, and no-data handling; aggregates are just one view.

### Exercise 7 — Thresholds

The team picks latency under 500 ms because it "sounds reasonable." What is missing?

**Answer:** A grounded threshold source (SLO, business deadline, contract, baseline, or capacity test), plus percentile, scope, and sample window.

### Exercise 8 — Happy Path

A retry test checks only a successful HTTP 503 recovery. Is that enough?

**Answer:** No. Test `429`/`Retry-After`, connect timeouts, timeout-after-commit, duplicate callbacks, replays, and partial failures too.

### Exercise 9 — Idempotency Invariant

What acceptance proves duplicate protection?

**Sample answer:** The same logical idempotency key across concurrent submits, retries, and callback replays produces at most one payment effect; state transitions preserve final outcomes.

### Exercise 10 — Mitigation Side Effects

A rate limit lowers CPU yet spikes rejected checkouts. Can it pass?

**Answer:** Not if user/business guardrails break. Measure goodput, rejected demand, fairness, and logical journey SLIs.

### Exercise 11 — Runbook Acceptance

A runbook is published yet nobody exercised it. Is operational readiness verified?

**Answer:** No. Responders must execute scenarios against a rubric, verifying permissions, commands, escalation, and recovery checks.

### Exercise 12 — Attendance

100% of on-call attended training. Is that sufficient proof of competence?

**Answer:** No. Observed performance in exercises graded against a rubric is needed, not attendance alone.

### Exercise 13 — Flaky Tests

A test fails intermittently, so the team bumps retries until green. Should that be accepted?

**Answer:** No. Investigate flakiness, identify environmental or product causes, and enforce owner/expiry on any permitted quarantine.

### Exercise 14 — Code Coverage

Branch coverage is 95%, yet timeout-after-capture is untested. Is risk coverage sufficient?

**Answer:** No. Code coverage never proves critical failure mechanisms were tested.

### Exercise 15 — Waivers

A required criterion fails, yet the product owner accepts the risk. Can the result become `Pass`?

**Answer:** No. Record `Fail` alongside a separate waiver/accepted risk with approver, rationale, scope, and expiry.

### Exercise 16 — Evidence

A dashboard screenshot lacks build version and time range. Is it adequate audit evidence?

**Answer:** No. Record version, scope, time range, samples, source, and verifier; links must remain accessible.

### Exercise 17 — Sample Size

A single synthetic check passes. Can we conclude a 100% success rate?

**Answer:** Not statistically meaningful. Report sample count, window, low-volume handling, and continue collecting data.

### Exercise 18 — Out-of-Order Callbacks

An old callback arrives after final success and overwrites state. Which criterion fails?

**Answer:** State-machine/final-state invariant and out-of-order callback handling. Require versioning/monotonic transitions or stale-update protection.

### Exercise 19 — Rollback

Code rollback passes, yet the migrated schema is incompatible with the old version. Does rollback acceptance pass?

**Answer:** No. Verify schema/data compatibility, in-flight operations, restore/reconcile, and end-to-end rollback.

### Exercise 20 — Done or Not?

Integration tests and alert routing pass, yet the game day skipped timeout-after-capture and ledger sample size is insufficient. Can it mark `Done`?

**Answer:** No, if game day/ledger validation are required criteria. Keep `Inconclusive`/`Verifying`, add tests and evidence, or obtain an authorized waiver while documenting risk clearly.

## 32. Conclusion

**Acceptance criteria must prove a corrective action altered the exact behavior creating risk.** Start from findings and risk statements; define outcomes/invariants, scope/cohorts, triggers, thresholds, time windows, and no-data handling. Write criteria around observable behavior and build a test matrix spanning happy paths, negative paths, boundaries, concurrency, replays, partial failures, and recovery.

Measure in the right units: requests differ from logical operations; accepted differs from final success; resource health differs from user/data correctness. For prevention, test triggers and invariants; for mitigation, check blast radius alongside rejected/deferred demand; for detection, verify signals, routing, and coverage; for recovery, verify final states, reconciliation, and audits. Exercise runbooks and training, guard rollouts with stop/rollback conditions, and protect security/privacy throughout the evidence chain.

A criterion passes only with proper evidence in scope confirmed by an authorized verifier. `Fail`, `Blocked`, `Inconclusive`, `N/A`, and `Waived` must be recorded honestly. **Implementation complete is not Done; waivers are not Pass; missing data is not healthy.** Only when acceptance is defined and verified this way does an action item prove the change worked and remaining risk is governed transparently.
