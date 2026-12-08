# Rate Limiter Load

A report export endpoint might let one account send many concurrent requests, spawning thousands of jobs or saturating the database. Adding a rate limiter helps control admitted work, yet returning lots of `429` codes alone does not prove the mechanism is sound: each replica may grant its own unexpected budget, users may rotate keys for extra turns, or rejected requests may still create jobs.

In the **Load Testing** chapter of Business Logic Security, rate limiter load testing must connect three questions: **who is consuming which budget, how much cost is actually admitted, and what business effects do those requests produce?** Latency and throughput are meaningful only when reconciled against the rate-limit contract and committed data.

## 1. Objectives and Scope

After this lesson, you will be able to:

- Identify the algorithm, key scope, cost model, and enforcement boundary of a rate limiter.
- Design burst, sustained, and multi-identity workloads to test the exact policy.
- Distinguish scheduled load, dispatched requests, admission decisions, and business operations.
- Build oracles for token bucket or counting windows rather than forcing one formula onto every algorithm.
- Test correctness across multiple replicas, retries, lost responses, and state-store failures.
- Measure a rate limiter's impact on legitimate callers, pipelines, and recovery.
- Separately report correctness, performance, and undetermined outcomes.

Rate limiting bounds usage over time. It does not replace object-level authorization, approval workflows, full-period business quotas, transactions, or idempotency. Two requests can still race on the same resource even when total rate stays below the threshold.

### 1.1. Distinguish Limit Mechanisms

| Mechanism | What Is Bounded | Example |
|---|---|---|
| Rate limit | Work over time | Burst budget and refill rate for a principal |
| Concurrency limit | Currently executing tasks | Max number of heavy jobs running simultaneously |
| Business quota | Total usage per scope/period | Each tenant gets N exports per billing cycle |
| Idempotency | Effect of retrying the same intent | Retry does not create a second export job |
| Authorization | Which subject can act on which object | Export only data within permitted scope |

A rate limiter allowing 10 requests per second does not prevent 1,000 jobs from existing simultaneously if each job runs for a long time. Monitor queues and running tasks too.

## 2. Lock the Contract Before Generating Load

### 2.1. Parameters That Must Be Defined

```text
Algorithm and configuration:
    fixed window, sliding window, token bucket, or other mechanism

Scope:
    tenant, principal, operation class, IP, resource, or combination

Cost:
    one unit per request or server-computed cost

Admission boundary:
    whether requests are counted before or after auth, validation, idempotency

State:
    local, shared, partitioned budget, or bounded approximation

Failure policy:
    on slow/unavailable state store: reject, wait, or allow boundedly

Response:
    status code, business code, and contractual wait hints
```

Without this contract, tests easily mistake valid algorithm behavior for bugs, or rationalize over-grants by adding ad-hoc tolerances after inspecting results.

### 2.2. Running Example: Report Export Endpoint

Fixture uses:

```http
POST /v1/reports/exports HTTP/1.1
Host: reports.test
Authorization: Bearer <valid-token>
Content-Type: application/json
Idempotency-Key: export-operation-001

{
  "reportId": "REPORT-A",
  "format": "CSV"
}
```

Baseline contract:

- Key is `tenant + principal + operationClass`, where `operationClass` represents report exports.
- Token bucket has capacity `B = 20` units, refilling at `r = 5` units per second.
- Initially the bucket is full; each attempt reaching the limiter has `cost = 1`.
- Identity authentication runs before this business limiter.
- The limiter decides admission before idempotency and the job-creation transaction.
- An admitted attempt consumes one unit, even if subsequently rejected by business validation.
- A limiter-denied attempt deducts no extra tokens under the baseline policy.
- Replaying the same operation still counts as a budget-consuming attempt, without creating another job.
- Valid admitted new requests return `202` after the job and required data commit.
- Requests rejected by the rate limiter return `429` with business code `RATE_LIMITED`.

These are illustrative exercise values, not SLOs or production-ready configs. An API charging cost only for new operations requires a different contract and test.

### 2.3. Scope Must Come from Authoritative Sources

Callers must not mint a new budget by altering:

- Arbitrary `tenantId` or `userId` in the body.
- Idempotency keys.
- Case sensitivity or route variants that leave the business operation unchanged.
- Unauthenticated caller-identifying headers.

When limiting by IP, extract client address only from trusted proxy chains per config. Never treat an arbitrary client-supplied forwarded header as a verified identity.

