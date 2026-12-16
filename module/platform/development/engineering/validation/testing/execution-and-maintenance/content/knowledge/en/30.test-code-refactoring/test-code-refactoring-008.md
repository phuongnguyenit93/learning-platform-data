# Separating Shared Test Support from Application Code

When multiple tests need the same builders, factories, fixture loaders, fake services, or environment setup helpers, teams naturally want to reuse them. If these utilities are placed inside application code just so tests can import them, the boundary between production and tests blurs: test dependencies can enter release artifacts, testing helpers become unintended APIs, and application code carries classes that serve no runtime purpose.

**Shared test support should live in dedicated test source sets or modules, with clear dependency scopes and ownership.** Production code should contain only domain behavior, interfaces, and abstractions the application genuinely needs at runtime. Test support code may depend on production models to construct data, yet production must never depend back on test support.

This lesson explains how to define that boundary, choose between a source set or a separate module, configure Gradle and Maven, design test support APIs, manage fixtures and resource lifecycles, control dependencies, migrate helpers out of application code, and verify artifacts in CI/CD. Content connects to test organization and operations: data, environments, configuration, evidence, and test run reproducibility.

## 1. Why Separate Test Support from Application Code?

Test support often starts from small needs: creating a default customer, minting a mock JWT, seeding a database fixture, or waiting for queue messages. When multiple tests need the same utilities, helpers get shared. If teams place helpers inside `src/main`, they are compiled alongside production code and can end up in release artifacts.

Common consequences:

- Production artifacts contain test-only builders, fakes, or fixture loaders.
- Dependencies like JUnit, Mockito, or data-generation libraries risk entering the runtime dependency graph.
- Application consumers see test-only classes as part of the public API.
- Changes to test helpers cause unnecessary production build changes.
- Production packages mix domain behavior with test setup.
- Application code may accidentally invoke test helpers already present on the compile classpath.
- Security reviews and dependency audits struggle to separate runtime dependencies from test dependencies.
- Test support lacks clear owners or scope and grows into a global utility library.

Separating them keeps production artifacts lean and purposeful while allowing test support to evolve for testing needs without altering runtime APIs.

## 2. Distinguishing Production Code, Test Code, and Test Support

| Code Type | Purpose | Typical Location |
|---|---|---|
| Production code | Application logic, domain models, APIs, and abstractions needed at runtime | `src/main/java` or production source set |
| Test code | Test cases, assertions, test-specific setup | `src/test/java` |
| Test support | Builders, factories, fixtures, fakes, extensions, and helpers shared across tests | `src/test/java`, `src/testFixtures/java`, or a test-support module |
| Test resources | Datasets, schemas, stub responses, mock certificates, and test config | `src/test/resources` or corresponding resource source set |
| Production resources | Configuration and resources required when the application runs | `src/main/resources` |

A helper invoked only by tests does not belong in production code. An interface like `PaymentGateway` belongs in production if the application needs that abstraction to process payments; a fake implementation used in tests belongs in test support.

The boundary rests on purpose and lifecycle, not merely class names. A class with "Test" in its name can still be production code if the application uses it at runtime; conversely, a factory creating domain entities is still test support if it serves only fixtures.

## 3. One-Way Dependency Rule

Dependency direction must stay clear:

~~~text
Production application
        ^
        | test code may use
        |
Test code / Test support
~~~

Test support may import domain models, production APIs, or repository contracts to build data. Production source sets must never import test support packages or depend on test-only artifacts.

Rules to preserve:

- Production code never imports classes from `src/test`, `src/testFixtures`, or test-support modules.
- Production dependency graphs contain no JUnit, Mockito, AssertJ, Testcontainers, or test-only libraries.
- Test code may use production APIs and test support.
- Shared test-support modules are consumed only in test scope.
- Never create circular dependencies between application modules and test-support modules.
- Test support should not pull in the entire application runtime when only one domain module is needed.

If production genuinely needs an abstraction to swap dependencies at runtime, that abstraction belongs in production. Test fakes or stubs implementing the abstraction belong in test support.

