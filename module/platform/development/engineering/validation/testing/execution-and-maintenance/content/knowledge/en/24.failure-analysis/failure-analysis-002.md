# Reading Assertion Failures, Exceptions, and Stack Traces for Root Cause

When a test fails, the test report typically displays an assertion failure, an exception, or a stack trace. These lines tell you what happened during the run, but they do not always point straight to the root cause. An assertion can fail because fixture data is wrong; an exception can be wrapped across multiple layers; a stack trace can start in a library or framework; a cleanup error can mask the first failure; and an asynchronous error can surface on a different thread.

Proper analysis requires connecting three kinds of evidence: **the condition the test expected, the execution path that actually ran, and the system state at the time of failure**. Do not stop at the red assertion line or the final exception in the report. Identify what the test checked, where the actual value came from, where the exception was thrown, which layers propagated the cause, and what evidence confirms your hypothesis.

This guide walks through a repeatable process for reading assertion failures, exceptions, and stack traces; distinguishing detection location from fault location; handling cause chains, suppressed exceptions, and asynchronous errors; and synthesizing findings into a reproducible, traceable defect report.

## 1. Distinguishing Failure Symptom from Root Cause

A failure report can express three layers of information:

- **Symptom:** the observable manifestation—such as expected 200 but actual 500, a test timeout, or a null field.
- **Failure location:** where the test framework detected the mismatch or where the exception was thrown/propagated.
- **Root cause:** the condition or defect that created the mismatch—such as a missing fixture record, bad mapping, rolled-back transaction, insufficient permissions, or a race condition.

For example, a test contains the assertion:

~~~java
assertEquals("ACTIVE", account.getStatus());
~~~

The report shows expected `ACTIVE`, actual `PENDING`. The assertion line is where the mismatch was detected. However, the cause could be:

- The test never invoked the account activation step.
- The activation event has not been processed by the consumer yet.
- The worker failed before updating the status.
- The test read from an unsynchronized replica.
- The fixture created the account in `PENDING` state, while the test assumed `ACTIVE`.
- The application has a defect in its state transition rule.

You cannot determine the root cause from expected/actual alone. Trace the origin of the actual value and verify state across preceding steps.

## 2. Reading the Structure of an Assertion Failure

An assertion failure usually contains:

- Test name or test case ID.
- Assertion message.
- Expected value.
- Actual value.
- Assertion file path and line number.
- Diff or object representation.
- Test framework stack trace.

Example:

~~~text
org.opentest4j.AssertionFailedError:
expected: <ACTIVE> but was: <PENDING>
    at org.junit.jupiter.api.AssertionFailureBuilder.build(...)
    at org.junit.jupiter.api.Assertions.assertEquals(...)
    at com.example.account.AccountServiceTest.activatesAccount(AccountServiceTest.java:84)
~~~

How to read it:

1. The assertion failed because the two values are not equal.
2. Expected is `ACTIVE`; actual is `PENDING`.
3. The framework constructed an `AssertionFailedError` to represent the mismatch.
4. The frame in the test class shows the assertion is at line 84.
5. Read the lines before the assertion to see where `actual` came from and what action was executed.

Line 84 is not necessarily where the application failed. It is simply where the test compared the result against its expectation.

## 3. Verifying Whether Expected Is Correct

When an assertion fails, never assume the expected value is automatically correct. Check `expected` against versioned requirements, API contracts, or business rules.

Questions to answer:

- Was `expected` derived from a requirement, a fixture, or hard-coded?
- Does the applied requirement match the right version?
- Is the test checking the right role, tenant, and initial state?
- Does `expected` depend on timezone, locale, rounding, or ordering?
- Did the business rule change while the test remained unupdated?
- Was `expected` computed using the same logic as the code under test?

If `expected` is produced by calling the same production function, the test can repeat the same defect on both sides. For critical logic, use independent values or a reviewed oracle.

## 4. Verifying Where Actual Came From

The actual value can originate from many sources:

- Method return value.
- Object field after mutation.
- API response.
- Database query.
- Cache or read replica.
- Message/event processed by a consumer.
- File or process output.
- Clock, random generator, or external service.

Trace backward step by step:

1. Identify the expression producing `actual`.
2. Identify the object or resource that the expression reads.
3. Identify where that object was created or loaded.
4. Identify which operation updated its state.
5. Identify which dependency supplied the data.
6. Inspect the data immediately before and after the relevant operation.

If `actual` came from a database, preserve the query or repository method, transaction context, and pseudonymized record IDs. If `actual` came from an API, retain the request ID, status, response schema, and sanitized correlation ID.

## 5. Distinguishing Common Assertion Types

Each assertion has its own semantics. Reading the assertion type correctly prevents misdirected investigation.

| Assertion | What Is Checked | Common Pitfalls |
|---|---|---|
| Equality | Two values match by equality semantics | Wrong value, precision, or `equals` implementation |
| Identity | Two references point to the same object | Confusing `equals` with same instance |
| Null/not null | Nullability state | Missing fixture data or faulty mapping |
| True/false | Boolean condition | Wrong business condition or setup |
| Collection contains | Expected element is present | Missing data or broken equality |
| Collection order | Element sequence | Query/collection has no ordering contract |
| Exception assertion | Expected exception type is thrown | Exception not thrown or wrong type |
| Timeout assertion | Completes within limit | Real slowdown, bad synchronization, or unsuitable test timeout |
| Floating point | Numeric value within tolerance | Precision/rounding error or unit mismatch |

For floating-point numbers, check tolerance and units. For collections, verify whether ordering is part of the contract. For objects, verify that equality semantics cover the required fields.

## 6. Reading Object and Collection Diffs

Assertion frameworks often display a diff between expected and actual. Locate the first differing field and inspect related fields.

Example:

~~~text
expected: Customer(
  id=USER_01,
  status=ACTIVE,
  region=APAC
)
 but was: Customer(
  id=USER_01,
  status=PENDING,
  region=APAC
)
~~~

Here, only `status` differs. Investigate the status transition first instead of re-checking unrelated fields.

For collections, reports may indicate missing, extra, or out-of-order elements. Distinguish:

- Wrong set membership: missing or extra data.
- Wrong order: sorting or query ordering issue.
- Duplicates: fixture or join producing repeated records.
- Object comparison failure: `equals`/`toString` or a differing field.
- Empty collection: filter, pagination, or uncreated data.

If the framework only prints object hashes or reference addresses, improve the assertion message or use an appropriate recursive comparison.

## 7. Reading Exceptions and Classifying Error Types

In Java, common categories include:

- **Checked exception:** an API declares that callers must handle or propagate the condition.
- **RuntimeException:** a runtime error not required to be declared in method signatures.
- **Error:** a severe runtime/JVM issue or condition that applications normally should not try to handle as a business error.
- **Assertion failure:** the test framework signals an unmet expectation; typically represented by a framework-specific `Error` type.

Not every exception is an application defect. A test may intentionally trigger a validation exception to test error handling. Conversely, a caught exception converted into a 200 response can still hide a defect.

Read the exception type alongside its message, cause, frames, and test intent. An exception name alone is never enough to conclude.

## 8. Reading Stack Traces Top-Down and Bottom-Up

Java stack traces typically list frames from where the exception was thrown up through callers. To understand the flow:

- Read the top to identify the current exception and message.
- Find the first frame belonging to application or test code.
- Read subsequent frames to understand the caller chain.
- Locate `Caused by` sections to inspect wrapped causes.
- Locate `Suppressed` sections to identify errors raised during cleanup or closing.
- Match line numbers against the exact source/build that executed.

Example:

~~~text
java.lang.IllegalStateException: Cannot activate account
    at com.example.account.AccountService.activate(AccountService.java:117)
    at com.example.account.AccountController.activate(AccountController.java:52)
    at com.example.account.AccountServiceTest.activatesAccount(AccountServiceTest.java:84)
Caused by: java.sql.SQLException: duplicate key value
    at org.postgresql.jdbc.PgStatement.execute(...)
    at com.example.account.AccountRepository.insertAudit(AccountRepository.java:203)
    at com.example.account.AccountService.activate(AccountService.java:109)
~~~

The outermost exception is `IllegalStateException` thrown at `AccountService.java:117`. The inner cause is `SQLException`, triggered while inserting an audit record. This is a stronger technical clue pointing to a data/constraint error. Still, verify which key collided, which fixture created the record, and why the audit insert happened.

## 9. The Top Frame Is Not Always the Root Cause

