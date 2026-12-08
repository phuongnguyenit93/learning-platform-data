# Quota Reset Load

## 1. Objectives and Scope

A system can enforce quota properly most of the time yet fail right at period rollover. Many users waiting for fresh limits together, in-flight old requests, simultaneous cache expirations, and multiple instances initializing counters concurrently can create an especially hazardous load spike.

In business logic security, the consequences are not merely slow responses. The system can over-allocate limits, deduct one operation from two periods, lose already-consumed turns, or allow users to refresh their own quota by replaying requests and swapping identifiers.

**Quota reset load** is load testing focused on the quota reset or refresh boundary. The test must simultaneously observe performance, consistency, and abuse resistance at that boundary.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, connecting business invariants with object-level authorization, state machines, transactions, idempotency, and logic attack scenarios. Configurations and load flows below are examples for controlled test environments, not requests to load-test external systems.

After this lesson, you will be able to:

- Precisely define quota, calculation periods, and the point when usage is recorded.
- Design load before, during, and after the period transition boundary.
- Verify limits per organization and per period, including retries and boundary-spanning requests.
- Detect counter reset bugs, lost updates, stale caches, and check-bypass paths.
- Evaluate results using committed data, operation states, and actual load measurements.

## 2. Not Every Quota Has a Reset Moment

Before designing load, identify the limit mechanism under test.

| Mechanism | Characteristics | Load Points to Watch |
| --- | --- | --- |
| Fixed window | Each period has its own allowance, e.g., daily or per minute | Period boundary and initializing new-period data |
| Sliding window | Sums usage over a lookback interval from now | Many old usages expiring simultaneously |
| Token bucket | Capacity refills at a rate up to a maximum | Simultaneous load when tokens replenish or after idle time |
| Service-cycle limit | Tied to plan, billing cycle, or custom config | Multiple customers rolling over together, plan updates, background jobs |

Do not impose "counters must zero out at midnight" onto every mechanism. This lesson uses fixed windows as the primary example, then highlights variations requiring adjustment.

For soft quotas, a system may permit a predefined tolerance. In that case, define the tolerance bound, scope, and reconciliation method explicitly. Do not turn a strict quota into a soft quota after tests uncover oversubscription.

## 3. Write the Quota Contract Before Generating Load

### 3.1. Decisions to Lock Down

A testable contract must answer:

- Does the quota apply per user, organization, resource, operation type, or a combination?
- Is one unit counted by requests, logical operations, data units, or business value?
- Which time zone and interval define a period?
- Which moment assigns an operation's period: valid admission, reservation, or completion?
- Do failed, cancelled, or rejected operations consume quota?
- Do replays of the same operation count again?
- Are reservations, rollovers, or mid-period allowance changes supported?
- When the quota store is unavailable, what behavior is permitted?

Do not treat client-claimed send timestamps as the source of truth unless policy explicitly allows it. Callers could alter timestamps or replay old requests to pick a favorable period.

### 3.2. Illustrative Contract in This Lesson

Suppose each organization may execute at most `1000` operation units per 60-second fixed window. The example uses UTC. Each valid operation costs one unit, with no rollover between periods.

Period `P` spans:

```text
P = [12:00:00, 12:01:00)
P+1 = [12:01:00, 12:02:00)
```

The right endpoint does not belong to the preceding period. Server-side valid admission time to reserve quota determines the period; that period is persisted with the operation identity and does not change if a worker completes after the boundary.

A 60-second window keeps tests short. If the real system uses daily quotas, shortening periods or controlling test time must preserve the exact mechanisms under verification; do not assume a one-minute test fully represents daily background jobs.

## 4. Invariants at the Period Boundary

For organization `T`, period `P`, allowance `Q(T,P)`, and a reservation model:

```text
reserved(T,P) + consumed(T,P) <= Q(T,P)
available(T,P) = Q(T,P) - reserved(T,P) - consumed(T,P)
```

Here `reserved` denotes active holds; upon completion, the corresponding amount moves to `consumed` rather than being counted in both. These formulas assume a fixed mid-period allowance and a policy without rollovers or other adjustments.

Additional invariants:

