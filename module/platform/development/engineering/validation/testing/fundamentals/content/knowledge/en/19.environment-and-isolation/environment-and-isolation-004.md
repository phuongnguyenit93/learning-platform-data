# Setting Up Initial State and Restoring After Execution

> **Environment and Isolation** — Lesson in the **VALIDATION_TESTING_FUNDAMENTALS** module. A reliable test needs to start from a known state and finish in a way that does not skew subsequent runs. Setting up initial state ensures the application, data, configuration, and dependent services are ready per test conditions. Restoring after execution returns the environment to its baseline or removes resources created by the test. This lesson focuses on the setup–execute–teardown lifecycle, isolation between tests, selecting reset strategies, protecting shared environments, and verifying restoration.

## Learning Objectives

After this lesson, you can:

1. Explain why tests require a deterministic initial state and reproducible environments.
2. Distinguish environment state, data state, test preconditions, and shared baselines.
3. Design an environment setup workflow before running tests, covering config, services, baseline data, and health checks.
4. Select isolation strategies per test, per worker, per suite, or per environment.
5. Distinguish cleanup, reset, rollback, snapshot restore, and environment recreation.
6. Design teardown to clean up resources even when tests fail or are canceled.
7. Ensure data and resources of one test do not affect others, especially during parallel execution.
8. Apply test run IDs, namespaces, and scoped permissions to manage resources safely.
9. Detect environment drift, leftover data, unavailable dependencies, and cleanup failures.
10. Build checklists and evidence confirming that an environment was properly set up, isolated, and restored.

## 1. Opening Scenario: Passing Today, Failing Tomorrow

A team tests a shopping cart feature. The first test adds a product, updates the quantity, and verifies the total amount. The test succeeds.

The next test uses the same account and the same shopping cart. However, this time it expects the cart to be empty at the start. Because the previous test did not clean up data, the cart still holds products. The total amount is wrong even though the code did not change.

In another run, a tester checks email sending. The test sends an email to a shared test mailbox. Another test reads the mailbox, sees an old email, and mistakes it for the email just sent. Under parallel execution, the ordering becomes even more unpredictable.

Another problem emerges after a payment test fails: the sandbox transaction remains pending, inventory stays reserved, and a message remains in the queue. Subsequent tests start from an environment no longer matching the initial baseline.

These situations are not necessarily product defects. They may be failures in setting up, isolating, or restoring the test environment.

A reliable test cycle requires three consecutive parts:

1. **Setup:** prepare the right state and required conditions.
2. **Execute:** run the test and gather evidence.
3. **Teardown / restore:** clean up resources created by the test and verify the environment returns to its expected state.

Skipping any part can pollute results with leftover state or an invalid environment.

## 2. What Are Initial State and Baseline?

### 2.1. Initial State

**Initial state** is the actual state of the subject and environment at the moment a test starts. It encompasses the conditions needed to carry out the test.

Examples:

- Application deployed with the right build.
- Database migrations applied properly.
- Authentication service ready.
- Test account in ACTIVE status.
- Shopping cart is empty.
- Sandbox payment feature flag enabled.
- Queue contains no messages from previous runs.
- Test clock set to a defined instant.
- User has no active session.
- Cache cleared or containing a known baseline.

Initial state must match the specific objective. A successful login test needs an active account with no session; a locked-account login test needs a LOCKED account.

### 2.2. Environment Baseline

An **environment baseline** is the standard configuration and state defined for a test environment or run.

A baseline may include:

- Application version and artifacts.
- Schema/database version.
- Dependent service versions.
- Configuration variables and feature flags.
- Accounts, roles, and permissions.
- Network, DNS, proxy, and certificate settings.
- Locale, timezone, and clock source.
- Queue, cache, and storage configurations.
- Shared reference data.
- Infrastructure resources and limits.
- Logging, tracing, and monitoring policies.

A baseline does not have to be a single physical snapshot. It can be described by a manifest, configuration as code, image versions, and a seed dataset.

### 2.3. A Baseline Does Not Mean Every Test Starts from Identical Data

A baseline defines the standard environment. Each test can still build its own state on top of that baseline.

For example:

- The environment always uses the same build and configuration.
- Test A creates an ACTIVE account.
- Test B creates a LOCKED account.
- Test C creates an account with expired verification.

Tests can share an environment baseline while keeping separate data and states. Do not share a mutable object across multiple tests without an isolation mechanism.

### 2.4. Distinguishing Environment, Data, and Preconditions

