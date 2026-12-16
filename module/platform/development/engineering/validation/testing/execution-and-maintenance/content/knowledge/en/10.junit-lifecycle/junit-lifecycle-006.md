# @Tag, @Disabled, and Controlled Execution Conditions

A testing project typically has multiple test groups with different goals and execution requirements. Smoke tests need fast feedback after every build; integration tests require suitable services and data; performance tests may only run on dedicated runners; some tests only make sense on a specific operating system or Java version. If every test runs on every build, pipelines can become slow, fail due to missing environments, or produce hard-to-interpret results.

JUnit Jupiter provides mechanisms to categorize and control execution. **@Tag** attaches labels to tests or test classes so build tools can select which groups to run. **@Disabled** temporarily disables a test or class with an explicit reason. Conditional annotations such as **@EnabledOnOs**, **@EnabledOnJre**, and **@EnabledIfEnvironmentVariable** allow tests to run only when environment conditions are satisfied.

These mechanisms answer different questions. Tags describe which group a test belongs to and support scope selection. Disabled indicates a test is intentionally turned off. Execution conditions decide whether a test is valid for the current environment. Using each for its intended purpose helps teams control runtime, reduce noisy failures, and preserve traceability for tests that did not execute.

## Learning Outcomes

After this lesson, learners can:

- Tag test methods and test classes using JUnit Jupiter.
- Use tag expressions to include or exclude test groups based on pipeline goals.
- Configure tag filtering in Maven Surefire/Failsafe or Gradle.
- Use @Disabled with clear reasons to manage tests temporarily excluded from execution.
- Apply conditions by operating system, Java version, system property, and environment variable.
- Distinguish tests disabled prior to execution from tests aborted during execution.
- Track and govern skipped tests so test coverage is not silently lost.

## 1. Distinguishing Test Selection and Execution Conditions

Before using annotations, distinguish two phases:

1. **Scope selection:** the build tool or JUnit Platform selects tests matching the run's tag expression and configuration.
2. **Condition evaluation:** JUnit Jupiter evaluates execution conditions on the test or container. If a condition is not met, the test may be disabled and its body does not run.

For example, a smoke pipeline may select tests tagged smoke. Within that selected set, a test requiring PostgreSQL might only be enabled when environment variable RUN_DB_TESTS equals true. If the condition is unmet, the test is disabled even though the smoke tag was selected.

| Mechanism | Question answered | Outcome |
|---|---|---|
| @Tag and tag expressions | Which group does the test belong to? Which groups does this run select? | Test is included in or excluded from selected scope |
| @Disabled | Is this test intentionally turned off? | Test or class is disabled |
| Conditional annotations | Does the current environment satisfy run conditions? | Test is enabled or disabled per condition |
| Assumptions | Does a precondition checked at runtime still hold? | Test may be aborted at runtime |

Tags do not automatically cause tests to run or be skipped. The JUnit Platform or build tool must be configured to filter by that tag. Likewise, environment conditions do not replace scope selection; they supplement decisions at the test or container level.

## 2. Labeling with @Tag

@Tag is a JUnit Jupiter annotation used to attach a label to a test method or test class. Tags typically represent purpose, test type, functional domain, or operational characteristics.

Example:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class CheckoutTests {

    @Test
    @Tag("smoke")
    void customerCanOpenCheckout() {
        // Verify the basic checkout page.
    }

    @Test
    @Tag("regression")
    @Tag("payment")
    void paymentDeclineKeepsOrderPending() {
        // Verify the declined-payment behavior.
    }
}
~~~

The first test has the smoke tag. The second has both regression and payment. A single test can carry multiple tags because it may belong to multiple classification dimensions.

### 2.1. Class-Level and Method-Level Tags

Tagging at the class level categorizes all test methods in the class. Tagging at the method level describes an individual test or adds finer-grained classification.

~~~java
@Tag("integration")
class CustomerRepositoryTests {

