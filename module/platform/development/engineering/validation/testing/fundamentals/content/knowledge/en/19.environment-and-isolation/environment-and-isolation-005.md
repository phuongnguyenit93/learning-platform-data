# Shared Resources and Execution-Order Dependency Risks

> **Learning Objectives:** After this lesson, learners can (1) explain why shared resources undermine test independence and reliability; (2) identify shared mutable state in databases, files, caches, queues, accounts, network ports, environment variables, and external services; (3) distinguish execution-order dependencies from explicitly declared valid dependencies; (4) detect test pollution, race conditions, flaky tests, and bugs appearing only under parallel execution; (5) design isolated test data, namespaces, and environments; (6) select appropriate reset, cleanup, transaction, fixture, mock, or container strategies; (7) verify independent, repeated, and parallel execution; and (8) investigate and report risks when a resource cannot be fully isolated.

This lesson belongs to the **Environment and Isolation** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure* and *verification – validation*, test levels and types, to test case design, data/environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage evaluation. This lesson focuses on a common source of distortion: **multiple tests accessing a stateful mutable resource concurrently, causing one test's outcome to depend on another test or on execution timing**.

## 1. Why Do Shared Resources Make Tests Unreliable?

A test case should be runnable under its documented conditions and produce consistent results. If a test relies on data or resources created by another test, outcomes can change depending on execution order, concurrency level, or state left over from a prior run.

Example:
- Test A creates an account with email demo@example.test.
- Test B also creates an account with that email and expects the account not to exist yet.
- When A runs first, B fails because the email is already taken.
- When B runs first, both may pass or A fails depending on cleanup.

Test B is no longer verifying an independent condition. It depends on state left behind by Test A.

Another example: Test A alters the process's default timezone setting; Test B creates an appointment date without specifying a timezone. If B runs after A, the expected value may shift. When run alone, B passes. This is a symptom of tests affected by shared mutable state.

A **shared resource** is a resource accessed by multiple tests, processes, or users. Sharing becomes problematic when it alters state, consumes finite limits, creates contention, or causes one test to affect another.

### 1.1. Common Symptoms

- Tests pass when run individually but fail when run as a full suite.
- Tests fail intermittently across runs on the same build.
- Changing test order changes outcomes.
- Parallel runs produce failures while sequential runs pass.
- Tests leave behind records, files, messages, or configs that break the next run.
- Cleanup in one test accidentally deletes another test's data.
- A test slows down or times out while another test holds a lock or consumes connections.
- Results depend on pre-existing accounts, queues, caches, or environment data.

### 1.2. Impact on Testing Quality

Uncontrolled shared resources can cause:
- **False failures:** tests report failures due to out-of-scope state.
- **False passes:** tests accidentally receive data or state prepared by another test, masking setup omissions.
- **Flaky tests:** identical inputs yield varying results across runs.
- **Diagnostic noise:** difficulty telling whether the bug lies in the product, test, environment, or ordering.
- **Unreproducible failures:** failures vanish when rerun in isolation.
- **Reduced parallelization:** teams are forced to run sequentially, lengthening pipelines.
- **Data risks:** tests delete, overwrite, or send side effects to shared resources.

## 2. Identifying Shared Resource Types

Resources extend beyond databases. Any shared state or quota used by multiple tests can create interactions.

| Resource | Shared Example | Risk |
|---|---|---|
| Database | Same schema, table, record, or sequence | Key collisions, dirty data, locks, accidental cleanup |
| File system | Same filename, temp directory, or upload path | Overwrites, reading another test's file, wrong deletions |
| Cache | Same key, namespace, or cache instance | Stale data, unexpected cache misses/hits |
| Message queue | Same topic, queue, consumer group | Consuming wrong messages, duplicate processing, unstable ordering |
| Accounts | Same user, role, tenant, or token | Profile changes, account lockouts, session conflicts |
| Network ports | Same port, callback endpoint, or socket | Port already in use, requests routed to wrong server |
| Environment variables | Same process environment or global settings | Other tests read mutated configurations |
| Clock/timezone | System clock, default timezone | Date/time tests drift by execution time or locale |
| External services | Payment, email, SMS, storage sandboxes | Rate limits, pre-existing data, costs, or real side effects |
| Infrastructure | CPU, memory, disk, connection pools | Contention, timeouts, increased latency |
| Secrets/certificates | Same test credentials or keys | Rotation, revocation, or updates affecting other tests |
| Singleton/static state | In-process cache, registry, global variables | State lingering between tests in the same process |

