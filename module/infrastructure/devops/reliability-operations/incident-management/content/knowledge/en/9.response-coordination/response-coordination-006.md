# Managing the Action Queue and Avoiding Concurrent Edits on the Same Resource

## Learning Objectives

After this lesson, learners will be able to:

1. Establish a shared **action queue** for an incident, distinguishing proposed, awaiting-precondition, executing, verifying, and completed items.
2. Order work by **impact reduction, safety, dependencies, and execution readiness**, rather than letting whoever receives an alert first make edits first.
3. Detect **operational conflicts** when multiple responders plan to alter the same resource or dependent resources, including changes across different tools and channels.
4. Apply **a single change coordinator, one confirmed execution owner, entry/exit conditions, and concurrency controls** suited to the runbook and infrastructure.
5. Recover coordination safely when an owner disconnects, a lock/lease expires, an action stops midway, automation retries, or an urgent intervention must cut into the queue.
6. Write queue records, change-ownership notices, GO/NO-GO decisions, result logs, and handoffs that the Incident Commander (IC) can verify.

This lesson belongs to the **Response Coordination** chapter of **DEVOPS_INCIDENT_MANAGEMENT**. Service incident management spans detection, impact classification, Incident Command, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvements, and drills. During coordination, an action queue lets teams move quickly while keeping **an explainable, traceable sequence of production changes**.

> **Core Principle:** Multiple responders can **observe and analyze in parallel**, but potentially conflicting changes on the same resource require **one agreed execution order and one accountable executor at any point in time**. The queue is a coordination tool; technical locks/concurrency controls are what actually prevent collisions when multiple systems write concurrently.

## 1. The Problem: Individually Reasonable Actions Become Wrong When Run Together

Suppose the Payments API fails after a deployment. Within the same three minutes:

- Engineer A starts rolling back the release.
- Engineer B scales replicas and tweaks connection-pool settings to relieve saturation.
- Engineer C re-runs the deployment pipeline for a new build thinking the old one is broken.
- An automation job retries a timed-out routing change.

Even if each action makes sense in isolation, the resulting state becomes unpredictable: the pipeline overwrites the rollback; scaling triggers a fresh rollout; retries repeat the intervention; before/after metrics no longer isolate any single action's effect. Responders may assume "errors didn't drop" because the rollback failed, when another concurrent change overrode it.

**Response race conditions** happen when outcomes depend on uncontrolled ordering of concurrent operations. Common patterns:

| Conflict Type | Example | Possible Consequence |
| --- | --- | --- |
| **Overwriting the same config** | Two people edit traffic weights on the same route | Final state no longer matches the option approved by the IC. |
| **Opposing operations** | One person rolls back while another rolls forward the same deployment | State oscillates continuously, making verification impossible. |
| **Colliding dependent resources** | Restarting the DB while another team fails over traffic | Errors spread or measurements become invalid. |
| **Unsafe retries** | A timed-out command prompts the operator to re-run when the first already completed server-side | May cause duplicate side effects, especially on non-idempotent operations. |
| **Tests distorting measurements** | Running a load test while Ops measures load-shedding effectiveness | Hard to separate natural trend from intervention impact. |
| **Old owner still writing** | Owner drops offline, successor takes over, then old owner reconnects and runs stale action | Two plans collide despite a chat handoff. |

The solution has two layers: **organizational coordination** (queue, owners, decision authority, primary channel, logs) and **technical safeguards** (version checks, locks/leases or change-management platforms, idempotency, permission boundaries, measurements). Both must work together: a chat message saying "don't touch it" cannot technically block writes, while a technical lock alone does not explain to the IC why one change outranks another.

## 2. What Is an Action Queue?

An **action queue** is a centrally managed list of proposed or approved response actions, along with their state, priority, owner, preconditions, blast radius, and report-back checkpoint. It lets the IC and Operations Lead (Ops) answer:

- Which task **needs to run next to reduce impact or risk**?
- Which items have an **owner who actually ACKed**?
- Which work can run **safely in parallel**, and which must **wait**?
- Which operations are currently altering production or holding change control over that resource?
- Who is blocked waiting on a decision/approval or evidence from another item?
- When will fresh outcomes arrive to update the SITREP and communications?

The queue may live in an incident-management tool, task board, linked tickets, or a concise pinned table in the primary channel. Pick **one canonical source of status**, tied to the shared incident ID, avoiding multiple boards with conflicting priorities and owners.

### 2.1. Do Not Lump Different Work Types Together in One Queue Style