| Concept | Question | Example |
| --- | --- | --- |
| Environment | Where is the software running and with what config? | Staging, build 2.4.1, database schema v18 |
| Baseline | What standard state serves as the starting point? | Deployed image, feature flags, seed data, and verified config |
| Test data | What objects and values are used? | Accounts, orders, discount codes, transactions |
| Preconditions | What must be true before this test case? | Account ACTIVE, not logged in, empty cart |
| Post-test state | What changed after execution? | Active session, new order, message sent |

A test can be Blocked if the environment is unready even after test data is created. Conversely, an environment may be healthy while data preconditions are wrong.

## 3. Components to Set Up Before Running Tests

### 3.1. Artifacts and Software Versions

Identify:

- Build or release candidate under test.
- Commit, image tag, or artifact ID.
- Frontend and backend versions.
- Schema and migration versions.
- Key runtime, framework, and dependency versions.
- Build configuration and feature flags.
- Signals identifying the build actually running.

Do not simply write “latest staging.” When an environment auto-updates, two runs may accidentally use two different builds. Save specific versions with test results.

### 3.2. Application Configuration

Configuration directly affects behavior:

- Dependent service endpoints.
- Timeouts and retries.
- Feature flags.
- Business thresholds.
- Upload or request size limits.
- Locale and timezone.
- Authentication policies.
- Cache configuration.
- Sandbox/mock modes.
- Rate limits and quotas.

Configurations must be managed per environment and versioned. Do not force testers to manually tweak important variables without recording them.

### 3.3. Database and Schema

Before testing:

- Database is reachable.
- Schema matches the expected version.
- Migrations have completed.
- Required indexes, constraints, and triggers are in place.
- Database account has appropriate permissions.
- Seed data is loaded at the right version.
- Reference data has not been unexpectedly altered.

If a test verifies migrations, the starting point must be an explicitly defined older schema and data version. You cannot test an upgrade on an already-upgraded database.

### 3.4. Dependent Services and Integrations

List components required by the test:

- Identity provider.
- Payment sandbox.
- Email/SMS sandbox.
- Object storage.
- Message broker.
- Search service.
- Cache.
- Simulated shipping service.
- External APIs.

For each dependency, identify:

- Endpoint and version.
- Authentication method.
- Readiness status.
- Test data or test accounts.
- Timeouts and error simulation methods.
- State reset methods if the test has side effects.

An external service outage can make tests Blocked. Do not log a product Fail without first verifying dependency conditions.

### 3.5. Accounts, Roles, and Permissions

Test accounts should be prepared per objective:

- Customer role.
- Support staff.
- Administrator.
- Read-only user.
- User belonging to another tenant.
- Locked or expired account.

Do not use a shared admin account for all tests. When the objective is checking authorization, accounts must carry the exact permissions of the tested role.

### 3.6. Network, Time, and Locale

Record conditions that can alter results:

- DNS, proxy, VPN, and firewalls.
- Bandwidth and latency.
- Certificates and protocols.
- System time and timezone.
- Locale and number/date formats.
- Simulated clock if the test depends on time.
- Retry configuration on connection loss.

For example, session expiration tests must determine which timestamp source the server relies on. Changing only the browser clock does not necessarily alter the time used by the backend.

## 4. Initial State Setup Workflow

A good setup workflow turns scattered conditions into a repeatable, verifiable step.

~~~mermaid
flowchart TD
    A["Select objective and test run ID"] --> B["Select baseline and artifact"]
    B --> C["Create / check environment"]
    C --> D["Deploy application and migrations"]
    D --> E["Configure settings and dependent services"]
    E --> F["Load seed data and create dedicated resources"]
    F --> G["Check health and preconditions"]
    G --> H{"Setup passed?"}
    H -- "Yes" --> I["Start test execution"]
    H -- "No" --> J["Mark Blocked, log cause"]
~~~

### 4.1. Step 1 — Define Objective and Scope

Before provisioning an environment, identify:

- Which test suite or test cases will run.
- Test level and type.
- Required platforms and versions.
- Dependent services.
- Required data and permissions.
- Conditions requiring isolation.
- Side effects that may arise.

Overly broad setup increases time and cost. Overly narrow setup may miss needed dependencies.

### 4.2. Step 2 — Choose a Specific Baseline

Record artifacts, configs, schemas, dependencies, and reference data. Options include:

- Versioned container images.
- Database snapshots.
- Environment manifests.
- Infrastructure as Code.
- Versioned seed datasets.
- Saved feature flag configurations.

The baseline must have an identifier so that when tests fail, the team can recreate identical conditions.

### 4.3. Step 3 — Create or Clean the Environment

Depending on architecture, teams can:

- Provision a new ephemeral environment.
- Restore a snapshot.
- Reset a test database.
- Use a separate namespace or schema.
- Spin up containers and supporting services.
- Verify resources and access permissions.

Before resetting, verify the target environment and data scope. Do not run broad resets on shared environments containing other teams' data.

