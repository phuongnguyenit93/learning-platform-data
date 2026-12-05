# Limitations of Static Inspection

Spring Modulith's static inspection helps analyze module structure and dependency relationships that can be inferred from the codebase. `ApplicationModules.of(ShopApplication.class)` builds an in-memory module model based on packages, metadata, and analyzed references; `verify()` uses that model to check the defined architectural rules.

This is an important control layer, yet its result is not proof that all runtime behavior is correct. Static inspection can detect module cycles, internal type access, or dependencies outside the allowlist. It does not execute the entire application to prove that every bean is initialized, every event is handled, or every interaction with databases and external systems adheres to the architecture.

After this lesson, you will be able to:

- Explain what Spring Modulith's static inspection analyzes.
- Distinguish structural rules checked by `verify()` from behaviors that only emerge at runtime.
- Identify dynamic or infrastructure dependencies that the dependency graph may not capture completely.
- Understand how `OPEN` modules, exclusion predicates, and detection configuration affect inspection scope.
- Combine architecture tests, module integration tests, runtime verification, and observability to verify multiple aspects of the application.

## 1. What Does Static Inspection Actually Do?

Spring Modulith lets you build a model from the Spring Boot application class:

```java
import org.springframework.modulith.core.ApplicationModules;

var modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

The model is inferred from the package organization, codebase, and configuration metadata. Spring Modulith uses ArchUnit to analyze and verify module structure. The result is an in-memory representation of the application module arrangement, including modules, base packages, Spring components, and recognizable dependency relationships.

The following call checks the default architectural rules:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

The primary checks include:

- No dependency cycles at the application module level.
- Modules only reference types exposed via API packages; access to internal packages of closed modules is rejected.
- If a module declares `allowedDependencies`, dependencies must be within the permitted list.
- Additional jMolecules architectural rules can run automatically if the corresponding library is on the classpath.

```mermaid
flowchart TD
    app["Main Spring Boot class"] --> model["ApplicationModules.of(...)"]
    model --> scan["Analyze packages, metadata, and type references"]
    scan --> graph["In-memory module model"]
    graph --> verify["verify() / detectViolations()"]
    verify --> rules["Cycles · Public APIs · allowedDependencies"]
    rules --> result["Architectural violation report"]
```

What matters is the scope of the result: `verify()` answers whether the code structure complies with the configured module rules. It does not automatically verify every functional and operational requirement of the application.

## 2. Cannot Prove All Dynamic Interactions

Static inspection primarily infers relationships from types and structure analyzable in the codebase. Some dependencies are only resolved when the program runs, so they may not appear completely in the dependency graph.

For example, the `reporting` module loads a class by a configured name:

```java
package com.acme.shop.reporting;

public class ReportExporterFactory {

    public Object create(String implementationClass) throws Exception {
        Class<?> type = Class.forName(implementationClass);
        return type.getDeclaredConstructor().newInstance();
    }
}
```

The class name is passed via configuration or a database. If that value points to a class belonging to another module, the actual reference cannot be fully inferred from a static type reference in the source code alone. The same issue can occur with reflection, plugin registries, service locators, `ServiceLoader`, bean names, or class names assembled from strings.

Cases to watch out for:

- **Reflection and dynamic class loading:** the target class is determined from a string name, metadata, or runtime data.
- **Service locator or registry:** a module looks up components by key, name, or type configured at runtime.
- **Plugins and extensions:** implementations are loaded from additional modules or JARs at runtime.
- **Dynamically generated proxies and adapters:** the actual relationship depends on runtime configuration or object creation mechanisms.

This does not mean every use of reflection is missed. If code still references a type directly elsewhere, the tool can observe that reference. The limitation lies in relationships determined purely by data or dynamic decisions that static analysis cannot deduce.

For these integration paths, add configuration tests and integration tests to verify that the actual implementation is loaded and used by the right module.

## 3. Does Not Fully Describe External Infrastructure Dependencies

Spring Modulith's dependency graph focuses on application modules within the same application. Relationships are represented most clearly when modules use Java types, Spring components, or event contracts exposed by other modules.

Some infrastructure relationships may not produce a type reference between two application modules:

| Actual Relationship | Why It May Not Appear as a Module Edge |
|---|---|
| Two modules read and write the same database table using SQL | Table names or SQL statements may just be strings, not type references to the data-owning module |
| Two modules share a Redis key | Keys are configured as strings and do not express module ownership in the Java type graph |
| Calling a REST endpoint by URL | URLs and HTTP contracts may not reference a type belonging to the target application module |
| Sending messages using a topic or routing key | Topic names may be configured separately and do not necessarily reference another module's event type |
| Sharing files, directories, or object storage | Paths and data access permissions do not create Java module relationships on their own |

For example, `billing` and `reporting` both query the `customer_account` table. If the two modules only use SQL statements or table names, static inspection might not represent this data coupling as a module edge. The graph may look decoupled even though both modules still depend on a shared schema and data conventions.

Supplement with data ownership documentation, schema checks, contract tests, or custom architectural rules when these relationships matter. For event-based communication, using exposed event types and strongly typed listeners makes inter-module relationships easier to identify.

## 4. Does Not Confirm That the Spring Context Works Properly

Static inspection can recognize component relationships from types and metadata in code. However, it does not replace initializing the Spring `ApplicationContext` in a concrete environment.

Issues that only surface when starting or running the application may include:

- No matching bean for constructor injection.
- Two beans both matching the criteria and causing a selection conflict.
- `@Profile`, `@Conditional`, or environment settings causing a bean to exist only in certain deployments.
- Missing required properties or invalid configuration values.
- Database, broker, or HTTP client connection failures.
- Proxies, transaction managers, or security configurations not behaving as expected.

For example, a module has a type-valid constructor dependency, yet the implementation bean is only created when the `production` profile is active. `ApplicationModules.verify()` does not prove that the context will start successfully under every combination of profiles and properties.

Run context tests with key configurations, check deployment profiles, and verify infrastructure adapters with integration tests. `@ApplicationModuleTest` helps bootstrap a module in isolation or along with its dependencies to test real Spring beans.

## 5. Does Not Test Business Behavior and Event Reliability

A listener detected in the static model does not prove that the event is actually published during the business flow, that the listener is invoked at the right time, or that side effects are recorded accurately.

Static inspection cannot prove runtime properties such as:

- Whether an event is published when business logic completes.
- Whether a listener succeeds, retries, or handles duplicates properly.
- Whether a transaction commits before a transactional listener is invoked.
- Whether asynchronous events arrive in the order required by business rules.
- Whether a component call produces the right database changes.
- Whether the system meets timeouts, throughput, or concurrent load requirements.

Use module integration tests to trigger real behavior and verify outcomes. Example with `@ApplicationModuleTest` and `Scenario`:

```java
package com.acme.shop.inventory;

