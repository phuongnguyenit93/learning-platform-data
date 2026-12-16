# Tests Independent of Execution Order and Other Cases' Outcomes

> **Chapter: Test Structure** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A good test must produce stable results when run alone, run after another test, or run alongside many tests in a suite. If a test only passes when run before another test, relies on leftover data, or alters state causing a subsequent test to fail, the test suite has hidden dependencies. Those dependencies create order-dependent tests, flaky tests, and hard-to-reproduce results. This lesson explains test independence, how to identify shared state and unintended side effects, how to organize setup/teardown, dedicated data and environments, as well as how to verify a suite can run in varying orders or in parallel while remaining reliable.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain test independence and why one test's outcome should not depend on another test.
2. Distinguish independent tests, order-dependent tests, flaky tests, and tests intentionally verifying a workflow sequence.
3. Identify sources of hidden dependencies: databases, files, caches, queues, global variables, clocks, random seeds, environments, and external services.
4. Design fixtures, setup, teardown, and cleanup to establish a deterministic initial state.
5. Use dedicated data, unique identifiers, and namespaces to prevent collisions across tests.
6. Prepare tests capable of running standalone, in randomized order, and in parallel where appropriate.
7. Investigate tests that only fail when run in a suite or only pass after running another test.
8. Know when to split tests and when a multi-step sequence is a valid test objective.
9. Record isolation boundaries and evidence to evaluate test suite reliability.

## 2. What Is Test Independence?

**Test independence** is the property that a test can execute within a defined scope without its outcome being governed by execution order or unintended side effects from other tests.

An independent test typically has these characteristics:

- Prepares its own required data and preconditions.
- Does not rely on data created by another test.
- Does not assume another test has or has not run beforehand.
- Does not leave behind state that alters the outcome of later tests.
- Can run standalone and be reproduced under the same conditions.
- Can run in parallel if resources and the environment support it.
- Cleans up resources it created itself, or uses a namespace with a clear lifecycle.

Independence does not mean every test must run in a completely separate sandbox. Some resources can be shared if designed safely, immutable, or suitably isolated. What must be avoided is uncontrolled shared state.

### 2.1. Example of an Order-Dependent Test

Suppose test A creates an account with email `test-user@example.test`. Test B tests logging in with that account but does not create the account itself.

- Run A then B: B passes.
- Run B alone: B fails because the account does not exist.
- Run B before A: B fails.
- Run the entire suite again: may fail because A cannot create an account with a duplicate email from the previous run.

Test B depends on test A and leftover data from a prior run. The suite result no longer accurately reflects each test's objective.

### 2.2. Order Independence and Outcome Independence

Two related aspects:

- **Order independence:** a test produces the same result whether run before or after other tests.
- **Outcome independence:** the pass/fail of another test does not alter the conditions or result of the current test.

For example, test B must not only work when test A passes. If A fails due to its own bug, B should still prepare its conditions and run unless there is a real product dependency.

### 2.3. Do Not Confuse with Business Workflow Testing

A multi-step workflow may intentionally depend on state:

1. Create order.
2. Pay.
3. Ship.
4. Complete order.

This is a valid test scenario or workflow test if the objective is verifying the end-to-end chain of actions. However, the steps should be expressed as one scenario with a shared precondition and objective, not split into fragmented test cases where the later test silently relies on the earlier test.

If test B needs A's outcome:

- Combine them into one intentional scenario; or
- Have B create its own initial state via an appropriate API/fixture; or
- Use seeded data with explicitly managed lifecycles.

## 3. Why Do Tests Need Independence?

Hidden dependencies degrade evidence quality and raise maintenance costs:

- **Unstable results:** the same test sometimes passes and sometimes fails depending on order.
- **Hard to reproduce:** developers running standalone cannot see the bug encountered in CI.
- **Hard to localize root cause:** a test failure may be caused by data left behind by an earlier test.
- **Cannot run safely in parallel:** tests contend over data or resources.
- **Slow pipeline:** the team is forced to run sequentially to avoid errors.
- **False positive:** the test reports an error due to leftover state rather than a product defect.
- **False negative:** the test skips setup because data from a prior test accidentally satisfies the pass condition.
- **Hard maintenance:** modifying or removing test A unexpectedly breaks test B.

A green suite only has meaning when each result can be explained. If tests only pass in one fixed order without a business reason, the suite is hiding risk.

## 4. Sources of Hidden Dependencies

