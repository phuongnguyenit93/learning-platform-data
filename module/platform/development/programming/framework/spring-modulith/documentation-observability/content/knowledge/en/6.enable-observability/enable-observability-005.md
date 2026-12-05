# Inspecting Discovered Beans and Modules

## 1. Why Inspect Both Beans and Modules?

When enabling observability in a Spring Boot application using **Spring Modulith**, the fact that the application starts successfully does not prove that every application module was recognized and every required bean is active. For example, a development team expects three modules: `order`, `payment`, and `inventory`. The system may start up, yet the Modulith endpoint only shows two modules; or the graph detects all three modules while `inventory`'s listener is missing from Spring's `ApplicationContext`.

These two symptoms have different causes:

- **Application module detection** is the process where Spring Modulith analyzes package structure, classes, and architectural rules. The result is a *static model* describing modules, APIs, internal components, and dependencies.
- **Spring bean registration** is the process where Spring Framework builds the `ApplicationContext`, performs component scanning, and applies auto-configuration, conditions, profiles, `@Bean` declarations, and other mechanisms. The result is the actual bean definitions/instances present in the running context.

A class can be classified by Spring Modulith as part of a module yet have **no runtime bean** because of scan settings or profiles. Conversely, a bean created via `@Bean` or auto-configuration may not map one-to-one with the list of classes shown in the module graph.

This lesson belongs to the **Enable Observability** chapter, within the scope of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using Spring Modulith to document application module boundaries and observe interactions across parts of Spring Boot. Only after inspecting beans and modules do we have a reliable basis for reading the module graph, Actuator, event metrics, tracing, and context propagation.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish modules analyzed from code from beans registered by Spring at runtime.
2. List application modules and Spring beans belonging to each module using `ApplicationModules`.
3. Inspect runtime beans via `ApplicationContext`, `/actuator/beans`, and `/actuator/conditions`.
4. Cross-check the module graph at `/actuator/modulith` against expected components.
5. Diagnose missing modules/beans without confusing component scan issues, module detection issues, and observability configuration.

## 2. Two Perspectives to Cross-Check

| Perspective | How to Retrieve Data | What Does It Reflect? | What Does It Not Prove by Itself? |
| --- | --- | --- | --- |
| **Module model** | `ApplicationModules.of(...)`, Documenter | Packages/modules and Spring components Spring Modulith analyzes from source code | That the bean was actually instantiated in the running app |
| **Runtime bean registry** | `ApplicationContext` or `/actuator/beans` | Bean definitions and beans Spring knows in the current context | Which module the class belongs to architecturally |
| **Instance module model** | `/actuator/modulith` | Application module model exposed by the running application | That every bean in the module has been initialized or ever invoked |
| **Execution telemetry** | Traces, event metrics, logs | Operations that were instrumented and recorded | That no other dependencies or beans exist in code if data is absent |

Relationship diagram:

```mermaid
flowchart TB
    Code["Application packages and Java classes"]
    Code --> Model["Spring Modulith analyzes ApplicationModules"]
    Code --> Scan["Spring component scan and auto-configuration"]
    Model --> Graph["Module graph / actuator/modulith"]
    Scan --> Context["ApplicationContext: bean definitions"]
    Context --> Beans["Actuator /beans"]
    Model -.-> Compare["Cross-check"]
    Context -.-> Compare
    Context --> Calls["Runtime business invocations"]
    Calls --> Signals["Traces / event metrics if instrumented"]
```

**Reading rule:** "Present in the graph" means present in the recognized architectural structure; "present in the context" means registered by Spring; "has a span" means an invocation executed, was instrumented, and was recorded/exported. These three conclusions cannot substitute for one another.

## 3. Sample Application and Prerequisites

Suppose `ShopApplication` sits in the root package:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── order/
│   └── OrderService.java
├── payment/
│   └── PaymentService.java
└── inventory/
    └── InventoryListener.java
```

Startup class:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Example Spring-managed bean in the `order` module:

```java
package com.example.shop.order;

import org.springframework.stereotype.Service;

@Service
public class OrderService {

