# Using ArchUnit to Forbid Imports from Domain and Application to Adapters or Frameworks

Clean Architecture requires source code dependencies to point inward: the domain holds business rules; the application orchestrates use cases and defines ports; adapters implement ports using databases, web frameworks, or external services; the composition root wires implementations together. This rule is easily broken when a developer adds a Spring annotation to a use case, uses a JPA entity in the domain, or imports an adapter to call it directly.

**ArchUnit turns dependency rules into automated checks inside the test suite.** The build fails when the domain or application references a forbidden adapter or framework. This lesson guides you through defining packages, writing ArchUnit rules, reading violations, moving inverted dependencies back to the proper layer, and integrating architecture tests into CI.

## 1. Why Test Dependency Direction?

A package can sit in the right directory and still depend in the wrong direction. For example:

```java
package com.acme.shop.application.checkout;

import org.springframework.stereotype.Service;
import com.acme.shop.adapters.persistence.JpaOrderRepository;

@Service
public class Checkout {
    private final JpaOrderRepository orders;

    public Checkout(JpaOrderRepository orders) {
        this.orders = orders;
    }
}
```

This use case depends directly on Spring and the JPA adapter. If the framework or database changes, the application is dragged along. Unit tests also have a hard time replacing the persistence implementation with a fake via a stable port.

Another example is a domain entity carrying persistence annotations:

```java
package com.acme.shop.domain.order;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Order {
    @Id
    private String id;
}
```

The domain now depends on Jakarta Persistence. Storage details have entered the business model; changing the ORM or storage mechanism may force changes to the domain.

Architecture tests catch this kind of dependency in CI before it spreads. They do not replace code reviews or business tests; they automatically enforce a clear set of structural rules.

## 2. Defining Packages and Dependency Direction

ArchUnit inspects compiled classes. The project needs a package convention clear enough to identify which layer owns each class.

For example, with root package `com.acme.shop`:

```text
com.acme.shop
  domain
    order
    customer
    money
  application
    checkout
    customer
    port
      in
      out
  adapters
    web
    persistence
    payment
  bootstrap
    configuration
```

| Layer | Responsibility | May depend on |
| --- | --- | --- |
| `domain` | Entities, value objects, domain services, invariants | Domain and necessary pure Java standard libraries |
| `application` | Use cases, commands/results, input/output ports | Application and domain |
| `adapters` | Controllers, repository implementations, mappers, provider clients | Application, domain, and frameworks |
| `bootstrap` | Wiring, dependency injection, runtime configuration | Layers needed to assemble the application |

Desired source code dependency direction:

```mermaid
flowchart BT
    D["Domain"]
    A["Application"]
    O["Adapters: web / persistence / external"]
    B["Bootstrap / composition root"]
    A --> D
    O --> A
    O --> D
    B --> O
    B --> A
```

Arrows represent dependencies: application knows domain; adapters know inner ports/models; bootstrap knows implementations for wiring. Domain does not know application, adapters, or frameworks. Application does not know adapters, bootstrap, or frameworks.

Ports usually reside in the application because use cases own the need. Adapters implement those ports. Do not place a port in an adapter package and require the application to import backward into it.

## 3. What Does ArchUnit Check?

ArchUnit is a Java architecture testing library. It reads the bytecode of classes in the specified packages and builds a dependency model to evaluate rules against.

This goes beyond searching for `import` lines in source files:

- Using an adapter class in a field, constructor, method parameter, or return type creates a dependency.
- Extending a framework class or implementing a framework interface creates a dependency.
- Attaching annotations such as `@Service`, `@Entity`, or `@Transactional` also creates a dependency on the annotation type.
- Calling a framework/adapter method creates a dependency.
- Type references in generics, exceptions, and annotations are also analyzed from bytecode.

Therefore, although people often say "forbid imports," rules should check **dependencies**, not just import text. A class can depend on a framework without a direct import line, such as by using a fully qualified name.

ArchUnit does not prove all runtime behaviors or dependencies loaded dynamically via reflection/strings. It checks dependencies observable in the imported bytecode. Dynamic mechanisms require separate tests/configuration.

## 4. Installing ArchUnit in Test Scope

Add the dependency in test scope only; do not include ArchUnit in the runtime artifact.

Gradle:

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
}
```

Maven:

```xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>1.4.1</version>
    <scope>test</scope>
