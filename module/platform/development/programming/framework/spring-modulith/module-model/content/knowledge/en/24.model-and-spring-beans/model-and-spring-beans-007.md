# Configuration Properties as a Module Contract

This lesson belongs to the **Model and Spring beans** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps model a Spring Boot application into application modules with clear responsibilities, APIs, and dependencies. A module does not only provide Spring beans or application events; it can also receive configuration from the deployment environment through configuration properties.

These properties form a **configuration contract** between the module and the application runtime environment. The module defines key names, data types, semantics, default values, and valid bounds; operators supply values via YAML, properties, environment variables, or other configuration sources. When the contract is clearly designed, a module can change its internal implementation while keeping configuration stable.

## 1. Where Do Configuration Properties Fit in the Module Model?

An application module typically has three parts:

- **Provided interface:** Spring beans and application events that the module exposes to other modules.
- **Internal implementation:** components, repositories, entities, and adapters serving internal purposes only.
- **Required interface:** what the module needs from outside, including bean dependencies, events the module listens to, and configuration properties the module uses.

Configuration properties represent how a module receives parameters from its environment. For example, inventory needs to know the restock threshold and the default reservation timeout. These values affect business behavior, yet operators need to configure them differently across dev, staging, or production environments.

~~~text
                 Deployment environment
          application.yaml / ENV / Config Server
                         |
                         | configured by prefix
                         v
                 Module inventory
          ┌────────────────────────────┐
          │ InventoryProperties       │
          │ restock-threshold          │
          │ reservation-timeout        │
          │                            │
          │ InventoryPolicy            │
          │ StockAvailability          │
          └────────────────────────────┘
                         |
                         | business API
                         v
                   Module order
~~~

Spring Modulith treats configuration properties as part of an application module's information. The Application Module Canvas can list `@ConfigurationProperties` classes and the properties published by the module, along with their data types and descriptions.

This helps teams identify which module owns which configuration. It does not mean the configuration class must become a Java API for every other module to use.

## 2. Why Is a Property Prefix a Contract?

Suppose inventory uses two values:

- `restock-threshold`: the stock level below which the module signals that restocking is needed.
- `reservation-timeout`: how long a stock reservation remains valid.

If declared with generic names such as `threshold` or `timeout`, readers cannot easily determine which module owns them. When multiple modules use short names, configurations easily collide and become hard to manage.

Namespace the prefix after the module:

~~~yaml
acme:
  shop:
    inventory:
      restock-threshold: 12
      reservation-timeout: 30s
~~~

The configuration contract here includes:

| Component | Example | Meaning |
|---|---|---|
| Prefix | `acme.shop.inventory` | Namespace owned by the inventory module. |
| Property key | `restock-threshold` | Parameter name the environment must supply. |
| Type | `Integer` | Bound data type. |
| Unit | Number of items | How the value is interpreted. |
| Default/required | Required or has a default value | Behavior when configuration is missing. |
| Constraint | Greater than or equal to 0 | Accepted value range. |
| Description | Threshold for triggering restock signal | Meaning for operators. |

Changing a prefix or key name can break binding for existing configurations. Therefore, treat published keys as part of a contract whose compatibility must be managed across releases.

## 3. Grouping Configuration into Structured Types with @ConfigurationProperties

Spring Boot supports `@ConfigurationProperties` to bind a group of properties into a typed object. This is suitable when a module has multiple related parameters.

For example, place the configuration class in an internal package of inventory:

~~~java
package com.acme.shop.inventory.internal.config;

import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties("acme.shop.inventory")
@Validated
public record InventoryProperties(
        @Min(0) int restockThreshold,
        @NotNull Duration reservationTimeout
) {
}
~~~

Notable details:

- `@ConfigurationProperties("acme.shop.inventory")` declares the prefix owning this configuration group.
- `restockThreshold` binds from the `restock-threshold` key.
- `reservationTimeout` uses `Duration`, allowing durations like `30s` or `2m`.
- `@Validated` enables constraint validation on the configuration.
- `@Min(0)` prevents negative stock thresholds; `@NotNull` requires reservation timeout to have a value.

