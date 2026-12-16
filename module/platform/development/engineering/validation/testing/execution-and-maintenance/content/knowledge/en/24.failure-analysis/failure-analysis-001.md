# Classifying Product Defects, Test Defects, Data Defects, and Infrastructure Failures

A failed test only indicates that the observed result does not match the expected condition. It does not by itself tell us whether the cause lies in the product, the test, the data, or the execution environment. The same symptom—such as an HTTP 500, a missing UI element, or an empty query result—can originate from multiple layers. If a team classifies prematurely based on the final exception or the layer where the failure was detected, it can easily assign a defect to the wrong owner, fix the test by mistake, or overlook a real product defect.

Failure analysis must start from evidence and execution sequence. The goal is to determine **what happened, what conditions produced it, which layer is responsible, and how it can be reproduced**. The four primary categories are product defects, test defects, data defects, and infrastructure failures. They can occur together in a single run; therefore, you should record the primary cause, contributing factors, and confidence level instead of forcing every failure into a single label.

This article explains how to classify the four failure categories, collect evidence, identify the failure phase, triage, reproduce, find the root cause, manage flaky tests, and maintain traceable CI/CD reporting.

## 1. A Failure Is a Symptom, Not Yet a Cause

A failure is an observation showing that a test condition was not met. The root cause is the mechanism or condition that produced that failure.

For example, a login test fails because the page does not navigate after submission. The symptom is a navigation timeout. The cause could be:

- The product returns an authentication error despite valid credentials.
- The test uses expired credentials.
- The fixture has not created the user.
- The identity service is unreachable.
- The test waits for the wrong URL or starts waiting after navigation has already occurred.

Each cause leads to a different remediation action. Increasing the timeout may mask some cases, but it will not fix invalid credentials or an unavailable service.

### 1.1. Distinguishing Symptom, Failure, and Root Cause

| Concept | Question | Example |
|---|---|---|
| Symptom | What does the person running the test see? | The Submit button is not found. |
| Failure point | Which assertion or operation failed? | Locator count is 0 after the deadline. |
| Immediate cause | What direct condition caused the assertion to fail? | The button is rendered inside an unopened dialog. |
| Root cause | Why did that condition occur? | The API returned an incorrect PENDING status, so the UI did not open the dialog. |
| Contributing factor | What made the defect harder to detect or reproduce? | The test used a fixed sleep and logs lacked a request ID. |

Do not stop at the first exception if it is only the consequence of an earlier error. Inspect the timeline and traces to identify the first meaningful point of divergence.

### 1.2. Where an Error Is Detected Is Not Necessarily Where It Originated

A database timeout may appear in an API test, while the cause is connection pool exhaustion triggered by another service. A UI assertion may fail because backend data is wrong. A test framework exception may be caused by a product bug returning a response body that violates the schema.

Classify according to the proven cause, not merely the layer where the stack trace ends.

## 2. The Four Primary Failure Categories

The four categories below help identify the initial owner and direction of investigation.

| Category | Definition | Typical Examples |
|---|---|---|
| Product defect | The product fails to meet requirements, contracts, or invariants under valid input and environment conditions. | API returns the wrong status, miscalculates order total, UI fails to persist changes. |
| Test defect | The test or harness misrepresents behavior, synchronizes improperly, or contains faulty assertion/fixture logic. | Wrong locator, mock diverges from contract, race caused by test setup. |
| Data defect | Input data, fixtures, seeds, or stored state fail to satisfy test preconditions. | Missing foreign key, stale record, non-deterministic seed. |
| Infrastructure failure | The execution environment or underlying dependency is unavailable or lacks capacity. | Runner out of disk space, network outage, browser crash, database unavailable. |

### 2.1. Product Defects

A failure is classified as a product defect when the test is valid, the data satisfies preconditions, the environment is within the support policy, yet actual behavior violates the requirement or contract.

Examples:

- An endpoint returns 200, but the payload contains an incorrect value.
- A transaction commits without a required record.
- The UI displays stale state after the backend has already updated.
- Authorization permits an insufficiently privileged user.
- An event is published without a required field.
- A retry creates duplicate side effects.