### 2.1. Shared Immutable vs. Shared Mutable

Not all sharing is dangerous.

- **Shared immutable resources:** read-only data or config that never changes during tests, such as a versioned read-only reference dataset.
- **Shared mutable resources:** state updatable by multiple tests, such as an account record, cache key, or queue.
- **Bounded shared resources:** resources with quotas or capacity limits, such as connection pools, rate limits, worker slots, or disk space.

Shared immutable resources are generally safe when protected from accidental mutation. Shared mutable resources require isolation or synchronization. Bounded shared resources require allocation and load monitoring.

### 2.2. Shared Resources Inside the Test Runner Itself

Even when each test has its own database, tests may still share:
- static variables;
- singleton services;
- module caches;
- mock registries;
- global random seeds;
- fake clocks;
- process configuration;
- working directory;
- log files;
- browser profiles.

Thus, database isolation alone is insufficient if in-process state remains shared.

## 3. What Is Execution-Order Dependency?

**Order dependency** occurs when a test's outcome is affected by a test that ran earlier or by execution order, even though that ordering is not described as part of the scenario.

Example:
- Test A creates a coupon and does not delete it.
- Test B assumes the coupon does not exist yet.
- If A runs before B, B fails.
- If B runs before A, B passes.

Or:
- Test A logs in as an admin user and saves the session into a shared browser profile.
- Test B expects a regular user to lack admin permissions.
- If B reuses A's session, the test may falsely pass or access unintended features.

### 3.1. Valid Dependencies vs. Implicit Dependencies

Some workflows inherently treat ordering as the target under test. For example:
1. create order;
2. pay;
3. confirm order;
4. refund.

This is a valid dependency if designed as a single end-to-end scenario with explicit state transitions.

An implicit dependency occurs when an independent test relies on data or state incidentally created by another test without declaring setup/dependency. This makes tests hard to run standalone, hard to distribute, and prone to failing when the runner reorders tests.

| Aspect | Valid Dependency | Implicit Dependency |
|---|---|---|
| Objective | Verify a behavioral sequence | Unintended side effect of sharing state |
| Declaration | Explicit ordering, preconditions, and expected outcomes | No declared dependency |
| Standalone execution | May need to run as a complete scenario | Usually fails or yields different results |
| Handling | Keep sequence inside one controlled test/workflow | Isolate data or self-prepare preconditions |
| Example | Create order then refund in the same scenario | Refund test relying on an order created by another test |

### 3.2. Test Pollution

**Test pollution** is state left behind by one test that alters conditions for another test or subsequent run.

Sources of pollution:
- uncleaned records;
- unrestored feature flags;
- mutated environment variables;
- unreset fake clocks;
- uncleared mocks;
- leftover queue messages;
- lingering temp files;
- leftover browser storage/cookies;
- locked accounts or altered roles;
- cache keys remaining from a previous run.

Pollution can occur between two tests in the same process, across two CI jobs, between two users sharing staging, or across runs days apart.

## 4. Race Conditions and Failures Appearing Only Under Parallel Execution

A **race condition** occurs when outcomes depend on the order or timing of concurrent operations accessing shared state. It can exist in the product or in test setup/cleanup itself.

Example of two tests verifying a single-use coupon:
1. Both read the coupon status as unused.
2. Both execute the apply action.
3. If the product lacks locking or atomic updates, both may succeed.

If this is the behavior under test, parallel execution is necessary. However, if two tests merely happened to pick the same coupon without a concurrency objective, the collision is test pollution.

### 4.1. Distinguishing Product Races from Test Races

Signs of a test race:
- tests use the same record, account, or file;
- each test passes when run alone;
- logs show overlapping setup/cleanup;
- assigning separate namespaces makes the failure disappear.