## 4. Choosing a Source Set vs. a Separate Module

| Organization Option | When Appropriate | Advantages | Limitations |
|---|---|---|---|
| Helpers in `src/test/java` | Used by only one module or one test group | Simple, no extra module | Not naturally shareable with other modules |
| Test fixtures source set | Multiple modules need fixtures owned by one module | Dedicated variant, separated from main artifact | Depends on build tool and configuration |
| Dedicated test-support module | Multiple modules/repositories share helpers | Clear versioning, ownership, and dependencies | Requires managing releases and compatibility |

Start with the smallest scope that meets the need. Do not create a shared library just because two helpers look alike. Extract into a module only when multiple real consumers exist and semantics should be shared.

## 5. Keep Helpers Local When There Is Only One Consumer

If a builder serves only one test class, make it package-private in the same test package or a nested helper. If shared by multiple tests in one module, place it in that module's test source set.

Example:

~~~text
customer-service/
  src/
    main/
      java/
        com/acme/customer/CustomerService.java
    test/
      java/
        com/acme/customer/
          CustomerServiceTest.java
          CustomerFixtures.java
          CustomerBuilder.java
~~~

This keeps helpers close to the tests using them and avoids generating shared artifacts. When a second module needs the same helpers, evaluate moving them to a test fixtures source set or a dedicated module.

## 6. Organizing Packages for Test Support

Packages should express domain and purpose:

~~~text
com.acme.customer
com.acme.customer.testsupport
com.acme.checkout.testfixtures
com.acme.testing.http
~~~

Avoid putting all helpers into generic packages like `com.acme.util` or `common`. Overly broad packages obscure which domain owns a helper, who maintains it, and which dependencies are needed.

A test support package may contain:

- Builders and factories.
- Fixture loaders and cleanup utilities.
- Fake implementations of production ports.
- JUnit extensions or parameter resolvers.
- Test clocks, deterministic ID generators.
- Stub server clients or test data readers.

Do not group unrelated helpers solely because they are all called from tests.

## 7. Gradle: Separating Helpers in the Test Source Set

In a Gradle module, normal test code resides in `src/test/java`. Gradle compiles this source set separately from `src/main/java`, and dependencies in `testImplementation` are excluded from production runtime configurations.

Example:

~~~text
customer-domain/
  src/main/java/
  src/test/java/
    com/acme/customer/CustomerBuilder.java
    com/acme/customer/CustomerTest.java
~~~

Dependency configuration:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
    testImplementation("org.assertj:assertj-core:3.26.3")
}
~~~

Versions are illustrative; projects should use managed version catalogs or dependency management. If helpers are needed only within the same module, no additional source set is necessary.

## 8. Gradle: Using Java Test Fixtures for Helpers Shared Across Modules

Gradle provides the `java-test-fixtures` plugin to create a separate test fixtures source set. This fits well when other modules need builders, factories, or fakes owned by a module.

In the module providing fixtures:

~~~kotlin
plugins {
    id("java-library")
    id("java-test-fixtures")
}

dependencies {
    testFixturesApi("org.junit.jupiter:junit-jupiter-api:5.11.0")
    testFixturesImplementation("org.assertj:assertj-core:3.26.3")
}
~~~

Place helpers in:

~~~text
customer-domain/
  src/main/java/
  src/test/java/
  src/testFixtures/java/
    com/acme/customer/CustomerBuilder.java
    com/acme/customer/CustomerFixtures.java
~~~

Consuming modules use fixtures in tests:

~~~kotlin
dependencies {
    testImplementation(testFixtures(project(":customer-domain")))
}
~~~

The fixture source set is compiled and packaged as a separate test fixtures variant. Consumers declare the fixture in their test dependency configuration, ensuring production compile/runtime configurations do not depend on the fixture variant.

`testFixturesApi` is for dependencies exposed by the public fixture API to consumers; `testFixturesImplementation` is for internal fixture implementation dependencies. Pick the right configuration to avoid leaking unnecessary dependencies.