### 2.2. Test Defects

A test defect occurs when test code, the test oracle, the harness, or synchronization logic produces an incorrect or unstable conclusion.

Examples:

- An assertion checks the wrong field.
- A locator relies on unstable text or CSS selectors.
- A test uses a fixed sleep instead of a condition-based wait.
- A mock returns a response that differs from the actual contract.
- A test fails to clean up static state or `ThreadLocal`.
- A test depends on execution order.
- A test timeout is shorter than the defined limit for a valid workflow.

### 2.3. Data Defects

A data defect occurs when fixtures, seeds, records, files, or database state do not match the test's preconditions.

Examples:

- A user does not exist or is locked.
- A dataset contains no records within the query range.
- A fixture timestamp depends on the runner's timezone.
- A foreign key points to a record that was already cleaned up.
- Two workers share the same identifier and overwrite each other's data.
- A migration or backfill has not created the required data.

### 2.4. Infrastructure Failures

Infrastructure failures involve runners, networks, containers, database services, browsers, storage, brokers, DNS, certificates, or system resources.

Examples:

- A container is not healthy before tests start.
- A runner runs out of memory or disk space.
- A browser process is killed.
- DNS temporarily fails to resolve.
- A database connection pool cannot open connections because the service is unavailable.
- Object storage rejects uploads due to environment-level quota or permissions.

### 2.5. A Single Failure Can Have Multiple Labels

For example, an overloaded database causes a request to time out; the test or client then retries and creates a duplicate record because the endpoint is not idempotent. The initiating trigger may be infrastructure; the product defect lies in retry handling; and the test may lack an assertion for duplicates. Record one primary cause and contributing causes so the event chain is not lost.

## 3. Initial Signal Table to Guide Triage

The table below helps select where to start investigating. These are heuristics, not automated classification rules.

| Symptom | Potentially Involved Categories | Evidence to Inspect |
|---|---|---|
| Expected consistently differs from actual | Product, data, or test oracle | Requirements, payload, fixture, assertion. |
| Test fails on every run with the same input | Product, test, or data | Reproduction, contract, seed, and state. |
| Test fails only when run in parallel | Test isolation, data, or infrastructure | Worker/thread ID, namespace, locks, and resource metrics. |
| Multiple suites time out on the same dependency | Infrastructure or shared dependency | Health, latency, network, connection pool. |
| One test fails intermittently while others are stable | Test flakiness, race, or resource contention | Timeline, trace, thread dump, retry history. |
| Test cannot find a record | Data, eventual consistency, or product | Setup result, query, replication lag, operation ID. |
| Browser crashes on a specific runner | Infrastructure, browser compatibility, or test resource leak | Browser version, memory, crash log, runner image. |
| Assertion passes in isolation but fails in suite | Test state leak or shared data | Execution order, static state, cleanup, shared namespace. |
| Many tests fail immediately during setup | Infrastructure or configuration | Readiness probe, secrets, service startup, environment manifest. |
| Only one version/configuration fails | Product or compatibility | Version pair, feature flags, runtime, and contract. |

## 4. Collecting Evidence Before Modifying the Environment

Initial evidence often disappears after cleanup, retries, or new deployments. Before resetting data or rerunning tests, preserve the information needed for reproduction.

### 4.1. Minimum Evidence Set

- Run ID, build ID, commit SHA, and test ID.
- Execution ID, attempt number, worker/shard, and thread ID when applicable.
- Start/end timestamps and timezone.
- Full test report, assertion message, and stack trace.
- Redacted inputs, fixture version, seed, and test data namespace.
- Application logs, test runner logs, and trace/correlation IDs.
- Environment manifest: OS/image, runtime, browser, database, and dependency versions.
- Configuration revision, feature flags, and relevant environment settings.
- Resource metrics: CPU, memory, disk, network, and connection pool.
- Setup, teardown, and artifact upload results.

You do not need to collect everything for every test. Select evidence based on failure type and risk, while avoiding storing secrets or personal data.

### 4.2. Preserve the First Failure