### 4.4. Step 4 — Deploy and Verify Versions

After deployment:

- Check build ID.
- Verify service versions.
- Confirm migrations.
- Check health endpoints.
- Inspect startup logs.
- Verify feature flags.
- Check connectivity to dependencies.

A pipeline reporting deploy success does not prove all components are ready.

### 4.5. Step 5 — Prepare Configuration and Reference Data

Load shared baseline data as needed, for example:

- Product catalogs.
- Currencies.
- Standard roles.
- Store configurations.
- Country codes.
- Reference lookups.

Per-test data should be created with unique IDs or namespaces. Avoid loading a single shared account or cart if multiple tests may mutate it.

### 4.6. Step 6 — Check Health and Preconditions

Before starting the suite, verify:

- Application responds.
- Database and dependent services are reachable.
- Accounts and permissions are correct.
- Required data exists.
- Queues and caches are in the expected state.
- Clock and environment configs are accurate.
- No leftover resources remain from prior runs.

If a critical precondition fails, halt affected tests and record Blocked. Do not proceed and attribute false failures to the product.

## 5. Environment and Test Isolation

**Isolation** prevents one test or run from changing another test's results outside of intentionally tested interactions.

Consider multiple isolation layers, because separating database data alone may not suffice if tests still share queues, email inboxes, caches, or accounts.

### 5.1. Per-Test-Case Isolation

Each test case owns its own data and resources. This provides strong isolation for independently runnable tests.

Examples:

- Each test creates a dedicated shopping cart.
- Each test has a unique order ID.
- Each test uses its own mailbox or filters by correlation ID.
- Each test creates a separate token/session.

The advantage is repeatable, parallelizable execution. Setup data creation overhead may grow, so efficient factories or fixtures are needed.

### 5.2. Per-Test-Worker Isolation

Each worker or execution process owns a separate namespace:

- Dedicated database schema.
- Dedicated tenant.
- Dedicated queue prefix.
- Dedicated bucket/path.
- Dedicated accounts.
- Dedicated ports or service containers.

This fits test frameworks running multiple concurrent workers. Ensure workers do not share mutable resources.

### 5.3. Per-Suite Isolation

A suite may share a baseline and create unique data per case. After the suite completes, the environment is reset.

This lowers setup cost, but dependencies and execution order must be managed. If one test alters the shared baseline, subsequent tests can be affected.

### 5.4. Per-Environment Isolation

Each team or pipeline gets an independent environment:

- Dedicated namespaces/containers.
- Dedicated database.
- Dedicated service mocks.
- Dedicated configuration.
- Dedicated access permissions.

Ephemeral environments per pull request or test run reduce cross-team conflicts. However, cost, provisioning time, and resource cleanup must be controlled.

### 5.5. Isolation Level Matrix

| Isolation Level | Separation Scope | Suitable When | Risks If Misused |
| --- | --- | --- | --- |
| Per test | Dedicated data and resources per test | Independent, parallelizable tests | High resource creation, costly setup |
| Per worker | Dedicated namespace or services per worker | Parallel test runners | Cross-worker leaks via shared dependencies |
| Per suite | Shared baseline across a suite | Suites with centralized setup/teardown | Order dependency and carryover state |
| Per environment | Dedicated infrastructure per team or pipeline | Multiple teams, complex integrations | Infrastructure cost and lifecycle overhead |

Maximum isolation is not always necessary. Choose a level aligned with risk, shareability, and parallelism requirements.

## 6. Sources of Cross-Test State Pollution

### 6.1. Database

A test creating or modifying records without cleanup can alter subsequent test outcomes. Beyond primary tables, consider:

- Related tables.
- Triggers and audit logs.
- Sequences or auto-increment counters.
- Uncommitted transactions.
- Views or materialized views.
- Data synchronization jobs.

### 6.2. Cache and Session

Caches can serve stale data after the database has been reset. Sessions may remain valid even when a test expects the user to be logged out.

Identify cache keys, TTLs, invalidation, and session/token revocation. Flushing an entire shared cache can impact other teams; delete by test namespace or keys instead.

### 6.3. Queues and Background Jobs

Messages or jobs can continue running after a test ends. They might update cleaned-up data or send delayed notifications.

You need to:

- Attach correlation IDs or test run IDs.
- Control consumers.
- Wait for completion conditions with clear timeouts.
- Clean up test messages safely.
- Check dead-letter queues if present.
- Avoid deleting another team's messages.

### 6.4. Files, Object Storage, and External Resources

Upload tests can leave files; report tests can leave artifacts; sandbox payment tests can leave transactions.

Use dedicated prefixes or namespaces, track resource IDs, and clean up by owner. For external services, use only approved sandboxes or mocks.

