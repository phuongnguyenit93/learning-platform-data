# Defining Success Criteria, Stop Conditions, and Rollback Plans

During a service incident, many mitigation actions are deployed while on-call teams **do not yet know the exact root cause**: disabling a feature, shifting traffic, lowering worker counts, capping retries, adding replicas, or temporarily blocking a write flow. Every action is a hypothesis: *if we change X, impact Y will drop without triggering a worse impact Z*. Without defining upfront **what success looks like, when to stop, and how to return to a safe state**, responders risk prolonging an ineffective option, making overlapping changes, or causing a secondary outage.

In the **Impact Mitigation** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module, this skill connects detection, severity classification, Incident Command, investigation, and mitigation with recovery verification, crisis communication, blameless postmortems, runbook improvements, and drills. The focus is **making decisions backed by verification standards**, not merely running a management command cleanly.

**After this lesson, learners will be able to:**

1. Write measurable success criteria covering business outcomes, technical behavior changes, and data safety.
2. Select observation metrics, baselines, durations, scopes, and thresholds instead of relying on one global chart.
3. Distinguish *stop conditions*, *rollback triggers*, *timeboxes*, *escalation*, and incident closure criteria.
4. Design safe backout plans for stateless changes, queues, routing, and stateful systems.
5. Coordinate decisions via Incident Command, log evidence, and handle actions that cannot be cleanly reversed.

## 1. Three Questions to Answer **Before** Acting

Every major mitigation should have brief, clear answers to three questions:

> **Success:** "What must change—for users and for the system—to show this measure works?"
>
> **Stop:** "Which signals show the hypothesis is wrong, side effects exceed acceptable bounds, or evidence is insufficient to continue?"
>
> **Rollback / Backout:** "If we must stop, which safe state do we return to, how, who owns it, and how do we verify backout succeeded?"

For example, instead of writing "Disable Recommendation API to cut load," write:

- **Hypothesis:** Recommendation calls are holding product-viewing connections; skipping the call on the backend will ease load without affecting pricing/order data.
- **Success:** Actual calls to Recommendation drop; product viewing and valid checkout recover; connection pool saturation eases; zero new errors in unaffected cohorts.
- **Stop:** Over a representative window, core flows fail to improve, or pricing, access-control, or data/transaction errors appear.
- **Rollback / Switch option:** Preserve prior flag state and flip procedure, yet **re-enable only if the dependency is safe**. If re-enabling brings back bad load, stay in degraded mode and pick another measure—do not flip flags merely because a timer expired.

Here, rollback means **returning the system to a defined safe state**, not always "resetting every config back to how it was before."

## 2. Distinguishing Action Success, Impact Mitigation, and Recovery

An action can succeed at the control layer yet fail for users. For instance, a load balancer accepts new weights while clients keep using old connections; or scaling replicas succeeds while the database overloads on added connections.

| Milestone | What Happened | Required Evidence | What Cannot Be Inferred Yet |
|---|---|---|---|
| **Action accepted** | Admin API recorded the change request | Command succeeded; config revision/timestamp saved | Whether config propagated everywhere |
| **Action effective** | Actual system behavior changed across intended scope | Calls dropped, routes shifted, workers paused claims, replicas serve | Whether user impact dropped |
| **Impact mitigated** | Ongoing harm decreased without causing larger consequences | Business SLIs improve; dependency pressure eases; data stays safe | That all user cohorts, backlog, or root cause are resolved |
| **Core service recovered** | Critical flows meet acceptable thresholds over observation window | Completion rate, latency, correctness, capacity stable | That all secondary features returned |
| **Fully restored** | Full functionality and pending work meet defined criteria | No mandatory degradation left; backlog/reconciliation controlled | That permanent root cause is fixed |
| **Permanent fix verified** | Root cause or mechanism tested and monitored | Fix/tests/rollout, post-change monitoring, tracked action items | That a similar failure class can never recur |

The labels **mitigated** and **resolved** are typically defined by each organization's process; in updates, follow internal definitions and state remaining degradation explicitly.

### A Mental Formula

Treat mitigation success as an **intersection of multiple conditions**, not a blended average score:

\[
\text{Mitigation success} =
\text{effect applied}
\;\land\;
\text{user impact reduced}
\;\land\;
\text{safety preserved}
\;\land\;
\text{no unacceptable regression}.
\]

This is a **conceptual logical expression**, not an automated incident-scoring algorithm. A clean latency chart cannot compensate for duplicate charges; one healthy region cannot compensate for knocking down another region via shifted load.

## 3. Designing Measurable Success Criteria

### 3.1. Write in "Scope – Metric – Baseline – Window" Structure

Good criteria state:

1. **Scope:** system, endpoint, region, tenant, revision, request class, or user journey.
2. **Metrics:** business completion rate, latency, 5xx, rejected requests, queue age, transaction integrity, downstream load.
3. **Baseline:** compared against pre-incident levels, SLO, or measured steady state; thresholds confirmed by service owner.
4. **Window and sample:** observation duration, minimum representative requests/events, whether peak load is included.
5. **Safety:** invariants on data, permissions, money, ordering, and reconciliation obligations.

