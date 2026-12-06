# Distinguishing Temporary Mitigation from a Permanent Fix

In incident management, the immediate goal is to **reduce user impact and restore safe service delivery**. Finding and eliminating the root cause remains necessary, but it is usually not a prerequisite for starting to mitigate damage. Distinguishing between these two types of work helps the on-call team choose the right action at the right time, avoiding prolonged outages spent chasing a perfect solution or declaring an incident fully resolved when only the symptoms have been masked.

After this lesson, learners will be able to:

- Explain how **temporary mitigation/workaround**, **recovery**, and **permanent fix** differ in goal, evidence, and remaining risk.
- Choose a mitigation measure suited to impact severity, safety, and reversibility.
- Set verification criteria confirming the service has recovered, including data and transaction correctness.
- Turn a stopgap measure into engineering work with an owner, completion criteria, and a review deadline.

## 1. Three Commonly Confused Concepts

### Temporary Mitigation: Limiting Damage During the Incident

**Mitigation** is an action that reduces the scope, intensity, or duration of an incident's impact. This measure may address a symptom, isolate a failing component, or shift traffic to another healthy path; it **does not necessarily eliminate the root cause**.

Examples:

- Temporarily disabling a non-essential feature with a *feature flag* so the main checkout flow continues operating.
- Reverting to a previously stable deployment version (*rollback*) when errors appear right after a release.
- Limiting traffic, concurrent jobs, or applying *load shedding* to prevent cascading system overload.
- Switching to a standby serving region (*failover*) after verifying data and that the secondary path can handle requests.
- Temporarily queuing non-urgent tasks in a bounded queue, with clear communication that processing will be delayed.

All of these measures carry **trade-offs**: disabling a feature degrades the experience; rate limiting may reject requests; failover risks data divergence; adding resources may only buy time before the failure recurs. Therefore, mitigation needs an owner, a way to measure effectiveness, and an exit plan.

### Recovery: A Verified Service State

**Recovery** is an outcome confirmed by operational signals and real user experience, not merely the successful execution of a command. For example, a drop in API error rates after a rollback is a good signal, but you must still check stuck transactions, unprocessed queues, duplicate writes, and critical user flows.

Recovery can be achieved **through a temporary measure**. In that case, the operational incident can move to a monitoring phase or close according to the organization's process, while recurrence risk and remediation work remain open.

### Permanent Fix: Addressing the Failure Mechanism and Recurrence

A **permanent fix** resolves the verified technical cause and/or adds the safeguards needed so the same class of failure does not continue causing similar impact. The work may involve code fixes, configuration adjustments, redesigning dependency flows, operational changes, or adding tests, alerts, and safety limits.

A small patch can still be a permanent fix if it genuinely resolves the cause and is verified. Conversely, a rapidly deployed code change is still just a *workaround* if it masks symptoms, depends on manual intervention, or leaves the underlying failure mechanism intact.

> **Classification rule:** Do not judge by the tool used (rollback, hotfix, scaling resources, or changing config). Ask: **does this action resolve the proven cause, operate safely in day-to-day operations, and have verification that prevents recurrence?**

## 2. Comparing the Two Types of Actions

| Criterion | Temporary Mitigation | Permanent Fix |
|---|---|---|
| Core question | "What is the safest thing to do to reduce impact **right now**?" | "What caused the failure, and what change makes recurrence unlikely?" |
| Goal | Reduce errors, shrink blast radius, restore critical functionality | Eliminate or control the failure mechanism and contributing factors |
| Timing | Prioritized while impact is ongoing | Usually after stabilization; can be investigated in parallel if staffing allows |
| Examples | Rollback, disabling a feature flag, rate limiting, region failover, intentional degradation | Fixing a connection leak, improving timeouts/retries, decoupling dependencies, adding load limits and tests |
| Success criteria | User and service metrics recover; no greater harm is introduced | Cause is resolved, relevant tests pass, deployed safely and monitored post-release |
| Residual risk | Root cause may remain unfixed; workaround has limits and cost | New changes carry regression risk; must be controlled via testing and staged rollout |
| Tracking | Incident log, on-call owner, re-evaluation time, rollback conditions | Follow-up ticket, technical owner, acceptance criteria, runbook and postmortem updates |

**A single incident may require multiple mitigation measures but only a few permanent fixes.** The two types of work can also overlap: rolling back a faulty release both reduces impact and removes the buggy version from the current environment, yet the release still needs to be fixed and tested before being shipped again.