| Work Category | Usually Parallelizable? | How to Manage |
| --- | --- | --- |
| Observing metrics, reading safe traces/logs | Yes, if it avoids overloading systems and respects data permissions | Record owner, question, and report time; avoid duplicate investigations. |
| Tests that could affect production | Depends on risk, load, and scope | Review conflicts and obtain approval before running. |
| Config changes, rollouts, rollbacks, failovers | Can collide directly or indirectly | Place in a **coordinated change queue** with target resources and GO/NO-GO criteria. |
| Replays, backfills, transaction edits, schema changes | Often high-risk with lasting side effects | Require approval authority, reconciliation, guardrails, and deduplication safeguards. |
| Drafting messages, consolidating CS reports, status updates | Usually parallel with technical work | Clear owner/content approval; never publish speculation. |
| Post-action verification | Parallel across measurement sources, yet depends on completed execution | Record measurement window, criteria, and verifier. |

Not every task needs an **exclusive lock**. Read-only investigation can run alongside a change action as long as queries do not add load or rely on inconsistent transient states. A rule of "only one person does anything" slows recovery; the goal is to **serialize genuinely conflicting parts** while keeping independent parts parallel.

## 3. Every Action Needs a Decision-Ready Record

Minimum action record template:

| Field | Role | Example |
| --- | --- | --- |
| `incident_id` | Unified incident ID | `INC-20260416-0042` |
| `action_id` | Stable action ID, unchanged across owner/state updates | `MIT-07` |
| `objective` | Desired outcome for service/users | Reduce checkout 5xx without creating duplicate writes |
| `action` | Specific intervention or check | Shift 10% of traffic from pool A to pool B |
| `target_resources` | Affected resources and relevant dependencies | `gateway/payments-route`, `pool-b` |
| `scope` | Region, cluster, version, environment | APAC production |
| `risk_class` / `guardrails` | Blast radius, data risk, limits, and stop conditions | Do not exceed capacity; do not replay transactions |
| `owner` / `acknowledged_at` | One confirmed execution lead | `@ops-a`, ACK 09:22 ICT |
| `decision` / `approved_by` | Decision and runbook-authorized approver | D-04, operations approver |
| `dependencies` | Preconditions/blocking tasks | Verify target capacity and data risk |
| `state` | Proposed, waiting, executing, verifying, or done | `READY` |
| `report_by` | Status report checkpoint, even if unfinished | 09:30 ICT |
| `verify` | Measurement sources, success criteria, observation window | 5xx, synthetic checkout, DB pool, transaction integrity |
| `rollback_plan` | Triggers and steps to halt/revert safely | Halt shift, restore previous route values |
| `execution_record` | Link to command/change/job and results | Change log URL, timeline |

Depending on tooling, several fields may be linked rather than copied. Yet **target_resources** is frequently omitted, causing teams to miss two edits targeting the same place.

### 3.1. Resource Scope Must Be Realistic

"The same place" does not mean only **the same file**. It can mean:

- The same Kubernetes Deployment, StatefulSet, ConfigMap, Secret, or ingress config.
- The same feature flag, routing group, autoscaling policy, or load balancer.
- The same database table/column, migration, transaction stream, or job queue.
- The same shared downstream dependency with finite capacity; changing service A can overload service B.
- The same GitOps/IaC pipeline where a controller continuously reconciles declared state.

Conversely, two edits on different resources **can still conflict** if they share a capacity limit, quota, or database lock, or invalidate each other's measurements. Look at **direct resources plus dependencies and blast radius**, not merely exact resource-name string matches.

## 4. States and Rules for Moving Work into Execution

A clear lifecycle for the change queue:

| State | Meaning | Transition Condition |
| --- | --- | --- |
| `PROPOSED` | Option suggested, not yet prioritized or fully assessed | IC/Ops confirms objective and necessity. |
| `NEEDS_INFO` | Missing facts, scope, owner, or risk assessment | Investigation/proposal details added. |
| `PENDING_ACK` | Owner paged, not yet accepted | Owner ACKs or task is reassigned. |
| `BLOCKED` | Waiting on dependency, approval, or busy resource | Blocking condition cleared and decision logged. |
| `READY` | Owner ACKed, approved, and entry conditions met; resource not yet held | Final conflict check passed, cleared to start. |
| `EXECUTING` | Actively applying change per approved plan | Monitor job status, stop conditions, and owner. |
| `VERIFYING` | Edits stopped; checking outcomes and side effects | Sufficient evidence to conclude or pivot. |
| `DONE` | **Action** output meets criteria; evidence saved | Update SITREP; close or unblock dependent work. |
| `CANCELLED` / `SUPERSEDED` | Dropped or replaced by another option | Log rationale, owner confirms stop, handle any in-flight steps. |

These state names are **reference examples** and do not have to match your incident-management tool verbatim. Some tools add `AWAITING_APPROVAL`, `PAUSED`, `ROLLING_BACK`, or `FAILED`; define them clearly in the runbook.

**READY does not mean EXECUTING.** An item at the head of the queue does not automatically gain permission to touch production if another change is still finishing or safety conditions remain unmet. And **an action reaching DONE does not automatically mean the incident is RECOVERED**.

### 4.1. Sample Action Table in the Primary Channel

