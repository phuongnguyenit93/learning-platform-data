# Integrating Verification into the Test Build

## Objectives

Spring Modulith verifies module boundaries by analyzing package structure and dependencies expressed in source code. To ensure architectural rules are checked on every application build, place the verification call in a JUnit test and let that test participate in the project's default test lifecycle.

After this lesson, you will be able to:

- Write a test calling ApplicationModules.verify() from the application class.
- Declare the dependencies required for the test build.
- Integrate the test with Gradle or Maven.
- Add the test command to CI and ensure verification failures fail the build.
- Identify cases where a test is not discovered or is skipped.
- Distinguish static module verification from Spring startup tests and business tests.

## Why Should Verification Be in the Test Lifecycle?

A change can compile successfully yet still violate the architecture. For example, the orders module might import a repository located inside inventory's internal package, or two modules might form a dependency cycle. The Java compiler does not enforce Spring Modulith's module rules on your behalf.

Calling ApplicationModules.verify() checks the module model and throws an exception when violations are detected. When placed in a test discovered by the build tool, the verification outcome becomes part of the test result:

- Verification succeeds: the test passes and the lifecycle continues.
- Verification fails: the test fails, and the build task returns an error.
- CI runs the same test task: a pull request with violations fails the required check.

You do not need a separate checking process or a full Spring ApplicationContext startup just to verify module structure. A standard JUnit test is sufficient for static verification.

## Step 1: Create the Architecture Test

Suppose the application class resides in root package com.acme.shop:

~~~text
src
├── main
│   └── java
│       └── com/acme/shop
│           ├── ShopApplication.java
│           ├── orders
│           ├── inventory
│           └── catalog
└── test
    └── java
        └── com/acme/shop
            └── ModularityTests.java
~~~

Create ModularityTests.java:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The test uses the ShopApplication class as the starting point for Spring Modulith to detect modules. Place the test in the test source set and use the exact application class of the system being verified.

ApplicationModules.of(...) builds the model from packages and bytecode on the classpath. The verify() call checks module rules against that model. This operation itself does not need to create a Spring ApplicationContext.

If the repository contains multiple independent Spring Boot applications, create a corresponding test for each application root class. Do not mistakenly use another service's application class, as the result would reflect that other service's model.

## Step 2: Add Test Dependencies

The test requires JUnit Jupiter and Spring Modulith Core. In a Spring Boot project, spring-boot-starter-test usually provides JUnit Jupiter along with common testing libraries; spring-modulith-core provides ApplicationModules and the verification API.

If the application already includes these dependencies on the compile classpath, there is no need to declare duplicates just for the example. If only the architecture test uses the core API, you can place the core dependency in test scope.

### Gradle

Groovy DSL example when the project manages Spring Modulith versions via a BOM:

~~~groovy
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-core")
}
~~~

If the project has not imported the Spring Modulith BOM, configure a BOM matching the Spring Boot and Spring Modulith versions your project uses. Avoid setting different versions individually for artifacts from the same release train.

Enable JUnit Platform for test tasks:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

With Kotlin DSL, the corresponding syntax is:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

If the project already uses the Spring Boot Gradle plugin or a convention plugin configuring JUnit Platform, keep the existing configuration and verify the test task actually executes JUnit Jupiter.

### Maven

When the project uses the Spring Boot parent or equivalent dependency management, declare the test dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-core</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

If production code already uses Spring Modulith annotations or APIs, the corresponding dependency must be on the production compile classpath rather than declared only in test scope. The example above only illustrates the case where the test needs the core API to build the model.

Ensure Maven Surefire uses a version that supports JUnit Platform. The Spring Boot parent typically manages a compatible plugin version; if the project manages plugins manually, check the Surefire and JUnit provider configuration for your Maven version.

Spring Modulith also provides a test starter for projects using module testing utilities like @ApplicationModuleTest. For a test that only calls ApplicationModules.verify(), you can use the core API with JUnit without starting a module test context.

## Step 3: Run Verification via Gradle

Gradle runs tests in the test source set via the test task. From the project directory:

~~~bash
./gradlew test
~~~

In a multi-project build, specify the subproject containing the application if you want to run the exact module:

~~~bash
./gradlew :shop-app:test
~~~

