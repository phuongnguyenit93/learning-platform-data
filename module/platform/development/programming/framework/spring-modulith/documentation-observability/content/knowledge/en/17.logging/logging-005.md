# Distinguishing Application Name from Module Name

## 1. Why Distinguish Between the Two Names?

In a Spring Boot application structured with **Spring Modulith**, a single process can contain multiple application modules such as `order`, `payment`, and `inventory`. When an order placement request flows across modules, operations teams need to know:

- Which **application/service** wrote the log?
- Which **application module** does this log or span belong to?
- What technical name, package location, and display name does that module have?

The two concepts **application name** and **module name** answer different questions. Using a single value for both causes confusion in logs and traces, especially when a monolith contains many modules or when a module is later extracted into an independent service.

This lesson belongs to the **Logging** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The module teaches how to use Spring Modulith to generate application module boundary documentation and observe interactions across parts of Spring Boot via the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Explain the difference between application/service identity and application module identity.
2. Configure `spring.application.name` so logs and observability systems identify the application accurately.
3. Set `id` and `displayName` for a module using `@ApplicationModule`.
4. Read module identifier, display name, and base package via the API or Actuator.
5. Add a module field to structured logs without losing service identity.
6. Cross-reference service names in traces with module spans and the module graph.

## 2. Application Name and Module Name Are Two Layers of Identity

### 2.1. Application Name: The Running Application or Service

In Spring Boot, `spring.application.name` is the application name configured in the Spring Environment. This value is useful for identifying **a running application** in logs, service discovery, and observability platforms. With Spring Boot's default logging, the application name is included in logs when this property is set.

Example:

```yaml
spring:
  application:
    name: shop-service
```

In a deployment environment, all replicas of the same service typically share the same application name:

```text
shop-service (replica 1)
shop-service (replica 2)
shop-service (replica 3)
```

Each replica can have a different hostname, pod name, process ID, or instance ID; those values serve to identify individual instances. Do not put a pod ID into `spring.application.name`, as that would make every replica look like a separate service.

### 2.2. Module Name: A Logical Boundary Within an Application

A Spring Modulith **application module** is a logical region identified from package structure and module metadata. A module has:

- **Identifier**: technical identifier used in the module model and architectural references.
- **Display name**: human-friendly name shown in documentation/diagrams.
- **Base package**: root package containing the module's code.

Example:

| Module Property | Value |
| --- | --- |
| Identifier | `inventory` |
| Display name | `Inventory Management` |
| Base package | `com.example.shop.inventory` |

One `shop-service` application can contain multiple modules:

```mermaid
flowchart TB
    A["shop-service<br/>spring.application.name"] --> O["order<br/>module identifier"]
    A --> P["payment<br/>module identifier"]
    A --> I["inventory<br/>module identifier"]
```

The application name identifies the **deployment unit**, while the module name identifies an **architectural boundary inside that unit**. One application can have dozens of modules while still having only a single `spring.application.name`.

### 2.3. Other Names That Should Not Be Conflated Either

| Name | Example | Meaning |
| --- | --- | --- |
| `spring.application.name` | `shop-service` | Spring Boot application name |
| Module identifier | `inventory` | Logical identifier of the module |
| Module display name | `Inventory Management` | Display name for human readers |
| Module base package | `com.example.shop.inventory` | Root package scope of the module |
| Logger name | `com.example.shop.inventory.InventoryService` | Logger category, typically class/package name |
| Service resource attribute | `service.name=shop-service` | Service identity used by tracing/telemetry backends |
| Trace/span ID | An identifier string | Identifies a specific trace or span |
| Instance/pod name | `shop-service-7c9d...` | A specific running instance of the service |

A logger name is not automatically a module identifier: a logger may live in a subpackage of the module, and logger names are usually longer than module names. A trace ID is not a module name either; it only identifies a single execution.

## 3. Application Structure Example

Suppose the application resides under root package `com.example.shop`:

```text
com.example.shop
├── ShopApplication.java
├── order
│   ├── OrderService.java
│   └── package-info.java
├── payment
│   ├── PaymentService.java
│   └── package-info.java
└── inventory
    ├── InventoryService.java
    └── package-info.java
```

