# Investigating Execution Order, Race Conditions, and Shared State

A test may pass when executed alone yet fail inside a suite. Another test may fail only under parallel execution, when a worker finishes slowly, or when a previous run left data behind. These failures typically stem from hidden assumptions about execution order, when an operation completes, or state accessed concurrently by multiple tests.

Proper investigation requires distinguishing three related yet distinct issues: **order dependence** occurs when a test relies on outcomes or state produced by another test; a **race condition** occurs when outcomes depend on how concurrent operations interleave; **shared state** is a resource or data accessed by multiple tests, workers, or processes. Shared state is not automatically a bug, but without proper isolation or synchronization, it readily spawns order dependencies and race conditions.

## 1. Recognizing the Signals

The following symptoms signal that you should investigate execution order and state, even though they are not enough to conclude the cause yet:

- The test passes alone yet fails in the full suite.
- Results change when reversing test order or using a different randomization seed.
- The test fails only with multiple workers or under high CI load.
- The test fails intermittently; rerunning the exact same code sometimes passes.
- A test passes only after another test creates an account, config, cache, or data.
- A test is affected by another test running cleanup, resetting the database, or deleting files.
- Failures cluster on a single worker, shard, browser context, or shared environment.
- Outcomes vary with wait durations, network latency, or when background tasks finish.

Record the failing run's conditions: commit, run command, test ID, run ID, seed, actual execution order, worker count, shard, retries, environment, initial data, and timestamps. Without these details, a rerun may no longer match the original failing conditions.

## 2. Distinguishing Order Dependence, Race Conditions, and Shared State

| Phenomenon | Nature | Example |
|---|---|---|
| Order dependence | Test requires state prepared beforehand by another test | `edit-profile` passes only after `create-user` |
| Race condition | Multiple operations compete and results depend on execution schedule | Two tests read inventory simultaneously and both book the last seat |
| Shared state | Multiple tests access the same data or resource | Editing the same user, sharing a temp folder, or mutating a global variable |
| Cleanup race | One test deletes a resource while another is still using it | Test A's teardown deletes a bucket that Test B is reading |
| Cross-test state leak | State is not restored after a test completes | Mocks, fake timers, or local storage persist |

A shared resource can be used safely if explicit synchronization rules and ownership exist. For example, multiple tests can safely read the same immutable fixture. Risk arises on write, delete, reset, or configuration changes when tests do not coordinate.

## 3. Understanding Order Dependence via Before-After Relations

An independent test must prepare its own required inputs. If Test B passes only after Test A, an undeclared before-after relationship exists between them. Test A may create a record, grant permissions, log in, warm a cache, or modify config that Test B implicitly relies on.

Example:

```text
Current order:
  Test A: create user test@example.invalid
  Test B: look up user test@example.invalid and edit profile
  Test C: delete user test@example.invalid

Different order:
  Test C: delete user (does not exist yet)
  Test B: look up user (not found) -> fail
  Test A: create user
```

The issue is that Test B does not own its input data. The standard fix is having B create its own fixture user with a unique ID and clean up that data afterward. If the actual goal is testing creation followed by profile editing, write a single workflow test covering both steps in one scenario with explicit state management.

Do not solve order dependencies by forcing the suite to always run A before B unless that sequence is an intentional part of an integration scenario. Hard-coding order hides the defect until the runner changes, a new test is added, or the suite runs across different shards.

## 4. Race Conditions and How Interleaved Operations Cause Failures

A race condition occurs when the result depends on the relative timing of concurrent operations. Two operations may each be valid on their own, yet when interleaved, they observe stale state or overwrite each other's updates.

Example of two customers booking the last remaining seat:

```text
Initially: available = 1

Worker A                         Worker B
--------                         --------
Reads available = 1
                                 Reads available = 1
Sees seat available
                                 Sees seat available
Writes available = 0
                                 Writes available = 0
Creates reservation A            Creates reservation B

Result: two reservations succeed despite only one seat existing.
```

This is an unprotected read-modify-write bug. Simply adding `sleep` or raising timeouts does not fix the non-atomicity of the operation. You must use transactions, locks, or atomic updates suited to the database and business rules.

A JavaScript example illustrating yielding execution between read and write:

```ts
let available = 1;

async function reserve(): Promise<boolean> {
  const observed = available;
  await Promise.resolve(); // Yield turn so another call can also read the state

  if (observed < 1) return false;

  await Promise.resolve();
  available = observed - 1;
  return true;
}

const results = await Promise.all([reserve(), reserve()]);
console.log(results); // May print [true, true]
```

This snippet is an illustrative model within a single JavaScript process; `await` points let two calls observe the same initial value. In real systems, races typically happen across requests, processes, or database transactions. Do not extrapolate from this example that all synchronous JavaScript operations race: synchronous code that does not yield to the event loop runs to completion before another callback executes.

