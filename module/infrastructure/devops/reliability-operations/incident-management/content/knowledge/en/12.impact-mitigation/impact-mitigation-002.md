# Choosing Actions Based on Impact and Reversibility

In service incident management (*Incident Management*), choosing a response action is a decision made under incomplete information, time pressure, and the risk of making things worse. **Impact level** tells you how urgent action is; **reversibility** tells you how far the on-call team can return the system to a safe state if the hypothesis is wrong or the measure fails. These two factors must be evaluated together, alongside data risk, intervention time, and evidence of effectiveness.

This is part of the **Impact Mitigation** chapter in the `DEVOPS_INCIDENT_MANAGEMENT` module. It connects incident detection and severity classification, *Incident Command* orchestration, mitigation and recovery verification, crisis communication, runbook updates, blameless postmortems, and response drills.

**After this lesson, you will be able to:**

1. Estimate current impact, worsening trend, and expected harm if no intervention is taken.
2. Assess whether an option is truly reversible or only reverts configuration while business impact has already occurred.
3. Use an impact × reversibility matrix to prioritize actions, along with exceptions that require urgent handling.
4. Prepare preconditions, stop thresholds, rollback plans, and post-action verification evidence.
5. Record, explain, and hand off decisions across roles in Incident Command.

## 1. Start from User and Business Impact

A CPU alert, a pod restart, or a rising error chart is **not enough** to determine severity. Incident classification must be based on actual impact or imminent risk, according to the **SEV/Priority scale defined by the organization**. There is no single universal SEV1 or SEV2 threshold for every service.

Record the following impact dimensions:

| Assessment Dimension | Question | Observable Signals |
|---|---|---|
| **Scope** | How many users, regions, tenants, or services are affected? | Failed session/transaction rate, distribution by region and customer |
| **Critical functionality** | Can users complete core actions? | Login, ordering, payment, data export, primary APIs |
| **Harm severity** | Is it outage, latency, or data/billing/security corruption? | Duplicate transactions, missing data, wrong permissions, incomplete requests |
| **Duration and trend** | Is the situation stable or spreading rapidly? | Error rate, p95/p99, backlog age, error budget burn rate |
| **Headroom / tolerance** | How much time remains before safety limits are breached? | Queue capacity, transaction deadlines, storage capacity, standby load capacity |
| **Dependencies and propagation** | Can the error trigger a cascading failure? | DB connection exhaustion, retry storm, standby region pushed into overload |

Do not equate **impact level** with **user count**. A data-exposure bug affecting a very small group can be more severe than slow product recommendations for many users. Also distinguish **ongoing impact** from **potential risk**: data may not be lost yet, but a worker writing corrupted records to the database requires stopping the damage very early.

### Impact Changes Over Time

Suppose 2% of requests fail, but they are payment requests that cannot be safely retried. Even though the overall error rate is low, damage can accumulate rapidly. Conversely, a product recommendation service running 200 ms slower briefly can be monitored further if purchase journeys are not materially affected.

When data is incomplete, the Incident Commander (IC) can mark the severity level as **provisional**, state assumptions, and set a re-evaluation time. **Uncertainty does not mean waiting passively**: you can prioritize gathering evidence or taking low-risk defensive actions while continuing to verify impact.

## 2. "Rollbackable" Does Not Necessarily Mean "Reversible"

**Reversibility** is the degree to which technical state **and business consequences** can be restored after an action. It depends on actual system conditions, not on the name of the operation.

Evaluate at least five aspects:

1. **Config/code:** Can the previous flag, image, route, or config be restored? Is the old version compatible with the current schema and API?
2. **Data and state:** Has the change written, deleted, duplicated, transformed data, or triggered external side effects? Can it be reconciled and compensated?
3. **Load and dependencies:** After reverting, will traffic surge back and re-trigger the failure? Do queues, caches, or sessions hold hard-to-revert state?
4. **Time and permissions:** How long does it take to revert and who has permission to act? Has the backout command been rehearsed under similar conditions?
5. **Verifiability:** Can you tell the system actually returned to a safe state, or only that the rollback command exited with success?

