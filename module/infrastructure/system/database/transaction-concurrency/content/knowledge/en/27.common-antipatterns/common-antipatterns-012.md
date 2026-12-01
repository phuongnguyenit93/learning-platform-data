# Concluding There Are No Concurrency Bugs Because Load Testing Found None

A system can run thousands of requests in a load test without recording a deadlock, lost update, or corrupted data. That result is a positive signal, but it is not enough to conclude the system has no concurrency bugs.

Concurrency bugs often depend on a specific combination of data state, statement ordering, transaction interleaving, isolation level, execution plan, commit timing, and resource state. A load test generates only a subset of possible schedules over a finite window. If a rare failure schedule never occurs during that run, the system can pass the test even while the bug still exists.

For example, two transactions deadlock only when one locks account A then account B, while the other locks B then A. If the test always submits requests in the same order or the test data never creates two opposing transfers, the deadlock will not appear. Similarly, write skew occurs only when two transactions both read an invariant before each updates a different row. High load that fails to produce the right read/write schedule can still miss the bug.

Therefore, distinguish **observing no errors in a test suite** from **having strong evidence that invariants are protected across allowed execution schedules**. This article explains the limits of load testing, how to design deliberate concurrency tests, and how to build more reliable evidence.

## 1. Seeing no errors does not mean there are no bugs

A load test returning all HTTP 200 responses with zero exceptions only proves that requests completed under the execution schedules that happened during that run. It does not prove every valid interleaving is safe.

Distinguish three outcomes:

| Observed outcome | What can be concluded | What cannot yet be concluded |
|---|---|---|
| No exceptions in test | Observed runs did not raise logged exceptions | No corrupted data or race conditions |
| No deadlocks seen in test | Deadlocks did not occur in the generated test schedules | Deadlocks are impossible under different load or data |
| Final queries return valid data | Post-test checked state satisfies the asserted conditions | Every invariant held throughout execution and across all schedules |
| All requests succeeded | The application returned no errors for submitted requests | No lost updates, duplicate effects, or silent overwrites |
| Long load run without errors | No errors observed during that window | Zero bug probability or proven system correctness |

Some concurrency bugs never cause a request to fail. A lost update can happen while both UPDATEs succeed. A duplicate-order request can return HTTP 201 normally. A payment can be processed twice after a timeout without any exception in the calling service. If tests only count HTTP codes and exceptions, these bugs go undetected.

## 2. Concurrency bugs depend on execution schedules

An execution schedule is the interleaved order of operations across multiple transactions. The exact same set of statements can yield different outcomes when the interleaving changes.

Example of two transactions both reading and writing a balance:

~~~text
Initial state: balance = 1000

Schedule 1:
  A: reads 1000
  A: computes 1100
  A: writes 1100
  A: commits
  B: reads 1100
  B: computes 1300
  B: writes 1300
  B: commits
  Result: 1300

Schedule 2:
  A: reads 1000
  B: reads 1000
  A: computes 1100
  B: computes 1200
  A: writes 1100
  A: commits
  B: writes 1200
  B: commits
  Result: 1200 (lost update)
~~~

Both schedules run the same two requests. Only the interleaving between reads and writes differs. If a test finishes request A before starting B, it observes only Schedule 1 and misses Schedule 2.

### Factors that alter schedules

- OS scheduler and thread dispatch timing.
- CPU cores, worker counts, and contention levels.
- Whether the connection pool has spare connections or requests are queuing.
- Network latency between application and database.
- Cache hits/misses, page reads, and I/O.
- Execution plans, indexes, and actual row counts.
- Lock waits, timeouts, and transaction commit timing.
- GC pauses, context switches, and thread suspensions.
- Retries, backoff, and downstream service latencies.
- Input data and initial state.

Small changes in data or execution plans can alter lock acquisition order. Thus, a bug absent on a developer machine can appear in production when tables are larger, indexes differ, pools are busier, or network latency rises.