If the test runner or application retries automatically, store each attempt. The first attempt may contain the root cause; subsequent attempts may pass due to changed timing or state.

The final report should reflect **PASSED_AFTER_RETRY** or an equivalent status rather than overwriting the initial failure with a plain Pass.

### 4.3. Snapshot State Before Cleanup

For data defects or race conditions, cleanup may delete the exact record needed for investigation. Capture a controlled snapshot—such as row IDs, state transitions, fixture namespace, and event IDs—before teardown. Do not dump the entire database if only a single record is needed.

### 4.4. Verify Stored Artifacts

After uploading logs, traces, or screenshots, verify that the artifacts exist, have appropriate checksums or sizes, and that the manifest points to the right attempt. Local files on a worker are not durable evidence if the workspace will be deleted.

## 5. Identifying the Failure Phase

A phase-based timeline helps isolate where the first deviation occurred.

| Phase | Activity | Failure Examples |
|---|---|---|
| Discovery | Locate and select tests | Test is filtered out by mistake or not discovered. |
| Environment setup | Start dependencies and runner | Database, browser, or container is not ready. |
| Fixture setup | Create data and preconditions | User or record does not exist. |
| Action | Send request, click, or call service | Product returns an error or test performs wrong action. |
| Observation | Capture response, event, or UI state | Listener registered too late, reading from unsynchronized replica. |
| Assertion | Compare actual with expected | Wrong product behavior or wrong oracle. |
| Teardown | Clean up and release resources | Cleanup deletes wrong data or throws an exception. |
| Reporting | Write report and upload artifacts | Missing report, wrong mapping, or upload error. |

### 5.1. Finding the First Deviation

Do not look only at the phase with the final exception. If setup creates bad data, the action still runs and the assertion only detects the discrepancy afterward. The root cause lies in setup/data rather than the assertion.

Use timestamps, operation IDs, and trace spans to link events. Watch out for clock skew between the runner and services; correlation IDs are generally more reliable than comparing timestamps alone.

### 5.2. Distinguishing Setup Failures from Product Failures

If preflight checks show a dependency is unhealthy, tests do not have valid conditions to evaluate product behavior. Mark a setup/infrastructure failure and halt dependent tests rather than filing dozens of product defects from cascading failures.

Conversely, if readiness is met and an endpoint returns behavior that violates its contract, continue investigating the product.

## 6. Evidence-Based Triage Workflow

A consistent triage workflow helps different engineers classify the same failure in a comparable way.

1. **Confirm the failure:** inspect the report, assertion, exit code, and artifacts.
2. **Determine scope:** single test, single shard, single dependency, or multiple suites.
3. **Identify the phase:** discovery, setup, action, observation, assertion, teardown, or reporting.
4. **Verify preconditions:** are data, credentials, config, and environment valid?
5. **Compare expected against actual:** based on versioned requirements and contracts.
6. **Assign preliminary classification:** product, test, data, infrastructure, or unknown.
7. **Reproduce under control:** preserve commit, input, seed, and environment.
8. **Find primary cause and contributing factors:** do not stop at the symptom.
9. **Select owner and action:** fix product, fix test, rebuild fixture, restore infra, or collect more evidence.
10. **Verify after fix:** run targeted tests, related regressions, and verify no side effects are introduced.

### 6.1. When Evidence Is Insufficient

Use the status **UNKNOWN** or **NEEDS_TRIAGE**. Do not force a product defect label just because a test is red, nor close something as an infrastructure issue just because it ran on CI.

Document the current hypothesis, missing evidence, and next steps required to distinguish between competing hypotheses.

### 6.2. Separating Detection Owner and Resolution Owner

The QA team may detect the failure and manage triage, while the resolution owner resides in the service team, data platform team, or CI infrastructure team. Record separately who detected the failure, who is responsible for investigating, and who approves defect closure.

## 7. Identifying and Verifying Product Defects

A product defect must be proven with a valid test and a trustworthy oracle.

### 7.1. Verify Requirements and Contracts

Check:

- Effective requirements or acceptance criteria.
- Correct version of API, event, and schema contracts.
- Whether expected behavior accounts for feature flags and support policies.
- Scenario preconditions.
- Business invariants that must hold.

If the test's expectation is outdated, updating the test to match the new contract may be the right path. If the implementation violates the active contract, file a product defect.

### 7.2. Use an Independent Oracle

Do not compare results solely against logic copied from the implementation. For example, a fee calculation test should derive its expected value independently from approved business rules or reference data. If both the test and production code share the same flawed calculation function, the test can produce a false Pass.

### 7.3. Verify Side Effects

For write operations, check the final state and related side effects:

- Record is created exactly once.
- Transaction commits or rolls back properly.
- Event is published with the right payload.
- Audit entry is created.
- Permissions and ownership are preserved.
- No out-of-scope data is modified.

An HTTP 200 alone is not sufficient proof that an operation succeeded.

### 7.4. Verify Against a Specific Build and Environment

Record the provider/build digest, configuration, database schema, and dependency versions. If a defect occurs only on a specific version, keep the version and environment pair as part of the reproduction.

### 7.5. When to File a Product Defect

File a defect when you can demonstrate actual behavior, expected behavior, valid preconditions, and supporting evidence. If behavior is unclear or the test oracle is unreliable, continue triaging before attributing the fault to the product.

## 8. Identifying Test and Test Harness Defects

A good test must verify meaningful behavior, synchronize properly, and avoid generating failures of its own.

### 8.1. Incorrect Assertions or Weak Oracles

Examples:

- Comparing locale-dependent display strings when the contract only guarantees a value.
- Checking timestamps as strings instead of `Instant`.
- Expecting a record ordering that the API does not guarantee.
- Asserting an implementation detail instead of behavior.
- Using the same code to compute both expected and actual values.

Review requirements and test design before changing production code.

### 8.2. Improper Synchronization and Waits

Fixed sleeps can be too short on slow runners and unnecessarily long on fast runners. Use condition-based waits with a deadline—for example, waiting for a response, event, or element state.

If a listener is registered after the action occurs, the test can miss the event. Register observers before the action and use a correlation ID to verify the right event.

### 8.3. Locators and Browser Tests

Locators that depend on internal CSS or volatile text can break during UI refactors. Prefer stable selectors based on roles, labels, or managed test IDs. On failure, capture appropriate DOM snapshots, screenshots, console logs, and network evidence.

If an element is obscured by an overlay or not yet enabled, distinguish UI behavior defects from locator/wait issues.

### 8.4. Mocks and Stubs Diverging from Contracts

A mock may return statuses, schemas, or timings that differ from the real provider. If unit tests pass while contract or integration tests fail, compare mock behavior against contract artifacts and provider versions.

Mocks should not become an independent source of truth for an API.

### 8.5. Test Isolation and Cleanup

Static fields, `ThreadLocal`, singleton caches, system properties, or shared database namespaces can introduce order dependencies. Check:

- Tests running standalone vs. in the suite.
- Different execution orders.
- Parallel execution.
- Cleanup when an assertion throws an exception.
- Reused worker threads.
- Per-test or per-run fixture namespaces.

### 8.6. Faulty Test Code Does Not Exclude a Product Bug

Do not conclude "test defect" simply because editing an assertion makes the test green. Cross-check the behavior against requirements and check for regressions. A faulty test can coexist with a product bug that the old test failed to catch.

## 9. Identifying Data and Fixture Defects

Data is part of preconditions. A test is meaningful only when the data genuinely represents the scenario under test.

### 9.1. Inspect Data Provenance

Specify:

- Fixture ID/version.
- Seed and generator version.
- Dataset or snapshot ID.
- Schema/migration version.
- Namespace/tenant.
- Setup operation result.
- Creation and cleanup timestamps.

If you do not know where the data came from, it is hard to tell whether a failure stems from product behavior or dataset drift.

### 9.2. Check Completeness and Relationships

Verify required fields, unique keys, foreign keys, references, and record state. A test querying orders by customer ID will return empty if the fixture created the order under a different customer.

### 9.3. Check Freshness and Eventual Consistency