Example:

> "For production checkout in region A, over the **agreed observation window** post-route-shift, valid order completion returns within SLO bounds, p95 stays under the emergency threshold, duplicate payment rate is zero per available checks, and connections to the writer database stay away from dangerous limits."

Populate concrete **values from the real system's SLOs/telemetry** when executing. Avoid generic defaults since services vary in latency, risk, and load patterns.

### 3.2. Four Layers of Evidence

| Layer | What to Know | Example Metrics / Evidence | Why It Matters |
|---|---|---|---|
| **Configuration** | Did the control plane record the change? | Flag revision, routing weights, deployment generation, queue policy | Avoids confusing "command sent" with "applied cleanly" |
| **Actual behavior** | Do requests/jobs follow the new config? | RPS to failing version, consumer dequeues, in-flight, breaker rejects | Config caches, sticky sessions, and other workers may persist |
| **Business / user** | Do users achieve primary goals? | Checkout completion, search success, accurate order states, end-to-end latency | HTTP 200/5xx or CPU miss full impact |
| **Safety & spread** | Does the measure corrupt data or hurt other regions? | Duplicate/missing transactions, DB locks, queue TTL, quotas, other regions/tenants | Prevents "saving A by breaking B" |

**Technical signals are leading indicators**, yet mitigation conclusions must rest on **user outcomes and data risk**. Inspect all four layers proportionally to the incident.

### 3.3. Reading the Denominator Correctly

A classic measurement trap:

- Before change: 1,000 original checkout requests; 800 valid orders complete.
- After change: 1,000 original requests; 300 rate-limited at ingress; 690 of 700 **admitted** requests complete.

Success rate among admitted requests rose from \(800/1{,}000=80\%\) to ~\(690/700=98.6\%\), yet **completion rate over total original demand dropped to \(690/1{,}000=69\%\)**. That is not evidence of reduced user impact.

When measuring, separate:

- **Original requests:** user demand, excluding retries.
- **Attempts:** actual calls made after retries/fan-out.
- **Admitted:** requests accepted for processing.
- **Rejected/deferred:** rate-limited, shed, or queued items.
- **Completed correctly:** operations finishing accurately per business rules.

**Success by shrinking the denominator** is a measurement trap. Never drop 429/503s, pending states, or unreached requests from user impact assessments if they represent unserved demand.

### 3.4. Measure Along Meaningful Slices

Global dashboards can look green while one tenant group or region still fails. Slice by **endpoint, journey, region/AZ, tenant, release, client version, and task type**, keeping label cardinality reasonable and PII-free. Compare changed cohorts against healthy cohorts to spot side effects.

Once 100% of traffic leaves a buggy version, that version's error rate drops to zero simply because **it gets no requests**. Measure whether users are truly served at the destination and whether the destination sustains the load.

## 4. What Are Stop Conditions?

**Stop conditions** are signals requiring responders to **halt expanding or repeating a change** until re-evaluated. Stopping does not automatically mean **reverting to the old configuration**; the prior state may be actively harmful.

For example, after failing over traffic to region B, if B overloads, stop shifting more load. Yet flipping straight back to disconnected region A could take users completely offline. Choose the safe state based on live conditions.

### Five Categories of Stop Conditions

| Category | Warning Signal | Action to Consider |
|---|---|---|
| **Ineffective** | Enough time/samples elapsed without user SLI improvement or source load relief | Halt expansion, revisit hypothesis, switch measure |
| **Secondary impact** | Downstream DB/quotas/other clusters start failing; latency spreads to new cohorts | Halt load growth, isolate, or curb load at source |
| **Data / safety violation** | Duplicate/missing transactions, unclear writer ownership, skipped auth, wrong payment states | Block harm source immediately, investigate/reconcile, escalate to owner |
| **Loss of observability** | Dashboards/traces lose vital signals; cannot verify if config took effect | Pause risky steps, restore visibility, or switch to safer protection |
| **Timebox / backlog limit breached** | Queues near TTL, jobs near deadlines, workaround outlasted agreed limit | IC re-evaluates with business owner, switches option, or begins bounded recovery |

Separate three threshold levels:

- **Warning threshold:** anomaly seen, investigate; not necessarily an immediate halt.
- **Stop threshold:** halt further rollout; IC/on-call re-evaluates before the next step.
- **Emergency action threshold:** signs of data loss/corruption or severe cascading impact; apply pre-approved protective block immediately within authority.

Stop thresholds need concrete values, metric sources, and notification recipients. A note saying "if it looks bad, roll back" fails because it omits **bad by which metric, for how long, over how many requests, and whether rollback is safe**.

### Hysteresis: Preventing Oscillation

In overload incidents, **entering protection** can be more sensitive than **exiting protection**. For instance, halt concurrency increases near dangerous DB connection limits; to reopen, require sustained headroom with zero retry storms. This prevents rapid flapping.