## 9. Gradle: When Not to Use the Test Fixtures Plugin

Not every helper needs `java-test-fixtures`.

Skip the plugin when:

- Only one module uses the helper.
- The helper is tiny and serves only one test class.
- There is no need to share fixture sources with consumer modules.
- The fixture needs special dependencies or lifecycles not modeled cleanly in the current source set.

Also check your Gradle and plugin versions before adopting it. In multi-project builds, verify consumers receive the right fixture variant and no dependencies enter production configurations.

If helpers are shared across multiple repositories or need independent versioning, a dedicated test-support module can be clearer than a source set tied to one module.

## 10. Maven: Creating a Dedicated Test-Support Module

Maven has no exact equivalent to Gradle's test fixtures source set. In multi-module Maven projects, the clearest approach is creating a separate test-support module producing its own artifact, declared by consumers exclusively in `test` scope.

Example structure:

~~~text
project/
  pom.xml
  customer-domain/
    pom.xml
    src/main/java/
  customer-test-support/
    pom.xml
    src/main/java/
  checkout-service/
    pom.xml
    src/main/java/
    src/test/java/
~~~

The `customer-test-support` module can depend on `customer-domain` to build fixtures. Consumer tests declare:

~~~xml
<dependency>
    <groupId>com.acme</groupId>
    <artifactId>customer-test-support</artifactId>
    <version>1.0.0</version>
    <scope>test</scope>
</dependency>
~~~

Because the dependency has `test` scope, the test-support artifact is used during consumer compilation/testing and excluded from the consumer application's runtime dependencies. Still, inspect the effective POM and dependency tree to ensure no other compile/runtime declarations pull the artifact into production.

## 11. Maven: Using test-jar When Sharing Test Classes

Another option is packaging test classes into an artifact with classifier `tests` using the Maven JAR Plugin. Consumers can then declare a `test-jar` dependency in `test` scope.

Example test JAR build configuration:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <executions>
        <execution>
            <goals>
                <goal>test-jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Consumer declaration:

~~~xml
<dependency>
    <groupId>com.acme</groupId>
    <artifactId>customer-domain</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <classifier>tests</classifier>
    <scope>test</scope>
</dependency>
~~~

A test JAR can help when reusing test classes from an existing module. However, you must manage the dependencies used by those test classes: test dependencies of the source module do not automatically become API dependencies for consumers in all setups. Consumers may have to declare JUnit, assertion libraries, or other dependencies explicitly. Inspect the dependency graph and actual classpath before standardizing on this approach.

If test support needs a stable API and versioning for multiple consumers, a dedicated test-support module is usually easier to manage.

## 12. Dependency Scopes Must Be Verified

| Dependency | Typical Declaration | Allowed in Production Runtime? |
|---|---|---|
| JUnit Jupiter | Gradle `testImplementation`, Maven `test` | No |
| Mockito | Gradle `testImplementation`, Maven `test` | No |
| AssertJ | Gradle `testImplementation`, Maven `test` | No |
| Testcontainers | Test configuration/scope | No |
| Test fixture library | Test fixtures variant or test scope | No |
| Application's real logging/API | Production dependency if needed at runtime | Yes |
| Test-only fake service | Test support | No |

Do not rely solely on configuration names without checking the resolved graph. A dedicated test-support module may have its own compile dependencies; consumers must still depend on that module in `test` scope to keep it out of the consumer's runtime.

## 13. Do Not Pull JUnit or Mockito into Production Just So Helpers Compile

A sign of a broken boundary is production source importing:

~~~java
import org.junit.jupiter.api.Assertions;
import org.mockito.Mockito;
~~~

Production code should not use assertion or mocking frameworks. If a helper in `src/main` requires JUnit to work, that helper almost certainly belongs in test support.

If the application needs to swap a real dependency at runtime, create an appropriate production interface or abstraction. For instance, a service can accept `Clock` via constructor; tests pass a fixed clock. `Clock` is a valid production dependency because the application needs time; fixed clock implementations or test clock configuration belong in test support.