    public String createOrder() {
        return "created";
    }
}
```

Similarly, `PaymentService` resides in `com.example.shop.payment` with `@Service`; `InventoryListener` resides in `com.example.shop.inventory` with `@Component` or an appropriate Spring annotation.

With the **default** layout, Spring Modulith treats each direct subpackage beneath the application's root package as an application module: `order`, `payment`, `inventory`. `@SpringBootApplication` also enables component scanning from the root package and its subpackages by default. These are two *distinct* mechanisms that happen to work smoothly together on this package layout.

If the project uses `@Modulithic(additionalPackages = ...)`, `@ApplicationModule`, nested modules, or `spring.modulith.detection-strategy=explicitly-annotated`, the module list may differ from the default. Likewise, adding `@ComponentScan(basePackages = ...)` or applying `@Profile` can change the bean registry without changing how Modulith detects modules.

### 3.1. Minimal Dependencies

Gradle Groovy DSL example when the project already manages compatible Spring Boot and Spring Modulith versions via BOM:

```groovy
dependencies {
    implementation "org.springframework.modulith:spring-modulith-starter-core"
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"

    // Used when writing tests directly against the architectural model API.
    testImplementation "org.springframework.modulith:spring-modulith-core"
    testImplementation "org.springframework.boot:spring-boot-starter-test"
}
```

`spring-modulith-starter-insight` is a convenient way to add Actuator and observability support for Spring Modulith at **runtime**. If you only need Actuator or observability individually, you can use the corresponding artifacts per the documentation. The starter version must match your Spring Boot line; use the BOM or existing dependency management rather than pinning arbitrary bridging versions.

**No tracing backend is required to list modules and beans.** A trace backend, bridge/exporter, and sampling setup are separate steps needed only when you want to view actual traces.

## 4. Inspecting Modules and Spring Beans via `ApplicationModules`

### 4.1. Listing Static Modules

Spring Modulith provides `org.springframework.modulith.core.ApplicationModules`. In a JUnit 5 test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void printDiscoveredModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` analyzes code beneath the application package using the configured module detection strategy. `modules.forEach(System.out::println)` prints details for each module, including its logical name, base package, and recognized Spring components. `verify()` checks boundary rules (such as cycles or dependencies on unexposed internals). A **PASS result does not prove all beans are registered**; that requires inspecting the real context.

Example output *abbreviated for illustration*, not a mandatory API format:

```text
## com.example.shop.inventory ##
> Logical name: inventory
> Base package: com.example.shop.inventory
> Spring beans:
  + com.example.shop.inventory.InventoryListener

## com.example.shop.order ##
> Logical name: order
> Base package: com.example.shop.order
> Spring beans:
  + com.example.shop.order.OrderService
```

If `order` does not appear, first inspect `ShopApplication`'s package, the `order` package name, and the module detection strategy. Do not rush to edit `@Service`: that annotation affects bean registration, whereas module detection depends primarily on code structure.

### 4.2. Listing Bean Types Recognized by the Model

The `ApplicationModule.getSpringBeans()` API returns the list of `SpringBean` instances belonging to a module according to architectural analysis:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBeanMetadataTests {

    @Test
    void listDeclaredSpringBeans() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(module -> {
            System.out.println("Module: " + module.getIdentifier());
            module.getSpringBeans().forEach(bean ->
                System.out.println("  " + bean.getFullyQualifiedTypeName())
            );
        });
    }
}
```

This is a list of **Spring bean types recognized by Spring Modulith from the code structure**, useful for seeing which module owns a bean and whether it sits in the API or internal area. Do not interpret this list as the count of initialized bean instances, and do not treat it as a complete dump of every `BeanDefinition` created by Spring Boot auto-configuration.

## 5. Checking Actually Registered Beans via `ApplicationContext`

### 5.1. Testing the Context Independently of the Module Model

To see whether a bean is registered under the profile/configuration under test, start the Spring context in an integration test:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.order.OrderService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest
class RuntimeBeanDiscoveryTests {

    @Autowired
    ApplicationContext context;

    @Test
    void orderServiceMustBeRegistered() {
        assertThat(context.getBeanNamesForType(OrderService.class))
            .isNotEmpty();
    }
}
```

Unlike `ApplicationModules.of(...)`, `@SpringBootTest` actually starts the Spring context to process component scanning, auto-configuration, and other conditions. For applications with a database or external services, the test may require a test profile and supporting configuration.

Checking beans by **type** is generally more reliable than guessing bean names: Spring uses default naming rules that can be overridden via `@Component("...")` or `@Bean(name = "...")`. Do not assume the runtime instance always has the exact original class, because AOP/tracing can wrap it in a proxy.

### 5.2. Cross-Checking Both Sources in One Test

An example checking one key component to help classify issues quickly:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.order.OrderService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.core.ApplicationModules;