For practical use, **reversibility** can be grouped into three qualitative levels:

| Level | Characteristics | Conditional Examples |
|---|---|---|
| **High** | Verified rollback path, short execution time, little or no hard-to-retract external state | Disabling a read-only feature via feature flag, changing versioned configuration |
| **Medium** | Main part can be reverted, but requires compatibility checks, backlog handling, or dependency sync | Rolling back a schema-compatible deployment, reducing concurrency and waiting for queues to drain |
| **Low** | Causes hard-to-recover state changes or has an unverified, slow backout path with external dependencies | Column-dropping migrations, data deletion, bulk rewrites, fund transfers, failover risking lost writes |

Classify **by specific context**. Rollback is often useful, but after a destructive schema migration or after a new version writes data in an incompatible format, rolling back the application can make the service fail worse. A seemingly easy-to-toggle feature flag can still leave thousands of transactions written under the new logic needing reconciliation.

### Distinguishing Reversibility from Recoverability

- **Reverting the operation:** returning config/version to its prior value.
- **Service recovery:** verifying core functions are back within acceptable bounds.
- **Data/business recovery:** reconciling, restoring from valid backups, or compensating for changes that already occurred.

These three things **do not happen automatically at the same time**. For instance, restoring a database backup can lose valid writes that occurred afterward. Thus, "having a backup" is not enough to conclude a data-destructive operation is safe.

## 3. Impact × Reversibility Matrix

The matrix below is a **decision-support tool**, not a replacement for organizational severity rules, information security policies, or approval authorities. For simplicity, "low or unclear reversibility" includes options lacking reliable backout evidence.

| | **High Reversibility** | **Low or Unclear Reversibility** |
|---|---|---|
| **High / Rising Impact** | **Prioritize fast deployment review:** compatibility-verified rollback, feature flag off, limiting the error path; with an owner and stop thresholds. | **Requires clear coordinated decision:** prioritize isolating and narrowing scope first; consider high-risk measures when the harm of inaction is even greater. |
| **Low / Stable Impact** | **Controlled intervention or short observation:** choose small changes, measure before/after, avoid expanding blast radius. | **Usually defer high-risk changes:** gather more evidence, test on a narrow scope, plan recovery and escalations if impact changes. |

Read the matrix using **two sequential questions**:

1. **If we do nothing during the time needed to prepare and execute, what harm will occur?**
2. **If we execute and the hypothesis is wrong, what harm could it cause and how long will it take to recover?**

Labels like "high/low" must be tied to data, such as percentage of failed transactions, user count, degree of data divergence, backlog growth rate, plus backout time and evidence. Do not assign arbitrary percentage thresholds to a SEV level.

### Handling Important Exceptions

In incidents involving risk of **corrupted writes, double-charging, or data exposure**, a highly disruptive action that blocks writes or isolates a component can be safer than continuing to serve incorrect results. For example, putting a write API into intentional rejection mode lowers availability, but prevents hard-to-fix damage later. This decision still requires the IC to coordinate with business, data, and security owners while clearly communicating the paused functionality.

The matrix **does not mean "high impact means act at any cost"** or "never do something hard to reverse." It forces decision-makers to compare the harm of **acting** against the harm of **waiting**.

## 4. Decision Workflow During an Active Incident

```mermaid
flowchart TD
    A["Detect incident, establish Incident Command"] --> B["Measure current impact and spread rate"]
    B --> C["List feasible mitigation options"]
    C --> D["Assess reversibility and data risks"]
    D --> E{"Is there a fast-enough safe option?"}
    E -->|Yes| F["Assign owner, measurement checkpoints, stop and rollback criteria"]
    E -->|Not yet| G["Isolate scope, gather more evidence, escalate"]
    G --> C
    F --> H["Execute one coordinated change"]
    H --> I{"Has impact dropped and is state safe?"}
    I -->|No| J["Stop/revert if safe, re-evaluate"]
    J --> C
    I -->|Yes| K["Monitor stability, check data and backlog"]
    K --> L["Communicate, hand off risks, investigate and fix permanently"]
```