Never use anti-flapping wait timers as an excuse to delay **stopping ongoing corrupted writes**.

## 5. Timeboxes, Observation Windows, and Re-evaluation Checkpoints

Every mitigation has three distinct timestamps:

1. **Action start time:** when config edit or operational command is saved.
2. **Time of effective change:** verified when live traffic/jobs/workers reflect the change, accounting for propagation lag.
3. **Time of sufficient evidence:** enough samples and duration observed to decide proceed, stop, or switch.

Never use command execution time as the measurement start if routes/flags take time to propagate. Conversely, never wait out a fixed long timer when data divergence appears and needs immediate blocking.

### Evaluation-Lag Example

Suppose an app uses long-lived WebSocket sessions; load balancers stop sending new requests to unhealthy pods while old clients stay connected. Setting pod weight to 0 cuts errors on **new requests** right away, yet users pinned to broken pods only recover upon reconnect or drain. Criteria must measure **residual connected users too**, rather than declaring everyone recovered right after routing updates.

For backlogs, a queue paused for minutes may sit below limits while arrival rate exceeds post-resume drain speed; **project oldest job age against retention/deadlines** and place checkpoints before risk materializes.

### Estimating Backlog Drain Time

With average arrival rate \(\lambda\), safe processing rate \(\mu\), and queued backlog \(B\), when \(\mu>\lambda\), simple linear drain time is:

\[
T_{\mathrm{drain}}\approx \frac{B}{\mu-\lambda}.
\]

Example: 120,000 queued jobs, producer adds 300/s, consumer safely handles 500/s; net drain is 200 jobs/s, giving theoretical backlog clearance around \(120{,}000/200=600\) seconds. **This is not a guaranteed forecast:** retries, errors, varying job costs, and fluctuating load can lengthen it. If \(\mu\leq\lambda\), backlog will not shrink under those assumptions.

Success criteria for pausing consumers must cover **both relieving core flows and clearing pending work before deadlines**.

## 6. Distinguishing "Stop," "Revert," "Rollback," and "Roll Forward"

| Action | Meaning | Example | Risks to Understand |
|---|---|---|---|
| **Stop / hold** | Take no further step; hold current state to assess | Stop shifting more traffic from A to B | Current state may still be unsafe |
| **Config rollback** | Return config/route values to a prior state | Drop 30% canary to 0%, restore prior quota | Old state may re-trigger the failure |
| **Revert deployment** | Restore prior code/artifact revision | Roll back buggy release | New schema or data may be incompatible |
| **Data restore** | Recover data from snapshot/backup under control | Restore a table or index from backup | Can lose recent valid writes, breach RPO, or overwrite good data |
| **Failback** | Move serving back to original system/region | Standby region back to primary | Needs data sync, sole writer confirmation, and capacity |
| **Roll forward** | Apply a new fix rather than going back | Schema-compatible patch, source-side retry cap | New change can fail and needs its own verification |
| **Compensating action** | Issue offsetting actions when history cannot be erased | Refund valid-recorded yet business-wrong charges | Not a clean reversal; needs reconciliation/audit |

**Safe rollback** means bringing the system to a verified serviceable—or at least non-harming—state with data consistency inside acceptable bounds. Sometimes that means **keeping a feature flag OFF**, not flipping it back to pre-incident settings.

### Reversibility Comes in Degrees

- **Easily reversible:** routing weight tweaks on stateless services when old targets remain healthy and data-compatible.
- **Conditionally reversible:** scaling replicas, lowering concurrency, pausing queues; needs draining, in-flight handling, backlog and quota checks.
- **Hard or not fully reversible:** breaking schema migrations, DB writer failovers, financial transactions, data deletions, batches with external side effects.

Never classify an action as "rollbackable" just because the console has a **Revert** button. Verify **data effects, active jobs, dependencies, and current state**.

## 7. Designing the Rollback Plan **Before** Making Changes

A minimum backout plan covers:

1. **Baseline state:** versions, weights, flags, quotas, replicas, queue state, writer ownership—recorded traceably.
2. **Preconditions for returning:** old target still healthy, data/schema compatible, enough headroom, no duplicate side-effect risks.
3. **Executor and approvers:** IC, on-call, data or business owners as appropriate.
4. **Execution sequence:** block new requests, drain, revert config, start/reduce workers, monitor; stateful systems follow dedicated procedures.
5. **Risks of rollback itself:** traffic surges, cold caches, queue replays, DB connections, sessions, unknown transactions.
6. **Evidence rollback succeeded:** config and live behavior, end-to-end SLIs, downstream load, data, and all user cohorts.
7. **Alternative if non-reversible:** keep protective mode, intentionally reject writes, roll forward, or switch to another recovery runbook.

### Decision Flow