@SpringBootTest
class ModuleAndContextConsistencyTests {

    @Autowired
    ApplicationContext context;

    @Test
    void orderModuleAndBeanArePresent() {
        var modules = ApplicationModules.of(ShopApplication.class);
        var order = modules.getModuleByName("order").orElseThrow();

        var modelBeanTypes = order.getSpringBeans().stream()
            .map(bean -> bean.getFullyQualifiedTypeName())
            .toList();

        assertThat(modelBeanTypes).contains(OrderService.class.getName());
        assertThat(context.getBeanNamesForType(OrderService.class))
            .isNotEmpty();
    }
}
```

If the first assertion PASSES but the second FAILS, Spring Modulith recognized the type in `order`, yet the bean was not registered by Spring in the test's context. In that case, inspect component scanning, profiles, conditional configuration, and how the bean is declared. If the first assertion FAILS, review package structure/annotations and Spring Modulith rules first.

**Limitation of this example:** Not every bean can be compared one-to-one by class name, especially beans created by factory methods or auto-configuration. Apply this comparison to clear business components that you know must appear in both sources.

## 6. Inspecting via Spring Boot Actuator Endpoints

Spring Boot Actuator can reveal both the module model and the bean registry inside a running application. In a local development environment, expose the needed endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,beans,conditions,metrics"
```

In newer Spring Boot lines, besides exposure there is also an **access** configuration that governs whether an endpoint is available. Spring Security and reverse proxies can also restrict access. Never expose `beans`, `conditions`, or architectural details to public users: they can reveal internal components and application configuration.

| Endpoint | Question to Answer |
| --- | --- |
| `GET /actuator` | In the running instance, which endpoints are advertised? |
| `GET /actuator/modulith` | Which modules, base packages, and dependencies did Spring Modulith detect? |
| `GET /actuator/beans` | Which beans exist in this Spring context; what bean names, types, scopes, or dependencies does Actuator report? |
| `GET /actuator/conditions` | Why were auto-configuration/conditional beans applied or excluded? |
| `GET /actuator/metrics` | Which metrics are actually registered/recorded? |

PowerShell command examples:

```powershell
curl.exe -i http://localhost:8080/actuator
curl.exe -i http://localhost:8080/actuator/modulith
curl.exe -i http://localhost:8080/actuator/beans
curl.exe -i http://localhost:8080/actuator/conditions
```

If `management.server.port` or `management.endpoints.web.base-path` differs from defaults, use the corresponding URL. A `401/403` response may simply mean authentication or authorization is required—do not conclude beans/modules are missing.

### 6.1. Reading `/actuator/modulith` Output

The `/actuator/modulith` response can contain entries for module identifiers, display names, base packages, and dependencies. An *abbreviated illustrative* example:

```json
{
  "order": {
    "displayName": "Order",
    "basePackage": "com.example.shop.order",
    "dependencies": []
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": [
      {"target": "order", "types": ["EVENT_LISTENER"]}
    ]
  }
}
```

This graph describes **architectural dependencies**; an edge `inventory → order (EVENT_LISTENER)` means `inventory` listens for an event type owned by `order`. That differs from the runtime direction where events are published by `order` and delivered to listeners. When cross-checking, verify the module list, identifiers, base packages, and edge directions. Specific attributes may vary across Spring Modulith versions, so read the live response before writing automated JSON assertions.

### 6.2. Reading `/actuator/beans` Output

`/actuator/beans` is provided by **Spring Boot**, not Spring Modulith. It lists beans across contexts with fields such as name/type/scope/dependencies depending on the Spring Boot line. For example, locate `orderService` and confirm type `com.example.shop.order.OrderService`.

Do not compare the total bean count in `/actuator/beans` with the number of entries in `ApplicationModule.getSpringBeans()`: Actuator can include framework beans, auto-configurations, and parent/child contexts, whereas Modulith describes components by package boundaries. Furthermore, some beans are declared **lazy**: a bean definition exists even if the instance has not yet been created.

### 6.3. Reading `/actuator/conditions` Output

If a component only exists when a feature flag or classpath condition is met, `/actuator/conditions` shows which conditions matched or did not match. This is helpful when:

- A `@ConditionalOnProperty` configuration has not been enabled.
- An auto-configuration bean was skipped due to a missing class/dependency.
- A user-defined replacement bean caused a default auto-configuration to back off.

For beans controlled by `@Profile` or `@ComponentScan`, inspect active profiles, scanned packages, and startup logs accordingly. Do not assume every missing-bean case is fully explained by `/actuator/conditions` alone.