### Step 1 — State the Immediate Objective Clearly

Express it as a measurable outcome, such as: "Reduce checkout errors in region A and prevent duplicate payments" or "Block writes that could corrupt data until logic is verified." A good objective reflects **user impact and business safety**.

At the same time, estimate the **cost of waiting**: number of transactions continuing to fail, potential data loss, queue growth, and limits about to be breached. If the situation is spreading fast, waiting for a "clean" solution may be the biggest risk.

### Step 2 — Compare Qualifying Options

Rank at least two options plus a "no intervention yet, bounded observation" option if safe. For each option, record:

| Question | What to Verify |
|---|---|
| Expected effect | What type of impact does it reduce? Does it help users or just make metrics look better? |
| Time to effect | How long to prepare, execute, and observe results? |
| Blast radius | System-wide change or scoped by region, user group, instance, or feature? |
| Reversibility | Has the backout path been tested? Are there data risks or external side effects? |
| Dependencies | Will it overload DB, queue, provider, or standby region? |
| Outcome evidence | Which SLIs, logs/traces, test transactions, data reconciliation, and observation window? |
| Stop conditions | What signals force stopping, reverting, or switching to another option? |

Total time to know whether an option works can be roughly expressed as:

\[
T_{\text{to evidence}} =
T_{\text{prepare}} +
T_{\text{execute}} +
T_{\text{observe}}
\]

This is only a **mental framework**, not a formula to mechanically optimize a single number. A two-minute action whose data state cannot be observed may be less safe than a five-minute action with clear recovery evidence.

### Step 3 — Lock In Roles and Decision Boundaries

In Incident Command, the **IC** coordinates objectives and option selection within delegated authority; the **technical lead/operations** analyzes feasibility, executes, assesses rollback, and verifies; the **communications lead** announces impact, ongoing measures, and next update checkpoints. Bring in data, security, or business specialists when a decision risks hard-to-retract consequences.

For high-risk operations, apply cross-checks or emergency approvals **according to organizational process**. Even in severe incidents, everyone must still know who holds final decision authority. Do not let multiple people independently make conflicting changes because each person is looking at a different chart.

### Step 4 — Prepare Safety Thresholds Before Acting

Before clicking deploy or running a command, know:

- **Baseline state:** revision, config, feature flags, traffic routes, schema version, relevant resource metrics.
- **Entry preconditions:** appropriate access permissions, compatibility, standby capacity, replication lag, queue status.
- **Stop thresholds:** rising errors/latency, corrupted transactions, downstream resources exceeding limits, inconsistent data signals.
- **Backout procedure:** execution steps, dependency order, required time, operator, and verification method.
- **If non-reversible:** isolation plan, preventing further impact, and safe recovery; do not pretend a complete rollback exists.

If possible, **limit scope first**: canary a traffic slice, an appropriately chosen tenant, a region, or a loosely coupled feature. Small scope is only useful if the real scenario is still tested; for shared-dependency failures, a small canary may miss risks that appear under full load.

### Step 5 — Execute, Observe, Re-decide

Record the timestamp, operator, and specific change. Monitor before/after across the same scope; check critical user flows, queue growth, data integrity, and downstream systems. If negative signals cross stop thresholds, **do not cling to an option just to defend an initial decision**. Stop and revert when safe, or isolate further if direct reversal is dangerous.

The stability monitoring window depends on the failure mechanism: hourly jobs or slow connection leaks require longer observation than a single test request. Clearly mark **mitigated**, **service recovered**, and **permanent fix verified** as distinct milestones.

