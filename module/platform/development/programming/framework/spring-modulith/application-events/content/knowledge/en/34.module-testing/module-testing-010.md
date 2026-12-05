# Reading module test results

Module testing in Spring Modulith produces several kinds of evidence: verifying module structure and boundaries, bootstrapping an application context scoped to a single module, and then verifying the behavior of listeners, application events, and business components. When a test fails, the summary line only tells you something went wrong; fixing it properly requires identifying which layer the test checks, at which stage the error occurred, and where the root cause lies.

Reading module test results moves from overview to detail: identifying the test scope, separating architecture errors from execution errors, finding the first meaningful exception, mapping back to the involved modules and dependencies, and then re-verifying with fresh results. Never edit code based solely on a test name or the last line of a stack trace.

## 1. Two types of results to distinguish

Spring Modulith provides two common verification paths:

- **Module structure verification:** uses the application modules model to detect boundary-violating dependencies, dependency cycles, and disallowed references.
- **Module testing:** bootstraps a Spring application context scoped to the selected module and runs business, integration, or event listener tests.

Structure verification is normally invoked via **ApplicationModules.verify()**. Module testing normally uses the **@ApplicationModuleTest** annotation to restrict the context scope.

These two results complement each other. A module can pass structural verification while business tests still fail due to logic or configuration. Conversely, business tests can pass while another module is directly depending on an internal package forbidden by architecture rules.

| Result | Question answered | What it does not prove |
|---|---|---|
| Module structure verification | Do modules obey declared dependencies and boundaries? | Does not prove business logic runs properly |
| Module integration test | Does the module boot and perform the tested behavior? | Does not prove the entire module architecture is valid |
| Event/listener test | Is the event published and processed by listeners as expected? | Does not prove every production event delivery path works |
| Full application test | Do components initialized together work within test scope? | Does not replace verifying each module boundary individually |

## 2. Read the overview results first

When opening results from an IDE, Maven, or Gradle, start with these details:

1. Which test task or test suite just ran.
2. Total number of tests discovered.
3. Counts of tests succeeded, failed, errored during startup, and skipped.
4. The first test class that failed.
5. Whether a configuration or context-startup error appeared before any assertions.
6. Whether HTML/XML reports were generated with full stack traces.

Status names vary by tool. JUnit Platform typically distinguishes successful, failed, and aborted tests; Gradle or Maven have their own summaries. Read the statuses in the actual tool's report rather than assuming every skipped entry is a failure.

Example summary table:

| Metric | Sample count | How to read |
|---|---:|---|
| Tests discovered | 42 | 42 tests were discovered |
| Successful | 39 | Tests completed and assertions passed |
| Failed | 2 | Tests ran but assertions or expected conditions failed |
| Aborted/skipped | 1 | Tests did not finish due to runtime conditions or were skipped |
| Context failures | 1 | May cascade and prevent multiple tests from running |

Do not look solely at the pass rate. A single context startup failure in a shared module can cause many downstream tests to fail in a cascade. Prioritize finding the earliest failure chronologically and its root cause before judging whether remaining failures are independent.

## 3. Reading structural verification results from ApplicationModules.verify()

A structural test typically looks like:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

**Application** here is the project's Spring Boot application class. **ApplicationModules.of(...)** analyzes module structure based on packages and metadata detected by Spring Modulith. Calling **verify()** fails if violations against the active modularity rules are found.

When this test fails, read the violation description before the stack trace. Look for:

- The source module creating the dependency.
- The target module being depended upon.
- The referenced package or type.
- Which boundary rule was violated.
- Whether there is a dependency cycle or reference into an internal package.

Example violation output:

~~~text
Module 'orders' depends on non-exposed type
'com.example.inventory.internal.StockRepository'
~~~

This sample message indicates the Orders module references an internal type of Inventory. Check whether Inventory has an appropriate public API or named interface, and whether Orders should depend on an exposed abstraction instead.

Never fix the failure by opening entire internal packages solely to make the test pass. Review type ownership, the API exposed by the module, and the intended dependency direction. If the type truly represents a contract between two modules, expose it via a permitted package/interface per project structure.

## 4. Identifying categories of architectural violations

Structural errors usually fall into a few categories:

| Violation group | Sign in results | Where to check |
|---|---|---|
| Dependency on internal package | Module A references a type in an unexposed package of Module B | Named interfaces, public APIs, and type placement |
| Module cycle | A depends on B and B depends back on A, directly or indirectly | Dependency graph and module responsibilities |
| Undeclared dependency | References a module outside the allowed dependencies list | Module metadata and call direction |
| Accessing a type outside modules | Type placed in wrong package or component scan misidentifies it | Root package and source layout |
| Custom rule violation | Violation originates from project-specific rules or architecture constraints | Rule configuration and exact message |

A valid dependency does not rest solely on whether a class has the public modifier. Public in Java means language-level accessibility; Spring Modulith also enforces module boundaries and exposed interfaces.

