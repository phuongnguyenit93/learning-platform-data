# Race Condition Test — Testing Concurrency Flaws in Business Logic

## 1. Objectives of the Lesson

A system may correctly block invalid requests when executed sequentially yet still violate business rules when two requests are processed concurrently. For example, two fund holds both read the same remaining limit, two order placements both see no existing order, or a content modification slips in between approval verification and approval usage.

A **race condition test** intentionally exercises concurrent execution schedules to find outcomes that violate business rules. In security testing, what must be proven is that a caller cannot exploit timing or repeated operations to produce unauthorized effects, exceed limits, or bypass mandatory steps.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, connecting concurrency testing with business invariants, state machines, object-level permissions, transactions, and idempotency. Examples target controlled test environments, with data and integrations prepared for observation, reproduction, and cleanup.

After this lesson, you will be able to:

- Select concurrency scenarios based on the rules needing protection, rather than merely flooding requests.
- Distinguish check-then-act flaws, lost updates, write skew, and stale-data usage.
- Control start timing or interleaving points without introducing self-inflicted deadlocks.
- Verify responses, committed state, and external effects.
- Turn hard-to-reproduce concurrency bugs into regression tests with clear evidence.

## 2. What Is a Race Condition in Business Logic Security?

A race condition occurs when the correctness of behavior depends on an inadequately controlled execution order. Not every different ordering is a bug: two valid requests may be processed in multiple orders as long as the recorded outcomes still comply with policy.

Consider an available limit of `1000000 VND`, with two requests A and B each needing to hold `700000 VND`:

```text
A: reads available = 1000000
B: reads available = 1000000
A: checks 700000 <= 1000000 -> pass
B: checks 700000 <= 1000000 -> pass
A: writes a hold of 700000
B: writes a hold of 700000
```

Each individual check looks correct, yet the total held is `1400000 VND`, exceeding the limit. An abuser does not need to send malformed amounts; they only need valid requests to overlap at an advantageous moment.

A race condition can occur across threads, requests, multiple instances, asynchronous workers, or between internal systems and external services. Fixing it with an in-memory lock inside a single instance does not automatically protect other instances.

## 3. Starting from Invariants and Allowed Outcomes

### 3.1. Writing measurable conditions

Typical invariants include:

- Total active holds do not exceed the granted limit.
- Each dossier creates at most one order within policy scope.
- Each identified charge operation creates at most one corresponding effect.
- Refunds do not exceed the transaction's remaining refundable amount.
- Orders are created only from revisions meeting approval conditions.
- Single-use promo codes are not successfully applied twice outside policy.
- Principals satisfy object-level permissions at the policy-defined decision point.

Statements must be scoped. A system allowing multi-batch ordering should not be tested under the assumption "one dossier has only one order" if that is not the real rule.

### 3.2. Separating safety from liveness

In the limit example, the safety property is that both `700000 VND` holds cannot succeed. However, a system that rejects all requests also satisfies that condition.

In a fault-free environment where both requests have valid permissions and data, the concurrency mechanism must ultimately allow valid work to progress per contract. For this fixture, the expectation may be one hold succeeding, one being rejected or handled as a conflict, and the final available balance being `300000 VND`.

If the contract allows returning a conflict requiring a client retry, the test must describe the retry step and the preserved operation identifier. Never turn transient technical errors or indeterminate outcomes into a final business result just for ease of counting.

## 4. Identifying Concurrency Patterns to Test

| Bug Pattern | Illustrative Scenario | What to Observe |
|---|---|---|
| Check-then-act | Two requests both see no order exists and both create one | Committed order count and business identifiers |
| Lost update | Two requests read the same balance and both write new values | Does the transaction ledger match the balance? |
| Write skew | Two transactions modify different records yet break an aggregate limit | Aggregate across the entire invariant scope |
| Change between check and use | Dossier is edited after checking an approved revision | Were the actually ordered contents approved? |
| State-transition contention | Cancelling and ordering the same dossier | Are history and final state valid per state machine? |
| Distributed duplicate processing | Two workers both pick up one operation | Logical effect count inside and outside the system |
| Stale worker resuming after recovery | Lease expires, new worker takes over, old worker resumes | Does the worker that lost ownership create extra effects? |