Application class:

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

Spring Boot uses `com.example.shop` as the root package for default component scanning. Spring Modulith can also recognize direct subpackages such as `order`, `payment`, and `inventory` as application modules under its default detection strategy.

Set the application name in `application.yml`:

```yaml
spring:
  application:
    name: shop-service
```

Here `shop-service` is not the name of the `order` or `inventory` module. If the `payment` module is later extracted into an independent application, the new application can set `spring.application.name: payment-service`; module names inside that application will still be determined by the new application's Modulith structure and metadata.

## 4. Setting Module Identifier and Display Name

### 4.1. Using @ApplicationModule

Spring Modulith lets you customize module information via `org.springframework.modulith.ApplicationModule`. Example `com/example/shop/inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

Similarly, for the order module:

```java
@org.springframework.modulith.ApplicationModule(
    id = "order",
    displayName = "Order Management"
)
package com.example.shop.order;
```

Key points to remember:

- `id` is the module's logical identifier. It is used in dependency references and must not contain `::`.
- `displayName` is the friendly name used in documentation and diagrams.
- If `id` is omitted, Spring Modulith derives the identifier from the package structure/module detection strategy.
- If `displayName` is omitted, the framework provides a default display name based on the module.
- Changing an identifier can affect module references, allowed-dependency configuration, documentation, tests, and dashboards keyed by identifier.

Do not use `displayName` as a technical key for joining data: display names can change for presentation or localization reasons. Use the stable identifier for cross-referencing.

### 4.2. Identifier and Display Name in the API

Spring Modulith provides `ApplicationModules` to analyze modules:

```java
package com.example.shop;

import org.springframework.modulith.core.ApplicationModules;

public class ModuleInventory {

    public static void printModules() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(module -> {
            System.out.println("identifier: " + module.getIdentifier());
            System.out.println("displayName: " + module.getDisplayName());
            System.out.println("basePackage: " + module.getBasePackage());
        });
    }
}
```

Illustrative output:

```text
identifier: inventory
displayName: Inventory Management
basePackage: com.example.shop.inventory

identifier: order
displayName: Order Management
basePackage: com.example.shop.order
```

In current Spring Modulith versions, use `getIdentifier()` to retrieve the technical identifier. The legacy `getName()` API was deprecated in 1.3; new code should use the identifier. `getDisplayName()` is strictly for presentation, while `getBasePackage()` reports the package scope.

## 5. Reading Module Names via Actuator

When the application includes Spring Modulith Insight and the Modulith endpoint is enabled, you can call:

```http
GET /actuator/modulith
```

Example abbreviated response:

```json
{
  "inventory": {
    "displayName": "Inventory Management",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  },
  "order": {
    "displayName": "Order Management",
    "basePackage": "com.example.shop.order",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      }
    ]
  }
}
```

Reading the JSON:

- Keys `inventory` and `order` are **technical module identifiers**.
- `displayName` is the display name.
- `basePackage` is the root package.
- `dependencies[].target` references the target module's identifier.

`/actuator/modulith` describes the module model and architectural dependencies; this endpoint does not return `spring.application.name` as a module name. Application name belongs to Spring Boot configuration and runtime application metadata.

Example exposing the endpoint in a development environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith"
```

Expose management endpoints only under an appropriate security policy. The module graph can reveal internal packages and application structure.

## 6. Application Name in Spring Boot Logs

### 6.1. Default Logs

When you declare:

```yaml
spring:
  application:
    name: shop-service
```

Spring Boot includes the application name in the default log format. Example:

```text
2026-11-27T09:15:30.120+07:00  INFO 12345 --- [shop-service] [http-nio-8080-exec-1]
  c.e.shop.order.OrderService : Order created
```

In this example:

- `shop-service` is the application name.
- `c.e.shop.order.OrderService` is the abbreviated class logger name.
- The thread name helps identify the executing thread.
- The message is the log content.

