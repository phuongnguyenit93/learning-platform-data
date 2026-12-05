# Dependencies from Configuration Properties

In Spring Modulith, a module can depend on another module through a Spring bean, an application event, or a configuration properties type exposed by that module. The last case is easy to overlook because a `@ConfigurationProperties` class is often thought of simply as an object holding configuration values. When one module injects this type from another module, it is referencing a typed contract belonging to the owning module; Spring Modulith recognizes that reference as a bean dependency.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, identifying dependencies from configuration properties helps the architectural model accurately reflect which modules must be present for a module to operate. Distinguish a dependency on a configuration properties bean from reading a string property key via `application.yml`, `@Value`, or `Environment`: a string-based key carries no type information and does not by itself identify its owning module.

## 1. Configuration properties can be part of a module contract

Spring Boot allows grouping related configuration settings into a class or record annotated with `@ConfigurationProperties`. Once that type is registered as a bean, other components can inject it like regular Spring beans.

Suppose the `inventory` module exposes a group of configuration settings for an inventory integration client:

```java
package com.acme.shop.inventory.configuration;

import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "shop.inventory.client")
public record InventoryClientProperties(
    URI baseUrl,
    Duration timeout
) {}
```

The values are bound from `application.yml`:

```yaml
shop:
  inventory:
    client:
      base-url: https://inventory.internal.example
      timeout: 3s
```

`InventoryClientProperties` is a Java type with a specific package and module owner. The prefix `shop.inventory.client` defines the namespace of the configuration keys; the package `com.acme.shop.inventory.configuration` determines that the type belongs to the `inventory` module in the Spring Modulith model.

If another module uses this type, the dependency follows the type reference. Spring Modulith recognizes `@ConfigurationProperties` classes as Spring beans when analyzing component dependencies. Consequently, a dependency arising from constructor or field injection of a configuration properties type is counted in the module relationships.

## 2. Registering a configuration properties bean

For Spring Boot to bind and register `InventoryClientProperties`, you can use configuration properties scanning on the application class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class ShopApplication {
}
```

`@ConfigurationPropertiesScan` scans types annotated with `@ConfigurationProperties` beneath the root package according to Spring Boot's scanning scope. If you want to register specific types explicitly, you can use `@EnableConfigurationProperties`:

```java
package com.acme.shop.inventory;

import com.acme.shop.inventory.configuration.InventoryClientProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InventoryClientProperties.class)
class InventoryConfiguration {
}
```

Both approaches serve bean registration in Spring Boot. Spring Modulith does not need to read actual values from `application.yml` to infer dependencies; it analyzes the used type and the package that owns that type.

## 3. Exposing configuration properties through the module's API

Subpackages of a module are internal by default. If `orders` needs to use `InventoryClientProperties`, the `inventory` module must expose that type via its root package or a named interface.

For example, mark the `configuration` package as a named interface:

```java
@org.springframework.modulith.NamedInterface("configuration")
package com.acme.shop.inventory.configuration;
```

Then the `orders` module permits depending only on this named interface in `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::configuration"
)
package com.acme.shop.orders;
```

The expression `inventory::configuration` consists of two parts:

- `inventory`: logical identifier of the module providing the type.
- `configuration`: name of the named interface exposed by that module.

This declaration makes clear that `orders` is permitted to use the exposed configuration contract of `inventory`. If you do not want to expose configuration properties to other modules, keep the class in an internal package and design an appropriate business API so consumers do not have to depend on internal configuration.

## 4. A dependency is formed when a module injects a properties type

Suppose `OrderPlacement` in the `orders` module receives `InventoryClientProperties` via its constructor:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.configuration.InventoryClientProperties;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacement {

    private final InventoryClientProperties inventoryProperties;

    public OrderPlacement(InventoryClientProperties inventoryProperties) {
        this.inventoryProperties = inventoryProperties;
    }

    public String inventoryEndpoint() {
        return inventoryProperties.baseUrl().toString();
    }
}
```

