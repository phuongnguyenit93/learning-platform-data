# Shared State and Execution Order Dependence

> **Chapter: Stability and Reliability** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A test may pass when run alone yet fail when run in the suite; conversely, a test may pass only if another test ran before it. These phenomena usually stem from unmanaged mutable shared state: database records, caches, files, queues, global variables, singletons, clocks, configuration, or external resources. When multiple tests read and write that state, results can depend on order, timing, and parallelism. This lesson helps identify shared state, understand how it creates order dependencies and race conditions, choose isolation or lifecycle management strategies, and investigate failures systematically.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain shared state, mutable state, state leakage, and order-dependent tests.
2. Distinguish execution order dependence from concurrency race conditions.
3. Identify shared state across processes, databases, files, caches, queues, configuration, and external services.
4. Analyze how setup, teardown, fixture scope, and cleanup introduce or eliminate hidden dependencies.
5. Select isolation strategies: dedicated data, namespaces, temporary resources, controlled resets, or intentional serialization.
6. Design tests with deterministic, reproducible initial state.
7. Use repeated runs, order shuffling, parallel runs, and bisection to detect dependent tests.
8. Distinguish intentional workflow tests from independent tests implicitly coupled to other tests.
9. Document limitations when resources must be shared and establish appropriate coordination rules.

## 2. What Is Shared State?

**State** is information describing the current condition of an object or system. State can be an account balance, an order status, a variable value, file contents, a message in a queue, or configuration in use by a process.

**Shared state** is state accessible by multiple components, tests, threads, processes, or execution runs.

**Mutable shared state** is state that multiple parties can both read and modify. This is a major source of risk because changes by one party alter the conditions seen by another.

Examples:

- Two tests both updating the same database account.
- Multiple tests sharing a mutable fixture object.
- One test modifying an environment variable without restoring it.
- One test reading the first message from a shared queue.
- A singleton caching data across tests.
- Two tests writing to the same file or sharing the same mailbox.

### 2.1. Shared State Is Not Necessarily a Global Variable

Shared state can reside anywhere:

| Scope | Example | Who Can Share It? |
| --- | --- | --- |
| Variables in test process | Global variables, singletons, module caches | Multiple tests in the same process |
| Thread | Mutable objects accessed by multiple threads | Threads within a process |
| Database | Records, sequences, schemas, transactions | Multiple tests/processes/apps |
| Filesystem | Files, directories, lock files | Multiple tests/processes |
| Cache | Keys/values, sessions, distributed caches | Multiple services/tests |
| Queue/event broker | Messages, consumer offsets, groups | Multiple producers/consumers/tests |
| External services | Merchant sandboxes, mailboxes, API quotas | Multiple tests or teams |
| Environment | Environment variables, feature flags, timezone | Multiple tests or entire process |

### 2.2. Immutable State vs. Mutable State

Not all shared resources are equally hazardous:

- **Immutable shared data:** data created once and never modified during tests. Safer to share if no write or mutation paths exist.
- **Mutable shared data:** data that can change. Requires isolation, synchronization, or controlled resets.
- **External state:** state outside the process, such as databases or provider sandboxes. Hard to reset completely and may be altered by others.

An object declared as constant that holds a mutable list or dictionary can still be modified. Assess actual mutability, not just variable names or declarations.

## 3. What Is Execution Order Dependence?

An **order-dependent test** is a test whose outcome changes depending on whether another test ran beforehand, or on the execution order within a suite.

Example:

- Test A creates a user.
- Test B logs in with that user without creating it itself.
- A then B: passes.
- Running B alone: fails.

Test B relies on state created by A. If A is renamed, skipped, or run on another worker, B can fail.

### 3.1. Dependency Mechanism

Suppose the initial state is S0:

```mermaid
flowchart TD
    S0["Initial state S0"] --> A["Test A: creates or mutates data"]
    A --> S1["State after A: S1"]
    S1 --> B["Test B: reads data and asserts"]
    B --> R["Outcome of B depends on A"]
    S0 --> B2["Run B standalone"]
    B2 --> R2["Different outcome because A has not run"]
```

