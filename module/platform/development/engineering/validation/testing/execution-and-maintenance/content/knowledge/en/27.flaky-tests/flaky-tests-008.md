# Tracking Resolution Time Together with Responsible Owners

A flaky test is a test that can produce different results across runs even though the source code, data, and conditions are assumed to be equivalent. An unstable test not only undermines pipeline reliability but also generates ongoing operational work: the team must confirm the failure, gather evidence, classify the root cause, assign someone to fix it, apply temporary mitigations, implement the fix, and verify stability.

To shorten how long a test stays flaky, track the full resolution lifecycle alongside a designated owner for each stage. Recording only detection date and close date is insufficient. Teams need visibility into time waiting for triage, time waiting for an owner, investigation time, time waiting for changes, verification time, and time spent in quarantine. These milestones expose bottlenecks and prevent flaky tests from languishing in backlogs.

## 1. Defining the Tracked Entity

The tracked entity should be a flaky-test issue representing a test or group of tests sharing the same symptom and root cause under investigation. An individual failure is an execution event; it may create a new issue or update an existing one.

Distinguish clearly:

| Entity | Meaning | Example |
|---|---|---|
| Test case | A test with a stable identifier | `tests/test_checkout.py::test_payment_confirmation` |
| Failure event | One test failure in a single run | Test failed in CI run 8421, worker 2 |
| Flaky-test issue | Tracking record for the test's instability | Test failed 3/40 times in one week |
| Root-cause defect | Product, infrastructure, or test-harness bug causing instability | Database fixture shared across workers |
| Remediation task | Concrete engineering work eliminating the cause | Isolate schemas per worker and add cleanup |

Do not spawn a new issue for every failure once events are confirmed to stem from the same problem. Conversely, do not merge unrelated tests solely because both report timeouts. Maintain links across the flaky-test issue, failure events, and root-cause defects so both trends and per-run evidence remain accessible.

At minimum, a tracking record requires test ID, suite/component, first-detected timestamp, last-observed failure timestamp, failure rate, commit/build, environment, seed, shard/worker, evidence, owner, and current status.

## 2. Defining Lifecycle Time Milestones

Agree on exact start and end points for each metric before building dashboards. If teams measure durations differently, numbers cannot be compared.

| Metric | Starts | Ends | Question Answered |
|---|---|---|---|
| Time to acknowledge | Issue created or alert fired | Owner confirms receipt | How quickly does someone pick it up? |
| Time to triage | Issue created | Initial classification and priority set | How quickly do we understand type and impact? |
| Time to assign | Issue created or triage completed per convention | Responsible owner assigned | How quickly is accountability established? |
| Investigation time | Investigation begins | Evidence-backed root-cause hypothesis formed | How long does isolation/diagnosis take? |
| Time to mitigation | Issue created | Temporary mitigation applied and verified | How quickly is pipeline disruption reduced? |
| Time to fix | Issue created | Root-cause fix merged or deployed | How long until a permanent fix lands? |
| Verification time | Fix available for testing | Agreed stability criteria met | How long does proving stability take? |
| Total resolution time | Issue created | Issue meets closing criteria | What is the end-to-end resolution duration? |

Some organizations measure both active work time and wall-clock elapsed time. For instance, an engineer spends 3 hours investigating while the issue stays open 5 days waiting on an environment. Both matter: active work time reflects effort; elapsed time reflects how long the problem persists.

Never subtract wait time arbitrarily to polish numbers. When in `Blocked` or `Waiting` states, record start time, reason, blocking party, and resume time. Reports should show elapsed time alongside blocked duration for proper context.

## 3. Establishing a Traceable Timeline

Every state transition should emit an event with timestamp and actor. At minimum, record:

- `detected_at`: First failure event flagged as a flaky candidate.
- `issue_created_at`: Tracking issue created.
- `acknowledged_at`: Owner confirms receipt.
- `triaged_at`: Issue type, severity/priority, and scope recorded.
- `assigned_at`: Implementing owner assigned.
- `investigation_started_at` and `root_cause_confirmed_at`: Investigation start and root-cause confirmation.
- `mitigated_at`: Impact-reduction measure verified.
- `fix_merged_at` or `fix_deployed_at`: Fix present in target branch/build.
- `verification_started_at` and `verification_passed_at`: Verification window.
- `closed_at`: Record meets closing criteria.

Record timestamps in UTC or with explicit timezone offsets. Within a single process, use a monotonic clock to measure intervals; across distributed systems like CI, issue trackers, and services, record UTC timestamps with clear origin metadata. Never compute durations by subtracting timestamps from unsynchronized machines.

Each event should carry run ID, test ID, commit SHA, worker/shard ID, and actor. When ownership changes, record old owner, new owner, timestamp, and handoff reason; never overwrite assignment history.