## 3. Why increasing request count does not necessarily increase schedule coverage

Load tests usually scale up concurrent requests, throughput, or duration. Those metrics help measure system capacity, yet request counts do not directly tell you how many critical schedules were exercised.

Examples:

- One million read-only requests do not test contending write paths.
- A hundred thousand requests updating distinct IDs create no same-row contention.
- Many order-creation requests using distinct SKUs do not test unique-key races.
- Heavy load routed through a tiny connection pool with one active worker can accidentally serialize operations.
- A test starting with huge initial inventory never exercises stock near 0 or caps near their ceiling.
- A test lacking operations that reverse resource order may never trigger deadlocks.

Hence, measure **state and interleaving coverage**, not just requests per second.

### Example of the probability of missing a rare bug

Suppose a bug occurs with probability `p` on each independent, identically distributed trial. The probability of never observing the bug across `n` trials is:

~~~text
P(no error observed) = (1 - p)^n
P(observed at least once) = 1 - (1 - p)^n
~~~

If the failure probability per trial is 0.001% (`p = 0.00001`), after 10,000 trials:

~~~text
P(no error observed) = (1 - 0.00001)^10000 ≈ 90.5%
P(error observed) ≈ 9.5%
~~~

Even across 100,000 runs:

~~~text
P(no error observed) = (1 - 0.00001)^100000 ≈ 36.8%
P(error observed) ≈ 63.2%
~~~

Thus, a test can run many times and still have a substantial chance of missing a rare bug. This calculation is only an illustrative model: real runs are typically neither independent nor identically distributed. When a failure schedule depends on specific data or ordering, a fixed-probability assumption may not hold.

The key point is that run count does not turn a probabilistic experiment into absolute proof.

## 4. Define invariants before evaluating tests

A test catches only what it asserts. If it asserts only that the API returned 200, it can miss corrupted data states.

Before writing tests, express business invariants as verifiable conditions:

| Business domain | Verifiable invariant |
|---|---|
| Inventory | For every product/warehouse, quantity is non-negative and total sold quantity never exceeds available stock |
| Money transfer | Total balance is conserved, accounts remain non-negative, and each transfer applies exactly once |
| User email | No two accounts within the same tenant scope share the same email |
| Room booking | No two active bookings for the same room have overlapping time intervals |
| On-call schedule | Each department always has at least one doctor on call during mandatory hours |
| Job processing | A job never records two business outcomes for the same logical execution |
| Payment | An order is never charged multiple times for the same payment intent |

After the test, query the database to check invariants. Do not check only exception counts or response statuses.

### Check final state and emitted effects

Some invariants require inspecting business tables, ledgers, events/outboxes, or idempotency tables:

- Is final inventory negative?
- Does total confirmed orders exceed successful reservations?
- Do total debits equal total credits?
- Are there duplicate payment keys?
- Are there published events whose corresponding business records do not exist?
- Are there jobs marked DONE with no recorded outcome?

If the system uses read replicas or asynchronous read models, verification queries must read from the authoritative source or wait for a defined synchronization condition. Reading a lagging replica and concluding data is wrong can cause false positives; conversely, reading only a cache can mask errors in the primary database.

## 5. Distinguishing load, stress, soak, and concurrency-schedule testing

Different test types serve different purposes:

| Test type | Primary goal | Can detect | Does not automatically prove |
|---|---|---|---|
| Load test | How the system handles expected load for latency/throughput | Pool exhaustion, timeouts, deadlocks, or wrong data if asserted | That all concurrent schedules are safe |
| Stress test | Behavior beyond design capacity | Queue buildup, starvation, timeout cascades, failures under resource exhaustion | Correctness across all states |
| Soak test | Behavior under sustained load | Leaks, hung transactions, gradual pool exhaustion, job backlogs | Rare bugs tied to a specific schedule |
| Spike test | Reaction to sudden load surges | Retry storms, initialization races, pool ramp-up issues | Every transaction interleaving |
| Deterministic concurrency test | Forces a specific schedule to test a race | Lost updates, write skew, deadlocks, stale claims | All possible schedules |
| Property-based/stateful test | Checks invariants across many operation sequences | Combinations of operations and states hard to devise manually | All states if the state space is too large |
| Model checking | Explores states/schedules in a finite model | Counterexamples to the modeled design and stated invariants | Production code if the model misses real code/config |