IP-based limits may be shared across many users behind the same NAT. They are not equivalent to per-principal limits and require separate test groups.

## 3. Algorithm-Specific Invariants and Oracles

### 3.1. Token Bucket

The bucket holds at most `B` tokens. Over duration `d`, it refills at most `r × d`, discarding excess above `B`.

For the same key and cost measured in token units, total admitted cost over any measurement interval of length `T` never exceeds:

```text
admittedCost <= B + r * T
```

This is an upper bound, not a promise that every run consumes the full budget. With integer costs, calculate required fractional tokens accurately rather than rounding up.

Stronger relation for a sequential model:

```text
tokensBefore = min(B, tokensPrevious + r * elapsed)

if cost <= tokensBefore:
    ADMITTED
    tokensAfter = tokensBefore - cost
else:
    DENIED
    tokensAfter = tokensBefore
```

A denied request does not subtract cost, yet tokens may still rise due to elapsed time and internal timestamps may update. Therefore, do not assert the full limiter state looks identical to before the request.

### 3.2. Fixed Window and Sliding Window

In fixed windows, budgets are scoped to discrete windows. Near a boundary, a burst at the end of one window plus a burst at the start of the next can admit many requests over a short span while still obeying the algorithm.

In sliding windows, limits track a moving time window; implementations may be exact or approximate.

Do not apply the token bucket bound `B + r * T` as an oracle for fixed windows. Nor should you impose exact-window guarantees onto an approximate sliding counter that makes no such promise. Permissible error margins must be defined in design prior to testing.

### 3.3. Invariants Beyond Counting

```text
Key and cost are determined by server identity and rules.

Limiter-rejected requests create no new jobs or business side effects.

Admitted requests must still pass object-level authorization and state machines.

Replays produce no duplicate business effects.

Independent scopes never accidentally share state.
```

With hierarchical limits across principal and tenant, an attempt is admitted only when it satisfies the combined policy. Clarify whether failing at one tier still consumes budget at another tier; never assume all implementations roll back every counter.

## 4. Fixtures, Clocks, and Environmental Conditions

### 4.1. Data to Prepare

- Principals A and B in tenant T1; principal C in tenant T2.
- Reports within each caller's authorized scope plus one unauthorized report.
- Fresh limiter keys or known initial states.
- Distinct idempotency keys for new operations, preserved keys for replays.
- Observability into admission decisions, jobs, outbox, and export adapters.
- Limiter configuration, replica count, and limits of upstream layers.

Avoid letting multiple tests accidentally share a bucket and violate the "initially full" assumption. If quotas or concurrency limits can block the endpoint ahead of the limiter under test, know and document that interaction.

### 4.2. Two Ways to Control Time

**Algorithm tests with controllable clocks:** suited to checking exact token counts, boundaries, and rounding. Here you can freeze refill to verify exactly `B` initial admissions.

**Load tests in real time:** suited to evaluating distributed state, contention, and latency. Require reliable decision timestamps or conservative oracles; never assume requests sent close together are processed at the same instant.

Changing only the generator's clock does not change the server's or state store's clock. Inject test clocks into the exact components that read time.

### 4.3. Baseline Verification

At low load, confirm:

1. An authorized caller can create one job.
2. An unauthorized caller cannot export the report.
3. A replay returns the existing operation without creating a second job.
4. Admission events carry expected scope and cost.

If baseline fails due to expired login tokens, missing reports, or invalid payloads, you cannot yet evaluate rate-limiting behavior.

## 5. Load Scenario Matrix

The scenarios below need isolated fixtures or controlled bucket state; do not run them sequentially on the same bucket assuming each starts full.

| Scenario | How Load Is Generated | What Must Be Proven |
|---|---|---|
| Initial burst on full bucket | Many attempts close together on one key | Total admissions match budget plus actual refill |
| Sustained load below refill rate | Steady requests slow enough, valid payload | No false rejections when tokens exist and no other limit blocks |
| Sustained load above refill rate | Demand kept above `r` | Limit holds; latency and rejection volume observed |
| Multiple principals in same tenant | A and B using valid reports | Individual scopes stay isolated; tenant quota behaves per config |
| Multiple tenants | T1 and T2 with differing loads | No budget mixing or cross-tenant data leakage |
| Same operation retried | Same idempotency key | Attempts charged per contract; jobs not duplicated |
| Rotating keys continuously | One principal, many operation keys | Does not refresh the principal's bucket |
| Multiple replicas | Same key routed across instances | No over-grants from per-process full budgets |
| Variable costs | Valid requests with server-computed costs | Does not count request count instead of total cost |
| State-store faults | Controlled slowness, timeouts, disconnects | Fallback obeys policy without skipping auth/business rules |
| Post-overload recovery | Stop peak load, continue valid probes | Queues drain, tokens refill, service continues operating |