The `InventoryProperties` class only describes configuration data. Keep it simple, without business logic or dependencies on other beans inside this class.

## 4. Registering Configuration Properties as a Spring Bean

`@ConfigurationProperties` describes how data is bound, but the application still needs to register that type as a bean for injection.

You can enable scanning on the application class:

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

`@ConfigurationPropertiesScan` by default scans from the package of the annotated class and its sub-packages. If the project wants to restrict the scope, specific packages can be specified.

Another way is explicit registration with `@EnableConfigurationProperties`:

~~~java
package com.acme.shop.inventory.internal.config;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InventoryProperties.class)
class InventoryConfiguration {
}
~~~

Choose an approach that fits your project structure and avoid registering the same configuration properties type in multiple redundant ways.

## 5. A Module Uses Its Own Configuration

Once registered, the inventory module can inject `InventoryProperties` into an internal component:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.internal.config.InventoryProperties;
import org.springframework.stereotype.Component;

@Component
class InventoryPolicy {

    private final InventoryProperties properties;

    InventoryPolicy(InventoryProperties properties) {
        this.properties = properties;
    }

    boolean shouldRestock(int availableQuantity) {
        return availableQuantity < properties.restockThreshold();
    }
}
~~~

This component uses configuration to apply business rules. When the environment changes `restock-threshold`, the module can alter its behavior without modifying source code.

This is a clean ownership boundary: the inventory module defines the property, binds the property, and uses the property internally. Other modules do not need to know which field stores the restock threshold or how the rule is implemented.

## 6. Configuring via YAML, Properties, and Environment

With the declared prefix, Spring Boot can bind from multiple configuration sources.

YAML:

~~~yaml
acme:
  shop:
    inventory:
      restock-threshold: 12
      reservation-timeout: 30s
~~~

Properties file:

~~~properties
acme.shop.inventory.restock-threshold=12
acme.shop.inventory.reservation-timeout=30s
~~~

Environment variables can supply the same set of values in deployment environments. Spring Boot supports relaxed binding, so key formatting in environment variables can differ from YAML's kebab-case form.

Example command-line configuration:

~~~bash
java -jar shop.jar \
  --acme.shop.inventory.restock-threshold=20 \
  --acme.shop.inventory.reservation-timeout=45s
~~~

Spring Boot has a precedence order among property sources. A value from a higher-priority source can override a value in a configuration file packaged with the application. As a result, the same module can run with different parameters in each environment.

## 7. Property Contracts Need Descriptions Beyond Name and Type

Having a key exist is not enough to make it an easy-to-use contract. Operators need to know the meaning and rules of the value.

Example:

| Property | Type | Rule | Description |
|---|---|---|---|
| `acme.shop.inventory.restock-threshold` | `Integer` | `>= 0` | Stock quantity below this threshold triggers restock evaluation. |
| `acme.shop.inventory.reservation-timeout` | `Duration` | `> 0` per business rules | Duration a stock reservation stays valid before expiring. |

When designing a property, answer:

1. Who owns this property?
2. In what unit is the value measured?
3. Is there a default value or is configuration mandatory?
4. What is the valid range of values?
5. When missing or of the wrong type, how does the application handle it?
6. Which business behaviors are affected by changing the value?

Avoid keys like `enabled`, `limit`, or `timeout` if they are not inside a clear namespace or lack sufficiently specific descriptions.

## 8. Validation Protects the Configuration Contract

If a configuration value is invalid, the application may behave incorrectly even when the code compiles cleanly. Spring Boot supports validation for `@ConfigurationProperties` when the class is annotated with `@Validated` and a Jakarta Bean Validation implementation is on the classpath.

Example adding bounds for reservation timeout:

~~~java
package com.acme.shop.inventory.internal.config;

import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties("acme.shop.inventory")
@Validated
public record InventoryProperties(
        @Min(0) int restockThreshold,
        @NotNull Duration reservationTimeout
) {
}
~~~

Constraints like `@Min` and `@NotNull` validate values during binding. For more complex rules, you can use a custom validator or check inside a constructor or initializing service depending on the design.