1. Each logical operation is charged quota only the number of times allowed by contract.
2. An operation bound to period `P` must not drift into `P+1` merely due to late responses or completion.
3. Releasing a hold from `P` must not increase quota in `P+1`.
4. One organization must not read, consume, or reset another organization's quota outside granted permissions.
5. Retries, instance restarts, and cache expirations must not erase history needed to uphold the conditions above.
6. Reset jobs must not open a window during which limit checks are skipped.

If an allowance is reduced mid-period below already-used units, express invariants per plan-change policy—for example, halting new grants and recording the config-induced overage. Do not apply the new limit backward to flag valid prior usage as errors.

## 5. Why Load at Reset Differs from Normal Load

### 5.1. Users Returning Together

Once fresh quota opens, previously blocked operations may arrive in a burst. Auto-retrying clients, scheduled tasks, and users re-clicking all spike traffic over a short span. Hourly average load may be low while boundary load is intense.

### 5.2. Cache Expiration and Concurrent Initialization

Expiring cache keys can drive multiple instances to query the data source, initialize new-period counters, or fetch limit configs together. If each instance treats an empty cache as "zero used so far," the system can over-grant before state synchronizes.

### 5.3. Background Jobs Contending with Live Requests

A batch counter-reset job can hold locks, generate write load, or deepen queues right as request volume climbs. If duplicate job instances run, resets may repeat or wipe usage just recorded in the new period.

### 5.4. Requests Crossing the Boundary

A request admitted at the end of a period may finish in the next. Late callbacks, messages, or cancellations can mutate the wrong counter if updates look up only the "current period."

### 5.5. Multiple Clocks and Stale Data

Instances may disagree on the boundary due to clock skew, time-zone settings, or policy caches. Tests must know which time authority governs quota and what drift is within contract rather than relying solely on the load generator's clock.

## 6. Data and Reset Models Requiring Verification

### 6.1. Counters Overwritten to Zero

A bug-prone implementation might behave like this:

```text
00:00:00  Job begins resetting counter
00:00:01  New request consumes 1 turn
00:00:02  Job writes counter = 0 based on stale data
00:00:03  Newly consumed turn is no longer reflected
```

If the job re-runs, fresh usage can be wiped repeatedly. Generate load while the job is slow, interrupted, or re-executed to verify resetting never clobbers live data.

### 6.2. Period-Keyed Counters

Another modeling approach places the period identifier inside the data key:

```text
quotaKey = (tenantId, quotaType, periodId)
operation = (operationId, tenantId, periodId, reservedUnits, outcome)
```

At rollover, valid requests map to the new `periodId`; old-period data need not be deleted immediately. Old records continue serving operation completions, hold releases, and reconciliation.

This design does not guarantee safety automatically. Tests must still verify concurrent initialization, conditional updates, unique constraints, and consistent period computation across all instances.

### 6.3. Cache and Authoritative Data Sources

Identify where grant decisions are made: database, shared counter store, or another mechanism. A display-only cache can be temporarily stale without causing over-allocation; a cache involved in authorization/granting needs correspondingly stronger guarantees.

Do not inspect only the UI `remaining` value. That number may be a stale snapshot. Evidence of over-allocation must come from accepted operations, holds, and consumption recorded at the authoritative source.

## 7. Designing Load Before, During, and After the Boundary

A scenario should have distinct phases:

| Phase | Objective | Illustrative Load Shape |
| --- | --- | --- |
| Warm-up | Stabilize connections and observe normal path | Moderate load, valid fixtures |
| End of period P | Bring some organizations near or to quota exhaustion | Distinct operations, track remaining turns |
| Across boundary | Create in-flight requests and controlled retries | Raise arrival rate, delay selected test workers |
| Start of period P+1 | Test fresh quota grants under burst load | Burst across multiple organizations and instances |
| Post-burst | Verify recovery and lingering effects | Lower load, continue control operations |
| End of observation | Determine final outcomes of operations | Stop new requests, wait and reconcile within deadline |

Not every organization needs identical starting usage. Include exhausted, nearly exhausted, and lightly used groups to detect mis-scoped resets or unfair fresh grants.

In multi-tenant systems, test both synchronized boundaries and staggered per-customer boundaries if supported. They produce different load profiles; do not assume staggered resets if business rules impose a shared boundary.

An illustrative configuration description:

```yaml
scenario: fixed-window-quota-boundary
tenants: 10
unitsPerOperation: 1
quotaPerTenantPerPeriod: 1000
periodSeconds: 60
timeZone: UTC
phases:
  - warmup
  - consume-near-limit
  - overlap-boundary
  - burst-after-boundary
  - drain-and-reconcile
variants:
  - exact-retries
  - concurrent-initialization
  - delayed-old-period-completion
  - cache-expiration
```

These numbers are illustrative fixtures, not capacity recommendations for a real system. No extra config files are needed to study or interpret this scenario.

## 8. Distinguishing Offered Load, Client Concurrency, and Processed Load

### 8.1. Wait-for-Response Client Model

If each client sends a request and waits for completion before sending the next, a slow server reduces send rate. This helps represent realistic user pacing, though it can mask inability to handle fixed arrival spikes at the boundary.

### 8.2. Independent Arrival-Rate Model

An arrival schedule independent of response latency exposes queueing and overload better when many users return together. The generator must still cap in-flight tasks and record when schedule targets are missed.

If the load generator misses scheduled sends, that is unsent load, not server rejections. Distinguish at least:

- Scheduled requests.
- Actually dispatched calls.
- Requests reaching the server-side observation point.
- Distinct logical operations.
- Granted, rejected, and still-undetermined turns.

Retries make call counts exceed logical operation counts. Failing to separate them can mistake a retry storm for higher valid quota consumption or higher business error rates.

### 8.3. Checking Generator Capacity

Monitor generator resource usage and scheduling lag. A connection- or CPU-starved generator can drop the very burst under test.

Do not classify periods solely by generator send timestamps. Per the illustrative contract, server-side valid admission time determines the period; queues and network latency can land requests after the intended boundary.

## 9. Core Scenario: No Over-Allocation in Either Period

Suppose an organization has quota `1000` per period and each valid new operation costs one turn. If `1200` distinct operations are genuinely evaluated within the same period without other errors and all complete, expect `1000` granted and `200` rejected for quota exhaustion.

```text
given:
  quota of T in P is 1000
  no prior holds or consumption
  operations have valid auth, payload, and distinct operationIds

when:
  send enough operations to contend on P's quota
  cross the boundary into P+1 concurrently
  continue sending new operations in P+1
  stop generating new work and wait for final outcomes

then, for each persisted period:
  reserved + consumed <= 1000
  operation records and counters match
  no unauthorized grants occur
  old operations are not re-recorded as new operations in the next period
```

To assert exactly `1000` successes in one period, prove enough admissible operations were evaluated in that period and the system could complete them per contract. If some requests arrive after the boundary, do not reassign them to the old period simply because the generator intended to send earlier.

With fixed windows, exhausting quota right at the end of `P` and again right at the start of `P+1` can be valid behavior. Nearly `2Q` across a short boundary-spanning window does not automatically prove oversubscription. If business rules require capping every rolling 60-second span, a different mechanism and oracle are required.

## 10. Retries, Idempotency, and Boundary-Crossing Operations

### 10.1. Lost Response After Quota Grant

Consider an operation validly admitted at the end of `P` whose quota hold commits, while the response is lost. In `P+1`, the client retries the same operation per the idempotency contract.

Expectations:

- Recognize the existing operation.
- Do not grant an extra turn for the replay.
- Do not deduct quota from `P+1` merely because the replay arrived in the new period.
- Return the outcome or tracking status matching current permissions.

Blindly embedding the current `periodId` into the idempotency key space can make the same key on either side of the boundary look like two distinct operations. Identity design must match business intent; tests must catch this bug.

### 10.2. Late Completions and Hold Releases

In a reservation model, an operation reserved in `P` that completes in `P+1` must convert the hold to consumption in its assigned period, if that is the contract. Do not add consumption to `P+1` while leaving the hold in `P` dangling.

If cancelled, release only the corresponding hold per policy. An old cancellation callback must not inflate the new period's quota by updating the "current" counter.

Replay completion and cancellation callbacks to confirm hold transitions happen only as often as permitted. Final reconciled totals must show no negative holds, surplus returned turns, or double-counted consumption.

### 10.3. Previously Rejected Requests

A user who exhausted quota in `P` may submit a new operation in `P+1`. However, replaying a key whose terminal rejection was already persisted may still return the old rejection, depending on the contract.