A newly written record may not yet appear on a read replica or search index. Tests should wait for contract-supported conditions within a deadline. If the deadline expires without an update, record replication/index lag and the operation ID to distinguish unsynchronized data from a product bug.

Do not use a fixed sleep to mask a poorly understood consistency contract.

### 9.4. Seeds and Reproducibility

Use a fixed seed or log the actual seed used by the generator. For randomized data, save the shrunk input or minimal failing payload. Do not share a single global random generator across the whole suite if consumption order can change.

### 9.5. Data Contamination and Parallel Tests

Two workers may share an email, order number, or tenant and overwrite each other's data. Create namespaces per run, execution, or attempt, or use unique keys. Cleanup should delete only resources owned by that test.

### 9.6. Boundary Data and Data Quality

Check boundary cases such as null, empty, duplicates, max length, timezones, encoding, precision, and DST transitions. If a test data generator unintentionally produces invalid data, the failure may be a data defect rather than a product defect.

## 10. Identifying Infrastructure and Environment Failures

Infrastructure is the foundation on which tests execute. An environment that fails to meet preconditions can produce widespread false failures.

### 10.1. Readiness Differs from Process Started

A container with a running process does not guarantee the service is ready to accept requests. Use health/readiness probes that verify required dependencies. Record when the service became ready and the probe results.

### 10.2. Resource Exhaustion

Monitor:

- CPU throttling and load.
- Memory usage, GC pauses, and OOM kills.
- Disk usage, inodes, and temporary storage.
- File descriptors.
- Thread pools and connection pools.
- Browser process count.
- Container restarts and evictions.

A cluster of tests failing simultaneously when memory or connection pools run out usually indicates infrastructure or resource contention.

### 10.3. Network, DNS, and TLS

Collect DNS resolution results, connection errors, routes, certificate expiry/hostnames, and proxy configurations. Distinguish transient outages from permanent misconfigurations.

Do not disable TLS verification or add unbounded retries just to make a pipeline green.

### 10.4. Dependency Health

Record the state of databases, brokers, object storage, identity providers, and dependent services. If multiple suites sharing a dependency fail at the same time, inspect the shared system before filing separate product defects.

### 10.5. Runner Images and Toolchains

Pin or record OS/container images, JDK/runtime, browser/driver, test framework, locale, and timezone. A runner image change can alter the behavior of many tests at once.

### 10.6. Configuration and Secret Injection

Incorrect configuration typically falls under environment/configuration, whereas if the application reads valid config and handles it contrary to the contract, it may be a product defect. Check config sources, versions, precedence, feature flags, and secret access permissions without printing secret values to logs.

## 11. Failures Resulting from Cross-Category Interactions

Not every failure belongs to a single category. Record the causal chain and distinguish the trigger from the defect to be fixed.

### 11.1. Example: Infrastructure Trigger and Product Defect

The database temporarily loses connectivity. The client retries an order creation request. On the first attempt, the server already committed, but the response was lost; the retry creates a second order.

- Trigger: network/database interruption.
- Product defect: endpoint fails to enforce idempotency for the same operation.
- Test gap: suite lacks coverage for ambiguous outcomes and duplicate side effects.

Fixing infrastructure can reduce frequency, but idempotency must still be fixed and a regression test added.

### 11.2. Example: Data Defect and Test Defect

A test expects to find an active user, but the fixture creates a disabled user. The test may also use an assertion message that does not report the user's status.

- Primary cause: fixture violates preconditions.
- Contributing test issue: setup does not assert user status after creation.
- Action: fix the fixture and add a setup assertion.

### 11.3. Example: Product Defect Masked by a Test Defect

An API returns null for a required field. The test uses an assertion that checks only the wrapper object without inspecting inner fields. The test falsely passes.

- Product defect: response violates schema.
- Test defect: oracle fails to validate required fields.
- Action: fix the product and strengthen assertion coverage.

### 11.4. Recording Primary Cause and Contributing Factors

A defect can have a primary category alongside one or more contributing categories. Documenting this relationship prevents teams from passing blame back and forth while ensuring all causes are addressed.