If configuration is invalid, it is better to fail fast at application startup than let an anomalous value silently corrupt business logic.

## 9. Do Not Use Another Module's Configuration Properties as a Business API

Suppose order wants to know inventory's stock threshold. An approach that easily causes coupling is injecting `InventoryProperties` directly:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.internal.config.InventoryProperties;

class PlaceOrderHandler {

    private final InventoryProperties inventoryProperties;

    PlaceOrderHandler(InventoryProperties inventoryProperties) {
        this.inventoryProperties = inventoryProperties;
    }
}
~~~

This makes order depend on inventory's internal configuration details. Order knows the prefix name, fields, and how inventory stores parameters. If inventory changes its configuration structure, the order module may have to change as well.

If order needs to know orderability, depend on a business contract published by inventory:

~~~java
package com.acme.shop.inventory;

public interface StockAvailability {

    boolean hasAvailableStock(String productCode, int quantity);
}
~~~

Inventory implements the contract and uses `InventoryProperties` internally:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.inventory.internal.config.InventoryProperties;
import com.acme.shop.inventory.internal.persistence.StockRepository;
import org.springframework.stereotype.Component;

@Component
class StockAvailabilityService implements StockAvailability {

    private final InventoryProperties properties;
    private final StockRepository stockRepository;

    StockAvailabilityService(
            InventoryProperties properties,
            StockRepository stockRepository
    ) {
        this.properties = properties;
        this.stockRepository = stockRepository;
    }

    @Override
    public boolean hasAvailableStock(String productCode, int quantity) {
        int available = stockRepository.findAvailableQuantity(productCode);

        if (available < properties.restockThreshold()) {
            // Trigger restock workflow per internal policy.
        }

        return available >= quantity;
    }
}
~~~

In the example, the repository provides the actual available stock; the property only governs when inventory evaluates restocking. The condition returned to order is still based on the available quantity. The order module only calls `StockAvailability` and does not directly read inventory configuration.

Configuration properties are a configuration contract with the deployment environment. A business API is a contract between modules. The two contracts can be related, but one should not replace the other.

## 10. Spring Modulith Displays Configuration Properties in the Module Canvas

Spring Modulith provides `Documenter` to generate documentation for the module model. The Application Module Canvas is a summary table of each module's important elements, including:

- Base package.
- Published Spring beans.
- Aggregate roots.
- Published and listened application events.
- Configuration properties and documented properties.

Example generating the Module Canvas:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

new Documenter(modules).writeModuleCanvases();
~~~

The canvas can display inventory's configuration as follows:

~~~text
Module: inventory

Configuration properties
  InventoryProperties

Properties
  acme.shop.inventory.restock-threshold
    Type: Integer
    Description: Threshold for evaluating restock

  acme.shop.inventory.reservation-timeout
    Type: Duration
    Description: Inventory reservation duration
~~~

For Spring Modulith to extract property metadata for documentation, the project needs the `spring-boot-configuration-processor` artifact. Without the processor, property metadata may not appear completely in the Module Canvas.

## 11. Enabling the Configuration Metadata Processor

With Gradle, declare the processor in the dependency configuration:

~~~groovy
dependencies {
    annotationProcessor("org.springframework.boot:spring-boot-configuration-processor")
}
~~~

With Maven, add the `spring-boot-configuration-processor` artifact to the project's appropriate annotation processor configuration. When using Spring Boot dependency management, you normally do not need to specify a separate version if the BOM already manages versions.

The processor generates metadata from `@ConfigurationProperties` types, enabling IDE key autocomplete and providing information for documentation tools such as the Module Canvas.

Note: the processor generates metadata at compile time; it does not register configuration properties as beans by itself. Registration still requires `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`.

## 12. Testing Binding and Validation

You can verify that a module receives the right configuration with a Spring Boot test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
    "acme.shop.inventory.restock-threshold=15",
    "acme.shop.inventory.reservation-timeout=45s"
})
class InventoryPropertiesTests {

    @Autowired
    InventoryProperties properties;