```mermaid
flowchart TD
    A["Mitigation action took effect"] --> B["Measure user SLIs, error source, downstream, and data"]
    B --> C{"Success criteria and guardrails met?"}
    C -->|Yes| D["Maintain, observe full window, communicate"]
    C -->|Not yet / No| E{"Emergency harm signal present?"}
    E -->|Yes| F["Block harm source, escalate, preserve evidence"]
    E -->|No| G["Halt expansion, check hypothesis"]
    F --> H{"Is returning to prior state safe?"}
    G --> H
    H -->|Yes| I["Revert per runbook and re-measure"]
    H -->|No / Unclear| J["Keep protective mode, isolate deeper, or roll forward"]
    I --> K["Reconcile data, confirm outcome"]
    J --> K
    D --> L["Fix root cause and recover under control"]
    K --> L
```

### A Key Principle

**Never roll back blindly while system state is mutating.** For example, once failover promotes region B to writer, flipping DNS back to region A does not make A the valid writer and risks split-brain or stale reads. Use a specialized database runbook with fencing, replication, write authority, and reconciliation.

## 8. Criteria by Mitigation Measure Type

| Measure | Success Evidence | Key Stop Conditions | Backout / Exit Path |
|---|---|---|---|
| **Feature flag OFF** | Calls on failing branch drop, core flow recovers, mandatory checks accurate | Backend/jobs still call dependency, pricing/auth or checkout broken | Do not auto-flip ON; re-enable carefully only when source safe, or move isolation point |
| **Shift traffic off revision** | Real traffic leaves buggy revision, target healthy, SLIs recover | Target lacks capacity, sessions break, other cohorts degrade | Shift weights once old path safe; drain in-flight and check compatibility |
| **Region failover** | User flows work, sole writer, data within RPO | Insufficient replication, fencing fails, target region overloads | Never flip routes arbitrarily; follow data failback runbook or pause writes |
| **Rate limit / load shedding** | Congestion drops, more core transactions finish, right group rejected | Valid customers blocked en masse, retry storm, worse outcome | Relax/reallocate quotas by capacity while preserving downstream guard |
| **Pause consumers / background jobs** | DB/IO drops, checkout recovers, queue intact | Backlog nears retention/deadline, lost/duplicate work, mandatory jobs blocked | Resume in steps, reconcile in-flight/leases; never purge queue for pretty charts |
| **Tune timeouts / retries** | Attempts drop, waits reasonable, downstream recovers, data accurate | Rising false timeouts, wrong breaker trips, duplicate transactions | Return to verified safe policy, adjust incrementally |
| **Scale replicas / workers** | Ready/serving actually rise, valid completions climb, downstream retains headroom | DB connections, quotas, hot shards, backlog, or errors worsen | Halt growth, throttle concurrency/drain before scaling down if needed |

This table shows examples; each service needs specific thresholds, windows, and owners tailored to its SLOs, topology, and business commitments.

## 9. Integrating Success and Stop Criteria with Incident Command

### Step 1 — IC States Mitigation Goal, Not a Preset Command

Goals should express **outcomes**: "Restore valid payment completion rate to acceptable levels; generate zero duplicate transactions; keep database below danger threshold." "Scale 10 more pods" is one candidate tactic, not the definition of success.

### Step 2 — Technical Lead Drafts Hypothesis and Change Contract

Specify:

- **Symptom:** which signals show failure spreading?
- **Hypothesis:** which error path gets cut or which capacity increases?
- **Scope:** service, region, tenant, workload, revision, and active window.
- **Expected success:** which technical and business metrics change, over what window?
- **Safety guardrails:** which invariants must not break?
- **Stop conditions:** when do we halt, and who decides?
- **Rollback / switch plan:** what if the hypothesis fails or data faces risk?

When time permits, sketch "if A holds, continue; if B appears, stop; if C appears, page data owner"; do not wait for complete root cause before starting safe mitigation.

### Step 3 — Assign Roles

- **Incident Commander:** locks priorities, stop rules, scope, review points, and continue/switch decisions.
- **Technical lead / on-call:** owns the change, verifies effective config, monitors SLIs, guardrails, and backout path.
- **Communications lead:** announces service state changes, impacted groups, and next update time.
- **Business/data/security owners:** assess payments, access rights, writers, retention, or hard-to-reverse operations.
- **Scribe (if present):** records timestamps, hypotheses, evidence, before–after commands/configs, and decisions.

Avoid ceremony for minor incidents, yet **always clarify who decides and who executes**. In major incidents, prevent multiple responders from editing flags, routing, quotas, and databases without coordination.

### Step 4 — Pick Re-evaluation Checkpoints

The IC defines:

- **Propagation checkpoint:** when config actually reached instances/clients.
- **Effect checkpoint:** whether technical metrics moved per hypothesis.
- **Business checkpoint:** enough requests/transactions and time to judge outcomes.
- **Workaround review checkpoint:** degraded state, backlog/TTL, quotas, owner, and shift handoff.

If **data corruption or severe destination overload** appears, stop immediately—do not wait for the scheduled checkpoint.

### Step 5 — Log Hold, Stop, or Switch Decisions

A decision log entry can stay brief yet traceable:

> "14:12: IC approved backend recommendations OFF, scope production product API. Expected recommender calls to drop and checkout p95 to recover; guardrail is accurate pricing and order state. 14:16: call branch dropped, DB pool still high from other retries. 14:20: checkout unimproved; halted further flag edits, technical lead shifted to investigating retries. Kept flag OFF because re-enabling restores non-essential load. User update: recommendations remain paused."

This is a logging example, not proof that the choice fits every system. Its value is **linking hypothesis → evidence → next decision**.

## 10. End-to-End Example: Disabling an Auxiliary Feature to Protect Checkout

**Hypothetical context:** An e-commerce service treats Recommendation API as optional. Recommendations time out, causing Product API to hold connections and hurt checkout. The recommendation-free backend branch is tested and toggleable via feature flag. All figures below solely **practice writing criteria**, not production standards.

### Change Contract Before Execution

| Element | Populated Example |
|---|---|
| **Change** | Set `recommendations_enabled=false` on backend in production scope |
| **Hypothesis** | Dropping optional calls relieves in-flight pressure and DB connections |
| **Technical success** | New calls to Recommendation drop sharply post-propagation; zero unexpected internal calls |
| **User success** | Valid checkout completion recovers to team target; p95 latency improves measurably on original requests |
| **Safety** | Pricing, inventory, billing, access rights, and payment state remain contract-compliant |
| **Containment** | Database and healthy regions/tenants show zero rising errors; no runaway backlog |
| **Stop** | Checkout worsens after sufficient samples; data errors arise; or OFF fails to stop calls |
| **Rollback** | Save old flag value, yet **re-enable only** when Recommendation recovers and canary passes; if measure fails, switch isolation instead of flipping back blindly |
| **Owners** | IC decides; Product on-call executes; Checkout/Data on-call verifies; Comms updates |

### Observation Sequence

| Time | Illustrative Evidence | Conclusion / Action |
|---|---|---|
| 10:00 | Checkout success drops, Product p95 climbs, DB connections near ceiling | Open incident, confirm user impact |
| 10:04 | Traces show Product waiting on Recommendation; both share resources | Refine hypothesis, choose OFF option |
| 10:07 | IC approves flag OFF, saves prior config | Begin operation |
| 10:09 | Console shows OFF, yet Recommendation requests persist from a worker group | **Cannot conclude full effectiveness yet** |
| 10:12 | Verified client/backend rollout; Recommendation calls near zero except known in-flight | Technical condition met within scope |
| 10:16 | DB connections fall, valid checkout completions improve, zero data anomalies | Initial mitigation evidence |
| 10:25 | Representative window holds, other regions stable; recommendations stay off | Can report core service recovered **with secondary feature degraded** |
| Afterward | Fix Recommendation timeouts/retries, test partial re-enable | Continue full restoration and permanent remediation |

### What If Checkout Still Fails After OFF?

Do not keep toggling OFF or claim success solely because Recommendation requests fell. Check **retries at other layers, connections held by old requests, lock waits, or another dependency**. Keep the flag OFF if it safely cut secondary load while applying another measure. **Halting the first option's expansion differs from reversing the entire change.**

## 11. Partially Reversible Example: Scaling Workers to Clear Backlog

**Hypothetical context:** An invoicing system processes independent jobs via a durable queue. Backlog grows, worker CPU is near ceiling, storage API retains headroom. On-call considers scaling workers from 8 to 12.

**Success criteria** may include: completed invoices/minute rising, oldest message age falling, storage quota respected, zero duplicate invoices, and other transaction flows unslowed. **Stop conditions**: storage returns 429/503, new workers fail to lift throughput, DLQs spike, or ordering breaks if business requires ordering.

**Backout plan:** do not immediately kill the 4 new workers. First **stop claiming new jobs on the workers to retire**, let running jobs finish/checkpoint per queue semantics with clean ACKs/leases/idempotency, then lower concurrency/replicas. Scaling down abruptly can cause duplicate processing and lost state. If workers share a quota-limited API, lowering concurrency before scaling down can also be safer.

### When Shrinking Backlog Is Insufficient Proof

Queues can shrink because messages were **deleted, expired TTL, or moved to DLQ**, not because invoices succeeded. Reconcile received jobs, completed jobs, rejected jobs, and output states. For side-effecting tasks, a successful external call whose ACK failed can still re-run; verify deduplication.

## 12. Example With No Simple Rollback: Database and Region Failover

**Hypothetical context:** Region A is primary writer; region B receives async replication. Region A loses contact with orchestration; users cannot place orders. On-call considers failing over traffic and writer to B.

Criteria **more important than latency**:

- Evidence that **writer fencing/quorum** ensures only one site can write.
- Assessment of replication lag, RPO/RTO, ACKed-but-unreplicated transactions, and new write authority.
- Target B can serve, with valid data/schema/configs and sufficient capacity.
- Plan for unknown-state requests and post-failover reconciliation.
- Data owner approves stateful step; IC coordinates when to open traffic.