### 4.1. Databases and Shared Data

This is the most common source:

- Tests create records without deleting them.
- Tests use fixed IDs/emails that collide across runs.
- Tests assume an empty table.
- A test mutates the state of a record that another test reads.
- Tests depend on specific sequence/auto-increment values.
- Overly broad test cleanup deletes another test's data.
- Transaction rollback does not cover operations running on other connections or services.

**Check questions:**

- Does the test create its own data?
- Are identifiers unique per test run?
- Is the initial state verified rather than merely assumed?
- Does cleanup delete only the data created by the test?
- Can parallel tests update the same record?

### 4.2. File System and Object Storage

- Multiple tests write to the same path.
- Temporary files are not deleted.
- Tests assume a file created by a prior run exists.
- Fixed filenames overwrite results.
- Tests read files in a working directory that depends on the machine or runner.
- Shared object storage buckets have colliding keys.

Use temporary directories or test-specific prefixes, check results within that scope, and clean up once finished.

### 4.3. Caches, Queues, and Events

- Shared cache keys cause tests to read stale values.
- Tests do not invalidate cache after changing data.
- Queues still hold messages from prior runs.
- Slow consumers cause later tests to read the wrong event.
- A test purges an entire queue, wiping another test's messages.
- Delayed events make assertions timing-dependent.

Use correlation IDs, dedicated topics/queues, or namespaces when feasible. When full isolation is not possible, filter by the test's identifier and clearly define observation windows.

### 4.4. Global Variables, Singletons, and Process State

- Tests modify environment variables without restoring them.
- Singletons retain cache or state between tests.
- Fake clocks are not reset.
- Shared random generators have their seed altered.
- Process-level locale/timezone is changed.
- Tests monkey-patch modules without restoring them.

These changes can affect other tests even without a shared database.

### 4.5. Network, External Services, and Shared Accounts

- Multiple tests share a sandbox merchant/account.
- Tests send email to the same mailbox and read the wrong message.
- Provider rate limits affect later tests.
- External services alter data or responses over time.
- One test creates a subscription/webhook without removing it.

If dedicated dependencies cannot be created, use correlation identifiers, control limits, clean up, and clearly document test limitations.

### 4.6. Time, Calendars, and Randomness

- Tests depend on the current date or machine timezone.
- Tests create tokens with overly short lifetimes.
- Tests rely on a scheduler running at an exact moment.
- Random data is unseeded or the seed is shared.
- Tests compare timestamps down to unguaranteed precision.

Use controllable clocks, separate seeds, and contract-aligned time intervals. Do not use arbitrary fixed waits to mask synchronization issues.

## 5. Principles for Designing Independent Tests

### 5.1. Arrange – Act – Assert

Organize tests into three parts:

1. **Arrange:** create data, dependencies, and initial state.
2. **Act:** perform one main action.
3. **Assert:** verify meaningful outcomes, states, and effects.

Each test must prepare its own Arrange. Do not rely on another test's Arrange.

```python
def test_user_can_sign_in(user_repository, auth_service):
    user = user_repository.create(
        email="signin-case-001@example.test",
        password_hash=hash_password("correct-password"),
        active=True,
    )

    result = auth_service.sign_in(
        email=user.email,
        password="correct-password",
    )

    assert result.authenticated is True
    assert result.user_id == user.id
```

The test creates its own required account. It can run standalone without needing a prior account registration test.

### 5.2. Each Test Owns Its Data

Prefer:

- Creating per-test data instead of relying on pre-existing data.
- Using unique IDs, emails, usernames, or correlation IDs.
- Recording created identifiers to clean up in the right scope.
- Avoiding updates to shared fixtures without a restoration mechanism.
- Avoiding unreproducible random data; if random, log the seed and input.

### 5.3. Establish Initial State Explicitly

Do not assume the database is empty, the cache is cleared, or the queue has no messages. Prepare explicit state and verify preconditions.

For example, instead of testing "balance is 100,000" on a shared seed account, create a dedicated account with an initial balance of 100,000 and verify it before executing the transaction.

### 5.4. Scoped Cleanup

Cleanup needs to:

- Delete only data created by the test.
- Run even when assertions fail or tests time out.
- Not depend on another test to clean up.
- Be safe to re-run.
- Report errors if cleanup fails.

Do not run commands that wipe entire tables/queues/buckets in environments shared by multiple tests or teams.

## 6. Setup, Teardown, and Fixtures