## 5. Mapping Shared State

When a test behaves unstably, list every resource the test reads, writes, creates, or deletes. Focus on resources that cross the boundary of a single test case.

| State Category | Examples | Common Failures |
|---|---|---|
| Database | Records, schemas, sequences, transactions | Overwrites, accidental deletes, stale reads, lock contention |
| Cache | Redis keys, in-memory caches, test CDN | Stale data, key collisions, async invalidation |
| Filesystem | Downloaded files, snapshots, temp directories | Filename collisions, deleted or overwritten by another test |
| Process/global | Module variables, singletons, mocks, event listeners | State leaking across tests or workers |
| Browser/session | Cookies, local storage, IndexedDB, service workers | Shared sessions or login state |
| Network/services | Ports, queues, API sandboxes, test servers | Port collisions, rate limits, delayed message processing |
| Configuration | Environment variables, feature flags, timezones | One test alters config seen by another test |
| Accounts | Users, roles, tokens, quotas | Tests alter each other's permissions or active sessions |

For each resource, document: who creates it, who owns it, who can read/write it, when cleanup occurs, whether it supports parallel runs, and what isolation mechanism is used. A small ownership table often locates contention points faster than reading all logs without a hypothesis.

## 6. Reproducing Failures Under Controlled Conditions

The first goal is reproducing the exact same conditions. Never change order, data, worker count, browser, and environment simultaneously, as you will not know which factor made the difference.

Execute in sequence:

1. Preserve the failing run verbatim: commit, command, seed, browser, workers, shard, logs, and artifacts.
2. Run the failing test alone with equivalent data and environment.
3. Run the test group containing the failing test in its original order.
4. Reverse the order or apply the recorded randomization seed.
5. Rerun with a single worker to check whether concurrency is required.
6. Run with multiple workers while preserving seed, data, and config to test for races.
7. Add logging at state read/write points and record shared resource IDs.
8. Narrow the interfering test group or operations until you find the minimal reproducing conditions.

Save the outcome of each step separately. For instance, if the error appears under a single worker when reversing order, that evidences order dependence. If it appears only with multiple workers, suspicion shifts toward races or resource contention. If it appears even when run alone, inspect the test itself, its fixture, or the environment.

## 7. Narrowing Down Interfering Tests

When a test fails only in the suite, locate the test or job producing the state that alters initial conditions. You can use group subdivision:

1. Split the test list into two halves and run the half with the failing test alongside one other half.
2. If the error persists, keep subdividing that half; if not, test the other half or check interactions between halves.
3. Once few tests remain, run each suspect test before and after the failing test.
4. Test pairs in both orders.
5. Inspect `beforeAll`, `beforeEach`, `afterEach`, `afterAll` hooks, fixtures, and background tasks.

Binary search cuts down run count when a single test causes interference independently. However, some races happen only when many tests run concurrently or when a specific set of resources is hit together. In those cases, preserve concurrency and subdivide by worker or resource rather than running tests serially.

Pairwise test examples:

| Order | Result | Hint |
|---|---|---|
| A then B | B passes | A may be preparing state for B |
| B then A | B fails | B has an order dependence on A |
| A and B in parallel | Varying outcome | Possible resource contention or interleaved cleanup |
| B alone with clean fixture | B passes | Fixture or external state is suspect |

## 8. Isolating Data per Test, Worker, and Run

The most effective remedy is usually giving each test ownership of its own data. Identifiers should be unique and traceable back to the run/test for targeted cleanup.

Example generating a test email from run and test ID:

```ts
function testEmail(runId: string, testId: string): string {
  const safeRun = runId.replace(/[^a-zA-Z0-9]/g, '').slice(-10);
  const safeTest = testId.replace(/[^a-zA-Z0-9]/g, '').slice(0, 20);
  return `qa+${safeRun}-${safeTest}@example.invalid`;
}
```

In production-like test systems, ensure generated addresses or keys do not collide across retries or workers. Append `test_execution_id` or a UUID. Use per-run namespaces for schemas, buckets, temp folders, and cache keys. Cleanup should delete only resources owned by the current test or run; avoid broad prefix deletions when multiple jobs run concurrently.

Common isolation options:

- Dedicated database or schema per run; transaction rollbacks where appropriate.
- Dedicated fixture records per test ID, deleted by specific ID.
- Prefixed Redis keys and queue topics.
- Dedicated temp directory per worker or test execution.
- Isolated browser context per test; never share cookies or local storage.
- Environment variables saved and restored within test scope.
- Dedicated service containers when cost and risk justify them.

Not every resource needs its own dedicated instance. A database container can be shared if schemas and data are isolated; a read-only fixture file can be shared safely. What must be proven is that writes, resets, and cleanups never affect other tests.