The top frame usually indicates where an exception was instantiated or thrown. It does not prove where the faulty condition originated.

Example:

~~~text
java.lang.NullPointerException:
Cannot invoke "Profile.getName()" because "profile" is null
    at com.example.ui.ProfilePresenter.render(ProfilePresenter.java:61)
    at com.example.ui.ProfileController.show(ProfileController.java:29)
    at com.example.ui.ProfilePresenterTest.rendersProfile(ProfilePresenterTest.java:73)
~~~

Line 61 is where the code dereferenced a null `profile`. The root cause could be:

- Repository returned `null` instead of `Optional` or an empty result.
- Test failed to prepare the profile.
- Mapper filtered out the profile.
- Wrong cache key returned an empty value.
- Controller failed to handle the not-found case.

Trace the origin of `profile` before choosing a fix. Adding a null check may stop the exception while still hiding a repository or setup defect.

## 10. Analyzing Cause Chains

Exceptions may be wrapped across multiple layers to add context:

~~~text
CompletionException
  Caused by: ServiceUnavailableException
    Caused by: SocketTimeoutException
~~~

Each layer serves a role:

- `CompletionException`: wrapper from an asynchronous API.
- `ServiceUnavailableException`: application/service layer interpreting dependency unavailability.
- `SocketTimeoutException`: network operation did not finish within its deadline.

The deepest cause is not always the business root cause. A socket timeout may stem from an overloaded service, DNS, firewall, oversized request body, or misconfigured timeout. Use the cause chain to narrow the search, then corroborate with metrics and traces.

When wrapping exceptions in code, preserve the original cause:

~~~java
try {
    repository.save(entity);
} catch (SQLException e) {
    throw new PersistenceException("Unable to save account", e);
}
~~~

Do not construct a new exception with only a message and drop the cause:

~~~java
throw new PersistenceException("Unable to save account");
~~~

The second approach discards the `SQLException` stack trace and makes investigation harder.

## 11. Technical Root Cause vs. Process Root Cause

A low-level exception does not always answer "why did the defect happen?"

Example:

- Technical: database rejects a duplicate key.
- Proximate cause: two workers both created an audit record for the same operation.
- Systemic cause: retries lack idempotency or exclusive claiming.
- Process cause: test plan omitted concurrent retries after timeout.

Depending on analysis scope, the root cause may be a code defect, data, configuration, environment, dependency, or missing process control. Do not stop at "database error" if the database was enforcing a properly defined constraint.

Document the level of conclusion: symptom, technical cause, contributing factors, and process gap if any. Avoid lumping everything under a vague "backend issue" label.

## 12. Reading `Caused by` and Exception Wrapping

When encountering multiple `Caused by` clauses:

1. Record the outermost exception and message.
2. Read each cause in sequence.
3. Locate the first cause belonging to code/frameworks your team controls.
4. Locate lower causes indicating failures in I/O, persistence, or parsing.
5. Check whether each layer added useful context or dropped information.
6. Identify which layer can handle or retry the error.
7. Cross-check logs and traces at the same timestamp.

Wrappers are helpful when they add an operation ID or domain context. If a wrapper merely repeats the message, it lengthens the stack trace without adding value. Exception design should distinguish failure types and preserve causes.

## 13. Reading Suppressed Exceptions

Java `try-with-resources` preserves the primary exception and attaches errors thrown while closing resources as suppressed exceptions.

Example:

~~~text
java.io.IOException: Failed while reading input
    at com.example.ImportService.importFile(ImportService.java:72)
    Suppressed: java.io.IOException: Failed to close stream
        at com.example.ImportService.openInput(ImportService.java:41)
Caused by: java.nio.file.NoSuchFileException: input.csv
~~~

The primary exception indicates the file does not exist. The close failure is suppressed, arising during cleanup. Do not ignore suppressed exceptions if they reveal resource leaks or incomplete cleanup; at the same time, do not mistake them for the initial cause.

When multiple suppressed exceptions appear, inspect them per resource and closing order. This is valuable for database connections, streams, transactions, and test fixture teardown.

## 14. Failures in Setup, Test Body, and Teardown

A test executes across distinct lifecycle phases:

~~~text
BeforeAll / BeforeEach
        |
        v
Test body
        |
        v
AfterEach / AfterAll
        |
        v