## 4. Assigning Clear Accountability

A flaky test may cross multiple teams. That does not mean accountability is diluted or nobody owns the final outcome. Distinguish the coordinating issue owner from contributors handling specific subtasks.

| Role | Responsibility | Required Deliverable |
|---|---|---|
| Triage owner | Intake, classify, prioritize, and route the issue | Classification, severity/priority, next owner |
| Flaky-test owner | Primary accountability for restoring test stability | Remediation plan, status updates, closing evidence |
| Test/component owner | Inspect test code, fixtures, assertions, and harness | Test analysis, test or fixture changes |
| Product/service owner | Investigate bugs in application code or service contracts | Root-cause defect and product fix |
| CI/operations owner | Inspect runners, resources, network, databases, and pipeline config | Environment evidence, infrastructure remediation |
| Reviewer/QA verifier | Review fix and confirm stability criteria | Review sign-off and verification report |

Every issue must have a single accountable owner at any point in time. Multiple contributors may collaborate, yet one person must clearly own status updates, cross-team follow-ups, and driving the issue to closure.

If the owning team is initially unclear, appoint an interim triage owner. That person gathers evidence and coordinates handoff rather than leaving the issue `Unassigned` indefinitely.

## 5. Workflow and State Transitions

A practical workflow looks like:

```text
Detected
  -> Acknowledged
  -> Triaged
      -> Assigned
      -> Investigating
          -> Blocked / Waiting
          -> Mitigated
          -> Fix in progress
          -> Ready for verification
              -> Verification failed -> Investigating
              -> Verification passed -> Closed
```

State meanings and entry criteria:

| State | Entry Condition | Required Information |
|---|---|---|
| Detected | System detects failure pattern or user reports | Test ID, run ID, result, timestamp |
| Acknowledged | Someone confirms intake | Owner, response timestamp |
| Triaged | Confirmed flaky candidate, impact, and investigation path | Frequency, environment, priority, evidence |
| Assigned | Execution owner designated | Owner, next action, due/update date |
| Investigating | Gathering evidence and testing hypotheses | Hypotheses, experiments, results |
| Blocked / Waiting | Progress depends on external resource or decision | Reason, party awaited, review date |
| Mitigated | Temporary measure reduced disruption | Mitigation method, limits, remaining risk |
| Fix in progress | Implementing root-cause change | PR/commit, reviewer, test plan |
| Ready for verification | Fix present in test build | Build, test plan, environment, and criteria |
| Closed | Stability criteria met and evidence archived | Verification window results, defect link, and verifier |

Quarantine or temporarily removing a test from status checks is a mitigation, not a fixed state. The issue remains open with an owner, review deadline, and restoration plan. Never delete tests or silence failures without preserving reasons and evidence.

## 6. Setting Time Targets by Impact Severity

Do not apply the same SLA to every flaky test. An unstable test blocking releases requires faster action than a test in a rarely run, non-gating suite.

Example internal targets for teams to calibrate:

| Impact Level | Example | Acknowledge | Triage/Owner | Remediation Plan |
|---|---|---:|---:|---|
| Critical | Flaky test on release gate undermining release confidence | Within 1 business hour | Within 4 business hours | Immediate mitigation; daily updates until controlled |
| High | Critical PR or main-branch test frequently blocking merges | Within 4 business hours | Within 1 business day | Owner and plan within 1 day |
| Medium | Flaky test in periodic regression with alternative coverage | Within 1 business day | Within 2 business days | Scheduled into sprint/backlog with review date |
| Low | Rarely run test, minor impact, approved workaround exists | Within 2 business days | Within 5 business days | Tracked in routine maintenance cycle |

These are examples, not universal standards. Adjust for business hours, timezones, team size, pipeline criticality, and operational agreements. SLAs must clearly state calendar time vs. business hours, clock-start rules, and pause conditions.

When an issue breaches SLA, alert the owner and triage lead. Escalation should focus on removing blockers, not blaming individuals. Long-blocked issues need an owner actively resolving the dependency or deciding on interim mitigations.

## 7. Prioritizing by Impact and Data

Failure frequency is an important signal, yet insufficient on its own for prioritization. A test failing 1/100 times on a release gate can cause more damage than one failing 5/20 times in a non-blocking experimental suite.

Evaluate alongside:

- **Frequency:** Failures over total runs within a time window and environment.
- **Pipeline impact:** Does it block merges, releases, nightly regressions, or quality reports?
- **Blast radius:** One test, a group of tests, a shard, or the whole suite?
- **Operational cost:** Retries, investigation hours, runner minutes, and engineer effort.
- **Escape risk:** Does a quarantined test cover critical functionality?
- **Reproducibility:** Are there specific seeds, orders, workers, or conditions aiding isolation?
- **Trend:** Are failure rates and resolution times climbing or falling?