## 12. Distinguishing Flaky Tests from Deterministic Failures

A flaky test produces inconsistent results when code, inputs, and conditions are supposedly equivalent. It can originate from tests, the product, data, or infrastructure.

### 12.1. Signals of Flakiness

- Fails once and passes on rerun.
- Fails only when executed in parallel.
- Fails only on a specific worker.
- Failure depends on timing or test order.
- High retry success rate while first-attempt failures keep occurring.
- Same commit and seed yield different outcomes.

### 12.2. Do Not Label a Test Flaky Too Early

A race condition bug in the product can also appear intermittently. A real network failure can disappear on retry. "Flaky" describes the instability of the observation, not the root cause.

You must still classify the primary cause.

### 12.3. Measuring Stability

Track first-attempt failure rate, retry count, pass-after-retry rate, test duration distribution, and failure signatures. Compare across runners, shards, environments, and dependency versions.

### 12.4. How to Investigate

- Run the test in isolation with the same seed.
- Run the test before and after suspected sibling tests.
- Run sequentially and in parallel.
- Log thread/worker IDs and resource namespaces.
- Replace fixed sleeps with condition waits.
- Use a fake clock for time-based logic.
- Inspect cleanup and shared state.
- Preserve artifacts from every attempt.

### 12.5. Controlled Quarantine

If a test must be temporarily removed from a release gate, record the owner, defect link, reason, expiration date, and criteria for un-quarantining. Continue running the test in a separate job for monitoring. Quarantine is not a way to close a failure.

## 13. Reproducing Failures Under Controlled Conditions

Reproduction confirms hypotheses and validates fixes. A good reproduction preserves all influential conditions.

### 13.1. Preserve Exact Versions

Record the commit SHA, build artifact digest, dependency versions, schema version, and runner image. If the code has changed, the reproduction no longer matches the original conditions.

### 13.2. Preserve Inputs and Data State

Save redacted payloads, fixture version, seed, namespace, and operation IDs. For sensitive data, create a synthetic equivalent instead of copying production data.

### 13.3. Preserve Critical Environment Settings

Pin the relevant runtime, timezone, locale, browser, database, and feature flags. You do not need to freeze every variable if it does not affect the failure; prioritize variables supported by evidence.

### 13.4. Minimize the Scenario

Create a minimal reproducer containing:

- The single required test or operation.
- Minimal input that still triggers the failure.
- Specific preconditions.
- Minimal dependencies/configuration.
- An assertion checking only the violated invariant.

A minimal reproducer helps isolate causes and shortens debugging time.

### 13.5. Change One Variable at a Time

Once reproducible, vary one factor at a time—such as runtime, fixture, worker count, or dependency version. If changing a factor makes the failure disappear, that supports your hypothesis, provided no other factor changed simultaneously.

## 14. Root Cause Analysis and Fault Localization

Root cause analysis identifies the underlying condition that can be eliminated or controlled to prevent recurrence.

### 14.1. Build a Timeline

Correlate events by run ID, correlation ID, operation ID, and attempt. Explicitly record:

- Test setup start/end.
- Fixture creation.
- Request dispatch.
- Service receipt and processing.
- Transaction commit/rollback.
- Event publish/consume.
- Assertion and teardown.
- Retry or cancellation.

A timeline identifies the first deviation and prevents jumping to conclusions from the final exception.

### 14.2. Use Evidence-Backed 5 Whys

Example:

1. Why didn't the test see the order? Because the query returned empty.
2. Why did the query return empty? Because the order had not appeared in the read model yet.
3. Why hadn't the read model updated? Because the consumer had not processed the event.
4. Why hadn't the consumer processed it? Because the message was retrying due to a schema parse error.
5. Why was there a schema parse error? The new provider emitted an enum value that the old consumer did not support.

The root cause may be the lack of a compatibility policy or missing consumer handling for extensible enums. Each step requires evidence, not merely chained speculation.

### 14.3. Fishbone or Fault Tree

Hypotheses can be grouped by:

- Product/code.
- Test/harness.
- Data/fixture.
- Infrastructure/environment.
- Dependency/protocol.
- Process/configuration.