## 3. Choosing Actions by Incident Management Priority

When a service is degraded, the on-call team must balance **time to mitigate** against **the risk of the remediation action itself**. A fast option that risks data loss, double-charging, or expanding the blast radius is not a good option.

### Decision Flow

```mermaid
flowchart TD
    A["Detect and assess impact"] --> B{"Is the service causing significant impact?"}
    B -->|Yes| C["Select a safe, verifiable mitigation"]
    B -->|No| H["Investigate and prioritize by risk level"]
    C --> D["Deploy with an owner and rollback path"]
    D --> E{"Has the service recovered and is data safe?"}
    E -->|Not yet| F["Roll back or switch approach"]
    F --> C
    E -->|Yes| G["Monitor stability, update communications"]
    G --> H
    H --> I["Verify root cause and implement permanent fix"]
    I --> J["Test, roll out gradually, measure results"]
    J --> K["Remove workaround, close work, and improve runbook"]
```

**Step 1 — Determine actual impact.** Confirm which users/customers are affected, which critical functions are broken, the scope by region or customer segment, start time, and severity per the organization's severity scale. Use signals such as error rate, latency, throughput, successful transaction count, queue backlog, and customer support reports. Do not infer from a single alert that the entire service is down.

**Step 2 — List a few viable options.** For each option, ask:

1. How long will it take to reduce impact, and what permissions/actions are needed?
2. Can it be **safely rolled back**? What triggers a rollback?
3. What are the risks to data integrity, security, transactions, or downstream dependencies?
4. Will it expand the *blast radius*—the affected scope—or push load onto another component?
5. Which signals measure success, how long do we monitor, and who decides to proceed?

**Step 3 — Choose and coordinate under control.** The *Incident Commander* (IC) coordinates priorities, decisions, and update checkpoints. The technical lead executes the change and records the timestamp, before/after configuration or version, and observed results; the communications lead updates stakeholders. Organizations may assign roles differently, but it must always be clear **who decides, who operates, and who verifies**. Avoid having multiple people edit the same component without coordination.

**Step 4 — Verify recovery and check for side effects.** Compare before/after metrics across the same scope, verify with test requests or real user flows, check remaining errors, and observe over an appropriate stability window. If there is no improvement or new errors appear, apply the predefined rollback plan.

**Step 5 — Separate deep investigation from emergency response.** Once impact is controlled, preserve logs, traces, timelines, and related changes to find the cause. Investigation can start during the incident if enough people are available, but do not delay a safe action capable of restoring service just because root-cause evidence is incomplete.

### Safety Boundaries

Do not trade away data integrity, authentication, authorization, or critical protective controls for a "green" dashboard metric. Do not silence alerts to make an incident look "error-free." If partial service degradation is unavoidable, announce the degraded scope and establish a plan for full restoration. In transactional, payment, or sensitive-data systems, **confirming no data loss or duplication** is just as important as reducing HTTP errors.

## 4. End-to-End Example: Payment API Exhausts Database Connections

Suppose a new release of the *checkout* service has a bug that fails to release database connections after a failed processing branch. As traffic increases, the connection pool is exhausted and many order requests fail to complete.

The following numbers are **for illustration only**, not standard operational thresholds for every system.

| Time | Observation and Decision | Meaning |
|---|---|---|
| 10:02 | Alert: checkout HTTP 5xx rate ~18%, p95 latency over 8 seconds, active DB connections hitting limit | Confirm user impact and initial facts; do not rush to assert root cause |
| 10:07 | IC assigns one person to check the latest release and one to verify data safety and rollback feasibility | Speeds up decision-making while keeping change control intact |
| 10:10 | Roll back the newly released checkout version; temporarily throttle background jobs competing for connections | **Mitigation:** returns load to a previously stable version and relieves DB pressure |
| 10:19 | 5xx rate drops below 0.5%, p95 below 800 ms; reconcile incomplete orders and monitor for 20 more minutes | **Verify recovery:** API metrics improve and transactions are checked |
| After stabilization | Reproduce the connection leak, fix the error branch so connections always return to the pool; add load tests and pool-usage alerts | **Permanent fix:** resolves failure mechanism and improves detection |
| Before re-release | Test failure cases, sustained load, and transaction reconciliation; canary by traffic slice with clear stop thresholds | Verifies the fix does not re-trigger pool exhaustion or regressions |