    @Test
    @Tag("database")
    void savesCustomer() {
        // ...
    }

    @Test
    @Tag("regression")
    void preservesCustomerStatusAfterUpdate() {
        // ...
    }
}
~~~

In this example, the class is tagged integration; methods can also carry their own tags. When using tags on both classes and methods, remember that class-level tags apply to the tests within that class, while method-level tags enable filtering on specific traits. Avoid overly broad class tags if tests inside the class have differing operational requirements.

### 2.2. Tag Naming Conventions

Tags should be short, stable, and consistent across the project. A convention might include:

| Category | Tag examples | Purpose |
|---|---|---|
| Speed/scope | smoke, fast, slow | Select fast-feedback or long-running groups |
| Test type | unit, integration, e2e, contract | Indicate testing level or approach |
| Functional domain | checkout, identity, catalog | Select tests by product area |
| Quality attribute | performance, security, accessibility | Select specialized test groups |
| Dependencies | database, external-service, browser | Identify required infrastructure or services |
| Lifecycle | quarantine, manual-review | Track tests needing special handling |

Avoid creating synonymous tags such as quick, fast-run, and rapid without distinct definitions. Also avoid personal names or sprint names as long-term tags because they become obsolete quickly.

Tag names must not contain whitespace, control characters, or characters reserved for tag expressions such as commas, parentheses, &, |, and !. Use lowercase letters and hyphens when multiple words are needed, such as external-service.

### 2.3. Multi-Dimensional Tagging

A test can be categorized along multiple dimensions:

~~~java
@Test
@Tag("regression")
@Tag("checkout")
@Tag("database")
void checkoutPersistsOrderAndItems() {
    // ...
}
~~~

Using multiple tags gives pipelines flexible test selection. However, every tag must have a clear purpose. If tags mix test type, environment, and temporary status without convention, teams will struggle to know which tests an expression selects.

### 2.4. Creating Composed Annotations

JUnit Jupiter supports creating custom annotations meta-annotated with @Tag. This helps teams reuse meaningful classifications.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.junit.jupiter.api.Tag;

@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Tag("integration")
@Tag("database")
public @interface DatabaseIntegrationTest {
}
~~~

Which can then be used as:

~~~java
@DatabaseIntegrationTest
class OrderRepositoryTests {

    @Test
    void storesOrder() {
        // ...
    }
}
~~~

Composed annotations make test class names express intent more clearly and reduce tag repetition. Create them when a tag combination is used frequently with a stable definition; do not create a dedicated annotation for every one-off combination.

## 3. Filtering Tests with Tag Expressions

JUnit Platform supports logical expressions to select tests by tag. Common operators:

| Operator | Meaning | Example |
|---|---|---|
| ! | Negation | !slow |
| & | AND | integration & database |
| \| | OR | smoke \| contract |
| ( ) | Grouping | (smoke \| regression) & !external |

Precedence is negation first, then AND, then OR. Use parentheses when an expression combines multiple operators so readers clearly understand the intent.

Examples:

- smoke: selects tests tagged smoke.
- integration & database: selects tests having both integration and database.
- smoke | contract: selects tests having smoke or contract.
- regression & !slow: selects regression tests while excluding slow tests.
- (checkout | payment) & integration: selects integration tests belonging to checkout or payment.
- !manual & !quarantine: excludes tests tagged manual or quarantine.

Expressions are evaluated against each test's tag set. For a test having both regression and payment, regression & payment matches; smoke will not match if the test lacks the smoke tag.

### 3.1. Including and Excluding Tags

A pipeline can both include desired tags and exclude unsuitable groups. For example, a quick regression run may include regression and exclude slow, manual, or quarantine. Check how the build tool combines include and exclude lists; do not assume Maven and Gradle syntax behave identically.

### 3.2. Designing Maintainable Expressions

Expressions should reflect the job's goal:

~~~text
smoke & !quarantine
(integration | contract) & !slow
performance & !manual
checkout & regression & !external
~~~

