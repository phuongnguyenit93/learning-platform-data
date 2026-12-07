# Controlling Which Metric Groups Are Enabled or Disabled via Application Configuration

## Why Control Metric Groups?

In Spring Boot, Micrometer can collect metrics from many sources: JVM, process, operating system, HTTP server/client, connection pools, caches, executors, and custom application business instrumentation. These binders and components typically register meters when the application context initializes.

Not every environment needs every metric group. A service running in a container may only need a subset of JVM and HTTP metrics; a batch processing worker may need queue depth and processing time; a test environment may want to disable an expensive or irrelevant instrumentation group.

Configuration-driven control lets an application select which metric groups to collect without modifying business code on every deployment. There are three common control layers:

1. **Per-meter-name configuration:** use Spring Boot properties such as `management.metrics.enable` to allow or deny specific meter names.
2. **Prefix-based group filtering:** use `MeterFilter` to block or allow a group of meters by prefix.
3. **Conditional instrumentation initialization:** use `ConditionalOnProperty` to instantiate optional binders or metrics components only when enabled by configuration.

These three approaches take effect at different times. Configuration properties and filters decide whether a meter is registered in the registry; bean conditions decide whether the instrumentation itself is instantiated. Hiding an Actuator endpoint is a separate concern and does not mean metrics collection has stopped.

## Common Metric Groups in Spring Boot

A Spring Boot application can collect many groups of metrics:

| Group | Example meters | Purpose |
|---|---|---|
| JVM | `jvm.memory.used`, `jvm.threads.live`, `jvm.gc.pause` | Monitor heap, threads, and garbage collection |
| Process | `process.cpu.usage`, `process.files.open` | Observe process resource usage |
| System | `system.cpu.usage`, `system.load.average.1m` | Observe operating system load |
| HTTP server | `http.server.requests` | Measure request count and duration |
| HTTP client | `http.client.requests` | Track outbound HTTP calls |
| Executor | `executor.active`, `executor.queued` | Monitor thread pools and queues |
| Connection pool | `hikaricp.connections.active` | Monitor connection pools |
| Cache | `cache.gets`, `cache.puts`, `cache.evictions` | Monitor cache efficiency |
| Business | `orders.completed`, `payments.failed` | Measure business events |

Exact meter names depend on the binder, library, Spring Boot version, and Micrometer version. Before configuring enable/disable rules, inspect the actual names in the registry or metrics endpoint. Do not infer names solely from group names in the table.

## Controlling by Meter Name with `management.metrics.enable`

### Allowing or Denying Specific Meter Names

Spring Boot provides `management.metrics.enable` to control whether a meter name is accepted. Values can be set in `application.yml`:

~~~yaml
management:
  metrics:
    enable:
      all: true
      jvm.memory.used: false
      process.cpu.usage: false
~~~

In this example, metrics are allowed by default via the `all` setting, while the two specified meter names are disabled. This works well when you need to control a few specific meters without blocking an entire group.

To use an allow-list, start with `all=false` and enable the required meters:

~~~yaml
management:
  metrics:
    enable:
      all: false
      http.server.requests: true
      jvm.memory.used: true
      jvm.threads.live: true
~~~

Verify this configuration against the Spring Boot version in use and the meter names registered by actual instrumentation. This configures by meter name; it does not automatically understand application business groups unless those groups are represented by matching names or filters.

### Do Not Confuse Meter Names with Exported Names

A Micrometer registry may apply a NamingConvention when mapping meters to a backend. For example, dot-separated names in the application may become underscore-separated names in Prometheus. `management.metrics.enable` is evaluated against Micrometer's meter identity; use the application meter name in configuration, rather than copying an exporter-normalized name if they differ.

When metric names come from a third-party library, inspect the Actuator endpoint or registry in a test environment before writing properties. If the name does not match, the configuration will not disable the intended meter.

## Using MeterFilter to Control an Entire Group by Prefix

### Blocking a Group of Meters

When you want to disable all meters sharing a prefix, MeterFilter provides factory methods like `denyNameStartsWith`. For example, disabling the JVM group:

~~~java
@Configuration(proxyBeanMethods = false)
public class MetricsFilterConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "app.metrics.groups",
        name = "jvm",
        havingValue = "false"
    )
    MeterFilter disableJvmMetrics() {
        return MeterFilter.denyNameStartsWith("jvm.");
    }
}
~~~

Application configuration:

~~~yaml
app:
  metrics:
    groups:
      jvm: false
~~~