Never inspect only a single final data cell. In a lost-update bug, the balance may remain non-negative while the ledger has recorded two disbursements. The economic invariant is broken even though a `balance >= 0` check still passes.

## 5. Writing a Specification for a Race Condition Test

A scenario should specify:

1. The targeted rule and the abuser's objective.
2. Principals, organizational scope, and required permissions.
3. Committed initial data.
4. Two or more competing actions.
5. The interleaving window to create or observe.
6. Allowed and prohibited final outcomes.
7. Effects to verify, along with the observation endpoint.
8. How waiting points are released and how test timeouts are handled.

Shortened specification example:

```yaml
scenario: concurrent-reservations-cannot-exceed-budget
invariant: Total active holds must not exceed 1000000 VND
initialState:
  available: 1000000
  currency: VND
  activeReservations: 0
actions:
  - operation: reserve-A
    amount: 700000
  - operation: reserve-B
    amount: 700000
interleavingGoal: Two requests compete on the same limit
expectedFinalState:
  successfulReservations: 1
  reservedTotal: 700000
  available: 300000
forbidden:
  - Both holds succeeding
  - Hold ledger mismatching available limit
```

This is a descriptive example inside the lesson, not a requirement to create an extra file. Preconditions also include both requests having valid permissions, no other active transactions, and no independent rejection reasons. Without these preconditions, the test might pass simply because one request was blocked before reaching the contention zone.

## 6. Preparing an Environment for Meaningful Evidence

### 6.1. Using a sufficiently representative data store

Testing uniqueness constraints, locking, isolation levels, or update conflicts requires a database with relevant characteristics matching the deployment being protected. A mock repository can test branching logic, yet it cannot prove two real transactions will arbitrate properly.

Record key test-environment settings: database type, isolation level used, data constraints, instance count, worker execution mode, and retry mechanism. It need not mirror all of production, yet the properties governing concurrency outcomes must be accurately represented.

### 6.2. Separating request transactions and contexts

The two actions must genuinely be able to execute concurrently. If they share an outer transaction or a serialized connection, the test may never reach the target bug.

Commit initial data before sending requests. When observing afterward, read back using an appropriate context to see committed data instead of stale objects sitting in an old session's cache.

For direct service calls from test threads, thread-bound security contexts may not propagate automatically. Explicitly configure the principal for each action or invoke via the API using separately authenticated clients. Never let lost authentication context reject both requests and create the illusion that race protection is working.

### 6.3. Controlling noise factors

Create dedicated data per run; do not share a wallet or promo code with other tests. If rate limiting, anti-automation, or external integration errors are present, identify them so they are not mistaken for invariant protection.

A request blocked by a rate limit may be valid system behavior, yet it does not prove the limit-holding transaction is safe. Evidence must pinpoint the mechanism and rule actually verified.

## 7. Controlling Start Timing and Interleaving Points

### 7.1. Near-simultaneous start

An entry barrier holding two tasks ready and releasing them together increases the chance of contention. This fits integration testing, yet it does not guarantee both requests read the same data before writing: the OS, server, or database can still serialize them.

Running multiple rounds with isolated data helps explore more execution schedules. Still, a large iteration count does not substitute for proof that the sensitive window was reached.

### 7.2. Controlling the check-then-act window

In a test environment, you can add control points at key boundaries—for example, after reading data but before attempting an update. The harness lets the other request advance to a specific milestone before releasing the first request.

```text
Request A: reads condition -> signals control point reached -> pauses
Request B: executes chosen competing step
Test harness: observes required milestone -> releases A
Request A: resumes update
Test harness: awaits results, reads committed data and effects
```

Control points must be time-bounded, released on test failure, and active only in test environments. They must never alter business decisions or bypass locks to force a bug.

### 7.3. Avoiding test-induced deadlocks

If A already holds a lock that B needs, you cannot require B to pass through that lock before releasing A. Such a barrier will hang a correct implementation.

When proper protection makes B wait, the test harness should detect the expected waiting state or place the milestone before B acquires the lock, then let A complete. The goal is to test real arbitration, not force every request past a point that a correct implementation intentionally serializes.

Never leave test synchronization points in production or expose controls for them to users. Control points should be confined to appropriate test configuration and surfaces.

## 8. Java Example: Two-Task Coordinator