When multiple violations appear, group them by source module or target module. Many error lines often trace back to one misplaced type or one unexposed API. Fixing the shared root cause typically resolves more violations than patching lines one by one.

## 5. Reading @ApplicationModuleTest results

**@ApplicationModuleTest** creates an application context scoped to the module under test. Example:

~~~java
package com.example.orders;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleTests {

    // Tests for the Orders module.
}
~~~

The test class's package position lets Spring Modulith identify the module to test. If the test class sits in the wrong package, the framework may fail to resolve the right module or bootstrap the expected scope.

When reading results, identify:

- Which module was selected as the module under test.
- Which bootstrap mode was configured.
- Which dependent modules were brought into the context.
- Which beans were created successfully.
- Which beans were missing, overridden, or conflicting.
- Whether the test failed during context startup or after the test method ran.

Common bootstrap modes include:

- **STANDALONE:** starts only the module under test along with required foundational components.
- **DIRECT_DEPENDENCIES:** brings directly dependent modules into the context.
- **ALL_DEPENDENCIES:** brings transitive dependencies into the context as well.

Read the actual mode value in the annotation or test configuration. Do not rely on assumptions about default modes because defaults can differ across versions and project setups.

## 6. Distinguishing context startup failures from assertion failures

These two failure types require different investigation paths.

**Context startup failure** occurs before any test method actually runs. Common symptoms:

- ApplicationContext fails to initialize.
- Unsatisfied dependency or NoSuchBeanDefinitionException.
- BeanCreationException.
- ConfigurationProperties fails to bind.
- Many subsequent tests report context failures or are skipped.

In this case, dig beneath wrapper exceptions for the root exception. For instance, BeanCreationException may only be an outer wrapper; the real cause could be a missing bean, bad configuration, or a dependency connection error.

**Assertion failure** occurs after the test method runs, when outcomes do not match expectations. Examples include projection state not updating, an event not reaching a listener, or a return value differing from expected.

Do not alter assertions to make a test pass without confirming the business contract. First check input data, transactions, asynchronous processing timing, and actual persisted state.

## 7. Tracing stack traces to the root cause

When a test fails, read the stack trace in order:

1. Read the test class and test method name.
2. Read the exception type and message at the top of the failure.
3. Find the deepest meaningful **Caused by** entry.
4. Locate the first stack frame belonging to your project's source code.
5. Open that exact line of code and inspect the data, configuration, or dependencies involved.
6. Compare against the assertion or condition the test aims to prove.

The final Caused by is not always the most informative cause. A timeout exception may be a symptom of an unresponsive service; a mapping exception may be the primary reason a listener failed. Combine the message, project-code frames, and timing of occurrence.

Example:

~~~text
OrderModuleTests
  -> BeanCreationException
     -> UnsatisfiedDependencyException
        -> NoSuchBeanDefinitionException:
           No qualifying bean of type 'InventoryGateway'
~~~

This result suggests the Orders module context lacks an InventoryGateway bean. Check whether the dependent module is included in the bootstrap mode, whether the adapter sits in a scanned package, and whether the test needs an appropriate test configuration or boundary mock.

## 8. Reading errors related to module dependencies and bootstrap modes

A module test may fail because the context scope excludes a module the test needs. For instance, an Orders test calls InventoryGateway while the bootstrap mode loads only the Orders module.

Before adding dependencies to the test, verify whether the relationship is architecturally valid:

- If Orders is permitted to depend on Inventory via a named interface, choose the right bootstrap mode or configure the boundary bean.
- If Orders is accessing Inventory's internal implementation, fix the dependency design.
- If the test only needs to isolate a collaborator, use a test double at the exposed boundary.
- If the test needs to check real collaboration between two modules, the bootstrap mode must include valid dependencies.

Never use ALL_DEPENDENCIES to mask an invalid dependency. A wider context may make the test pass without fixing the modularity violation.

## 9. Reading application event test results

In a Spring Modulith module, many module test failures involve event publication and listeners. When an event test fails, distinguish the stages:

| Stage | Symptom | Investigation question |
|---|---|---|
| Publish | Event not observed | Was the publisher called in the business flow? |
| Transaction | Listener does not run after rollback | Did the test actually commit the transaction? |
| Publication | Publication remains incomplete | Did the listener throw an exception or stall? |
| Async listener | Assertion runs too early | Did the test await a completion condition? |
| Listener logic | Event arrives but data is wrong | Are the mapping or projection update rules right? |
| Externalization | Message does not reach broker | Did the adapter, serializer, and broker ack succeed? |

If the listener is asynchronous, the test must await a meaningful condition with a finite timeout. Asserting right after publishing can execute ahead of the listener and cause a false failure.

For publication lifecycle tests, inspect the Event Publication Registry state after listener success and failure. The registry tracks publications to listeners; it does not replace an event store or prove an external consumer finished its business work.