Report result
~~~

Failures can occur in any phase:

- Setup fails: the test body never ran or ran only partially.
- Test body fails: assertion or exception within the behavior under test.
- Teardown fails: cleanup, transaction rollback, or resource close errors.
- Multiple failures: both test body and cleanup fail.

Read the report to identify the lifecycle phase. If setup failed, assertions in the test body may never have executed. If teardown failed, the business outcome may have succeeded while the test is still marked failed due to unreleased resources.

Do not alter assertions if the failure actually occurred in fixture setup or cleanup. Record the primary failure and cleanup failure separately.

## 15. Reading Stack Traces for Asynchronous Failures

With `Future`, `CompletableFuture`, or executors, exceptions may be wrapped or shifted onto another thread.

Example:

~~~java
CompletableFuture<Result> future =
    CompletableFuture.supplyAsync(() -> service.load());

Result result = future.join();
~~~

If the supplier throws, `join()` may throw `CompletionException` whose cause is the original exception. With `Future.get()`, callers receive `ExecutionException`. The caller's stack trace shows where the code waited for the result; the cause shows the error inside the worker.

Verify:

- Was the task actually submitted?
- Did the worker thread catch and discard the exception?
- Was the future awaited?
- Did a timeout expire before the worker finished?
- Was there a cancellation or interrupt?
- Was the exception logged while still returning success?
- Was there a race between test teardown and worker completion?

A test finishing before a background task completes can cause failures in subsequent tests or make errors vanish from the report.

## 16. Never Swallow Exceptions in Workers

Code like the following can hide failures:

~~~java
executor.submit(() -> {
    try {
        service.process();
    } catch (Exception e) {
        logger.warn("Processing failed", e);
    }
});
~~~

If the caller does not retain the `Future` or inspect the result, the test can PASS even though the worker failed.

A better approach is to keep the `Future` and await it:

~~~java
Future<?> task = executor.submit(service::process);

assertDoesNotThrow(() -> task.get(5, TimeUnit.SECONDS));
~~~

If the test expects the worker to fail, extract the cause and assert the expected type/message. Always shut down executors and await task termination with a bounded timeout during cleanup. Never ignore exceptions merely to keep the pipeline green.

## 17. Reading Timeout and Interruption Failures

Timeouts can occur at multiple layers:

- Test framework timeout.
- Future wait timeout.
- HTTP client timeout.
- Database query timeout.
- Queue/worker deadline.
- Overall pipeline timeout.

Determine which layer timed out and whether the underlying work actually stopped. For instance, `Future.get(timeout)` throwing `TimeoutException` only indicates the caller waited too long; the task may still be running. To stop it, invoke cancellation APIs and ensure workers support cooperative cancellation.

`InterruptedException` typically indicates a thread was interrupted while blocking. Do not swallow interrupts; restore the interrupt flag or propagate the exception per your abstraction. When repeated CI timeouts occur, investigate resource pressure, deadlocks, external dependencies, and polling strategies before simply increasing the timeout.

## 18. Reading Stack Traces When Errors Occur in Frameworks or Reflection

Stack traces often include numerous frames from:

- JUnit engine.
- Reflection.
- Proxies/AOP.
- Dependency injection.
- ORM.
- Serialization.
- HTTP clients.
- Bytecode instrumentation.
- Test runners or agents.

Framework frames usually describe how the call was dispatched, not necessarily where the defect lives. Locate the first application frame, then examine both callers and callees. If the stack trace contains only framework frames, check the cause chain, registered callbacks/handlers, and test context.

With proxies or AOP, the real method may be invoked via a generated class. Inspect frames immediately before and after the proxy to locate the application class that registered the interceptor or callback.

Do not strip all framework frames from evidence; they are often needed to understand transactions, retries, security filters, or async dispatch.

## 19. Ensuring Line Numbers Match the Exact Build

Line numbers in a stack trace are reliable only when source code and the executed artifact belong to the same revision.

Reasons line numbers may not match:

- CI ran an artifact from a different commit.
- Source maps or debug symbols do not match.
- Code was generated or instrumented.
- A JAR was rebuilt with different contents under the same version name.
- A test report came from a cached prior build.
- The local checkout changed after the run.

