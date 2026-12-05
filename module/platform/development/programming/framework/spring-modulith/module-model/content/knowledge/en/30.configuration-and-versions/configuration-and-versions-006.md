# How Do Test and Production Parameters Differ?

A Spring Modulith application may need different configurations when running tests versus running in production. In tests, the development team often wants to bootstrap a single module in isolation, replace dependencies from other modules with mocks, enable verbose logging, or select a profile with mock data. In production, the application needs to initialize all required components, connect to real infrastructure, and apply appropriate operational configuration.

It is important to distinguish configuration that only serves testing from configuration that describes the application's architecture and behavior. Spring Modulith provides dedicated parameters for module integration tests, while rules such as module detection and named interfaces must remain consistent with the model the application uses in production.

## 1. Distinguishing Three Configuration Groups

When organizing configuration, divide it into three groups:

| Group | Purpose | Where typically declared |
|---|---|---|
| Architectural configuration | Defines modules, root packages, named interfaces, and allowed dependencies | Production sources, annotations, and application configuration |
| Test configuration | Selects which modules to bootstrap, dependency scope, mocks, and test data | Test sources, test resources, and annotations on tests |
| Runtime configuration | Controls behavior when the application starts up and serves requests | Production resources, environment variables, or environment secrets/config |

For example, module names, API packages, and `allowedDependencies` rules describe the application's architecture. They should not change arbitrarily between tests and production, because tests must verify the exact model that will be packaged for deployment.

Conversely, database URLs, credentials, service ports, stub endpoints, and a module test's bootstrap mode can differ by environment. These values should be supplied via profiles or separate configuration matching their usage lifecycle.

## 2. Shared Architectural Configuration

Spring Modulith detects application modules from the root package of the Spring Boot application class. By default, direct subpackages of the package containing the application class are treated as modules. For example:

~~~text
com.example
├── Application.java
├── orders
├── billing
└── inventory
~~~

Annotations such as `@ApplicationModule` and `@NamedInterface` reside in source code and describe module boundaries. For example, the `billing` module may only depend on the `api` named interface of `orders`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::api"
)
package com.example.billing;
~~~

This rule must apply in both tests and production. If tests use a different module model than the production artifact, test results may fail to reflect the structure actually deployed.

Another thing to keep consistent is the application's root package. In architecture tests, use the same `Application` class as the starting point:

~~~java
var modules = ApplicationModules.of(Application.class);
~~~

If a test points to a class in a different package, the detected module model may differ from what was intended. Place the application class in the appropriate root package and use the same entry point for architectural checks.

## 3. Test-Only Dependencies

Spring Modulith provides a starter to integrate module testing with JUnit and Spring Boot. Declare this dependency in the test scope.

Maven:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
~~~

This dependency provides supporting components such as `@ApplicationModuleTest` and module testing utilities. Because the dependency is in the test scope, it does not get packaged into the production runtime classpath.

If you only need to check module structure with `ApplicationModules.verify()`, you can use the dependency containing the core API on the test classpath. The test starter is appropriate when you need to bootstrap a Spring context scoped to a module and use Spring Modulith's specialized testing utilities.

## 4. Parameters of `@ApplicationModuleTest`

`@ApplicationModuleTest` lets you initialize an application module in a narrower scope than a full-application `@SpringBootTest` run. Place the test class in the module's package or a subpackage and declare the annotation:

~~~java
package com.example.orders;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderIntegrationTests {

    // Integration tests for the orders module.
}
~~~

By default, tests run in `STANDALONE` mode. Spring Modulith restricts component scanning, auto-configuration, and entity scanning to the package of the module under test. This keeps tests focused on the module's responsibilities.

Commonly used bootstrap modes:

| Mode | Scope of initialized modules | When to use |
|---|---|---|
| STANDALONE | Only the current module | Testing a module in isolation and mocking external dependencies |
| DIRECT_DEPENDENCIES | The current module and modules it directly depends on | When needing to test a direct collaboration flow between modules |
| ALL_DEPENDENCIES | The current module and its entire dependency tree | When behavior requires modules across multiple dependency layers |

Example running the `orders` module along with the modules it directly depends on:

~~~java
package com.example.orders;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderIntegrationTests {

}
~~~

Besides `mode`, the annotation has other useful attributes:

| Attribute | Meaning |
|---|---|
| mode | Chooses `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES` |
| verifyAutomatically | Automatically verifies module structure; defaults to `true` |
| extraIncludes | Adds modules to initialize beyond the `mode` scope |
| module | Explicitly specifies the module name when the test class sits outside the module package |
| classes | Explicitly specifies configuration or application classes to bootstrap |
| webEnvironment | Selects the Spring Boot test web environment when needed |