**Stop conditions before promoting:** cannot prove writer A is fenced, replication is unacceptable, B lacks mandatory data or capacity, or no reconciliation plan exists. In that case, temporarily reject writes with clear notices, serve verified reads if suitable, and continue the DR runbook.

**Rollback / Backout:** Once B accepts writes, flipping DNS back to A is **not** a safe rollback. Base failback decisions on data sync, writer ownership, fencing, transaction state, and capacity checks. Often the safest choice is keeping B primary until a dedicated failback procedure completes.

This is why **reversibility must be assessed before acting**, rather than assuming an "undo" button exists.

## 13. Hard Example: Fixing Corrupted Data After Irreversible Changes

A batch job wrote bad data across many records, and part of it called an external payment system. Someone proposes rolling back the deployment and restoring a snapshot immediately.

Code rollback **stops the bug from continuing**, yet does not erase already-executed transactions. Restoring a full snapshot can wipe valid records added after the snapshot. External side effects can only be **compensated** (e.g., business refunds), which requires audit, approval, and reconciliation.

In this case:

1. **Block the bad write source** and preserve logs, transaction IDs, timestamps, and reconciliation evidence.
2. **Scope corrupted records** via business keys and change history.
3. **Classify operations** into reversible, non-reversible, and requiring compensation.
4. **Pick a data-repair plan** with business/data owners, test on a sample subset, and monitor before expanding.
5. **Verify** repaired records and third-party states; never rely on "script exited 0" as sole proof.

General rule: **never treat "restore" as a default rollback for live write databases**. When data recovery is needed, follow specialized procedures protecting valid writes and business obligations.

## 14. Building a Concise "Mitigation Contract"

During an active incident, you do not need a long document. A brief aligned message in the incident channel prevents vague decisions:

> **Action:** lower report worker concurrency from current level to tested quota in production region A.
>
> **Hypothesis:** reports contend with checkout for DB connections; cutting report queries should raise completed checkouts.
>
> **Success:** report QPS drops, DB connections/lock waits return to safe levels, valid checkout completion rises, report queue age stays bounded.
>
> **Stop:** checkout fails to improve over a representative window, report queue nears deadline/retention, or lost/duplicate data appears.
>
> **Backout / next:** if reports must increase again, step up gradually within DB headroom; if still unsafe, keep quota low and prioritize backlog with a clear owner and review checkpoint.

Records must capture **before–after values and real timestamps** at execution. Changes missing initial state are hard to trace and even harder to reverse accurately.

## 15. Sample YAML Runbook for Criteria, Stop Conditions, and Rollback

This template is for **decision logging**, not executable config, and does not replace system-specific procedures. String placeholders indicate where verified service numbers belong:

```yaml
incident_id: "INC-EXAMPLE-911"
service: "checkout-platform"
phase: "impact_mitigation"
chapter: "Impact Mitigation"
incident_commander: "On-duty IC"
technical_owner: "On-call backend"
communications_owner: "Communications lead"
data_owner: "Data owner when stateful actions apply"
decision:
  hypothesis: "Synchronous Recommendation path raises checkout wait time"
  desired_change: "Disable backend recommendation call via feature flag"
  scope: "Production, verified product/checkout endpoints"
  previous_state: "Record flag value, revision, rollout, timestamp"
  proposed_state: "recommendations_enabled=false"
  reversibility: "Config is reversible; must verify safety when re-enabling"
evidence_before:
  - "Checkout SLO/SLI, p95/p99, completion rate on original requests"
  - "Actual requests to Recommendation, attempts, and in-flight"
  - "DB pool, queue age, and errors by region/tenant"
  - "Duplicate/missing transactions and unknown states"
success_criteria:
  configuration:
    - "New flag revision takes effect on target clients/backends"
  behavior:
    - "New calls to Recommendation drop per expected scope"
    - "Connections/in-flight at bottleneck drop"
  business:
    - "Valid checkout completions meet service-owner confirmed threshold"
    - "User latency/error rate recover over sufficient sample window"
  safety:
    - "Do not skip price, inventory, permission, or payment checks"
    - "Zero duplicate/missing transactions caused by this measure"
    - "Healthy regions/tenants stay error-free"
evaluation:
  propagation_check: "Checkpoint confirming flag actually applies"
  minimum_window: "Window matching load and actual failure cycles"
  sample_requirement: "Representative request count per scope"
  review_at: "Checkpoint set by IC"
stop_conditions:
  - "Checkout success rate fails to improve after enough samples"
  - "Bottleneck fails to ease despite change taking effect"
  - "Pricing, permission, data, or transaction errors appear"
  - "Errors spread to other tenants/regions or downstreams"
  - "Loss of observability into safety conditions"
immediate_protection:
  - "If writes corrupt or data is unsafe, block harm source"
  - "Escalate to data/business owner per runbook"
reversal:
  owner: "On-call designated by IC"
  preconditions:
    - "Old state remains safe and dependency has capacity"
    - "Data/transaction sessions remain compatible"
    - "Verification plan ready for re-enabling"
  actions:
    - "Keep flag OFF if re-enabling would reproduce the failure"
    - "If safe, re-enable via canary and monitor"
    - "Never flip stateful config without dedicated runbook"
  validate:
    - "Config/behavior actually returns to intended scope"
    - "User flows, downstream, and data stay safe"
alternative_if_not_reversible:
  - "Keep protective mode and pick another isolation measure"
  - "Roll forward with a tested fix"
  - "Execute reconciliation or compensation per business owner"
remaining_risk:
  - "Recommendations remain unavailable while flag is OFF"
  - "Old requests or backlog require monitoring"
handoff:
  - "Current state, owner, review checkpoint, removal conditions"
  - "Pending transactions, queued jobs, and data consequences"
follow_up:
  - "Investigate root cause and test OFF/ON paths"
  - "Improve SLIs, guardrails, runbook, and drills"
  - "Blameless postmortem"
```