### 5.1. A Burst Does Not Mean Zero Elapsed Time

With `B = 20`, `r = 5`, and `cost = 1`, you cannot conclude "more than 20 admissions is a bug" if the burst actually spanned several seconds.

To test exact initial `20` admissions, freeze the clock or set refill to `0` in an explicit algorithm test. To test under real load, use the decision interval and include refill.

A real-time test must still be able to detect over-grant races; just ensure the oracle reflects real elapsed time rather than loosening token bounds after seeing results.

### 5.2. Low Load Matters Too

A limiter that rejects every request satisfies the upper bound yet fails its core function. Verify valid attempts on a full bucket without upstream blocks are admitted.

With variable costs, 3 remaining tokens can admit a cost-2 request while denying a cost-4 request. Do not treat every rejection as wrong simply because remaining tokens are non-zero.

### 5.3. Do Not Mix Unpromised Fairness Checks into Expectations

An aggregate per-tenant rate limit does not automatically guarantee each principal gets a fair share. One noisy principal can consume most of a shared budget unless partitioning exists.

If the product promises per-principal budgets or minimum guarantees, model that explicitly and run noisy-neighbor tests. Do not judge FIFO or equal sharing purely from client send order.

## 6. Generating Load and Recording Results

### 6.1. Separate Generator Counts

Record separately:

```text
scheduled = attempts whose schedule time arrived
started = attempts actually launched
notStarted = attempts skipped per scheduling policy
httpResponses = attempts with observed responses
transportFailures = attempts ending in transport errors
```

Once the schedule closes, pending queue clears, and all client calls complete:

```text
scheduled = started + notStarted
started = httpResponses + transportFailures
```

These identities do not tell you how many attempts the limiter admitted or how many jobs committed. Timed-out requests may still have created effects.

### 6.2. Closed Model vs. Open Model

A closed model keeps at most `W` requests in flight and launches a new one when one completes. When the server slows down, arrival rate drops naturally; useful for bounded contention, though it can mask surging demand.

An open model dispatches on an independent arrival schedule within generator limits. Record scheduler lag, backlog, or dropped attempts. Never build an unbounded backlog and claim you sustained the target load.

For both, set in-flight caps, total duration, request timeouts, and retry budgets. Monitor generator CPU, connections, and errors so a bottlenecked generator is never mistaken for a well-limiting server.

### 6.3. Pseudocode for a Test Run

```text
prepare scope and known initial bucket state
prepare identities, operation keys, and payloads
start observing limiter decisions and business effects

per configured schedule:
    if resource budget allows:
        start attempt, record attemptId and timestamp
    else:
        record notStarted or backlog per policy

as each attempt completes:
    save response or exception
    preserve operation key if retrying same intent
    retry only when contract and budget permit

stop launching new attempts
collect remaining tasks
reconcile requests/operations with unknown effects
wait for fixture work to complete within deadline
read snapshot and evaluate oracle
```

Cancelling a future requests cancellation client-side only; it does not prove the server stopped. Do not clean up data while old requests might still commit into a reused fixture.

### 6.4. Retries Must Not Distort Load Accounting

Track original and retry attempts separately. Retrying immediately in a tight loop after `429` can trigger a retry storm, making actual load diverge completely from initial demand.

If responses return wait hints, validate them per contract and obey an appropriate retry policy. Do not expect every timely retry to succeed if many callers contend for the same budget.

## 7. Oracle for Admission Decisions

### 7.1. Do Not Treat HTTP 2xx as Admission Count

Under the sample contract, an attempt may be:

1. Admitted by the limiter and create a job.
2. Admitted by the limiter then rejected by business validation.
3. Admitted by the limiter then hit a downstream error.
4. Denied by the limiter.
5. Blocked before reaching the limiter by another layer.

Groups 1, 2, and 3 all consumed budget at the boundary under test. Replays also consume budget if routed through the limiter under this policy.

Obtain decision data or equivalent signals directly from the limiter layer. Sampled metrics or drop-prone logs cannot serve as an exact ledger without reconciliation.

### 7.2. Use Timestamps at the Right Boundary