Fixtures are mechanisms for preparing and managing resources used in tests. Good fixtures reduce duplication without hiding dependencies.

### 6.1. Fixture Scope

| Scope | Lifecycle | When suitable |
| --- | --- | --- |
| Function/test | Created fresh per test and cleaned up after test | Mutable data requiring high isolation |
| Class | Shared within a class's test group | Immutable resources or controlled expensive setup |
| Module/file | Used within a test module | Shared test server/resource with isolated state |
| Session/run | Used across an entire test run | Immutable resources carrying no mutable state between tests |

The wider the scope, the greater the chance of state sharing. Do not choose a session-scoped fixture merely because setup is slow if the object can be mutated by tests.

### 6.2. Per-Test Fixture Example

```python
import pytest


@pytest.fixture
def user_repository(database):
    repository = UserRepository(database)
    created_ids = []

    def create_user(**values):
        user = repository.create(**values)
        created_ids.append(user.id)
        return user

    yield create_user

    for user_id in created_ids:
        repository.delete(user_id)


def test_active_user_can_sign_in(user_repository, auth_service):
    user = user_repository(
        email="active-001@example.test",
        password="correct-password",
        active=True,
    )

    result = auth_service.sign_in(user.email, "correct-password")

    assert result.authenticated is True
```

This is an illustrative example of a per-test lifecycle fixture. In real systems, passwords must be hashed using the application's mechanism; teardown must handle errors and related resources per the repository's API.

### 6.3. Teardown Must Be Safe

A good teardown does not:

- Delete data not owned by the test.
- Mask the original error with an unrelated cleanup exception.
- Assume setup always completed.
- Run only when the test passes.

If cleanup fails, preserve details to handle leftover junk data and prevent affecting later tests. Temporary namespaces with TTLs can reduce the risk of orphaned resources.

### 6.4. Avoid Fixtures with Excessive Hidden Behavior

Fixtures should not silently:

- Create multiple different account types and states.
- Toggle global feature flags.
- Call external APIs.
- Seed unrelated data.
- Execute a long workflow sequence.

When a fixture is overly complex, readers struggle to know what state the test starts from. Create clear factories with parameters expressing required conditions.

## 7. Isolating Databases and Transactions

### 7.1. Dedicated Databases or Schemas

Creating a separate database/schema per test run or worker reduces collisions:

- Each worker has its own namespace.
- Migrations run on the corresponding schema.
- Tests read/write only data belonging to their namespace.
- Cleanup can drop the exact schema after the run.

Infrastructure cost is higher, yet suitable for parallel runs or when verifying real databases.

### 7.2. Transaction Rollback

Some tests run inside a transaction and roll back after each test. This is fast and useful if all operations execute on the same transaction/connection.

Limitations:

- Services may open separate connections.
- Message queues or emails do not roll back with a database transaction.
- Background workers might read uncommitted/unrolled-back data.
- Transaction isolation may differ from production behavior.
- Tests needing to verify actual commits cannot rely solely on rollback.

Do not assume rollback covers all side effects. Understand the system's transaction boundaries.

### 7.3. Avoid Global Cleanup

A test should not truncate whole tables or reset an entire shared database while other tests are running. Use:

- Separate databases/schemas.
- Separate tenants or namespaces.
- Separate IDs with cleanup by ID.
- Test run IDs to filter data.
- Fixtures created and destroyed within the same scope.

### 7.4. Sequences and Auto-Increment IDs

Tests should not assume an ID always starts at 1 or equals a fixed value, unless the sequence itself is under test. Use the ID returned from creation and pass it into assertions.

## 8. Isolating Files, Caches, Queues, and Events

### 8.1. Files and Object Storage

- Use a dedicated temporary directory per test.
- Use unique filenames/prefixes.
- Do not read files created by other tests.
- Clean up only files/prefixes owned by the test.
- Verify files are closed/flushed before reading if writes are asynchronous.

### 8.2. Caches

- Use namespaced cache keys.
- Initialize cache state explicitly.
- Avoid global cache flushes when tests run in parallel.
- If the test objective is cache invalidation, verify the exact target key and related state.
- Avoid tying TTLs to real wall-clock time if a controllable clock can be used.

### 8.3. Queues and Events

- Attach correlation IDs or test run IDs.
- Use dedicated queues/topics when feasible.
- Filter messages by the test's ID.
- Determine consumer offsets or initial state.
- Do not purge messages belonging to other tests.
- Clean up messages and consumer groups by namespace.