## 5. Accurately Reading the Risks of Common Actions

| Action | Strengths | Conditions for High Reversibility | Easily Missed Risks |
|---|---|---|---|
| **Disable feature flag** | Quickly isolates a function | Flag can be safely re-enabled; creates no incompatible data state | Previously written data, stale caches/clients, users losing functionality |
| **Rollback deployment** | Returns to previously stable code | Compatible schema/API and old artifact still deployable | New-version data, migrations, in-flight processes, workers sharing queues |
| **Rate limiting / load shedding** | Protects overloaded components | Traffic can be restored gradually, backlog is controlled | Dropping legitimate requests, client retries, traffic spike when re-opened |
| **Reduce concurrency / pause consumer** | Limits cascading impact to DB/downstream | Queue has adequate retention and bounds, no dropped tasks | Aging backlog, TTL expiration, duplicate processing on restart |
| **Region/provider failover** | Avoids failing component | Data, routing, capacity, and failback path are verified | Replication lag, split-brain, sessions, idempotency, fees, transaction state |
| **Restart process/pod** | Clears transient bad state, familiar operation | Stateless app or reliable checkpoint/recovery mechanism | Loss of in-RAM state, wiping investigation traces, startup spike, recurring failure |
| **Increase replicas or connection pool** | Adds immediate capacity at some bottlenecks | Can scale down safely, downstream has headroom | Exceeding DB connection limits, amplifying retries, masking resource leaks |
| **Block writes / switch to read-only** | Stops worsening damage when data corruption suspected | Relevant write paths identified, recovery and reconciliation known | Intentional business disruption; background jobs may still write if missed |
| **Restore backup / reverse migration** | Can address severely corrupted data | Restore procedure tested, valid recovery point and new-write strategy | Losing valid recent writes, broken references, hard-to-reverse changes, wide impact |

For example, "restarting a pod is a small change" is only true if that pod holds no valuable state, causes no sudden load spike, and has enough serving replicas. Analyze the **environment** before labeling a **command** as low-risk.

## 6. Practice Scenario 1: New Release Incident with a Safe Rollback Path

**Hypothetical context:** After a 14:00 deployment, checkout API 5xx rises from under 0.2% to 12% in one region; about 30% of payment requests in that region are failing. There are no signs of corrupted data writes, though processing queues are slowing down. The deployment team confirms the prior version is compatible with the current database and rollback has been tested.

| Option | Expected Effect | Reversibility / Risk | Decision |
|---|---|---|---|
| Roll back new version | Restores the failing checkout flow | Relatively high since compatibility is confirmed; still must check transactions and backlog | **Prioritize** and monitor immediately after action |
| Scale up checkout instances | Could increase throughput | Can scale down, but does not fix logic bug and adds DB pressure | Do not pick as primary measure without evidence of CPU bottleneck |
| Wait to find exact root cause | Aids deep investigation | Transaction losses continue accumulating | Investigate in parallel if resources allow; do not delay safe rollback |

**Sample stop condition:** If rollback introduces new data errors or the successful transaction rate keeps dropping, halt expansion, re-evaluate compatibility, and consider isolating traffic. When metrics recover, reconcile failed/pending transactions, observe stability, then update incident status. All numbers in the example are illustrative, not standard thresholds.

## 7. Practice Scenario 2: Risk of Corrupted Writes, Low Reversibility

**Hypothetical context:** A new change may submit the same charge request multiple times on timeout. Only 0.8% of transactions show anomalies, yet **each duplicate transaction can have severe consequences**. Direct data repair and refunds are complex processes; the "payment retry" function can be disabled via flag, while the payment intake system has external queues and incoming webhooks.

Here, you must not conclude "low impact" just because 0.8% is a small number. **Potential harm and the low reversibility of financial transactions** make the risk significant.

A response sequence could be:

1. IC brings in payment and reconciliation experts; confirms the suspicion using transaction IDs, idempotency keys, and provider-side status.
2. **Block the source of duplicate requests** using a flag or other verified safety control. If safety cannot be assured, consider pausing new payment intake with a clear outage notice to prevent escalating harm.
3. Isolate retry handling for transactions in unknown states; **do not bulk-retry** before verifying idempotency mechanisms and provider status.
4. Reconcile internal records against the provider, classify erroneous transactions, and execute compensation per approved business procedures.
5. Re-enable write flows only after ensuring safety controls and duplicate-error monitoring are in place.

Pausing payments may increase errors or lower completed transactions in the short term, but it can be the **right harm-mitigation measure** when continuing operation risks losing money and customer trust.

## 8. Practice Scenario 3: Minor Degradation, High-Risk Option

**Hypothetical context:** An internal reporting page loads twice as slow for 10 minutes, with no data loss and a limited number of affected users. One proposal is to fail over the entire database to a standby cluster whose failover has not been rehearsed and whose replication lag has not been measured.

This falls into **low impact × low/unclear reversibility**. Failing over could bring down the reporting system and other services more broadly, or even create data consistency risks. A more reasonable choice is narrowing the investigation (slow queries, background jobs, resources), throttling reporting tasks if safe, or bounded observation with a re-evaluation checkpoint. If symptoms worsen or threaten transactional writes, **re-assess impact and the matrix immediately**.

This scenario is a reminder that "strong action" does not mean "good response."

## 9. Decision Record Template for the Incident Commander

Below is an **illustrative record**, not an automatically executable configuration. Thresholds and roles must be adapted to the actual service.

```yaml
incident_id: INC-EXAMPLE-042
service: checkout
assessed_at: "2026-10-01T14:08:00+07:00"
incident_commander: "On-duty IC"
impact:
  observed: "About 30% of payment requests in region A failing"
  trend: "Rising after deployment; backlog growing"
  data_integrity: "No divergence seen yet; continuing reconciliation"
  severity: "Per internal severity scale, verifying"
chosen_action:
  type: "rollback_deployment"
  scope: "Checkout region A"
  rationale: "Prior version is tested and still schema-compatible"
  reversibility: "High for code; must verify transaction states"
  owner: "On-call checkout"
  recorded_previous_revision: "Pre-deployment revision"
  expected_result: "Error rate drops, successful transactions recover"
  checkpoint: "Immediately post-rollout and at agreed observation mark"
  stop_conditions:
    - "Duplicate or missing transactions appear"
    - "Error rate or latency increases further"
  backout_plan: "Halt expansion, assess state; execute tested fallback plan"
alternatives_considered:
  - "Add replicas: no evidence of resource bottleneck"
  - "Monitor longer: transaction losses continue increasing"
verification:
  - "Compare 5xx, p95, and payment success rate"
  - "Reconcile pending transactions and queue processing capacity"
communications:
  owner: "Communications lead"
  update_at: "At checkpoint agreed by IC"
follow_up: "Investigate release, update runbook and tests"
```

The key value of this record is **traceability of why the option was chosen**, the assumptions held at the time, the decision-maker, how it was monitored, and residual risks. After the incident, it feeds into the blameless postmortem; avoid judging a decision as wrong solely because more information became available later.

## 10. Communicating and Confirming Recovery After Action

In status updates, avoid writing "fixed the bug" when only a single operation has finished. A concise message should answer:

- **Ongoing impact:** affected functions, audiences, regions, and start time if known.
- **Chosen action:** e.g., isolating the write path or rolling back a new version, along with intentional temporary impact.
- **Current evidence:** success rate, latency, backlog, reconciliation results; what remains unverified.
- **Next update time:** a checkpoint designated by the IC, even if there is no new change.

