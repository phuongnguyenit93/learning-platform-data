# Avoiding Tests That Depend on Execution Order or Another Test's State

A reliable test must yield the exact same outcome when run alone, run within the full suite, run before or after any other test, and run in parallel under supported conditions. If a test passes only after another test has created data, warmed a cache, set a clock, or initialized a global variable, that test depends on external state it does not manage itself.

Such dependencies make test outcomes unpredictable. A test may pass on a developer's machine yet fail in CI; a suite may pass sequentially yet fail in parallel; one failing test can trigger a chain of downstream failures. Re-running tests repeatedly sometimes makes errors vanish without fixing the root cause.

Designing independent tests means each test prepares its own required preconditions, uses only data and resources it owns, verifies its own outcomes, and cleans up the state it created. Tests may share an environment or database, yet must never implicitly rely on mutations left behind by other tests.

This lesson guides you on identifying and eliminating order/state dependencies, designing isolated fixtures and data, managing setup/teardown, handling transactions and external resources, running safely in parallel, controlling time/randomness, and verifying test suite independence.

After this lesson, learners can:

- Recognize tests dependent on execution order, shared data, or global state.
- Distinguish intentional workflow tests from implicit dependencies between tests.
- Design each test with dedicated preconditions, data, expected results, and cleanup.
- Use fixtures, factories, builders, and data namespaces to isolate tests.
- Manage transactions, databases, files, queues, caches, and external services in tests.
- Write setup/teardown that stays safe even when assertions or setup fail.
- Design tests capable of running in parallel without data contention.
- Control clocks, random seeds, environments, and configurations to improve determinism.
- Detect flaky tests via shuffled ordering, repeated execution, and parallel runs.
- Trace isolation failures using test IDs, resource IDs, and before/after state evidence.

## 1. What Is Test Independence?

An independent test can execute in a supported environment without needing another test to run beforehand to create data or restore state. It declares and prepares its own preconditions, performs the action, verifies outcomes, and manages resources it created.

Independence does not mean every test must spin up fresh infrastructure from scratch. Multiple tests can share a test database, container, browser, or server. What matters is isolating mutable data and state while preventing tests from relying on side effects of other tests.

### 1.1. Characteristics of an Independent Test

- Runs alone and yields the right result.
- Does not require another test to run before or after it.
- Creates or declares its own required initial data.
- Does not depend on IDs, files, cache entries, or accounts created by other tests.
- Does not leave unmanaged mutable state outside its ownership scope.
- Can re-run after failing without manually resetting the entire environment.
- Does not overwrite data or contend unexpectedly over resources during parallel runs.
- Cleanup never deletes data or resources owned by other tests.

### 1.2. An Independent Test Is Not Necessarily a Single-Step Test

One test can verify multiple steps inside a single workflow, such as creating an order, paying, and cancelling it. This remains an independent test if it creates its own order, controls payment, verifies each step, and cleans up its own data.

Problems arise when Test A creates an order, Test B relies on that order's ID to pay, and Test C relies on B's resulting state to cancel. Then Tests B and C cannot run alone or change order. If the goal is end-to-end workflow testing, keep the steps inside one test or one scenario with a clear lifecycle.

### 1.3. Implicit Dependency Diagram

```mermaid
flowchart LR
    A[Test A: create user] --> B[Test B: log in user]
    B --> C[Test C: delete user]
```

If each test depends on the previous one, the suite only works in one fixed order. Independent design transforms this into:

```mermaid
flowchart TD
    A[Test A: create dedicated user → verify → cleanup]
    B[Test B: create dedicated user → log in → cleanup]
    C[Test C: create dedicated user → delete → verify]
```

Each test can run alone, in any order, or in parallel when underlying resources permit.

## 2. Signs of Order- or State-Dependent Tests

Symptoms often appear at multiple levels:

- Test passes alone but fails inside the suite.
- Test passes in default order but fails when shuffled.
- Test passes sequentially but fails when run in parallel.
- Re-running a failed test passes without code changes.
- One failing test causes many subsequent tests to fail due to leftover data.
- Test requires an "initializer" test to run first to create users, records, or configuration.
- Test passes only after manually wiping databases, caches, or temp directories.
- Test depends on fixed IDs or data left over from an earlier run.
- Results change with timezone, execution date, random seed, or environment.
- One test's cleanup wipes out another test's data.

### 2.1. Distinguishing Product Bugs from Isolation Bugs

A test failing in a suite does not automatically prove a product bug. Check:

1. Does the test pass when run alone under the same configuration?
2. Do results change when execution order is reversed?
3. Do tests share IDs, accounts, files, queues, or cache keys?
4. Did another test modify or delete state read by the current test?
5. Were resources left uncleaned from an earlier run?
6. Does the error repeat when running in parallel?

If it fails only in one order or alongside other tests, prioritize investigating shared state and fixture lifecycles.

### 2.2. Failure Cascades

A failure cascade happens when one test corrupts shared state and causes numerous subsequent tests to fail. For example, a user-creation test fails before saving, yet later tests assume the user already exists. Downstream failures may merely be symptoms.

During investigation, locate the first failure in the chain and the state mutated at that moment. Do not patch downstream tests with defensive workarounds when the root cause is the first test failing to manage its own data.

## 3. Common Sources of Shared State

Shared state is state readable or writable by multiple tests. It does not live solely in the database.

| State source | Dependency example | Common isolation technique |
|---|---|---|
| Database | Same email, order ID, or config row | Dedicated fixtures, unique IDs, separate transactions or schemas |
| File system | Multiple tests writing to `output.csv` | Dedicated temp directory per test |
| Cache | Later test reads entry warmed by earlier test | Dedicated cache keys or controlled cache reset |
| Queue/topic | Stale messages left in queue | Dedicated queues/subscriptions, correlation IDs, controlled drain |
| Process/global variable | Static counters, mutable singletons | Reset or create fresh instances |
| Environment/config | Test alters env var without restoring | Scoped config and restore in teardown |
| Clock/timezone | Test mutates clock or relies on current date | Clock injection, fixed clocks, explicit timezones |
| Randomness | Unseeded random data generation | Fixed seeds or log seeds on failure |
| External account | Multiple tests mutating one sandbox account | Dedicated accounts/tenants or intentional resource locking |
| Browser/session | Shared cookies, local storage, or tabs | Dedicated browser contexts/profiles |
| Port/process | Tests binding the same fixed port | Dynamic ports or resource allocators |
| Rate limit/quota | One test exhausts quota causing others to throttle | Separate quotas, mocks, or controlled scheduling |

### 3.1. Shared Immutable State vs. Shared Mutable State

Immutable data can be shared safely—such as schemas, constants, or verified read-only fixtures. Mutable data must be tightly managed because one test can modify it and affect others.

Not all shared state is dangerous. A shared test database remains safe if each test creates isolated data and avoids out-of-scope queries or cleanup. Conversely, one tiny static variable can cause massive coupling if every test mutates it.

## 4. Designing Preconditions for Each Test

Preconditions describe the state that must exist before an action runs. An independent test must create or verify its own preconditions.

### 4.1. Preconditions Must Be Specific

Instead of writing:

> A valid user exists in the system.