Store both failure rates and sample counts. A 50% rate from 2 runs carries far less certainty than 50% from 2,000 runs. For low-volume tests, display sample size and never rank solely by percentage.

## 8. Tracking Aging and Bottlenecks

Aging measures how long an issue has lived since creation or since entering a specific state. Tracking total age alongside per-state age pinpoints where work stalls.

| Signal | Likely Bottleneck | Action |
|---|---|---|
| Unacknowledged | Nobody on rotation or alerts misrouted | Set up rotation, routing, and fallback owners |
| Long wait in Triage | Missing evidence or unclear priority ownership | Standardize intake and schedule triage |
| Assigned without investigation | Owner overloaded or scope unclear | Break down actions, set next step and update date |
| Prolonged Blocked state | Waiting on environment, vendor, or decision | Assign dependency owner and set review date |
| Fixed but unverified | Missing test environment, data, or independent verifier | Reserve verification window and designated verifier |
| Long Quarantine | Temporary mitigation became default state | Escalate by quarantine age and enforce re-entry deadline |

Aging reports should group by severity, component, owner, state, and suite. Use medians and p90/p95 to capture both typical cases and long-tail backlogs. Some issues legitimately need long investigations due to elusive causes; what matters is active updates, hypotheses, and progress evidence rather than raw open days alone.

## 9. Resolution Time Calculation Example

Suppose a payment test is detected failing inconsistently:

| Event | Timestamp |
|---|---|
| First failure detected | Monday 09:00 |
| Issue created | Monday 09:10 |
| Owner acknowledged | Monday 10:00 |
| Triaged and assigned | Monday 11:00 |
| Investigation confirmed cross-worker data sharing | Tuesday 15:00 |
| Mitigation isolated test from parallel shards | Tuesday 16:00 |
| Fixture fix merged | Wednesday 14:00 |
| Verification window started | Wednesday 15:00 |
| Verification criteria met | Friday 15:00 |
| Issue closed | Friday 16:00 |

From this timeline:

- Time to acknowledge: 50 minutes from issue creation.
- Time to triage/assign: 1 hour 50 minutes from issue creation.
- Investigation time: 1 day 4 hours from investigation start at recorded assignment.
- Time to mitigation: 1 day 6 hours 50 minutes from issue creation.
- Time to fix: 2 days 4 hours 50 minutes from issue creation.
- Verification window: 2 days.
- Total resolution time: 4 days 6 hours 50 minutes from issue creation to closure.

This example uses calendar time and ignores weekend/holiday adjustments. Real reports should also track active work time, blocked time, and off-hours time if SLAs use business hours. Never subtract quarantine time from total resolution time; quarantine is part of the lifecycle and must remain visible separately.

## 10. Verifying Stability Before Closing

A merged fix does not mean flakiness is eliminated. Set verification criteria before running checks, avoiding closure based on a single pass.

Criteria may include:

- Running the predetermined minimum iterations under the target configuration.
- Running on the specific workers/shards and environments where failures occurred.
- Testing both sequential and parallel modes if concurrency was implicated.
- Holding or recording seeds, data, versions, and configuration.
- Zero new failure events matching the signature within the observation window.
- No bumped retries or quarantine masking failure rates.
- Related regression tests pass without eroding required coverage.

Required run counts depend on historical frequency and desired confidence. If a test previously ran only a few times daily, 20 rapid runs inside an hour do not prove stability if failures depend on time of day or accumulated state. Document sample size, window duration, and verification conditions explicitly.

When verification fails, transition back to `Investigating`, store the new attempts, and update hypotheses. Do not open a duplicate issue if the same root cause persists; if a distinct cause emerges, file a linked defect and keep the link to the original flaky record.

## 11. Management Dashboards and Reports

Dashboards should serve both daily coordination and systemic improvement. Metric groups should cover:

| Group | Metrics |
|---|---|
| Volume | New, open, quarantined, and closed flaky issues |
| Responsiveness | Median/p90 time to acknowledge, time to triage, time to assign |
| Throughput/Resolution | Median/p90 time to mitigation, time to fix, total resolution time |
| Backlog | Aging by severity, owner, component, and state |
| Stability | Failure rate, retry counts, reopened issues after closure |
| Mitigations | Quarantined test count, quarantine age, overdue re-entries |
| Quality | Reopen rate, verification pass rate, issues missing evidence |

A daily coordination view might show:

| Issue | Test/Component | Severity | Owner | State | Age | Next Action |
|---|---|---|---|---|---:|---|
| FLK-104 | payment confirmation | High | QA Automation | Investigating | 2 days | Inspect transaction isolation |
| FLK-117 | catalog search | Medium | Search team | Blocked | 5 days | Awaiting data environment |
| FLK-121 | report export | Low | Reporting team | Ready for verification | 1 day | Run 100 iterations on target runner |