Default logs **do not infer a module identifier from the application name alone**. The logger name may hint at the package/module, but if you want exact querying by module, add a structured module field.

### 6.2. Adding a Module Field with SLF4J Key-Value Logging

When using the SLF4J 2 fluent API, you can attach key-values to a log event:

```java
package com.example.shop.inventory;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    private static final Logger log =
        LoggerFactory.getLogger(InventoryService.class);

    public void reserve(String sku) {
        log.atInfo()
            .addKeyValue("module", "inventory")
            .addKeyValue("operation", "reserve")
            .log("Inventory reservation requested");
    }
}
```

The `module` and `operation` values here are metadata actively logged by the application. Spring Modulith does not inject them into every log automatically. With fixed module identifiers, this field has low cardinality and is convenient for log filtering.

If using a text Logback pattern, you can use MDC to add the field to log lines; if using structured logging, key-values can be emitted as JSON fields according to the supported format. Avoid adding `orderId`, email, or request ID to metric tags; those belong in controlled logs/traces instead.

### 6.3. Structured Logging with ECS

Spring Boot supports structured logging, with ECS being a popular JSON format:

```yaml
spring:
  application:
    name: shop-service

logging:
  structured:
    format:
      console: ecs
    ecs:
      service:
        version: "1.4.0"
        environment: production
```

With ECS, the `service.name` field defaults to `spring.application.name` unless overridden via `logging.structured.ecs.service.name`. This field identifies the service/application in logs. The `module` key-value can appear as its own field on the log event:

```json
{
  "@timestamp": "2026-11-27T02:15:30.120Z",
  "log": {
    "level": "INFO",
    "logger": "com.example.shop.inventory.InventoryService"
  },
  "service": {
    "name": "shop-service",
    "version": "1.4.0",
    "environment": "production"
  },
  "module": "inventory",
  "operation": "reserve",
  "message": "Inventory reservation requested"
}
```

The JSON above illustrates the data shape. Actual fields depend on the logger, encoder, MDC, and structured logging configuration. Do not assume Spring Boot automatically adds a `module` field.

To override the service name in ECS, you can configure:

```yaml
logging:
  structured:
    ecs:
      service:
        name: shop-service
```

Keep this value consistent with the service identity used by tracing/telemetry. Only override it when there is a clear deployment reason; avoid having logs record one service name while the trace backend records another.

## 7. Application Name and service.name in Tracing

In distributed tracing, backends typically group traces by **service resource identity**, such as `service.name`. Spring Boot can use `spring.application.name` as the basis for service identity in telemetry. When multiple application modules live inside one process, they usually share the same service identity.

Example:

```text
service.name = shop-service

Trace:
  HTTP POST /orders
    module.identifier = order
    module.name       = Order Management
    module.method     = OrderService.place
    module.invocation-type = bean
      module.identifier = inventory
      module.name       = Inventory Management
      module.method     = InventoryService.reserve
```

Service name answers **which application created the span**; module tags answer **which module that span belongs to**. A single trace can contain multiple module spans while still having only one service name for spans within the same process.

When a module is extracted into a separate service:

```text
Before splitting:
  service.name = shop-service
  module.identifier = payment

After splitting:
  service.name = payment-service
  module.identifier = payment
```

The module identifier can keep the name `payment` if the new application's module model still uses that identifier. However, the service name changes to reflect the new deployment unit. Do not use a module identifier as the service name just because they look similar.

## 8. Cross-Referencing Application Name, Module Name, and Logger Name

Suppose a log is written from `com.example.shop.inventory.InventoryService`:

| Source | Value | Usage |
| --- | --- | --- |
| Spring Boot application name | `shop-service` | Group logs by application/service |
| Modulith module identifier | `inventory` | Group logs/traces by module |
| Modulith display name | `Inventory Management` | Display in documentation/diagrams |
| Logger name | `com.example.shop.inventory.InventoryService` | Configure log level per class/package |
| Trace ID | `4bf92f...` | Connect spans/logs belonging to an execution |
| Instance ID | `shop-service-pod-7c9d` | Distinguish a specific replica |