Simply increasing pool size or instance count may allow the connection leak to continue, and even risks exhausting the database's maximum total connections. Thus, it is likely only a stopgap that buys time and requires measuring impact on downstream infrastructure. Similarly, rolling back in this example does not mean the buggy code is fixed: when the feature is released again, the incident conditions can reappear.

### The Same Measure Can Change Category by Context

Consider the action "increase connection pool limit":

- If you only raise the limit to delay exhaustion caused by a connection leak, that is a **temporary mitigation**.
- If investigation determines the old limit was below legitimate load demand, and the new limit has been tested against database capacity with appropriate alerts and headroom, that change **can be part of a permanent fix**.

Whether an action is "temporary" or "permanent" lies in **the failure mechanism addressed and the verification evidence**, not in the command name or size of the change.

## 5. Choosing Options in Other Scenarios

| Scenario | Candidate Mitigations | Permanent Fixes to Evaluate | Risks to Check |
|---|---|---|---|
| New release increases 5xx errors | Rollback or disable the new feature | Fix the reproduced bug; add tests and canary with stop gates | Schema compatibility, data written by the new version |
| External payment provider outage | Switch to a tested backup provider or pause order confirmation with clear notice | Redundancy design, timeouts, circuit breakers, retry handling, reconciliation | Double-charging, lost transaction state, inaccurate buyer notifications |
| Service overloaded by abnormal traffic spike | Rate limiting, load shedding, degrading non-essential functionality | Capacity planning, bottleneck optimization, autoscaling, load testing | Shifting traffic to dependent services, blocking legitimate customers |
| Task queue growing rapidly | Limit intake rate, prioritize critical tasks, pause secondary processing | Fix slow processing/retry bugs, add backpressure, dead-letter queue, latency observability | Dropped tasks, duplicate processing, exceeding retention TTL |
| Deployment region unavailable | Failover to a verified standby region | Remove single points of failure, practice region failover, improve fault tolerance | Replication lag, data loss, standby region capacity |

These options are **candidates**, not mandatory prescriptions. Every system has its own constraints regarding consistency, legal obligations, acceptable degradation, and rollback capability.

## 6. When Can You Say "Mitigated" or "Fully Resolved"?

Distinguish three milestones in the incident log:

1. **Mitigated:** the impact trend has clearly declined due to a recorded action, though degraded functionality, backlog queues, and recurrence risk may remain.
2. **Recovered/Resolved:** critical flows operate within acceptable thresholds, the system stays stable over an appropriate observation window, and remaining consequences have been addressed or have an accepted plan. Use of the `resolved` label depends on organizational process; open risks must be stated clearly.
3. **Permanent fix verified:** the cause/failure mode is verified; the fix passed relevant tests, rolled out under control, and the workaround is no longer needed. Related preventive actions are tracked to completion.

To confirm service recovery, check at least four groups of evidence:

- **Availability and performance:** error rate, latency (e.g., p95/p99), throughput, completion of primary user flows; compare against SLIs/SLOs and an appropriate baseline.
- **Backlog:** queue depth and age, catch-up processing backlog, retrying tasks, expired requests.
- **Correctness:** reconciliation checks, stuck or duplicate orders/transactions, data consistency, information visible to customers.
- **Stability and dependencies:** resources, pool utilization, downstream errors, impact on other regions; continue monitoring long enough to catch recurrence.

Do not conclude "completely resolved" just because a dashboard turns green, an instance restarts successfully, or an alert stops firing.

## 7. Documenting Workarounds So They Do Not Become Indefinite Operational Debt

Every mitigation measure needs a brief record in the incident log or runbook. It helps the incoming on-call engineer know the system is in an abnormal state, why that state exists, and what to do if impact recurs.

**Illustrative** template example, not a configuration to run directly:

```yaml
incident: INC-EXAMPLE-001
service: checkout
kind: temporary_mitigation
action: "Roll back faulty checkout version to verified version"
decision_owner: "Incident Commander"
executor: "On-call checkout"
started_at: "10:10 (local time, record with actual date)"
reason: "5xx spiked, connection pool exhausted after release"
expected_effect: "Restore checkout payment success rate"
validation:
  - "Monitor error rate, p95, and DB connections"
  - "Reconcile stuck/duplicate orders; test checkout flow"
  - "Monitor stability over agreed window"
rollback_or_stop_condition:
  - "Errors increase or new data divergence detected"
residual_risk: "Faulty version not yet fixed for re-release"
review_time: "At shift handoff and when fix is ready"
follow_up: "Ticket to fix connection leak + load testing"
```