The Java snippet below illustrates starting two tasks near-simultaneously under a shared timeout. The code uses standard Java types; imports are omitted. Both tasks must return non-`null` results, and the timeout should be a reasonable duration for the test.

```java
static <T> List<T> startTogether(
        Callable<T> left,
        Callable<T> right,
        Duration timeout) throws Exception {

    if (timeout.isZero() || timeout.isNegative()) {
        throw new IllegalArgumentException("timeout must be positive");
    }

    long deadline = System.nanoTime() + timeout.toNanos();
    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<T>> tasks = new ArrayList<>();

    try {
        for (Callable<T> action : List.of(left, right)) {
            tasks.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(remaining(deadline), TimeUnit.NANOSECONDS)) {
                    throw new TimeoutException("start gate timed out");
                }
                return action.call();
            }));
        }

        if (!ready.await(remaining(deadline), TimeUnit.NANOSECONDS)) {
            throw new TimeoutException("workers were not ready");
        }
        start.countDown();

        T a = tasks.get(0).get(remaining(deadline), TimeUnit.NANOSECONDS);
        T b = tasks.get(1).get(remaining(deadline), TimeUnit.NANOSECONDS);
        return List.of(a, b);
    } finally {
        start.countDown();
        for (Future<T> task : tasks) {
            task.cancel(true);
        }
        pool.shutdownNow();
    }
}

static long remaining(long deadline) throws TimeoutException {
    long nanos = deadline - System.nanoTime();
    if (nanos <= 0) {
        throw new TimeoutException("race test deadline exceeded");
    }
    return nanos;
}
```

The barrier in the example sits before the business call, so it does not deliberately hold database locks while waiting for another request. It helps create input contention; reproducing a specific interleaving schedule may still require additional control points.

`cancel(true)` and `shutdownNow()` only request local task interruption. They do not guarantee remote requests have stopped or server transactions have rolled back. HTTP clients, database statements, and control points need their own appropriate timeouts; when a test fails, identify in-flight operations before concluding state and cleaning up data.

Never swallow task exceptions. If one side dies from a fixture error or lost authentication, the remaining outcome proves nothing about arbitrating two valid business requests.

## 9. Over-Limit Scenario: Verifying Multiple Layers of Evidence

With a `1000000 VND` fixture and two `700000 VND` holds, the test structure can be written in pseudocode:

```text
given:
  committed limit, available 1000000 VND
  two distinct requests, each holding 700000 VND
  both have valid permissions and data

when:
  submit both requests through the simultaneous-start coordinator
  handle conflicts or look up outcomes per contract
  wait for related operations to finish within timeout

then:
  exactly one hold is finally accepted
  total active holds = 700000 VND
  available = 300000 VND
  total holds + available = 1000000 VND
  zero side effects for the rejected hold
```

The oracle should derive amounts from fixture data and policy, rather than calling the suspected buggy production function to compute expected values.

### 9.1. An outcome that fools weak tests

Suppose both A and B read `1000000`, both write available as `300000`, and each creates a `700000` hold row. Then:

```text
final available = 300000 VND
hold ledger has 2 rows, total = 1400000 VND
available + total held = 1700000 VND
```

A test checking only that available is non-negative will pass. A test verifying both the ledger and conservation equations will catch the inconsistent data.

### 9.2. Write skew across multiple objects

If a limit is shared across multiple dossiers, locking only individual dossiers may fail to protect the aggregate limit. Use two different dossiers consuming the same limit scope. Two transactions do not touch the same dossier row yet can still jointly violate the aggregate rule.

This test distinguishes protecting one record from protecting the true invariant scope. Implementations may use conditional updates on the limit, appropriate locks, or corresponding isolation levels; tests must prove the outcome rather than merely asserting that a lock call was invoked.

## 10. Contention Scenarios with Approvals and State Machines

### 10.1. Editing contents during order placement

Precondition: revision 7 is approved, and changing quantity requires re-approval. Two competing actions:

- A places an order based on revision 7.
- B updates quantity, creating revision 8.

Permissible outcomes depend on the business model. For instance, the system might create the order from the approved revision 7 snapshot while treating revision 8 as a new unapplied edit for that order. Or the system might reject order placement upon detecting the revision changed.

What is prohibited is creating an order with revision 8 contents while using an approval granted solely for revision 7. Therefore, inspect the actual order contents, referenced revision, and linked approval—not merely the `APPROVED` status on the dossier.