When `jvm=false`, Spring creates a MeterFilter that denies meters whose names start with `jvm.`. Other groups continue to be evaluated by the remaining filters.

The same pattern applies to custom meter groups:

~~~java
@Bean
@ConditionalOnProperty(
    prefix = "app.metrics.groups",
    name = "legacy",
    havingValue = "false"
)
MeterFilter disableLegacyMetrics() {
    return MeterFilter.denyNameStartsWith("legacy.");
}
~~~

Prefixes must be chosen deliberately so they do not overlap unintentionally. If a group's names do not follow a uniform prefix, write a custom MeterFilter that inspects `Meter.Id` by name or tags.

### Block Only the Target Group and Let Other Filters Run

A MeterFilter can return `ACCEPT`, `DENY`, or `NEUTRAL`. `NEUTRAL` allows subsequent filters to continue evaluating. `DENY` rejects the meter. `ACCEPT` can short-circuit filter evaluation depending on application order.

When writing a custom filter, return `DENY` only for cases that genuinely need blocking; return `NEUTRAL` for everything else. Avoid creating a filter that returns `ACCEPT` for all meters if other filters are responsible for limiting cardinality, normalizing tags, or applying shared policies.

Example of a prefix-conditional filter:

~~~java
@Bean
MeterFilter disableDebugMetrics() {
    return new MeterFilter() {
        @Override
        public MeterFilterReply accept(Meter.Id id) {
            if (id.getName().startsWith("debug.")) {
                return MeterFilterReply.DENY;
            }
            return MeterFilterReply.NEUTRAL;
        }
    };
}
~~~

If you only need a prefix check, the `denyNameStartsWith` factory method is shorter and easier to read. A custom filter fits when the policy depends on multiple conditions, such as both name and a specific tag value.

## Using ConditionalOnProperty to Skip Creating Instrumentation

### Enabling or Disabling a Business Metrics Group

MeterFilter blocks meter registration at the registry, yet the binder or component code may still be instantiated and perform some work. For optional instrumentation groups, use `ConditionalOnProperty` so the bean is not created when the group is disabled.

Example:

~~~java
@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(
    prefix = "app.metrics.groups",
    name = "business",
    havingValue = "true",
    matchIfMissing = true
)
public class BusinessMetricsConfiguration {

    @Bean
    BusinessMetrics businessMetrics(MeterRegistry registry) {
        return new BusinessMetrics(registry);
    }
}
~~~

Configuration:

~~~yaml
app:
  metrics:
    groups:
      business: true
~~~

When `business=true` or the property is omitted (due to `matchIfMissing=true`), Spring creates `BusinessMetrics`. When `business=false`, the bean is not created and the instrumentation owned by that bean registers no meters.

This approach is useful for custom binders, business-module metrics, or instrumentation with significant initialization overhead. For the condition to take effect, the metrics bean must be created through the conditional configuration; do not simultaneously annotate that same class with `@Component` elsewhere where component scanning would still register it independently.

### Bean Conditions vs. MeterFilter

| Mechanism | Primary effect | When to use |
|---|---|---|
| `management.metrics.enable` | Allow/deny meters by name | Control specific meters via application configuration |
| `MeterFilter` | Decide whether a meter is registered in the registry | Block groups by prefix, tag, or custom policy |
| `ConditionalOnProperty` | Decide whether the instrumentation bean is created | Completely disable application-managed binders or instrumentation groups |
| Endpoint exposure | Decide whether an HTTP endpoint is exposed | Protect or hide Actuator endpoints from clients |

Mechanisms can be combined. For example, `ConditionalOnProperty` disables business binders when unneeded; `MeterFilter` acts as a general guard against abnormal cardinality meters; `management.metrics.enable` controls specific built-in meters.

## Disabling Built-in Binders vs. Disabling Meters Created by Binders

Spring Boot can auto-configure many MeterBinders when dependencies and conditions match. If you only deny meters via MeterFilter, the binder may still be instantiated and have `bindTo` called; denied meters are not registered, but binder initialization logic still exists.

For built-in binders, first check whether your Boot version has a dedicated property to enable/disable the binder. Property names and the set of supported binders can vary by version. If no such property exists, use a MeterFilter by meter name to prevent the group from being registered.

For custom application binders, prefer `ConditionalOnProperty` on the configuration or bean creating the binder. This makes clear which group is disabled and avoids initializing unnecessary instrumentation.

Do not remove the Actuator dependency merely to disable a metrics group. Actuator also provides health, info, and other operational endpoints. Control metric groups at the layer matching your goal.

## Disabling Metrics Is Not Hiding the Prometheus or Metrics Endpoint