## 10. Distinguishing failed, aborted, and skipped

A test that never reaches an assertion is not necessarily an assertion failure:

- **Failed:** the test ran, but an assertion failed or an unhandled exception occurred.
- **Aborted:** the test was intentionally cancelled or a runtime condition prevented continuation.
- **Skipped/disabled:** the test did not run due to annotations, assumptions, filters, or configuration.
- **Context failure:** the test could not initialize its context; some tools report this as a test error/failure.

When seeing skipped or aborted tests, read the reason in the report. It may be a valid test condition, such as an environment without an integration profile enabled. However, if critical tests are skipped in CI, verify the pipeline runs the right profiles and tags.

Never count skipped tests as passed. When reporting quality, state clearly how many tests actually ran and how many did not run.

## 11. Reading HTML/XML reports and CI results

Console output is often truncated. HTML or XML reports contain richer details:

- Test class, method, and execution duration.
- Exception messages and stack traces.
- System output or test output when captured by the tool.
- Skipped/aborted tests and their reasons.
- Which test suite or module contains the failure.
- Test start and end timestamps.

When CI fails while local runs pass, compare:

- Java version and Spring profiles.
- Environment variables and application properties.
- Database/broker/service test dependencies.
- Time zone, locale, and clock.
- Parallel test execution.
- Test ordering or shared data.
- Resource limits and timeouts.

A flaky test may pass alone yet fail in parallel due to shared database rows, topics, or static state. Cross-reference reports with logs and runtime environments rather than simply re-running tests until green.

## 12. Distinguishing test bugs from environment issues

A module test can fail due to environment issues rather than module logic:

| Symptom | Likely cause | How to verify |
|---|---|---|
| Connection refused | Database or broker not ready | Check test containers and endpoints |
| Intermittent timeouts | CI resource contention or slow async work | Inspect durations, retries, and timestamped logs |
| Port already in use | Parallel tests or lingering old process | Identify processes and test ports |
| Missing environment variable | Test profile or secret not supplied | Inspect the active test configuration |
| Test passes alone, fails in suite | Shared data or race condition | Inspect execution order and isolation |
| Local/CI discrepancy | Java, time zone, locale, or dependency version | Compare runtimes and resolved configuration |

Never raise timeouts excessively just to hide a stalled dependency. First find which step is slow and whether the test is waiting on an impossible condition.

## 13. Reading execution durations and performance signals

Test duration can signal issues even when every test passes:

- A module test's runtime spikes suddenly after adding a dependency.
- Many tests each start a brand-new application context.
- Async tests frequently approach their timeout limits.
- Database tests slow down as data or indexes grow.
- A module test pulls in too many unrelated modules.

Compare durations by test class and suite across multiple runs. A single slow test may reflect setup cost; many tests slowing down together may reflect context bootstrapping or shared infrastructure.

You can cut cost by choosing narrower bootstrap modes, reusing contexts safely, keeping fixtures small, and isolating external dependencies. However, do not shrink a test to the point where it skips the boundary it is meant to verify.

## 14. Workflow for handling a module test failure

A practical workflow can follow this order:

1. **Identify scope:** structural test, module integration, or full application.
2. **Find the first failure:** prioritize the root exception and earliest failing test.
3. **Classify:** architectural violation, context startup, assertion, async timing, dependency, or environment.
4. **Isolate the module:** identify the source module, target module, and involved boundary.
5. **Inspect evidence:** stack traces, reports, logs, event IDs, and publication state if available.
6. **Fix the cause:** adjust dependencies, configuration, transactions, test fixtures, or logic.
7. **Re-run the narrow test:** verify the specific failure is resolved.
8. **Run related scope:** verify dependent modules and overall application structure.
9. **Record the outcome:** which tests ran, which environment, any remaining failures, and why.

Do not change multiple layers at once without knowing the cause. Each change should test one clear hypothesis verified by the next test run.

## 15. Checklist for reading module test results

When reviewing a report, confirm:

- You know whether the test verifies module structure or module behavior.
- You identified the module under test and its bootstrap mode.
- You distinguished failed, aborted, skipped, and context startup failures.
- You read the root exception and the first frame in project code.
- You checked module dependencies, named interfaces, and package boundaries on violations.
- You verified transaction commit/rollback if the test involves application events.
- You awaited asynchronous listeners using an explicit condition and timeout.
- You checked publication state if the test involves the Event Publication Registry.
- You separated logic bugs from database, broker, or CI environment failures.
- You re-ran the narrow test and then verified related module scope.
- You explicitly noted tests that did not run or were skipped in the report.

Reading module test results properly pinpoints whether an issue belongs to architecture, context bootstrapping, business logic, or infrastructure. By combining `ApplicationModules.verify()` output, `@ApplicationModuleTest` reports, stack traces, logs, and event publication state, teams can fix root causes accurately and keep Spring Modulith module boundaries under control.