Tests must distinguish "polling/replaying an old operation's result" from "submitting a new intent in the new period." Do not assume every retry must be re-evaluated, nor carry old rejections over to all new user operations.

## 11. Failure Matrix and Reset Abuse Variants

| Variant | Risk to Uncover | Decisive Evidence |
| --- | --- | --- |
| Multiple first requests of new period | Initializing multiple counters or overwriting prior usage | One consistent quota scope, total grants within cap |
| Two reset job instances | Repeated resets wiping fresh usage | Granted turns remain fully reflected |
| Slow or re-run reset job | Window bypassing checks or prolonged lock contention | No over-allocation; recovery latency meets target |
| Mass cache expiration | Origin query spike, instances granting from stale counts | No independent unauthorized quota grants |
| Transient quota store failure | Fallback allowing unlimited access | Failure behavior obeys defined policy |
| Clock or time-zone skew | One operation bound to two periods or wrong period | `Period ID` matches agreed time authority and rules |
| Client-supplied tenant or quota type | Consuming another scope's limit | Object and scope auth from trusted context |
| Changing operation ID after using business right | Bypassing limits protected only by idempotency | Order, approval, or resource invariants remain intact |
| Releasing old hold after reset | Inflating new period's quota or negative holds | Ledger entries bound to right period and operation |
| Plan update concurrent with rollover | Inconsistent limit versions applied | Policy config and effective timestamp respected |

Do not assume every failure must yield a single response pattern. For strict quotas, never silently allow overruns when the counter store fails. If a bounded fallback mode exists, tests must verify the specified fallback limit and scope.

For plan changes, record the policy version applied to each grant decision when needed. Do not compare every operation against one final quota value if a valid mid-period change occurred.

## 12. Measuring Performance Without Masking Security Bugs

### 12.1. Split Measurements by Outcome Type

Track latency and throughput separately for granted operations, quota rejections, technical errors, and status lookups. Merging everything lets fast rejections make overall numbers look healthy while valid operations stall.

Useful metrics include:

- Actual arrival rate and in-flight request count.
- p95 and p99 latency by operation group and load phase.
- Newly granted turns per organization and per period.
- Technical errors, timeouts, and undetermined operations.
- Lock wait time, update conflicts, and internal retries.
- Connection usage, storage resource utilization, and queue depth.
- Cache misses, counter initializations, and origin data-source load.
- Time from the boundary until eligible organizations can consume new quota.

Latency and throughput targets must be set by system requirements. Passing performance thresholds must never override strict invariants against over-allocation or cross-scope access.

### 12.2. Testing Cross-Organization Interference

Have one group of organizations send heavy load while another sends moderate valid load. Observe whether low-load organizations get blocked long or cannot claim new quota just because another group saturated shared resources.

Analysis must account for each group's valid demand and allowance. Differences in absolute success counts do not automatically prove unfairness when input workloads differ.

### 12.3. Keeping Traceability Without Excessive Observability Overhead

Tag operations with a run ID for reconciliation. High-cardinality details such as operation IDs belong in controlled logs or test stores rather than metric labels.

Do not write tokens, private data, or full sensitive payloads into reports. Collect enough timestamps to verify period and effects without letting logging itself significantly skew the measured load.

## 13. Reconciling Outcomes After Stopping Load

### 13.1. Separate Attempts from Operations

One operation may involve multiple requests due to retries. Count by logical operation identity, then partition final states into mutually exclusive buckets:

```text
N distinct submitted operations
  = terminal successes
  + terminal business rejections
  + terminal technical failures confirmed to have no effect
  + undetermined outcomes
```

If the contract has additional terminal states, add matching buckets without double counting. Communication timeouts do not automatically fall into effectless failures; query or reconcile them first.

Requests the generator failed to send must be reported separately, not added to server rejections. Operations lacking stable identifiers need an equivalently reliable reconciliation method; otherwise, proving retries caused no duplicates is difficult.

### 13.2. Reconcile by Organization and Persisted Period

For each scope, recompute active holds and consumption from authoritative data and compare against corresponding counters and allowances. If an outbox, worker, or external service exists, verify the effects they are responsible for.

Do not inspect only system-wide totals. One organization over-allocated by `100` turns and another short by `100` turns can still yield a deceptively balanced grand total.