Signs of a product race:
- tests use isolated data yet two concurrent requests still produce invalid state;
- failure reproduces when the same resource is accessed concurrently per scenario;
- traces reveal lost updates, duplicates, stale reads, or invariant violations;
- locks or transactions fail to protect the right state boundary.

Do not dismiss a race as a test bug merely because it appears during parallel runs. If the product is built to serve concurrent requests, concurrency behavior itself must be tested.

### 4.2. Non-Deterministic Ordering in Asynchronous Systems

Queues, event buses, and workers may not guarantee global ordering. Tests should not assume:
- messages arrive in exact send order;
- consumers finish immediately;
- events are delivered strictly once;
- callbacks always arrive before timeouts;
- jobs complete in creation order.

Base tests on actual contracts: per-key/partition ordering, at-least-once delivery, idempotency, retries, and eventual consistency. Expected checks should assert appropriate invariants—for instance, each order is recorded only once even if an event is redelivered.

## 5. Principles for Designing Isolated Tests

A well-isolated test prepares its own required state, touches only data within its ownership boundary, and can be rerun without relying on traces from prior runs.

### 5.1. Self-Prepare Preconditions

Each test should:
- create or load needed data;
- establish user, role, tenant, and state;
- verify environment readiness;
- configure clock/config/mocks if required;
- avoid depending on another test's execution order.

For example, a test viewing schedule details should create a schedule for its test account rather than assuming a schedule exists from an earlier creation test.

### 5.2. Use Unique Data

Generate unique identifiers per test run or test case:
- test emails;
- account IDs;
- order IDs;
- booking references;
- cache keys;
- queues/topics;
- filenames;
- correlation IDs.

Identifiers can combine run ID, worker ID, and test ID. Never use a single static value if multiple tests can run concurrently.

Example:

~~~text
run-20261214-worker03-booking-test07@example.test
booking-run20261214-w03-t07
upload-run20261214-w03-t07.csv
~~~

These strings are illustrative only. Comply with format, length, and data validation rules of the system.

### 5.3. Namespace per Test or Worker

A namespace lets tests share infrastructure while maintaining separate data regions:
- separate schemas/databases;
- separate tenants;
- record prefixes;
- cache namespaces;
- separate queues;
- separate buckets/paths;
- separate browser contexts.

Namespaces must propagate end-to-end across components. If an API creates records in a namespace while a background worker reads the default namespace, isolation is incomplete.

### 5.4. Do Not Share Mutable Fixtures Across Tests

Shared fixtures should be read-only. If one test mutates a fixture, other tests may observe altered state.

Instead of:
- a global user whose role is updated by multiple tests;
- a single cart to which multiple tests add/remove items;
- a shared object mutated in place;

create copies or dedicated fixtures per test. If a fixture is immutable, protect it against edits and reset when needed.

### 5.5. Controlled Cleanup

Cleanup should:
- remove only resources created by the test;
- run even when assertions fail or exceptions occur;
- avoid deleting other tests' data;
- be repeatable;
- log cleanup errors;
- provide a mechanism to collect orphaned resources after timeouts or process crashes.

Avoid commands that wipe entire shared tables, queues, or buckets after each test when multiple workers or users share the environment.

## 6. Isolation Strategies by Resource Type

No single cleanup or isolation technique suits every resource. Choose based on resource traits, test level, and risk.

### 6.1. Database

Common strategies:

**Dedicated database/schema per test run or worker**
- High isolation level.
- Useful for integration tests and migration tests.
- Requires time to create, seed, and drop.

**Separate tenant or namespace**
- Can share the same database engine.
- Each test accesses only data belonging to its namespace.
- Verify tenant filters are applied in every query.

**Transaction rollback**
- Test runs inside a transaction and rolls back upon completion.
- Fast for synchronous tests on a single connection.
- Unsuitable if code opens separate connections, commits internally, runs asynchronously, or triggers external side effects.

**Seed/reset dataset**
- Loads a standard state before tests.
- Suits tests needing reference data.
- Control dataset versions and avoid resetting while other workers are active.