| Priority | Action | Resource | Owner | Entry Preconditions | State |
| --- | --- | --- | --- | --- | --- |
| P0 | `MIT-07` isolate failing route | `gateway/payments-route` | @ops-a, ACK | D-04 approved, pool B capacity sufficient | EXECUTING |
| P0 | `INV-05` check idempotency | Transaction data, read-only | @db-b, ACK | Authorized query permissions | IN_PROGRESS |
| P1 | `MIT-08` roll back Gateway build | `gateway/deployment`, related routes | @release-c, ACK | Wait for MIT-07 completion and measurement | BLOCKED |
| P1 | `VER-03` end-to-end checkout check | Synthetics + transactions | @ops-d, ACK | Wait for MIT-07 execution completion | BLOCKED |
| P1 | `COM-02` update CS | Verified SITREP | @comms-e, ACK | Content approved per workflow | IN_PROGRESS |

Parallelizable tasks still carry individual owners and report-back checkpoints. **MIT-08 waits on MIT-07** because both alter user traffic paths or confound impact attribution; the table shows why rather than blindly sorting by creation timestamp.

## 5. Prioritizing the Queue by Impact and Risk

Do not process the queue as simple **FIFO**. A log-reading task created earlier does not outrank preventing newly discovered duplicate transactions.

A compact evaluation guide:

| Factor | IC/Ops Question |
| --- | --- |
| **User impact reduction** | How much does this restore critical functionality or halt spreading degradation? |
| **Safety and integrity** | Must data integrity, secrets, financial correctness, or physical safety take precedence? |
| **Confidence** | Is the option backed by evidence, tested runbooks, and viable measurements? |
| **Reversibility** | If impact worsens, can we stop or revert safely? |
| **Dependencies** | Does this unblock other critical work? Is it waiting on approvals or resources? |
| **Opportunity cost** | How many specialists/minutes does it tie up; does it delay higher-value work? |
| **Blast radius** | If wrong, how many services, users, or transactions get hit? |

Teams may use P0/P1/P2 **for tasks within one incident**, without confusing them with SEV-1/SEV-2 incident severities. Never turn a homemade scoring formula into rigid law: **the IC must explain priorities using evidence and real constraints**.

### 5.1. Prioritization Example with Transaction Risk

Suppose Ops has three proposals:

- **A — Replay 100,000 queued callbacks:** might shrink backlog yet idempotency is unverified.
- **B — Pause rollout into failing cluster:** curbs spread, has a runbook, and is reversible.
- **C — Reconcile 100 sample timed-out transactions:** assesses A's risk using read-only access.

A sound ordering runs **B and C in parallel**, keeping **A BLOCKED** until data checks, approvals, and guardrails pass. Never prioritize A automatically just because its backlog number looks largest. When C reveals potential duplicate writes, the IC updates risk levels and re-evaluates replay.

### 5.2. Blocked Tasks Still Need Owners and Report-Back Times

A `BLOCKED` task must record:

- Exact blocker: permissions, capacity, owner, approval, data, or task conflict.
- Who can clear the blocker and when they will report back.
- What preparatory slice can run safely while waiting.
- What condition moves the task to `READY` or cancels it.

Never "park it" until the IC remembers to ask. The owner still reports at `report_by`, even if only: "waiting because MIT-07 holds Gateway change control; preparing rollback plan meanwhile."

## 6. Preventing Multiple People from Editing the Same Resource Concurrently

Recognize two layers of control:

**Organizational coordination.** IC/Ops designates one **change coordinator** (managing change sequence) and one **executor** (running commands). The team announces who holds edit control, which items wait, and exit criteria. Responders follow the agreed plan.

**Technical safeguards.** The platform enforces permissions, locks/leases, version checks, admission controls, or single-controller pipelines; stale or concurrent writes get rejected. This is the reliable layer preventing collisions when chat, humans, or connections fail.

### 6.1. Control Flow for a Potentially Conflicting Change

```mermaid
flowchart TD
    A["Task READY, owner ACKed, permissions and guardrails met"] --> B["Identify direct and dependent resources"]
    B --> C{"Active operation or conflicting scope?"}
    C -- "Yes" --> D["BLOCKED: sequence or re-scope"]
    D --> C
    C -- "No" --> E["Verify permissions, version, and request change control"]
    E --> F{"Accepted by system/change-management control?"}
    F -- "No" --> G["Halt; update status and notify IC"]
    F -- "Yes" --> H["EXECUTING: owned change with audit log"]
    H --> I["Measure outcomes and check stop conditions"]
    I --> J{"Meets criteria and safe?"}
    J -- "No" --> K["Stop/revert per runbook; notify IC"]
    J -- "Yes" --> L["VERIFYING → record result, close action"]
    K --> M["Confirm resource state stabilized"]
    L --> M
    M --> N["Release change control, unblock dependent tasks"]
```