If a broker is shared, tests must avoid assuming the queue is empty. Wait for the matching event by correlation ID instead of grabbing the first message.

## 9. Determinism: Clocks, Randomness, and Environment

Independent tests require reproducible conditions. If outcomes depend on time, randomness, or environment, control or record those factors.

### 9.1. Controlling Time

For example, a token expires after 15 minutes. Do not wait 15 minutes in a test. Use a clock abstraction or fake clock to set the point in time:

```python
from datetime import datetime, timedelta, timezone


class FakeClock:
    def __init__(self, now):
        self.now = now

    def current_time(self):
        return self.now

    def advance(self, delta):
        self.now += delta


def test_token_expires_after_configured_lifetime(token_service):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    clock = FakeClock(start)
    token_service.clock = clock

    token = token_service.issue(lifetime=timedelta(minutes=15))
    assert token_service.is_valid(token) is True

    clock.advance(timedelta(minutes=16))

    assert token_service.is_valid(token) is False
```

This example assumes the service allows clock injection. In real projects, verify boundary rules: at what exact timestamp the token expires and which components use the clock.

### 9.2. Random Seeds

If a test needs randomness:

- Use a dedicated seed per test.
- Log the seed on failure.
- Do not share a stateful random generator across tests.
- Prefer passing the generator into components rather than using global random state.
- Check properties/invariants rather than depending on one specific random value.

### 9.3. Environment Variables and Global Settings

If a test modifies process-level environment variables, timezone, locale, or feature flags:

- Save the previous value.
- Apply changes within the test scope.
- Restore in teardown/`finally`.
- Avoid running tests that mutate global settings in parallel.
- If parallelism is needed, isolate processes or inject per-test configuration.

## 10. Running Tests Standalone, Randomized, and in Parallel

A suite should be evaluated in multiple modes to uncover hidden dependencies.

### 10.1. Running Individual Tests Standalone

Pick suspected tests and run them independently multiple times:

- If a test fails alone yet passes in the suite, it may be relying on setup from another test.
- If a test passes alone yet fails in the suite, there may be shared state or ordering issues.
- If a test alternates pass and fail alone, check timing, randomness, dependencies, and environment.

### 10.2. Shuffling Execution Order

Run the suite with randomized order or varying seeds. When a failure occurs:

- Save the seed/execution order.
- Identify the test that ran immediately beforehand.
- Try running the failing test right after suspected tests.
- Look for shared resources or data.

Do not merely pin the order to keep the pipeline green; fix the root dependency or document an intentional workflow.

### 10.3. Parallel Execution

Running in parallel can uncover:

- Duplicate IDs/emails.
- Shared database records.
- Race conditions in fixtures/cleanup.
- Shared file paths or cache keys.
- Competing queue consumers.
- Mutated global state.

Parallelism is not mandatory for every suite. If tests examine race conditions, concurrency, or exclusive resources, design specific synchronization and oracles. Other tests should use separate resources.

### 10.4. Illustrative Run Commands

```bash
# Run a single test standalone
pytest tests/test_checkout.py::test_valid_checkout

# Run suite in randomized order if supported by plugin
pytest --randomly-seed=12345

# Run with multiple workers if appropriate plugin is installed
pytest -n 4
```

Commands depend on the project's framework/plugins. Do not assume random-order or parallel options are installed by default; check tooling and configuration before using.

## 11. Identifying Order-Dependent Tests

### 11.1. Common Symptoms

- Test fails when run alone yet passes in the full suite.
- Test passes alone yet fails after a specific test.
- Result changes when order changes.
- Test fails only when run in parallel.
- Test depends on specific IDs, timestamps, or pre-existing data.
- Deleting or renaming another test breaks the current test.
- Re-running the suite yields different outcomes.
- Skipping a test causes a later test to fail.

### 11.2. Investigation Process

1. Record test ID, build, environment, seed, and execution order.
2. Run the failing test standalone to determine whether it sets up all its own preconditions.
3. Run suspected tests before/after the failing test to identify relationships.
4. Inspect data, files, caches, queues, global state, and dependencies.
5. Check whether setup/teardown executes completely when tests fail.
6. Reproduce with minimal data and ordering.
7. Fix root cause: data ownership, fixture scope, cleanup, clock, randomness, or dependency.
8. Re-run standalone, shuffled suite, and parallel suite as appropriate.

### 11.3. Using Bisection to Find Polluting Tests