Replace shop-app with the actual subproject name. If the pipeline builds multiple projects, ensure the test task of the subproject containing ShopApplication is included in the task set executed by CI.

When the test is discovered, the Gradle log lists ModularityTests. If verification detects violations, the test task fails and Gradle returns a non-zero exit code. The pipeline can use that result to block subsequent steps.

You do not need a separate task just to call verify() if the architecture test is already part of the default test task. A dedicated task can be useful when an organization has many test groups and wants to parallelize execution time, provided CI invokes that task as a required condition.

## Step 4: Run Verification via Maven

Maven runs tests in the test lifecycle phase. From the project directory:

~~~bash
./mvnw test
~~~

In a multi-module Maven reactor, you can select the application module and its required dependency modules:

~~~bash
./mvnw -pl shop-app -am test
~~~

-pl selects the requested project; -am tells Maven to also build projects that it depends on. Replace shop-app with the artifact or module path matching your repository.

Maven Surefire must discover JUnit tests. Under common default naming rules, classes such as ModularityTest, ModularityTests, or ModularityTestCase are discovered. If the project customizes include/exclude patterns, verify that ModularityTests is not excluded by configuration.

When verification fails, JUnit marks the test as failed and Surefire fails the Maven test phase. Subsequent lifecycle phases are not considered successful.

## Step 5: Add the Test to CI as a Quality Gate

The CI pipeline must run the test task on the right application module before allowing changes to be merged.

Example CI flow:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Compile"]
    B --> C["Run test task"]
    C --> D["ModularityTests"]
    D --> E{"verify() PASS?"}
    E -->|"No"| F["Build fails"]
    E -->|"Yes"| G["Remaining tests PASS?"]
    G -->|"No"| F
    G -->|"Yes"| H["Allow next build step"]
~~~

You can organize CI in this order:

1. Check out source code and set up the appropriate JDK.
2. Restore dependency cache if available.
3. Run the test task of the application subproject or the entire build per repository policy.
4. Save test reports so reviewers can see test names and failure causes.
5. Proceed to packaging or deployment only when the required task succeeds.

Do not rely merely on having a CI step named Architecture. Verify that the actual command runs the right test class and that the build exits with an error when the test fails.

In GitHub Actions, GitLab CI, or other CI systems, the principle is identical: the test command must be a required step, exit codes must be preserved, and branch protection must require that job to pass before merging.

## Step 6: Ensure Verification Is Not Disabled

A test can exist in the repository yet fail to protect the architecture if the build does not run it or ignores failure results.

Check the following cases:

| Configuration or invocation | Effect |
|---|---|
| Gradle test runs with JUnit Platform | JUnit tests are executed |
| Maven Surefire recognizes *Test or *Tests | Tests are included in the test phase |
| Gradle runs with -x test | The test task is excluded from that build |
| Maven runs with -DskipTests | Tests are not executed |
| Maven runs with -Dmaven.test.skip=true | Both test compilation and execution are skipped |
| Gradle ignoreFailures = true | Tests may fail without the task failing the build |
| Surefire testFailureIgnore=true | Tests fail yet Maven continues as configured |
| Test has @Disabled | JUnit skips that test |
| Test catches exception without rethrowing | Verification may fail yet the test still passes |

Options that skip tests are occasionally needed for a specific local task. However, CI quality gates and release pipelines must never silently use them.

In particular, do not wrap verify() in a try/catch block just to log errors:

~~~java
@Test
void verifiesModuleStructure() {
    try {
        ApplicationModules.of(ShopApplication.class).verify();
    } catch (RuntimeException exception) {
        System.err.println(exception.getMessage());
        // Not rethrowing the exception: the test will not report an error.
    }
}
~~~

The right approach is letting the exception propagate out of the test:

~~~java
@Test
void verifiesModuleStructure() {
    ApplicationModules.of(ShopApplication.class).verify();
}
~~~

When verification fails, the test report must accurately reflect that status so the team addresses the root cause.

## Step 7: Read Results and Fix the Right Cause

When the test fails, read Spring Modulith's violation message. Typically you need to identify:

- The source module creating the dependency.
- The target module being used.
- The package or type being accessed.
- Whether the dependency exceeds the allowlist or accesses an internal package.
- Whether a cycle exists between modules.

For example, orders imports com.acme.shop.inventory.internal.StockRepository. If inventory has not exposed this package, verification detects the boundary-crossing access.