Operationally, announcements must make clear **who is cleared to start** and **when an active change is considered finished**. Never say "I'm done" while tooling is still rolling out or controllers have not converged to the desired state.

### 6.2. Template for Requesting Resource Change Control

```text
[CHANGE REQUEST] INC-20260416-0042 | MIT-07 | 09:22 ICT
Executor: @ops-a (ACKed)
Change coordinator: @ops-lead
Target: production/APAC gateway/payments-route
Intent: Controlled partial traffic shift away from pool A.
Preconditions: pool B capacity verified; decision D-04 approved.
Conflict check: MIT-08 Gateway rollback is BLOCKED; nobody else editing route.
Guardrails: Stop if pool B overloads, checkout errors rise, or data risk emerges.
Validation: Compare 5xx/latency/synthetics across same region and valid window.
Rollback: Revert to pre-verified route config under approved authority.
Please record GO/NO-GO and control/lock ownership before execution.
```

Once cleared:

```text
[CHANGE ACTIVE] INC-20260416-0042 | MIT-07 | 09:23 ICT
Execution owner: @ops-a | Resource: gateway/payments-route APAC
State: EXECUTING; conflicting changes remain BLOCKED.
Change/job link: <internal link>
First evaluation: 09:28 ICT or immediately if guardrails trigger.
```

This message is a **coordination signal**, not a technical lock. Where tooling provides locks, queues, or change management, inspect tool state directly as the source of truth; typing "locked" in chat does not create enforcement.

## 7. Choosing the Right Concurrency Control Mechanism

No single lock fits every system. These mechanisms address different collision modes:

| Mechanism | When to Use | Critical Limitations |
| --- | --- | --- |
| **Single owner and manual queue** | Small teams, tools without locks, infrequent easy-to-coordinate edits | Relies on human discipline; cannot stop out-of-band humans or automation. |
| **Serialization via pipeline/change controller** | All edits to a resource flow through one managed execution path | Must ensure no backdoor path bypasses the pipeline. |
| **Optimistic concurrency / version checks** | APIs supporting `ETag/If-Match`, revisions, or `resourceVersion` | On version mismatch, the edit must fail and re-read; never blindly force-overwrite. |
| **Scoped mutex/lock** | Need strictly one writer per resource or conflicting set | Lock must be acquired atomically, monitor owner liveness, and handle disconnects. |
| **Time-bounded lease** | Lock holder may crash, requiring eventual expiry | Expiry does not guarantee the old process stopped; stale writers must still be blocked. |
| **Fencing token** | Distributed systems needing to reject stale writers after lease re-issuance | Every write at the target resource must verify monotonically increasing tokens; issuing tokens without server-side validation is useless. |
| **Idempotency key** | Retries risk applying the same side effect repeatedly | Prevents duplicate execution of the same intent; does not arbitrate two different intents. |
| **Concurrency / rate limits** | Failovers, replays, scaling, or load on capacity-limited dependencies | Does not replace ordering controls when changes require exclusivity. |

Example of **optimistic concurrency**: two responders read routing revision `42`. A updates it to revision `43`. When B submits a change conditioned on "write only if revision is still 42," the platform rejects the conflict; B must read revision `43` and reassess. Never strip version checks just to force a write through.

Example of **lease + fencing**: A holds lease 101 and disconnects; the lease expires and B receives lease 102. If A reconnects and sends a delayed command, a target service **that ignores fencing tokens** may apply the stale write. Thus leases work safely only when the architecture prevents expired writers from mutating protected state; exact mechanisms depend on your platform.

**Never improvise a "lock" using a line in a shared doc or a shell variable** when multiple machines, controllers, and automations can write. Locking must come from an atomic, reliable component—or route all edits through one serialized execution path.

### 7.1. GitOps and Self-Healing Controllers

In GitOps/IaC environments, direct cluster patches may be reverted by controllers reconciling declared state. One person editing manifests and another patching the live cluster can collide even if each touches a different surface.

Before acting, Ops must confirm:

1. **What is the authoritative config source:** Git, control plane, operator, or another tool?
2. Which controllers are reconciling or automations auto-retrying?
3. Does an emergency override have an approved procedure and expiry?
4. Post-recovery, how are temporary overrides reconciled back into declarative source?
5. How are out-of-band changes detected?

If pausing reconciliation is runbook-approved, log who decided, scope, restore point, and who owns re-enabling it. Never disable controllers arbitrarily without assessing blast radius and permissions.

## 8. Avoiding Overlapping Work via Dependencies and Conflict Zones

Queue items often need to wait on others to avoid resource collisions or confounded measurements. Represent relationships in a **dependency graph** rather than sorting purely by timestamp.