Do not discard requests finishing after the performance measurement window. They may have been admitted earlier and are often where duplicate grants or wrong-period accounting show up.

### 13.3. Observation Termination Criteria

Stop creating new operations, continue processing outcomes, and wait for related tasks to finish within the defined deadline. If unknowns remain, report their count and current state; never treat the absence of observed violations as proof of test completion.

When a test fails or times out, identify active requests, workers, and jobs before cleaning up data. Deleting fixtures while old tasks are still writing can resurrect stale rows or pollute the next run.

## 14. Execution Workflow and Pass Criteria

A practical workflow may include:

1. Lock the quota contract and invariants with business owners.
2. Build fixtures with explicit organizations, permissions, and opening balances.
3. Verify each flow at low load, including quota exhaustion, rollover, retries, and late callbacks.
4. Confirm time authority, period configuration, and transaction boundaries in the environment.
5. Run load phases under a dedicated run ID, recording actual dispatched requests.
6. Inject key fault variants one by one to isolate cause and impact.
7. Stop new generation, wait for outcomes, and reconcile by operation, organization, and period.
8. Evaluate invariants, completion capability, and performance goals together.

Illustrative pass criteria for strict quotas:

- No scope is granted beyond active policy limits.
- No operation is double-charged due to replays or period rollover.
- No unauthorized quota access or reset occurs.
- No granted turns are lost or refunded to the wrong period.
- Valid operations can consume new quota within the recovery target.
- Latency, technical errors, and throughput meet scenario thresholds.
- All run operations are reconciled, or the run is marked inconclusive if evidence is incomplete.

Do not set a threshold like "allow a few over-allocated transactions" merely to compensate for reproduction difficulty. If the design permits bounded drift, specify it as an explicit policy upfront and test that exact bound.

## 15. Diagnosing Failures and Creating Regression Cases

When issues arise, distinguish root-cause categories:

| Symptom | Investigation Direction |
| --- | --- |
| Counter lower than total granted operations | Lost updates, reset overwrite, non-atomic updates |
| One operation appears in two periods | Idempotency identity or period assignment shifted on retry |
| New period quota grows after old callback | Hold release targeted current period instead of stored period |
| All organizations slow down at boundary | Simultaneous cache expiration, reset job, shared contention |
| Over-allocation occurs only with multiple instances | Local state, clock skew, or inconsistent config |
| Reports quota exhausted despite remaining capacity | Stuck holds, stale cache, or missing completion updates |
| Clean generator report but few requests reach server | Generator bottleneck, network errors, or missed schedule |

Shrink a discovered bug to an understandable case: one organization, two periods, one boundary-spanning operation, or two requests concurrently initializing a new period. Use controllable time sources and test control hooks where appropriate to reproduce the boundary.

Keep a minimal functional or integration regression test for the logic bug, then re-run the load scenario to confirm impact at scale. Do not rely on one big load run as the sole proof for every transaction or idempotency change.

If the issue is purely performance, never fix it by skipping quota checks, trusting client-sent balances, or enabling an unlimited fallback path. Any change reducing contention must still preserve locked invariants.

## 16. Quota Reset Load Checklist

- [ ] Identified the quota mechanism and when refresh boundaries actually occur.
- [ ] Locked scope, units, time zone, and period boundary inclusivity rules.
- [ ] Defined when period assignment occurs and persisted period with operations where needed.
- [ ] Established invariants for holds, consumption, releases, and retries.
- [ ] Prepared pre-boundary, boundary, post-boundary, and reconciliation phases.
- [ ] Distinguished scheduled requests, actual dispatched requests, and distinct logical operations.
- [ ] Tested multiple organizations, multiple instances, and relevant authorization scopes.
- [ ] Tested cache expiration, slow or repeated jobs, quota store failures, and old callbacks per risk.
- [ ] Measured performance separately for successes, quota rejections, and technical errors.
- [ ] Reconciled committed data by organization and period, not only system-wide totals.
- [ ] Defined handling for undetermined operations and still-running tasks.
- [ ] Captured minimal regression cases for logic bugs uncovered under heavy load.

Quota reset load succeeds when the system serves valid post-boundary demand while strictly holding limits across the entire rollover. Evidence must include actual arrived load, identity and period of each operation, and consistently recorded effects.