Do not replace logger names with module names globally: logger categories remain valuable for configuring log levels by package/class. Nor should you set application name to `inventory` if the process still contains order, payment, and inventory.

## 9. Consistent Naming Across Multiple Deployed Services

A platform might be organized as follows:

| Deployment Unit | `spring.application.name` | Module Identifier |
| --- | --- | --- |
| Initial monolithic application | `shop-service` | `order`, `payment`, `inventory` |
| Service after extracting payments | `payment-service` | `payment` |
| Service after extracting inventory | `inventory-service` | `inventory` |

Recommended rules:

1. Application name uses a stable service/deployable name, without replica IDs attached.
2. Module identifier uses a short, stable logical name within the Modulith application.
3. Display name is for human readers; it can be friendlier and more descriptive than the identifier.
4. Base package reflects source code location, not the service name.
5. Logger name stays aligned with class/package for log level control.
6. Service resource attributes in traces and structured logs should stay aligned.
7. When extracting a module into a service, update the service name to match the deployment boundary and retain the module identity in the new model where appropriate.

There is no mandatory rule that an application name must end with `-service`; what matters is organizational consistency and stability across deployment releases.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Logs missing application name | `spring.application.name` not configured or disabled in logging | Check configuration and `logging.include-application-name` |
| All modules share the same name in logs | Only logging the application name | Add a module field via logger/package or key-value/MDC |
| `/actuator/modulith` lists modules, but logs lack module field | Modulith graph does not alter log formats automatically | Add a structured field in logging or custom integration |
| Trace backend shows different service name than logs | `service.name`/resource attributes overridden or configured differently | Synchronize Spring application name and telemetry resource |
| Unexpected module name in diagrams | Default identifier/display name or annotation on wrong package | Check `@ApplicationModule(id, displayName)` |
| Dependency JSON uses a name different from display name | JSON uses technical identifier as keys and targets | Use identifier for references, display name for presentation |
| Logs after splitting service still bear monolith name | Application name configuration not updated | Set new name matching the deployed service |
| Logger name too long or hard to read | Using full class/package name | Keep logger name for filtering; add a dedicated module field |

### Quick Diagnostic Flow

```mermaid
flowchart TD
    A["Log or trace has wrong name"] --> B{"Which identity are you checking?"}
    B -- "Application/service" --> C["Check spring.application.name and service.name"]
    B -- "Application module" --> D["Check @ApplicationModule id/displayName"]
    B -- "Logger category" --> E["Check class/package name and logging.level"]
    C --> F["Compare JSON log and trace resource"]
    D --> G["Compare ApplicationModules and /actuator/modulith"]
    E --> H["Check logger field in log"]
```

## 11. Practice Checklist

- [ ] Explain why application name and module identifier are two separate identities.
- [ ] Configure a stable `spring.application.name` for the application.
- [ ] Use `@ApplicationModule(id, displayName)` when customizing modules.
- [ ] Retrieve identifier, display name, and base package via `ApplicationModules`.
- [ ] Read module keys and `displayName` accurately in `/actuator/modulith`.
- [ ] Recognize the application name in Spring Boot's default logs.
- [ ] Add a module field to structured logs if querying by module is needed.
- [ ] Keep `service.name` consistent across logs and traces.
- [ ] Never use a pod ID as an application name or module identifier.
- [ ] Never confuse logger name, trace ID, or display name with module identifier.
- [ ] When extracting a module into a service, update the service name to match the new deployment unit.

## 12. References

- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): application name in logs, correlation IDs, and structured logging.
- [Spring Boot — Structured Logging](https://docs.spring.io/spring-boot/reference/features/logging.html#features.logging.structured): ECS/Logstash/GELF and service field configuration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.application.name`, `logging.include-application-name`, and ECS service properties.
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): identifier, display name, base package, and dependencies.
- [Spring Modulith — @ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): customizing module id and display name.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Modulith Actuator JSON and module metadata.
- [OpenTelemetry — Service Resource](https://opentelemetry.io/docs/concepts/resources/): service identity and resource attributes in telemetry.