Write:

> The test creates a new user with a unique email in the test's namespace, status `ACTIVE`, role `CUSTOMER`, and a known test password. Do not use accounts created by other tests.

Specific preconditions clarify data sources and eliminate hidden assumptions.

### 4.2. Arrange – Act – Assert

The Arrange–Act–Assert (AAA) pattern clarifies test lifecycles:

1. **Arrange:** create initial data and state.
2. **Act:** execute the behavior under test.
3. **Assert:** verify outcomes and relevant invariants.

Cleanup can live in teardown or a `finally` block, yet must be defined as part of the test lifecycle.

```javascript
test("a customer can read their own order", async () => {
  const customer = await fixtures.createCustomer();
  const order = await fixtures.createOrder({
    customerId: customer.id,
    status: "PAID"
  });

  const response = await api.as(customer).get(`/orders/${order.id}`);

  expect(response.status).toBe(200);
  expect(response.body.orderId).toBe(order.id);
  expect(response.body.customerId).toBe(customer.id);
});
```

Illustrative example: `customer` and `order` are created in the same test, so it does not require a registration or order-creation test to run beforehand.

### 4.3. Do Not Use Current Environment State as an Implicit Precondition

Assumptions like "the database is empty," "the cache was cleared," "the queue has no messages," or "the sandbox account is unlocked" must be controlled explicitly. If a test requires a clean environment, provide an isolated environment or verified reset rather than relying on someone having run manual cleanup.

## 5. Fixtures, Factories, and Builders

A fixture is data or a resource prepared for test consumption. Factories and builders help construct structured fixtures and reduce code duplication.

### 5.1. Good Fixtures

- Named after the state or purpose they express.
- Create only the minimal required data.
- Return IDs/handles for exact reference by the test.
- Never silently use another test's data.
- Have clear lifecycles: function, test, class, worker, or suite.
- Clean up strictly within their ownership scope.

### 5.2. Factories and Builders

Example:

```javascript
const customer = await customerFactory.create({
  status: "ACTIVE",
  role: "CUSTOMER"
});

const order = await orderFactory.create({
  customerId: customer.id,
  items: [{ sku: "SKU-TEST-01", quantity: 2 }]
});
```

Factories should generate valid defaults and allow overriding test-relevant attributes. Avoid factories that silently spawn excessive secondary records or call external services unknown to the test.

### 5.3. Shared Fixtures

Wide-scoped fixtures like session or worker scopes save time, but if mutable, evaluate carefully:

- Do any tests mutate the fixture?
- Do other tests read post-mutation state?
- Is it completely reset between tests?
- Can parallel runs share the same instance?

Read-only fixtures may be shared. Mutable fixtures should be created per test or expose explicit reset APIs.

### 5.4. Avoid Overly Clever Fixtures

A fixture hiding numerous actions—creating users, placing orders, charging payments, emitting events, and warming caches—obscures the test's true preconditions. Surface actions that influence expected results. Fixtures may encapsulate technical plumbing, yet must never conceal critical business conditions.

## 6. Dedicated Test Data and Namespaces

Test data needs sufficiently unique identifiers so runs do not overwrite one another.

### 6.1. Generating Unique IDs

Combine:

- Test run ID.
- Worker/process ID.
- Test case ID.
- Framework-provided unique suffixes.

Example logical key:

```text
testRun-2026-12-10/worker-03/USER-LOGIN-04/customer
```

This is an illustrative identifier; never embed personal info or secrets into IDs. The goal is separating data across test runs and workers.

### 6.2. Avoid Fixed Emails or Business Keys When Collisions Are Possible

Emails like `test@example.com` or order codes like `ORD-001` frequently trigger uniqueness failures under repeated or parallel runs. Generate unique values per test while preserving valid structure for validation checks.

If testing duplicate email handling, generate one unique email for the test and submit that exact email twice inside the same test. There is no need for a suite-wide fixed email.

### 6.3. Minimal and Targeted Data

Create only the records required for verification. Overly broad data can make tests depend on default ordering, sorting, or leftover rows. For list/search tests, create a small distinct set and query within the test's namespace.

### 6.4. Seed Data

Shared seed data is safe only when managed as immutable, versioned data initialized before the suite runs. If a test modifies a seed record, copy it or create a dedicated record. Never let one test mutate seed data while expecting subsequent tests to see the initial state.

## 7. Responsible Setup and Teardown

Setup prepares conditions before the test; teardown releases resources afterward. Both must remain safe when errors occur.

### 7.1. Setup

Setup should:

- Create exact required fixtures.
- Confirm data readiness before the test uses it.
- Retain handles/IDs for cleanup.
- Avoid depending on prior tests.
- Abort early if setup fails partially rather than proceeding in a half-baked state.

### 7.2. Teardown

Teardown should:

- Delete or reset only resources owned by the test.
- Execute even when assertions fail or exceptions occur.
- Close connections, files, browser contexts, and auxiliary servers.
- Stop workers or consumers started by the test.
- Release locks/semaphores and restore environments/configs.
- Report cleanup failures without masking the primary error.

### 7.3. Cleanup in `finally`

```javascript
const resources = [];

try {
  const customer = await fixtures.createCustomer();
  resources.push(() => fixtures.deleteCustomer(customer.id));

  const order = await fixtures.createOrder({ customerId: customer.id });
  resources.push(() => fixtures.deleteOrder(order.id));

  await exerciseOrderFlow(order.id);
} finally {
  for (const cleanup of resources.reverse()) {
    await cleanup();
  }
}
```

Register cleanup right after creating each resource so that if a subsequent creation step fails, previously created resources are still cleaned up. Illustrative examples should be extended with error aggregation matching the project's framework.

### 7.4. Cleanup Must Not Delete Other Tests' Resources

Avoid cleanup commands like "delete all users whose email starts with test" when multiple workers share that namespace. Each test should delete by its own IDs or dedicated namespace. If a full environment wipe is required, perform it at the environment level only when no other tests are running.

## 8. Database Isolation

The database is the most common source of order dependence because multiple tests read and write the same tables.

### 8.1. Strategies

| Strategy | How it works | Notes |
|---|---|---|
| Transaction per test | Each test runs in a transaction and rolls back afterward | Does not cover operations across separate connections or real commits |
| Schema/database per test | Each test or worker gets an isolated data area | Resource-heavy; requires creation and teardown management |
| Namespace/tenant per test | Each test uses a dedicated tenant or partition | All queries and cleanup must stay scoped |
| Unique records | Data carries unique IDs inside a shared database | Requires precise cleanup and querying |
| Ephemeral database/container | Spins up dedicated DB per suite or test group | Strong isolation at higher startup cost |

No single strategy fits every test type. Choose by goal: unit tests can use fake repositories; integration tests need real databases; tests verifying real commits/rollbacks must not rely entirely on framework-wrapped transaction rollbacks.

### 8.2. Limits of Per-Test Transaction Rollback

Per-test transaction rollback simplifies cleanup, yet can mislead:

- Asynchronous workers on separate connections cannot see uncommitted transactions.
- Message consumers may execute outside the test transaction.
- Production code may commit or open independent transactions.
- Tests fail to prove post-commit durability.
- Certain DDL operations or external side effects do not roll back with the transaction.