Test B does not establish its own preconditions. It passes only under one specific execution history.

### 3.2. Common Types of Dependencies

| Dependency Type | Symptom |
| --- | --- |
| Setup dependency | Test B requires data created by A |
| Cleanup dependency | Test B passes only because A cleared state |
| Mutation dependency | A modifies an object read by B |
| Sequence dependency | Test assumes incrementing IDs or specific record order |
| Cache dependency | B reads a cache warmed or cleared by A |
| Queue dependency | B reads a message sent by A |
| Configuration dependency | A modifies config needed by B |
| Timing dependency | B passes only when A runs long enough or a scheduler fires |

### 3.3. Not All Ordering Is Wrong

A workflow test may intentionally verify a sequence of actions such as registration, email verification, and login. Here, the steps form one unified scenario with shared preconditions, data, and outcomes.

Dependence becomes a problem when supposedly independent tests silently rely on state left by other tests. If order is part of the objective, express it within the same scenario or workflow rather than relying on suite position.

## 4. Distinguishing Order Dependence from Race Conditions

The two problems are often confused:

**Order dependency** occurs when an earlier test alters state so a later test gets a different outcome. It can occur even when the suite runs sequentially.

**Race condition** occurs when the outcome depends on the interleaving timing of concurrent operations. It typically surfaces under parallel execution or when schedulers alter execution interleaving.

| Aspect | Order Dependency | Race Condition |
| --- | --- | --- |
| Condition | Prior test leaves state for later test | Multiple concurrent operations contend over state |
| Requires parallelism? | No | Typically yes, or interleaved operations |
| Symptom | Reordering changes test outcome | Parallel/repeated runs expose failure |
| Example | Test A creates user, Test B uses user | Two requests decrement last stock simultaneously |
| Remediation | Self-prepare data, isolate, clean up | Proper sync, transactions/locking, invariants, concurrency tests |

A test suite can suffer from both issues. Isolating test data prevents cross-contamination, but does not replace testing the product's own concurrency safety.

## 5. Common Sources of Shared State

### 5.1. Global Variables, Singletons, and Module State

Example:

```python
CURRENT_USER = None
CACHE = {}


def test_admin_access():
    global CURRENT_USER
    CURRENT_USER = {"role": "admin"}
    assert CURRENT_USER["role"] == "admin"


def test_guest_access():
    # This test may mistakenly read CURRENT_USER from the previous test
    assert CURRENT_USER is None
```

The first test mutates a global variable without restoring it. The second assumes the initial state is `None`. Outcomes depend on execution order.

**Risk reduction:**

- Pass state via parameters or dedicated fixtures.
- Avoid global mutable state.
- If globals must change, save the prior value and restore it in `finally`/teardown.
- Do not run tests mutating the same global state in parallel.
- Reset singletons via explicit APIs; avoid arbitrary internal patching.

### 5.2. Databases

Forms of state pollution:

- Tests create records without deleting them.
- Fixed emails/usernames cause uniqueness collisions.
- Tests assume empty tables.
- Tests update the same record.
- Cleanup deletes data created by other tests.
- Sequences or auto-increment IDs are assumed to have fixed values.
- Transaction rollback does not cover other connections or services.

**Countermeasures:**

- Create per-test data with unique IDs.
- Use separate databases/schemas/tenants when needed.
- Delete only records owned by the test.
- Never use full-table counts as oracles when multiple tests write concurrently.
- Verify initial state instead of assuming it.
- Use transaction rollback only when transaction boundaries truly cover the operations.

### 5.3. Filesystem and Object Storage

- Tests use the same file path and overwrite each other.
- Temporary files remain from prior runs.
- Tests read outputs from other tests.
- Timestamp-based filenames collide.
- Cleanup deletes shared directories.

Create separate directories/prefixes per test or run ID, track resources created by the test, and delete only within that scope.

### 5.4. Caches and Sessions