### 10.2. Cancelling and ordering simultaneously

Determine valid state transitions upfront. If placing an order and then cancelling it is an allowed sequence, both requests succeeding does not by itself prove a bug. If policy forbids cancelling after ordering, the outcome must reflect that.

One evaluation method is checking whether the outcome is compatible with a valid sequential execution order per contract. For overlapping requests, do not enforce a single fixed order if the system makes no guarantee of that order.

### 10.3. Revoking permissions or changing ownership

Let a request start with valid permissions, then change permissions or object scope at a controlled moment. Explicitly state the permission effective-time policy: checked at acceptance, at commit, or at another decision point, along with any permitted revocation propagation lag.

Do not assume every permission revocation in an external system takes instantaneous effect inside an already-running transaction. Tests must compare against real commitments while checking for paths that use stale permissions longer than allowed or skip object checks after scope changes.

## 11. Contention Scenarios with Idempotency and External Services

### 11.1. Same key and same contents

Send two requests with the same operation identity simultaneously. If the implementation simply does "lookup not found then insert," both may enter processing together.

Expectations must include: the key binds to one logical operation, contents are not overwritten, and at most one corresponding business effect occurs. One request may receive in-progress or need to poll later depending on contract; do not force both responses to be byte-for-byte identical.

### 11.2. Different keys for the same capped effect

Test two different keys on the same billing cycle or dossier restricted to one order. If you only test the same key, the test suite may miss the simple abuse of rotating the key to create a second transaction.

This is object-scoped invariant protection complementing idempotency. For domains allowing multiple independent operations with identical contents, include a control confirming the system does not deduplicate too broadly and drop valid operations.

### 11.3. Contention between workers and recovery

Create a scenario where worker A stalls, its processing lease expires, worker B takes over, and then A resumes. Check whether current ownership enforcement prevents A from producing unauthorized effects.

Lease expiration does not mean the old process is dead. Preventing effects from a stale worker may require conditional updates, processing generations/fencing tokens, or checks at the effect-emission point, depending on design.

### 11.4. Do not confuse call count with effect count

A payment service with deduplication may be called multiple times yet create only one charge. Conversely, a single internal record can still accompany two external charges if the integration boundary is flawed.

Use an external simulator capable of recording operation identifiers, call histories, outcomes, and accepted effects. Never infer protection against double-charging solely from internal transactions or row counts in an idempotency table.

## 12. Fault Injection and Observing Terminal Outcomes

Race conditions often surface more clearly when combining concurrency with faults at critical boundaries:

| Fault Point | Concurrency Variant | Expected Behavior to Verify |
|---|---|---|
| After check, before update | Another request changes the same condition | Do not use stale condition to create out-of-policy effect |
| After partial write, before commit | Another request waits or retries | Uncommitted portion leaves no half-baked business data |
| After commit, before response | Client replays due to timeout | Recognize existing effect, create no duplicate |
| After external effect, before saving result | Another worker takes over | Reconcile or continue with same external ID per contract |
| During message redelivery | Two consumers process the same event | Do not double-apply business effects |

Client-side timeout is evidence that no response was received, not evidence that the server failed. After a timeout, query operation state per contract and continue observing rather than immediately submitting a new transaction with a different identifier.

For pure database transactions, read state after commit or rollback. With external services, local database rollback does not automatically undo external effects; tests must track unknown states, reconciliation, or compensation provided by the design.

For asynchronous processing, define the observation endpoint: operations have reached terminal state and related messages have been processed in the test environment. Wait under a bounded condition. A single check seeing "no duplicate transaction yet" immediately after the response is insufficient if a worker can still create it later.

## 13. Gathering Evidence and Assessing Confidence

### 13.1. Evidence to include

- Scenario ID and appropriately redacted input data.
- Test principals, permission scopes, and affected objects.
- Request, operation, transaction, or event identifiers if provided by the system.
- Timestamps of invocation, responses, and control-point crossings.
- Outcome of each action and final committed state.
- Ledger rows, logical events, and related external effects.
- Database errors, timeouts, retries, and operations still in indeterminate states.

Do not record tokens, passwords, or full sensitive payloads in reports. Excessive logging inside contention zones can also alter execution schedules; pick diagnostic milestones without unintentionally serializing operations.