</dependency>
```

Use a version approved by the project and compatible with the current Java/JUnit setup. The JUnit 5 artifact provides integration to run rules via JUnit Jupiter.

## 5. Writing Rules to Forbid Domain from Depending on Application, Adapters, and Frameworks

Create a test class in test sources, for example `src/test/java/com/acme/shop/architecture/CleanArchitectureTest.java`.

```java
package com.acme.shop.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.acme.shop",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class CleanArchitectureTest {

    private static final String[] OUTER_AND_FRAMEWORK_PACKAGES = {
            "..adapters..",
            "..infrastructure..",
            "..bootstrap..",
            "org.springframework..",
            "org.hibernate..",
            "jakarta.persistence..",
            "javax.persistence..",
            "jakarta.servlet..",
            "javax.servlet..",
            "jakarta.validation..",
            "javax.validation..",
            "com.fasterxml.jackson.."
    };

    @ArchTest
    static final ArchRule domain_must_not_depend_on_application =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..application..");

    @ArchTest
    static final ArchRule core_must_not_depend_on_adapters_or_frameworks =
            noClasses()
                    .that().resideInAnyPackage("..domain..", "..application..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            OUTER_AND_FRAMEWORK_PACKAGES
                    );
}
```

Reading the rules piece by piece:

1. `@AnalyzeClasses` tells ArchUnit to import classes under the root package.
2. `DoNotIncludeTests` prevents the project's test classes from polluting the results.
3. `noClasses()` defines a negative/prohibitive condition.
4. `that().resideInAPackage("..domain..")` selects classes belonging to the domain.
5. `dependOnClassesThat().resideInAnyPackage(...)` selects forbidden dependencies.

The pattern `..domain..` matches packages containing a `domain` segment in the middle, such as `com.acme.shop.domain.order`. Adjust patterns to match your project's actual packages; do not copy the template verbatim if modules use different names.

The first rule forbids the domain from depending on the application because the domain must be independent of use cases. The second rule forbids both domain and application from depending on adapters, infrastructure, bootstrap, and framework namespaces. Application is still allowed to depend on domain and its own application types.

The framework list should reflect the project's technology stack. If using Quarkus, Micronaut, MyBatis, or another web library, add the corresponding packages.

## 6. Understanding Valid Dependencies in Application

The application is allowed to use the domain and ports it owns. For example:

```java
package com.acme.shop.application.checkout;

import com.acme.shop.domain.order.Order;
import com.acme.shop.application.port.out.OrderRepository;

public final class Checkout {
    private final OrderRepository orders;

    public Checkout(OrderRepository orders) {
        this.orders = orders;
    }

    public void execute(Order order) {
        orders.save(order);
    }
}
```

`OrderRepository` is an interface owned by the application. The persistence adapter implements that interface. The application does not know whether it is a JPA, JDBC, or in-memory implementation.

Example of a port belonging to the application:

```java
package com.acme.shop.application.port.out;

import com.acme.shop.domain.order.Order;

public interface OrderRepository {
    void save(Order order);
}
```

An adapter can implement the port:

```java
package com.acme.shop.adapters.persistence;

import com.acme.shop.application.port.out.OrderRepository;
import com.acme.shop.domain.order.Order;

public final class JpaOrderRepository implements OrderRepository {
    @Override
    public void save(Order order) {
        // Persistence implementation using JPA/ORM.
    }
}
```

Adapters depending on application/domain point in the right direction. What is forbidden is the application importing `JpaOrderRepository` backward.

If the application needs a transaction boundary, do not automatically attach Spring's `@Transactional` onto the use case when the goal is to keep the application framework-independent. You can use a transaction decorator/interceptor in the outer ring or an application-owned abstraction if transaction semantics are a required part of the contract. The decision depends on the project's transaction design; architecture rules force the team to make the placement of dependencies explicit.

## 7. Maintaining the Forbidden Framework List

When multiple rules share the same namespace list, declare a constant to avoid copy-pasting. For example, section 5 passes a `String` array into the varargs parameter of `resideInAnyPackage`. Keep the list in one place so domain and application rules do not drift out of sync.

Do not ban overly broad namespaces if the project has neutral types that are allowed. For instance, banning all of `jakarta..` might block non-framework APIs that the application intentionally uses. Prefer specific packages and document the rationale clearly.

| Category | Example namespaces to consider |
| --- | --- |
| Dependency injection/web | `org.springframework..`, `io.micronaut..`, `io.quarkus..` |
| ORM/persistence | `org.hibernate..`, `jakarta.persistence..`, `javax.persistence..` |
| Serialization | `com.fasterxml.jackson..`, `com.google.gson..` |
| Servlet/API | `jakarta.servlet..`, `javax.servlet..` |
| Validation | `jakarta.validation..`, `javax.validation..` |

Only add namespaces that the application actually uses and wants forbidden in the core layers.

## 8. Reading Errors When Architecture Tests Fail

Suppose a developer adds a Spring annotation to a use case:

```java
package com.acme.shop.application.checkout;