## 7. Distinguishing Four Common States

| Module detected? | Bean exists in context? | Interpretation and Next Checks |
| --- | --- | --- |
| **Yes** | **Yes** | Both discovery layers align with expectations; proceed to verify observability behavior. |
| **Yes** | **No** | Focus on `@Component`/`@Service`, `@Bean`, component scan, `@Profile`, conditions, bean creation errors, or the tested context. |
| **No** | **Yes** | Check root package, `@Modulithic`, detection strategy, and module structure; the bean may sit outside recognized application modules. |
| **No** | **No** | Check both code structure and scan/dependency configuration; you may be running the wrong artifact/profile. |

Examples:

1. `InventoryListener` sits in `com.example.shop.inventory` so it is analyzed as a type belonging to module `inventory`, yet it carries `@Profile("warehouse")` while the active profile is only `local`. The module can still appear in the graph while the listener bean is absent from the context.
2. An `ExternalClient` bean declared via `@Bean` in an external library's auto-configuration lives in `ApplicationContext`, yet does not necessarily correspond to a business application module.
3. A developer moves `ShopApplication` down into `com.example.shop.bootstrap`. The `order` and `inventory` packages may then fall outside the root package used by default by Spring Modulith and component scanning. Either fix the root package placement or configure each mechanism explicitly.

## 8. When Observability Is Enabled, Yet Module Spans Are Missing

Finding that "the module is detected and the bean exists" is an **important prerequisite**, but not sufficient to produce distributed traces. Spring Modulith typically instruments calls passing through **supported entry points of an application module's API**, creating corresponding Micrometer observations/spans when tracing is configured. If no real flow has executed or instrumentation does not cover the call site, there will be no spans to display.

Layered verification process:

1. **Module model:** Does `ApplicationModules.of(...)` detect the expected modules? Does `/actuator/modulith` show the same module list?
2. **Bean registry:** Do `/actuator/beans` or integration tests include the Spring components acting as module entry points?
3. **Runtime dependencies:** Are `spring-modulith-starter-insight` and related libraries on `runtimeClasspath`? Are the Spring Boot/Spring Modulith versions compatible?
4. **Execution path:** Did execution actually pass through an instrumented module bean/API, or did it call an internal method directly without going through a proxy?
5. **Tracing setup:** Are Micrometer Tracing, bridge, exporter, and backend configured? Did sampling retain that transaction?
6. **Context propagation:** If `@Async`, a task executor, or an async event listener is involved, is trace context propagated properly across thread boundaries?

Illustrative diagram:

```mermaid
flowchart TD
    A["Module span missing from trace"] --> B{"Does the module exist in the graph?"}
    B -- "No" --> C["Check root package and module detection"]
    B -- "Yes" --> D{"Is the entrypoint bean in the context?"}
    D -- "No" --> E["Check scan, profile, conditions, and context"]
    D -- "Yes" --> F{"Does the call execute through the instrumented point?"}
    F -- "No" --> G["Run a real flow through the module API"]
    F -- "Yes" --> H["Check tracing exporter, sampling, propagation"]
```

**Never use an absent trace to conclude that a module or bean does not exist.** Traces reflect instrumented, sampled, and successfully exported calls; that is operational data with a different scope from static architecture and the bean registry.

Similarly, the `module.events.published` meter counts **instrumented domain event publications**; it does not prove an event listener succeeded. To confirm listener execution, test business outcomes, inspect publication status if using a registry, and check appropriate metrics/traces.

## 9. Diagnosing Specific Errors

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| `/actuator/modulith` returns `404` | Endpoint not exposed/enabled, wrong path/port, missing runtime dependency | Check `/actuator`, management config, starter, auto-configuration logs |
| `/actuator/beans` returns `403` | Access denied by permissions | Check Spring Security and Actuator authorization |
| `ApplicationModules.of(...)` test only finds `order` | Incorrect package structure or detection strategy | Check application class package, `@Modulithic`, and `spring.modulith.detection-strategy` |
| `inventory` exists, but `InventoryListener` bean is missing | Not component scanned, profile/conditional mismatch, missing bean annotation | Check `@Component`, component scan, active profiles, and context |
| `OrderService` is in context, but `order` module is missing | Bean registered outside the package scope Modulith analyzes | Check root package and additional module packages configuration |
| Runtime bean list differs between local and test | Different profile/test slice/mock/conditional | Compare environments and context setup between the two |
| Module bean is created, yet no spans appear | Instrumented entry point not reached, tracing incomplete, trace dropped by sampler | Trigger a real flow, inspect tracer/exporter and spans |
| Modules exist, yet dependency graph reports a cycle | Cross-module code has circular references, including via API/types | Run `modules.verify()`, trace dependency edges, and refactor |