### 6.5. Shared Accounts and Quotas

A test might lock an account, redeem a single-use discount code, exhaust quotas, or change a password. These changes affect other tests sharing the same identity or limits.

Prefer separate accounts per role and test run. If testing shared quotas, design an intentional synchronized scenario and restore state afterward.

### 6.6. Clocks and Global Configuration

Changing global timezones, clocks, locales, feature flags, or environment variables can affect many tests. Prefer per-test or per-process configuration; never mutate shared settings while other suites are running.

## 7. What Is Post-Execution Restoration?

**Restore** is the process of returning an environment or resources to a defined state after a test finishes, or removing changes made by a test so the next run can begin cleanly.

Restoration may involve:

- Deleting test-created data.
- Rolling back transactions.
- Restoring snapshots.
- Resetting namespaces in caches or sessions.
- Draining test queues and jobs.
- Removing temporary files and resources.
- Closing accounts or revoking tokens.
- Recreating containers or ephemeral environments.
- Restoring configurations and feature flags.
- Verifying services returned to a ready state.

### 7.1. How Do Cleanup and Restore Differ?

**Cleanup** usually focuses on removing resources or data created by a test. **Restore** is broader: returning the environment to its baseline, potentially restoring data, configs, services, and infrastructure.

Examples:

- Cleanup: deleting test order ORD-TEST-123 created by a test.
- Restore: restoring a database snapshot, resetting queues, clearing test cache, and verifying service health.

A small test may need only cleanup. An integration or migration suite may need a full environment restore.

### 7.2. Teardown Is a Step in the Test Lifecycle

Teardown executes cleanup/restore after a test. It must run even when the test Fails or throws an exception.

A key principle is registering teardown up front or tying it to guaranteed execution hooks, such as finally blocks, fixture finalizers, or framework cleanup hooks. Calling cleanup only at the end of the happy path leaves dirty data whenever tests fail mid-way.

## 8. Common Restoration Strategies

| Strategy | How It Works | Advantages | Limitations |
| --- | --- | --- | --- |
| Transaction rollback | Perform changes in a transaction then roll back | Fast, returns data to pre-transaction state | Cannot undo external side effects; unsuitable for all flows |
| Delete by test owner | Delete resources tagged with test run ID or owner ID | Targeted cleanup, supports shared environments | Requires tracking all resources and relationships |
| Snapshot restore | Restore database or volume to a snapshot | Recreates large, complex states | Time/storage heavy; may disrupt concurrent tests |
| Recreate environment | Destroy ephemeral environment and recreate | Clean baseline, reduces drift | Provisioning time and cost |
| Reset API | Call test-admin endpoint to reset state | Encapsulates cleanup logic | Requires controlled permissions and APIs |
| TTL/expiration | Resources expire automatically | Reduces manual cleanup | Unsuitable when immediate cleanup or irreversible side effects matter |
| Compensating action | Run compensating actions to undo business effects | Suits distributed workflows | Does not always restore exact original physical state |

### 8.1. Transaction Rollback

Rollback fits when all changes reside inside a controllable transaction, such as repository or service tests against a transactional database.

Limitations:

- Sent emails do not vanish on database rollback.
- Published messages may still be processed by consumers.
- External APIs may have already recorded transactions.
- Certain DDL or system operations do not roll back as expected.

Do not assume database rollback equates to restoring the entire system.

### 8.2. Delete by Test Run ID

When creating resources, attach ownership metadata:

~~~text
test_run_id = run-2026-12-14-abc
owner_test = CHECKOUT-REG-07
resource_id = order-test-unique-id
~~~

During cleanup, delete only resources belonging to that run or test. Account for foreign-key dependencies and deletion order—for example, deleting line items and shipments before deleting orders, depending on constraints.

Never use broad deletion conditions like “delete all orders in staging” in shared environments.

### 8.3. Snapshot Restore

Snapshots work well when large, complex, or historically rich states are required.

Typical workflow:

1. Create a verified baseline snapshot.
2. Tag with ID/version and timestamp.
3. Before a test run, restore the snapshot into an isolated environment.
4. Verify schema, data, and health.
5. Run tests.
6. Destroy the environment or restore the snapshot again.

Protect snapshots like real data if they contain sensitive information. Prefer synthetic or anonymized data.

### 8.4. Recreating Ephemeral Environments

An ephemeral environment is created for one test run or pull request and destroyed upon completion.

Advantages:

- Clear initial state.
- Fewer cross-team conflicts.
- Versionable configuration.
- Minimizes carryover data across runs.

Manage quotas, lifetimes, logs, and cleanup even if pipelines are canceled. Abandoned ephemeral environments continue consuming resources.

