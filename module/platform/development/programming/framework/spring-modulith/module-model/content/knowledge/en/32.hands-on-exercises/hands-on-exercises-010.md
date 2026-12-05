# Enabling Runtime Verification in a Sample Application

In earlier exercises, we used `ApplicationModules.verify()` inside an architecture test. This hands-on exercise brings the same module verification into **Spring Boot application startup**. When runtime verification is enabled, Spring Modulith checks the application module arrangement at startup and aborts startup if architectural violations are detected.

We will practice with two modules, `orders` and `catalog`: first intentionally creating a dependency on an internal package to watch startup fail; then switching the consumer to the public API and restarting.

## 1. Objectives and Prerequisites

After this exercise, you will be able to:

- Add `spring-modulith-runtime` to the runtime classpath.
- Enable the `spring.modulith.runtime.verification-enabled` property.
- Recognize when and how the runtime verifier handles detected violations.
- Fix an invalid dependency by using the owning module's public API.
- Distinguish runtime verification from architecture tests run in test suites.

Assume the application has its startup class at `com.example.shop.ShopApplication` and the following package tree:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       └── ProductVisibilityPolicy.java
└── orders
    └── internal
        └── OrderService.java
```

The direct subpackages `catalog` and `orders` are recognized by Spring Modulith as application modules under the default `direct-subpackages` strategy.

## 2. Adding Runtime Support

Runtime verification requires the `org.springframework.modulith:spring-modulith-runtime` artifact on the runtime classpath. If the project already uses `spring-modulith-starter-core`, this runtime artifact is already pulled in transitively by the starter; check your current setup before adding duplicate dependencies.

With Gradle, if the runtime artifact is not yet present:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-runtime")
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
```

Let the Spring Modulith BOM or your project's dependency management choose a compatible version. Do not pick a version different from the other Spring Modulith artifacts in use.

When `spring-modulith-runtime` is present, Spring Boot auto-configuration registers runtime components such as `ApplicationModulesRuntime`, `SpringBootApplicationRuntime`, and `RuntimeApplicationModuleVerifier`. The runtime verifier only executes module checks when `spring.modulith.runtime.verification-enabled` is set to `true`.

## 3. Enabling Runtime Verification

In `src/main/resources/application.properties`, add:

```properties
spring.modulith.runtime.verification-enabled=true
```

Or using YAML:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

This property defaults to `false`. Therefore, adding `spring-modulith-runtime` without enabling the property will not automatically run module verification at startup.

If you want to toggle it per environment, you can place the property in a profile file such as `application-architecture-check.properties`, and activate that profile when running the app. In this exercise, we enable it directly to observe the outcome easily.

## 4. Introducing an Intentional Violation

To observe the runtime verifier in action, create a reference from `orders` to an internal package of `catalog`.

Create `ProductVisibilityPolicy.java` in `catalog/internal`:

```java
package com.example.shop.catalog.internal;

public final class ProductVisibilityPolicy {

    private ProductVisibilityPolicy() {
    }

    public static boolean isVisible(String sku) {
        return sku != null && !sku.isBlank();
    }
}
```

Then directly reference the internal type from `OrderService`:

```java
package com.example.shop.orders.internal;

import com.example.shop.catalog.internal.ProductVisibilityPolicy;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    public boolean canPlaceOrder(String sku) {
        return ProductVisibilityPolicy.isVisible(sku);
    }
}
```

`ProductVisibilityPolicy` is declared `public`, so the Java compiler accepts the import. However, the class resides in `catalog.internal`, which is an internal package of the closed module `catalog`. Referencing this type from `orders` violates Spring Modulith's module rules.

## 5. Starting the Application and Observing the Output

Run the application with runtime verification enabled:

```powershell
./gradlew bootRun
```

On Windows you can use:

```powershell
.\gradlew.bat bootRun
```

With Maven:

```powershell
mvn spring-boot:run
```

As Spring Boot initializes singleton beans and the runtime verifier checks the application module arrangement, Spring Modulith detects the dependency from `orders` to `catalog.internal`. The application fails to complete startup; the error message contains violation details identifying the source module and the internal type being referenced.

Expected outcome:

| Item | Result |
|---|---|
| Runtime artifact on classpath | Yes |
| `spring.modulith.runtime.verification-enabled` | `true` |
| `orders` references `catalog.internal.ProductVisibilityPolicy` | Violation |
| Application completes startup | No |

Exact wording may vary by version and how Spring Boot presents bean initialization failures. Read the violation reported by Spring Modulith rather than looking only at the final line of the stack trace.

## 6. Fixing the Dependency Using a Public API

The `catalog` module should decide which functionality is legitimately exposed externally. Instead of exposing the internal policy, create a contract in the base package.

Create `ProductCatalog.java` in `com.example.shop.catalog`:

```java
package com.example.shop.catalog;

public interface ProductCatalog {

    boolean isAvailableForSale(String sku);
}
```

Create the implementation in `catalog/internal`:

```java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
class DefaultProductCatalog implements ProductCatalog {

    @Override
    public boolean isAvailableForSale(String sku) {
        return ProductVisibilityPolicy.isVisible(sku);
    }
}
```

`ProductVisibilityPolicy` remains an internal detail. Only `DefaultProductCatalog` uses it inside the owning module.

Update `OrderService` to inject the public contract:

```java
package com.example.shop.orders.internal;

import com.example.shop.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ProductCatalog productCatalog;

    public OrderService(ProductCatalog productCatalog) {
        this.productCatalog = productCatalog;
    }

    public boolean canPlaceOrder(String sku) {
        return productCatalog.isAvailableForSale(sku);
    }
}
```