Avoid overly long expressions packed with per-test exceptions. If an expression becomes hard to read, revisit the tag conventions or split the pipeline into jobs with clear objectives.

## 4. Configuring Tag Filtering in Maven

With Maven Surefire, tags to run can be configured via the groups property and tags to exclude via excludedGroups. Example plugin configuration:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.2.5</version>
    <configuration>
        <groups>smoke</groups>
        <excludedGroups>quarantine,manual</excludedGroups>
    </configuration>
</plugin>
~~~

This is a Maven Surefire configuration example; projects should use a plugin version compatible with JUnit Platform and existing build conventions. Maven Failsafe is typically used for integration tests in the integration-test/verify phases and supports similar filtering configuration, so be sure to configure the actual plugin used by the project.

Dedicated profiles can be defined for smoke, regression, or integration so operators explicitly pick the target. When configuring in profiles, verify which profiles activate by default and which require explicit invocation.

An important operational rule: pipelines must record the job's effective configuration. When a build runs only the smoke tag, reports must indicate that non-smoke tests were outside that job's scope, avoiding the misconception that the entire suite passed.

## 5. Configuring Tag Filtering in Gradle

With Gradle, configure JUnit Platform via useJUnitPlatform and includeTags/excludeTags:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform {
        includeTags 'smoke'
        excludeTags 'quarantine', 'manual'
    }
}
~~~

If multiple test tasks with different scopes are needed, define separate tasks or per-task configurations. For instance, one task runs smoke and another runs regression. Ensure tasks do not accidentally inherit or overwrite filters in ways that corrupt scope.

Conceptual example for two task groups:

~~~groovy
tasks.register('smokeTest', Test) {
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'smoke'
    }
}

tasks.register('regressionTest', Test) {
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'regression'
        excludeTags 'quarantine'
    }
}
~~~

This example illustrates a Gradle project using the standard test source set. Projects with custom source sets or test tasks must adjust classpaths, test classes, and dependencies accordingly. Verify the selected test list whenever changing filters.

## 6. @Disabled: Intentionally Disabling Tests

JUnit Jupiter's @Disabled is used to disable a test method or an entire test class. The annotation accepts a reason explaining why the test is not run.

~~~java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

class PaymentTests {

    @Test
    @Disabled("Waiting for provider sandbox restoration")
    void processesRefund() {
        // ...
    }
}
~~~

The test remains in source code, and test reports may record it as disabled/skipped depending on the integration. The test body does not execute.

### 6.1. Disabling an Entire Class

Applying @Disabled at the class level disables all tests in the class:

~~~java
@Disabled("Module is migrating to the new API")
class LegacyGatewayTests {

    @Test
    void createsPayment() {
        // ...
    }

    @Test
    void cancelsPayment() {
        // ...
    }
}
~~~

Use class-level disabling only when the entire test group genuinely cannot or should not run. If only one method is affected, put the annotation on that method so the remaining tests stay active.

### 6.2. Reasons Must Be Specific and Trackable

Reasons like "broken" or "skip for now" do not help teams understand the condition for re-enabling. A good reason should state:

- The known blocker or cause.
- The dependency or work required to resolve it.
- The responsible person/team or issue link if available.
- The condition for removing @Disabled.

Example: Waiting for payment sandbox API contract update; remove disable after refund v2 endpoint is deployed and tests are verified on staging.

@Disabled must not become a long-term way to hide flaky tests. If a test needs isolation, use a dedicated tag convention with an owner, issue, and review deadline. Disabled tests contribute zero evidence that functionality works.

## 7. Environment-Based Execution Conditions

Not every test fits every machine or every job. JUnit Jupiter provides conditional annotations so tests are enabled or disabled based on environment attributes.

### 7.1. Operating System Conditions

@EnabledOnOs and @DisabledOnOs allow restricting tests by operating system.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledOnOs;
import org.junit.jupiter.api.condition.DisabledOnOs;
import org.junit.jupiter.api.condition.OS;