- Test A writes a cache key; Test B reads stale data.
- One test flushes the global cache, breaking other tests.
- Shared sessions cause login tests to affect authorization tests.
- TTLs depend on real clocks or environment timing.

Use isolated cache key namespaces, dedicated sessions, and controllable clocks. When testing cache invalidation, verify the specific key and condition; avoid flushing the entire shared cache.

### 5.5. Queues, Events, and Consumer Offsets

- Queues contain leftover messages from prior tests.
- A test reads the first message assuming it belongs to it.
- Two consumer groups share an offset.
- Cleanup deletes messages from other tests.
- Delayed events cause later tests to misread state.

Use correlation IDs/test run IDs, dedicated topics/queues when appropriate, dedicated consumer groups, and message filtering by identifier. Never assume a queue is empty if the broker is shared.

### 5.6. Configuration and Environment Variables

- Tests alter global timezone, locale, or feature flags.
- Tests set environment variables without restoring them.
- Tests share a config file and edit it directly.
- One test enables mock mode, preventing later tests from calling real dependencies.

Save prior config, modify within test scope, and restore even if the test fails. For parallel tests, prefer per-instance config injection over mutating process-global state.

### 5.7. Clocks, Randomness, and Schedulers

- Tests depend on current date or machine timezone.
- A shared fake clock is advanced by one test, affecting another.
- Shared random generators are consumed in differing orders.
- Schedulers or background workers run between assertions.

Inject per-test clocks/generators; record seeds when using randomness; control schedulers in tests. Never use fixed sleeps hoping a background job finishes.

### 5.8. External Services and Sandbox Accounts

- Multiple tests share a merchant account or mailbox.
- Provider rate limits cause subsequent tests to fail.
- Tests create subscriptions/webhooks without canceling them.
- Provider data is modified by other users or jobs.

Use dedicated accounts/prefixes if available, correlation IDs, rate limiting, and API-based cleanup. Document which parts depend on external sandbox state.

## 6. State Lifecycle: Setup, Act, and Cleanup

A reliable test defines who owns state and how long that state lives.

### 6.1. Arrange – Act – Assert – Cleanup

1. **Arrange:** create dedicated resources, data, and initial state.
2. **Act:** execute the action under test.
3. **Assert:** observe results against the oracle.
4. **Cleanup:** release or delete only resources created by the test.

Cleanup must run even if assertions fail or the test times out. If cleanup fails, record it because it may pollute subsequent runs.

### 6.2. Each Test Should Own Its Mutable Data

Example creating a dedicated user:

```python
from uuid import uuid4


def test_user_can_sign_in(user_repository, auth_service):
    email = f"user-{uuid4()}@example.test"
    user = user_repository.create(
        email=email,
        password="correct-password",
        active=True,
    )

    result = auth_service.sign_in(email, "correct-password")

    assert result.authenticated is True
    assert result.user_id == user.id
```

Random IDs prevent collisions, but on failure the generated email/ID must be logged for investigation and cleanup. When strict reproducibility is required, use run IDs and recordable seeds rather than uncontrolled randomness.

### 6.3. Fixture Scope

| Scope | Lifecycle | Risk if Holding Mutable State |
| --- | --- | --- |
| Function/test | Created and torn down per test | Lower if fixture genuinely creates fresh state |
| Class | Shared within one test class | Tests in the class can mutate each other |
| Module | Shared across one test file | State leakage across multiple tests |
| Session/run | Shared across entire test run | Wide blast radius, prone to order dependence |

Broad fixture scope is not inherently wrong. Sharing a server or immutable reference data works well; mutable objects and side-effectful resources need isolation or explicit resets.

### 6.4. Cleanup Must Respect Ownership

Never run global cleanup on resources used by multiple tests. Prefer:

- Deleting by IDs created by the test.
- Deleting by namespace/test run.
- Using per-worker schemas/databases.
- Using TTLs for temporary resources when supported.
- Logging cleanup failures and having a dedicated garbage-collection process.

## 7. Strategies for Managing Shared State

Complete resource isolation is not always possible. Select a strategy based on state type and test objective.