Record the commit SHA, build ID, artifact checksum, runtime version, and test report ID. When inspecting line numbers, check out the exact commit/build. Do not investigate against the latest source if the test ran an older artifact.

For minified or generated code, use source maps or debug metadata matching the exact build and confirm the mapping before drawing conclusions.

## 20. Comparing Failures Between Local and CI

If a test fails only on CI, compare execution conditions:

| Factor | Local | CI Checks Needed |
|---|---|---|
| Runtime | Local JDK/runtime | Version and vendor on the runner |
| Dependencies | Local cache | Lockfile, resolved graph, cache source |
| OS/architecture | Developer machine | Runner image and architecture |
| Locale/timezone | Machine settings | Environment variables and default timezone |
| Resources | Local CPU/memory | Quotas, parallelism, contention |
| Network | Local VPN/proxy | DNS, proxy, firewall, routes |
| Data | Local DB | Dataset, schema, seed, and isolation |
| Order | Run standalone | Suite order and parallel execution |
| Build | Current workspace | Actual commit and artifact |

Rerun using the exact command, profile, and seed whenever possible. Do not change timeout, parallelism, and dataset simultaneously, as you will not know which factor made the error vanish.

## 21. Analyzing Failures That Appear Only When Running the Full Suite

A test that passes alone but fails inside the suite usually points to state leakage or order dependence.

Check:

- Mutable static fields or singletons.
- Unreset caches.
- Modified system properties or default locale/timezone.
- Leftover database fixtures from earlier tests.
- Shared ports, file paths, queues, or topics.
- Unreset mocks/stubs.
- Unfinished background tasks.
- Parallel tests mutating the same resource.

Narrow down by running the related class/package, reversing order, or bisecting the test set to find the test leaking state. Preserve the seed/order if the framework shuffles tests. Fix fixture ownership and cleanup instead of locking execution order to mask the bug.

## 22. Analyzing Flaky Failures

A flaky test yields unstable outcomes under supposedly equivalent conditions. However, product bugs from race conditions can also surface intermittently.

Record:

- Failure frequency across runs.
- Commit/build/runner.
- Random seed and test order.
- Timestamp and timezone.
- Parallelism.
- Request/trace IDs.
- External dependency status.
- Attempt history and retries.
- Pre- and post-test state.

Rerun multiple times under control, changing one factor at a time. If the failure involves shared data contention or concurrency, treat it as a potential defect until evidence proves only the test harness is at fault.

Do not use retries to erase failure traces. Preserve every attempt's result and analyze the cause.

## 23. Using Logs and Traces to Verify Hypotheses

Stack traces show the call path within one process; logs and distributed traces show events across components.

When a request ID or trace ID is available, correlate:

- When the request entered the gateway.
- Authentication/authorization decisions.
- Service receipt of the request.
- Downstream calls and latencies.
- Database queries/transactions.
- Message publish/consume.
- Retry attempts.
- Response status.
- Cleanup or compensation.

Use timezone-aware timestamps and account for clock skew. Correlation IDs must propagate across services. Never put tokens or personal data into reports; use masked evidence.

A root cause hypothesis is strong only when stack trace, logs/traces, and data state agree.

## 24. Using a Debugger to Confirm Causes

A debugger helps when a report reveals the location but variable states remain unclear.

Workflow:

1. Check out the exact commit.
2. Use the matching build/profile and fixture.
3. Set a breakpoint at the first application frame.
4. Set breakpoints where data is created or mutated.
5. Inspect arguments, local variables, and object state.
6. Step through relevant calls.
7. Identify the first condition diverging from the contract.
8. Inspect where exceptions are caught/wrapped.
9. Rerun with minimal instrumentation to confirm.

For timing or concurrency bugs, breakpoints can alter scheduling and make the bug disappear. Use structured logging, tracing, or appropriate execution recorders when you need observation with minimal timing perturbation.

## 25. Improving Assertions So Reports Clarify What Went Wrong

Good assertions state:

- The subject or operation under test.
- Expected and actual values.
- Pseudonymized test/record IDs.
- Relevant business condition or step.
- No secrets or sensitive full-object dumps.

Example:

~~~java
assertEquals(
    AccountStatus.ACTIVE,
    account.getStatus(),
    "Account USER_01 should be ACTIVE after activation"
);
~~~