In large suites, bisect the test list:

- Run the first half followed by the failing test.
- Run the second half followed by the failing test.
- Narrow down the group changing the outcome.
- Continue until identifying the polluting test or group.

This method only locates the source of state mutation. You still must identify the specific resource and fix the root dependency.

## 12. Intentionally Dependent Tests and Proper Organization

Not every sequence of actions is wrong. Some test objectives require verifying workflows:

- Register → verify email → sign in.
- Create order → pay → ship.
- Create document → approve → publish.

Organize them as a clear test scenario or workflow:

1. One test/story with an end-to-end objective.
2. Dependent steps and states described within the same scenario.
3. Data and resources created specifically for the scenario.
4. Cleanup runs after the entire scenario finishes.
5. Failure reports show which step failed.

Avoid splitting a workflow into separate tests and relying on suite-wide run order. If a step needs reuse, turn its setup into an independently callable fixture/factory/API helper.

## 13. Isolation Does Not Mean Mocking Everything

Test independence often requires controlling dependencies, yet mocking the entire system can prevent the test from verifying integration behavior.

Choose isolation level by objective:

| Objective | Suitable approach |
| --- | --- |
| Verify pure logic | Unit test, fake dependencies or none |
| Verify service and persistence | Fake repository or dedicated test database |
| Verify transactions/constraints | Real database or test container |
| Verify message contracts | Appropriate test broker/consumer or contract test |
| Verify provider integration | Sandbox or contract-backed simulator |
| Verify end-to-end | Integration environment with dedicated test data |

A test can isolate data while still using a real database. The goal is removing unrelated interference while retaining the dependencies needed to prove the claim.

## 14. Test Independence Review Checklist

### Data and State

- [ ] Test creates or verifies its own initial data.
- [ ] Does not depend on data created by other tests.
- [ ] Uses unique IDs/namespaces when data could collide.
- [ ] Does not assume database, cache, or queue is empty.
- [ ] Cleanup affects only resources owned by the test.

### Setup and Teardown

- [ ] Fixtures have scopes matching state mutability.
- [ ] Setup is clear and hides no long workflows.
- [ ] Teardown runs even on test failure/timeout.
- [ ] Cleanup failures are recorded.
- [ ] Global state is restored.

### Time, Randomness, and Dependencies

- [ ] Clocks/timezones are controllable or recorded.
- [ ] Random seeds are isolated and reproducible.
- [ ] External dependencies are isolated or sandboxed per objective.
- [ ] Retries/rate limits do not affect other tests.
- [ ] Messages/events are filtered by correlation ID.

### Ordering and Parallel Execution

- [ ] Test can run standalone.
- [ ] Results do not depend on prior tests.
- [ ] Shuffled order execution has been considered.
- [ ] Parallel execution causes no unintended resource contention.
- [ ] Dependent workflows are grouped into intentional scenarios.

## 15. Application Exercises and Reference Answers

### Exercise 1 — Find the Hidden Dependency

Test B logs in using `test-user@example.test`. Test A creates this account. Test B only passes when run after A.

**Question:** State the cause and two ways to fix it.

**Suggested answer:** Test B depends on data created by A. Either have B create its own account via a separate fixture/factory; or organize A and B into a single workflow scenario if the objective is testing registration followed by login.

### Exercise 2 — Shared Cleanup

Test A creates a database record. Test B also creates a record. A's teardown truncates the entire table.

**Question:** What is the risk during parallel execution? How to fix it?

**Suggested answer:** A's teardown can delete data B is actively using. Use unique IDs and delete by ID, or separate databases/schemas per worker/test run. Never use global cleanup on shared resources.

### Exercise 3 — Test Only Fails in the Suite

One test changes the global timezone to UTC+7 without restoring it. A later test checks expiration dates and fails on a runner using UTC.

**Question:** What needs investigating and fixing?

**Suggested answer:** Inspect global timezone and test order. Inject clock/timezone per test; if a global setting must change, save and restore it in `finally`/teardown. Avoid running tests that mutate global timezone in parallel.

### Exercise 4 — Shared Queue

Test A sends an event to a queue. Test B reads the first message and assumes it is its own event.

**Question:** Why is test B not independent? What should be done?

**Suggested answer:** The queue may contain messages from A or prior runs. Use dedicated correlation IDs, separate queues/topics/consumer groups if suitable, filter for the exact event, and verify initial state. Cleanup must not purge other tests' messages.