| Strategy | Implementation | When Appropriate | Limitations |
| --- | --- | --- | --- |
| Fresh resource | Create anew per test | Objects, users, files, records | Time/resource overhead |
| Dedicated namespace | Prefix by test/worker/run | DB schemas, cache keys, queues, buckets | Requires namespace and cleanup management |
| Immutable fixture | Use read-only data | Stable reference data | Unsuitable if tests require mutation |
| Controlled reset | Restore known deterministic state | Local test DBs, fakes, simulators | Reset must cover all relevant state |
| Transaction rollback | Roll back after test | DB operations within one transaction | Does not roll back side effects outside DB |
| Snapshot/restore | Restore pre-test snapshot | Resettable integration environments | Slow; must avoid overwriting others' changes |
| Serialization/lock | Run sequentially or lock resource | Non-partitionable exclusive resources | Reduces throughput; requires lock timeouts |
| Fake/simulator | Replace external dependencies | Unit/component and hard-to-reproduce bugs | Does not prove real integration |

### 7.1. Creating Fresh State Is Usually Safer Than Global Resets

Global resets can:

- Delete data belonging to other concurrent tests.
- Wipe state created by other teams.
- Fail to reset caches/providers/queues.
- Leave a window between reset and setup where another test interferes.

When possible, create fresh data with unique identifiers and clean up by ownership. Full resets are appropriate only in exclusive environments or locked workflows.

### 7.2. Test-Run Namespaces

Example resource name:

```text
run-20261214-worker-2-test-order-017
```

Namespaces can be applied to:

- Database schemas or tenants.
- Cache key prefixes.
- Object storage paths.
- Queues/topics or consumer groups.
- Email aliases or external references.

Never include secrets or personal data in namespace names. Identifiers should be short, sufficiently unique, and traceable to test reports.

## 8. Order Dependence Caused by Setup and Cleanup

### 8.1. Incomplete Setup

Test B does not create an account itself, instead reading an account seeded by Test A. When A is skipped or its seed changes, B fails.

**Fix:** B creates its own account in Arrange or calls a factory/fixture with an explicit contract. If the goal is testing registration followed by login, combine both steps into a workflow test.

### 8.2. Late or Skipped Cleanup

Test A creates a temporary file; teardown runs only when the test passes. If an assertion fails, the file remains and A reads the stale file next run.

**Fix:** use `finally`/fixture teardown, unique filenames, check that files belong to the current run, and report cleanup failures.

### 8.3. Overly Broad Cleanup

Test A deletes all rows in the `Orders` table. Test B runs concurrently using its own order and gets its record deleted mid-test.

**Fix:** delete by ID/namespace or use separate databases. Never truncate entire tables in shared environments.

### 8.4. Shared Mutable Fixtures

```python
import pytest


@pytest.fixture(scope="module")
def shared_cart():
    return {"items": []}


def test_add_item(shared_cart):
    shared_cart["items"].append("BOOK")
    assert len(shared_cart["items"]) == 1


def test_cart_starts_empty(shared_cart):
    # Depends on whether test_add_item has already run
    assert shared_cart["items"] == []
```

A module-scoped fixture returns the exact same mutable dictionary. The first test mutates the object; the second sees the mutation.

Isolated version:

```python
@pytest.fixture
def cart():
    return {"items": []}


def test_add_item(cart):
    cart["items"].append("BOOK")
    assert cart["items"] == ["BOOK"]


def test_cart_starts_empty(cart):
    assert cart["items"] == []
```

Each test receives a fresh object. If a fixture is expensive and requires broad scope, keep the shared resource immutable while creating separate mutable state inside each test.

## 9. Shared State and Parallel Execution

Parallel execution can expose bugs hidden by sequential runs. Two tests operating on one resource can interleave:

1. Test A reads stock quantity as 1.
2. Test B reads stock quantity as 1.
3. A reserves the item and writes stock 0.
4. B also reserves the item based on its stale read.
5. Overselling can occur if the product fails to enforce the invariant.