```mermaid
flowchart LR
    INV["INV-05: Check transaction risk"] --> REPLAY["MIT-10: Consider replay"]
    CAP["CAP-01: Verify pool B capacity"] --> ROUTE["MIT-07: Shift traffic"]
    ROUTE --> VERIFY["VER-03: Measure impact and backlog"]
    VERIFY --> ROLLBACK{"Gateway rollback needed?"}
    ROLLBACK --> MIT08["MIT-08: Roll back per decision"]
```

In this example:

- **CAP-01** is a precondition before shifting traffic.
- **MIT-07** and **MIT-08** do not modify the checkout path concurrently without an explicit ordering decision.
- **INV-05** blocks **MIT-10** because replay risks duplicate writes.
- **COMMS** can draft updates in parallel, while messaging "improving/recovered" depends on verification evidence.

Dependencies can be:

- **Hard dependency:** execution prohibited until approval, permission, or safety check passes.
- **Soft dependency:** prep work can start, though execution improves with extra data.
- **Resource conflict:** shared resource or dependency; only one change executes within the risk window.
- **Observation dependency:** requires a stable measurement window post-change before evaluating the next change.

Track **command runtime** separately from **system convergence/observation time**. A control-plane edit may finish in seconds while traffic, backlogs, and data effects take longer to observe. Depending on policy, avoid starting a conflicting change before the observation window completes.

## 9. Rules for Updating and Handing Off Change Control

Someone assigned a task may still lack execution authority. For conflicting actions, separate **task owner**, **change coordinator**, **executor**, and **approver**:

| Role | Accountability |
| --- | --- |
| **Task owner** | Ensures deliverable arrives, tracks report-back checkpoints and blockers, updates IC. |
| **Change coordinator** | Sees all edits across related resources, sequences work, prevents collisions, clears safe execution. |
| **Executor** | Runs the change within approved scope/permissions, logs job status and outcome. |
| **Approver** | Grants or denies approval under existing organizational authority, especially for high-risk actions. |
| **Verifier** | Checks live system/impact via appropriate measurements; can be separate from executor. |
| **Incident Commander** | Locks overall priorities, resolves cross-stream conflicts, directs coordination/escalation. |

In small incidents, one person may cover multiple roles per policy; **state dual-hats explicitly**, and never skip mandatory approvals.

### 9.1. Handoff Contract

Before an incoming executor takes control, clarify:

- Which resources are changing and the live state of any jobs/transactions.
- Whether asynchronous jobs are still running and how completion/halting is verified.
- Before/after config values, revisions, and current authoritative config source.
- Active stop conditions, fallback paths, and whether permissions/approvals remain valid.
- Who takes over next, whether they ACKed, and whether they have matching tools/permissions.
- Timeline entries recording when the outgoing owner's control ended and the incoming owner's began.

```text
[CHANGE HANDOFF PROPOSED] INC-20260416-0042 | MIT-07
Resource: gateway/payments-route APAC
Outgoing executor: @ops-a | Proposed incoming: @ops-b
Job state: Config change completed; currently VERIFYING.
Current revision: 43 (verified in control plane).
Guardrail: Do not alter route again before reading synthetics/backlog.
Evidence: <change link>, <dashboard>, <timeline>
Next report: 10:12 ICT.
@ops-b please ACK after verifying job, permissions, and live state.

[ACK CHANGE HANDOFF] @ops-b taking monitoring of MIT-07 from 10:00 ICT,
verified revision 43, confirmed no stale running jobs in control plane.

[CHANGE OWNER UPDATE] Transferred @ops-a → @ops-b effective 10:00 ICT.
```

Without an ACK, **do not consider handoff complete**. If the outgoing owner becomes unavailable, IC/Ops invokes backup procedures and verifies system state before granting execution control to the successor.

## 10. When Tooling or Responders Fail Mid-Execution

### 10.1. Operator Disconnects After Submitting a Command

A terminal timeout **does not prove the command failed**. Procedure:

1. Hold the task in an uncertain execution state; do not reflexively re-run.
2. Check server-side status via job ID, audit log, revision, or live metrics.
3. Assess whether the operation is idempotent or risks duplicate side effects; check idempotency protections if available.
4. When handing off, transfer control only after confirming whether the prior job is still running or stopped.
5. Log the uncertainty and next decision in the timeline; alert the IC if impact worsens.

For data- or transaction-modifying commands, **never retry solely because the client timed out**. Check whether the backend already processed the request and follow data runbooks.

### 10.2. Stuck Locks or Leases

Never force-delete a lock without checking whether a writer is still active. Identify the owner and job state from authoritative sources; check whether the platform supports **fencing** or safe cancellation. If the locking mechanism itself seems broken, halt conflicting changes and escalate to an authorized platform operator. Log evidence of lock release and recovery path.

A stale `locked=true` note in chat is a clue to check—never proof that the previous writer stopped.

### 10.3. Automation Retries While Humans Intervene

If automation/controllers can still push changes, a manual queue does not control all writers. Ops must locate the automated writer, job state, retry schedule, and approved pause/sync procedure. Favor **one authoritative change path** with an audit trail. When resuming automation, ensure queued stale edits will not replay en masse.

