# Configuration Properties as a Required Interface

An application module does not only provide APIs to other modules. It also needs inputs to carry out its business logic: inventory thresholds, timeouts, external service addresses, retry policies, or feature flags. In Spring Modulith, the configurations that a module requires from the runtime environment are part of the module's **required interface**.

Spring Boot provides a mechanism to declare and bind these values using `@ConfigurationProperties`. Spring Modulith can recognize the metadata of configuration properties belonging to a module and include them in the Application Module Canvas. As a result, developers and operators can see which configurations a module requires, their meanings, and their corresponding data types.

The key point is that a configuration property represents a requirement toward the configuration environment. It is neither a business API for other modules to call nor does it create a dependency between two application modules on its own.

## 1. Provided Interface and Required Interface

An application module can be viewed from three parts:

| Part | Meaning | Example in the `inventory` module |
| --- | --- | --- |
| Provided interface | Capabilities the module provides to other parties | `InventoryManagement`, `StockReserved` event |
| Internal implementation | Components serving only inside the module | `StockRepository`, `StockReservationService` |
| Required interface | Things the module needs from outside in order to operate | APIs of other modules, events the module listens to, operational configurations |

For example, the `inventory` module provides stock reservation operations. To decide when to emit a low-stock alert, it needs a `restock-threshold`. That threshold is supplied by the deployment environment through configuration.

~~~text
                Deployment environment
             application.yml / env vars
                         |
                         | restock-threshold
                         v
                 +---------------+
                 |   inventory   |
                 |---------------|
                 | Required      |
                 | interface     |
                 |               |
                 | Inventory     |
                 | Properties    |
                 +---------------+
                         |
                         v
                  Inventory rules
                         |
                         v
                 StockShort event
~~~

The module needs configuration to determine its behavior. Actual values may come from YAML files, environment variables, command-line arguments, or another configuration source supported by Spring Boot.

## 2. Why Do Configuration Properties Belong to the Required Interface?

The required interface describes the conditions or services a module needs to fulfill its responsibilities. A module may require:

- A Spring bean provided by another module.
- An application event type to which the module subscribes.
- A group of configuration values supplied by the environment.

Configuration properties fall into the third category. For example, `inventory` needs to know the minimum stock threshold. The module does not decide deployment values on its own; the configuration environment supplies values tailored to each environment.

This separates operational policy from business code. The same module can run in development with a small threshold, in staging with another threshold, and in production with values managed by the operations team.

A dedicated configuration prefix also clarifies ownership. When seeing `acme.shop.inventory.restock-threshold`, readers can immediately tell this configuration belongs to the `inventory` module, rather than being a shared property with unclear ownership.

## 3. Grouping a Module's Configuration with `@ConfigurationProperties`

Do not scatter configuration strings across classes with `@Value` when they describe a cohesive group of settings for a module. Group them into a configuration type with a clear prefix.

For example, create `InventoryProperties.java` in the `inventory` module:

~~~java
package com.acme.shop.inventory.internal.config;

import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "acme.shop.inventory")
@Validated
public record InventoryProperties(

        @Min(1) int restockThreshold,

        @NotNull Duration reservationTimeout,

        boolean enabled
) {
}
~~~

This type groups three related properties:

| Java Property | Configuration Key | Meaning |
| --- | --- | --- |
| `restockThreshold` | `acme.shop.inventory.restock-threshold` | Threshold for evaluating low stock |
| `reservationTimeout` | `acme.shop.inventory.reservation-timeout` | Maximum stock reservation duration |
| `enabled` | `acme.shop.inventory.enabled` | Enables the module to process inventory operations |

`@ConfigurationProperties` declares the prefix and instructs Spring Boot to bind values with that prefix into the object. `@Validated` enables Bean Validation checks when the object is bound; `@Min(1)` and `@NotNull` express configuration constraints. For these constraints to be enforced, the application needs a Jakarta Bean Validation implementation on the classpath.

A record fits configuration groups that are read-only after initialization. Spring Boot supports constructor binding for records. If you use a regular Java class, you can declare properties with getters/setters or use constructor binding as appropriate for your Spring Boot version.

Place the configuration type in an internal package such as `inventory.internal.config` if other modules do not need to reference this bean directly. `@ConfigurationPropertiesScan` can still find types in subpackages of the application package; consuming modules should call `inventory`'s business API instead of injecting `InventoryProperties`.

## 4. Registering Configuration Properties with Spring Boot

Spring Boot needs to know about the `InventoryProperties` type to create the bean and bind values. There are two common ways.

### Using Configuration Properties Scanning

Place `@ConfigurationPropertiesScan` on the application class:

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

By default, scanning starts from the package of the annotated class and traverses down its subpackages. Since `InventoryProperties` lies under `com.acme.shop`, Spring Boot can discover this type.

### Explicit Registration

If you want to register specific configuration types explicitly, use `@EnableConfigurationProperties`:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.inventory.internal.config.InventoryProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InventoryProperties.class)
class InventoryConfiguration {
}
~~~

