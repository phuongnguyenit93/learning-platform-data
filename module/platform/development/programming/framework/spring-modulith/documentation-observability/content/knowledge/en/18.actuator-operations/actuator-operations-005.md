# Health Indicators and Module Observability

## 1. Why Combine Health Indicators with Module Observability?

In the **Actuator and Operations** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we explore how to check Spring Boot application health and observe interactions between application modules. When a system contains modules such as `order`, `payment`, and `inventory`, operations teams must answer two distinct questions:

- **Is the application ready to receive requests?** Spring Boot's health endpoint and health probes answer this question.
- **How is the modular architecture deployed and operating?** Spring Modulith Actuator, module spans, event metrics, and tracing provide insight into structure and activity across modules.

A health indicator reports status at check time. The module graph shows dependency relationships detected from application structure. A module span records an actual invocation. Event metrics report event publication counts. These signals complement each other, yet cannot replace one another.

**Learning Objectives**

1. Understand `HealthIndicator`, `HealthContributor`, `CompositeHealthContributor`, and `HealthContributorRegistry`.
2. Build a custom health indicator for a module and decide which dependencies to check.
3. Distinguish `UP`, `DOWN`, `OUT_OF_SERVICE`, and `UNKNOWN` statuses.
4. Configure health groups, liveness/readiness probes, and Kubernetes.
5. Enable Spring Modulith Actuator to inspect module structure and dependencies.
6. Combine health, the module graph, event metrics, and traces in operational workflows.
7. Avoid turning the health endpoint into a slow, overloading, or information-leaking dependency check.

## 2. Health Indicators in Spring Boot Actuator

Spring Boot Actuator exposes `/actuator/health` to report application status. This endpoint aggregates data from `HealthContributor` beans registered in the application context via `HealthContributorRegistry`.

A contributor can be:

- **`HealthIndicator`:** checks a component or subsystem and returns a `Health` with a status.
- **`CompositeHealthContributor`:** groups multiple contributors into a structured health tree.
- **`ReactiveHealthIndicator`:** a non-blocking variant for reactive check sources.
- **`CompositeReactiveHealthContributor`:** groups reactive contributors.

General model:

```mermaid
flowchart TD
    A["/actuator/health"] --> B["HealthContributorRegistry"]
    B --> C["StatusAggregator"]
    B --> D["HealthIndicator: db"]
    B --> E["HealthIndicator: paymentModule"]
    B --> F["CompositeHealthContributor: messaging"]
    F --> G["rabbit"]
    F --> H["kafka"]
    C --> I["Overall Health"]
```

`StatusAggregator` aggregates statuses from contributors according to a configured precedence order. If no status is recognized by the aggregator, the result may be `UNKNOWN`. A contributor does not need to know the entire system state; it is responsible only for checking what it represents.

### 2.1. Common Statuses

| Status | Operational Meaning | Example |
| --- | --- | --- |
| `UP` | Component is operating normally | Database connection succeeded |
| `DOWN` | Component is not working or check failed | Cannot connect to a mandatory dependency |
| `OUT_OF_SERVICE` | Component is temporarily not serving requests | The `payment` module is disabled by operational policy |
| `UNKNOWN` | Insufficient information to conclude | Check endpoint not configured or result undetermined |

By default, Spring Boot maps `DOWN` and `OUT_OF_SERVICE` to HTTP 503; `UP` and `UNKNOWN` typically return HTTP 200. Status ordering and HTTP mappings can be customized globally or per health group.

**Do not return `DOWN` for every auxiliary error.** Only report statuses that genuinely affect the service capability represented by the indicator. For example, a non-essential email service might fail while the `order` module continues accepting and processing orders normally via retry/outbox.

### 2.2. `HealthContributorRegistry` and Indicator Names

Spring Boot automatically registers relevant health contributors in the application context, including auto-configured indicators for databases, disk space, Redis, RabbitMQ, or Elasticsearch depending on dependencies.

You can register or unregister contributors at runtime via `HealthContributorRegistry`. For indicators declared as Spring beans, the ID is typically derived from the bean name with the `HealthIndicator` suffix stripped. For instance, the `paymentModuleHealthIndicator` bean gets ID `paymentModule` for use in health groups.