This message is clearer than an assertion without context. Still, avoid stuffing excessive data into messages. Do not log full entities containing emails, tokens, or personal data.

For collections, use assertions that emit diffs. For complex objects, use explicitly configured recursive comparisons. For floating-point numbers, specify tolerance and units.

## 26. Using `assertThrows` Purposefully

JUnit 5 provides `assertThrows` to verify expected exceptions:

~~~java
@Test
void rejectsInvalidEmail() {
    ValidationException exception = assertThrows(
        ValidationException.class,
        () -> service.register("not-an-email")
    );

    assertEquals("INVALID_EMAIL", exception.getCode());
}
~~~

Verify the exception type and a contract-stable error code. Avoid asserting the full message if messages can vary by locale or embed dynamic data.

To assert no exception occurs, keep the action clearly scoped in the test and assert post-action outcomes. Never catch generic `Exception` just to assert that an exception occurred; that can allow unrelated errors to pass the test.

## 27. Using `assertAll` and Multiple Related Assertions

`assertAll` evaluates multiple independent conditions and reports every failure within the group:

~~~java
assertAll(
    () -> assertEquals("USER_01", result.getUserRef()),
    () -> assertEquals(AccountStatus.ACTIVE, result.getStatus()),
    () -> assertNotNull(result.getActivatedAt())
);
~~~

Group only assertions sharing the same context that can be evaluated safely together. If the first assertion failing makes subsequent values invalid or causes secondary exceptions, use sequential assertions or split into separate tests.

Do not use `assertAll` to bundle an oversized test performing unrelated actions and side effects. A test should have a clear objective with easily localized failures.

## 28. Distinguishing Assertion Failures from Test Setup Exceptions

Example:

~~~java
@Test
void updatesProfile() {
    User user = userRepository.findById(USER_ID).orElseThrow();
    profileService.update(user, request);
    assertEquals("New title", user.getProfile().getTitle());
}
~~~

If `orElseThrow()` throws `NoSuchElementException`, the assertion never executed. This is a setup/data failure or lookup failure, not an assertion mismatch.

The report should show the test failed during data preparation. Check fixture loading, transaction visibility, tenant, ID, and test order. Do not edit the expected value when execution never reached the assertion.

A well-designed test harness clearly separates setup failures, action failures, assertion failures, and teardown failures.

## 29. Identifying the First Error and Cascading Failures

A single defect can trigger many downstream failures:

~~~text
Fixture seed failed
       |
       v
Record missing
       |
       v
Service returns empty
       |
       v
UI renders fallback
       |
       v
Assertion expected data but got empty
~~~

The final failure might be a UI assertion, while the initial cause was a failed fixture seed.

When multiple tests fail:

1. Sort by timestamp and dependencies.
2. Locate the first failure within the same run.
3. Inspect shared setup or environment errors.
4. Identify which tests depend on the broken resource.
5. Separate primary failures from cascading failures.
6. File separate defects only for independent causes or distinct behaviors.

Do not automatically assume the first failed test in report order is the root cause; reports may be sorted by suite or test name. Use timestamps, traces, and dependency graphs.

## 30. Reading Resource and Cleanup Exceptions

Tests can fail due to unreleased resources:

- Exhausted connection pools.
- Held file handles.
- Unshutdown executors.
- Uncleaned temporary files.
- Unreleased locks.
- Unrolled-back transactions.
- Unclosed containers or browser sessions.

If failures appear after many tests or only in long suite runs, investigate leaks. Inspect teardown and suppressed exceptions. Cleanup must be idempotent and bounded by timeouts; never let a cleanup exception hide the primary exception without recording both.

## 31. Synthesizing Root Cause into a Defect Report

A defect report should clearly separate observations from conclusions:

~~~yaml
defect:
  title: Account activation remains pending
  test_case_id: CASE-ACCOUNT-017
  run_id: RUN-2026-042
  build_id: build-4.8.2
  environment: staging

  observed:
    assertion: "expected ACTIVE but was PENDING"
    file: AccountServiceTest.java
    line: 84
    exception: AssertionFailedError

  trace:
    request_id: req-7a21
    operation: activate-account
    service_error: AUDIT_INSERT_FAILED
    cause: DuplicateKeyException

  reproduction:
    - Seed account fixture USER_01
    - Invoke activation operation
    - Read account status

  root_cause:
    statement: "Duplicate audit key prevents activation transaction from committing"
    confidence: medium

  expected:
    status: ACTIVE

  actual:
    status: PENDING

  evidence:
    - sanitized-junit-report
    - sanitized-stacktrace
    - trace-reference
    - database-state-reference