class PlatformSpecificTests {

    @Test
    @EnabledOnOs(OS.LINUX)
    void verifiesLinuxFilePermissions() {
        // ...
    }

    @Test
    @DisabledOnOs(OS.WINDOWS)
    void usesUnixDomainSocket() {
        // ...
    }
}
~~~

Use OS conditions only when behavior genuinely depends on the operating system. If the product must support multiple operating systems, disabling a test on one OS can create a testing gap; ensure another job runs on that platform or document the risk.

### 7.2. Java Version Conditions

@EnabledOnJre, @DisabledOnJre, @EnabledForJreRange, and @DisabledForJreRange control execution by Java version.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledOnJre;
import org.junit.jupiter.api.condition.EnabledForJreRange;
import org.junit.jupiter.api.condition.JRE;

class RuntimeCompatibilityTests {

    @Test
    @EnabledOnJre(JRE.JAVA_21)
    void verifiesJava21SpecificBehavior() {
        // ...
    }

    @Test
    @EnabledForJreRange(min = JRE.JAVA_17, max = JRE.JAVA_21)
    void verifiesSupportedRuntimeRange() {
        // ...
    }
}
~~~

JRE ranges should reflect the runtime matrix supported by the product. Do not run tests solely on a developer's current version if the product commits to supporting multiple versions.

### 7.3. System Property Conditions

System properties are typically passed to the JVM via the -D option. JUnit can enable or disable tests based on a property's name and matching regex.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

class CiOnlyTests {

    @Test
    @EnabledIfSystemProperty(named = "run.database.tests", matches = "true")
    void verifiesDatabaseMigration() {
        // ...
    }
}
~~~

When the JVM runs with the matching property, the test is allowed to execute. If the property is absent or does not match, the test is disabled. Example run command:

~~~bash
mvn test -Drun.database.tests=true
~~~

System properties work well for JVM configuration or build task parameters. Document default values and which jobs are responsible for enabling the tests.

### 7.4. Environment Variable Conditions

@EnabledIfEnvironmentVariable and @DisabledIfEnvironmentVariable inspect process environment variables:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

class ExternalServiceTests {

    @Test
    @EnabledIfEnvironmentVariable(
        named = "RUN_PARTNER_SANDBOX_TESTS",
        matches = "true"
    )
    void verifiesPartnerCallback() {
        // ...
    }
}
~~~

Shell execution example:

~~~bash
RUN_PARTNER_SANDBOX_TESTS=true mvn test
~~~

On Windows or in CI, variable syntax depends on the shell and platform. Configure variables in job definitions rather than asking individuals to set them manually. Never pass secrets through toggle variables used to enable tests; conditional variables should express readiness or flags, while credentials must be managed separately.

### 7.5. Combined Environment Conditions

A test may require multiple conditions: specific OS, specific JRE, and an enabled service. Multiple conditional annotations can be placed on the same test or class. If any condition disables the test, it will not execute.

~~~java
@Test
@EnabledOnOs(OS.LINUX)
@EnabledOnJre(JRE.JAVA_21)
@EnabledIfEnvironmentVariable(
    named = "RUN_NATIVE_DB_TESTS",
    matches = "true"
)
void verifiesNativeDatabaseIntegration() {
    // ...
}
~~~

Keep combined conditions restrained. If a test runs only when multiple environment variables and flags are all satisfied, document which job satisfies those conditions. If no job enables the test, it remains disabled permanently and leaves a coverage gap.

## 8. How @Disabled, Conditions, and Assumptions Differ

The three mechanisms serve different purposes:

| Mechanism | When decided | When to use |
|---|---|---|
| @Disabled | Before the test body runs | Test is intentionally turned off until a change or new decision occurs |
| Conditional annotations | When JUnit evaluates test/container conditions | Test is valid only on a specific OS, JRE, system property, or environment |
| Assumptions | During test execution | A runtime precondition discovered after the test begins is not satisfied |