This is a system race condition that must be tested and addressed via transactions, locking, optimistic concurrency, or equivalent mechanisms.

### 9.1. Do Not Confuse Test Isolation with Product Concurrency Safety

- If two tests do not need the same account, give them separate accounts to avoid test interference.
- If the goal is testing two requests competing over the same account/stock, design an intentional concurrency test.

Do not isolate data in a concurrency test to the point of eliminating the very contention condition you are trying to verify.

### 9.2. Synchronizing in Concurrency Tests

- Use barriers/latches to bring workers to a controlled starting point.
- Use deterministic data and bound worker counts.
- Record timestamps, request IDs, and observed states.
- Verify final invariants, not just individual responses.
- Set timeouts and cleanup so tests do not hang.

### 9.3. Non-Divisible Resources

Some tests must share hardware devices, sandbox accounts, or a single environment. You can:

- Lock the resource per test run.
- Schedule sequential execution.
- Use time-bounded leases with clear owners.
- Configure lock timeouts/heartbeats.
- Guarantee lock release in `finally`.

Serialization is an operational solution when isolation is impossible, but must never be used to hide a product race condition.

## 10. Detecting Order-Dependent Tests

### 10.1. Standalone Execution

Take a suspected test and run it standalone:

- Fails standalone but passes in suite: likely missing setup and relying on prior test state.
- Passes standalone but fails in suite: likely polluted by a prior test.
- Outcomes vary across standalone runs: likely timing, randomness, external state, or cleanup issues.

### 10.2. Order Shuffling

Run the suite in randomized order or controlled reverse order. When a failure occurs:

- Save the seed or order list.
- Identify the test running right before the failing test.
- Reproduce using the minimal test pair.
- Inspect resources accessed by both tests.

### 10.3. Repeated Execution

Run the test or suite repeatedly to surface leftover-state bugs. Record:

- Run ID.
- Seed.
- Build and environment.
- Worker/process.
- Test order.
- Data and resource IDs.
- Outcome of each run, including retries.

Never record only a final passing result if earlier runs failed.

### 10.4. Parallel Execution

If tests pass sequentially yet fail in parallel, check:

- Shared database records.
- Mutable fixtures or singletons.
- Shared files/cache keys/queues.
- Cleanup in one test deleting another test's resources.
- External rate limits or account quotas.
- Race conditions in the test harness or product.

### 10.5. Bisection

For large suites, split the test list to locate the polluting test:

1. Run the first half of the suite, then the failing test.
2. Run the second half, then the failing test.
3. Narrow down the subset altering the outcome.
4. Repeat until you isolate the minimal test or pair.
5. Identify the specific resource/state and fix the root cause.

Bisection locates the source of state mutation, but does not replace analyzing resource ownership and lifecycles.

## 11. Process for Investigating a State-Dependent Failure

1. **Record the phenomenon:** test ID, build, environment, timestamp, order, and worker.
2. **Reproduce standalone:** check whether the test prepares sufficient state itself.
3. **Reproduce as a pair:** run suspected tests before/after the failing test.
4. **Map resources:** database, cache, files, queues, config, global state, and providers.
5. **Compare before/after:** determine what the preceding test created, modified, or deleted.
6. **Check setup/teardown:** fixture scope, cleanup on failure, and resets.
7. **Classify:** order dependency, race condition, external instability, product defect, or test harness defect.
8. **Fix root cause:** ownership, namespaces, fresh resources, transactions, locks, or clocks.
9. **Verify:** run standalone, shuffled order, repeated, and parallel as appropriate.
10. **Document:** describe root cause, remediation, and remaining limitations.

Do not simply reorder tests or add retries to turn the pipeline green. That leaves the dependency intact and can mask real failures.

## 12. Supporting Tools and Techniques

### 12.1. Test Runners

Test runners typically support:

- Running a specific test.
- Filtering by marker/tag.
- Re-running failed tests.
- Order randomization via plugins or flags.
- Parallel worker execution.
- Exporting logs/seeds for reproduction.