Choose an approach consistent with how the application organizes configuration. Avoid registering the same type through multiple mechanisms unless there is a clear reason.

## 5. Supplying Values from the Environment

In `application.yml`, the keys can be declared as follows:

~~~yaml
acme:
  shop:
    inventory:
      restock-threshold: 12
      reservation-timeout: 15s
      enabled: true
~~~

Spring Boot supports relaxed binding, so kebab-case property names in configuration are bound to camelCase record components. `Duration` is also converted from duration representations such as `15s`, `2m`, or `1h`.

In containerized environments, the same values can be passed via environment variables:

~~~text
ACME_SHOP_INVENTORY_RESTOCK_THRESHOLD=12
ACME_SHOP_INVENTORY_RESERVATION_TIMEOUT=15s
ACME_SHOP_INVENTORY_ENABLED=true
~~~

Thus, the module keeps its source code unchanged while the deployment environment can adjust values as needed. Sensitive values such as passwords, tokens, or access keys can also be supplied via the deployment platform's secret/configuration mechanism; do not write secrets directly into committed configuration files.

## 6. Using Configuration Inside the Module

Once Spring Boot registers the bean, components inside the module can receive `InventoryProperties` via constructor injection:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.internal.config.InventoryProperties;
import org.springframework.stereotype.Service;

@Service
class StockMonitoringService {

    private final InventoryProperties properties;

    StockMonitoringService(InventoryProperties properties) {
        this.properties = properties;
    }

    boolean shouldRestock(int availableQuantity) {
        return properties.enabled()
                && availableQuantity <= properties.restockThreshold();
    }
}
~~~

Internal components use the configuration to enforce the module's rules. Other modules do not need to obtain `InventoryProperties` to decide for themselves how inventory behaves; if they need that behavior, they should call the business API exposed by `inventory`.

This keeps configuration ownership within the right module. The `order` module can request stock reservation via `InventoryManagement`, but it should not read `InventoryProperties` to interpret stock thresholds or reservation timeouts on its own.

## 7. Required Configuration, Default Values, and Validation

Configuration properties are a contract with the environment, so clearly specify which values are required and which have defaults.

| Case | How to Express | Expected Behavior |
| --- | --- | --- |
| Required value | Constraints such as `@NotNull`, `@Min`, `@NotBlank` | The application should fail to start if the configuration is invalid |
| Value with default | Initialize default values in the configuration type or use an appropriate default mechanism | The module has deterministic behavior when the environment does not override it |
| Environment-dependent value | Supplied via YAML, environment variables, or a config server | The same module can run with different values |
| Interrelated values | Validated using class-level constraints or appropriate validation logic | Ensures properties combine into a valid configuration |

For example, `restockThreshold` must be greater than 0. If the environment omits this value, the default value of primitive `int` is `0`, and the `@Min(1)` constraint causes binding/validation to fail. This is how you turn a configuration requirement into an explicit startup check.

Do not set an arbitrary default for a property whose absence would cause incorrect business behavior. Conversely, do not force operators to declare every single value if the module can provide a safe and meaningful default.

## 8. Spring Modulith Records Configuration in the Application Module Canvas

`ApplicationModules` creates a module model from the codebase. `Documenter` can use this model to generate the Application Module Canvas, which includes a section for configuration belonging to the module.

Example:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentation {

    void generate() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules).writeModuleCanvases();
    }
}
~~~

The canvas for `inventory` may contain entries similar to:

~~~text
Base package
  com.acme.shop.inventory

Configuration properties
  com.acme.shop.inventory.internal.config.InventoryProperties

Properties
  acme.shop.inventory.restock-threshold
    Type: Integer
    Description: Threshold for evaluating low stock
  acme.shop.inventory.reservation-timeout
    Type: Duration
  acme.shop.inventory.enabled
    Type: Boolean
~~~

For Spring Modulith to extract configuration metadata, `spring-boot-configuration-processor` must be used during compilation. Spring Boot's annotation processor reads types annotated with `@ConfigurationProperties` and generates metadata, typically at `META-INF/spring-configuration-metadata.json`. Spring Modulith uses that metadata to present configuration in the canvas.

With Gradle:

~~~groovy
dependencies {
    annotationProcessor "org.springframework.boot:spring-boot-configuration-processor"
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-configuration-processor</artifactId>
    <optional>true</optional>
</dependency>
~~~

The annotation processor serves metadata generation and IDE/documentation support. It is not the runtime binding mechanism. Binding and validation are still handled by Spring Boot.

## 9. Writing Descriptions So Configuration Becomes a Clear Contract

Key names and data types only convey part of the meaning. Write short descriptions for each property so operators understand when to change it.

With a regular Java class, you can use Javadoc on fields so the annotation processor includes descriptions in the metadata:

~~~java
/**
 * Configuration for inventory behavior.
 */
@ConfigurationProperties(prefix = "acme.shop.inventory")
public class InventoryProperties {

    /**
     * Minimum available quantity before a restock signal is raised.
     */
    private int restockThreshold = 12;

    // getters and setters
}
~~~

With a record, component descriptions can be provided via Javadoc `@param` tags at the record level:

~~~java
/**
 * Inventory module configuration.
 *
 * @param restockThreshold Minimum quantity before restock is triggered.
 * @param reservationTimeout Maximum duration of a stock reservation.
 * @param enabled Whether inventory operations are enabled.
 */
@ConfigurationProperties(prefix = "acme.shop.inventory")
public record InventoryProperties(
        int restockThreshold,
        Duration reservationTimeout,
        boolean enabled
) {
}
~~~

Descriptions should explain business meaning, units, valid bounds, and the impact of changing the value. Avoid generic phrases like “inventory configuration” or merely repeating the key name.

## 10. Module Boundaries and Configuration Properties Ownership

Each module should own a prefix and configuration type serving its responsibilities:

~~~text
com.acme.shop
├── inventory
│   └── internal
│       └── config
│           └── InventoryProperties
├── order
│   └── OrderProperties
└── payment
    └── PaymentProperties
~~~

Example:

| Module | Configuration Prefix | Example Property |
| --- | --- | --- |
| `inventory` | `acme.shop.inventory` | `restock-threshold` |
| `order` | `acme.shop.order` | `maximum-items-per-order` |
| `payment` | `acme.shop.payment` | `provider-timeout` |

Do not lump all application properties into one giant `ApplicationProperties` class when they belong to different business capabilities. Doing so blurs ownership and causes configuration changes in one module to affect the structure of others.

Similarly, a module should not import the `payment` module's `PaymentProperties` type to read configuration directly. If the `order` module needs to know whether a payment transaction is accepted, it should use `payment`'s business API. Configuration is an internal detail owned by the module to fulfill that contract.

## 11. Distinguishing Application Configuration, Module Configuration, and Spring Modulith Configuration

The three groups of configuration have different scopes:

| Group | Example | Who Owns It? |
| --- | --- | --- |
| Shared application configuration | `server.port`, logging configuration | The application or platform |
| Module business configuration | `acme.shop.inventory.restock-threshold` | The `inventory` module |
| Spring Modulith framework configuration | `spring.modulith.events...` | Spring Modulith or the corresponding integration |

This lesson focuses on the second group: values a module requires from the environment to perform business logic. Properties starting with `spring.modulith.*` control framework behavior or Spring Modulith features; they do not automatically become business configurations for the `inventory`, `order`, or `payment` modules.

## 12. Common Misconceptions

**Thinking configuration properties are a dependency between two modules.** A property like `acme.shop.inventory.restock-threshold` is a configuration input to `inventory`, typically supplied by the deployment environment. It does not mean `inventory` depends on another application module.

**Thinking Spring Modulith binds configuration values.** Spring Boot performs binding, conversion, and validation. Spring Modulith uses the module model and metadata to document configuration properties belonging to a module.

**Thinking the annotation processor is required for the application to run.** `spring-boot-configuration-processor` helps generate metadata for IDEs and the Application Module Canvas. Registering and binding `@ConfigurationProperties` is Spring Boot's responsibility.

**Using `@Value` for every property.** `@Value` is useful for a single standalone value, but a group of related settings is usually easier to manage and document when grouped with `@ConfigurationProperties`.

**Letting other modules read the owning module's properties directly.** This exposes configuration decisions and increases coupling. Let the module own its configuration and provide behavior through its API.

**Failing to describe or validate properties.** Keys without clear meanings, units, or bounds make configuration hard to operate and prone to runtime errors.

## 13. Module Configuration Property Design Checklist

- [ ] Identify the environment values the module genuinely needs to execute business logic.
- [ ] Choose a dedicated prefix that reflects the application and module name.
- [ ] Group related properties into a `@ConfigurationProperties` type.
- [ ] Register the type using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`.
- [ ] Clearly define required properties, defaults, and validation constraints.
- [ ] Write descriptions, units, and valid bounds for each property.
- [ ] Keep configuration ownership inside the module; other modules interact via business APIs.
- [ ] Add `spring-boot-configuration-processor` if metadata is needed for IDEs and the Application Module Canvas.
- [ ] Generate the Application Module Canvas to review configurations required by modules.
- [ ] Test binding and validation when initializing the Spring application context.

## 14. Conclusion

Configuration properties are part of the required interface because a module needs values from the environment to fulfill its responsibilities. `@ConfigurationProperties` groups values into a contract with an explicit prefix, data types, and validation. Spring Boot binds the values at application startup; Spring Modulith can include their metadata in the Application Module Canvas so developers and operators understand which configurations each module requires.

Place configuration close to the module owning the business logic, choose intentional prefixes, and document and validate values. When another module needs behavior driven by that configuration, use the owning module's business API instead of reading the configuration bean directly.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Generating Configuration Metadata](https://docs.spring.io/spring-boot/specification/configuration-metadata/annotation-processor.html)