~~~

Illustrative example: you would need to verify where the duplicate key originates and transaction semantics before raising confidence to high. Never include secrets or personal data in reports. Use controlled evidence IDs and references.

## 32. Evaluating Conclusion Confidence

Confidence levels can be categorized as:

- **Low:** only a symptom or a single assertion failure is available.
- **Medium:** stack trace/cause and some logs support the hypothesis.
- **High:** reproducible, with consistent evidence across code, logs/traces, data, and system state.
- **Confirmed:** triggering conditions identified, proven via reproduction or regression test, and the fix eliminates the failure per defined criteria.

This is an illustrative internal taxonomy; teams should use their defect process taxonomy if one exists. Confidence is not severity. A critical defect can still have an unconfirmed root cause.

## 33. Checklist for Reading Assertions, Exceptions, and Stack Traces

~~~markdown
# Failure analysis checklist

## Assertion
- [ ] Identify test case and assertion type
- [ ] Read expected and actual
- [ ] Verify expected against requirement/contract
- [ ] Trace actual value origin and pre-assertion state
- [ ] Check equality, precision, ordering, and nullability

## Exception and stacktrace
- [ ] Record exception type and message
- [ ] Locate first frame in application/test code
- [ ] Read caller chain and line numbers against exact build
- [ ] Read entire Caused by chain
- [ ] Check Suppressed exceptions
- [ ] Identify setup, test body, async worker, or teardown
- [ ] Check wrapper exceptions and swallowed errors

## Correlation and reproduction
- [ ] Correlate logs/traces via request ID or trace ID
- [ ] Record commit, build, runtime, and environment
- [ ] Record fixture, seed, test order, and parallelism
- [ ] Reproduce under equivalent conditions
- [ ] Distinguish primary failure from cascading failures
- [ ] Check flakiness/retries/timeouts if present

## Defect and evidence
- [ ] Separate symptom, failure location, and root cause
- [ ] Record confidence and contributing factors
- [ ] Evidence is masked/redacted
- [ ] Clear reproduction steps and expected/actual
- [ ] Regression test or fix verification plan exists
~~~

Adapt the checklist to your framework, test type, and defect workflow.

## 34. Sustaining Failure Analysis in CI/CD

Pipelines should collect sufficient evidence upon test failure:

- JUnit/XML reports with test IDs and assertion details.
- Full stack traces, including cause chains and suppressed exceptions.
- Application logs with correlation IDs.
- Distributed traces or request references.
- Build/commit/runtime/runner metadata.
- Test data version, seed, and environment manifest.
- Attempt history when retries occur.
- Sanitized screenshots, HARs, or videos when applicable.
- Defect links and owners.

Dashboards should distinguish assertion failures, unexpected exceptions, setup failures, timeouts, infrastructure failures, skipped tests, and flaky retries. Do not collapse all statuses into "test failed," since each requires different action.

Failures can be auto-grouped by exception type, top application frame, normalized message, and test case ID. However, auto-grouping is only a suggestion: two failures with the same exception type may have different root causes, and one root cause may throw different exceptions. Reviewers must confirm before merging defects.

## 35. Concluding Principles

Reading an assertion failure starts with expected and actual, but both must be verified for correctness of generation. Reading an exception requires distinguishing error types, messages, wrappers, and cause chains. Reading a stack trace requires locating application frames, caller chains, suppressed exceptions, and matching the exact source/build. Never assume the assertion line, top frame, or deepest cause is automatically the root cause.

A root cause is confirmed when the hypothesis aligns with execution path, data state, logs/traces, and run conditions—and even better, when it is reproducible and verified by a regression test. When evidence is insufficient, document the symptom, hypothesis, confidence, and missing information instead of asserting certainty.

Keep the analytical chain flowing from **test intent → expected/actual → assertion location → exception/cause chain → application call path → runtime state/log/trace → reproduction → root cause → regression evidence**. This approach helps teams address causes rather than symptoms and keeps test outcomes explainable, repeatable, and traceable.