Example internal message: "Checkout region A is seeing elevated errors after deployment. On-call has rolled back the new version; 5xx shows signs of dropping, but we are verifying pending transactions and data reconciliation. Current status: mitigation applied, **full recovery not yet confirmed**. Next update at the IC-announced checkpoint."

Confirm recovery only with evidence from **user experience + system metrics + data correctness + stability over an appropriate window**. For load-limiting or write-blocking actions, clearly state the service remains functionally degraded. Long-term actions such as fixing root causes, improving alerts, standardizing runbooks, and drills are handed off as tracked work with owners and acceptance criteria.

## 11. Misconceptions That Easily Lead to Wrong Decisions

| Misconception | Consequence | How to Check |
|---|---|---|
| "High SEV means taking the biggest action." | Hard-to-reverse actions can expand the incident. | Compare harm of waiting vs. risk of each action; prioritize safe isolation when appropriate. |
| "A single-command rollback is definitely safe." | Data, schema, and API contracts may have changed. | Confirm compatibility, backout path, and business impact. |
| "Only 1% of customers hit errors so it's not serious." | That 1% could be financial discrepancies or data leaks. | Evaluate consequence severity, not just percentage. |
| "5% canary succeeded so 100% will be safe." | Bugs may only trigger under full load or shared resources. | Measure load thresholds, dependencies, monitor during ramp-up, and set stop criteria. |
| "Changing nothing carries zero risk." | Losses may accumulate and errors may spread. | Calculate cost of delay; observe only with bounds and re-evaluation checkpoints. |
| "Silencing alerts means impact is reduced." | Only removes observability. | Directly measure user outcomes and business accuracy. |
| "The action was approved so no log is needed." | Loses handoff context and makes learning from the incident hard. | Record assumptions, decision-maker, state, and measured outcomes. |

## 12. Applied Exercises

**Exercise A — Choosing the lower-risk option.** After a deployment, the search API fails on 20% of requests. A tested feature flag exists to disable advanced filters; the side effect is customers lose those filters while basic search still works. Another proposal is rolling back the entire application cluster, even though the schema just changed and compatibility has not been proven.

**Hint:** Search impact needs to be reduced quickly. The feature flag option has a smaller change scope and a verified backout path; prioritize it if data correctness is unaffected. Cluster-wide rollback has unclear reversibility and needs compatibility verification first.

**Exercise B — Do not be fooled by metrics.** A billing service has a low 5xx rate but shows signs of generating duplicate invoices. The team can pause invoice creation for 15 minutes to inspect, or continue normal operation because the dashboard is green.

**Hint:** Business consequences may be hard to reverse. Verify quickly and consider blocking the corrupting write path; accept intentional functional degradation if appropriate. Confirm impact with business teams and reconcile before re-enabling. A "green dashboard" is not sufficient proof of safety.

**Exercise C — When to reopen traffic?** The team applied rate limits to protect the DB; errors dropped, but backlog grew and downstream is near connection limits.

**Hint:** Do not reopen to 100% immediately just because error rate fell. Set safe DB and backlog thresholds, ramp traffic gradually, monitor retries and backlog drain time, and keep a backout path. If backlog cannot drain safely, establish a supplementary handling plan and communicate degraded service status.

## Takeaways

- **Impact level** determines urgency, based on users, functionality, data, and spread risk.
- **Reversibility** must consider configuration, data state, dependencies, recovery time, and verification evidence.
- **High impact + easily reversible:** usually prioritize rapid intervention with guardrails. **Low impact + hard to reverse:** usually gather more evidence and narrow scope first.
- **Safety exception:** blocking a harmful function may lower availability but prevent far larger data or financial losses.
- **Every response decision:** record goal, rationale, owner, stop thresholds, failure handling plan, and verification method.

The core skill of Incident Command is not picking the "strongest" measure, but **reducing real harm as early as possible within clearly understood and monitored safety boundaries**. After stabilization, verify recovery, communicate remaining risks, and feed lessons into postmortems, runbooks, and drills.