To check the token bucket envelope, take total admitted cost alongside the time span covering those decisions on the same key.

If only client timestamps exist, use a conservative span from before the first send until after the last observed result for completed requests. That span is wider than the actual decision window, giving a looser upper bound.

If known admissions still exceed even that conservative bound, you have violation evidence under the assumptions. Staying below it does not prove every decision was exact, especially while unknowns remain.

Never establish exact ordering from timestamps across unsynchronized machines. For small coordinated checks, use controllable clocks and authoritative decision ordering.

### 7.3. Check Multiple Windows, Not Only the Final Total

A long run could over-admit during an early burst and over-deny later, keeping the full-run sum below `B + r * T`.

On traces with reliable timestamps, check relevant slices:

- Initial burst.
- Window around token exhaustion.
- Post-refill window.
- Windows when replicas or the state store change.

On small traces, check intervals between admission decisions. In sequential algorithm tests, step the model across both admissions and denials to catch both over-grants and false denials.

The envelope bound is a necessary condition; alone it does not prove every decision or scope authorization was right.

### 7.4. Cost Must Be Determinable by the Oracle

If large exports cost 10 and small exports cost 1, 10 requests cannot be treated as 10 units without inspecting payloads and server rules.

Verify callers cannot send `cost = 0`, negative quantities, or altered route spellings to cut cost illicitly. Client data may feed cost calculation, yet final cost must be server-determined and range-checked.

A request whose cost exceeds `B` will never accumulate enough tokens in a basic token bucket no matter how long it waits. The API must handle this per contract instead of reporting a finite wait time as if refill could exceed capacity.

## 8. Java Example: Exact-Arithmetic Token Bucket Model

The Java 17 snippet below is a sequential oracle for integer `B`, `r`, and cost. It is not concurrent and is not a distributed production limiter.

To preserve fractional tokens, one token equals 1,000,000,000 credits. At `r` tokens/sec over `d` nanoseconds, credited refill is `r × d`. Using `BigInteger` prevents overflow and repeated rounding drift that could mint or lose tokens.

```java
import java.math.BigInteger;

record AdmissionDecision(boolean admitted, BigInteger creditsAfter) {}

final class TokenBucketModel {
    private static final BigInteger SCALE =
            BigInteger.valueOf(1_000_000_000L);

    private final BigInteger maxCredits;
    private final BigInteger refillPerSecond;
    private BigInteger credits;
    private long lastNanos;

    TokenBucketModel(long capacity, long refillPerSecond, long initialNanos) {
        if (capacity <= 0 || refillPerSecond < 0 || initialNanos < 0) {
            throw new IllegalArgumentException("Invalid model configuration");
        }
        this.maxCredits = BigInteger.valueOf(capacity).multiply(SCALE);
        this.refillPerSecond = BigInteger.valueOf(refillPerSecond);
        this.credits = maxCredits;
        this.lastNanos = initialNanos;
    }

    AdmissionDecision decide(long nowNanos, long costUnits) {
        if (nowNanos < lastNanos || costUnits <= 0) {
            throw new IllegalArgumentException("Invalid time or cost");
        }

        long elapsedNanos = nowNanos - lastNanos;
        BigInteger refill = refillPerSecond.multiply(
                BigInteger.valueOf(elapsedNanos));
        credits = credits.add(refill).min(maxCredits);
        lastNanos = nowNanos;

        BigInteger required =
                BigInteger.valueOf(costUnits).multiply(SCALE);
        if (credits.compareTo(required) < 0) {
            return new AdmissionDecision(false, credits);
        }

        credits = credits.subtract(required);
        return new AdmissionDecision(true, credits);
    }
}
```

`nowNanos` in the model is non-negative, non-decreasing logical time, not arbitrary raw timestamps from random machines. With real clocks, an adapter must establish a clean epoch and domain.

A small verification sequence:

```text
B = 2, r = 1, initial time = 0

time 0:             cost 1 -> ADMITTED
time 0:             cost 1 -> ADMITTED
time 0:             cost 1 -> DENIED
time 500,000,000:   cost 1 -> DENIED, retains 0.5 token
time 1,000,000,000: cost 1 -> ADMITTED
time 1,000,000,000: cost 1 -> DENIED
```

This sequence catches per-refill rounding that drops fractions or over-credits. For fractional rates, discrete refill schedules, or approximate algorithms, model the exact contract rather than forcing implementations to match this snippet.