### 10.4. Emergency Action Must Cut Ahead in the Queue

A newly discovered risk like data loss may prompt the IC to elevate a safety task to top priority. Yet "top priority" does not automatically permit trampling an active change. You must:

- Check whether the running operation can be **halted safely**.
- Log the priority change, decision authority, stop conditions, and state of the interrupted task.
- Close out or safely park the resource before handing control to the new executor.
- After the emergency action, reassess impact and deferred tasks; never automatically resume every paused item.

### 10.5. Two Responders Believe They Hold Edit Control Due to Sync Lag

Upon discovering two executors both think they hold control, **halt further conflicting edits immediately**. Defer to the unified coordinator, inspect live infrastructure state, and determine which operation actually ran. Never tell the second person to overwrite blindly to "put it back" without checking side effects. Scribe logs event order, wrong assumptions, and recovery decisions; the postmortem inspects what process or tooling allowed ownership ambiguity.

## 11. Case Study: Two Teams About to Edit Payment Routing Simultaneously

Simulated scenario: APAC checkout 5xx spikes; some timed-out requests may have committed on the backend. Incident `INC-20260416-0042` is declared provisional `SEV-2`, with IC/Operations Lead coordinating. Figures, times, and resources are for practice only.

### 11.1. What Goes Wrong Without a Queue?

Concurrently:

- **Gateway team** wants to shift traffic off pool A because pool A is saturated.
- **Payments team** wants to roll back Payments API because timeouts jumped post-deploy.
- **Automated pipeline** has an older routing change queued for retry.
- **DB on-call** needs to check transaction states before Ops considers replaying callbacks.

If Gateway updates the route and the pipeline retries an older build, the route flips back. If API rollback overlaps the route change, falling metrics cannot show which worked. If callbacks replay before idempotency checks, transactions can double-charge.

### 11.2. Queue After IC Triage

| ID | Action | Resource | Dependencies, Controls | State |
| --- | --- | --- | --- | --- |
| `CAP-01` | Verify pool B capacity | Read-only metrics/target | Owner ACKed; report 09:19 | IN_PROGRESS |
| `INV-05` | Reconcile timeout/commit & idempotency | Data, authorized read-only | Owner ACKed; report immediately on risk | IN_PROGRESS |
| `MIT-07` | Partial traffic shift | `gateway/payments-route` | Wait on CAP-01, change authority, controller check | BLOCKED |
| `MIT-08` | Roll back Payments API | `payments/deployment` and related route | Wait on MIT-07 evaluation / version compatibility | BLOCKED |
| `MIT-10` | Replay callback backlog | Transactions/queue | Wait on INV-05 and mandatory approval | BLOCKED |
| `COM-02` | Update CS | SITREP | Content approval; no root cause | IN_PROGRESS |

The benefit here is not forcing everything into **a single-file line**. `CAP-01`, `INV-05`, and `COM-02` run in parallel while conflicting mutations wait on decisions.

### 11.3. Controlled Execution Sequence

| Time (ICT) | Event | Queue Effect |
| --- | --- | --- |
| **09:16** | IC sets objective to cut checkout failures and protect data; action queue opened. | Shared objective, ID, and coordination point established. |
| **09:18** | Ops confirms automation is retrying a routing config. | `MIT-07` not `READY`; automated writer handled per runbook. |
| **09:19** | `CAP-01` confirms pool B holds capacity for partial traffic. | One dependency cleared for `MIT-07`; still needs authority/scope and no other active writers. |
| **09:21** | `INV-05` finds some client timeouts committed. | `MIT-10` remains `BLOCKED`; guardrail added against mass replay. |
| **09:22** | Change coordinator confirms single controlled change path; `MIT-07` approved. | `MIT-07` `READY`; `MIT-08` stays `BLOCKED` to avoid interference/conflicts. |
| **09:23** | Executor ACKs, starts partial traffic shift with logged job ID. | `MIT-07` `EXECUTING`, clear execution owner and stop conditions. |
| **09:27** | Traffic shift completes, Gateway 5xx drops ~16% to 5%; synthetics not yet stable everywhere. | `MIT-07` `VERIFYING`; conflicting edits remain held per policy. |
| **09:32** | Ops confirms no stale jobs running, measurements suffice for next step; IC updates SITREP. | `MIT-07` can close per task criteria; re-evaluate `MIT-08`. |
| **09:39** | Synthetics and transaction checks meet simulated runbook recovery criteria; backlog handled under separate decision. | IC evaluates recovery confirmation; Comms updates without inferring solely from 5xx. |

Timestamps are examples. In production, never assume "5% is safe enough," "wait 5 minutes," or "IC can approve everything"; criteria and authorities derive from each organization's SLOs, runbooks, and policies.

### 11.4. Illustrative Coordination Messages