Real operational runbooks must link to dashboards, execution tools, approval rights, rollout/rollback guides, and alert mechanisms. Never put secrets, tokens, PII, or customer keys in public logs.

## 16. When Metrics and Evidence Conflict

Common incident situations:

| Signal | Hasty Conclusion to Avoid | How to Verify |
|---|---|---|
| CPU drops after pausing workers | "Mitigation succeeded" | Did checkout recover? Are DB locks gone? What about backlog & deadlines? |
| 5xx drops after enabling breaker | "Dependency is healthy again" | How many calls were blocked before sending? What is user success rate? |
| Queue shrinks after scaling consumers | "All work processed" | Were messages deleted, TTL-expired, DLQ'd, or double-processed? |
| Route weight set to 0 | "No users hitting errors anymore" | Are sticky sessions, WebSockets, direct traffic, or background workers left? |
| Ready pods increased | "Serving capacity rose proportionally" | Are they serving real traffic? Are DB connections and vendor quotas near ceiling? |
| Latency p95 dropped | "Users are faster" | Are timed-out/rejected requests still in the denominator? |
| Error budget still has margin | "Can keep changing without limits" | Is data accurate, is blast radius spreading, are risks hard to reverse? |

**Never collapse everything into one "health score."** Data safety and access-control criteria are typically *hard guardrails*: never trade them off against nice latency or CPU scores. If a vital guardrail lacks visibility, mark it unverified and pick steps matching the risk.

### Before–After Comparisons Can Be Noisy

Daytime traffic differs from nighttime traffic, requests vary in cost, and users abandoning the site can coincide with a flag flip. Therefore:

- Tag every step with exact **timestamps**, pulling identical request classes and user segments.
- Watch both **original request volume** and completion throughput, not just error percentages.
- Log concurrent changes: rollouts, autoscalers, traffic shifts, vendor changes.
- When needed, compare against an unchanged cohort to spot system-wide trends.
- State confidence accurately: "post-change improvement aligns with hypothesis" differs from "proved one sole root cause."

## 17. Managing Rollback in Automated Systems

Systems with HPAs, autoscaling, service meshes, auto-healing, canary controllers, or feature flag sync can **modify configuration automatically** while on-call operates.

Examples:

- On-call lowers replicas, yet HPA scales back up on high CPU.
- Responders drop a buggy revision's weight, yet a rollout controller keeps ramping weights on schedule.
- A breaker opens on one instance while other instances keep calling.
- DNS updates while some clients keep cached IPs or old connections.

Backout plans must check **who owns desired state** and precedence among controllers. If an automation must be paused, record owner, removal criteria, and scope. Never let two controllers fight while treating "saved config" as proof of success.

**Automated rollback** should trigger only on reliable signals and tested reversible actions. For data migrations, writer shifts, payouts, or deletions, naive auto-rollback can cause worse harm than the original action.

## 18. Communicating: State Exactly What Is Verified

Response messages must not stop at "rolled back" or "shed load." Stakeholders need **current serving state, remaining impact, and next verification steps**.

Sample update right after execution:

> "On-call shifted new requests away from the suspected failing revision. Routing changes are applied; we are verifying live traffic distribution, checkout health, and open connections. Service recovery is not yet confirmed. Next update at the checkpoint agreed by the Incident Commander."

Sample update once impact is mitigated:

> "Valid order rate and latency improved during the observation window. Product recommendations remain temporarily disabled; the team continues checking pending transactions and database stability. Core flow recovery is evidenced, though full feature recovery is not yet complete."

Sample update when forced to stop/switch:

> "The recent change did not deliver expected improvements and added downstream pressure. We halted further rollout and are holding a safe protective config while evaluating alternatives. We will update once new scope evidence arrives."

Never publish unfounded ETAs. When payment state risks being indeterminate, guide users to check status via trusted channels instead of clicking repeatedly.

## 19. Practice Exercises

### Exercise A — Turning Vague Claims into Measurable Criteria

An on-call engineer proposes: "Scale from 10 to 20 pods; if CPU looks nicer, it's a success."

**Task:** Write at least three criteria, one stop condition, and one backout method.