An application can continue exposing `/actuator/prometheus` or other metrics endpoints even when a group of meters has been denied. The endpoint still exists and exports the remaining meters.

Conversely, hiding an endpoint from HTTP exposure does not automatically stop instrumentation. Meters can still be registered and exported through a push registry such as OTLP or sent to another backend.

For example, exposure configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

This configuration controls which endpoints are exposed over the web. It does not replace `management.metrics.enable` or `MeterFilter`. If the application uses OTLP push, not exposing the Prometheus endpoint does not stop the OTLP registry from sending metrics.

Separate three questions:

1. Does instrumentation create meters?
2. Does the registry accept and export meters?
3. Is the HTTP endpoint exposed and accessible?

Each question has a different configuration and operational purpose.

## Configuring Multiple Groups in One Application

You can standardize configuration group names so operators can easily toggle them per environment:

~~~yaml
app:
  metrics:
    groups:
      jvm: true
      business: true
      diagnostics: false
      experimental: false
~~~

The `business` group can be controlled with `ConditionalOnProperty`. The `diagnostics` or `experimental` groups can use similar bean conditions. The built-in JVM group can be blocked with `MeterFilter` when `jvm=false`.

Example filter configuration for JVM:

~~~java
@Bean
@ConditionalOnProperty(
    prefix = "app.metrics.groups",
    name = "jvm",
    havingValue = "false"
)
MeterFilter disableJvmMetrics() {
    return MeterFilter.denyNameStartsWith("jvm.");
}
~~~

Example bean configuration for diagnostics:

~~~java
@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(
    prefix = "app.metrics.groups",
    name = "diagnostics",
    havingValue = "true"
)
class DiagnosticsMetricsConfiguration {

    @Bean
    DiagnosticsMetrics diagnosticsMetrics(MeterRegistry registry) {
        return new DiagnosticsMetrics(registry);
    }
}
~~~

These group names are a configuration contract defined by the application itself. Spring Boot does not automatically understand `app.metrics.groups.jvm` or `app.metrics.groups.business` unless the application declares the corresponding bean conditions or filters.

## When Configuration Takes Effect

### Startup Configuration

Properties and MeterFilters are typically applied during registry creation and meter registration. Therefore, decide metric groups before binders or components begin creating meters.

If meters were already registered before a filter was applied, adding the filter afterward does not automatically remove existing meters. Similarly, changing properties in `Environment` after the application is running does not guarantee the registry re-applies filters or removes old meters.

In standard Spring Boot usage, the simplest and most predictable operation is to configure via profiles or environment variables and start the application with the desired metrics policy.

### Changing Configuration at Runtime

Do not treat `management.metrics.enable` or a static `MeterFilter` as a hot toggle switch. Filters are consulted when a meter is registered; they do not automatically scan and remove already created meters.

If dynamic toggling is required, you must design dedicated instrumentation and registry management. You can use a state-coordinating component, stop recording into optional groups, or manage removing/re-registering meters via controlled APIs and lifecycle. However, removing meters can create data gaps or cause counter series to reset. Determine the impact on dashboards, alerts, and backends before enabling such a mechanism.

For most applications, profile-based configuration and controlled restarts are the simpler choice for changing metric groups.

## Multiple MeterRegistries and CompositeMeterRegistry

An application may export the same meters to multiple backends, such as Prometheus and OTLP. Filters must be applied to the registry receiving the meters. Spring Boot can configure registries automatically, while manually created registries must be configured separately if they bypass that auto-configuration.

When using CompositeMeterRegistry, verify which registry holds the filter and whether meters are registered on the composite or a component registry. Do not assume a MeterFilter attached to one custom registry automatically applies to every other registry in the process.

When the same meter is exported to multiple backends, verify the enable/disable policies are consistent. If Prometheus receives a meter while OTLP does not, the two registries may have different filters or configurations. If one registry blocks it while another accepts it, dashboards across backends will be inconsistent.

## Testing Group Enable/Disable Configuration

### Testing Prefix Filters

You can use SimpleMeterRegistry to verify that meters in a blocked group do not appear:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

registry.config()
    .meterFilter(MeterFilter.denyNameStartsWith("jvm."));

registry.counter("jvm.gc.events").increment();
registry.counter("business.orders.completed").increment();

assertThat(registry.getMeters())
    .extracting(meter -> meter.getId().getName())
    .containsExactly("business.orders.completed");
~~~

Denied meters typically return a corresponding no-op meter. Calling `increment` still executes, but the meter is not added to the registry and does not appear in scrapes.