Keep the oracle independent of production's token math. If both oracle and limiter call the same buggy helper, tests simply validate the bug.

## 9. Multiple Replicas, Clocks, and State Lifecycle

### 9.1. Shared Budgets Must Not Multiply by Replica Count

For a service-wide scope, `B = 20` does not mean each replica grants 20 independently and sums them up. If three instances each hold their own full bucket, a principal can receive multiples of the shared budget.

Verify:

- The same key genuinely routes across multiple instances.
- State updates coordinate properly under contention.
- Reading tokens, checking eligibility, and subtracting cost are not split into race-prone steps that overwrite one another.
- Retries after update errors do not reset the bucket.

Pre-partitioning budgets across replicas can be valid if total grants and refills uphold the commitment. In that case, test against that allocation model rather than assuming every limiter must share one physical counter.

Sticky sessions can route a test to a single instance indefinitely. Simply configuring multiple replicas does not prove load exercised cross-instance coordination.

### 9.2. Restarts, Eviction, and TTL

Events to stress-test:

- Instance restarts right after a bucket nears exhaustion.
- Key expirations.
- Cache evictions under memory pressure.
- Shard rebalancing or state-node failover.

Forgetting state and reinitializing a full bucket too early grants extra tokens beyond policy. TTL must fit the semantics; in a basic token bucket, dropping state matches a full bucket only after enough time has elapsed to refill fully.

If the design accepts state loss and extra burst in certain failure modes, treat that as a relaxed guarantee to document, measure, and evaluate separately. Do not call such a run compliant with strict baseline limits.

### 9.3. Non-Uniform Clocks

If nodes use separate clocks to refill the same bucket, forward jumps can over-grant while backward jumps can block too long.

Tests must identify where time authority lives and how non-monotonic timestamps are handled. In distributed systems, never feed mixed-source timestamps into a single-clock model.

For fixed windows, test before, on, and after window boundaries. For token buckets, test rapid tiny refill steps, long idle gaps, and refills hitting capacity. Those checks verify algorithm correctness; load tests validate them under contention and environmental jitter.

### 9.4. Runtime Config Changes

If `B` or `r` changes dynamically, the model must specify:

- How existing tokens are preserved, capped, or converted.
- When the new config takes effect.
- Whether replicas share one policy version.
- Whether lowering limits accidentally refills buckets.

Do not use end-of-run configuration to judge earlier decisions. Record policy versions and change timestamps in traces.

## 10. State Store Failures and Fallback Mechanisms

### 10.1. Distinguish Budget Exhaustion from Inability to Decide

A state-store timeout does not mean the principal ran out of tokens. The API may return a different transient error than `429` per contract. Turning every store error into `RATE_LIMITED` obscures what the system actually decided.

Separately simulate:

- Timeout before updating state.
- Update succeeded while store response was lost.
- Partial node failure reaching state.
- Store recovery after an outage window.

Do not assume retrying a decrement is harmless. Depending on design, an attempt may require a decision ID or undetermined-outcome resolution; the oracle must reflect how that is handled.

### 10.2. Fallback Is Part of the Contract

Options include:

- Reject when admission cannot be decided.
- Wait up to a bounded deadline.
- Use an explicitly provisioned fallback budget.
- Fail open within product-accepted limits.

Each choice yields different expectations. When failing open during faults, separate bypass/fallback decisions from normal admissions and specify applicable budgets or limits. Never apply normal token-bucket math and hand-wave overruns away as "fallback."

Limits must still be observable in promised fallback modes. Per-replica local fallbacks can multiply bursts if no aggregate policy exists.

### 10.3. Never Skip Business Rules When the Limiter Fails

Even if fallback lets a request proceed, these checks must still hold:

- Caller's authorization to export the report.
- Approved data preconditions if required by business rules.
- Per-period business quotas.
- Operation state machine.
- Idempotency and atomicity of job/outbox creation.

Bypassing a rate limiter never grants new roles or cross-tenant data exports. Store-fault scenarios should mix authorized callers with requests targeting unauthorized objects.

### 10.4. Recovery Must Not Trigger Out-of-Contract Bursts

When the store returns, verify state is not overwritten by fresh full buckets or double-credited fallback budgets. Reconcile operations admitted during fallback, active workers, and actual jobs.

If the architecture cannot accurately merge fallback state, report the real guarantee bounds. Never report `PASS` against a stricter guarantee than the design can uphold.

## 11. Example Reconciliation of a Load Run