*Hint:* Specify pod Ready/Serving state, user journey completion rate, and latency; verify connection pools, downstream quotas, and data. Stop if downstream worsens or completed transactions fail to rise; scale down after safe draining if needed, never killing active jobs just to return pod count to 10.

### Exercise B — Error Rate Drops by Excluding Requests from Sample

Before rate limit: 10,000 original requests, 8,500 completed transactions. After rate limit: 10,000 original requests, 2,500 got 429, 7,200 of 7,500 admitted requests completed.

**Questions:** Did success rate among admitted requests rise or fall? Did completion over original demand rise or fall? Is this enough to declare recovery?

*Hint:* Before was \(8{,}500/10{,}000=85\%\). After, admitted rate is \(7{,}200/7{,}500=96\%\), yet over original demand it is \(7{,}200/10{,}000=72\%\). You cannot report improved overall user experience based only on admitted requests; evaluate priority classes, rate-limit effect, and real SLOs.

### Exercise C — Consumer Pause and TTL

Pausing consumers stabilized the DB, yet the queue holds 200,000 backlogged jobs and the oldest message nears retention expiration. Producers still emit 300 jobs/s; safe processing rate on resume is 400 jobs/s.

**Questions:** Which stop condition triggers? How do you recover?

*Hint:* Backlog drains slowly at 100 net jobs/s, theoretically ~2,000 seconds just to clear backlog before counting errors. If TTL cannot hold, escalate and apply verified source throttling/prioritization/capacity changes. Never delete the queue; track age, business deadlines, ACKs, and idempotency.

### Exercise D — Flag OFF Fails to Lower Timeouts

Recommendation flag shows OFF in the dashboard; checkout p95 does not improve and logs show a background service still calling Recommendation.

**Questions:** Which layer failed? Should we flip the flag back ON immediately?

*Hint:* Config recorded, yet behavior is incomplete because another call path stayed active. Halt declaring success, inspect flag scope and workers, keep OFF if it relieves other load; re-enable only when safe. Verify with live request counts and checkout outcomes.

### Exercise E — Flipping DNS Back After Writer Failover

Region B became writer and accepted new transactions. Region A comes back online, and the team wants to flip DNS back to A to save costs.

**Questions:** Why is this not a simple rollback? What are safe conditions?

*Hint:* Data in A and B may diverge; writer ownership must be unambiguous. Require fencing, replication/reconciliation, failback procedures, capacity checks, RPO review, and in-flight impact handling. Never simply flip DNS or enable dual writes.

### Exercise F — Incident Closure Criteria and Residual Consequences

Checkout recovered after throttling report jobs, yet 50,000 jobs remain unrun and some payment transactions lack reconciliation.

**Questions:** Can we report core service recovered? Can we report fully restored?

*Hint:* You can report core flow recovered if metrics and data safety hold in the verified scope, **while stating limits explicitly**. Never declare full restoration while backlog and indeterminate transactions lack an execution plan/confirmation. Keep an owner, processing deadline, and next update checkpoint.

## 20. Pre–During–Post Change Decision Checklist

**Before acting**

- [ ] Determine severity, affected cohorts, and data risks.
- [ ] Write hypothesis: which error path gets cut or which capacity is added?
- [ ] Lock **business SLIs**, technical metrics, guardrails, and scope by region/tenant/endpoint.
- [ ] Define baseline, acceptable thresholds, observation window, and minimum sample size.
- [ ] Record **stop conditions**, escalation triggers, and immediate-block risk thresholds.
- [ ] Record prior config state, backout commands/procedures, and data reversibility.
- [ ] Assign IC, operator, verifier, and communication update checkpoints.

**During action**

- [ ] Record timestamp, actor, before–after configs, scope, and concurrent changes.
- [ ] Verify config **actually took effect**, not just console success.
- [ ] Measure user journeys, original demand, retries, downstream load, and data impact.
- [ ] Compare against guardrails; if harmful signals appear, **halt or block dangerous sources immediately**.
- [ ] If goals are missed, revisit the hypothesis; never roll back blindly when old state is unsafe.

**After mitigating**

- [ ] Explicitly record mitigated / core recovered / fully restored per internal definitions.
- [ ] Observe across a representative window, including residual connections, queue age, and periodic load.
- [ ] Reconcile pending transactions, missing/duplicate jobs, data, and still-affected customer segments.
- [ ] Maintain owner and timebox for every workaround; reopen/failback in stages with stop gates.
- [ ] Update runbooks, dashboards, alerts, blameless postmortem, and drill scenarios.

## Takeaways

**Every mitigation measure is a risky operational experiment.** Before executing, define **success by user outcomes and correctness**, **stop criteria by guardrails and unmet signals**, and **rollback by a verified safe state**. Never equate a zero exit code with service recovery, or an Undo button with data reversibility.

In Incident Command, documenting hypotheses, metrics, thresholds, owners, and checkpoints lets teams react fast while keeping consequences bounded. Afterward, those records and evidence feed directly into blameless postmortems, runbook improvements, backout testing, and future response drills.