## 3. Writing a Custom `HealthIndicator` for a Module

Spring Modulith does not automatically infer an independent health status for every application module. `/actuator/modulith` publishes module structure and dependencies; it does not ping individual modules or return `UP`/`DOWN` per module.

To report the health of the `payment` module, the application must define the module's **actual ability to serve**. An indicator can check a critical dependency such as a payment gateway or required credentials/configuration. It must not invoke full payment business flows or execute real transactions whenever the health endpoint is called.

### 3.1. Defining a Dependency Check Contract

Create a small abstraction so the health indicator does not depend directly on a vendor SDK:

```java
package com.acme.shop.payment;

public interface PaymentGatewayProbe {
    boolean isAvailable();
}
```

The `PaymentGatewayProbe` implementation belongs to the `payment` module and calls a lightweight gateway health/status API. It should configure connect/read timeouts, cap retries, and perform no side-effecting transactions.

### 3.2. Creating a Custom `HealthIndicator`

The example below uses Spring Boot 4.x packages:

```java
package com.acme.shop.payment;

import org.springframework.boot.health.contributor.Health;
import org.springframework.boot.health.contributor.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("paymentModuleHealthIndicator")
public class PaymentModuleHealthIndicator implements HealthIndicator {

    private final PaymentGatewayProbe gatewayProbe;

    public PaymentModuleHealthIndicator(PaymentGatewayProbe gatewayProbe) {
        this.gatewayProbe = gatewayProbe;
    }

    @Override
    public Health health() {
        try {
            if (gatewayProbe.isAvailable()) {
                return Health.up()
                        .withDetail("module", "payment")
                        .withDetail("dependency", "payment-gateway")
                        .build();
            }

            return Health.outOfService()
                    .withDetail("module", "payment")
                    .withDetail("dependency", "payment-gateway")
                    .withDetail("reason", "dependency-unavailable")
                    .build();

        } catch (RuntimeException exception) {
            // Do not expose sensitive messages or connection details via the endpoint.
            return Health.down()
                    .withDetail("module", "payment")
                    .withDetail("dependency", "payment-gateway")
                    .withDetail("reason", "health-check-failed")
                    .build();
        }
    }
}
```

The bean is named `paymentModuleHealthIndicator`, so the health contributor ID is `paymentModule`. This ID can be used to include the indicator in the `readiness` group.

**Key point:** `PaymentGatewayProbe` is an application-defined contract; this lesson does not assume a universal health API across all gateways. The implementation should use a lightweight API, short timeouts, and avoid logging on every health probe execution. If the gateway fails yet the module has a fallback that still satisfies business needs, consider keeping this indicator out of the readiness group.

### 3.3. Returned Details Must Be Sufficient and Safe

Health responses can include details so operators know which subsystem has trouble. Return only stable fields such as module name, dependency name, standardized error codes, or connection status.

Never return:
- URLs containing credentials, API keys, tokens, or connection strings.
- Exception messages that might contain SQL, internal hostnames, or customer data.
- Request payloads, payment details, or personally identifiable information.
- Full stack traces over a public health endpoint.

Spring Boot hides health details from HTTP callers by default. Configure `when-authorized` and operations roles so only authorized users see details.

**Package differences by version:** the Java examples in this lesson use Spring Boot 4.x with the `org.springframework.boot.health.contributor` package. In Spring Boot 3.x, the corresponding health types live under `org.springframework.boot.actuate.health`; use the package matching your project's Boot line.
## 4. `ReactiveHealthIndicator` for WebFlux Applications

If a dependency is checked via a reactive API such as R2DBC or a reactive client, use `ReactiveHealthIndicator` to keep health checks non-blocking.