One easily overlooked mistake: tests using `@WebMvcTest`, `@DataJpaTest`, or other *test slices* load only part of the context. Compared to the full application, the bean list may omit beans by slice design. To verify full application wiring, use `@SpringBootTest` with an appropriate profile or inspect a live running instance.

## 10. Complete Verification Workflow

A team that has just added `spring-modulith-starter-insight` can follow these steps:

| Step | Action | PASS Criteria |
| --- | --- | --- |
| 1 | Check build dependencies and startup | Insight starter is on runtime classpath; application starts with valid config |
| 2 | Run `ApplicationModules.of(ShopApplication.class)` test | Exactly `order`, `payment`, `inventory` appear and `verify()` reports no violations |
| 3 | Print `getSpringBeans()` | Key business components appear under their expected modules |
| 4 | Check `@SpringBootTest` / `ApplicationContext` | Beans required by the business flow are actually registered |
| 5 | Call `/actuator/modulith` and `/actuator/beans` | Module model and beans on the live instance are explainable with no unexpected gaps |
| 6 | Invoke a business API and publish an appropriate event | Observe event metrics/traces if configured; business tests confirm listener completion |
| 7 | Compare results across environments | Account for differences due to profiles, scopes, sampling, and deployed versions |

In pull requests, you can save test/module graph outputs as verification evidence. Avoid posting raw `/actuator/beans` dumps to public reports, as they may expose internal application structure and dependencies.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "The module appears in `/actuator/modulith`, so all of its beans are initialized." | The module graph is an architectural model; check the context to confirm runtime beans, and distinguish definitions from lazy instances. |
| "A bean is not in `getSpringBeans()`, so Spring does not manage it." | Spring Modulith has an architectural analysis scope, whereas Spring registers auto-configuration and factory beans from many sources. |
| "The bean count from Modulith must equal the bean count in `/actuator/beans`." | The two lists have different scopes and counting units. |
| "Seeing no spans means component scanning is broken." | Check instrumentation, actual execution flow, exporter, sampling, and propagation. |
| "`/actuator/beans` returning 404 means the bean registry is empty." | The endpoint may simply be disabled/unexposed or served under a different management URL. |
| "Having `ObservationRegistry` guarantees traces are sent to the backend." | The registry is one observability component; you still need tracer/bridge/exporter and backend setup. |
| "`modules.verify()` PASS means every business bean is present." | Verification checks architectural rules in the module model; it does not replace bean context integration tests. |

## 12. Hands-On Exercise and Checklist

Practice on the sample application with two modules `order` and `inventory`. Intentionally add `@Profile("warehouse")` to the listener in `inventory`, enable only the `local` profile, and predict the results:

1. `ApplicationModules.of(ShopApplication.class)` can still detect the `inventory` module and the listener type belonging to it.
2. The `ApplicationContext` under the `local` profile lacks `InventoryListener` because the profile does not match.
3. If you rely solely on `/actuator/modulith`, you will miss why events are not handled. Inspect beans/context/conditions or profile config as well.
4. Once you enable the right profile and runtime prerequisites, run an integration test proving the listener executes and produces the expected business outcome.

Checklist:

- [ ] Can distinguish static module detection from Spring bean registration.
- [ ] Can print the list of modules and Spring bean types recognized by Modulith.
- [ ] Can run `modules.verify()` and understand the meaning/limits of its result.
- [ ] Can use `ApplicationContext.getBeanNamesForType(...)` to confirm business beans in the context.
- [ ] Can query `/actuator/modulith`, `/actuator/beans`, and `/actuator/conditions` with valid config/permissions.
- [ ] Can explain at least two scenarios: "module exists but bean is missing" and "bean exists but module is missing".
- [ ] Only conclude tracing works when a real flow and proper export config produce traces; never infer it from the module graph.

## References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): `ApplicationModules`, module detection, and listing Spring components.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, `/actuator/modulith`, event metrics, and observability.
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): `getSpringBeans()` and module model APIs.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): `beans`, `conditions`, exposure, and securing endpoints.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Tracing, sampling, and exporting to backends.