### 13.2. Inspecting history, not just success counts

Two successful responses can be valid for two sequential permitted state transitions. An error response can also mask a committed effect. Therefore, correlate responses with operation identifiers and actual business data.

For histories serializable per specification, find an ordering satisfying contract constraints. An action finishing before another begins has a clearer temporal relationship than two overlapping actions. Do not sort solely by client response-receipt time and treat that as commit order.

### 13.3. One clean run is not absolute proof

Concurrent input tests may miss the bad schedule in the current run. Record iteration counts, schedules or seeds used, and controlled execution windows. When higher confidence is needed, improve control points and oracles before merely increasing request counts.

A test that deterministically reproduces a dangerous schedule yields strong evidence for that schedule, yet still does not cover every schedule or deployment. Combining testing with data constraints, transaction design, and invariant reviews gives a fuller evaluation.

## 14. Testing Approaches Prone to False Conclusions

| Practice | Why the Conclusion Is Weak | How to Improve |
|---|---|---|
| Sending sequentially only | Creates no overlap window | Use independent tasks and appropriate timing control |
| Using `sleep` as sync proof | Unknown how far requests progressed | Wait on meaningful milestones with deadlines |
| Looking only at HTTP codes | Misses committed or in-flight effects | Read state, ledgers, and related integrations |
| Sharing an outer transaction | Can mask real commit and locking behavior | Separate request boundaries, commit fixtures first |
| Checking only non-negative balance | Can miss lost updates or double-posted ledgers | Check aggregates and conservation equations |
| All requests blocked upfront | Business arbitration never tested | Include valid controls and confirm reaching target zone |
| Placing barrier behind shared lock | Test induces deadlock itself | Place milestone before lock or coordinate on expected wait |
| Swallowing exceptions or ignoring timeouts | Turns indeterminate results into passes | Fail with evidence and trace in-flight operations |
| Counting only external service calls | Fails to distinguish retries from duplicate effects | Observe identifiers and accepted effects |
| In-memory single-instance lock tested on one instance | Does not represent distributed actors | Add multiple instances or workers if part of deployment |

A flaky test must be fixed by clarifying data, timeouts, and execution schedules. Retrying until green or skipping the entire concurrency suite can hide the exact risk the suite was built to uncover.

## 15. Organizing Execution and Converting Bugs to Regressions

Place state, approval, and pricing rules at appropriate fast test layers. Place database constraints, transactions, and contention at integration tests where they can be observed. Select key end-to-end flows for retries, multiple instances, and critical external effects.

For each discovered race bug:

1. Minimize to the smallest number of actions causing the violation, usually starting with two actions.
2. Preserve shared resources, locks, or invariant scopes accurately.
3. Reproduce the interleaving schedule via suitable control points when possible.
4. Derive expectations from policy and fixture data independent of the buggy code.
5. Fix the protection mechanism, then re-run the reproduction case and related controls.
6. Keep the regression case in the appropriate suite; add extended schedules or seeds when helpful.

Never adjust a test to accept current behavior just because the system is "sometimes like that." If policy genuinely changes, update invariants, state tables, and related expectations together.

When cleaning up after failures, do not delete fixtures while remote requests are still running. First identify or isolate active operations per environment design, then clean up by test-run identifiers. This prevents data reappearing or subsequent tests being polluted by leftover workers from a previous run.

## 16. Checklist for Race Condition Tests

- Clearly stated the invariant and business consequences if violated.
- Identified competing actions and shared resources creating contention.
- Provided valid data and permissions for each action when run individually.
- Committed fixtures and separated transaction contexts as needed.
- Selected an overlap strategy with timeouts and control-point release paths.
- Avoided test-induced deadlocks behind barriers.
- Defined allowed outcomes per state machine and API contract.
- Verified effect counts, total values, and committed state.
- Observed external services or async processing when involved in effects.
- Distinguished timeouts, conflicts, business rejections, and terminal success.
- Captured execution milestones and reproduction data without leaking secrets.
- Planned handling of in-flight operations and cleanup after test failures.

A race condition test is valuable when it produces meaningful contention schedules and proves final effects still comply with business rules. Request volume is merely the setup; decisive evidence lies in committed state, valid history, and real effects across the entire protected scope.