### 8.5. Compensating Actions

In distributed systems, not every side effect can be rolled back. Compensating actions may be required:

- Issuing a sandbox refund after a test payment.
- Releasing a created reservation.
- Closing a test subscription.
- Deleting uploaded files.
- Canceling scheduled notifications.

Compensating actions do not always restore the exact physical starting state. Define valid end states and preserve required audit trails.

## 9. Teardown Order and Error Handling

### 9.1. Cleaning Up in Dependency Order

Typically, child resources must be cleaned up before parent resources. For example:

- Stop test jobs or consumers.
- Handle in-flight messages.
- Delete child records.
- Delete parent entities.
- Revoke credentials or sessions.
- Clean up files and namespaces.
- Verify final state.

Exact ordering depends on the system. Deleting parents first can leave orphaned records or deprive cleanup of needed metadata.

### 9.2. Teardown Must Run When Tests Fail

Illustrative logic pattern:

~~~text
setup_resources()

try:
    execute_test()
    verify_result()
finally:
    cleanup_resources()
    verify_cleanup()
~~~

This pseudocode illustrates intent, not required syntax of any framework. In practice, cleanup must also handle partial failures where setup itself only partly finished.

### 9.3. Cleanup Can Fail

Examples:

- Transient database disconnection.
- Cleanup API timeout.
- Queue consumer currently processing.
- Resource already deleted previously.
- Cleanup permissions expired.
- Snapshot restore incomplete.

Design cleanup to be safely repeatable (idempotent) where appropriate:

- Deleting an already-absent resource counts as cleaned.
- Use owner IDs to target the right scope.
- Log errors and leftover resource lists.
- Apply bounded retries.
- Do not retry infinitely or broaden deletions just to “finish cleanup.”

If cleanup fails, record that the environment is dirty and prevent subsequent tests from using that baseline until resolved.

### 9.4. Distinguishing Test Failure from Teardown Failure

A test may Fail due to the product while teardown succeeds. Conversely, a test may Pass while teardown fails.

Record separately:

- Test result.
- Setup result.
- Cleanup/restore result.
- Final environment state.

Do not report the entire suite as Pass if an important cleanup step failed and polluted the next run.

## 10. Safety When Resetting Environments

Resetting can delete or alter data. Guard both scope and execution permissions.

### 10.1. Verify Environment and Target Before Resetting

Before any reset operation, verify:

- Environment ID or namespace.
- Target database/schema/bucket/queue.
- Test run ID or owner ID.
- Current permissions.
- Scope of resources to be modified.
- Whether other tests are currently active.
- Whether a snapshot or recovery plan exists.

Having “test” in a hostname or database name does not automatically prove it is safe to wipe.

### 10.2. Safeguard Principles

- Use least-privilege credentials only.
- Block reset operations on production via technical policy.
- Prefer dedicated namespaces.
- Maintain an allowlist of environments permitted for reset.
- Provide dry-run or scope previews before deletion.
- Write audit logs for reset actions.
- Use synthetic or anonymized data.
- Keep secrets out of logs and test reports.
- Verify backups/snapshots when necessary.

### 10.3. Resetting Shared Environments

If dedicated environments cannot be provisioned:

- Schedule runs to prevent overlap.
- Partition namespaces by team or test run.
- Never reset global databases/queues/caches while others are using them.
- Use clearly owned resources.
- Announce and confirm reset windows per team process.
- Re-verify the baseline after reset.

Do not use global resets as default cleanup for an individual test case.

## 11. Verifying the Baseline After Restoration

Restoration is complete only when evidence confirms the target state is reached.

### 11.1. What to Verify

- Test-created resources are cleaned up or put in the defined state.
- Reference data remains intact and accurate.
- No unintended test sessions/tokens linger.
- Queues and background jobs hold no leftover test work.
- Caches contain no interfering stale data.
- Test files and objects are handled.
- Global feature flags and configs are restored.
- Service health checks pass.
- Versions and schemas were not unexpectedly modified.
- No unresolved teardown errors remain.

### 11.2. Baseline Verification

The following checks can be used:

| Component | Verification Evidence |
| --- | --- |
| Application | Health endpoint, build ID, and service version |
| Database | Schema version, seed record counts, and invariants |
| Queue | No messages left for the test run; consumers ready |
| Cache | Test namespace deleted or reset |
| Session | Test tokens revoked |
| Storage | Test prefix contains no files beyond keep-list |
| Configuration | Feature flags and environment variables match manifest |
| Infrastructure | Test containers, volumes, and networks stopped or in expected state |

Not every component needs checking after every small test. Select verification depth proportional to side-effect scope and risk.

### 11.3. Recording a Baseline Fingerprint