Suppose the bucket starts full with `B = 20`, `r = 5` tokens/sec, and `cost = 1`. All decisions in this example share one key over a 10-second authoritative interval. Every operation key is new; no replays occur in this run.

Upper bound on total admitted cost:

```text
20 + 5 * 10 = 70 units
```

### 11.1. Generator Numbers

| Observation | Count |
|---|---:|
| Attempts due per schedule | 500 |
| Attempts actually started | 480 |
| Attempts skipped per policy | 20 |
| HTTP 202 | 65 |
| HTTP 400 from post-limiter business validation | 1 |
| HTTP 500 | 1 |
| HTTP 429 | 411 |
| Transport errors, initial effect unknown | 2 |

Observed responses total 478; plus two transport errors equals 480 started attempts. Do not call 500 the load reaching the service, nor equate 65 `202` responses with total admissions.

### 11.2. Limiter Decisions and Effects

Authoritative data shows:

```text
ADMITTED = 68 attempts, total cost = 68
DENIED = 412 attempts
New durable jobs = 66
```

Reconciliation:

- 65 attempts receiving `202` were admitted and created 65 jobs.
- One attempt was admitted then failed business validation, creating no job.
- One attempt was admitted then errored; reconciliation confirms no job committed.
- One transport error occurred after admission and commit, creating job #66.
- The other transport error belonged to a limiter-denied attempt.
- The remaining 411 `429` responses match `DENIED` decisions.

Total admissions equal 68, not 65 or 66. Having fewer jobs than admissions aligns with the contract charging cost before business validation.

### 11.3. What Can and Cannot Be Concluded

`68 <= 70` satisfies the full-window upper bound. Still inspect initial bursts, shorter slices, scopes, costs, and job creation states. A sound final total does not rule out early over-grants offset by later over-denials.

Both transport errors were resolved, leaving zero unknowns in this example. If any remained, conclusions for that portion would stay incomplete.

At pipeline completion, verify all 66 jobs and their export effects per contract. Denied requests created no new jobs; the `500` request is deemed effectless only because evidence confirmed it, not because `500` guarantees rollback by itself.

### 11.4. Findings Tests Must Catch

| Observation | Issue |
|---|---|
| Total admitted cost = 75 in the same 10-second span | Exceeds model envelope of 70 |
| 21 cost-1 admissions in a 0.1-second span | Exceeds 20.5 units for that slice |
| Changing idempotency key refills the bucket | Limiter scope improperly caller-controlled |
| Each replica accepts 20 burst despite shared B = 20 promise | Budget multiplied per instance |
| `429` response yet a new job exists from that attempt | Admission and effect decoupled erroneously |
| Only `2xx` counted toward cost despite pre-validation charging | Oracle or accounting boundary error |
| No trace for two timeouts yet reported zero jobs created | Conclusion overreaches evidence |

## 12. Oracle for Business Data and Side Effects

### 12.1. Limiter-Rejected Requests

For new operations, confirm there are zero:

- New export jobs.
- New export-request outbox entries.
- Changes to business quotas, approval states, or domain objects.
- Export commands dispatched to workers/external systems by that attempt.

Audit logs and limiter state may evolve over time/policy. Compare only relevant business projections rather than asserting the entire database stayed immutable.

If a replay receives `429` after an earlier successful attempt, the old job still exists. The oracle must verify **no additional effect was created**, not assert the operation never had a job.

### 12.2. Admitted Requests

Admission merely lets a request proceed; it does not prove the request is authorized to create effects.

On unauthorized or invalid-state requests, verify proper business rejections and zero unauthorized jobs, even when tokens were deducted per contract.

On valid requests, verify jobs reference the right report, tenant, principal, and approved data. Under retries or event redeliveries, verify one business effect per operation rather than requiring single network calls across all architectures.

### 12.3. Read Points and Completion

Read authoritative sources post-commit; avoid stale caches or lagging replicas. For background workers, track operation/correlation IDs and wait for terminal conditions within a deadline.

Do not simply sleep a fixed duration before snapshotting. If in-flight server requests may still be running, a snapshot cannot rule out late side effects.

Job, outbox, and export-output tables can have one-to-many relationships. Reconcile each set before aggregating; joining directly and running `COUNT` can multiply rows and introduce oracle bugs.

## 13. Metrics, Traces, and Interpreting Results

### 13.1. Metric Groups to Separate