## 9. Synchronizing Reads and Writes

When multiple tests must access the same mutable resource, choose synchronization suited to where state lives.

### Atomic Updates in the Database

Instead of reading a count and writing the new value in two separate steps, use a single conditional update:

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = :sku
  AND available > 0;
```

After the query, check the affected row count. If one row was updated, the reservation succeeded; if zero rows, stock is depleted or the SKU does not exist. This lets the database evaluate and update atomically at the row level per DBMS guarantees.

For more complex logic, use transactions and row locks such as `SELECT ... FOR UPDATE` where appropriate. Understand the database's isolation levels, deadlocks, and lock hold durations. Transactions do not prevent every race at every isolation level; verify business invariants and transaction retry logic after deadlocks or serialization failures.

### Locks and Mutexes

A mutex or distributed lock can guard updates that cannot be expressed as a single atomic operation. Locks need timeouts, leases, or release mechanisms when processes crash. With distributed locks, account for clock skew, lease expiration, fencing tokens, and stale clients continuing to write after losing a lock.

Do not slap a global lock across tests just to make the suite pass if data can be isolated instead. Coarse locks kill concurrency, create bottlenecks, and mask unsafe shared-state design.

### Synchronizing Asynchronous Tasks

When a test waits on a background job, wait for an observable business state or completion event. Avoid `sleep(5000)` assuming a job finishes in five seconds. Use bounded polling, webhooks/test hooks, or message acknowledgements per your architecture.

If a test publishes a message and immediately queries the database, map out the synchronization condition: was the message delivered, did the consumer process it, did the transaction commit, and under which consistency model is the data visible? Waiting on the right event is far more reliable than arbitrary sleeps.

## 10. Managing Fixture Lifecycle and Cleanup

Fixtures can silently introduce shared state. A `beforeAll` hook creating one account that multiple tests mutate is a classic source of races. Under parallel execution, tests overwrite each other's profiles, permissions, or sessions.

Choose fixture scope based on ownership:

- **Per test:** mutable data, dedicated accounts, browser contexts, mocks, and temp files.
- **Per worker:** services or database schemas shared within one worker but never across workers.
- **Per suite/run:** expensive immutable resources, or shared services with isolated namespaces.
- **Global:** strictly immutable configuration safe for concurrent reads across processes.

Cleanup must run even when assertions fail or tests abort, provided the runner still has time. Use `try/finally` or runner-managed teardown hooks. Cleanup should be idempotent: calling it multiple times must neither corrupt data nor delete resources belonging to other tests. If a test is hard-killed and cleanup skips, rely on TTL policies or sweep jobs targeting stale run IDs.

Avoid resetting the entire database or flushing the entire cache in `afterEach` if multiple workers share the environment. One test may be mid-flight while another wipes the data. Use dedicated namespaces or delete only records created by the current test.

## 11. Investigating In-Process and Browser State

Not all shared state resides in a database. Also check:

- Global variables, module singletons, and library caches.
- Unrestored mocks, active fake timers, and unremoved event listeners.
- Mutated environment variables never restored to initial values.
- Test servers sharing a port or retaining open connections.
- Cookies, local storage, session storage, IndexedDB, and service workers.
- Browser contexts or profiles unintentionally reused.
- Snapshot, download, or log files sharing hardcoded names.

For browser tests, allocate a fresh context per test whenever possible. If reusing a browser process to save resources, still isolate contexts, pages, and storage states. After each test, close pages/contexts and verify no background service workers, popups, or downloads remain active.

For unit tests, use hooks to restore mocks and clear timers. In Node.js, avoid mutating `process.env` across parallel tests; if unavoidable, isolate processes or use a helper that captures and restores old values in `finally`.

## 12. Distinguishing Race Conditions from Environment Flakiness

A flaky test gives inconsistent outcomes under supposedly equivalent conditions. Race conditions are one cause of flakiness, but not every flaky test is a race.

| Evidence | Hypothesis to Check |
|---|---|
| Fails only when tests run in parallel | Shared state, locks, database, ports, or service limits |
| Fails only after a specific test | Order dependence, leaked fixture, or broken cleanup |
| Failure rate rises under high CI load | Timing race, CPU starvation, timeouts, overloaded services |
| Same seed and same order still pass/fail intermittently | Async scheduling, external data, clock, network, or uncontrolled factors |
| Fails consistently with the same data | Deterministic defect or bad input conditions, not necessarily flaky |
| Fails only on a specific worker | Process state, filesystem, port, or worker-bound resource |

When a retry passes, retain logs and artifacts from the first attempt. Never raise timeouts or add retries to paper over the problem. Record failure frequency, worker, order, seed, and data to pinpoint correlations.

## 13. Using Randomized Order and Concurrency to Uncover Bugs

Randomization and parallel execution are tools to test independence. Use them in controlled campaigns:

1. Run a baseline with the current configuration.
2. Reverse test order to surface before-after dependencies.
3. Shuffle with a recorded seed to test multiple orderings reproducibly.
4. Run a single worker to separate order dependencies from concurrent races.
5. Increase worker count incrementally to locate the contention threshold.
6. Save the seed, actual order list, worker count, and shard when failures occur.
7. After fixing, rerun with the exact failing seed and configuration, then expand to other seeds.

Do not change the data seed and order seed simultaneously when trying to isolate a cause. Keep the two sources of randomness separate: one seed for fixture generation and one seed for test ordering. Assign stable test IDs so adding a new test does not shift random data generated for unrelated tests.

For hard-to-reproduce races, write an intentionally synchronized test using barriers or latches so two operations reach the read point together before either writes. This deterministically reproduces the target interleaving instead of hoping high load triggers it. In multi-process tests, barriers require appropriate IPC or shared synchronization primitives.

## 14. Example: Verifying Safe Inventory Updates

An integration test can verify that only one of two requests books the final seat. Crucially, both requests must genuinely contend and results must be asserted against the database, not merely a mock.

```ts
const results = await Promise.all([
  reserveSeat({ sku: 'SEAT-1', requestId: 'request-a' }),
  reserveSeat({ sku: 'SEAT-1', requestId: 'request-b' }),
]);