## 14. Distinguishing Production Abstractions from Test Fakes

Do not move every interface into test source sets. An interface belongs in production if it describes a boundary the application needs, such as:

- Payment gateway.
- Message publisher.
- Clock/time provider.
- File/object storage.
- External identity provider.

Fake implementations belong in test support if used only for testing:

~~~java
public final class InMemoryPaymentGateway implements PaymentGateway {
    private final List<PaymentRequest> requests = new ArrayList<>();

    @Override
    public PaymentResult charge(PaymentRequest request) {
        requests.add(request);
        return PaymentResult.approved(request.reference());
    }

    public List<PaymentRequest> requests() {
        return List.copyOf(requests);
    }
}
~~~

The production module defines `PaymentGateway`; test-support provides `InMemoryPaymentGateway`. Production must never import the fake or use it as a default implementation outside tests.

## 15. Shared Builders and Factories Belong in Test Support

If multiple modules need to construct the same domain object, provide builders in test fixtures:

~~~java
public final class CustomerBuilder {
    private String name = "Test Customer";
    private CustomerStatus status = CustomerStatus.ACTIVE;

    public CustomerBuilder withName(String value) {
        this.name = Objects.requireNonNull(value);
        return this;
    }

    public CustomerBuilder withStatus(CustomerStatus value) {
        this.status = Objects.requireNonNull(value);
        return this;
    }

    public Customer build() {
        return new Customer(name, status);
    }
}
~~~

This builder only creates objects in memory. If database persistence is needed, use a separate fixture factory with repository dependencies and method names indicating side effects. Never put repositories, HTTP clients, or Testcontainers lifecycles inside a builder just for single-call convenience.

## 16. Fixture Factories Should Not Hide Side Effects

A helper named `aCustomer()` should normally only return an object. A helper named `persistedCustomer()` may save to a database. API names must clarify what happens.

Example:

~~~java
Customer customer = aCustomer().withStatus(ACTIVE).build();
Customer saved = customerFixtures.persistedActiveCustomer();
CheckoutEnvironment environment = checkoutFixtures.startIsolatedEnvironment();
~~~

These three methods carry different levels of side effects. Readers must recognize which merely creates an object, which writes data, and which allocates resources. Document transaction boundaries, cleanup owners, and how to collect evidence for side-effecting fixtures.

## 17. Separate Test Environment Helpers from Application Bootstrap

Some helpers spin up databases, message brokers, mock servers, or containers. These belong in test infrastructure, not in application bootstrap packages.

Example:

~~~text
test-support/
  database/
    DatabaseContainerExtension.java
  messaging/
    EmbeddedBrokerFixture.java
  http/
    StubServerFixture.java
  clock/
    FixedClock.java
~~~

Test environment helpers need explicit lifecycles: who starts them, who stops them, when they are ready, what timeouts apply, where logs/ports are stored, and how cleanup behaves when tests fail or are canceled.

Do not create a helper that boots every dependency for all tests if each test needs only a subset. Select resources by scope to cut runtime and prevent cascading failures.

## 18. Managing Resource Lifecycles

For resources with state outside the JVM, define:

- Scope: test method, class, suite, worker, or build.
- Startup readiness condition.
- Timeout and retry policy.
- Dedicated port/namespace/schema.
- Cleanup owner.
- Behavior when startup fails.
- Behavior when tests are canceled or the JVM exits abnormally.
- Logs and diagnostic evidence to retain.

For example, a container can be shared across a test class if data is reset per method and tests do not mutate container config. Database schemas or queues need isolated namespaces when tests run in parallel. Do not share a mutable resource merely because it starts slowly.

## 19. Keeping Test Support Deterministic and Reproducible

Test support must support reproducibility:

- Fixed clocks or clock injection.
- Controllable ID generators.
- Passed and recorded random seeds.
- Fixture defaults independent of machine locale/timezone.
- Versioned datasets.
- Stubbed or sandboxed external dependencies with clear contracts.
- Resource names namespaced by run/test.
- Cleanup independent of test order.

Do not call `Instant.now()` or global random generators inside builders if those values affect assertions without being recorded. Test support should receive dependencies via constructor/context so tests can control them.

## 20. Do Not Share Mutable State Across Tests

A shared support class may be stateless, yet the objects it creates can still be mutable. Every test should receive fresh objects and isolated collections.

Avoid:

~~~java
public final class SharedFixtures {
    public static final Customer CUSTOMER = new Customer("Shared");
}
~~~

Prefer:

~~~java
public final class CustomerFixtures {
    public Customer aCustomer() {
        return new Customer("Test Customer");
    }
}
~~~

If sharing immutable constants, verify the entire object graph is immutable. For persisted data, use transaction rollback, dedicated namespaces, or isolated schemas; never let one test mutate records another test reads.

## 21. Avoid Test-Support Modules Depending Back on Consumers

A clean architecture looks like:

~~~text
customer-domain
      ^
      |
customer-test-support
      ^
      |
checkout-service test
~~~

`customer-test-support` may depend on `customer-domain`. `checkout-service` uses both on its test classpath. However, `customer-test-support` must not depend on `checkout-service`, as that creates circular dependencies or forces the shared module to know consumer details.

If a fixture needs checkout-specific behavior, put that fixture in the checkout module or create an appropriate test-only abstraction. Do not pull consumer-specific logic into shared support just to save a few setup lines.

## 22. Keep Test Support APIs Small and Intentional

Many tests will depend on shared test support. Changing defaults or semantics can break multiple consumers simultaneously. Therefore:

- Expose only methods with real usage needs.
- Prefer small, intuitive APIs.
- Use names expressing business states.
- Do not make every internal class public.
- Do not over-generalize helpers prematurely.
- Document side effects and ownership explicitly.
- Avoid returning shared mutable objects.
- Remove obsolete APIs once consumers migrate.

Do not turn the test-support module into a dumping ground for miscellaneous utilities without a home. If a helper does not share domain or lifecycle, keep it in the owning module.

## 23. Versioning and Compatibility of Shared Test Support

If a test-support module is consumed across multiple modules or repositories, changes can affect many tests at once.

Manage:

- Artifact versioning.
- Compatibility with production model versions.
- Dependency constraints.
- Changelogs for API/default changes.
- Consumer migration.
- Deprecation when renaming or changing methods.
- Whether releases happen alongside the build or independently.
- Ownership and reviewers.

If a builder changes its default status from ACTIVE to PENDING, many tests may silently change behavior without direct edits in those tests. Default changes must be reviewed as test-support contract changes.

Prefer explicit customization in critical tests when defaults are likely to evolve with the domain. Do not rely on implicit defaults for the business condition a test is verifying.

## 24. Avoid Shared Helpers That Obscure Test Meaning

An oversized helper can reduce a test to:

~~~java
@Test
void completesCheckout() {
    checkoutFixtures.aSuccessfulCheckout();
    // No longer clear what the test is actually verifying.
}
~~~

If the test verifies checkout, keep the action and assertions inside the test:

~~~java
CheckoutScenario scenario = checkoutFixtures.aPendingOrder();

PaymentResult result = checkoutService.pay(scenario.order());

assertThat(result.status()).isEqualTo(APPROVED);
assertThat(orderRepository.findById(scenario.order().id()).status())
    .isEqualTo(PAID);
~~~

Helpers should reduce setup noise, not conceal key behaviors. Reviewers must be able to see the trigger and oracle the test verifies.

## 25. Test Support Must Be Tested Like Code

Shared builders, factories, and extensions can cause widespread failures if defaults or lifecycles break. Test high-risk behaviors:

- Builders create a new object each time.
- Defaults satisfy invariants.
- Nested collections are not unintentionally shared mutably.
- Factories establish the right relationships and states.
- Persistent fixtures write to the right tenant/schema.
- Cleanup deletes only resources owned by the invocation.
- Extensions release resources after failures/cancellations.
- Fixed clocks and seeds are genuinely controllable.
- Public APIs do not pull in unintended production dependencies.

You do not need to test trivial getters. Prioritize shared semantics and side-effecting behaviors.

## 26. Verifying the Dependency Graph and Production Artifacts

After separation, verify both source dependencies and actual build artifacts.

Verify:

- Production sources do not import test support packages.
- Production compile/runtime graphs contain no test libraries.
- Production JARs contain no classes from test support packages.
- Test-support artifacts are consumed by downstream modules only in test scope.
- No dependency cycles exist.
- Test fixtures dependencies resolve to the right variant.
- Test resources are not packaged into production artifacts.
- License/security scans show no unintended dependencies added.

Do not rely solely on a green build. Builds can succeed even when test support has accidentally leaked into runtime dependencies.

## 27. Gradle Verification Commands

Useful commands:

~~~bash
./gradlew :customer-domain:dependencies --configuration runtimeClasspath
./gradlew :checkout-service:dependencies --configuration testRuntimeClasspath
./gradlew :customer-domain:jar
./gradlew :checkout-service:test
~~~

Inspect artifact contents:

~~~bash
jar tf customer-domain/build/libs/customer-domain.jar
~~~

Confirm the production JAR contains no test fixture packages or test-only classes. For fixture variants, inspect outgoing variants and resolved test dependencies to ensure consumers receive the right artifact.

Task and configuration names may vary depending on plugins, modules, and project build conventions.

## 28. Maven Verification Commands

Useful commands:

~~~bash
mvn -pl customer-domain -am package
mvn -pl checkout-service -am test
mvn -pl checkout-service dependency:tree -Dscope=runtime
mvn -pl checkout-service dependency:tree -Dscope=test
~~~

Inspect JAR contents:

~~~bash
jar tf customer-domain/target/customer-domain-1.0.0.jar
~~~

Compare runtime and test trees. When using test-jar, verify the classifier artifact, consumer test classpath, and required dependencies. When using a test-support module, verify that module is not pulled into the application's runtime scope.

## 29. Process for Migrating Helpers from Production to Test Support

Proceed step by step to avoid altering behavior:

1. Locate test-only helpers residing in production sources.
2. Find all callers in production and tests.
3. Confirm production does not need the helper at runtime.
4. Choose the owning source set or module for the moved helper.
5. Move the class and update packages/imports.
6. Move test-only dependencies to test scope.
7. Update test consumers.
8. Remove backward imports or dependencies from production.
9. Run related tests and build production artifacts.
10. Inspect the dependency graph and JAR contents.
11. Delete the old class once no callers remain.
12. Document the migration and owner for shared support.

Do not delete old classes before confirming all callers have migrated. Do not keep production adapters solely to sustain test helpers if no valid production callers exist.

## 30. Distinguishing Test Support Refactoring from Production API Changes

During migration, you may discover an abstraction that belongs in production. For example, an application currently calls the system clock directly, making time hard to control in tests. In that case, refactoring production to inject `Clock` is appropriate.

That is an intentional production design change. The abstraction belongs in production because runtime needs it; fixed clocks and test clock helpers belong in test support.

Do not move test-only classes into production just because tests cannot inject dependencies. Determine genuine runtime needs before altering architecture.

## 31. Organizing CI/CD for Shared Test Support

When test support changes, CI must verify impacted consumers:

- Build the module owning the support.
- Run unit tests for builders/factories/extensions.
- Run tests in directly consuming modules.
- Run contract/integration tests involving affected fixtures.
- Inspect production dependency graphs.
- Inspect production artifacts.
- Verify parallel execution and cleanup if resources are involved.
- Store build IDs, artifact versions, and test reports.

For shared libraries with many consumers, impact-based test selection can help, provided the consumer graph is accurate. Without sufficient metadata, run broader regression scopes per policy.