Do not pick one test type to replace all others. Load tests measure capacity and can surface concurrency bugs; deterministic tests target known dangerous schedules; property-based tests broaden operation combinations; soak tests catch time-dependent issues.

## 6. Using two sessions to force dangerous schedules intentionally

To prove a protection mechanism works, spin up two or more independent transactions and control step ordering via barriers/latches or an equivalent tool.

A lost-update test can:

1. Reset data to `balance = 1000`.
2. Open two independent connections.
3. Have A and B both read `balance = 1000`.
4. Use a barrier to confirm both finished reading.
5. Have A write 1100 and commit.
6. Have B write the value computed from its stale snapshot.
7. Verify the final state against the invariant.

If the code was fixed with an optimistic version check, that exact schedule must cause one UPDATE to succeed and the other UPDATE to return 0 affected rows or raise an optimistic conflict. The test must verify the application handles the conflict properly.

### Why are barriers better than sleep?

`Thread.sleep(100)` merely asks a thread to pause for a fixed duration. It does not guarantee the other transaction finished its SELECT or acquired a lock. On a slow machine, execution ordering can differ completely.

Barriers/latches establish explicit synchronization points:

~~~java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowWrite = new CountDownLatch(1);

// Each transaction:
var state = readCurrentState();
bothRead.countDown();
bothRead.await(timeout);
allowWrite.await(timeout);
writeUsingReadState(state);
~~~

This is illustrative pseudocode. Real tests need timeouts on every wait point and cleanup of connections/transactions in `finally`. Never let a test hang forever if one session blocks or throws before reaching a barrier.

## 7. Building a schedule matrix for each invariant

You do not need to test every statement permutation across the entire system. Identify the schedules that can break each invariant and build small targeted tests for each.

Example matrix:

| Invariant | Dangerous schedule to force | Expected outcome |
|---|---|---|
| Non-negative inventory | Two requests both read quantity near threshold and both sell | Only eligible requests succeed; quantity remains non-negative |
| No version overwrite | Two sessions both read version V then update | One update succeeds; update with stale V hits conflict |
| Unique email | Two transactions both check absence then INSERT same email | One record created; unique constraint rejects the other |
| No overlapping room bookings | Two transactions check same free slot then INSERT overlapping bookings | One booking accepted; constraint/serialization/guard blocks the other |
| At least one doctor on call | Two transactions both read count = 2 then turn off different rows | State with count = 0 must not commit |
| No two workers claim same job | Two workers both claim a READY job | Only one worker obtains a valid claim |
| ACK only from current owner | Worker A's lease expires, B reclaims, A wakes up and ACKs | A's ACK is rejected |
| No double charge | Payment succeeds but response is lost; client retries | Same idempotency key replays result, only one side effect |

For each row in the matrix, specify:

- Initial fixture.
- Isolation level and DBMS configuration.
- Concrete sequence of operations.
- Synchronization points.
- Assertions on affected row counts and errors.
- Assertions on final invariants.
- Cleanup and reset.

## 8. Crafting boundary and high-contention test data

Tests using comfortable values rarely trigger failure branches. Pick data right at decision thresholds:

- Stock equal to the exact quantity a single request wants to buy.
- Balance equal to the exact withdrawal amount.
- Credit limit with room for only one of two requests.
- A department with exactly two on-call doctors before two transactions both try to go off call.
- Two bookings starting/ending on the exact same boundary timestamp.
- A non-existent unique key that multiple requests create simultaneously.
- A single READY job row contended by many workers.