### Exercise 5 — Distinguish Workflows from Hidden Dependencies

A scenario creates an order, pays, and ships in sequence.

**Question:** When is this a valid test and when is it an order-dependent test?

**Suggested answer:** Valid when all three steps form one workflow with an end-to-end objective, with setup and cleanup belonging to the scenario. It is a hidden dependency if they are standalone tests yet the payment test relies on the order-creation test running first without preparing its own state.

### Exercise 6 — Passes Alone, Fails in Parallel

Two tests both update the same account. Running each alone passes; running in parallel fails intermittently.

**Question:** What could the cause be and how to handle it?

**Suggested answer:** Shared state/race condition or shared fixture. Give each test its own account; if the objective is testing concurrency on the same account, design a dedicated concurrency test with synchronization, deterministic data, and its own oracle.

### Exercise 7 — Random Data

A test generates random usernames without logging the seed. When CI fails, developers cannot reproduce it.

**Question:** What needs changing?

**Suggested answer:** Use an isolated seed and log seed/input on failure; pass the random generator into the test; avoid shared global random state. If random values are unnecessary, use deterministic unique IDs derived from the test run.

### Exercise 8 — Fixture Scope

A session-scoped fixture creates a cart object. Multiple tests add/remove items from the cart.

**Question:** Why is this scope dangerous? Which scope should be chosen?

**Suggested answer:** Cart state gets mutated and persists across tests, making tests order-dependent. Use a function-scoped fixture or create a fresh cart per test. Only use session scope for immutable resources or resources isolated inside each test.

## 16. Example Process to Fix an Order-Dependent Suite

Suppose CI reports:

- Login test passes when run after registration test.
- Login test fails when run alone.
- Second run fails because email already exists.

Process:

1. **Record:** save test ID, build, order, data, and failure message.
2. **Reproduce:** run login test alone and after registration test.
3. **Locate shared state:** inspect user records, fixtures, and hardcoded emails.
4. **Clarify claim:** login test needs to verify authentication with a valid account.
5. **Fix setup:** login test creates its own account with a run-specific email.
6. **Fix cleanup:** delete only the account created by the test, not the whole table.
7. **Re-verify:** run standalone, shuffled suite, and parallel suite.
8. **Record outcome:** test no longer depends on registration test; data and cleanup are isolated.

Do not merely reorder tests so registration always runs first. That keeps the dependency intact and makes the suite fragile whenever tests are added or reordered.

## 17. Acceptance Criteria for an Independent Test

A test can pass review for independence when:

- Objective and oracle are clear.
- Preconditions are created or verified inside the test/scenario itself.
- No prior test needs to run first.
- Results do not rely on leftover data from previous runs.
- Resources are isolated or shared under control.
- Cleanup is scoped and safe.
- Test runs standalone with stable results.
- Changing suite order does not change outcomes.
- Parallel runs cause no contention outside the test objective.
- If intentional dependencies exist, they are structured as a workflow/scenario.

These are review criteria, not absolute guarantees. External dependencies, infrastructure, and distributed systems can still introduce variance; document conditions and limits clearly.

## 18. Pre-Completion Checklist

- [ ] Test has its own name and objective.
- [ ] Arrange creates sufficient data and preconditions.
- [ ] No dependency on order or outcome of other tests.
- [ ] Data and identifiers do not collide.
- [ ] Shared state, global settings, and singletons are controlled.
- [ ] Clocks, timezones, and random seeds are deterministic.
- [ ] Files, caches, queues, and external resources are isolated.
- [ ] Teardown/cleanup runs safely even on failure.
- [ ] Test gives consistent results standalone and in the suite.
- [ ] Shuffled order and parallel execution considered where appropriate.
- [ ] Dependent workflows organized into intentional scenarios.
- [ ] Evidence and environment limits documented.

---

## Key Takeaways

An independent test prepares its own conditions, owns or isolates its data, verifies behavior against an oracle, and leaves no state affecting other tests. Hidden dependencies typically stem from databases, files, caches, queues, global state, clocks, randomness, external dependencies, and unscoped cleanup. Use Arrange–Act–Assert, properly scoped fixtures, dedicated data/namespaces, controllable clocks and seeds, and safe teardown; then run tests standalone, shuffled, and in parallel where appropriate. A multi-step workflow remains valid when organized into a scenario with a clear objective and lifecycle. **Order independence makes every test result explainable, reproducible, and trustworthy.**