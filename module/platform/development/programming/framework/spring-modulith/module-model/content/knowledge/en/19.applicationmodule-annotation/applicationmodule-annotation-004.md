# `systemName` at the Application Level

A Spring Boot application can contain multiple application modules such as `inventory`, `order`, and `payment`. When Spring Modulith generates documentation describing those modules, readers need to know which system the modules belong to. The `systemName` attribute of `@Modulithic` provides the logical name of the entire application to be used in the generated documentation.

`systemName` is declared at the Spring Boot application class level, not on the `package-info.java` of individual modules. It describes the application's identity in architectural documentation; it does not rename packages, application modules, or the running process name.

## 1. Why Is a System Name Needed at the Application Level?

Spring Modulith builds its model from the package structure and module declarations. For example, an e-commerce application might consist of:

~~~text
com.acme.shop
├── ShopApplication.java
├── inventory
├── order
├── payment
└── shipping
~~~

These modules belong to the same application. When architectural documentation is generated, an understandable system name helps readers recognize the scope of the documentation, especially when an organization has multiple applications or multiple modular monoliths.

An application package name like `com.acme.shop` is useful for Java and for identifying the root package. However, a package name is not always the friendly name a team wants to display in documentation. `systemName` lets you provide a dedicated logical name, such as `Shop Platform`.

This attribute is descriptive. It does not replace operational configuration or technical identifiers used by other parts of the system.

## 2. Declaring `systemName` with `@Modulithic`

Place `@Modulithic` on the main application class, alongside `@SpringBootApplication`:

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(systemName = "Shop Platform")
@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

In this example:

- `ShopApplication` is the root application class that Spring Modulith uses to build the model.
- `@Modulithic` declares application-wide customizations.
- `systemName = "Shop Platform"` provides the logical name used in generated documentation.
- `@SpringBootApplication` continues to handle Spring Boot application configuration and startup.

`@Modulithic` can be used alongside `@SpringBootApplication`; the two annotations have distinct responsibilities. One describes how Spring Modulith organizes the application, while the other configures the Spring Boot application.

If `systemName` is not declared, the attribute's default value is an empty string. Therefore, if the documentation needs a clear system name, declare a meaningful value directly on the application class.

## 3. `systemName` Belongs to the Entire Application

Suppose `ShopApplication` is the entry point of an application with four modules:

~~~text
Shop Platform
│
├── inventory
├── order
├── payment
└── shipping
~~~

`systemName` is set once on the application class. The modules still keep their own names and packages:

| Component | Example | Scope |
| --- | --- | --- |
| System name | `Shop Platform` | Entire application |
| Application module | `inventory` | One module within the application |
| Base package | `com.acme.shop.inventory` | Root package of the module |
| Module display name | Dedicated display name of the module if configured | One module |

There is no need to repeat the same `systemName` on each module. `@ApplicationModule` is used to describe an individual application module, whereas `@Modulithic` configures the Modulith model at the application level.

For example, the module declaration can still live in `package-info.java` of the `inventory` package:

~~~java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory"
)
package com.acme.shop.inventory;
~~~

The system name is `Shop Platform`; the module's display name is `Inventory`. The two values answer two different questions: which application the documentation is about, and which specific functional area is being described.

## 4. `systemName` Is Used for Generated Documentation

Spring Modulith supports generating documentation from the application module model. You can initialize the model with `ApplicationModules` and use `Documenter` to generate module canvases:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentation {

    void generate() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        new Documenter(modules).writeModuleCanvases();
    }
}
~~~

`ApplicationModules.of(ShopApplication.class)` reads the Modulith configuration on the application class and builds the module model. The system name declared with `systemName` serves as logical information so generated documentation can identify the application.

The `ApplicationModules` API also provides `getSystemName()` to read the system name if declared:

~~~java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.getSystemName().ifPresent(name ->
        System.out.println("System: " + name)
);
~~~

The return value is `Optional<String>` because `systemName` may not be declared. You can use this lookup in internal tooling or custom documentation steps when you need the system name from the Modulith model.

`systemName` is descriptive metadata. It does not create modules automatically, does not change the dependency graph, and does not replace architectural verification with `ApplicationModules.verify()`.

## 5. Distinguishing `systemName` from Other Configuration Names

A Spring Boot application can have multiple name values. They have different purposes and configuration locations:

| Value | Example | Purpose |
| --- | --- | --- |
| `@Modulithic(systemName = ...)` | `Shop Platform` | Logical name of the application in Spring Modulith documentation |
| `spring.application.name` | `shop-service` | Application name in the Spring configuration and integration ecosystem |
| Root package | `com.acme.shop` | Package scope for default module detection |
| Module name | `inventory` | Identifier of an application module in the model |
| `@ApplicationModule(displayName = ...)` | `Inventory` | Display name of a module |
| Artifact or project name | `shop-app` | Build artifact or project identifier |

These values can be the same if the team wishes, but they are not automatically synonymous and do not stay in sync automatically. Changing `systemName` does not change `spring.application.name`, the artifact name, or package names.

For example, the following configuration can still use a technical name for the operational environment and a friendly name for documentation:

~~~yaml
spring:
  application:
    name: shop-service
~~~

~~~java
@Modulithic(systemName = "Shop Platform")
@SpringBootApplication
public class ShopApplication {
    // ...
}
~~~

In this case, `shop-service` continues to be the application name in Spring configuration, while `Shop Platform` is the Spring Modulith logical name used for documentation.