**Unique records and owner-based cleanup**
- Each test creates records with a unique prefix/owner.
- Cleanup deletes by specific ID or namespace.
- Handle orphaned records when tests terminate abruptly.

Never assume transaction rollback removes published messages, sent emails, or data in another database.

### 6.2. File System and Object Storage

- Use dedicated temp directories per test/run.
- Generate unique filenames.
- Avoid writing to shared upload directories without namespacing.
- Clean up only created paths.
- Close file handles before deletion.
- Test upload/download using dedicated buckets or prefixes.
- Use lifecycle policies to clean up orphaned data after an approved period.

If tests verify file access permissions, preserve permission boundaries inside the isolated environment. Do not make all files public merely for test convenience.

### 6.3. Cache

- Prefix keys by test/run/tenant.
- Use dedicated cache instances when testing eviction or invalidation.
- Delete only keys created by the test.
- Never flush the entire shared cache.
- Test TTL with a controlled clock if supported.
- Distinguish cold cache and warm cache as explicit test conditions.

If cache is shared across services, tests must verify both namespacing and invalidation propagation. A static cache key can cause tests to read stale data and falsely pass.

### 6.4. Queues and Event Brokers

- Use dedicated queues/topics or consumer groups per test run where feasible.
- Attach correlation IDs to messages.
- Verify messages actually belong to the test.
- Drain or purge safely within the dedicated namespace.
- Verify ack, retry, dead-letter, and duplicate behaviors.
- Poll for completion conditions instead of fixed sleeps.
- Never purge a shared queue while other workers are processing.

If the goal is testing ordering or consumer competition, replicate the real topology and partitions. Over-isolation can erase the real behavior under test.

### 6.5. Accounts, Sessions, and Tokens

- Create dedicated test users/tenants.
- Avoid reusing admin accounts across unrelated tests.
- Grant least privilege required.
- Create dedicated tokens/sessions.
- Delete or revoke sessions in cleanup.
- Never write secrets/tokens to logs.
- Reset lockouts, MFA, or passwords through a secure workflow.

A test verifying logout needs its own session; it cannot share a token with another test and assume the token has not been revoked.

### 6.6. Network Ports, Servers, and Browsers

- Pick dynamic ports or allocate ports per worker.
- Give each browser test its own context/profile.
- Clear cookies, local storage, and session storage within proper scope.
- Use dedicated stub servers or dedicated routes.
- Close sockets and processes when tests finish.
- Do not rely on a fixed port if multiple workers can boot servers simultaneously.

Separate browser contexts are usually lighter than launching a new browser process per case, yet ensure cookies, storage, and service workers are not unintentionally shared.

### 6.7. External Services and Sandboxes

Sandbox services can still harbor shared state:
- merchant accounts;
- payment intents;
- webhook endpoints;
- rate limits;
- email inboxes;
- phone numbers;
- storage buckets;
- API quotas.

Prefer:
- dedicated sandbox accounts or resources;
- test doubles/mocks for branches not needing real provider checks;
- unique idempotency keys;
- webhook receivers using correlation IDs;
- cleanup per sandbox contract;
- load limits and quota monitoring.

Never trigger real payments, emails, or SMS just to run tests. When external integration checks are needed, use approved environments and accounts.

## 7. Setup and Teardown: Creating and Cleaning Resources Properly

**Setup** prepares state before the test. **Teardown** releases resources after the test. Design both as integral parts of the test rather than optional utilities.

### 7.1. Setup Should Explicitly Define

- which resources are created;
- who owns the resources;
- namespace and IDs;
- initial state;
- dependency readiness;
- setup timeout;
- how setup success is verified.

If setup fails, mark the test blocked or failed by cause; never continue with an unknown state.

### 7.2. Teardown Must Be Safe and Repeatable

Good cleanup:
- does not depend on prior assertions passing;
- can be invoked multiple times safely;
- deletes only resources owned by the test;
- handles cases where resources were never created;
- logs failures when cleanup cannot finish;
- sets timeouts so the pipeline never hangs.

Use finally/finalizer mechanisms or test framework lifecycle hooks. Understand whether the framework runs teardown when a process is killed; a separate orphan-collection job is typically still required.