import org.springframework.stereotype.Service;

@Service
public class Checkout {
}
```

The architecture test will report a dependency from `Checkout` in the application package to `org.springframework.stereotype.Service`. Violation messages typically name the source class, target class, and failed rule.

How to handle it:

1. Identify which layer the source class belongs to.
2. Identify the target class/annotation/framework caught by the rule.
3. Ask whether that dependency truly belongs to policy.
4. If it is only wiring, move the annotation/configuration to an adapter or bootstrap.
5. If it is a necessary contract, define a neutral abstraction in the appropriate layer and have an adapter implement it.
6. Re-run the architecture test and related unit tests.

Instead of placing `@Service` on the use case, the composition root can create the bean:

```java
package com.acme.shop.bootstrap;

import com.acme.shop.application.checkout.Checkout;
import com.acme.shop.application.port.out.OrderRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CheckoutConfiguration {
    @Bean
    Checkout checkout(OrderRepository orders) {
        return new Checkout(orders);
    }
}
```

This configuration lives in bootstrap. It knows Spring and the application; the application does not need to know Spring.

Do not modify a rule just to make tests green while an inverted dependency still exists. Only relax a rule if there is an intentional architectural decision, clearly documented and narrowly scoped.

## 9. Verifying That Rules Actually Catch Forbidden Dependencies

A good architecture test needs to be tested itself. You can temporarily create a violating class in production sources on a test branch, add a forbidden annotation/import, and run the architecture test to observe the failure. Then revert the test change and confirm the suite passes. Never commit the violating class.

At the same time, verify that the test scans the right packages. If the root package is wrong or import options accidentally exclude production classes, a rule may pass without checking the code it is meant to protect.

In multi-module projects, check that the architecture test's classpath includes the compiled output of domain, application, and adapters. ArchUnit cannot report dependencies to classes it has not imported.

## 10. Running Architecture Tests in the Build

With Gradle/JUnit 5, architecture tests sit in the standard test source set and run together with:

```bash
./gradlew test
```

You can run the specific test class when needed:

```bash
./gradlew test --tests "com.acme.shop.architecture.CleanArchitectureTest"
```

With Maven Surefire:

```bash
mvn -Dtest=CleanArchitectureTest test
```

Include architecture tests in CI like any other tests. When a rule fails, the build must not be merged until the dependency is fixed or an architectural exception is intentionally reviewed.

In a multi-module build, place rules in an architecture-test module or a root module capable of importing bytecode from all modules to be checked. Ensure the classpath contains the output of domain, application, and adapters; otherwise, ArchUnit cannot verify dependencies to classes that were not imported.

## 11. Extending Rules to Protect Structure

After forbidding outward dependencies, small additional rules can prevent related structural flaws.

### 11.1. Avoiding Dependency Cycles Within a Layer

A package might not depend on frameworks yet still have hard-to-maintain circular dependencies. ArchUnit supports checking cycles between packages:

```java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@ArchTest
static final ArchRule domain_packages_should_be_free_of_cycles =
        slices()
                .matching("com.acme.shop.domain.(*)..")
                .should().beFreeOfCycles();