For environments needing high reproducibility, store a fingerprint:

- Build ID.
- Image digest.
- Schema version.
- Config revision.
- Seed data version.
- Service versions.
- Test run ID.
- Timestamp and timezone.

Fingerprints allow comparing two runs and detecting environment drift.

## 12. Practical Example: Setup and Restore for a Cart Test

### 12.1. Objective

Confirm a user adds a product to the cart, updates quantity, and the total updates accurately. Each run must start with an empty cart.

### 12.2. Setup

- Confirm build and staging.
- Create a dedicated test account for the test run.
- Create a product with sufficient stock.
- Confirm the account's cart is empty.
- Verify product price and currency.
- Record test run ID.
- Check cart API readiness.

### 12.3. Execute

1. Log in.
2. Add product P-TEST-01.
3. Verify quantity is 1.
4. Increase quantity to 2.
5. Verify total against the known price.
6. Remove the product.
7. Verify cart is empty.

### 12.4. Teardown

- Log out and revoke session.
- Clear cart if any items remain.
- Delete test account if permitted.
- Restore stock if the test modified it.
- Delete dependent data belonging to the test run.
- Verify cart is empty.
- Record cleanup status.

When testing cart functionality, do not rely on a prior test creating data that a later test implicitly uses. Every test must prepare its own data or reference an explicitly managed immutable fixture.

## 13. Practical Example: Isolating Email and Message Queues

### 13.1. Problem

A suite has three tests sending confirmation emails. All three share one mailbox. Test A sends email for order A; Test B sends email for order B; Test C verifies bounced emails.

When running in parallel, Test A may read Test B's email, or Test C may see an old email. Results become non-deterministic.

### 13.2. Isolation Design

- Each test uses a dedicated recipient or mailbox if the sandbox supports it.
- Attach correlation IDs to requests.
- Include test run ID in metadata.
- Filter emails by recipient, subject, and correlation ID.
- Define a timeout for awaiting emails.
- Clean up emails or use ephemeral inboxes.
- Never delete emails belonging to other tests.

### 13.3. Queues and Consumers

For message queues:

- Use per-worker topics/queues if feasible.
- Or attach metadata and filter messages per test run.
- Identify the consumer group.
- Wait for message processing completion via explicit conditions.
- Clean up test-owned messages.
- Inspect dead-letter queues.
- Never purge an entire shared queue.

A test might Pass at the API layer while a background job has not finished. Distinguish synchronous responses from asynchronous side effects and use appropriate wait conditions.

## 14. Practical Example: Restoring After a Migration Test

### 14.1. Objective

Verify database migration from old schema to new schema without data loss.

### 14.2. Initial Baseline

- Database snapshot on the old schema.
- Representative dataset containing relationships and boundary values.
- Corresponding application version.
- Configuration and dependency manifest.
- Pre-migration counts and invariant checks.

### 14.3. Execution

1. Restore snapshot.
2. Verify old schema and baseline data.
3. Run migration.
4. Verify new schema.
5. Check data, relationships, constraints, and application behavior.
6. Save results and migration logs.

### 14.4. Restoration

After the test:

- Destroy the test database or restore the old snapshot.
- Verify schema returned to baseline version.
- Check seed records and invariants.
- Clean up temporary logs/artifacts per policy.
- Confirm no impact on shared databases.

Do not run experimental migrations on production or shared databases without an approved plan, permissions, and recovery mechanism.

## 15. Automating Setup and Teardown

### 15.1. Setup/Teardown in Test Frameworks

Many frameworks provide lifecycle hooks or fixtures:

- Setup before each test.
- Setup once before a suite.
- Teardown after each test.
- Teardown after a suite.
- Finalizers running when tests finish.
- Fixtures scoped per function, class, module, or session.

Choose appropriate scope. Session-scoped shared fixtures can save time but introduce risks of state mutation across tests.

### 15.2. Pseudocode Example

~~~text
before_each_test:
    run_id = create_unique_run_id()
    environment = verify_expected_environment()
    resources = create_test_resources(run_id)
    assert_initial_state(resources)

try:
    execute_test_case(resources)
    compare_actual_with_expected()
finally:
    stop_test_jobs(resources)
    cleanup_owned_resources(run_id)
    verify_baseline_or_record_residue()
~~~

This is pseudocode illustrating the sequence of responsibilities. Real APIs and syntax depend on the project's framework and platform.

### 15.3. Setup and Teardown Must Be Idempotent

An idempotent operation can be called repeatedly without creating unintended side effects.

Examples:

- Create a namespace if it does not already exist.
- Delete a resource that is already gone without error.
- Revoke an already-expired token.
- Reset a fixture to a defined state.