Issue IDs and numbers above are illustrative. Real dashboards should pull directly from issue trackers and CI events via automation rather than manual entry. Where manual updates exist, assign an owner and update cadence so data stays current.

## 12. Integrating Tracking into CI and Issue Trackers

CI can automatically create or update failure events upon test failure. However, automated detection does not mean automatic flaky classification. Systems should distinguish isolated failures, recurring failures, and retry passes.

Reference event record:

~~~json
{
  "event": "test.failure",
  "test_id": "tests/test_checkout.py::test_payment_confirmation",
  "run_id": "ci-8421",
  "attempt": 1,
  "commit_sha": "4f2a9c1",
  "environment": "linux-ci",
  "shard_id": "shard-2",
  "worker_id": "gw1",
  "seed": 18421,
  "timestamp": "2026-12-11T09:12:30Z",
  "failure_signature": "GatewayTimeout",
  "artifact_ref": "test-evidence-ci-8421"
}
~~~

From these events, automation can:

1. Group by test ID and failure signature to spot candidates.
2. Compare failure counts against run counts within a window.
3. Open or update a flaky-test issue when detection thresholds trigger.
4. Route a triage owner based on component or suite ownership.
5. Alert when issues go unacknowledged or breach SLA.
6. Sync states, owners, and timestamps with the issue tracker.
7. Attach logs, JUnit reports, and per-attempt artifacts.

Avoid auto-closing issues solely because recent runs passed. Closure requires meeting stability criteria and sign-off from a responsible owner. Also avoid infinite auto-retries; cap retries, record per-attempt results, and preserve initial failure statuses.

## 13. Managing Handoffs and Owner Changes

Ownership can transfer due to on-call rotations, team changes, or discovering the root cause lies in another component. Handoffs must preserve continuity.

Every ownership transfer should record:

- Previous owner and new owner.
- Transfer timestamp and rationale.
- Summary of verified findings so far.
- Active hypotheses and ruled-out hypotheses.
- Links to relevant logs, runs, traces, PRs, and defects.
- Next action and expected update date.
- Blocked status and external dependencies if any.

Never reset detection timestamps or open a new issue simply because the owner changed. Total resolution time continues counting from the original issue creation; per-owner holding time can be tracked separately to analyze handoffs without replacing true defect age.

If an owner leaves the team or becomes unavailable, the triage lead must appoint a successor. Never leave accountability under a generic team name without a named individual or coordinating role.

## 14. Avoiding Perverse Incentives from Time Metrics

SLAs and dashboards are workflow-improvement tools, not scorecards for blaming individuals. Evaluating owners solely on days-to-close encourages premature closures, mislabeling, retrying until green, or prolonged quarantines.

To prevent gaming:

- Evaluate alongside root-cause quality, recurrence rate, and verification rigor.
- Separate owner-controlled time from external dependency wait time.
- Never penalize owners for honestly marking `Blocked`; require an unblocking plan.
- Never treat quarantine as completion.
- Never use closed issue count as a standalone productivity metric.
- Account for investigation difficulty, impact, and evidence quality.
- Allow SLA updates when investigation scope shifts, logging reason and approver.

The goal is reducing how long unstable tests linger and cutting duplicated team effort while ensuring critical tests still run with trustworthy evidence.

## 15. Flaky Test Lifecycle Tracking Checklist

- [ ] Flaky-test issue exists linking test ID and failure events.
- [ ] Timestamps recorded for detection, acknowledgment, triage, assignment, and milestones.
- [ ] Exactly one accountable owner assigned at any given time.
- [ ] Severity/priority grounded in pipeline impact, scope, and rate with sample size.
- [ ] Next action, update deadline, and blocking reason (if Blocked) documented.
- [ ] Mitigation/quarantine records risk, owner, and review deadline.
- [ ] Retries and initial failures preserved as evidence.
- [ ] Fix linked to commit/PR and root-cause defect.
- [ ] Verification criteria agreed before execution.
- [ ] Verification window covers the environment, workers, and failure-inducing conditions.
- [ ] Dashboard tracks aging, SLA, time to fix, reopens, and quarantine age.
- [ ] Owner handoffs preserve original timeline and decision history.
- [ ] Issue closes only after meeting stability criteria with verifier sign-off.

## Conclusion

Tracking flaky-test resolution time requires end-to-end coverage from detection through verification and closure, with consistently defined milestones for acknowledgment, triage, assignment, investigation, mitigation, fix, and verification. Every issue needs one accountable owner, a next action, and an update deadline; when multiple teams collaborate, handoff history must stay intact. Combining impact-tiered SLAs, aging reports, CI telemetry, and rigorous stability verification enables teams to expose bottlenecks, govern quarantine, and shorten instability lifecycles while keeping test results reliable and traceable.