Assumptions example:

~~~java
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class OptionalServiceTests {

    @Test
    void checksOptionalService() {
        boolean serviceAvailable = checkServiceAvailability();
        assumeTrue(serviceAvailable, "Optional service is unavailable");

        // Continue only when the runtime assumption is true.
        verifyServiceBehavior();
    }
}
~~~

If an assumption fails, JUnit aborts the test at runtime. This differs from @Disabled because the test has already started executing and may have run part of its setup before the assumption was evaluated.

Do not use assumptions to hide product bugs. If a service is a mandatory dependency of the test and is unavailable due to an environment error, reports must accurately surface that cause. If the test specifically verifies how the system handles an unavailable service, do not abort merely because the service is unavailable; that may be a valid input for the scenario.

## 9. Combining Tags and Conditions in CI/CD

A well-structured pipeline uses tags to choose scope and conditions to ensure tests run only in suitable environments.

Example organization:

| Job | Selected tags | Environment conditions | Goal |
|---|---|---|---|
| Pull request | smoke, fast | Basic test environment | Fast feedback on core flows |
| Integration | integration, contract | Database and service sandbox ready | Verify boundaries between components |
| Regression | regression | Stable integration data and environment | Detect regressions affecting existing behavior |
| Linux runtime | platform-linux | Linux and JRE within support matrix | Verify platform compatibility |
| Performance | performance | Dedicated runner and dataset | Evaluate performance against thresholds |

Tag names in the table are illustrative project conventions. JUnit does not create jobs automatically; build pipelines must configure them.

Reference operational sequence:

1. Build tool selects tests by tag expression.
2. JUnit Jupiter discovers tests and containers.
3. Execution conditions are evaluated.
4. Eligible tests execute.
5. Disabled or aborted tests are recorded in reports with their respective statuses.
6. Pipeline aggregates counts, evidence, and unverified scope.

Do not interpret a "green job" as all tests passing if the job selected only a tag subset or many tests were disabled. Reports must state applied filters and non-executed test counts.

## 10. Tracking Disabled, Skipped, and Filtered-Out Tests

Tests that do not run can arise for multiple reasons:

- Excluded by tag filter.
- Annotated with @Disabled.
- Disabled by an environment condition.
- Aborted by an assumption during execution.
- Not discovered or outside the built source set.

Do not lump these into one generic conclusion. Tag filtering means a test is outside the job's selected scope. @Disabled or unmet conditions mean a test was discovered but did not execute. An assumption abort means the test started but stopped on a runtime precondition.

When aggregating results, track:

- Job tag expression and profile.
- Discovered test count and selected test count.
- Passed, failed, disabled/skipped, and aborted counts.
- Disable or abort reasons where provided by the framework.
- List of long-disabled tests and their owners.
- Tags or conditions not activated by any job.

Exact status labels in reports depend on the JUnit Platform, build tool, and reporter. Inspect your project's actual XML/HTML reports rather than assuming every tool uses the same labels. Regardless of display labels, teams must distinguish unselected, disabled, and aborted tests.

## 11. Governing Disabled Tests

A disabled test represents an evidence gap for the behavior it was meant to check. Left unaddressed too long, teams forget tests are off and silently lose regression coverage.

Manage each disabled test with:

- Specific reason and evidence of the blocker.
- Owner responsible for restoring it.
- Related issue or work item if applicable.
- Condition required to re-enable it.
- Re-evaluation date.
- Risk level while the test remains unexecuted.

Once the root cause is resolved, remove @Disabled or update conditions and run the test in the proper environment. Do not remove the annotation without running verification. If a test is no longer valuable because the feature was removed, delete or replace the test according to source control and requirement processes.

For quarantine tags, maintain a dedicated job to monitor or rerun them periodically. Quarantine is not a permanent state, nor should quarantined tests count as passing.

## 12. Comprehensive Example: Categorizing and Controlling Payment Tests

Suppose a project has three test groups:

- Smoke: verifies basic checkout flow with a payment simulator.
- Integration: verifies transaction persistence and callback handling.
- Partner sandbox: verifies connectivity to an external payment system.

They can be organized as:

~~~java
@Tag("smoke")
class CheckoutSmokeTests {
    @Test
    void opensCheckoutForActiveCustomer() {
        // ...
    }
}

@Tag("integration")
@Tag("payment")
class PaymentPersistenceTests {
    @Test
    void persistsApprovedTransaction() {
        // ...
    }
}

class PartnerSandboxTests {
    @Test
    @Tag("external-service")
    @EnabledIfEnvironmentVariable(
        named = "RUN_PARTNER_SANDBOX_TESTS",
        matches = "true"
    )
    void acceptsPartnerCallback() {
        // ...
    }

    @Test
    @Tag("external-service")
    @Disabled("Waiting for partner to provide refund sandbox endpoint")
    void processesPartnerRefund() {
        // ...
    }
}
~~~

The pull request pipeline may select only smoke. The integration job selects integration and payment. The sandbox job selects external-service and supplies RUN_PARTNER_SANDBOX_TESTS=true once endpoints and credentials are ready. The refund test stays disabled until its dependency is delivered.

Reports should clearly reflect that the refund test did not run because it is @Disabled, whereas other partner tests may be conditionally disabled if the environment variable is unset. These two reasons differ and require different follow-up actions.

## 13. Common Mistakes

- **Adding tags without configuring filters:** operators assume tests are selected while builds still run a different scope.
- **Using tags without conventions:** expressions become unreadable and tests get missed.
- **Tagging too broadly at the class level:** unsuitable tests get pulled into jobs.
- **Using @Disabled to hide flaky tests long-term:** loses regression signal without a recovery plan.
- **Omitting disable reasons:** others do not know the criteria to re-enable.
- **Environment conditions satisfied by no job:** tests stay disabled forever.
- **Using environment variables to hold secrets:** increases exposure risk and conflates conditions with credentials.
- **Using assumptions for mandatory dependencies:** tests abort silently instead of flagging environment or prerequisite failures.
- **Ignoring test reports:** disabled or aborted counts rise while pipelines still count as green.
- **Not checking tag expressions after edits:** test scope shifts unintentionally.
- **Treating filter-excluded tests as passed:** reports overstate verified coverage.

Review tags and conditions as part of test configuration. Any change that can stop tests from running should be visible in pull requests and pipeline reports.

## Checklist for Using @Tag, @Disabled, and Conditions

- [ ] Tags have stable names and documented conventions.
- [ ] Tags are applied at appropriate method or class levels.
- [ ] Composed annotations are created only for meaningful shared tag combinations.
- [ ] Tag expressions use explicit parentheses when combining operators.
- [ ] Maven or Gradle is configured with the job's intended filters.
- [ ] Selected test lists are checked when filters change.
- [ ] @Disabled includes specific reasons and re-enable criteria.
- [ ] Disabled tests have owners and review deadlines.
- [ ] OS/JRE conditions reflect the supported platform matrix.
- [ ] System properties and environment variables are explicitly declared in jobs.
- [ ] Secrets are managed separately, never as conditional toggle values.
- [ ] Assumptions are used only for valid runtime preconditions.
- [ ] Reports distinguish filtered, disabled, and aborted tests.
- [ ] Non-executed tests are never counted as passed.
- [ ] Re-enabled tests are verified by running in the appropriate environment.

## Conclusion

@Tag categorizes tests so build tools can select appropriate scopes; tag expressions combine labels to define clear run groups. @Disabled intentionally turns off tests or classes and requires a reason plus a re-enable plan. Conditional annotations ensure tests execute only when OS, JRE, system properties, or environment conditions are met. Assumptions handle preconditions discovered during execution. When configured, tracked, and reported properly, these mechanisms let teams control pipelines while maintaining clear visibility into areas lacking test evidence.