### Testing Bean Conditions

With a Spring Boot test, create the application context under both configurations:

- `business=true`: the `BusinessMetrics` bean exists and business meters are registered.
- `business=false`: the bean does not exist and business meters owned by that bean are not created.

Do not only check the bean; also check `MeterRegistry` to confirm whether meters actually exist or not. A bean may exist without registering expected meters if another registry or filter denies them.

### Testing `management.metrics.enable` Properties

Test properties with an application context test or integration test on the actual Spring Boot version:

1. Set `all=true` and confirm allowed meters appear.
2. Set a specific meter name to `false` and confirm the meter is denied.
3. Set `all=false` and re-enable needed meters to verify allow-listing.
4. Confirm property names match `Meter.Id.getName()` before `NamingConvention`.
5. Check the endpoint or exporter to ensure disabled meters do not appear.

Tests must use the application's actual dependencies and Boot version. Do not extrapolate results from a plain SimpleMeterRegistry when properties are applied by Spring Boot through auto-configuration.

## Tracking the Impact of Disabling a Group

Disabling a metric group can reduce meter count, time series count, memory, and ingestion cost. However, it also reduces observability. Before disabling, determine whether dashboards, alerts, or incident response runbooks rely on that group.

Some practical guidelines:

- Keep core meters supporting health and SLOs.
- Disable experimental or diagnostic metrics only when unneeded in that environment.
- Do not disable all HTTP metrics if they are the primary source of throughput and latency.
- Do not disable JVM metrics when investigating memory leaks or GC pressure.
- Document metric group configuration per environment to explain why dashboards differ.
- After changes, check whether dashboards and alerts query any disabled meters.

If a metric does not appear, determine whether it was intentionally disabled, never registered, denied by MeterFilter, or failing at the exporter. Each cause has a different remediation.

## Common Pitfalls

**Thinking hiding an endpoint disables metrics.** Endpoint exposure only controls HTTP access; instrumentation and registries may still be active.

**Thinking MeterFilter stops the entire binder.** A filter blocks meter registration; the binder may still be instantiated. Use `ConditionalOnProperty` when you need to skip creating the instrumentation bean.

**Using the wrong metric name in configuration.** `management.metrics.enable` evaluates Micrometer meter names; names normalized by an exporter may differ.

**Installing a filter after meters are registered.** Filters do not automatically delete older meters. Configuration must take effect before binders create meters.

**Returning ACCEPT for all meters in a custom filter.** An ACCEPT decision can prevent subsequent filters from being evaluated. Return NEUTRAL for meters outside the blocked group.

**Assuming property changes automatically update a running registry.** Configuration is typically applied at initialization. Dynamic changes require a dedicated lifecycle design.

**Checking only the bean without checking the registry.** A bean existing does not guarantee meters were registered or the exporter is sending data.

**Assuming one filter automatically applies to all registries.** Manually created registries may sit outside Spring Boot's configuration mechanism. Inspect each registry and composite.

**Disabling a group without reviewing dashboards and alerts.** Queries may return no data after meters are disabled. Update alerts and operational docs together.

## Metric Group Control Checklist

Before deploying enable/disable configuration, verify:

1. Which meter names belong to the metric group being controlled?
2. Can `management.metrics.enable` be used for specific names?
3. Does the group have a stable prefix suitable for `MeterFilter`?
4. Should `ConditionalOnProperty` be used to skip creating the binder or instrumentation bean?
5. Is the filter applied before meters are registered?
6. Does the filter return `NEUTRAL` for meters outside the blocked scope?
7. Do custom registries and member registries receive the same policy?
8. Is disabling meters distinguished from hiding Actuator endpoints?
9. Is configuration applied at startup or is a separate runtime mechanism required?
10. Do dashboards, alerts, and SLOs depend on the disabled group?
11. Do tests verify the bean, the registry, and the exporter output?
12. Are metric differences across environments documented?

## Conclusion

Spring Boot lets you control metrics at multiple layers. `management.metrics.enable` fits enabling/disabling meters by name; `MeterFilter` fits blocking a group by prefix or custom policy; `ConditionalOnProperty` fits skipping instantiation of optional binders or instrumentation.

Apply configuration before meters are registered, verify filters apply to the right registries, and distinguish disabling instrumentation from hiding endpoints. Changing configuration while the application is running does not automatically remove existing meters, so manage lifecycle separately if dynamic toggling is truly required. After each change, test the registry and exporter, and review dashboards, alerts, and SLOs to avoid losing critical operational signals.