### 7.3. Cleanup Failure Is an Outcome to Track

If a test passes yet cleanup fails, the environment state may break subsequent runs. Always:
- report cleanup failures separately;
- record resource ID and owner;
- file a ticket or trigger a cleanup job;
- avoid swallowing exceptions;
- evaluate whether other workers should be blocked from using that namespace.

### 7.4. Idempotent Setup and Cleanup

Idempotent setup/cleanup means repeated calls produce no wrong state or unintended side effects.

Examples:
- create user if absent by test-specific ID;
- if present, verify owner and state before reusing;
- delete record by test ID;
- if absent, cleanup completes normally.

Never run a shared upsert by a fixed email and mutate another test's data.

## 8. Transaction Rollback, Snapshots, and Environment Resets

### 8.1. Transaction Rollback

Advantages:
- fast;
- automatically reverts many database changes;
- fits tests using one transaction and one connection.

Limitations:
- requests crossing processes may use separate connections;
- application code may commit before test end;
- sent messages or emails are not rolled back;
- triggers or external side effects may run outside the transaction;
- database engines vary in transaction semantics.

Before choosing rollback, inspect the full execution path and all side effects.

### 8.2. Snapshot/Restore

Snapshots establish a standard data or environment state so tests start from an identical point.

Suitable for:
- integration tests needing large datasets;
- migration tests;
- tests requiring complex state;
- ephemeral environments.

Watch out for:
- whether the snapshot holds secrets or personal data;
- whether the schema version matches the build;
- whether restoring causes ID/sequence collisions;
- whether restore duration slows the pipeline excessively;
- whether multiple workers restoring the same snapshot is supported.

### 8.3. Full Environment Reset

Wiping an entire database or queue is simple yet dangerous when shared. Only perform this in dedicated, controlled, recoverable environments. If multiple workers or developers share staging, global resets can destroy others' work.

### 8.4. Ephemeral Environments

Ephemeral environments are created for a branch, pipeline, or test run and destroyed upon completion.

Benefits:
- clean initial state;
- reproducible configuration;
- reduced user contention;
- supports parallel runs;
- easy resource attribution to a test run.

Costs and limitations:
- provisioning time;
- infrastructure resources;
- seed data setup;
- external non-ephemeral dependencies;
- reproducing issues after the environment is destroyed.

Preserve logs, traces, configs, artifacts, and test run metadata before cleanup.

## 9. Designing Independent Tests While Still Testing Real Interactions

Isolation does not mean removing all interactions. When testing integration, concurrency, or queues, tests must create intentional interactions.

### 9.1. Isolate Out-of-Scope Elements, Keep In-Scope Interactions

Example payment test:
- payment service tested against a sandbox provider or contract stub;
- order and payment records have dedicated namespaces;
- callbacks carry dedicated correlation IDs;
- other tests do not touch the same payment intent;
- the test still verifies real requests/responses and integration state transitions.

Isolate other tests' resources while keeping the integration path under test intact.

### 9.2. Limits of Test Doubles

Mocks/stubs/fakes reduce external service reliance:
- stubbed success responses;
- stubbed timeouts;
- fake clocks;
- fake queues;
- mock providers.

Yet test doubles do not prove real integration works. Distinguish:
- unit/component tests using doubles for logic;
- contract tests verifying protocols;
- integration tests with sandboxes verifying integration;
- end-to-end tests verifying user journeys.

Do not mock every layer when the objective is detecting real protocol or configuration errors.

### 9.3. Using Barriers to Intentionally Test Concurrency

To test two requests competing for one slot, use a barrier/latch in the test harness:
1. Prepare an available slot.
2. Create two requests with separate correlation IDs.
3. Hold both requests ready before dispatching together.
4. Dispatch nearly simultaneously.
5. Collect outcomes and read final state.
6. Verify exactly one booking succeeds if the contract requires uniqueness.

Not every test needs parallel contention. Introduce concurrency only when it is a condition of the test objective.

## 10. Detecting Order Dependencies and Test Pollution

### 10.1. Running Standalone vs. Full Suite