When disabling a feature flag, record the **old value, new value, affected user group, and re-enable conditions**. For failover, record source/target regions, data sync verification, and failback conditions. If a workaround causes ongoing cost, risk, or prolonged degradation, proactively re-evaluate it rather than leaving it untouched across multiple shifts.

## 8. Transitioning from Emergency Response to a Permanent Fix

After the service stabilizes, the team conducts an investigation and a *blameless postmortem*. The goal is to understand **the system and conditions that led to the incident**, not to assign personal blame.

A concise workflow:

1. **Build an evidence-based timeline:** first alert, changes near the failure time, symptoms, response decisions, mitigation time, recovery verification.
2. **Separate symptoms, failure mechanism, and contributing factors:** for example, the symptom is HTTP 5xx; the failure mechanism is not returning connections to the pool; contributing factors are missing failure-path tests and missing resource alerts.
3. **Form hypotheses and verify:** use logs, traces, metrics, and reproduction in a controlled environment; do not turn temporal coincidence into a definitive conclusion.
4. **Design the fix and defense layers:** fix the triggering condition, add limits/self-protection when dependencies fail, observability, edge-case tests, and rollback scenarios.
5. **Release with stop criteria:** functional, regression, load, and fault-tolerance testing; canary/rolling rollout when appropriate, monitoring user signals and data state.
6. **Close the loop:** remove the workaround when safe, update the runbook, rehearse again if needed; assign action items to owners with acceptance criteria and review dates.

An action item like "improve database stability" is too vague. It can be written more specifically: "Add checkout flow tests when the DB returns errors; verify the connection pool returns to baseline after 1,000 simulated failed requests; owner: Checkout team; acceptance via CI and canary observation." Test values and scenarios must be based on actual system characteristics.

**A permanent solution does not mean only a single code change.** Multiple coordinated measures may be needed: fixing bugs, adding a *circuit breaker*, tuning bounded timeouts/retries, standardizing idempotency, early degradation detection, and scenario drills. These actions reduce incident probability, shrink blast radius, or shorten recovery time; never promise "it will never recur."

## 9. Common Mistakes and How to Spot Them

| Misconception | Why It Is Dangerous | Appropriate Approach |
|---|---|---|
| "Rollback is done, so the bug is fixed at the root." | The faulty version can return in the next release. | Create work to fix the release and verify before shipping again. |
| "We must find the exact root cause before recovering." | Users suffer longer while a safe mitigation is available. | Prioritize reversible, measurable actions; investigate deeply once stable. |
| "Adding resources is a sustainable solution." | Can mask resource leaks, raise costs, or overload the database. | Verify the bottleneck and downstream capacity before treating scaling as a fix. |
| "No more alerts means no more data issues." | Queues, reconciliation, and duplicate transactions may still be unhandled. | Verify user flows and business correctness alongside infrastructure metrics. |
| "If the workaround works, just leave it as is." | Subsequent on-call shifts won't know limits, owner, or when to remove it. | Log the change, assign an owner, risks, removal conditions, and re-evaluation date. |

## 10. Self-Check on Classification

**Scenario A:** An endpoint fails when a new product recommendation feature is enabled. The on-call team disables the feature flag, revenue through the order flow returns to normal; the source code bug is not yet fixed. **Classification:** temporary mitigation and possibly core functionality recovery, **not yet** a permanent fix. Monitor the scope of the disabled feature and create fix/test work before re-enabling.

**Scenario B:** After a postmortem, the team confirms unbounded retries overload a dependency when it is slow. The team adds exponential backoff with jitter, a max retry count, timeouts, and tests for degraded dependency scenarios; canary deployment succeeds and temporary rate limits are removed. **Classification:** part of a verified permanent fix, provided real data constraints and load thresholds are met.

**Scenario C:** The service reports fewer errors because the on-call team silenced all checkout alerts, yet customers still cannot place orders. **Classification:** not a successful mitigation; only observability was altered. Restore monitoring and re-measure actual impact.

## Takeaways

- **Temporary mitigation** answers: *How do we safely reduce harm to users right now?*
- **Recovery** answers: *What evidence shows the service and data have returned to an acceptable state?*
- **Permanent fix** answers: *What root cause/failure mechanism was addressed and what proves the change is durable?*

In Incident Command practice, **stabilize the service, verify recovery, communicate clearly, then close the investigation and improvement loop**. A documented, monitored, and timely-removed workaround is a valuable response tool; a forgotten workaround can become the source of the next incident.