For tests verifying commit behavior or transaction boundaries, choose appropriate isolation and re-read from an independent connection.

### 8.3. Checking Initial State

Never assume tables are empty. Create dedicated records, query by ID, and verify state prior to Act. If preconditions fail, the test must fail during setup with a clear message rather than continuing and failing at an unrelated assertion.

### 8.4. Cleaning Up Relational Data

Delete in foreign-key dependency order or use verified cascades. If cleanup fails, log leftover IDs for investigation. Never hide cleanup failures, as they can pollute subsequent runs.

## 9. Isolating Files, Caches, and Process State

### 9.1. File System

- Create a dedicated temporary directory per test.
- Never use fixed filenames in a shared directory.
- Close file handles prior to cleanup.
- Ensure tests do not accidentally read stale output.
- Clean up directories even when tests fail.

### 9.2. Cache

- Use dedicated cache keys or namespaces.
- Evict exact keys rather than flushing global caches while other tests run.
- Verify cache hits/misses intentionally.
- Control TTLs and clocks when testing time-based rules.
- Never assume the cache was warmed by a prior test.

### 9.3. Global Variables, Singletons, and Static State

Static fields, mutable singletons, global registries, and module-level caches persist across multiple tests in the same process. You must:

- Instantiate fresh objects when possible.
- Expose reset APIs for tests.
- Restore initial values after each test.
- Prevent tests from mutating global config without restoring it.
- Run tests in reverse order to detect state leaks.

### 9.4. Environment Variables and Configuration

If a test alters `TZ`, locale, endpoints, or feature flags, restore them afterward. Avoid running parallel tests that simultaneously mutate process-wide environment variables. When differing configs are required, run in separate processes or inject config per instance.

## 10. Isolating Queues, Events, and Background Workers

Message queues preserve state beyond test completion if messages remain unconsumed or unacknowledged.

### 10.1. Correlation IDs and Dedicated Queues

- Assign each test a unique correlation ID.
- Consumers fetch only messages belonging to the designated test or namespace.
- Use dedicated topics/subscriptions when strong isolation is needed.
- Never pull "whatever next message" from a shared queue assuming it belongs to your test.

### 10.2. Condition-Based Waiting Instead of Fixed Delays

When awaiting event processing, poll by correlation ID or wait on a bounded signal. Never sleep a fixed duration and read the first message off the queue.

### 10.3. Consumer Cleanup

- Stop test-created consumers.
- Wait for workers to finish or cancel safely.
- Ack/nack messages with proper semantics.
- Never purge messages owned by other tests.
- Record unprocessed event IDs if cleanup cannot complete.

### 10.4. Eventual Consistency and Test Independence

Tests may await projection convergence, yet waiting must be bound to the test's own resource ID/version. Never rely on prior tests having emitted events or workers having pre-warmed projections.

## 11. Isolating Browsers and Sessions

UI tests can carry over cookies, local storage, tabs, or login sessions from prior tests.

Best practices:

- Create a dedicated browser context/profile per test or worker.
- Initialize sessions matching exact preconditions.
- Never share mutable accounts across parallel tests if actions alter profiles or permissions.
- Clear cookies/local storage when tests require logged-out state.
- Close tabs/contexts and free browser resources in teardown.
- Avoid reusing the same download path or filename.

If login is expensive and uses verified storage state, read-only state can be reused for tests that do not mutate sessions. When tests change passwords, roles, or tokens, dedicate separate sessions.

## 12. Running Tests Safely in Parallel

Parallel execution shrinks suite duration yet exposes shared state and resource conflicts.

### 12.1. Prerequisites for Parallel Execution

- Tests own dedicated data or namespaces.
- Setup/teardown never affects other tests' resources.
- No shared mutable fixtures.
- No reliance on execution order.
- Ports, file paths, queues, and accounts are allocated independently.
- The system under test supports configured concurrency levels.
- Tests enforce reliable timeouts and cleanup.

### 12.2. Worker-Scoped Resources

Expensive resources like browsers or database schemas can be initialized once per worker. Even then, each test inside that worker still requires isolated data. Worker scope does not permit tests in the same worker to overwrite a single shared record.

### 12.3. When Are Test Resource Locks Needed?

If a sandbox account or hardware device cannot be cloned, use resource locks to serialize tests needing that resource. Locks must have timeouts and cleanup. Lock only the minimal scope; never serialize an entire suite when only a handful of tests share a resource.

### 12.4. Avoid Using Ordering to Mask Contention

Running a group of tests in a fixed sequence can hide race conditions. If a resource genuinely supports only one client at a time, model that constraint with explicit locks or dedicated environments and document why.

## 13. Controlling Time, Timezones, and Randomness

Tests can depend on current date, system clock, random order, or generated data.

### 13.1. Clock Injection

Instead of reading the system clock directly inside business logic, inject a `Clock` so tests control timestamps.

```javascript
class FixedClock {
  constructor(instant) {
    this.instant = new Date(instant);
  }

  now() {
    return new Date(this.instant);
  }
}

test("expires a reservation at the deadline", async () => {
  const clock = new FixedClock("2026-12-10T10:00:00Z");
  const service = new ReservationService(repository, clock);
  // Arrange deadline relative to the fixed instant, then assert explicitly.
});
```

Tests no longer depend on execution date. For tests checking elapsed time or real schedulers, distinguish fake clocks from monotonic clocks and real wall time.

### 13.2. Timezones and Locales

- State timezones explicitly in test data.
- Never assume test machines run UTC or a specific locale.
- Test date boundaries and daylight saving time if within scope.
- Restore timezone configurations after tests.
- Prefer offset-aware timestamps or UTC where appropriate.

### 13.3. Random Seeds

Random data helps explore broad inputs yet needs reproducibility:

- Log the seed per test run.
- Print seeds and generated inputs on failure.
- Support re-running with the exact seed.
- Do not rely on randomness to build critical conditions without domain bounds.
- For property-based exploration, save counterexamples for reproduction.

### 13.4. Shuffling Test Order

Running suites in seeded random order exposes order-dependent tests. On failure, preserve the seed to reproduce. Shuffling is a detection tool, not a substitute for fixture isolation.

## 14. External Dependencies and Sandboxes

External services hold state across tests: payment sandboxes, email accounts, cloud buckets, SaaS workspaces, or rate limits.

Strategies:

- Use dedicated sandboxes/test accounts if supported by the provider.
- Create resources with unique IDs and clean up within scope.
- Mock/stub in unit tests when real integration is not the goal.
- Run scoped contract/integration tests for live connections.
- Record request IDs, provider references, and final states.
- Never assume client-side deletes erase all provider state.
- Bound concurrency per provider quotas and policies.

If tests share a single payment account, one test can alter balances or verification status and break another test. Isolate accounts or coordinate shared resources explicitly.

## 15. Independent Tests and Multi-Step Workflows

Multi-step workflows can be tested within a single test case or scenario with explicit state.

### 15.1. Keep Dependent Steps Inside One Scenario

Example:

```text
Arrange: create dedicated customer and cart
Act 1: submit cart
Assert 1: order is in PENDING status
Act 2: confirm payment via payment stub
Assert 2: order is in PAID status
Act 3: cancel order per policy
Assert 3: status and refund are accurate
Cleanup: delete scenario-created data
```

Steps have genuine business dependencies, yet the entire scenario prepares and manages its own lifecycle. Never split them into three separate tests where later tests depend on prior tests' outputs.

### 15.2. When to Split Tests

If workflows are long and involve multiple components, split them into dedicated unit/integration tests with tailored fixtures for each. Each test builds its input state directly rather than running the whole workflow just to reach a state.

### 15.3. Shared Test Context

Frameworks may offer a context shared across steps within one scenario. That suits steps belonging to one single test. Never turn context into suite-wide global state or let other scenarios reuse mutable state.

## 16. Verifying Test Suite Independence

Independence should be tested deliberately rather than assumed from code structure.

### 16.1. Running Tests Individually

Pick critical tests and run each alone in a clean environment. If one fails because data from another test is missing, the test is not independent.

### 16.2. Running in Shuffled Order

Run the suite with multiple shuffle seeds. When failures occur, record the seed and test order to reproduce.

### 16.3. Running in Parallel

Run tests at supported parallelism levels. Uniqueness errors, file collisions, shared accounts, and cache contamination commonly surface here.

### 16.4. Repeating Sensitive Tests

Run a test repeatedly with identical data and configuration. If outcomes vary, inspect races, clocks, randomness, background workers, and cleanup. Never raise retry counts just to force a pass.

### 16.5. Running After an Intentionally Dirtying Test

You can build a harness test verifying teardown: Test A creates data and terminates early intentionally; Test B runs next and confirms it remains unaffected. This is helpful for resource lifecycles, yet keep it within a clearly scoped harness rather than chaining regular business tests.

## 17. Analyzing and Fixing Flaky Tests

A flaky test produces inconsistent results under seemingly equivalent conditions. Order dependence is one cause, though not the only one.

### 17.1. Classifying Root Causes

- Shared data or incomplete cleanup.
- Race conditions and non-deterministic schedules.
- Unstable external dependencies or networks.
- Clocks/timezones or overly tight deadlines.
- Unseeded random inputs.
- Queues/eventual consistency lacking condition-based waits.
- Tests sharing browser/session/process state.
- Exhausted resource pools or quotas.
- Assertions relying on ordering unguaranteed by contract.

### 17.2. Investigation Workflow

1. Record test ID, run ID, worker ID, and seed.
2. Run the failing test alone with identical config.
3. Run the suite in default and shuffled order.
4. Run in parallel to expose contention.
5. Collect before/after data and state.
6. Identify which test or worker created/mutated related resources.
7. Fix ownership, fixtures, or synchronization at the root cause.
8. Re-run the exact execution modes that exposed the failure.

### 17.3. Do Not Mask Flaky Tests with Retries

Retries can cushion transient infrastructure blips when explicitly tracked and reported. However, if a business test fails randomly and gets retried until passing, suite results hide races or shared state. Report retry counts and flakiness rates separately; never count a retried pass as if the first run were stable.

## 18. Independence Verification Matrix

| ID | Execution mode | What to detect | Expected result |
|---|---|---|---|
| ISO-01 | Run test alone | Missing preconditions created by other tests | Test prepares own data and passes |
| ISO-02 | Run after arbitrary test | Reliance on leftover state | Outcome unchanged |
| ISO-03 | Shuffle order with seed | Order dependence | Suite passes or failure reproduces for fixing |
| ISO-04 | Run in parallel | Data/resource collisions | No overwriting or deleting other tests' data |
| ISO-05 | Repeat with same seed | Randomness/time/races | Outcome reproducible |
| ISO-06 | Setup fails midway | Leaked partial resources | Created parts cleaned up and setup error reported |
| ISO-07 | Assertion fails | Skipped teardown | Resources still released |
| ISO-08 | Cleanup fails | Masked cleanup failures | Error reported and leftover resources identified |
| ISO-09 | Background event arrives late | Queue contamination | Test receives only events matching its resource/correlation |
| ISO-10 | Test alters clock/config | Unrestored global state | Next test sees original configuration |

## 19. Independent Test Case Template

```markdown
## Test ID: ISO-ORDER-01

- Requirement/Rule ID:
- Component/API:
- Test owner:
- Isolation scope:
- Parallel-safe: yes/no and reason

### Preconditions and fixture ownership
- Data created by this test:
- Shared immutable fixture:
- External resources:
- Initial state:

### Arrange
- Create unique test namespace/IDs:
- Seed required records:
- Configure clock/random/environment:
- Verify preconditions:

### Act
- Operation under test:
- Request/correlation ID:

### Assert
- Expected result:
- Business invariants:
- No dependency on other test output:

### Cleanup
- Resources owned by this test:
- Cleanup order:
- Cleanup behavior if setup/assertion fails:
- Evidence for leftover resources:

### Reproducibility
- Test run/worker ID:
- Random seed:
- Execution order/parallel mode:
- Environment/version:
```

## 20. Common Mistakes

**Using a prior test to create data for a later test.** This locks execution order and keeps the later test from running alone. Create fixtures per test or merge dependent steps into one scenario.

**Using fixed IDs.** Repeated or parallel runs hit uniqueness conflicts. Generate IDs per test/run namespace.

**Assuming an empty database.** Environments may retain data from previous runs. Create dedicated records and query by ID; if an empty environment is genuinely needed, perform controlled resets.

**Overly broad cleanup.** Deleting all test data can wipe out another worker's resources. Clean up by ownership/ID.

**Cleaning up only when tests pass.** Assertion failures leave data behind and pollute the suite. Use teardown/`finally` and register cleanup right after resource creation.

**Using transaction rollback for every test type.** This can mask real commits and miss other connections/workers. Choose isolation based on test objectives.

**Sharing mutable singletons or browser sessions.** Prior test state leaks into subsequent tests. Create dedicated instances/contexts or perform verified resets.

**Using sleeps to wait for state.** Waiting durations do not prove conditions are met. Poll conditions with deadlines or use reliable signals.

**Running sequentially to hide races.** Passing sequentially does not prove parallel safety. Test concurrency at supported levels.

**Retrying until passing.** Retries mask flaky tests and distort reports. Investigate root causes, track retry counts, and isolate transient failures.

**Omitting seeds or execution order.** Random bugs cannot be reproduced. Save seeds, test ordering, workers, and inputs.

## 21. Test Independence Review Checklist

- Can the test run alone without another test creating data?
- Are preconditions created or verified within the test itself?
- Do mutable data items carry dedicated namespaces/IDs?
- Is the test free of dependence on data left over from prior runs?
- Are shared fixtures genuinely immutable?
- Does setup halt clearly on mid-setup failure?
- Is cleanup registered right after creating each resource?
- Does teardown execute when assertions or actions fail?
- Does cleanup delete only test-owned resources?
- Do database transactions fit the test objective?
- Are files, caches, queues, browsers, and external accounts isolated?
- Are clocks, timezones, environments, and random seeds controlled/restored?
- Do tests run in parallel without collisions?
- Do barriers, latches, and polling enforce deadlines?
- Have shuffled ordering and repeated execution been verified?
- Are flaky retries reported separately and investigated?
- Does evidence retain run ID, worker ID, resource ID, and seed?