Exact options depend on the framework and installed plugins. Verify project configuration before running commands.

### 12.2. Resource Naming

Naming resources by run/test/worker helps:

- Locate data causing failures.
- Clean up accurately.
- Avoid collisions.
- Correlate logs with test reports.

### 12.3. Observability

Logs/traces should record:

- Test run ID and correlation ID.
- Resource ID or namespace.
- Worker/process.
- Request sequence and timestamps.
- Cleanup result.

Never log secrets, tokens, or unnecessary sensitive data.

### 12.4. Static Review and Code Review

When reviewing tests, watch for:

- Global mutable variables.
- Overly broad fixture scopes.
- Hard-coded IDs or file paths.
- Global cleanups.
- Unrestored environment variables.
- Tests reading data created by other tests.
- Queue consumers reading messages without correlation ID filtering.
- Unjustified retries/sleeps.

## 13. When Is Sharing State Acceptable?

Sharing state can be valid under control:

- Immutable reference data.
- Shared server or container where each test has its own session/namespace.
- Shared schema where each test owns records with distinct IDs and never modifies the same row.
- Shared cache with isolated keys and no global flushes.
- Exclusive resources protected by locks and intentional sequential scheduling.

Before sharing, answer:

1. Who owns the state?
2. Who may read and write it?
3. When does its lifecycle begin and end?
4. Can it be reset or recreated?
5. If a test fails mid-execution, what state remains?
6. Can other tests observe or mutate that state?

If these cannot be answered, state is being shared without a clear management contract.

## 14. Multi-Step Workflows and Independent Tests

A business flow may span multiple sequential states:

```mermaid
flowchart TD
    A["Create account"] --> B["Verify email"]
    B --> C["Log in"]
    C --> D["Execute transaction"]
    D --> E["Check history"]
```

This is a valid workflow test when the objective is verifying a user journey. You should:

- Create dedicated data for the entire workflow.
- Document which step creates state for the next.
- If a step fails, stop or report subsequent steps as blocked.
- Clean up all resources created by the workflow.
- Never allow other independent tests to rely on the workflow's account or transactions.

To test login independently, that test must create its own user or receive a separately managed fixture. Never require a registration test to run earlier in the suite.

## 15. Common Mistakes

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Mutable fixtures in broad scope | Later tests see mutations from earlier tests | Dedicated fixtures or immutable shared fixtures |
| Hard-coded IDs/emails | Data collisions across runs/workers | Per-test/per-run unique IDs |
| Truncating whole tables | Deletes other tests' data | Ownership/namespace-based cleanup |
| Assuming queues are empty | Misreads stale events | Correlation IDs and scoped consumers |
| Unrestored global config | Subsequent tests run under wrong settings | Inject config or restore in teardown |
| Running suite in fixed order only | Hidden dependencies go undetected | Random order and standalone runs |
| Using retries to mask failures | Hides state leakage or races | Investigate root cause and save all failures |
| Serializing all tests | Slow pipelines; product races missed | Isolate normal tests; lock only exclusive resources |
| Global resets in shared environments | Disrupts other teams | Dedicated DBs/namespaces or locked resets |
| Coupling separate tests implicitly | Hard to run standalone and maintain | Explicit workflow scenarios or self-contained setup |

## 16. Practice Exercises and Reference Answers

### Exercise 1 — Identifying State Leakage

Test A adds an item to a shared cart. Test B asserts a new cart must be empty. B fails only when run after A.

**Question:** What is the cause? State two fixes.

**Suggested Answer:** Both tests share a mutable cart. Use a fresh cart per test or unique cart IDs; if a fixture is shared, it must hold only immutable configuration.

### Exercise 2 — Database Cleanup

Test A deletes the entire `Orders` table after running. Test B runs concurrently reading its own order.

**Question:** Why is the cleanup wrong? What should change?

**Suggested Answer:** Cleanup disrespects ownership and can delete another test's data. Use separate databases/schemas/tenants or delete only order IDs created by the test.

### Exercise 3 — Order Dependence