| Group | Example Metrics | Meaning |
|---|---|---|
| Generator | Scheduled, started, not started, scheduler lag | Did actual load match the plan? |
| Admission | Allowed cost, denied, bypass, decision latency | What did the limiter policy actually do? |
| HTTP | Latency by status/business code, transport errors | What did callers observe? |
| Scope | Fixture principal/tenant groups, policy version | Any scope or config mix-ups? |
| State store | Latency, timeouts, conflicts, evictions | Where are bottlenecks and faults? |
| Business | New jobs, replays, auth denials, quotas | What effects did admissions produce? |
| Pipeline | Queue depth, lag, completion duration | Can downstream keep up with admitted work? |
| Correctness | Envelope breaches, jobs from denials, remaining unknowns | Which guarantees broke or lack evidence? |

Never lump fast `429` latencies with job-creation paths and declare p95 healthy. Separate at least successful admissions, denials, store errors, and admitted-then-failed requests.

### 13.2. Throughput Has Multiple Denominators

```text
request throughput: attempts with outcomes per measurement interval
admission throughput: total cost admitted per measurement interval
business throughput: new valid committed jobs per measurement interval
completion throughput: valid completed jobs per measurement interval
```

State the interval and units clearly. Cost/sec differs from requests/sec; completed jobs/sec differs from admitted requests.

If a workload sends many replays, high request throughput with few new jobs can be right. If a workload sends valid new operations and most are throttled, inspect admission throughput and serving targets rather than mistaking few jobs for good deduplication.

### 13.3. Do Not Let Observability Skew Measurements

Trace enough to reconcile attempts, key scope, cost, policy version, decisions, and operations. However, synchronously logging full payloads on every request can alter load dramatically.

Test observability needs to know:

- Whether decision events are complete or sampled.
- Whether logs can drop records under overload.
- Whether event counts reconcile against source counters.
- Which authority supplies timestamps and event ordering.

Keep auth tokens and secrets out of logs. Use fixture aliases; do not turn every idempotency key or `attemptId` into unbounded metric labels. Investigative IDs belong in appropriate traces.

### 13.4. Separate Holding Limits from Serving Functionality

These three statements are not equivalent:

- No evidence of over-granting tokens.
- Every decision matched the algorithm and config.
- The system served the workload within performance requirements.

An overly aggressive limiter can satisfy the first yet fail the second. An accurate limiter can still introduce high latency or non-draining queues, failing the third.

Latency thresholds, technical error rates, recovery times, and minimum throughput must be grounded in actual system requirements. Never extrapolate SLOs from `B = 20, r = 5` in this lesson.

## 14. Step-by-Step Test Execution Workflow

### Step 1: Document the Contract and Scope Under Test

Record algorithm, scope, cost, initial state, limiter placement, store-failure policy, and other limiting layers. Lock which oracle checks exact algorithm math versus envelope and effects.

For approximate limits or per-replica budgets, specify error margins and conditions upfront. Never invent exceptions afterward just to turn actual data into `PASS`.

### Step 2: Prepare Isolated Fixtures and Baseline

Create well-sourced principals, reports, and operation keys. Verify control requests at low load. Confirm buckets truly start in expected state and traces reflect intended costs/scopes.

### Step 3: Run Controllable-Clock Algorithm Tests

Test initial bursts, fractional tokens, long idle spans, costs near capacity, costs exceeding capacity, window boundaries, or equivalent properties.

These small tests separate formula bugs from bugs appearing only under distribution or overload.

### Step 4: Run Workloads Across the Matrix

Run targeted groups separately: single hot key, multiple principals, multiple tenants, same idempotency key, rotating keys, and multiple replicas.

Preserve generator config, workload, seeds if used, and actual achieved load per run. A data-plan seed reproduces plans, not scheduler timing or distributed races.

### Step 5: Inject Faults in Separate Scenarios

Induce state-store slowness/timeouts, restarts, or expirations as fixtures allow. Verify fallbacks alongside remaining business rules. Avoid mixing uncontrolled changes that obscure which mechanism drove admission.

### Step 6: Stop Generation, Reconcile, and Verify Recovery

Collect client tasks, look up unknown operations, identify still-running server tasks, and wait for the pipeline per deadline. Capture authoritative snapshots at an appropriate consistency level.

Post-overload, probe with an eligible workload to confirm the limiter refills and the service creates new work again. Seeing `429` counts drop is insufficient if subsequent requests all fail authorization or quota.

### Step 7: Report Separate Conclusions