Idempotency allows pipelines to retry interrupted jobs safely. However, never assume every action is idempotent; sending emails or creating transactions can produce new side effects on retry.

### 15.4. Do Not Let Cleanup Hide Test Failures

If a test Fails and cleanup also Fails, preserve both results. Never let a teardown exception overwrite the original failure details without recording them.

Reports should distinguish:

- Test outcome.
- Setup outcome.
- Teardown outcome.
- Environment health after run.

## 16. Environment Management in CI/CD

### 16.1. Ephemeral Environments per Pipeline

Each pull request or pipeline can provision a short-lived environment:

1. Build artifact.
2. Create namespace or stack.
3. Deploy application and dependencies.
4. Run migrations and seeds.
5. Run smoke/integration suites.
6. Collect results and artifacts.
7. Tear down environment.

The benefit is reduced cross-pipeline interference. Drawbacks include infrastructure cost, provisioning time, and managing orphaned resources.

### 16.2. Managing via Infrastructure as Code

Infrastructure as Code helps:

- Version the environment.
- Review configuration changes.
- Recreate environments consistently.
- Compare staging and pipelines.
- Reduce unrecorded manual changes.

Not every difference can be eliminated. Secrets, quotas, external data, and vendor policies still require separate management.

### 16.3. Resource Expiration Policies

Ephemeral resources should carry:

- Owner.
- Test run ID.
- Creation timestamp.
- Expiration / TTL.
- Environment label.
- Cleanup status.

A scheduled job can find expired resources from finished pipelines and clean them according to an allowlist. Avoid deleting active resources or those with unknown ownership.

### 16.4. Preserving Evidence After Environment Cleanup

Destroying an environment does not mean deleting all evidence. Retain as needed:

- Test reports.
- Sanitized logs and traces.
- Build ID and manifest.
- Defect IDs.
- Setup/teardown reports.
- Baseline fingerprint info.
- List of leftover resources and how they were handled.

Evidence must comply with organizational retention and access policies.

## 17. Measuring Setup and Restore Quality

Indicators that surface environment and isolation problems include:

- Setup success rate.
- Environment provisioning time.
- Rate of tests Blocked by dependencies.
- Cleanup success rate.
- Number of leftover resources after test runs.
- Number of flaky tests caused by shared data or state.
- Baseline restoration time.
- Rate of tests running stably in isolation and in parallel.
- Number of environment drifts relative to manifest.
- Pipeline retry rate caused by setup/teardown.

Do not optimize a single metric in isolation. For instance, shortening cleanup time by skipping verification can increase leftover resources. Balance correctness, stability, time, and cost simultaneously.

## 18. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Starting tests without verifying baseline | Outcomes depend on stale state | Verify setup and preconditions |
| Sharing mutable accounts/data | Tests interfere with each other | Isolate per test run or worker |
| Running cleanup only on test Pass | Leftover data after Fail | Use finally/finalizers and track teardown |
| Rolling back DB but forgetting external side effects | Emails, messages, or transactions remain | Use sandboxes, outboxes, and compensating actions |
| Resetting an entire shared environment | Disrupts other teams' tests | Use namespaces and allowlists |
| Not recording build/config | Cannot reproduce outcomes | Save manifests and fingerprints |
| Using snapshots with uncontrolled sensitive data | Privacy and access risks | Anonymize, restrict access, and limit retention |
| Non-idempotent cleanup | Retries cause errors or wrong deletions | Design operations safe for repeated calls |
| Not verifying teardown | Dirty environment gets reused | Include baseline verification |
| Sharing one fixture in parallel tests | Race conditions and flakiness | Dedicated fixtures or read-only data |
| Letting background jobs run past test end | Jobs alter data after cleanup | Stop/await jobs and check queues |
| Deleting logs immediately when destroying environments | Loses investigation evidence | Archive necessary artifacts before cleanup |

## 19. Practice Exercise: Designing Setup and Restore for Order Tests

### Context

An e-commerce website has an ordering flow:

- User logs in.
- Adds products to cart.
- Confirms address.
- Pays via sandbox.
- System creates order and sends confirmation email.
- Async worker updates order status.

The team has one shared staging environment for multiple testers and a pipeline capable of spinning up ephemeral environments. Tests need to run repeatedly and in parallel.

### Tasks

1. List baseline components to verify before testing.
2. Identify resources requiring isolation per test run.
3. Design setup for a successful payment test.
4. Design teardown if the test fails between order creation and email sending.
5. Explain how to handle queues, emails, and sandbox transactions.
6. Specify evidence to conclude restoration succeeded.
7. Compare running on shared staging vs. ephemeral pipelines; explain trade-offs.
8. State what to do if cleanup fails.

### Analysis Hints