Boundary data exposes races because competing transactions can both see the condition satisfied. Still, test both valid and invalid boundary values, such as `requested = 0`, negative `requested`, `quantity = 0`, and `quantity` equal to `requested`.

### Datasets should not be overly random

Random data helps expand the search space, yet without saving the seed and failing sequence it is hard to reproduce. Combine:

1. Fixed fixtures for critical schedules.
2. Recorded random seeds for property-based tests.
3. Operation and event-order logs to replay failures.
4. Minimal reduced datasets extracted from discovered bugs.

Whenever a race is found, preserve the seed, inputs, DBMS configuration, and failing interleaving. Then turn it into a deterministic regression test so the bug never returns.

## 9. Property-based and stateful testing

Manual tests usually cover a few anticipated schedules. Property-based testing generates many operation sequences from a state model and checks invariants after each step or transaction.

Example inventory model:

~~~text
Model:
  initial_stock = 10
  accepted_sales = []

Operations:
  reserve(quantity)
  cancel(reservation_id)
  confirm(reservation_id)
  retry(command_id)

Property:
  database_stock >= 0
  total confirmed quantity <= initial_stock
  one command_id never creates two successful reservations
~~~

The framework can generate diverse sequences of reserve, cancel, retry, and confirm and execute them in parallel against a real database. When a property fails, frameworks can often shrink the sequence to a minimal failing counterexample.

Property-based tests do not create concurrency automatically. Design a runner that dispatches operations across multiple workers/connections and controls or randomizes interleavings. If every operation runs sequentially, it only tests sequential state logic.

### Stateful models must reflect real semantics

Simplified models can miss DBMS behaviors such as:

- Snapshot visibility.
- Row/range/gap locks.
- Deadlock victim selection.
- Post-error transaction rollbacks.
- Unique constraint arbitration.
- Retries and duplicate messages.

Document explicitly what the model abstracts away. Whenever specific engine behavior must be verified, run integration tests on the real DBMS/engine/version instead of relying solely on a mock repository.

## 10. Model checking and finite-schedule verification

Model checking explores states and interleavings within a finite model to search for invariant counterexamples. It helps when concurrency rules are intricate—for example, multiple workers claiming jobs, leases expiring, and stale workers waking up to ACK.

A model can declare:

- Job states: READY, LEASED, DONE.
- Workers A/B: idle, processing, paused.
- Lease expiry and epochs.
- Operations: claim, renew, complete, reclaim.
- Invariant: only the owner with the latest fencing token may record outcomes; a job never produces duplicate business effects.

A model checker might uncover a schedule like:

1. A claims epoch 4.
2. A pauses.
3. Lease expires.
4. B claims epoch 5 and completes.
5. A wakes up and submits epoch 4 results.
6. If the target system does not check fencing tokens, A can overwrite B's result.

This gives a concrete counterexample against designs relying solely on lease expiration. Still, model checking results are only as strong as the declared model and assumptions. Aspects of code, drivers, isolation, or failure modes left unmodeled still require integration and production-like testing.

## 11. Testing on the real DBMS and actual configuration

Mock databases rarely emulate full concurrency semantics. An in-memory database may use different isolation, lock managers, or execution plans than production PostgreSQL/MySQL/SQL Server.

For DBMS-dependent bugs, run integration tests on:

- The exact DBMS and storage engine.
- A version matching production.
- The actual isolation level.
- Relevant row-versioning/RCSI or autocommit settings.
- Corresponding indexes and constraints.
- Connection pool sizing close to target configuration.
- The real transaction manager and ORM/provider.

For example, a write-skew test on PostgreSQL REPEATABLE READ does not prove SQL Server REPEATABLE READ behaves identically. Phantom tests on MySQL/InnoDB must distinguish consistent reads from locking reads and account for next-key locks. SQL Server READ COMMITTED tests must state whether `READ_COMMITTED_SNAPSHOT` is on or off.