## 32. Investigating Failures Related to Test Support

When tests fail after changing shared helpers, classify the cause:

- Production behavior changed.
- Builder defaults changed.
- Factory created invalid state or relationships.
- Fixture persisted to the wrong schema/tenant.
- Cleanup deleted too much or failed to clean up.
- Dependency versions diverged.
- Test resources were not closed.
- Consumers relied on outdated APIs or old assumptions.

Compare before/after builds, fixture values, data versions, test execution order, and dependency trees. Do not conclude a product defect solely from a test setup exception; equally, do not blame fixtures when assertions show broken product behavior.

Preserve sanitized evidence, run IDs, test IDs, factory versions, and seeds if applicable.

## 33. Anti-Patterns When Sharing Test Support

| Anti-Pattern | Consequence | Improvement |
|---|---|---|
| Putting test helpers in `src/main` | Test-only code enters production artifacts | Move to test source set/fixtures/module |
| Production importing test packages | Inverted dependency direction | Put runtime-needed abstractions in production, fakes in tests |
| One common module for all helpers | Ambiguous scope and ownership | Split by domain/lifecycle |
| Factories hiding persistence side effects | Unclear where data is created | Name clearly and inject dependencies explicitly |
| Shared mutable fixtures | Order-dependent tests | Create isolated objects/namespaces |
| Test support depending on consumers | Dependency cycle | Keep helpers near consumers or invert via contracts |
| Overly broad public API | Hard to version and maintain | Expose minimal API |
| test-jar missing dependencies | Consumer compile/test failures | Manage dependencies explicitly or use a dedicated module |
| Checking only for a green build | Test support may slip into runtime | Inspect dependency graphs and JARs |

## 34. Test Support Boundary Review Checklist

~~~markdown
# Test support separation checklist

## Ownership and architecture
- [ ] Test-only helpers are identified
- [ ] Owning source set/module is clear
- [ ] Production does not import test support
- [ ] No dependency cycles exist
- [ ] Helpers sit near appropriate domains and consumers

## Build and dependencies
- [ ] Test-only libraries reside in test scope
- [ ] Gradle test fixtures variant or Maven test-support artifact resolves properly
- [ ] Production runtime dependency graph contains no test libraries
- [ ] Production JAR contains no test-only classes/resources
- [ ] test-jar dependencies are fully declared if used

## API and lifecycle
- [ ] Builders/factories have small APIs and clear names
- [ ] Pure creation is separated from persistence side effects
- [ ] Fixtures have transaction/resource owners
- [ ] Cleanup runs when tests fail/cancel
- [ ] Data/IDs/time/randomness are deterministic and isolated

## Validation and maintenance
- [ ] Critical test support behaviors have tests
- [ ] Consumer tests are updated
- [ ] Parallel execution is verified where applicable
- [ ] CI stores build, dependency, and test evidence
- [ ] Clear ownership/versioning/changelog for shared artifacts
~~~

Tailor the checklist to your build tool, module count, and resource types. Non-applicable items should have documented reasons.

## 35. Concluding Principles

Separate shared test support from application code by placing it in the right source sets or modules, maintaining one-way dependencies, and declaring test scopes explicitly. Helpers serving one module can live in `src/test`; fixtures used across modules can live in Gradle `src/testFixtures` or a dedicated test-support module. Maven can use a test-support module with `test` scope, or `test-jar` once test class dependencies are explicitly managed.

Production should contain only abstractions the application genuinely needs at runtime. Builders, factories, fakes, fixture loaders, JUnit extensions, and test environment bootstrap helpers belong in test support if they serve testing alone. Every fixture needs clear ownership, scope, deterministic data, resource lifecycles, and explicit cleanup.

Preserve the architectural chain from **production contract → test source set/module → scoped test support API → isolated fixture/environment → test execution → evidence → cleanup**. With transparent dependency graphs and ownership, test support can be reused without bloating production artifacts, reducing dependency leakage risks and keeping tests more stable in CI/CD.