Possible fixes include:

- Calling inventory's public API.
- Exposing a named interface if the sub-package is genuinely a contract meant to be shared.
- Switching communication to an application event if the consumer only needs to react to an event.
- Removing the unnecessary dependency or resolving the cycle at the design level.

After fixing, re-run the same test task. Do not simply add a module to allowedDependencies or mark a module OPEN just to make the test pass without confirming it is the right architectural decision.

## Step 8: Use Custom Detection Strategies Consistently

If the application has a custom ApplicationModuleDetectionStrategy, static verification must be able to see that strategy and its configuration.

If the strategy only serves tests or documentation generation, the class can live in src/test/java and configuration in src/test/resources. If runtime components also use that model, the strategy class and configuration must reside in production sources.

What matters for the test build is that tests and runtime must not accidentally use two different module detection rules. If runtime needs a custom strategy, share the same implementation class and register it in production configuration, then let tests use that same model.

After changing a strategy, the architecture test should verify both the list of detected modules and the verify() result. Checking only verify() without checking which packages were selected could miss a case where the strategy accidentally omitted an essential module from the model.

## Step 9: When Do You Need Module Tests or Integration Tests?

Static verification checks dependency structure. It does not verify that Spring beans are injected properly, transactions work properly, or event listeners finish their work.

If you need to test one module inside a Spring context, you can use @ApplicationModuleTest from Spring Modulith Test. If you need to verify multiple modules collaborating over APIs or events, write integration tests matching that scope.

Distinguish test types:

| Test type | Goal |
|---|---|
| ApplicationModules.verify() | Structural and dependency rules between modules |
| @ApplicationModuleTest | Bootstrapping and testing a module within a selected scope |
| Integration test | Verifying multiple components collaborating in a Spring context |
| Unit test | Testing logic of a single class or small component |
| Event publication test | Verifying event publishing, persistence, and handling as required |

These tests complement one another. There is no need to turn static verification into a @SpringBootTest if the goal is solely checking the dependency graph.

## Practice Exercise

A Spring Boot application has root package com.acme.shop with modules orders, inventory, and catalog. The team wants to ensure every pull request checks module boundaries.

Perform the following:

1. Create ModularityTests in src/test/java/com/acme/shop.
2. Call ApplicationModules.of(ShopApplication.class).verify() in a @Test method.
3. Declare JUnit Jupiter and Spring Modulith Core in test dependencies, or use existing starters with unified version management.
4. Configure Gradle useJUnitPlatform() or Maven Surefire to discover JUnit tests.
5. Run ./gradlew test or ./mvnw test from the right project.
6. Verify the test report includes ModularityTests and the build task succeeds when the architecture is valid.
7. Introduce an invalid dependency in a test experiment, such as importing another module's internal package, then re-run the test.
8. Verify that verification fails the test and the build returns a non-zero exit code.
9. Fix the dependency using an appropriate public API or named interface, then re-run the test.
10. Add the test command to CI and ensure the job is required before merging.

Expected outcome:

- The architecture test is discovered in the default test lifecycle.
- The build succeeds when module rules are satisfied.
- The build fails when verification detects violations.
- CI displays reports so reviewers can identify the offending module and dependency.
- No configuration skips tests or ignores test failures in the quality gate.

## Review Checklist

Before considering verification integrated into the test build, verify:

- The test calling ApplicationModules.verify() sits in the test source set of the right application.
- The test uses the right application root class.
- Core and JUnit dependencies are on the test classpath.
- Gradle uses JUnit Platform or Maven Surefire discovers JUnit tests.
- The default build command executes the architecture test.
- CI runs the test task of the subproject containing the application.
- A test failure fails both the task and the CI job.
- No @Disabled, ignoreFailures, testFailureIgnore, or skip flags disable the quality gate.
- Custom module detection is configured consistently between tests and runtime if both need it.
- Separate integration tests are added when Spring or business behavior needs verification.

## Completion Criteria

You have completed this lesson when you can place an architecture test calling ApplicationModules.verify(), configure dependencies and JUnit discovery for Gradle or Maven, demonstrate that the test executes in the build lifecycle, and ensure architectural violations fail CI with an actionable report.

References:

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Gradle — Testing in Java Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Maven Surefire — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