Only widen the bootstrap scope when the test genuinely needs those modules. If the module under test has many beans depending on other modules, continually adding modules to tests can hide coupling. In many cases, mocking beans at the boundary is a better choice.

## 5. Mocking Dependencies from Other Modules in Tests

In `STANDALONE` mode, Spring Modulith initializes only the current module. If a bean in the module needs to inject a bean from another module, the context may fail to start because that dependency is outside the test scope.

For example, the `orders` module calls a bean from `billing`. If the `orders` test is not meant to verify integration with `billing`, you can replace that bean with a mock:

~~~java
package com.example.orders;

import com.example.billing.InvoiceService;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrderIntegrationTests {

    @MockitoBean
    InvoiceService invoiceService;
}
~~~

Spring Boot registers the mock bean in the test `ApplicationContext`. The `orders` module continues running with its restricted bootstrap structure, while the test can stub return values and verify required interactions. For older Spring Boot versions that do not yet have `@MockitoBean`, the project can use `@MockBean` according to that version's API.

If the goal of the test is to verify real integration between `orders` and `billing`, choose `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` as appropriate. Do not use mocks in a test whose main purpose is to verify the behavior of that integration itself.

Choosing between mocking and expanding bootstrap scope depends on the question the test needs to answer:

- Testing a module in isolation: use `STANDALONE` and mock cross-module dependencies.
- Testing a direct integration relationship: use `DIRECT_DEPENDENCIES`.
- Testing a flow spanning multiple module layers: consider `ALL_DEPENDENCIES`.
- If a test needs to initialize nearly the entire application, re-evaluate whether it is a module integration test or should be an application-level integration test.

## 6. Placing Test Configuration in Test Resources

Values intended only for testing should live in test resources or be supplied directly to tests. For example, `src/test/resources/application-test.yml` can contain test database settings, stub endpoints, and logging levels:

~~~yaml
spring:
  datasource:
    url: jdbc:h2:mem:orders-test
    username: sa
    password:
  jpa:
    hibernate:
      ddl-auto: create-drop

logging:
  level:
    org.springframework.modulith: DEBUG
~~~

Activate the `test` profile on the test class when needed:

~~~java
package com.example.orders;

import org.springframework.test.context.ActiveProfiles;
import org.springframework.modulith.test.ApplicationModuleTest;

@ActiveProfiles("test")
@ApplicationModuleTest
class OrderIntegrationTests {

}
~~~

These configurations should only contain values safe for a test environment. Never copy production passwords, real tokens, or real infrastructure access details into test resources.

If you need to override a property for a specific test, you can use Spring Boot and Spring Test mechanisms such as `@TestPropertySource` or `@DynamicPropertySource`. For dynamically generated values such as a mock server port, `@DynamicPropertySource` helps register values during test execution.

## 7. Where Does Production Configuration Live?

Production configuration is typically placed in `src/main/resources/application.yml` and profile files such as `application-prod.yml`. Sensitive or environment-dependent values should be passed via environment variables, a secret manager, or the deployment platform's configuration system.

Example:

~~~yaml
spring:
  datasource:
    url: ${DATABASE_URL}
    username: ${DATABASE_USERNAME}
    password: ${DATABASE_PASSWORD}

  jpa:
    open-in-view: false

logging:
  level:
    org.springframework.modulith: INFO
~~~

`DATABASE_URL`, `DATABASE_USERNAME`, and `DATABASE_PASSWORD` are supplied by the runtime environment. Do not put real credentials in files committed to the repository.

Production profiles should contain configuration serving the real application: datasources, message brokers, integration endpoints, connection pools, logging, observability, and Spring Modulith properties needed at runtime. Test configurations such as in-memory databases, mock servers, or test profiles should not be included in production resources.

## 8. Module Detection in Tests and Production

Spring Modulith detects modules by default from direct subpackages of the package containing the Spring Boot class. If you need to change how detection works, you can configure the property:

~~~properties
spring.modulith.detection-strategy=explicitly-annotated
~~~

The `explicitly-annotated` value requires modules to be explicitly marked with `@ApplicationModule` or jMolecules' `@Module` annotation. You can also register a custom `ApplicationModuleDetectionStrategy` implementation by its fully qualified class name in this property.

Example registering a custom strategy:

~~~properties
spring.modulith.detection-strategy=com.example.CustomApplicationModuleDetectionStrategy
~~~

The key difference lies in where the custom strategy is placed:

- If module detection is only used to verify architecture or generate documentation in tests, the implementation and registration can be placed in test sources.
- If the application uses Spring Modulith components at runtime—such as module initialization, actuator, or observability—the custom detection strategy needs to be in production sources so runtime components observe the same module model.
- If both tests and production need the same strategy, place the implementation and registration in main sources to avoid two diverging models.