```

Place this rule inside the architecture test class and add the corresponding import. The pattern must match the actual domain packages. If the domain is divided into bounded contexts, you can check cycles within each context or between slices according to convention. Do not apply an overly broad cycle rule if package boundaries are not yet stable.

### 11.2. Naming Rules Meaningfully

Rule names should clearly state the policy, for example:

- `domain_must_not_depend_on_frameworks`
- `application_must_not_depend_on_adapters`
- `domain_packages_should_be_free_of_cycles`

Well-named rules make CI messages easy to understand and clarify their architectural rationale.

## 12. Limitations to Understand

ArchUnit is a bytecode inspection tool, not absolute proof that the architecture cannot be broken.

- **Reflection/dynamic loading:** class names constructed from strings may not create static dependencies detectable by rules.
- **Generated code:** decide whether to import and check generated code or exclude it via import options.
- **Package patterns:** overly broad or narrow patterns can produce false positives or miss classes.
- **External libraries:** only framework namespaces explicitly listed by the team are forbidden; new dependencies may need to be added.
- **Module boundaries:** if packages do not reflect layers or the classpath omits modules, rules may fail to reflect the real architecture.
- **Runtime wiring:** ArchUnit does not verify which Spring bean is injected at runtime; context/integration tests are needed for wiring.

Do not use architecture tests to replace business tests, transaction tests, or runtime configuration checks. They focus on dependency structure inferable from bytecode.

## 13. Process for Adding an Architecture Rule

1. Explicitly state the source layer and forbidden target dependencies.
2. Confirm that package conventions accurately reflect layers.
3. Choose `noClasses()` and `dependOnClassesThat()` to verify dependencies.
4. List specific adapter/framework namespaces.
5. Import production classes from the right root package and exclude test classes if needed.
6. Run the rule on the existing codebase and read all violations.
7. Fix inverted dependencies at the source; move wiring to bootstrap or create appropriate ports.
8. Verify that the rule catches a violating dependency in a controlled test.
9. Add the architecture test to CI.
10. Review the forbidden package list whenever adding new frameworks or modules.

## 14. Practice Exercises

**Exercise A — Write a domain rule:** Create a rule forbidding the `domain` package from depending on `application`, `adapters`, Spring, Hibernate, and Jakarta Persistence. Explain why the domain must not depend on the application.

**Exercise B — Write an application rule:** Create a rule forbidding `application` from depending on `adapters`, `bootstrap`, and framework namespaces. Allow application to depend on domain and ports owned by the application itself.

**Exercise C — Catch an annotation:** Add `@Entity` or `@Service` to a domain/application class in a test change. Run ArchUnit and identify which dependency is reported.

**Exercise D — Move wiring:** Refactor a use case that currently has `@Service` and injects `JpaOrderRepository` so that the use case depends on an `OrderRepository` port. Move the Spring configuration to bootstrap.

**Exercise E — Package scan:** Intentionally change `@AnalyzeClasses(packages = ...)` to the wrong package. Observe why the rule no longer protects the right code; restore the accurate root.

**Exercise F — Cycles:** Add a circular dependency between two domain packages on a test branch and write a `slices().should().beFreeOfCycles()` rule to detect it.

### Self-Check Questions

1. Why is dependency checking with ArchUnit stronger than searching for import lines?
2. Is the domain allowed to depend on the application? Why or why not?
3. Why is the application allowed to depend on the domain but not on adapters?
4. How can a Spring annotation on a use case violate the Dependency Rule?
5. What roles do `@AnalyzeClasses` and `DoNotIncludeTests` play?
6. What kinds of references does `dependOnClassesThat()` inspect?
7. Why must the framework package list be updated when new technologies are added?
8. Which layer should own ports, and how do adapters implement them?
9. When should dependency injection configuration be moved to bootstrap?
10. What kinds of dynamic dependencies cannot be well detected by ArchUnit?
11. Why can an incorrect package scan cause an architecture test to falsely pass?
12. When a rule fails, in which cases should you fix the source versus relax the rule?
13. How do you integrate architecture tests into CI to prevent inverted dependencies?
14. When should you add a rule checking for cycles between packages?
15. Why do architecture tests not replace integration tests?

## 15. Conclusion

**Using ArchUnit to forbid imports from domain and application to adapters or frameworks** turns the Dependency Rule into an automated check. Rules select domain/application classes, inspect bytecode dependencies toward adapter/infrastructure/bootstrap packages and framework namespaces, and fail the build when inverted references occur.

Keep ports in the application, have adapters implement those ports, and let the composition root wire implementations. When package conventions are clear, rules scan the right classes, and violations are resolved at the source, architecture tests prevent framework or persistence details from leaking into policy. ArchUnit protects static structure; unit, integration, and context tests remain necessary to verify runtime behavior and wiring.