## 6. Choosing a Meaningful `systemName`

Because this name serves documentation readers, choose a name that architects, developers, and operators all recognize.

Some useful guidelines:

- Use the product or system name that the organization uses consistently.
- Avoid long package names if they are hard to read for non-Java readers.
- Avoid putting deployment versions such as `v2.7.4` into the system name unless the version is part of the system's identity.
- Keep the name stable across environments if the environments are deployments of the same system.
- If two independent applications have separate documentation, each should have its own logical name to avoid confusion.

Examples:

| Name | Remarks |
| --- | --- |
| `Shop Platform` | Easy to read, suitable for product documentation |
| `Customer Portal` | Suitable if the application represents the customer portal |
| `com.acme.shop` | Accurate as a package, but less friendly in documentation |
| `shop-prod-01` | Carries environment details, usually unsuitable as a stable logical name |

The specific name depends on how the organization refers to the system. What matters is using a consistent name and not confusing it with a module name.

## 7. Other Application-Level Customizations in `@Modulithic`

`systemName` is one of the customizations provided by `@Modulithic`. Other attributes serve their own purposes:

| Attribute | Purpose |
| --- | --- |
| `systemName` | Logical name of the application used in documentation |
| `sharedModules` | Declares modules treated as shared and always included in module integration test bootstrapping |
| `additionalPackages` | Adds root packages for Spring Modulith to detect application modules |
| `useFullyQualifiedModuleNames` | Opts into package-based fully qualified module names instead of the default local module names |

For example, if the application has shared modules that must always be included in module integration test bootstrapping, you can declare:

~~~java
@Modulithic(
    systemName = "Shop Platform",
    sharedModules = { "shared", "configuration" }
)
@SpringBootApplication
public class ShopApplication {
    // ...
}
~~~

In this example, `systemName` remains solely the system name for documentation. `sharedModules` controls a different aspect of running module tests. Do not add a module name to `sharedModules` just because you want it to appear in documentation.

If the application has modules residing under multiple root packages, `additionalPackages` can add those root packages for module detection:

~~~java
@Modulithic(
    systemName = "Shop Platform",
    additionalPackages = {
        "com.acme.shop",
        "com.acme.fulfillment"
    }
)
@SpringBootApplication
public class ShopApplication {
    // ...
}
~~~

In this case, `systemName` still describes the overall Modulith application. The additional packages affect the module detection scope; they do not create a separate `systemName` per root package.

## 8. Verifying the `systemName` Configuration

You can verify the configuration across two layers:

**Verify metadata in the Modulith model**

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithConfigurationTests {

    @Test
    void exposesConfiguredSystemName() {
        var modules = ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getSystemName())
                .contains("Shop Platform");
    }
}
~~~

This test confirms that the model built from the application class contains the expected system name. If the name is not declared, `getSystemName()` returns `Optional.empty()`.

**Verify module structure**

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks the architectural rules of the modules, such as dependencies and package boundaries. It does not replace an assertion on the `systemName` value; the two checks serve different purposes.

## 9. Common Misconceptions

**Placing `systemName` on `@ApplicationModule`.** `systemName` is an application-level customization on `@Modulithic`. `@ApplicationModule` describes an individual module.

**Placing the annotation on `package-info.java`.** `@Modulithic` is placed on the Spring Boot application class. `package-info.java` is where metadata for each individual application module is typically declared with `@ApplicationModule`.

**Assuming `systemName` renames modules.** Module names are still determined from the module structure and module metadata. `systemName` describes the whole application in documentation.

**Assuming `systemName` changes `spring.application.name`.** The two attributes have separate purposes. Changing the system name for documentation does not automatically alter Spring Boot configuration.

**Assuming `systemName` affects module detection or dependencies.** It is descriptive information used in documentation; module detection and dependency verification are controlled by package structure and their respective settings.

**Assuming declaring `systemName` replaces architecture tests.** A system name does not confirm that modules are properly partitioned. You still need `ApplicationModules.verify()` to check boundaries and dependencies.

## 10. Checklist for Declaring `systemName`

- [ ] Identify the logical name the team wants displayed in architectural documentation.
- [ ] Place `@Modulithic` on the Spring Boot application class.
- [ ] Declare `systemName` at the application level, not on a module package.
- [ ] Keep module names and module display names within module-level configuration.
- [ ] Distinguish `systemName` from `spring.application.name`, package names, and artifact names.
- [ ] Keep the name stable across environments if they belong to the same system.
- [ ] Generate the Application Module Canvas to inspect the resulting documentation.
- [ ] Optionally verify the metadata with `ApplicationModules.getSystemName()`.
- [ ] Continue verifying structure with `ApplicationModules.verify()`.

## 11. Conclusion

`systemName` is the logical name of the entire application that Spring Modulith uses in generated documentation. Declare it via `@Modulithic(systemName = "...")` on the Spring Boot application class. This value helps documentation identify the system, while package names, module names, `spring.application.name`, and artifact names continue to serve their own roles.

When you need to verify that the name has been included in the model, use `ApplicationModules.getSystemName()`. When you need to check module boundaries and dependencies, use `ApplicationModules.verify()`. These two steps distinguish descriptive application metadata from architectural rules that must be verified.

## References

- [Spring Modulith — Fundamentals: Customizing the Application Modules Arrangement](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `Modulithic` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — `Modulith` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulith.html)