## 22. Self-Check Questions

1. Why might a test that passes alone yet fails inside a suite be order-dependent?
2. How does shared immutable state differ from shared mutable state?
3. When should multiple steps be combined into one workflow test rather than split into dependent tests?
4. Why is per-test transaction rollback unsuitable for all integration tests?
5. When should cleanup be registered to avoid leaks if setup fails?
6. How do you isolate tests sharing a database while still running in parallel?
7. Why is retrying until passing not a fix for flaky tests?
8. What information must be preserved to reproduce a shuffle/random failure?

**Suggested answers:**

1. An earlier test may have created or mutated data that the current test implicitly relies on; running alone lacks that state, yielding a different outcome.
2. Immutable state never changes and can be shared when strictly read-only; mutable state can be modified by other tests and cause cross-contamination.
3. When steps share genuine dependencies within one business workflow and the objective is testing the full flow; the scenario prepares and cleans up all its own data.
4. Workers/connections outside the transaction cannot see uncommitted data; code may commit or open separate transactions; outer rollback can mask durability and transaction behavior under test.
5. Immediately after creating each resource, so if the next step fails, previously created resources still get cleaned up.
6. Use unique IDs/namespaces, dedicated fixtures, ownership-scoped queries/cleanup, and avoid shared mutable records; lock only un-cloneable resources.
7. Retries mask races/shared state and fabricate false passes; root causes must be fixed and retries tracked separately.
8. Random seed, test order, test/run ID, worker ID, environment, resource IDs, and before/after states.

## 23. Takeaways for Avoiding Order or State Dependence

- Every test must prepare its own preconditions and manage its own data/resources.
- Intentional workflow dependencies belong inside a single scenario with a clear lifecycle.
- Separate shared immutable fixtures from shared mutable state.
- Use dedicated IDs and namespaces; never assume databases, caches, or queues are empty.
- Setup/teardown must stay safe on mid-execution errors, and cleanup touches only test-owned resources.
- Pick database isolation strategies matching objectives; transaction rollback does not replace all integration tests.
- Isolate files, caches, queues, browsers, accounts, clocks, configs, and randomness.
- Run in parallel once resources are isolated; lock intentionally when resources cannot be cloned.
- Use shuffling, repetition, and parallel runs to expose hidden dependencies.
- Never use retries or fixed ordering to mask flaky tests.
- Preserve seeds, run IDs, worker IDs, resource IDs, and state evidence to reproduce failures.
# Avoiding Tests That Depend on Execution Order or Another Test's State

In **VALIDATION_TESTING_TEST_DESIGN**, every test case must establish its own initial conditions, execute one focused action, and verify outcomes independently. A reliable test must yield the exact same outcome when run alone, run within the full suite, run before or after any other test, and run on parallel workers within the defined environment scope.

An order-dependent test occurs when a test's outcome changes depending on which test ran before it. A state-dependent test occurs when a test relies on data, configuration, or state created or left behind by another test. Both patterns often appear together: Test A creates an account or alters a setting; Test B assumes that account or setting already exists.

Such tests make suites hard to reproduce. They may pass alone yet fail in CI, fail only on one shard, or change results after adding an unrelated new test. Fixing them starts by clarifying preconditions, fixture ownership, shared state sources, and cleanup lifecycles; then verifying via isolated runs, reversed ordering, and parallel execution.

After this lesson, learners can:

- Identify tests dependent on order, data, or global state.
- Distinguish intentional business dependencies from implicit dependencies across test cases.
- Establish initial state per test using fixtures or factories.
- Scope databases, caches, sessions, clocks, queues, and files to each test.
- Avoid fixed IDs, shared mutable data, and order-based assertions.
- Design setup/teardown that stays safe on pass, fail, or timeout.
- Diagnose tests failing only within a suite or during parallel execution.
- Use random order, repetition, and parallel runs to detect cross-contamination.
- Refactor dependent tests into independent tests or targeted integration scenarios.
- Maintain traceability from requirements to fixtures, actions, expected results, and evidence.

## 1. What Is an Order- or State-Dependent Test?

An independent test does not need another test to prepare data or restore state before it runs. Tests may share infrastructure, yet must control the scope of data and state they read or mutate.

### Order Dependence

Test B passes only if Test A runs beforehand:

~~~text
Test A:
    create customer "customer-100"

Test B:
    order = findCustomer("customer-100")
    assert order exists
~~~

Test B does not create the required customer itself. Run alone, it fails; when the suite runs A before B, it passes.

### State Dependence

A test may create its own data yet still depend on leftover state:

~~~text
Test A:
    set featureFlag "newCheckout" = true

Test B:
    result = checkout()
    assert result uses new checkout flow
~~~

If Test B does not declare or set the feature flag, its outcome depends on global configuration. This is state dependence even if Test B passes alone on someone's machine where the flag happens to be enabled.

### Easy-to-Spot Symptoms

- Passes alone yet fails in the suite.
- Passes only in the default execution order.
- Running the suite a second time yields a different result than the first.
- A test breaks after adding an unrelated test.
- Passes on one worker yet fails on another.
- Needs data created by another test.
- Changes config, clocks, or caches without resetting them.
- Outcomes depend on auto-increment IDs, execution timing, or uncontrolled random seeds.

### Not Every Sequence of Actions Is Test Dependence

An integration scenario can intentionally verify multiple steps: creating an order, paying, and shipping. That is a single test case covering a clear business flow. Problems occur when another test case must run first to establish preconditions that the current test fails to declare.

## 2. Why Is Test Independence Important?

Independent tests yield explainable results. When one fails, developers can reproduce it by running that exact test with its documented data and config.

### Determinism

Identical inputs and controlled environments must yield identical outcomes, aside from explicitly specified variations. If results shift with suite order, tests fail to reflect actual product behavior.

### Reproducibility

Tests must be re-runnable after failing. If state depends on an earlier test, re-running alone may fail to reproduce the defect.

### Parallel Execution

CI routinely distributes tests across multiple workers. Tests sharing mutable data or running global cleanup can overwrite or delete another worker's data.

### Maintainability

When tests are independent, teams can:

- Run a single test to investigate.
- Move tests across suites or shards.
- Reorder execution.
- Add new tests without altering preconditions for old ones.
- Re-run part of a suite after a bug fix.

### Quality Signal

Suites riddled with dependent tests produce false negatives (failures unrelated to product bugs) and can mask false positives (passes caused by accidental state). That erodes confidence across all CI results.

## 3. Distinguishing Business Dependencies from Inter-Test Dependencies

Do not strip away every relationship between operations. Systems have genuine business dependencies, yet each test must still prepare its own data.

| Situation | Valid? | How to design |
|---|---|---|
| Test creates an order then pays for it in one scenario | Yes | One workflow with a clear goal |
| Test B uses an order created by Test A | Avoid | Test B creates its own order in Arrange |
| Test checks two transactions competing on one account | Yes | Share fixture strictly inside that test |
| Test relies on feature flag enabled by prior test | No | Set flag explicitly in Arrange and restore |
| Test reads immutable environment seed data | Conditional | Declare seed/version and never mutate data |
| Tests share one account and change its password | High risk | Create separate accounts or perform controlled resets |