Compare:
- test running standalone;
- test running inside the suite;
- test running right after a suspect group;
- tests running in reverse order;
- tests running multiple iterations;
- tests running in parallel vs. sequentially.

When outcomes differ, record precisely:
- execution order;
- random seed;
- worker/concurrency settings;
- test IDs;
- resource IDs;
- environment;
- logs and timestamps.

### 10.2. Controlled Order Randomization

Randomization exposes hidden dependencies. Always save the seed for reproduction. When a failure surfaces:
- rerun with the exact same seed;
- narrow down preceding tests in the sequence;
- identify shared resources;
- inspect setup/teardown;
- try isolating the resource;
- add a regression test for the identified root cause.

Random order does not replace independent design. A stable test suite should never rely on one lucky order.

### 10.3. Repeat and Stress Tests for Flaky Behavior

Repeating a test or group can expose races and pollution. However, repeating without recording conditions, seeds, and resource IDs hinders investigation.

Track:
- pass/fail per iteration;
- duration;
- concurrency;
- retry counts;
- cleanup errors;
- resource contention;
- dependency health.

If a test fails 1 out of 20 times, do not merely retry until it passes and ignore it. Flakiness rates are evidence requiring investigation.

### 10.4. Testing Independence Across Permutations

With $n$ tests, testing all $n!$ orders is unnecessary. You can:
- randomize with multiple seeds;
- run each test on a clean state;
- pair up tests likely to touch the same resource;
- run suites in reverse order;
- analyze resource access logs.

The goal is finding reproducible dependencies and fixing root causes, not brute-force proving every permutation is safe.

## 11. Running Safely in Parallel

Parallel execution shortens pipeline time but requires allocated resources and tests designed not to contend outside the objective.

### 11.1. Prerequisites for Parallelization

- tests self-prepare state;
- data has unique namespaces;
- cleanup is scoped;
- dependencies are declared;
- ports and file paths do not collide;
- environment quotas are sufficient;
- tests do not mutate global process state;
- shared read-only fixtures are protected;
- intentional concurrency tests are clearly marked.

### 11.2. Allocating Resources per Worker

You can assign:
- database/schema or tenant per worker;
- data prefix per worker;
- port ranges or dynamic ports;
- browser contexts;
- queues/topics;
- sandbox accounts;
- concurrency limits.

Do not rely solely on worker index if IDs can be reused across concurrent pipelines. Combine run ID and worker ID so namespaces never collide.

### 11.3. Total Load Limits

If 10 workers each send 50 RPS to a sandbox, total load is 500 RPS. Individual tests may be safe while the full suite breaches rate limits.

Calculate total load and enforce:
- global concurrency caps;
- per-run rate limits;
- quota budgets;
- backoff;
- circuit breakers;
- stop conditions if dependencies overload.

### 11.4. Tests That Cannot Run in Parallel

Some tests require exclusive resources:
- migrations on a dedicated database;
- backup/restore checks;
- global feature flag checks;
- tests mutating process configuration;
- shared quota tests;
- singleton or scheduler tests.

Mark serial/exclusive resources explicitly with rationale. Never apply one global lock across the whole suite if only a few cases require exclusivity.

## 12. Managing Locks and Semaphores When Necessary

Locks can protect shared resources when dedicated namespaces are impossible. However, locks increase wait times and can mask races if misused.

### 12.1. Keep Lock Scopes Narrow

- lock only the resource needing exclusivity;
- hold locks briefly;
- enforce timeouts;
- release in finally blocks;
- record owner and reason;
- avoid deadlocks from inconsistent multi-lock acquisition order.

### 12.2. Test Locks vs. Product Locks

Test runner locks only serialize tests; they do not prove the product handles concurrency safely. When testing product races, never lock the competing requests.

Use locks solely to guard out-of-scope test resources, such as a limited sandbox account. Whenever resources can be provisioned separately, namespaces are usually better than locks.

### 12.3. Semaphores and Concurrency Limits

Semaphores can cap how many tests concurrently use a finite resource:
- sandbox accounts;
- browser slots;
- database connections;
- test tool licenses;
- API quotas.

Report when tests wait on semaphores to separate slow product behavior from time spent waiting for resources.