```text
[QUEUE UPDATE] INC-20260416-0042 | 09:21 ICT
CAP-01 DONE: pool B has capacity within checked scope.
INV-05 IN_PROGRESS: some timed-out requests committed; MIT-10 replay BLOCKED.
MIT-07 BLOCKED: awaiting automation-writer check and D-04 approval.
MIT-08 BLOCKED: rollback will be reassessed after MIT-07 and measurement window.
COM-02 IN_PROGRESS: drafting customer update from approved facts.
Objective: Reduce checkout errors without losing/duplicating transactions.
IC: @ic-oncall | Change coordinator: @ops-lead
Next queue review: 09:24 ICT.

[GO] INC-20260416-0042 | MIT-07 | 09:22 ICT
Approval: <authorized approver / D-04 link>
Executor: @ops-a (ACK), target gateway/payments-route APAC.
Conflicting writers/automation controlled per runbook.
Scope: partial traffic shift, no replay.
Stop: pool B overloads, synthetics worsen, or data risk rises.
Execute via job: <link>; report results: 09:28 ICT.

[VERIFY] INC-20260416-0042 | MIT-07 | 09:28 ICT
Config change completed; 5xx declining yet synthetics lack sufficient samples.
Keeping verification open; MIT-08 remains held.
Evidence: <dashboard/link>; next report: 09:32 ICT.
```

The SITREP and customer messaging reflect only **observed improvement**, never guessing root cause or ETAs from queue timestamps.

## 12. Structured Data for Queue Management

This YAML is an **illustrative operational data example**, not the lesson metadata format, and does not force every tool to use identical field names:

```yaml
incident_id: INC-20260416-0042
updated_at: "2026-04-16T09:22:00+07:00"
change_coordinator: ops-lead
actions:
  - action_id: CAP-01
    objective: "Ensure target pool sustains expected traffic"
    kind: observe
    owner: gateway-sme
    state: DONE
    evidence_url: "<dashboard-capacity>"
  - action_id: MIT-07
    objective: "Safely reduce APAC checkout errors"
    kind: production_change
    owner: ops-a
    acknowledged_at: "2026-04-16T09:22:00+07:00"
    target_resources:
      - "production/apac/gateway/payments-route"
      - "production/apac/pool-b"
    dependencies:
      - CAP-01
    conflicts_with:
      - MIT-08
    state: READY
    decision_id: D-04
    approval_url: "<approved-change>"
    guardrails:
      - "Do not overload pool B"
      - "Do not replay transactions before verifying idempotency"
    rollback_plan_url: "<approved-runbook>"
    report_by: "2026-04-16T09:28:00+07:00"
    verification:
      - "Gateway 5xx by route and window"
      - "End-to-end synthetic checkout"
      - "Transaction integrity and backlog"
  - action_id: MIT-08
    objective: "Evaluate rollback if route change proves insufficient"
    kind: production_change
    owner: release-oncall
    state: BLOCKED
    blocked_by:
      - "Waiting on MIT-07 result and measurement window"
    conflicts_with:
      - MIT-07
```

Store queue state in a tool with change history and proper permissions. Never let responders edit a static file imagining it **locked** infrastructure. Where APIs provide version checks or transactions, use conditional updates so two people cannot silently overwrite an action record.

## 13. Pre-, Mid-, and Post-Intervention Checklists

**Before clearing an action to run:**

- [ ] Has incident ID, action ID, priority objective, and ACKed owner.
- [ ] Direct resources, other controllers/writers, and key dependencies identified.
- [ ] Queue checked: nobody else is modifying this resource or conflicting dependencies.
- [ ] Option, blast radius, permissions/approval, safety guardrails, and fallback plan defined.
- [ ] Change coordinator and executor assigned, with explicit edit-control status.
- [ ] Baseline data and post-change user/data verification plan exist.
- [ ] Report-back checkpoint, urgent-escalation triggers, and timeline link recorded.

**During intervention:**

- [ ] Only the assigned executor acts within scope; conflicting edits stay blocked/held via real mechanisms.
- [ ] Server-side job state, revision, or outcome is observed; timeouts are not treated as failures.
- [ ] Never retry actions with side effects without checking prior execution and deduplication controls.
- [ ] Upon hitting guardrails, owner reports immediately and halts/reverts per runbook.
- [ ] Scribe logs timestamps, decision-makers, approvals, actions, and outcomes.

**Post-intervention or at handoff:**

- [ ] Confirmed writers/jobs stopped or finished and config state converged.
- [ ] Before/after metrics, synthetics, backlog, and data verified against criteria.
- [ ] Effectiveness concluded; task `DONE` and incident `RECOVERED` evaluated separately.
- [ ] Edit control released safely, unblocking subsequent queued actions once ready.
- [ ] On owner change, summary, ACK, and effective handoff timestamp recorded.
- [ ] SITREP, Comms, and evidence links updated in timeline.
- [ ] Open unknowns and runbook/control improvements captured for the blameless postmortem.