A fault tree lists the necessary conditions for the symptom to appear. Use it when a failure involves simultaneous causes or spans multiple services.

### 14.4. Distinguish Trigger from Root Cause

A trigger is the event that surfaced the error this time—such as a network reset. The root cause is the weakness that allowed the trigger to turn into an unhandled failure—such as missing idempotency or an improper timeout policy.

Mitigating the trigger may reduce incidents; addressing the root cause makes the system resilient to similar triggers in the future.

### 14.5. Blameless Analysis

Focus analysis on design, guardrails, visibility, ownership, and process. The useful question is "How did the system allow this failure through?" rather than "Who caused this error?"

## 15. Severity, Priority, and Ownership

Not every test failure has the same impact. Severity describes impact; priority describes resolution urgency.

### 15.1. Severity Criteria

Consider:

- Scope of affected users/services.
- Data loss or data corruption.
- Security/privacy impact.
- Ability to complete critical workflows.
- Frequency and reproducibility.
- Whether a workaround exists.
- Whether a release or deployment is blocked.

### 15.2. Decouple Severity from Failure Category

An infrastructure failure can have high severity if it blocks an entire release. A product bug can have low severity if it affects only a rare edge case. Category guides investigation direction; severity measures impact.

### 15.3. Layer-Based Ownership

| Category | Typical Owner | Action |
|---|---|---|
| Product | Team owning the service/component | Fix behavior and add regression test. |
| Test | QA/test platform or test author | Fix oracle, synchronization, or fixture harness. |
| Data | Data/test environment owner | Fix generator, seed, migration, or namespace. |
| Infrastructure | Platform/CI/SRE | Restore runner, dependency, capacity, or configuration. |
| Unknown | Triage owner | Collect more evidence and separate hypotheses. |

Specific owners depend on organizational structure; one person must be accountable for coordinating until a conclusion is reached.

## 16. Writing an Actionable Defect Report

A good defect report allows the assignee to reproduce the issue and verify the fix without asking basic follow-up questions.

### 16.1. Required Contents

- Title describing the symptom and component.
- Category and primary/contributing causes if known.
- Expected behavior and requirement/contract reference.
- Actual behavior.
- Preconditions and test data.
- Reproduction steps.
- Frequency and attempt count.
- Build/commit/environment.
- Run/test/execution ID.
- Evidence links and correlation/operation IDs.
- Severity, priority, and owner.
- Workaround or release impact.
- Hypothesis and confidence level if root cause is not yet confirmed.

### 16.2. Short Report Example

~~~text
Title: Orders API creates duplicate orders when response times out after commit

Category:
  Primary: Product
  Contributing: Infrastructure trigger

Expected:
  The same idempotency key creates only one order.

Actual:
  Client timed out after the first attempt; retrying the same business request created a second order.

Precondition:
  Provider build 4.2.1, PostgreSQL 16, retry policy 2 attempts.

Reproduction:
  1. Send POST /orders with idempotency key K.
  2. Allow the server to commit, but drop the first response.
  3. Client retries the same request.
  4. Query orders by business reference.

Evidence:
  Run ID, operation ID, request trace, database record IDs.

Impact:
  Can create duplicate orders under intermittent network conditions.
~~~

This example illustrates report structure; actual values must come from a real run.

### 16.3. Do Not Embed Sensitive Data

Redact tokens, cookies, passwords, PII, and restricted payloads. Use artifact IDs or authorized internal links instead of pasting raw logs into broadly accessible tickets.

### 16.4. Defect Closure Criteria

A defect should only be closed when:

- The root cause or accepted cause has been addressed.
- A regression test demonstrates the expected behavior.
- Related tests and target environments have been verified.
- No remaining side effects or data corruption exist.
- Post-fix evidence is linked.
- The owner/reviewer accepts the result.

## 17. Measuring Failures and Improving CI/CD

Counting only the total number of red tests is insufficient to assess suite quality or environment stability.

### 17.1. Useful Metrics