```text
Scenario and environment:
Algorithm / capacity or window / refill / cost:
Key scope / policy version / replica count:
Initial state / clock authority:
Failure policy and activated fallback:

Scheduled / started / not started:
HTTP outcomes / transport failures:
Admission count and total cost:
Denied / bypass / unknown:
Latency by group:
New jobs / replays / final effects:

Algorithm correctness: PASS / FAIL / INCONCLUSIVE
Business invariants: PASS / FAIL / INCONCLUSIVE
Performance: PASS / FAIL / NOT_EVALUATED
Recovery: PASS / FAIL / INCONCLUSIVE
Traces, snapshots, and evidence limits:
```

If actual load fell short of target, you may evaluate correctness within the observed scope while leaving target-load performance `NOT_EVALUATED`. If unknown operations remain, do not claim zero side effects were proven.

### Step 8: Shrink Failures into Regressions

For example, a multi-replica over-grant bug can shrink to `B = 1, r = 0` with two instances handling one key in a controlled fixture. Then add an appropriate coordinated race test.

Preserve the business counterexample and initial state. Do not merely save RPS charts and re-run full load until one run happens to turn green.

## 15. Hands-On Exercise

Build a fixture for the report export endpoint:

- Two principals `A`, `B` in `T1` and one principal `C` in `T2`.
- One authorized report per user, plus one report `A` is not authorized to access.
- Per-principal/operation token bucket with `B = 2, r = 1`.
- Job/outbox adapter queryable by operation.

Execute in order:

1. With a controlled clock, send three cost-1 attempts at the same instant; expect two admissions and one denial.
2. Advance 0.5 seconds, try one more attempt; expect denial since less than one token accrued.
3. Advance to 1 second from start, try again; expect exactly one admission.
4. Have `A` send a burst; verify `B` and `C`'s buckets keep operating within their defined scopes.
5. Rotate idempotency keys continuously under the same principal; verify the bucket does not refresh.
6. Resend the same operation after tokens accrue; verify attempt accounting while creating no second job.
7. Target the report `A` is unauthorized for; admission if any must not grant export access.
8. Run the same key across two instances; reconcile total cost against the shared budget.
9. Induce state-store timeouts; verify fallback behavior and classification of undetermined outcomes.
10. Stop peak load, wait for refill/recovery, and verify fresh valid requests succeed.

After the small tests, ramp real-time workloads with an explicit load model. Add variable costs if the endpoint supports them.

For each run, submit:

- Contract and initial bucket state.
- Planned and actual achieved load.
- Admission/denial traces and HTTP outcome groups.
- Reconciliation of operations/jobs/outbox/effects.
- Applied oracles and conclusions lacking sufficient evidence.

Extension: in an isolated buggy build, let each replica initialize its own full bucket. Prove tests catch the shared-budget overrun, shrink the counterexample, and restore the proper coordination mechanism.

## 16. Completion Checklist

- [ ] Algorithm, scope, cost, and admission boundary are defined.
- [ ] Initial bucket state is known and never unintentionally shared across runs.
- [ ] Oracle matches the algorithm; token-bucket envelopes are not applied to fixed windows.
- [ ] Both over-grants and false denials are tested, not only upper bounds.
- [ ] Clocks and refills are computed accurately; overflow and rounding drift are avoided in oracles.
- [ ] Real-time bursts account for refill rather than assuming zero elapsed time.
- [ ] Scheduled load, started load, and load reaching the limiter are separated.
- [ ] Admission decisions and total cost are not inferred solely from HTTP 2xx.
- [ ] Callers cannot swap tenant, headers, or idempotency keys to get a fresh bucket illicitly.
- [ ] Multi-principal, multi-tenant, and multi-replica behaviors are tested per commitment.
- [ ] Restarts, TTLs, evictions, and state-store faults have clear oracles/policies.
- [ ] Fallbacks never skip authorization, approvals, quotas, state machines, or idempotency.
- [ ] Limiter-denied requests create no new business effects.
- [ ] Admitted requests still undergo full business checks.
- [ ] Retries have budgets; timeouts are reconciled instead of counted as denials.
- [ ] Reports separate algorithm correctness, business invariants, performance, and recovery.

Rate limiter load delivers value when it proves budgets go to the right subjects, at the right rate, and for the right cost, while admitted work still obeys all business rules. A system may shed excess traffic per contract, yet must never use rate limiting to mask budget overruns, side effects from blocked requests, or bypassed object-level authorization.