## 14. Practice Exercises and Self-Assessment

### Exercise A — Queuing Actions

An Auth API service suffers EU login errors. Within 3 minutes, the team proposes:

- `ACT-1`: Read traces and compare errors by version (read-only).
- `ACT-2`: Roll back Auth API deployment to previous build (production change).
- `ACT-3`: Restart Auth API pods (production change on same deployment).
- `ACT-4`: Draft impact update for CS (communications).
- `ACT-5`: Check recovery via synthetic login post-change (verification).

**Prompt:** Select which can run in parallel, which must wait, and entry conditions for `READY`. Specify owner, resource scope, and a report-back time for each.

*Suggested answer:* `ACT-1` and `ACT-4` can start in parallel; `ACT-2` and `ACT-3` require coordination because they modify the same pods/deployment and confound results. IC/Ops picks the preferred option based on evidence, guardrails, approvals, and reversibility—never running both concurrently. `ACT-5` waits for one change to finish plus an observation window. Without ACK or approval, hold in `PENDING_ACK`/`BLOCKED` rather than `EXECUTING`.

### Exercise B — Does Timeout Mean Failed Command?

@ops-a runs a traffic-shift command. After 8 seconds the terminal times out with no response. @ops-b suggests re-running immediately to "save time." The server-side tool may already have received the request.

**Prompt:** List four steps before issuing a new command.

*Suggested answer:* Mark execution state unknown; check server-side job/audit/revision; check idempotency and potential side effects on retry; ensure no writer is still running before deciding to retry or revert under proper authority and runbook. Notify IC and log timeline, especially if handing off execution.

### Exercise C — Two People Claiming Edit Control

In chat, @ops-a posts that they "locked Gateway." Yet the GitOps controller is reconciling and @release-b queued a pipeline rollout touching the same route. Who actually holds control? Can `MIT-07` start?

*Suggested answer:* A chat message does not prove a technical lock. Inspect authoritative state, pipelines/controllers, and running changes; establish one controlled execution path ensuring other writers cannot overwrite. Move `READY → EXECUTING` only once preconditions, permissions, approvals, and conflict controls are confirmed.

### Exercise D — Lease Expiry and Returning Old Owner

A holds a route-change lease and loses connectivity. The lease expires and B acquires a new lease. Then A reconnects and tries to write their pre-built config.

**Prompt:** Explain why a plain lease may be insufficient and what technical mechanism rejects the stale write.

*Suggested answer:* A may keep executing unaware the lease expired. The system must validate current ownership/version at write time; in suitable architectures, monotonically increasing fencing tokens enforced by the target resource—or an equivalent guard—prevent stale writers from mutating state. Coordination channels must log handoffs and job status, yet never replace technical enforcement.

### Exercise E — Team Drill: Coordinating Three Change Sources

Assign IC, Ops/change coordinator, Gateway executor, Payments executor, Investigation Lead, and Comms/Scribe. Scenario features high 5xx, an auto-retrying pipeline, a rollback proposal, a traffic-shift proposal, and callback replay risk.

During the drill:

1. Build an action queue with IDs, owner ACKs, target resources, dependencies, guardrails, and `report_by`.
2. Pick observation tasks to run in parallel and two changes that must be serialized.
3. Facilitator injects a pipeline timeout; team verifies server-side state before retrying.
4. Facilitator injects evidence of committed transactions; team reprioritizes and blocks unsafe replay.
5. Execute one authorized GO/NO-GO, record before/after metrics, and transition action to `VERIFYING`.
6. Simulate executor disconnect, complete an ACKed handoff, and decide when to unblock the next task.

**Observation criterion:** A latecomer can read the action board/timeline and immediately see **which resources are changing, who is executing, which changes wait, what unlocks continuation, what data proves effectiveness, and who holds decision authority**.

### Self-Check Questions

1. Why shouldn't an incident response queue default to FIFO?
2. When two tasks touch two differently named resources, are they guaranteed independent?
3. What distinguishes task owner, executor, change coordinator, and approver?
4. Why does saying "locked" in chat fail to prevent automated overrides?
5. What do version checks detect? What must you do when an update fails due to a changed revision?
6. Why doesn't an expired lease prove the old writer stopped? When does a fencing token help?
7. Does a successful command execution permit immediately releasing edit control and closing the incident?
8. When an urgent task cuts into the queue, what must be checked before halting and replacing a running task?
9. What facts must be preserved so a postmortem can explain an action collision blamelessly?

**Expected outcome:** Learners can turn competing response proposals into a **prioritized queue with owners, dependencies, and verification criteria**, ensuring potentially conflicting production changes run in an authorized sequence without overwrites, duplicate operations, or lost results—helping Incident Command cut impact rapidly while preserving safety and traceability for recovery and long-term improvement.