**1. Baseline**

- Frontend/backend builds.
- Schema and migration versions.
- Sandbox configuration.
- Feature flags.
- Auth service, database, queue, email sandbox.
- Product and pricing seeds.
- Health endpoints and logs.
- Timezone, clock, and network settings.

**2. Isolated Resources**

- Dedicated customer/account.
- Dedicated cart and order.
- Correlation ID and test run ID.
- Dedicated email recipient/mailbox.
- Queue metadata per run.
- Payment idempotency key and sandbox transaction reference.
- Dedicated files or artifacts if any.

**3. Setup**

- Verify right environment and build.
- Create test account and products.
- Confirm stock and empty cart.
- Confirm sandbox readiness.
- Load configuration and verify health.
- Register the list of resources requiring cleanup before execution.

**4. Teardown on Mid-Run Failure**

- Stop or await related test jobs.
- Inspect created order and transaction.
- Use sandbox API to void/refund transaction per policy if needed.
- Clean up test-run messages.
- Delete order/cart/account respecting relationships and permissions.
- Revoke session.
- Verify remaining data and resources.
- Log a cleanup failure if any side effect cannot be reversed.

**5. Queues and Emails**

Use correlation IDs to locate test messages/emails. Wait for worker processing under explicit conditions; never purge shared queues or inboxes. Use sandboxes to prevent sending real emails or charging real money.

**6. Restoration Evidence**

- Pre/post baseline fingerprints.
- List of run-created resources and cleanup statuses.
- No messages/jobs remaining for the run.
- Accounts/sessions handled.
- Reference data still valid.
- Health checks passing.
- Teardown logs with no unhandled errors.

**7. Staging vs. Ephemeral**

On shared staging, require separate namespaces, dedicated data, schedules, and controlled cleanup. On ephemeral, provision a dedicated environment per run and tear it down after saving evidence. If tests rely on real staging configuration, retain planned integration checks on staging.

**8. Cleanup Failure**

Mark the environment dirty, save resource IDs and error details, block subsequent tests from using the affected state, and run a controlled cleanup procedure or provision a fresh environment. Do not perform broad deletions for quick fixes.

## 20. Knowledge Check

**Q1.** What is an environment baseline?

**Answer:** It is the standard configuration and state defined for an environment or test run, including versions, configs, schemas, dependent services, reference data, and related conditions.

**Q2.** Must initial state always be identical across all tests?

**Answer:** No. The environment baseline may be shared, while each test has its own preconditions and data tailored to its objective.

**Q3.** How does cleanup differ from restore?

**Answer:** Cleanup mainly removes test-created resources; restore is broader, returning an environment or resource to its baseline, potentially including snapshot restoration, config, queues, caches, and services.

**Q4.** Why must teardown run even when a test Fails?

**Answer:** Because the test may have created data or side effects before failing. Without cleanup, leftover state will affect subsequent runs.

**Q5.** Does database rollback undo sent emails?

**Answer:** No. Side effects outside the transaction—such as emails, messages, or sandbox transactions—require separate mechanisms like sandboxes, cleanup, or compensating actions.

**Q6.** Should the entire staging database be reset after every test?

**Answer:** No, if staging is shared or used by other tests. Isolate by namespace/owner or use a dedicated environment instead.

**Q7.** How do you know restoration succeeded?

**Answer:** Verify test resources are cleaned up, baseline data and config match, service health passes, queues/caches/sessions are handled, and no unresolved cleanup errors remain.

**Q8.** If a test Passes yet teardown Fails, how should it be reported?

**Answer:** Record the test outcome as Pass and the teardown outcome as Fail separately; the environment is not yet confirmed clean and must be addressed before the next run.

## 21. Summary

Setting up initial state and restoring after execution are two vital parts of a stable test cycle:

- **Setup** prepares builds, configurations, databases, dependent services, accounts, data, and preconditions.
- **Baseline** defines an identifiable, reproducible starting point.
- **Isolation** prevents tests or workers from polluting each other's state across databases, caches, sessions, queues, files, and external resources.
- **Teardown** cleans up test-created resources and must run even when tests fail.
- **Cleanup** removes data/resources; **restore** returns the environment to baseline; rollback, snapshots, reset APIs, environment recreation, and compensating actions are distinct strategies.
- Resets must be restricted to the right environment, namespace, and permissions; never perform broad destructive operations in shared environments.
- Restoration must be verified using evidence on data, config, service health, and leftover resources.
- Test, setup, and teardown outcomes must be reported separately so dirty environments are never hidden.

**Practical rule:** before running, prove the environment is in the right state; afterward, prove changes were cleaned up or restored as planned. A test is truly repeatable only when both its starting point and its ending state are controlled.