`orders`'s dependency now points to `ProductCatalog` in `catalog`'s base package. The internal implementation is injected by Spring through the interface; the consumer does not need to import or know about `ProductVisibilityPolicy`.

## 7. Restarting and Confirming Success

Keep the runtime dependency and `verification-enabled=true` enabled, then restart the application:

```powershell
./gradlew bootRun
```

Now that the internal dependency has been replaced with the public API, the runtime verifier no longer finds this package-boundary violation. Assuming no other architectural violations exist, the application starts up cleanly.

Expected outcome:

| Item | Result |
|---|---|
| Runtime artifact on classpath | Yes |
| Runtime verification enabled | Yes |
| `orders` references `catalog.ProductCatalog` | Valid |
| `orders` references `catalog.internal` | Gone |
| Application completes startup | Yes, if no other violations exist |

If the application still halts, read the next violation. There may still be a module cycle, a dependency outside `allowedDependencies`, or another reference to an internal package.

## 8. What Does Runtime Verification Check?

The runtime verifier uses Spring Modulith's application module model and verification rules. Core rules include:

- **No module-level cycles:** dependencies between modules must form a directed acyclic graph.
- **API-only access:** a module must not reference types in internal packages of another closed module.
- **Allowed dependencies:** if a module declares `allowedDependencies`, actual dependencies must belong to that allowlist.

If a project configures additional checks via `VerificationOptions`, those options can be supplied to the runtime verifier through an appropriate bean configuration. This exercise focuses on enabling runtime verification and resolving core module rules.

Runtime verification does not replace business tests, integration tests, database schema checks, or external system health checks. It verifies the application module arrangement at startup time.

## 9. How Runtime Verification Differs from ApplicationModules.verify() in Tests

Both approaches share the same model and architectural rules, but differ in timing and purpose:

| Criterion | `ApplicationModules.verify()` in tests | Runtime verification |
|---|---|---|
| Timing | When tests execute | When the Spring Boot app starts up |
| Activation | Called directly in test code | Add `spring-modulith-runtime` and enable the property |
| Outcome on violation | Test fails | Application fails to complete startup |
| Purpose | Catch errors early during development/CI | Safeguard the app in actual runtime environments |
| Scope | Model built from test classpath | Model built from production runtime classpath and configuration |

Keep architecture tests in CI for early feedback. Runtime verification adds an extra safeguard when the application boots in a deployment environment.

## 10. Notes on Custom Module Detection

If the application uses a custom `ApplicationModuleDetectionStrategy` or module detection metadata declared only in test sources, the runtime verifier will not automatically see that test-only configuration.

Customizations needed at runtime must live in production sources and production configuration. For example:

- The `ApplicationModuleDetectionStrategy` implementation resides in `src/main/java`.
- The `spring.modulith.detection-strategy` property resides in `src/main/resources/application.properties` or the matching production environment config.
- Package metadata such as `@ApplicationModule` is compiled with the application.

If tests and runtime detect modules using two different strategies, the two environments may build different models. Keep module detection configuration consistent between tests and production.

## 11. Troubleshooting When Runtime Verification Does Not Run

| Symptom | Cause to check | Resolution |
|---|---|---|
| Application starts despite violating dependency | Property not enabled or not loaded | Check `spring.modulith.runtime.verification-enabled=true` in effective configuration |
| No runtime verifier present | `spring-modulith-runtime` missing from runtime classpath | Add `runtimeOnly`/Maven runtime dependency or check whether starter already pulls it in |
| Tests detect different modules than runtime | Custom detection strategy exists only in test sources | Move required customizations into production sources |
| Startup halts with a module cycle | Dependency graph contains a cycle | Trace the edges and change dependency direction or event contracts |
| Startup halts on internal package access | Module references a type in an internal subpackage | Use the base package API or a named interface |
| Startup halts on disallowed dependency | `allowedDependencies` does not include target module/interface | Redesign dependency direction or intentionally update allowlist |

To temporarily disable checks in a specific environment, you can set the property to `false`; however, keep an environment or pipeline where verification stays enabled so violations do not go unnoticed over time.

## 12. Self-Check Exercise

Apply the following changes to the sample application:

1. Add `spring-modulith-runtime` to the runtime classpath if not already present.
2. Enable `spring.modulith.runtime.verification-enabled=true`.
3. Create a reference from `orders` to a `public` class in `catalog.internal`.
4. Start the application and record the source module, target module, and violation reason.
5. Create a public API in `catalog`'s base package or a named interface.
6. Switch `orders` to use that API.
7. Restart and confirm the application completes startup.
8. Introduce a dependency cycle or `allowedDependencies` violation, observe the runtime verifier catching it, then fix it.
9. Keep an `ApplicationModules.verify()` test to enforce the same rules in CI.

Completion checklist:

- [ ] Runtime artifact is on the runtime classpath.
- [ ] Verification property is enabled in application configuration.
- [ ] Application aborts startup when the violation is reproduced.
- [ ] Invalid dependency is replaced with a public API.
- [ ] Application starts successfully after the fix.
- [ ] Architecture test remains active in CI.

Runtime verification turns the application module arrangement into a startup precondition. Whenever package structures or dependencies change in a way that breaks boundaries, the application catches the issue immediately at startup instead of continuing to run as a modular monolith with broken boundaries.

References: [Spring Modulith 2.2.0 – Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html), [Spring Modulith 2.2.0 – Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html#configuration-properties), [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html).