import com.acme.shop.order.OrderCompleted;
import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class InventoryIntegrationTests {

    @Autowired InventoryQuery inventoryQuery;

    @Test
    void handlesOrderCompletion(Scenario scenario) {
        scenario.publish(new OrderCompleted("order-42"))
                .andWaitForStateChange(() -> inventoryQuery.findReservation("order-42"))
                .andVerify(reservation -> {
                    // Verify business outcome after the listener processes the event.
                });
    }
}
```

The example illustrates testing a stimulus and post-processing state; `OrderCompleted` and `inventoryQuery` must be defined according to the application's contract. For event publication, the `PublishedEvents` abstraction can also verify that a business call emitted the expected events.

## 6. Configuration Can Alter Inspection Scope

Static inspection results depend on how Spring Modulith recognizes modules and configured exceptions. Therefore, a passing `verify()` run should be read alongside the active configuration.

### `OPEN` Modules

For an `OPEN` module, access to the module's internal types is generally allowed. Types in subpackages are also grouped into the unnamed named interface, unless assigned to an explicit named interface. Consequently, `verify()` may accept a reference that a `CLOSED` module would reject.

### Exclusion Predicates

The `ApplicationModules.of(ShopApplication.class, ignored)` overload skips Java types matching the predicate. Excluded types do not participate in that inspection pass. If the predicate is too broad, violations in the ignored area will go undetected.

### Detection Strategy and Custom Module Detection

The detection strategy decides which packages are included in the module model. If a business package is not selected, `verify()` cannot check boundaries for a module the model does not recognize. Custom detection located only in the test source set is also not automatically available at runtime; customizations used for runtime support must be placed in production sources.

Before relying on inspection results, review:

1. Whether the main Spring Boot class passed to `ApplicationModules.of()` is correct.
2. Whether the detection strategy selects all business packages.
3. Whether any `OPEN` module relaxes internal package checks.
4. Whether an exclusion predicate skips important types or packages.
5. Whether `allowedDependencies` and named interfaces accurately reflect architectural intent.

## 7. Combining Static Inspection with Other Verification Layers

No single kind of check covers every aspect of a modular monolith. Pair tools according to the questions you need answered:

| Verification Layer | Spring Modulith Tool or Approach | Question Answered |
|---|---|---|
| Static structure | `ApplicationModules.of(...).verify()` | Do modules adhere to package boundaries, dependency cycle rules, and allowlists? |
| Module testing | `@ApplicationModuleTest` | Do the module's beans and configuration initialize and collaborate properly in a test context? |
| Scenario testing | `Scenario`, `PublishedEvents` | When behavior is triggered, do the expected events and business states occur? |
| Startup verification | `spring-modulith-runtime` with `spring.modulith.runtime.verification-enabled=true` | Does the application violate the configured module structure at startup? |
| Runtime observation | Modulith Actuator and observability | How do modules actually interact during executed requests and events? |
| Infrastructure testing | Database, broker, HTTP, and contract integration tests | Do external system integrations and data contracts function correctly? |

For example, the architecture test should still remain in the test suite:

```java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If you need to check structure right when the application starts, add `spring-modulith-runtime` and enable:

```properties
spring.modulith.runtime.verification-enabled=true
```

The runtime verifier still validates the modeled module arrangement. It does not replace integration tests or trace every dynamic interaction. To observe actual interactions, Spring Modulith provides Actuator and observability support with metrics/traces for Spring components in module APIs and event publications.

## 8. Key Takeaways

Spring Modulith's static inspection analyzes package structure, metadata, and recognizable type relationships to build the module model. `verify()` enforces defined architectural rules such as dependency cycles, public API access, and `allowedDependencies`. It does not prove that all dynamic call paths, database/REST/broker interactions, Spring runtime configurations, or business behaviors are correct. `OPEN` modules, exclusion predicates, and detection strategies can also alter inspection scope. Combine architecture tests with `@ApplicationModuleTest`, `Scenario`, runtime verification, observability, and infrastructure integration tests to get a more complete picture.

## References

- [Spring Modulith Fundamentals – The `ApplicationModules` Type and Excluding Packages](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith – Runtime Support and Runtime Verification](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith – Production-ready Features and Observability](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Introducing Spring Modulith – Analysis based on ArchUnit](https://spring.io/blog/2022/10/21/introducing-spring-modulith/)