## 13. End-to-End Example: Two Tests Sharing One Account

### 13.1. Scenario

A suite contains two cases:
- TC-A: change account email to a new email.
- TC-B: verify the old email can still log in.

Both use the same account `qa-user@example.test`.

If TC-A runs first, TC-B cannot log in with the old email. If TC-B runs first, it passes. Run individually, both can pass.

### 13.2. Root Cause Analysis

The account is a shared mutable resource:
- TC-A mutates the email.
- TC-B assumes the initial email.
- Neither setup resets it nor creates a separate account.
- Results depend on order.

This is test pollution / order dependency. It does not prove the change-email feature is broken.

### 13.3. Fixes

**Option 1: Separate accounts**
- TC-A creates account A.
- TC-B creates account B.
- Each case updates or logs into only the account it owns.

**Option 2: Controlled state reset**
- create fixture before each test;
- save initial email;
- cleanup/restore in finally;
- use only a worker-exclusive account.

**Option 3: Intentional scenario**
- if the goal is changing email and verifying login with the new email, combine steps into one workflow test;
- document state transitions and expected outcomes;
- prevent other tests from depending on the post-workflow account.

### 13.4. Which to Choose?

Prefer dedicated data for independent tests. Use scenarios when ordering is the exact behavior under test. Reset a shared account only with exclusivity mechanisms and reliable cleanup.

## 14. End-to-End Example: Queue Messages Consumed by the Wrong Test

An integration suite has multiple tests sending messages to the same `booking-events` queue. Each test waits for any message and asserts payload.

Under parallel execution:
- Test A sends an event for booking A.
- Test B sends an event for booking B.
- Test A's consumer may receive message B.
- Test A reports a wrong payload even though the product published accurately.
- Leftover messages can break the subsequent run.

Improvements:
1. Attach a unique correlation ID per test.
2. Use separate queues/topics or subscriptions where feasible.
3. Have consumers filter by correlation ID.
4. Verify received messages belong to the right test.
5. Clean up only the test's own messages or namespace.
6. If testing consumer competition, design a dedicated scenario for ordering, duplicates, and acks.

Never purge a shared queue in teardown while other tests still use it.

## 15. Practice Exercise: Making a Suite Independent and Parallel-Safe

### Context

A booking test suite contains:
- TC-01 create test guest account.
- TC-02 update guest profile.
- TC-03 book an available slot.
- TC-04 verify a full slot cannot be booked.
- TC-05 send booking confirmation event.
- TC-06 verify notification email.
- TC-07 cancel booking.
- TC-08 verify canceled booking no longer holds the slot.

Tests share:
- one test tenant;
- one database schema;
- one queue;
- one email inbox;
- one fixed slot.

When run sequentially, the suite usually passes. When run in parallel, TC-03/TC-04/TC-07 intermittently fail; TC-06 occasionally reads another test's email.

### 15.1. Tasks

1. Identify shared mutable resources in this scenario.
2. Point out implicit order dependencies.
3. Propose namespaces for accounts, bookings, slots, queues, and emails.
4. Decide which tests belong in a sequential scenario and which can be independent.
5. Design safe cleanup for records and messages.
6. Propose how to test concurrency for two guests booking the same slot.
7. List logs/metadata to save when a failure occurs.
8. Identify total load limits when running multiple workers.

### 15.2. Suggested Answers

**Shared resources:** tenant, schema/database, slot, queue, email inbox, and potentially caches or browser sessions.

**Order dependencies:**
- TC-03 booking the slot makes it unavailable for TC-04.
- TC-07 canceling a booking may free the slot TC-08 or TC-03 is checking.
- TC-06 reading a shared inbox may pick up another test's email.
- TC-01 creates an account that TC-02 might assume already exists.

**Namespaces:**
- account ID and email per run/worker/test;
- dedicated slots for independent tests;
- unique booking ID/correlation ID;
- dedicated queue subscriptions or correlation filters;
- dedicated email recipients/inboxes;
- dedicated tenant per worker if possible.

**Sequential scenario:** TC-03 then TC-07 then TC-08 can form a workflow testing book/cancel/release if that sequence is the objective. TC-04 needs its own pre-filled slot to test a full slot without depending on TC-03.