```java
package com.acme.shop.payment;

import java.time.Duration;

import org.springframework.boot.health.contributor.Health;
import org.springframework.boot.health.contributor.ReactiveHealthIndicator;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component("paymentReactiveHealthIndicator")
public class PaymentReactiveHealthIndicator
        implements ReactiveHealthIndicator {

    private final ReactivePaymentGatewayProbe gatewayProbe;

    public PaymentReactiveHealthIndicator(
            ReactivePaymentGatewayProbe gatewayProbe) {
        this.gatewayProbe = gatewayProbe;
    }

    @Override
    public Mono<Health> health() {
        return gatewayProbe.isAvailable()
                .timeout(Duration.ofMillis(500))
                .map(available -> available
                        ? Health.up().withDetail("module", "payment").build()
                        : Health.outOfService()
                                .withDetail("module", "payment")
                                .withDetail("reason", "gateway-unavailable")
                                .build())
                .onErrorResume(exception ->
                        Mono.just(Health.down()
                                .withDetail("module", "payment")
                                .withDetail("reason", "health-check-failed")
                                .build()));
    }
}
```

`ReactivePaymentGatewayProbe` is an illustrative interface with a method returning `Mono<Boolean>`. The example sets a 500 ms timeout so the health endpoint does not wait indefinitely. Exact timeouts should reflect system SLAs.

In WebFlux applications, Spring Boot uses `ReactiveHealthContributorRegistry` for reactive contributors. Synchronous contributors can be wrapped to run on an elastic scheduler, but never use that to disguise long-running blocking operations inside a reactive pipeline.

**Do not register two indicators representing the same module simultaneously without a clear reason.** Choose the indicator matching the dependency's access model and use a clear ID.

## 5. Composite Health and Per-Module Health

A module can depend on multiple subsystems. To inspect each dependency individually, use a composite contributor or create independent indicators and organize them into health groups.

Example system:

| Module | Dependency | Criticality |
| --- | --- | --- |
| `order` | Orders database | Mandatory |
| `payment` | Payment gateway | Mandatory for payment operations |
| `inventory` | Inventory Redis cache | Has database fallback |
| `notification` | Email provider | Does not block ordering; has retry |

Not every dependency belongs in the application-wide health group. If the email provider fails, the `notification` module can report `DOWN` while the overall application remains `UP` and continues accepting orders.

### 5.1. Choosing the Right Health Scope

Separate groups can be used:
- `/actuator/health`: overall health per global system configuration.
- `/actuator/health/readiness`: whether the instance should receive traffic.
- `/actuator/health/liveness`: whether the process is healthy and can keep running.
- `/actuator/health/payment`: custom group to inspect the `payment` module separately.

Health groups can include/exclude contributors by ID. Example:

```yaml
management:
  endpoint:
    health:
      group:
        payment:
          include: "paymentModule"
        order:
          include: "db"
```

These are custom diagnostic groups and do not automatically map to application modules. The `order` group in the example includes only the `db` contributor; if multiple datasources or indicators exist, select their exact IDs.

## 6. Liveness, Readiness, and Kubernetes Probes

The two probes serve different goals:

| Probe | Question | Typical Kubernetes Reaction |
| --- | --- | --- |
| **Liveness** | Is the process still in a state where it can keep running? | On repeated failures, kubelet may restart the container |
| **Readiness** | Should this instance currently receive traffic? | On failure, the instance is removed from traffic-receiving endpoints |
| **Startup** | Has the application finished starting up? | Delays liveness/readiness evaluation during startup |

Spring Boot tracks availability state and provides health indicators for liveness/readiness. When running in Kubernetes, the corresponding health groups are usually enabled automatically; you can also enable them explicitly via probes configuration in other environments.

### 6.1. Configuring Probes

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      show-details: when-authorized
      roles: OPS
      group:
        readiness:
          include: "readinessState,paymentModule"
```

With this configuration:
- `/actuator/health/liveness` checks liveness state.
- `/actuator/health/readiness` checks readiness and includes `paymentModule`.
- `add-additional-paths: true` adds `/livez` and `/readyz` on the **main server port**, useful when the management server runs on a separate port.
- `show-details: when-authorized` allows only authenticated users with the matching role to see details.

Add `paymentModule` to readiness only if the gateway is truly mandatory for the instance to serve traffic. If the payment gateway fails yet the module can return a pending state and process later, including it in readiness can unnecessarily degrade availability.

### 6.2. Liveness Should Not Check External Dependencies

Never put databases, Redis, payment gateways, or external APIs in the liveness group. If a shared dependency fails, every replica may fail liveness simultaneously and be restarted. That increases load on failing infrastructure and can trigger a cascading failure.

Readiness may check external dependencies, with careful consideration:
- Does the dependency affect only one instance or is it shared across all replicas?
- Does the module have a fallback, cache, circuit breaker, or queue?
- If all instances become unready simultaneously, how will upstream systems react?
- Does the probe have a short timeout and avoid adding noticeable load?

### 6.3. Illustrative Kubernetes Deployment

```yaml
livenessProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 10
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  failureThreshold: 3

startupProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 5
  failureThreshold: 30
```

This is an illustrative example. The `http` port name must match a container port in the Pod spec. For slow-starting applications, `startupProbe` lets kubelet wait longer before enforcing liveness probes. Tune periods, timeouts, and failure thresholds based on actual startup time, load, and SLAs.

## 7. Spring Modulith Actuator: Viewing Module Structure

Spring Modulith provides `/actuator/modulith` to publish module architecture metadata. It returns each module's technical name, base package, display name, parent/child modules, and detected dependencies.

To enable the endpoint and observability conveniently, add the Insight starter:

```groovy
dependencies {
    implementation platform(
        "org.springframework.modulith:spring-modulith-bom:" + springModulithVersion
    )

    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
```

`springModulithVersion` must be a stable version compatible with your Spring Boot version. The Insight starter includes Spring Modulith's Actuator and observability support. If you only need the module actuator, use `spring-modulith-actuator` with Spring Boot Actuator. If you only need module observability, use the appropriate core observability artifact.

Expose the needed endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
```

After startup, access:
- `GET /actuator/health`: status of health contributors.
- `GET /actuator/modulith`: module structure and dependencies.
- `GET /actuator`: list of exposed endpoints, if the discovery endpoint is enabled.

Condensed example response:

```json
{
  "order": {
    "basePackage": "com.acme.shop.order",
    "displayName": "Order",
    "dependencies": [
      {
        "target": "payment",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "payment": {
    "basePackage": "com.acme.shop.payment",
    "displayName": "Payment",
    "dependencies": []
  }
}
```

Dependency types can include `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER`. The actual JSON structure depends on module detection and the modules discovered in the application.

**What this endpoint does not do:** it does not check the `order` module's database, does not call the payment gateway, and does not conclude whether `payment` is `UP` or `DOWN`. This is architectural metadata, not a health report.
## 8. Module Observability: Metrics and Spans Complementing Health

When using `spring-modulith-starter-insight`, Spring Modulith can:
- Expose module structure via Actuator.
- Instrument Spring components belonging to module APIs to produce Micrometer spans.
- Record event metrics for published domain events.

A module entry span typically carries these keys:

| Key | Meaning |
| --- | --- |
| `module.identifier` | Technical ID of the module |
| `module.name` | Display name |
| `module.method` | Method executed at the module entry point |
| `module.invocation-type` | Invocation kind, e.g., bean or event listener |

Representative event metrics:
- `module.events.published`: aggregate counter of event publications.
- `module.events.published.$moduleIdentifier.$simpleEventTypeName`: per-event-type counter within a module.

This data answers operational questions different from health:

| Signal | Question |
| --- | --- |
| Health indicator | Is a module or dependency currently ready? |
| Module actuator | Which modules exist and which modules do they depend on? |
| Module span | Which modules did a real request traverse and how long did it take? |
| Event metric | How many events by type did a module publish? |
| Trace | How are spans sharing a trace linked together? |

For example: `payment`'s health indicator reports `UP`, yet module spans show latency on `PaymentOperations.authorize` rising sharply. The module can still serve requests, but latency is degrading. Conversely, an increasing event counter does not prove listeners succeeded; check event publication state or listener-specific metrics/logs.

## 9. Combining Per-Module Health with Operational Observation

Suppose an e-commerce application has three modules:

```text
order
  ├── database (mandatory)
  └── payment API

payment
  └── payment gateway (mandatory for authorize)

inventory
  └── Redis cache (with database fallback)
```

Health can be designed around these principles:
- `order` readiness depends on its database and order-processing capability.
- `payment` readiness depends on the gateway if no fallback mode exists.
- `inventory` stays ready if Redis goes down while the database fallback still works.
- `notification` can report its own errors without stopping the entire application from accepting orders.

### An Investigation Scenario

Users report they cannot complete payments. Check in order:

1. `/actuator/health/readiness`: is the instance accepting traffic?
2. `/actuator/health/payment`: does `payment`'s dedicated health report an unavailable dependency?
3. `/actuator/modulith`: does `order` depend on `payment` as expected?
4. `/actuator/metrics/module.events.published`: is event publication behaving unusually?
5. Tracing backend: do `payment` module spans show high latency or errors?
6. Logs and event publication state: did any requests retry or remain incomplete?

Health reports current state; traces reveal the execution path of a specific request. Combining both distinguishes dependency failures, module code bugs, and asynchronous flow issues.

## 10. Health Endpoint Details and Security Configuration

Spring Boot exposes only the `health` endpoint over HTTP by default. When adding `modulith`, consider protecting the endpoint because responses can reveal packages, module names, dependencies, or deployment details.

Example showing details only to authorized users:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
  endpoint:
    health:
      show-details: when-authorized
      show-components: when-authorized
      roles: OPS
```

In production:
- Expose only needed endpoints; avoid `include: "*"` without clear security policies.
- Place management endpoints on a management network or protect them with Spring Security/gateway.
- Never expose exception messages, secrets, connection URLs, or customer data in health details.
- Separate permissions for overall status from permissions for viewing details if needed.
- Configuring a separate management port does not replace authentication/network policies.

If Actuator runs on a separate management port, consider adding health paths to the main server port so probes reflect actual request-handling capability. Probing only the management port can still succeed even when the main web server cannot accept traffic.

## 11. Timeouts, Caching, and Health Check Impact

The health endpoint is polled periodically by Kubernetes, load balancers, monitoring, and operators. Each check should therefore:
- Finish faster than the caller's timeout.
- Enforce explicit timeouts for every network dependency.
- Limit retries; never trigger a retry storm on every probe.
- Avoid heavy queries, table scans, or business logic with side effects.
- Avoid chaining health endpoints across multiple modules when checking the required dependency directly suffices.
- Use short caching or background-updated state when checks are expensive, while weighing state freshness.

If a health indicator takes several seconds, it can cause probe timeouts and make Kubernetes remove healthy instances from service. Set proper timeouts and monitor health check execution time as an operational signal.

Health groups can configure cache time-to-live for endpoint read operations. Do not cache readiness for too long when dependency state changes rapidly; conversely, hitting external APIs too frequently can amplify load during an ongoing incident.

## 12. Common Troubleshooting Scenarios

| Symptom | Common Cause | How to Resolve |
| --- | --- | --- |
| `/actuator/health` stays `UP` even when payment gateway fails | No custom indicator for that dependency, or indicator not in the group | Check bean, contributor ID, and health group |
| `/actuator/health/payment` returns 404 | Group not declared or wrong include ID | Check `management.endpoint.health.group.payment` |
| Application fails to start due to health group | Group includes/excludes a nonexistent contributor | Fix the ID; do not disable validation just to mask config errors |
| Kubernetes repeatedly restarts all replicas | Liveness checks a shared database/gateway | Keep only internal state in liveness; move dependency checks to readiness if appropriate |
| Instances removed from service when Redis fails | Readiness depends on Redis despite having a fallback | Check only dependencies strictly required to serve requests |
| Health endpoint times out | Indicator calls an external API without timeout or retries excessively | Set short timeouts, cap retries, and use lightweight probes |
| Details are hidden | `show-details` defaults to `never` or caller lacks required role | Use `when-authorized`, configure roles, and authenticate |
| `/actuator/modulith` returns 404 | Missing Modulith actuator/Insight starter or endpoint not exposed | Check dependencies and `management.endpoints.web.exposure.include` |
| Module graph exists but no module spans appear | Actuator present without observability or tracing pipeline | Add observability support and configure Micrometer Tracing/exporter |
| Module health reports `UP` yet requests still fail | Indicator checks only one dependency, not real business paths | Combine logs, traces, metrics, and appropriate synthetic tests |
| Module event metric increases yet event handling fails | Metric tracks publication, not listener completion | Check publication registry, listener metrics, and traces |
| Management port probe succeeds while app port fails | Management server uses separate web infrastructure | Add additional health paths on the main server port |

## 13. Recommended Operational Workflow

When deploying a Spring Modulith application to Kubernetes or container environments:

1. **Enable Actuator and Insight:** add a compatible starter and confirm `health` and `modulith` endpoints are registered.
2. **Define module health intentionally:** pick dependencies that truly govern serving capability; set safe timeouts and details.
3. **Configure health groups:** separate liveness, readiness, and per-module diagnostic groups.
4. **Configure Kubernetes probes:** use the right paths on the main server port; consider `startupProbe` for slow-starting apps.
5. **Protect management endpoints:** expose only needed health/modulith endpoints, and apply authentication and network policies.
6. **Verify the module graph:** confirm static dependencies match the intended architecture.
7. **Check module spans/event metrics:** verify runtime activity and event volume.
8. **Connect a tracing backend:** use traces to pinpoint modules, methods, and dependencies causing errors or latency.
9. **Run failure drills:** make an optional dependency unavailable and verify readiness still passes; make a mandatory dependency unavailable and verify the health group reflects it accurately.
10. **Monitor health check cost:** track response times, timeouts, and dependency call rates.

## 14. Practice Exercise

A Spring Boot application has `order`, `payment`, and `notification` modules. The `order` module needs a database to create orders. The `payment` module needs a payment gateway to authorize payments. The `notification` module sends emails asynchronously with retries.

**Tasks:**

1. Write a `HealthIndicator` for the payment gateway.
2. Create a `payment` health group containing only the payment indicator.
3. Configure readiness to include `readinessState` and `paymentModule`.
4. Explain why the database and payment gateway should not be placed in liveness.
5. Explain why `notification` failures do not necessarily make the entire application unready.
6. Enable `/actuator/modulith` and describe what information can be read from it.
7. Outline how to combine the module graph, health, event metrics, and traces when users report slow payments.

**Suggested Answers:**

- The payment indicator calls a lightweight health probe with a short timeout, returning `UP` when the gateway is ready and `OUT_OF_SERVICE` or `DOWN` when the essential dependency is unavailable.
- The `payment` health group includes ID `paymentModule`; readiness includes `readinessState,paymentModule` only when the gateway is mandatory for the instance to accept traffic.
- Liveness reflects internal process state; external dependency failures should not trigger Kubernetes to restart every replica.
- `notification` has retry/outbox and does not block order creation, so it can report errors independently without failing `order` readiness.
- Modulith actuator provides module technical names, packages, display names, and dependencies; it does not report module health.
- Use health to check current dependency state, the module graph to confirm relationships, traces to find slow spans, and event metrics to observe published event volume.

## 15. Key Takeaways

**Health indicators answer whether a component can serve; module observability explains structure and behavior across modules.** Spring Boot Actuator collects `HealthContributor` beans, aggregates status, and provides health groups for liveness/readiness. Spring Modulith Actuator publishes module structure; module spans and event metrics show real interactions and activity.

Enabling Spring Modulith does not automatically give every module a health status. Define indicators around critical dependencies and module serviceability, place them in the right health groups, keep liveness independent of external dependencies, bound check durations, and protect health details. In operations, combine **health**, **the module graph**, **event metrics**, and **traces** to determine whether the application is ready, which modules are invoked, and where problems occur.

## References

1. [Spring Boot 4 – Actuator Endpoints](https://docs.spring.io/spring-boot/4.0/reference/actuator/endpoints.html): `HealthContributor`, custom `HealthIndicator`, Health Groups, Kubernetes probes, endpoint exposure, and security.
2. [Spring Boot 4 – HealthContributor API](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/health/contributor/HealthContributor.html): health contributor abstractions.
3. [Spring Boot 4 – HealthIndicator API](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/health/contributor/HealthIndicator.html): custom health indicator contract.
4. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, application module actuator, module spans, and event metrics. Select docs matching your project's compatible stable version.
5. [Spring Modulith – ApplicationModulesEndpoint API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/actuator/ApplicationModulesEndpoint.html): endpoint publishing application module structure.
6. [Kubernetes – Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): how kubelet uses probes to manage container lifecycles.