### Declared Dependencies

If a test genuinely needs state produced by a prior workflow, put the entire workflow inside one scenario or use a clearly managed fixture. Never rely on another test happening to run first.

### Shared Seed Data

Immutable seed data can be shared to save time when:

- Contents are versioned.
- Tests never mutate the seed.
- Every test knows the seed is a precondition.
- Tests copy or create dedicated child records whenever changes are required.

If seed data can be modified, it is no longer safe to share.

## 4. Identifying State Sources That Cause Coupling

Before fixing tests, map every state source tests might read or mutate.

### Database

- Records created by other tests.
- Status fields updated without reset.
- Sequences or auto-increments.
- Transactions committed outside the test's wrapping transaction.
- Shared records deleted by teardown.
- Unique constraints colliding on repeated runs.

### Cache and Persistence Context

- Shared cache keys.
- ORM identity maps retaining stale objects.
- Un-invalidated second-level caches.
- Sessions or security contexts holding a prior principal.
- Unconverged read models or replicas.

### Process State

- Static fields or mutable singletons.
- Global registries.
- Mutated environment variables.
- Feature flags.
- Locales, timezones, or default encodings.
- System properties.
- Thread-local state.

### Time and Randomness

- Unreset fake clocks.
- Tests relying on current date or machine timezone.
- Shared random seeds or altered call sequences.
- Timestamp-based IDs risking collisions.

### Asynchronous and External Resources

- Queues holding stale messages.
- Consumers processing after test completion.
- Job schedulers holding active schedules.
- Files or objects sharing fixed names.
- Late-arriving webhooks.
- Sandbox accounts retaining state across tests.

### State Inventory Table

| State source | Question to ask | Common countermeasure |
|---|---|---|
| Database | Who creates and deletes records? | Dedicated fixtures, transactions, or scoped cleanup |
| Cache | Are keys shared? | Namespaces or scoped invalidation |
| Global state | Is it mutated during the test? | Dependency injection, reset, or separate processes |
| Clock | Does the test alter time? | Separate clock per test |
| Random | Are seeds fixed and isolated? | Seed per test ID |
| Queue/job | Do tasks outlive the test? | Correlation IDs, drain/cancel, and waiting |
| File | Are names or paths fixed? | Dedicated temp directories/prefixes |

## 5. Every Test Must Prepare Its Own Preconditions

Arrange must express the initial state required by the test. Never rely on other tests to populate data.

### Creating Fixtures Inside Tests

~~~text
test customer can cancel own pending order:
    // Arrange
    customer = CustomerFactory.create(status = ACTIVE)
    order = OrderFactory.create(
        owner = customer,
        status = PENDING
    )
    token = TokenFactory.forUser(customer)

    // Act
    response = api.cancelOrder(token, order.id)

    // Assert
    assert response.status == 200
    assert readOrder(order.id).status == CANCELLED
~~~

The test creates its own customer, order, and token. It does not require registration or login tests to run beforehand.

### Factories and Builders

Factories should create valid data with meaningful defaults. Builders let tests specify special states:

~~~text
order = OrderBuilder()
    .ownedBy(customer)
    .withStatus(PENDING_PAYMENT)
    .withTotal(195000)
    .build()
~~~

Helper names should convey conditions. Avoid generic helpers like `prepareData()` when readers cannot tell what they create.

### Creating Minimal Data

Fixtures should contain only data needed for the behavior. Large fixtures inflate runtime, relationship counts, and collision risks.

For example, testing cross-tenant invoice access requires only:

- Two tenants.
- One user per tenant.
- One invoice per tenant.
- Matching tokens or principals.

There is no need to populate an entire organization's dataset.

### Never Use Act's Output as a Precondition

If a test checks order cancellation, do not invoke cancellation in setup and re-verify cancelled state. Prepare the pre-cancellation order using fixtures or controlled seed data.

## 6. Managing Unique Data and Ownership Scope

Tests can run concurrently or repeat many times. Unique IDs and data prevent collisions, yet must pair with clear ownership scopes.

### Generating Per-Test Identifiers

An identifier can combine run ID, worker ID, and test ID:

~~~text
scope = "run-42-worker-3-test-order-cancel"
email = "customer+" + scope + "@example.test"
tenantId = "tenant-" + scope
idempotencyKey = scope + "-payment"
~~~

Concrete values must fit application formats and length limits. Never use real personal information to generate test data.

### Do Not Assume Auto-Increment IDs

Tests should never assume a new record gets ID 1 or the next sequential ID. Sequences may not roll back, and insert orders can vary.

Read IDs returned by factories or creation responses. If sequence behavior itself needs testing, write a dedicated test for it.

### Cleaning Up by Owned Resources

Track IDs or namespaces created by the test and clean up only those resources. Never wipe entire tables or reset a shared database while other tests may be running.

### Uniqueness Alone Does Not Create Isolation

Two tests with different emails can still mutate the same feature flag, cache config, or sandbox account. Audit all shared state, not just primary keys.

## 7. Never Share Mutable Fixtures

Shared mutable fixtures are a prime source of state-dependent tests.

### Problem with Global Fixtures

~~~text
sharedOrder = Order(status = PENDING)

test A:
    sharedOrder.status = CONFIRMED

test B:
    assert sharedOrder.status == PENDING
~~~

Test B's outcome depends on execution order. Run before A, it passes; run after A, it fails.

### Fixes

- Create fresh objects inside each test.
- Use immutable fixtures when sharing is truly needed.
- Copy seed data before modifying it.
- Reset all mutable fields in teardown if sharing cannot be avoided.

Creating fresh objects is usually easier to reason about than resetting objects with hidden internal state.

### Stateful Builders

Builders or factories can also retain state if reused. Instantiate a fresh builder per test or ensure builders remain immutable after building.

### Collections and Singletons

Do not share mutable lists, maps, or registries across tests when each test adds, removes, or updates entries. If testing an application's shared registry, create a fresh instance or reset via a supported test API.

## 8. Resetting Global State and Configuration

Tests frequently tweak settings to verify special branches. Without restoration, later tests run in an altered environment.

### Feature Flags

~~~text
original = featureFlags.get("newCheckout")
try:
    featureFlags.set("newCheckout", true)
    run test
finally:
    featureFlags.set("newCheckout", original)
~~~

Where possible, inject scoped configuration into services or test contexts rather than flipping global flags.

### Environment Variables and System Properties

Save prior values, apply changes within the test scope, and restore them in `finally`/teardown. Under parallel execution, mutating process-wide environment variables affects other workers; prefer scoped configs or separate processes.

### Locales and Timezones

Date tests should specify timezones explicitly. Never assume CI and developer machines share a timezone. If altering process-wide default timezone, always restore it and avoid running in parallel with other tests.

### Static State, Singletons, and Thread-Locals

Reset after tests or use dependency injection so every test gets its own instance. Thread-locals must be cleared on the exact thread that executed; teardown on another thread may miss worker-thread state.

### Clocks and Randomness

Inject clocks and random generators:

~~~text
clock = FakeClock("2026-12-10T09:00:00Z")
random = Random(seed = 12008)
service = ExpiryService(clock, random)
~~~

Give each test its own clock and random generator. Never share one singleton fake clock if parallel tests can advance it concurrently.

## 9. Isolating Databases, Transactions, and Caches

Tests using real databases must control write and read boundaries.

### Transaction Rollback

Rolling back after each test can be fast, yet cleans only changes inside that transaction. If the service opens another connection or commits an independent transaction, data persists.

Before relying on rollback, verify:

- Do the test and application share the same transaction?
- Do asynchronous workers write after the test ends?
- Are there operations that do not support rollback?
- Are there side effects outside the database?

### Cleanup by ID or Namespace

When rollback cannot be used, create isolated scopes and clean up owned resources. Run cleanup in relational order and ensure it runs even on test failures.

### Dedicated Schemas or Databases

For heavy integration suites or parallel runs, separate schemas/databases provide stronger isolation. Weigh creation time, migrations, and resource overhead.

### Cache

- Prefix keys by test/run if supported by the cache.
- Delete exact test-created keys.
- Never flush shared caches while other workers are running.
- Test cache invalidation in dedicated tests when that is the goal.

### Persistence Context and Identity Map

Re-reading an entity in the same persistence context can return a cached managed object. To verify committed data, use a fresh context or independent read path. Never let one test depend on entities lingering in another test's identity map.

## 10. Queues, Events, and Background Tasks

Messages can be processed after a test finishes and pollute subsequent tests.

### Attaching Correlation IDs

Every test emitting events should attach a dedicated correlation ID or test scope. Assertions wait for and inspect only messages belonging to the current test.

### Waiting for Completion Conditions

Never sleep a fixed duration assuming consumers finished. Wait on bounded conditions:

~~~text
wait until:
    operation with correlationId = currentTestId is COMPLETED

assert:
    resulting record matches expected
~~~

On timeout, save queue depth, message states, and correlation IDs.

### Cleaning Up Background Tasks

- Wait for or cancel test-created jobs.
- Remove scoped messages when supported by the environment.
- Verify consumers no longer write to cleaned-up resources.
- Clean up scoped retry and dead-letter records.
- Never purge shared queues.

### Late Webhooks and Callbacks

A callback may arrive after teardown. Use dedicated endpoints or test scopes when possible; otherwise, consumers must check correlation IDs and reject stale callbacks per policy. Never reuse IDs vulnerable to stale callbacks.

## 11. Files, Sandboxes, and External Dependencies

Shared state is not confined to the application process.

### Files and Object Storage

Use dedicated temporary directories or prefixes per test. Never share fixed filenames when tests write concurrently. Clean up exact prefixes and remove temporary files on failure.

### Sandbox Services

For payment, email, or partner integrations:

- Use dedicated test customers/merchants.
- Attach unique idempotency keys.
- Avoid sending real emails or notifications.
- Clean up sandbox transactions and resources as supported.
- Document rate limits or shared state constraints.

### Fake Dependencies

When testing application logic, fakes or stubs remove dependence on external service state. When testing real integration, use isolated sandbox accounts and scopes; never assume sandboxes reset between tests.

## 12. Safe Setup and Teardown

Setup and teardown need clear structure to prevent leftover state.

### Setup

Setup should:

- Create needed fixtures.
- Apply scoped configurations.
- Initialize fake clocks or dependencies.
- Track created resources for cleanup.
- Avoid depending on other tests.

### Teardown

Teardown should:

- Stop or await asynchronous tasks.
- Reclaim scoped resources.
- Restore modified configurations.
- Clear sessions, cache keys, or temp files.
- Surface errors if cleanup fails.

### Using `try`/`finally` or Equivalent Hooks

~~~text
scope = TestScope()
originalFlag = featureFlags.get("newCheckout")

try:
    featureFlags.set("newCheckout", true)
    scope.createFixtures()
    execute test
finally:
    scope.stopBackgroundJobs()
    scope.cleanupResources()
    featureFlags.set("newCheckout", originalFlag)
~~~

If one cleanup step fails, record leftover resources and proceed cleaning up independent resources when safe. Never swallow teardown errors, leaving subsequent tests on an unknown environment state.

### Teardown Should Not Wipe Global Data

A full database wipe or global cache flush can break tests running concurrently on other workers. Cleanup must have clear ownership and bounded scope.

## 13. Diagnosing Tests That Fail Only in the Suite

When a test passes alone yet fails inside a suite, do not start by raising timeouts or serializing the whole suite. Look for differences in state and ordering.

### Investigation Workflow

1. Record test ID, run ID, worker/shard, and test ordering.
2. Run the failing test alone in a clean environment.
3. Re-run the test right after suspected predecessors.
4. Reverse the order of the two tests.
5. Inspect fixtures, databases, caches, and global state before/after.
6. Check for queues/jobs still active after tests finish.
7. Check fixed IDs, sequences, timestamps, and random seeds.
8. Verify cleanup ran and succeeded.
9. Build a minimal reproduction preserving the failing order.

### Binary Search on Suite Order

For large suites, bisect the tests preceding the affected test to isolate the group altering state. Narrow down to the specific culprit. This is a diagnostic technique, not a final fix; you still must remove the coupling or isolate state.

### Comparing Before and After State

Capture selective snapshots:

- Records and versions.
- Feature flags.
- Relevant cache keys.
- Queue/job states.
- Clocks and timezones.
- Static registries or sessions.

Avoid dumping sensitive system-wide data when only a few fields suffice to spot the difference.

### Distinguishing Product Bugs from Test Bugs

If Test B fails only after Test A runs, possibilities include:

- A left behind uncleaned test state.
- B is missing a precondition.
- The product has a genuine bug when multiple workflows interact.

If that combined interaction is a product requirement, write a dedicated integration scenario with explicit setup and expectations. Never let two independent tests accidentally form an unmanaged scenario.

## 14. Verifying Order Independence

To prove tests do not depend on order, run across multiple execution modes.

### Running Alone

Run key tests individually against clean fixtures. If a test fails alone, it likely lacks setup or hits a product bug, not an order dependency.

### Running with the Suite

Compare results inside the full suite. Record worker, shard, and execution order.

### Reversing Order

Run A then B, followed by B then A. Each test's outcome must stay unchanged when designed independently.

### Randomizing Order

Use the test runner's order randomization. Save the seed to reproduce failing orderings. Run randomized order periodically in CI or an appropriate pipeline.

### Repeated Execution

Run the same test or suite multiple times to uncover lingering state and flakiness. Record run count, failure count, and seeds.

### Parallel Execution

Run tests across multiple workers to expose data collisions, global cleanup bugs, and shared mutable state. Ensure concurrency tests have properly partitioned fixtures and resources.

## 15. Inspecting Post-Test State

A test may pass its main assertions yet leave state that breaks subsequent tests.

### Tracking Resource Ownership

Record resources created by tests:

- Record IDs.
- Tenants or namespaces.
- Cache keys.
- Message IDs.
- Job IDs.
- File paths.
- External sandbox resource IDs.

Teardown cleans up strictly those resources.

### Verifying Cleanup

For tests with critical cleanup, verify:

- Test records are gone after cleanup.
- No scoped jobs or messages remain.
- Temporary files are removed.
- Feature flags or configs returned to initial values.
- Fake clocks or random generators are not shared.

If cleanup itself is a product feature, write dedicated tests for cleanup. Do not force every business test to prove the entire cleanup mechanism.

### Intentionally Retained State

Some tests verifying audits or history need records kept after operations. Keep those records inside isolated namespaces or clean them via test management mechanisms after assertions complete.

## 16. Refactoring Dependent Tests into Independent Tests

Suppose Test A registers a user and Test B logs that user in. If Test B's goal is verifying login, it does not need to depend on Test A.

### Before Refactoring

~~~text
Test A:
    register user@example.test

Test B:
    login user@example.test
    assert login success
~~~

Test B only works after Test A.

### After Refactoring

~~~text
Test B:
    // Arrange
    user = UserFactory.create(
        email = uniqueEmail(),
        passwordHash = hash("test-password"),
        status = ACTIVE
    )

    // Act
    result = authenticationService.login(
        user.email,
        "test-password"
    )

    // Assert
    assert result.authenticated == true
    assert result.userId == user.id
~~~

The login test creates its own user in the required state. The registration test continues testing registration independently.

### When Testing the Registration-Then-Login Workflow

Create a new scenario test:

~~~text
Arrange:
    unique registration input

Act:
    register user
    login with registered credentials

Assert:
    registration succeeded
    login authenticated the created user
~~~

This scenario captures an intentional business dependency inside one test instead of creating an order dependency between two separate tests.

## 17. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
|---|---|---|
| Test B uses record created by Test A | B fails when run alone | Create fixture inside B |
| Shared mutable fixture | Outcomes depend on order | Fresh instances or immutable data |
| Fixed IDs/emails | Collisions on repeated/parallel runs | Unique IDs per test scope |
| Full-table cleanup | Wipes other workers' data | Clean up owned resources only |
| Mutating global flags without reset | Later tests run under wrong config | Scoped config or `finally` |
| Shared fake clock | Tests advance each other's time | Dedicated clock per test |
| Stale messages in queue | Consumers pollute new tests | Correlation IDs, drain/cancel |
| Fixed sleeps assuming completion | Flaky and slow | Bounded condition waits |
| Relying on auto-increment IDs | Breaks when sequences shift | Use IDs returned by fixtures |
| Sequential-only execution | Hides races and shared state | Randomized order and parallel runs |
| Raising timeouts to hide bugs | Masks deadlocks or backlogs | Collect timelines and fix root causes |
| Swallowing teardown errors | Leftover state goes unnoticed | Report cleanup failures |
| Splitting one workflow across independent tests | Fragile implicit dependencies | One targeted integration scenario |

## 18. Independence Specification Template and Traceability Matrix

### Test Independence Record Template

| Field | Content |
|---|---|
| Test ID | Test identifier |
| Requirement / Rule ID | Requirement or rule under test |
| Preconditions | Initial state |
| Fixture ownership | Data created and owned by this test |
| Shared resources | Related shared resources |
| State setup | How required state is built |
| Act | Primary action |
| Assertions | Expected results and forbidden side effects |
| Cleanup | How state is reclaimed |
| Independence evidence | Results from isolated, reversed-order, and parallel runs |

### Test Case Template

~~~text
Test ID:
Name:
Requirement / Rule / Risk ID:

Arrange:
- Fixture:
- Initial state:
- Unique test scope:
- Dependencies/configuration:

Act:
- Primary action:

Assert:
- Expected result:
- Expected state:
- Forbidden side effects:

Cleanup:
- Owned resources:
- Reset global state:
- Stop async work:

Independence verification:
- Run alone:
- Run after/before related test:
- Random order seed:
- Parallel worker:
- Repeat count:

Evidence:
~~~

### Example Traceability Matrix

| Requirement / Rule | Coupling risk | Test ID | Independence evidence |
|---|---|---|---|
| RULE-AUTH-01: Log in active user | Test reuses user from registration test | TC-IND-AUTH-01 | Creates own user; passes alone |
| RULE-ORDER-01: Cancel PENDING order | Shared order confirmed by another test | TC-IND-ORDER-01 | Fresh fixture per test |
| RULE-FLAG-01: Feature flag controls checkout | Global flag stays flipped after test | TC-IND-FLAG-01 | Flag scoped and restored |
| RULE-QUEUE-01: Consumer processes event accurately | Stale messages left in queue | TC-IND-QUEUE-01 | Correlation ID and queue cleanup |
| RULE-PARALLEL-01: Tests do not overwrite data | Shared IDs and namespaces | TC-IND-PARALLEL-01 | Multi-worker run without collisions |

These IDs are illustrative examples. In projects, use real requirement, risk, and test identifiers.

## 19. Process for Fixing Order- or State-Dependent Tests

1. **Confirm the symptom:** record test ID, order, worker, and pass/fail conditions.
2. **Run alone:** check whether the test establishes sufficient preconditions by itself.
3. **Inventory state:** inspect databases, caches, global configs, clocks, queues, files, and dependencies.
4. **Find the polluting test:** run before/after suspects, reverse order, or bisect the suite.
5. **Compare state:** capture before and after state across relevant scopes.
6. **Fix Arrange:** create fixtures inside the test using unique scopes.
7. **Fix cleanup:** reclaim owned resources and reset configurations.
8. **Control asynchrony:** await or cancel jobs, filter messages by correlation ID.
9. **Verify:** run alone, in random order, repeatedly, and in parallel.
10. **Trace:** link requirements, risks, tests, fixtures, and evidence.

## 20. Checklist Before Finalizing

- [ ] Test has a clear behavioral name and goal.
- [ ] Test prepares all necessary preconditions itself.
- [ ] Does not rely on records created by other tests.
- [ ] Mutable fixtures are never shared across tests.
- [ ] IDs, emails, keys, and namespaces do not collide.
- [ ] Does not rely on auto-increment IDs or insertion order.
- [ ] Database transactions and cleanup have clear scope.
- [ ] Caches, sessions, and persistence contexts hold no unintended state.
- [ ] Feature flags, environments, locales, timezones, and clocks are restored.
- [ ] Random seeds are controlled or recorded.
- [ ] Queues, events, jobs, and webhooks do not impact subsequent tests.
- [ ] Files and sandbox resources have dedicated scopes.
- [ ] Teardown executes on pass/fail and surfaces errors if cleanup fails.
- [ ] Running alone produces the exact same outcome as in the suite.
- [ ] Reversed ordering or randomized order tested where applicable.
- [ ] Parallel execution verified if supported by the suite.
- [ ] Multi-step workflow tests are organized as intentional scenarios.
- [ ] Requirement ID, Risk ID, and Test ID are linked to evidence.

## Conclusion

Tests must never depend on execution order or state left behind by other tests. Each test should create its own preconditions, own its data and resources, control global state, and clean up asynchronous work as well. Running alone, reversing order, randomizing order, repeating, and running in parallel are practical ways to verify independence. When a business workflow spans multiple steps, express it as one clear scenario inside the same test rather than creating implicit dependencies across separate test cases.