The resulting module relationship is:

```text
orders  ───────>  inventory::configuration
```

`orders` requires the `inventory` module so Spring can provide the `InventoryClientProperties` bean. Spring Modulith detects this dependency as a component/bean dependency, in the same category as dependencies arising from injecting another Spring service or component. `DependencyType` does not have a separate constant named `CONFIGURATION_PROPERTIES`; the dependency type is represented by `USES_COMPONENT`.

This also means a configuration properties type placed in an internal package of `inventory` is still an invalid internal dependency if `orders` references it directly. Having the type registered as a bean does not automatically make that package a public API.

## 5. Distinguishing bean dependencies from reading raw property keys

Not every time a module reads a property does it create a dependency on another module. Distinguish these two cases:

| Usage | References a type from another module? | Recognized module relationship |
|---|---:|---|
| Inject `InventoryClientProperties` from module `inventory` | Yes | Has component/bean dependency on `inventory` |
| Inject a `@ConfigurationProperties` type belonging to the current module itself | No | Does not create a dependency on another module just because it is configuration properties |
| Read `@Value("${shop.inventory.client.base-url}")` | No | Module owner cannot be inferred from a string key |
| Call `environment.getProperty("shop.inventory.client.base-url")` | No | Module owner cannot be inferred from a string key |
| Having key `shop.inventory.client.base-url` in `application.yml` | No | Configuration file does not itself create dependency edges between modules |

For example, the following snippet only references a string key:

```java
@Value("${shop.inventory.client.base-url}")
private URI inventoryBaseUrl;
```

The prefix name may suggest the value relates to inventory, but Spring Modulith cannot determine module ownership solely from that string in a type-based dependency graph. If you want the dependency to be explicitly represented and checked, use a public type owned by the owning module or an appropriate business contract.

## 6. Checking dependencies in ApplicationModules

You can build the model and check its structure with `ApplicationModules.verify()`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If `orders` injects a properties type in an internal package of `inventory`, verification can report a module API access violation. Once that package is exposed via `NamedInterface` and the dependency is allowed, verification accepts the relationship.

To inspect component dependencies specifically, you can query the model:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule orders = modules.getModuleByName("orders").orElseThrow();

orders.getDirectDependencies(modules, DependencyType.USES_COMPONENT)
    .uniqueModules()
    .forEach(module -> System.out.println(module.getIdentifier()));
```

`getDirectDependencies(..., DependencyType.USES_COMPONENT)` returns the direct component dependencies of `orders`. `uniqueModules()` lists each target module once, even if multiple beans or multiple properties types in the same module are used.

You can add an assertion to guard an expected dependency:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;

class ConfigurationPropertiesDependencyTests {

    @Test
    void ordersDependsOnInventoryConfiguration() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules.getModuleByName("orders").orElseThrow();
        ApplicationModule inventory = modules.getModuleByName("inventory").orElseThrow();

        assertThat(orders.getDirectDependencies(modules, DependencyType.USES_COMPONENT)
            .contains(inventory)).isTrue();
    }
}
```

This test confirms that the direct relationship appears in the model. It does not replace `verify()`, because `verify()` also checks whether the dependency complies with API packages, named interfaces, and `allowedDependencies`.

## 7. Impact on module integration tests

Module integration tests typically bootstrap the module under test along with required dependencies depending on the bootstrap mode. If a bean in `orders` injects `InventoryClientProperties` from `inventory`, the `inventory` module is a dependency that needs to be bootstrapped when running tests in a mode that includes direct dependencies.

For example:

```java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(bootstrapMode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderModuleIntegrationTests {
    // Tests for the orders module.
}
```

If using the mode that bootstraps only the current module (`STANDALONE`), Spring may not create beans belonging to `inventory`; in that case, constructor injection can fail unless an appropriate mock or test configuration is provided. Do not mechanically widen the test slice if the dependency only exists because the consumer is reading another module's internal configuration. Consider whether that configuration properties type truly needs to be an inter-module contract or whether the consumer should own its own configuration.