    @Test
    void bindsInventoryConfiguration() {
        assertThat(properties.restockThreshold()).isEqualTo(15);
        assertThat(properties.reservationTimeout()).hasSeconds(45);
    }
}
~~~

This test checks Spring Boot binding and confirms the data types after binding. Additional tests can cover missing values, wrong types, or constraint violations to ensure the application rejects invalid configurations.

Distinguish two layers of testing:

| Check | Tool | Goal |
|---|---|---|
| Property binding and validation | Spring Boot context/test | Do configuration values bind and satisfy constraints? |
| Module architecture | `ApplicationModules.verify()` | Does the module violate package and dependency boundaries? |
| Configuration contract documentation | `Documenter.writeModuleCanvases()` | Which beans, events, and properties is the module publishing? |

`ApplicationModules.verify()` does not replace validating configuration values when Spring Boot starts up. Similarly, the Module Canvas is model documentation, not an automatic validator for every value in YAML files.

## 13. Managing Changes and Compatibility of Property Contracts

Once a module is deployed across multiple environments, property keys become part of the operational contract. Manage changes carefully:

- **Adding a property:** define a default value or document the new required configuration.
- **Renaming a property:** provide a transition period if legacy configurations must remain supported.
- **Removing a property:** check whether YAML files, environment variables, Helm charts, and deployment pipelines still use the old key.
- **Changing a type:** evaluate binding compatibility for existing values and conversion behavior.
- **Changing a unit:** clarify old/new units; for example, milliseconds to `Duration` can drastically change values.
- **Changing a default:** review the impact on all environments that do not declare an explicit value.

Do not share the same key across multiple modules just because parameter names are similar. Two modules may have distinct thresholds or timeouts with different semantics; each module should own its own namespace.

## 14. Protecting Sensitive Information in Configuration

Some properties hold passwords, tokens, or access keys. They still belong to the module's configuration contract, but must be managed according to security policies.

- Never write real secret values into source code or Module Canvas documentation.
- Use environment variables, a secret manager, or a configuration tree suited for sensitive values.
- Log only property names or configured status when diagnosing issues; avoid printing secret values.
- Restrict configuration access following the principle of least privilege.
- Separate ordinary properties from secrets if they have different lifecycles and access permissions.

The Module Canvas describes metadata such as property names, types, and descriptions; this documentation should not contain actual per-environment configuration values.

## 15. Workflow for Designing Configuration Properties as a Module Contract

1. **Identify the owning module.** Which capability does the property serve and which module is responsible for that behavior?
2. **Choose a dedicated prefix.** Use a stable namespace, such as `acme.shop.inventory`.
3. **Design the data type.** Prefer strongly typed, structured `@ConfigurationProperties`.
4. **Document semantics.** Record units, defaults, requiredness, and valid value ranges.
5. **Register the bean.** Use `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`.
6. **Apply inside the owning module.** Inject the properties into the internal components that need them.
7. **Keep the business API independent.** Other modules call the bean/event API instead of directly reading internal configuration properties.
8. **Enable the metadata processor.** Add `spring-boot-configuration-processor` so IDEs and the Module Canvas have metadata.
9. **Generate the Module Canvas.** Use `Documenter.writeModuleCanvases()` to review configuration alongside other contracts.
10. **Test binding.** Verify valid values, missing values, and constraints.
11. **Manage compatibility.** Treat keys, types, and defaults as contracts to review when releasing new versions.

## Key Takeaways

Configuration properties are a contract between a module and the configuration environment: the module owns the prefix, keys, data types, semantics, defaults, and constraints; the environment supplies values via YAML, properties, or other externalized configuration sources. Spring Modulith can include configuration metadata in the Application Module Canvas so teams can see which module publishes which properties.

Use `@ConfigurationProperties` to create typed contracts, register beans properly, validate values, and keep each module's properties in its own namespace. Other modules should use published business APIs rather than depending directly on internal configuration classes. Combining binding tests with Module Canvas documentation makes configuration a reviewable and manageable part of modular monolith design.

## References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Configuration Metadata](https://docs.spring.io/spring-boot/specification/configuration-metadata/index.html)