If production uses read replicas, partitioning, or multiple datasources, tests should reflect the corresponding read/write paths. You need not replicate full production infrastructure in every test, but you must know your test environment's boundaries.

## 12. Testing under load is still necessary

Even though load tests cannot prove the absence of races, they remain vital. They can surface:

- Deadlocks rising with throughput.
- Prolonged lock waits when transactions hold resources too long.
- Connection pool exhaustion.
- Retry storms once the DB begins rejecting transactions.
- Starvation of specific request classes.
- p95/p99 latency spikes caused by contention.
- Growing queue backlogs or lease expirations.
- Higher optimistic conflict rates under concurrent edits.

To make load tests valuable for correctness, mix requests contending on a shared set of business keys rather than generating purely disjoint traffic. For instance, send many requests buying the same SKU or updating the same account.

After load runs, run invariant verification queries on the authoritative database. If the system uses events/outboxes, check event counts, consumer deduplication, and workflow states. Also record errors that eventually succeeded after retries; do not count only HTTP 500s.

## 13. Soak tests and time-dependent bugs

Some bugs do not appear in the first few minutes:

- Long-lived transactions holding locks until pools exhaust.
- Workers losing heartbeats, leases expiring, and tasks getting reclaimed.
- Messages retried repeatedly creating duplicate effects.
- Stale caches or lagging read replicas causing decisions based on old data.
- Synchronized retry backoffs causing workers to wake up together.
- Backlogs accumulating until multiple workers collide on the same data group.
- Connection/session state leaking across requests when pools reuse connections.

Soak tests sustaining load over long periods reveal trends and leaks. Track open transaction counts, oldest active transaction age, idle-in-transaction sessions, pool active/idle/pending counts, retry counts, job ages, lease expirations, and message lag.

Even so, a soak test may still miss a rare schedule. A "24-hour zero-error run" must be reported accurately as no errors observed under that duration and workload.

## 14. Measuring the right concurrency signals

Tracking only overall error rate hides many issues. Split metrics by category:

| Metric | Meaning |
|---|---|
| Deadlock count/rate | Deadlocks over time or per total transactions |
| Serialization failure count | Transactions aborted to preserve serializable semantics |
| Lock wait duration | Wait times; include p50/p95/p99 and waits by resource |
| Lock timeout count | Requests timing out waiting for locks |
| Optimistic conflict count | Updates failing version checks |
| Conditional update zero-row count | Times a business condition no longer held at write time |
| Retry attempts per operation | Distribution of attempt counts, not just average retries |
| Retry exhausted count | Business units exhausting retry limits |
| Duplicate suppression count | Duplicate events/commands blocked by inbox or idempotency |
| Transaction age | Age of active transactions and oldest open transaction |
| Pool pending/acquire time | Connection pool contention |
| Invariant violation count | Detected data states violating business rules |

A zero metric proves nothing if instrumentation misses a write path. Ensure every datasource, service, batch, trigger, worker, and script that can mutate data is either instrumented or guarded by constraints.

### Logging enough to reconstruct an incident

A useful diagnostic record can include:

~~~text
timestamp
request_id / trace_id / job_id
service / operation
database / session_id / transaction_id
transaction_attempt
isolation_level
statement_fingerprint
resource / wait_type / blocker
rows_affected
commit_or_rollback
error_code
retry_delay
final_outcome
~~~

Never log full payloads or sensitive parameters merely to aid investigation. Use statement fingerprints, correlation IDs, and redacted data.

## 15. Distinguishing real bugs from test or observability errors

A test may fail due to its own harness, or miss a bug due to incomplete instrumentation.