- Failure count by category and component.
- First-attempt failure rate.
- Pass-after-retry rate.
- Unknown/needs-triage rate.
- Time to triage and time to resolution.
- Defect reopen rate.
- Flaky test rate by test ID.
- Setup failure rate by runner/image.
- Artifact completeness rate.
- Failure concentration by dependency/version/shard.
- Escaped defects post-release.

### 17.2. Avoid Metrics That Drive Wrong Behavior

Do not treat the number of passing tests as the sole target. Do not reward reducing failures by disabling tests or increasing retries. Do not compare teams purely by defect counts without considering severity and coverage.

Track trends over time and normalize by execution unit count.

### 17.3. Failure Signatures and Grouping

Failures can be grouped by exception type, normalized stack frame, error code, service, test ID, and phase. Do not group solely by message text because messages may contain random IDs or vary across versions.

Grouping helps reveal multiple tests hitting a single dependency failure, but you must still inspect the evidence to confirm a shared root cause.

### 17.4. Periodic Reviews

During test operations reviews, inspect:

- Unclear failure categories.
- Flaky tests with high first-attempt failure rates.
- Recurring infrastructure issues.
- Drifted fixtures or test data.
- Overdue or unowned defects.
- Missing or prematurely expired artifacts.
- Retry policies masking failures.

Each trend needs an action, owner, and due date.

## 18. Triage Checklist and Classification Decision Examples

### 18.1. Triage Checklist

- [ ] Report and first failure have been preserved.
- [ ] Run, test, attempt, and build have been identified.
- [ ] Phase of first deviation has been identified.
- [ ] Preconditions, fixtures, and seeds have been verified.
- [ ] Environment readiness and dependency health have been checked.
- [ ] Expected behavior is sourced from a requirement or contract.
- [ ] Actual behavior is documented with evidence.
- [ ] Primary category and contributing factors are distinguished.
- [ ] Reproduced, or reasons why reproduction failed are documented.
- [ ] Owner and next action are assigned.
- [ ] Defect/report contains no secrets or sensitive data.
- [ ] Regression evidence is linked upon issue closure.

### 18.2. Decision Examples

**Case A: Multiple API tests time out together**

The tests share a database. Health probes show database restarts and an exhausted connection pool. Initial classification is infrastructure; retain database logs, runner metrics, and restart timestamps. Only file a product defect if evidence also shows the application handles timeouts contrary to contract.

**Case B: A test consistently returns an incorrect order total**

Fixtures and inputs are valid, and the result reproduces on the same build and database. The oracle is calculated independently from business rules. Classify as a product defect and add a regression test for the scenario.

**Case C: UI test fails when executed in parallel**

The test passes alone; in parallel, user context bleeds across tests. Thread ID logs and namespaces show a `ThreadLocal` is not cleared. Classify as a test/harness or shared-state defect depending on code ownership; add a test proving cleanup between two tasks on the same worker.

**Case D: Query returns empty immediately after creating a record**

The write API returns an operation ID and commits successfully; the read model updates asynchronously. If the consistency contract allows eventual visibility, the test should wait for the condition within a deadline. If the deadline expires without updating, investigate the consumer/index pipeline and record replication lag.

**Case E: Test cannot find the browser**

The runner image lacks a browser binary compatible with the driver. Classify as infrastructure/toolchain compatibility, record the image digest and browser/driver versions. Do not tweak locators or increase wait timeouts.

## Conclusion

Reliable failure classification depends on preconditions, failure phase, expected contracts, and evidence. Product defects are behaviors that violate requirements under valid conditions; test defects reside in oracles, harnesses, synchronization, or isolation; data defects stem from fixtures, seeds, or state; infrastructure failures come from runners, dependencies, networks, and resources. A single failure can involve multiple factors, so record both the primary cause and contributing factors.

A strong process preserves the first attempt, pinpoints the first deviation, reproduces failures with traceable versions/inputs/environments, and establishes root cause before assigning ownership. When defect reports specify expected/actual, reproduction, evidence, severity, and regression criteria—and CI tracks failures by category rather than merely counting red tests—teams can reduce flakiness, fix defects at the right layer, and maintain trustworthy test results.