**Cleanup:** delete exact booking IDs, clean up messages by correlation ID or namespace, delete test emails by recipient and run ID; never purge shared queues/inboxes.

**Concurrency:** prepare one slot, send two requests with unique correlation IDs via a barrier, verify at most one booking succeeds and slot state remains consistent.

**Evidence:** run ID, worker ID, test ID, resource ID, correlation ID, seed, execution order, timestamp, queue offset, database state, cleanup result, and environment version.

**Total load:** multiply worker count by RPS per worker; cap global run concurrency per sandbox quota and database/queue capacity.

### Self-Check Questions

1. What is a shared resource? When does sharing become a risk?
2. How does shared immutable differ from shared mutable?
3. How does an order dependency differ from an intentional sequential workflow?
4. Where can test pollution occur outside the database?
5. How do you distinguish a test race from a product race?
6. Why does transaction rollback fail to undo all side effects?
7. How do namespaces and unique test data support isolation?
8. When are mocks/stubs insufficient, requiring sandbox integration tests?
9. Why must cleanup be idempotent and scoped?
10. What does randomizing test order help detect?
11. When should tests not run in parallel?
12. Why does a test runner lock not prove the product is concurrency-safe?

**Answer guidelines:** (1) State or limit accessed by multiple tests; risky when one test's action affects another. (2) Immutable does not change during tests; mutable can be updated. (3) Workflows declare ordering as the objective; order dependencies are hidden reliance. (4) Files, caches, queues, accounts, browser storage, global variables, ports, and external services. (5) Isolate test data to eliminate out-of-scope contention; if concurrent requests on the same resource still violate invariants, it may be a product defect. (6) Messages, emails, external requests, or commits from other connections fall outside that transaction. (7) Each test gets separate records/keys/paths/queues. (8) When verifying real integration protocols, credentials, callbacks, or configs. (9) So cleanup repeats safely, deletes no one else's resources, and handles failures. (10) Hidden dependencies and order-dependent pollution. (11) When tests require exclusive resources or mutate global state. (12) Locks serialize tests, potentially masking races that still occur in production.

## 16. Checklist for Isolating Resources and Avoiding Order Dependencies

**Before running**
- [ ] Shared resources listed?
- [ ] Shared immutable, shared mutable, and quota-bound resources distinguished?
- [ ] Tests self-prepare preconditions?
- [ ] Data has unique IDs/namespaces?
- [ ] Valid dependencies distinguished from implicit order dependencies?
- [ ] Environments, accounts, and external services have sufficient permissions and quotas?
- [ ] Tests needing serial/exclusive resources marked?

**During execution**
- [ ] Each worker uses the right namespace?
- [ ] Any conflicts on ports, files, queues, cache keys, or accounts?
- [ ] Combined worker load stays within limits?
- [ ] Correlation IDs and run metadata recorded?
- [ ] Concurrency tests use proper barriers/synchronization?
- [ ] Cleanup avoids deleting out-of-scope resources?

**After running**
- [ ] Teardown completed or errors reported?
- [ ] Orphaned resources logged and cleaned up per process?
- [ ] Standalone, suite, and random-order runs produce consistent results?
- [ ] Flaky failures include seed, order, worker, and resource IDs for reproduction?
- [ ] Product defects, test defects, and environment errors distinguished?
- [ ] Quarantined tests assigned owners and resolution deadlines?
- [ ] Needed snapshots/logs/traces saved before destroying environments?
- [ ] Isolation limits and remaining shared parts explicitly documented?

---

**Key Takeaway:** Shared resources can make tests depend on another test's state, execution order, or concurrency level. Identify shared mutable state, self-prepare data, use unique IDs and namespaces, clean up within scope, and declare dependencies explicitly. Transactions, snapshots, mocks, containers, and locks all have limits; choose based on resource type and test objective. Run standalone, in suites, in reversed/randomized order, and under controlled parallelism to uncover pollution and races. When concurrency is the behavior under verification, keep that interaction in intentional tests; when resources are merely supporting means, isolate them so every test yields independent, reproducible evidence.