Avoid accidentally letting tests detect modules by one convention while production uses the default convention. If the two models are inconsistent, tests may verify the wrong set of modules or architectural documentation may not reflect the actual runtime structure.

## 9. Versions and Dependencies Must Stay Synchronized

Spring Modulith artifacts have interdependent versions. Use the Spring Modulith BOM to manage versions consistently instead of setting individual versions per artifact.

Maven:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>${spring-modulith.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Once the BOM manages versions, dependencies can omit the `version` element:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Gradle can import the BOM via `platform`:

~~~groovy
dependencies {
    implementation platform("org.springframework.modulith:spring-modulith-bom:${springModulithVersion}")

    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    runtimeOnly 'org.springframework.modulith:spring-modulith-runtime'
}
~~~

Choose a Spring Modulith version compatible with the Spring Boot line the application uses. When upgrading, read the release notes and migration notes for the target version, especially if test annotations, properties, or runtime artifacts change.

Several version-specific differences to keep in mind:

- `@ApplicationModuleTest` and bootstrap modes may gain attributes across versions. Check the API of your exact dependency version rather than copying attributes from another version's docs.
- Change-aware test execution was introduced in Spring Modulith 1.3 via the `spring-modulith-junit` artifact. This feature has its own properties for change detection and test selection.
- Runtime support and runtime verification have their own artifact, property, and version requirements. Do not assume a property exists in every Spring Modulith line.
- Do not mix Spring Modulith artifacts from multiple release trains in the same application.

## 10. Test Parameters Should Not Affect Production

Some properties only make sense during testing. For example, change-aware test execution can use properties such as:

~~~properties
spring.modulith.test.reference-commit=${commit-id}
spring.modulith.test.on-no-changes=skip-all
~~~

The `reference-commit` property helps the JUnit extension identify changes since the previous successful CI build. The `on-no-changes` property controls how to behave when no relevant changes are detected. These are parameters for test execution, not configuration for an application serving requests.

Similarly, bootstrap modes like `STANDALONE` or `DIRECT_DEPENDENCIES` only control the scope of `@ApplicationModuleTest`'s `ApplicationContext`. They are not modes for running modules in production.

To prevent configuration leaks:

- Put test-only properties in `src/test/resources` or CI configuration.
- Keep test dependencies in the test scope.
- Do not pass test profiles into production environment variables.
- Do not place test-only mocks or test beans in main sources.
- Keep architectural annotations and rules in production sources so both tests and runtime can read them.

## 11. Reviewing Test and Production Configuration

You can use the following table to audit a project:

| Component | Test | Production |
|---|---|---|
| Spring Modulith core | Present on the test classpath | Present if application/runtime features require it |
| spring-modulith-starter-test | Test scope | Not needed |
| spring-modulith-runtime | Can be added if tests need to verify runtime behavior | Runtime scope when using runtime support |
| @ApplicationModule and @NamedInterface | Read from production sources | Present in the production artifact |
| Custom module detection | Test sources if only for tests/docs | Production sources if runtime features need it |
| Database | In-memory, container, or test instance | Environment database |
| External services | Mocks or test containers | Environment endpoints and credentials |
| Logging | Can enable DEBUG for diagnostics | Operationally appropriate log level |
| Bootstrap mode | Controls module integration tests | Not applicable |

Before releasing, verify that the production artifact does not depend on test-only libraries, test profiles are not activated accidentally, and module detection configuration matches the tested architecture.

## 12. Hands-On Exercise

1. Add `spring-modulith-starter-test` in test scope.
2. Create an `@ApplicationModuleTest` in the `orders` module package.
3. Run the test in `STANDALONE` mode and observe the scope of initialized beans.
4. Replace a bean dependency from another module with `@MockitoBean`.
5. Re-run with `DIRECT_DEPENDENCIES` and compare which modules are bootstrapped.
6. Create `application-test.yml` with a test database and `DEBUG` logging for `org.springframework.modulith`.
7. Configure the production datasource in `application-prod.yml` or environment variables.
8. If using a custom `ApplicationModuleDetectionStrategy`, try placing its registration in test sources when only verifying; then move it to main sources if runtime features need the same strategy.
9. Import the Spring Modulith BOM and confirm artifacts share a single release.
10. Verify that CI passes test-execution properties only in test jobs and that production only receives deployment environment configuration.

After this exercise, you should be able to explain why architectural configuration must be consistent between tests and production, when to use each bootstrap mode, how to scope dependencies and properties properly, and why custom module detection must live in production sources when runtime features rely on it.

## References

- [Integration Testing Application Modules – Spring Modulith](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Fundamentals – Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [ApplicationModuleTest API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith project and supported versions](https://spring.io/projects/spring-modulith)