A login test passes in the suite yet fails standalone because no user exists.

**Question:** Should the registration test be forced to run first?

**Suggested Answer:** No, if the two tests are meant to be independent. The login test creates its own user in Arrange. If the goal is registration followed by login, combine them into one workflow scenario.

### Exercise 4 — Race Condition

Two parallel tests reserve the last item. Both read stock = 1 and both succeed.

**Question:** Is this order dependency or a race condition? What should be tested?

**Suggested Answer:** It is a concurrency race condition. Create a barrier-synchronized concurrency test where two requests contend for the same stock; assert the invariant that only one reservation succeeds and stock stays non-negative. The product needs proper transactions/locking or concurrency control.

### Exercise 5 — Shared Queue

Test B reads the first message in a queue and fails randomly when Test A runs earlier.

**Question:** What is the proper isolation approach?

**Suggested Answer:** Use dedicated queues/topics/consumer groups if possible; otherwise attach unique correlation IDs and consume only messages belonging to Test B. Never purge the entire shared queue.

### Exercise 6 — Global Timezone

A test changes the process-wide timezone and fails before teardown. Subsequent tests evaluate dates and times incorrectly.

**Question:** How can this risk be reduced?

**Suggested Answer:** Avoid global timezones by injecting clocks/timezones into components. If globals must change, restore in `finally`/fixture teardown and avoid running config-mutating tests in parallel.

### Exercise 7 — Shared Sandbox Account

Multiple tests share one payment sandbox account; the provider throttles transactions per minute.

**Question:** Which factors need management?

**Suggested Answer:** Use separate accounts if available; otherwise manage quotas, run schedules, transaction references, API cleanup/voiding, correlation IDs, and concurrency limits. Document provider-imposed constraints.

### Exercise 8 — Distinguishing Workflows

A test creates an order, pays, and verifies transaction history sequentially.

**Question:** When is this a valid design?

**Suggested Answer:** Valid when the sequence is a single end-to-end scenario with a clear goal, dedicated data, explicit steps and postconditions, and shared cleanup. Invalid when three independent tests rely on each other's data via suite order.

## 17. Shared State Review Checklist

### Identification

- [ ] Identified all mutable state tests can read/write.
- [ ] Reviewed globals, singletons, databases, files, caches, queues, config, and external services.
- [ ] Distinguished immutable state from mutable state.
- [ ] Defined ownership and lifecycle for every resource.

### Isolation and Lifecycle

- [ ] Tests create their own required preconditions.
- [ ] Data uses unique IDs/namespaces when needed.
- [ ] Fixture scope matches mutability.
- [ ] Cleanup deletes only resources owned by the test.
- [ ] Teardown still executes on assertion failure or timeout.
- [ ] Resets do not affect other tests/teams.

### Order and Concurrency

- [ ] Test can run standalone.
- [ ] Outcome does not depend on preceding tests.
- [ ] Random/shuffled ordering has been tested.
- [ ] Repeated execution has been checked when flakiness appears.
- [ ] Parallel execution and race conditions have been considered.
- [ ] Dependent workflows are structured as explicit scenarios.

### Evidence

- [ ] Test ID, build, environment, seed, and order recorded during investigation.
- [ ] Correlation IDs link resources and events.
- [ ] Cleanup failures are observable.
- [ ] Test outcomes are not obscured by retries.
- [ ] Limitations from shared resources are documented.

---

## Key Takeaways

Shared state can live in global variables, singletons, databases, files, caches, queues, configuration, clocks, randomness, or external services. When multiple tests mutate state without managing ownership and lifecycles, outcomes can depend on order or timing. Distinguish order dependencies from race conditions; self-prepare preconditions, use unique data/namespaces, appropriate fixture scopes, and ownership-based cleanup. Detect dependencies via standalone execution, order shuffling, repeated runs, and parallel execution; investigate mutated resources before adding retries or forcing execution order. Multi-step workflows remain valid when structured as intentional scenarios. **A trustworthy suite controls the state each test reads, mutates, and leaves behind.**