## 8. Designing ownership for configuration properties

Do not expose every `@ConfigurationProperties` class just because Spring registers it as a bean. Determine who owns the meaning of the keys and who needs to use them.

| Situation | Appropriate organization |
|---|---|
| Properties only configure `inventory` internally | Place the class in an internal package of `inventory`; do not let other modules inject it |
| Multiple modules need an intentionally shared configuration contract | Place the type in an explicitly exposed API/named interface package |
| `orders` needs endpoint configuration for a client owned by `orders` | Place `OrdersInventoryClientProperties` in the `orders` module; do not depend on `inventory`'s internal configuration |
| A value is a business result or runtime state of another module | Use an API or event instead of sharing configuration properties |
| Multiple modules simply need the same shared constants or configuration types | Consider a configuration/shared module with clear ownership and API, avoiding boundary-less utility packages |

Configuration properties describe deployment configuration and are not always a business contract. If `orders` only needs to know a URL to call an external service, a configuration class belonging to `orders` is usually more suitable. If `orders` needs configuration owned by `inventory` and that module intentionally exposes it, a dependency on the properties type can be a sound architectural decision.

## 9. Common misconceptions

- **"Configuration properties are just data so they don't create dependencies."** When the type is registered as a Spring bean and another module references it, Spring Modulith treats it as a bean/component dependency.
- **"Having the module's prefix already creates a dependency."** A prefix is a configuration namespace; a module dependency is inferred from the referenced type/package, not from string key names.
- **"`@ConfigurationProperties` automatically exposes the class."** The class still obeys the package and named interface boundaries of its owning module.
- **"There is a `DependencyType.CONFIGURATION_PROPERTIES`."** This dependency is represented under `USES_COMPONENT`, not as a separate enum constant.
- **"Registering with `@ConfigurationPropertiesScan` is enough for other modules to use it."** Scanning registers beans; architectural access rights still depend on API packages and `allowedDependencies` rules.
- **"Internal properties can be used because Spring can inject them."** Spring's ability to inject a bean does not mean the dependency is valid under Spring Modulith boundaries.
- **"`verify()` checks whether configuration values are valid."** Verification checks module structure and dependencies; validating configuration values belongs to Spring Boot validation and application configuration testing.

## 10. Process for reviewing dependencies from configuration properties

When you see a module depending on a configuration properties type of another module, perform these steps:

1. **Locate the injected type.** Identify the `@ConfigurationProperties` class/record and its declaring package.
2. **Identify the module owner.** Use the base package and `ApplicationModules` to confirm which module owns the type.
3. **Confirm bean registration.** Check `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties` registering the type.
4. **Examine the sharing purpose.** Determine whether the type is a public contract, internal configuration, or configuration the consumer should own itself.
5. **Expose intentionally if needed.** Place the type in the root package or an appropriate named interface.
6. **Restrict dependencies.** Use `allowedDependencies` so the consumer is only permitted to use the necessary module/interface.
7. **Verify the model.** Check `USES_COMPONENT` dependencies and run `ApplicationModules.verify()`.
8. **Test bootstrapping.** Run module integration tests in the appropriate bootstrap mode, confirming the bean and bound values work properly.

## Conclusion

A configuration properties type can become part of a required interface when another module injects it as a Spring bean. Spring Modulith recognizes this reference as a bean/component dependency (`USES_COMPONENT`), so the package of the properties type must be properly exposed and the dependency must comply with `allowedDependencies`. Prefixes or raw property keys in `@Value`, `Environment`, or `application.yml` do not themselves create dependency edges to a module owner. Distinguish internal configuration from shared contracts, verify bean registration, and use `ApplicationModules.verify()` alongside module tests to protect boundaries.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — DependencyType API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Modulith 0.1 M1 release notes — Configuration properties dependencies](https://github.com/spring-projects/spring-modulith/discussions/50)