| Issue | Symptom | How to check |
|---|---|---|
| Failed to create real concurrency | Only one connection runs transactions at a time | Log connection IDs, active pool counts, and transaction starts |
| Unintended autocommit | Locks are released immediately after each statement | Check autocommit settings and transaction boundaries |
| Barrier mis-synchronized | One transaction passes the wait point before the other | Log timestamps/events for every barrier |
| Test reads lagging replica | Final state does not reflect recent commits | Verify read source and replication lag |
| Logs dropped events | No deadlock seen despite DBMS picking a victim | Enable DBMS-specific deadlock events/logs and check retention |
| Framework wrapped exception | Exception class misses classifier | Inspect cause chain, SQLSTATE, and vendor code |
| Weak assertions | API succeeds while corrupted data goes unnoticed | Assert invariants and ledger/event tables |
| Incomplete cleanup | Prior transaction leaks into next test | Roll back, check sessions, and reset fixtures |
| Test DB differs from production | Tests pass while real behavior differs | Record DBMS/version/engine/isolation/config |

When a test passes unexpectedly cleanly, verify it actually forced the dangerous schedule. For instance, a deadlock test must prove two sessions held two resources in opposite orders before requesting the second resource. Without that condition, observing zero deadlocks says very little.

## 16. Setting evidence-based conclusion thresholds

Instead of writing "the system has no concurrency bugs," test reports should state the exact scope tested:

- Which invariants were verified?
- Which write paths were in scope?
- Which DBMS/version/engine/isolation level was used?
- Which dangerous schedules were explicitly constructed?
- How many randomized runs executed and with which seeds?
- What were the load, duration, and data distribution?
- Did deadlocks/serialization failures/retries occur and at what rate?
- Which authoritative data source verified final state?
- Which assumptions or paths remain untested?

Example of a well-grounded conclusion:

> In integration tests against the recorded PostgreSQL version, two inventory contention schedules and the on-call write-skew schedule were explicitly constructed using two independent connections. Conditional UPDATE and SERIALIZABLE preserved invariants across those schedules. A 30-minute load test simulating 500 workers recorded zero invariant violations, 12 serialization retries, and zero retry exhaustions. These results do not prove every possible schedule is safe, but provide evidence for the tested invariants and workload.

Example of an unsupported conclusion:

> Ran 100,000 requests with zero errors, so the system has no race conditions.

The first states the environment, schedules, invariants, and boundaries. The second overgeneralizes from a finite experiment.

## 17. Regression tests after finding a race

When a concurrency bug is discovered, do not just patch the code and re-run a load test. Keep a regression test that reproduces the exact failing schedule.

Workflow:

1. Save the fixture and initial state.
2. Record DBMS/version/isolation/indexes/config.
3. Record operation ordering for each session or worker.
4. Use barriers to reproduce the interleaving.
5. Assert the failure occurs on the unpatched code or assert the invariant holds on the fixed code.
6. Assert affected rows, exceptions, and final state.
7. Add the test to CI with explicit timeouts and cleanup.

A deterministic regression test guards the specific bug discovered. You still need property-based/load/soak tests to uncover other schedules.

### Saving seeds and event histories

For randomized tests, log:

- Random seed.
- List of commands and inputs.
- Worker/transaction IDs.
- Operation start/end order.
- Barrier events.
- Commit/rollback outcomes.
- Error codes and retry attempts.

If a bug reproduces only in CI, this metadata lets you replay it locally or in a debug environment. Do not save only the final stack trace, since it rarely reveals what the other transaction did beforehand.

## 18. Combined example: load test missing a room-booking bug

Suppose room 20 has no booking between 13:00–14:00. Two concurrent requests attempt to book that exact slot.

Initial code:

~~~text
SELECT booking
WHERE room_id = 20
  AND start_at < requested_end
  AND end_at > requested_start

if no overlap:
    INSERT booking
~~~

A load test can run 10,000 requests where each picks a different room or time slot. Zero overlaps and zero errors occur.

Dangerous schedule:

~~~text
Session A                           Session B
  SELECT overlap -> 0
                                      SELECT overlap -> 0
  INSERT booking A
                                      INSERT booking B
  COMMIT
                                      COMMIT
~~~

Without a constraint or predicate-protection mechanism, both bookings can commit.

Protection options depending on DBMS:

- PostgreSQL can use an exclusion constraint on `room_id` and time range.
- Lock a room guard row before checking and inserting.
- Use SERIALIZABLE and handle serialization failures.
- Model discrete time slots as a unique key if business rules fit.

Post-fix tests must construct that exact schedule and assert only one booking succeeds. Supplemental load tests measure latency and contention when many requests target the same room, while the deterministic regression test proves the specific race is handled.

## 19. Combined example: load test missing a duplicate payment

A payment request is sent to a provider. The provider succeeds, but the response is lost. The client retries with a new request.

Normal load tests may never drop a response right after provider commit. All requests receive success responses with zero duplicates.

Failure schedule:

1. Client sends charge.
2. Provider commits the charge.
3. Response is lost.
4. Client times out.
5. Client retries.
6. Provider receives a new request and charges a second time if idempotency is absent.

Tests require fault injection to drop the response after the provider records the effect. Then re-send with the same idempotency key and assert only one payment intent/charge exists.

This is a cross-system coordination bug, not merely a database lock race. A pure database load test will never cover this failure window.

## 20. Common invalid conclusions

| Invalid conclusion | Why it is wrong | Better-grounded statement |
|---|---|---|
| No deadlocks seen, so no deadlocks exist | Cycle-forming schedules may not have occurred | No deadlocks observed under the stated workload and test duration |
| All requests returned 200, so data is valid | Lost updates can succeed silently | Tested invariants held within the scope of test fixtures/schedules |
| One million requests is enough | Request count does not measure schedule coverage | Executed N requests under specified data distribution and contention |
| Long error-free run proves safety | Bugs may depend on rare schedules or states | Soak test recorded no errors under the described duration and conditions |
| Mock repository passed, so DB concurrency is sound | Mocks do not emulate real locking/isolation | Integration tests on the target DBMS verified specific semantics |
| Retries made errors vanish, so it is fixed | Retries may mask deadlocks or duplicate side effects | Retries recovered in tests; contention causes and retry rates remain monitored |
| No exceptions means no conflicts | Conditional UPDATE can return 0 rows without throwing | Asserted affected rows and handled conflicts properly |
| Checking only final table state is enough | External effects or intermediate states may live outside the final table | Verified ledgers, outbox/inbox, events, and related invariants |

## 21. Checklist for evaluating concurrency test evidence

Before concluding correctness, verify:

1. Are business invariants written as assertable conditions?
2. Are all write paths capable of affecting the invariant covered in test scope?
3. Do tests run on the real DBMS, storage engine, version, and isolation level?
4. Do at least two connections/transactions genuinely execute concurrently?
5. Are dangerous schedules forced via barriers/latches instead of relying on accidental timing?
6. Does test data include boundary values and hot keys?
7. Are affected rows, conflicts, deadlocks, serialization failures, and retry exhaustions checked?
8. Are both final database state and side effects like ledgers/events/payments asserted?
9. Are transaction cleanup, connection pool behavior, and session state verified?
10. Do load/stress/soak tests document exact workload and duration?
11. Are random seeds, interleavings, and DBMS diagnostics saved for reproduction?
12. Do conclusions explicitly state limits and untested paths?

## 22. Closing principle

Error-free load tests are valuable observations, not proof that a system is free of concurrency bugs. A race condition can depend on a very rare schedule, boundary data, specific lock ordering, or a failure window between two systems. Increasing request counts does not guarantee hitting those conditions.

Start from invariants, deliberately construct contending schedules with multiple independent sessions, use barriers to reproduce interleavings, and verify data state rather than only responses or exceptions. Combine deterministic concurrency tests with property-based, load, stress, and soak tests; run against production-like DBMSs and configurations; retain seeds, logs, and deadlock/lock evidence to replay bugs.

When reporting results, state exact invariants, workloads, run counts, DBMS, isolation, constructed schedules, and observed outcomes. You can state that the system passed tests within a defined scope; never infer that concurrency bugs cannot happen simply because a load test has not encountered them yet.