expect(results.filter((result) => result.reserved)).toHaveLength(1);
expect(await getAvailableSeats('SEAT-1')).toBe(0);
```

This test requires a clean database fixture with exactly one available seat, two distinct request IDs, and no other test touching the same SKU. If the API enforces retries or idempotency keys, ensure the two requests represent two distinct booking intents. Afterward, clean up by fixture ID or roll back the transaction if architecture permits.

If the system uses queues or async processing, the immediate response may only acknowledge receipt of the message. In that case, wait for the final reservation state via a bounded condition check and assert the invariant against the authoritative data store.

## 15. Collecting Traceable Evidence

When filing a defect about ordering or races, the report should include:

- `run_id`, `test_id`, `test_execution_id`, and attempt.
- Commit, run command, runner, browser, OS, container, and environment.
- Data seed, order seed, actual test list, and execution sequence.
- Worker count, shard, concurrency, and involved worker IDs.
- Shared resource IDs: records, schemas, cache keys, files, accounts, or queue messages.
- Observed read, write, and cleanup timestamps alongside results.
- Timestamped logs, request/correlation IDs, traces, screenshots, or related reports.
- Outcomes when run alone, in original order, in reversed order, and in parallel.

Never place tokens, cookies, passwords, or personal data in tickets. Use synthetic or scrubbed data. If database records must be saved, extract only fields needed for reproduction and obey access controls.

## 16. Fix and Verification Workflow

Once the cause is identified, fix it at the layer owning the state or performing the unsafe operation. Do not merely reorder tests or extend wait times.

1. State the invariant to protect—e.g., one seat may be booked by at most one request.
2. Identify where isolation or synchronization is needed: test fixture, database, cache, queue, browser, or process.
3. Fix data creation, atomic updates, locking, or cleanup.
4. Add a regression test reproducing the failing condition.
5. Run the test standalone and with related tests in both orders.
6. Run with multiple workers and the previously failing seed.
7. Verify no resources leak when tests fail or abort.
8. Monitor flaky rates and run times in CI post-change.

If a group of tests must be serialized because a resource cannot be isolated, document the scope and rationale, restrict serialization strictly to the required group, and track a follow-up task to decouple it. Never serialize an entire suite merely to hide shared state that could be isolated.

## 17. Investigation Checklist

- [ ] Failing run, seed, order, and worker configuration preserved verbatim.
- [ ] Order dependence distinguished from concurrency-induced race conditions.
- [ ] Shared state read, written, created, or deleted by tests inventoried.
- [ ] Tested standalone, in original order, and in reversed order.
- [ ] Compared single-worker vs. multi-worker runs.
- [ ] Inspected fixtures, hooks, global state, browser storage, and cleanup.
- [ ] Test data uses unique IDs or per-test/run/worker namespaces.
- [ ] Read-modify-write operations protected by suitable transactions, locks, or atomic updates.
- [ ] Async tasks synchronized via state/events rather than fixed sleeps.
- [ ] Evidence preserved for retries as well as the first failing attempt.
- [ ] Re-verified using the exact seed, order, and concurrency that previously failed.
- [ ] Cleanup no longer deletes resources owned by other tests.

Investigating execution order, race conditions, and shared state requires reproducing the interleaving conditions and establishing resource ownership. When tests prepare their own data, writes are properly synchronized, cleanup is tightly scoped, and CI logs actual seeds and execution order, suites become far more independent and stable in parallel execution.
