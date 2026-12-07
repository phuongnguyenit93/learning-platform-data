# Customizable Naming and Tagging Conventions for Shared Libraries

A shared Java library may be integrated into many applications, each with its own service name, deployment region, and metrics conventions. If the library hardcodes all meter names and tags, applications struggle to adjust how data is grouped; if the library automatically adds tags like request ID or full URL, cardinality can grow very quickly.

`MeterBinder` is the right integration point for a library to register its meters into an application-provided `MeterRegistry`. The library can accept a metrics convention configuration object, use it to construct meter names and tags, and then register gauges, counters, timers, or other meters. As a result, the library still owns the measurement semantics, while applications can customize identification within designed bounds.

Within the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this topic connects `MeterBinder` with naming rules, tags, Spring Boot integration, cardinality control, and instrumentation testing. Distinguish library-defined conventions from the registry's `NamingConvention`: one decides the canonical name and tags of a meter, while the other converts them into the format required by the backend.

## 1. Why Do Shared Libraries Need Customizable Conventions?

Suppose an HTTP client library is used by three applications: `catalog-service`, `billing-service`, and `notification-service`. The library needs to measure active connections and client call latency. If names and tags are hardcoded, all applications might emit the same meter name with an unsuitable grouping scheme, or be unable to distinguish different clients.

A convention lets the application supply:

- Meter name prefix, such as `acme.http.client` or `billing.outbound`.
- Library/client identification tag, such as `client=catalog-api`.
- Environment or deployment region tag if that dimension is genuinely needed in dashboards, such as `region=ap-southeast`.
- Tag keys normalized to internal standards, if the application has compatibility requirements.

| Aspect | Decided by | Example |
| --- | --- | --- |
| Measurement meaning | Library | Active connection count, request duration |
| Logical prefix and suffix of name | Convention config | `acme.http.client.connections.active` |
| Library identification tag | Application or library config | `client=catalog-api` |
| Environment/region tag | Deploying application | `region=ap-southeast` |
| Export name and character rules | Registry/backend | Prometheus may convert dots to underscores |

The library should provide sensible defaults and let applications override them. It should not force library consumers to rebuild all instrumentation just to change a prefix or tag.

## 2. MeterBinder as the Meter Registration Boundary

`MeterBinder` is an interface with the `bindTo(MeterRegistry registry)` method. Spring Boot Actuator automatically discovers beans implementing `MeterBinder` and invokes them to register meters into the configured registry. In Java applications not using Spring Boot, `bindTo` can be called directly.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

public final class ClientPoolMetricsBinder implements MeterBinder {
    private final PoolStats poolStats;
    private final ClientMetricsConvention convention;

    public ClientPoolMetricsBinder(
            PoolStats poolStats,
            ClientMetricsConvention convention) {
        this.poolStats = poolStats;
        this.convention = convention;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        // Register meters here.
    }
}
```

The binder receives `MeterRegistry` from the outside. The library should never instantiate `PrometheusMeterRegistry` or a specific registry itself, as that couples it tightly to a backend and makes testing difficult. The application decides which registry is injected; the binder only registers meters through the common API.

A binder can be bound to multiple registries, for example when an application uses a composite registry. Therefore, avoid keeping a single `Counter` or `Timer` field that gets reassigned each time `bindTo` runs and reusing that field across all registries. For binders that only register gauges backed by a state object, each registry creates its own meter pointing to the same data source. For counters/timers that need to be updated from business code, organize the recording component so handles are obtained from the right registry, or manage handles per registry.

## 3. Creating a Library Name and Tag Convention Object

A library can define a small object to manage shared prefixes and tags. The example below uses Micrometer's `Tags` to hold an immutable tag set:

```java
import io.micrometer.core.instrument.Tags;

public final class ClientMetricsConvention {
    private final String prefix;
    private final Tags commonTags;

    public ClientMetricsConvention(String prefix, Tags commonTags) {
        if (prefix == null || prefix.trim().isEmpty()) {
            throw new IllegalArgumentException("prefix must not be blank");
        }
        String normalizedPrefix = trimDots(prefix.trim());
        if (normalizedPrefix.isEmpty()) {
            throw new IllegalArgumentException("prefix must contain a name");
        }
        this.prefix = normalizedPrefix;
        this.commonTags = commonTags == null ? Tags.empty() : commonTags;
    }

    public String name(String logicalName) {
        if (logicalName == null || logicalName.trim().isEmpty()) {
            throw new IllegalArgumentException("logicalName must not be blank");
        }
        String normalizedName = trimDots(logicalName.trim());
        if (normalizedName.isEmpty()) {
            throw new IllegalArgumentException("logicalName must contain a name");
        }
        return prefix + "." + normalizedName;
    }

    public Tags tags() {
        return commonTags;
    }

    private static String trimDots(String value) {
        int start = 0;
        int end = value.length();
        while (start < end && value.charAt(start) == '.') start++;
        while (end > start && value.charAt(end - 1) == '.') end--;
        return value.substring(start, end);
    }
}
```

The application creates a convention according to its own configuration:

```java
ClientMetricsConvention convention = new ClientMetricsConvention(
        "acme.http.client",
        Tags.of(
                "client", "catalog-api",
                "region", "ap-southeast"));
```

The binder calls `convention.name("connections.active")` to produce the canonical name `acme.http.client.connections.active`, and calls `convention.tags()` to attach common tags. If an application needs a different prefix, it creates a different convention without modifying library code.

In a production library, you should also validate that tag keys are non-empty, tag values are non-null, and there are no duplicate keys. Prefixes should be configured at startup, never derived from request data. Logical names controlled by the library should remain stable across releases.

## 4. Registering Meters Using the Convention in MeterBinder

The complete example below registers two gauges for a connection pool. `PoolStats` is an abstraction supplied by the library or an application adapter:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

public final class ClientPoolMetricsBinder implements MeterBinder {
    private final PoolStats poolStats;
    private final ClientMetricsConvention convention;

    public ClientPoolMetricsBinder(
            PoolStats poolStats,
            ClientMetricsConvention convention) {
        this.poolStats = poolStats;
        this.convention = convention;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder(
                        convention.name("connections.active"),
                        poolStats,
                        PoolStats::activeConnections)
                .description("Current active connections in the client pool")
                .tags(convention.tags())
                .register(registry);

        Gauge.builder(
                        convention.name("connections.max"),
                        poolStats,
                        PoolStats::maxConnections)
                .description("Maximum configured connections in the client pool")
                .tags(convention.tags())
                .register(registry);
    }
}
```

Example state abstraction:

```java
public interface PoolStats {
    double activeConnections();
    double maxConnections();
}
```

The gauge retains a reference to `poolStats` and reads values when the registry collects metrics. The state object must live at least as long as the meter and must retain a strong reference. Never pass a temporary object and allow it to be reclaimed by the garbage collector.

Meters registered by the same binder share the prefix and tags, while keeping distinct suffixes. If you want to add per-meter tags, add them on the builder and ensure keys do not collide with the common tags.

## 5. Customizing Tag Keys and Values

Some organizations want to change tag keys as well. For instance, the library defaults to `client`, while an internal platform requires `remote_service`. You can let the application build `Tags` with the appropriate keys:

```java
Tags applicationTags = Tags.of(
        "remote_service", "catalog-api",
        "deployment_region", "ap-southeast");

ClientMetricsConvention convention = new ClientMetricsConvention(
        "platform.outbound.http",
        applicationTags);
```

Meters registered under this convention will use the prefix `platform.outbound.http` and the two configured tag keys. This is library-side customization prior to meter registration.

Do not let library users supply arbitrary tags from every request. Only allow key/value customization at the application configuration level, using values that remain stable over the process lifetime. If per-operation tagging is needed, define a finite operation set such as `get`, `post`, `health-check` rather than storing full URLs or dynamic method names.

## 6. Integrating the Convention into Spring Boot

A Spring Boot application can declare the convention and binder as beans. Spring Boot Actuator will call `bindTo` on the binder and pass the auto-configured registry:

```java
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ClientMetricsConfiguration {
    @Bean
    ClientMetricsConvention clientMetricsConvention() {
        return new ClientMetricsConvention(
                "acme.http.client",
                Tags.of(
                        "client", "catalog-api",
                        "region", "ap-southeast"));
    }

    @Bean
    MeterBinder clientPoolMetricsBinder(
            PoolStats poolStats,
            ClientMetricsConvention convention) {
        return new ClientPoolMetricsBinder(poolStats, convention);
    }
}
```

In a real application, `prefix`, client name, and region values should come from configuration such as `@ConfigurationProperties` or environment variables. Do not hardcode deployment environments inside a shared library. The `PoolStats` bean must be provided by the connection pool or corresponding adapter.

Example application configuration YAML:

```yaml
observability:
  client:
    metrics:
      prefix: acme.http.client
      client-tag-key: client
      client-name: catalog-api
      region-tag-key: region
      region: ap-southeast
```

The application's properties class can convert these values into a `ClientMetricsConvention`. The library should provide constructors taking a convention or options object, rather than directly reading framework-specific configuration files if the library is designed to be Spring-independent.

## 7. Distinguishing Library Convention, NamingConvention, and MeterFilter

These three mechanisms can all affect names and tags, but operate at different layers:

| Mechanism | Timing / Role | Scope of impact |
| --- | --- | --- |
| Library's `ClientMetricsConvention` | Before meter registration; produces canonical names and tags used by the binder | Meters registered by that library |
| `NamingConvention` | When the registry converts names and tags to backend format | Registry export rules, such as converting dots to underscores |
| `MeterFilter` | During registration; can deny or transform `Meter.Id` | Meters passing through the registry where the filter is attached |

For example, the binder registers the canonical name `acme.http.client.connections.active`. A Prometheus registry may publish it as `acme_http_client_connections_active`. The library does not need to convert dots to underscores itself; that is the registry's responsibility.

If an application wants to rename a tag key globally or drop a group of meters, it can use `MeterFilter`. However, filters configured at the registry level can affect meters from other libraries. For conventions specific to one library, passing a convention into the binder is easier to control and less prone to unintended side effects.

Do not use the registry's `NamingConvention` to alter meter semantics. Naming convention primarily normalizes export syntax; it is not an API for configuring per-library prefixes and tags.

## 8. Avoiding Name and Tag Collisions

When multiple instances of a library or multiple clients register meters, names and tags must uniquely distinguish the measured target. With the same name and same tag set, Micrometer treats them as the same meter ID and may return the existing meter. If two distinct state sources accidentally share an ID, dashboards will merge them into a single data series.

For example, two distinct clients need distinguishing tags:

```java
ClientMetricsConvention catalogConvention = new ClientMetricsConvention(
        "acme.http.client",
        Tags.of("client", "catalog-api"));

ClientMetricsConvention billingConvention = new ClientMetricsConvention(
        "acme.http.client",
        Tags.of("client", "billing-api"));
```

Two meters with the same name but different `client` tags are two distinct meter IDs. Conversely, avoid generating meter names containing dynamic client IDs on every request; using stable tags enables backends to aggregate along the client dimension.

Clarify which common tags are added by the application and which tags are added by the binder. Avoid repeating the same key with different values. With registry-level `commonTags`, coordinate with binder tags to avoid duplicate tags or unpredictable meter IDs.

## 9. Controlling Cardinality in Shared Libraries

Because a library is integrated into many applications, it can amplify a tag's cardinality across many instances. Tags should represent analytical dimensions with a finite value set:

| Appropriate tag | Tag to avoid |
| --- | --- |
| `client=catalog-api` | `request_id=...` |
| `region=ap-southeast` | `user_id=...` |
| `operation=get` | `url=/orders/12345` |
| `outcome=success` | `exception_message=...` |
| `pool=primary` | `connection_id=...` |

The library should document allowed tag keys and vocabularies. If the application wants to add custom tags, restrict them to startup configuration and specify a clear maximum value count. Never expose callbacks that pull tags from requests without normalization.

You can use `MeterFilter.maximumAllowableTags(...)` at the registry level as an additional safeguard. Still, registry limits do not replace a tagging contract in the library: users still need to know which tags are stable and which can cause time series counts to spike.

## 10. Testing the Convention and Binder

`SimpleMeterRegistry` is suitable for verifying that a binder registers the right names, tags, and gauge values. Tests can create two different conventions to prove the same library can be configured for two applications:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class ClientPoolMetricsBinderTest {
    @Test
    void registersMetersUsingConfiguredPrefixAndTags() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            AtomicInteger active = new AtomicInteger(3);
            PoolStats stats = new PoolStats() {
                @Override
                public double activeConnections() {
                    return active.get();
                }

                @Override
                public double maxConnections() {
                    return 20;
                }
            };

            ClientMetricsConvention convention = new ClientMetricsConvention(
                    "acme.http.client",
                    Tags.of("client", "catalog-api", "region", "ap-southeast"));

            new ClientPoolMetricsBinder(stats, convention).bindTo(registry);

            double current = registry.get(
                            "acme.http.client.connections.active")
                    .tags("client", "catalog-api", "region", "ap-southeast")
                    .gauge()
                    .value();

            assertThat(current).isEqualTo(3.0);

            active.set(7);

            double updated = registry.get(
                            "acme.http.client.connections.active")
                    .tags("client", "catalog-api", "region", "ap-southeast")
                    .gauge()
                    .value();

            assertThat(updated).isEqualTo(7.0);
        }
    }
}
```

This test verifies the canonical name, tags, and that the gauge reads updated state. You can add tests with different prefixes or tag keys to verify customizability. Also verify that two clients with the same prefix but different tags produce two separate meter IDs.

Unit tests with `SimpleMeterRegistry` do not verify registry-normalized names or backend output. If you need to check Prometheus, add integration tests with `PrometheusMeterRegistry` or the `/actuator/prometheus` endpoint and assert the exported name, labels, and values.

## 11. Common Pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Hardcoding prefixes and tags in the binder | Applications cannot integrate using their own conventions | Accept convention/options via constructor |
| Library creates a concrete registry itself | Tightly coupled to a backend and hard to test | Accept `MeterRegistry` externally via `bindTo` |
| Confusing library conventions with `NamingConvention` | Canonical names get mixed with export rules | Separate name/tag construction from backend normalization |
| Using the same name and tags for two distinct state sources | Meters get merged unintentionally | Add a stable identifying tag such as `client` or `pool` |
| Putting request IDs or raw URLs in tags | Cardinality spikes sharply | Use a finite vocabulary or route template |
| Keeping a single Counter/Timer field in a multi-registry binder | Later binds overwrite handles from earlier registries | Manage handles per registry or separate binder and recorder |
| Gauge references an object no longer alive | Gauge values become unreliable | Keep the source object alive for the binder's lifetime |
| Changing tag keys without updating dashboards | Existing queries stop matching labels | Manage changes as a metrics contract change |

## 12. Process for Designing Library Conventions

When building a shared library with instrumentation, follow this sequence:

1. Identify the measurements the library needs to expose and assign stable logical names.
2. Choose appropriate meter types: gauge for state, counter for cumulative events, timer for durations, summary for numeric distributions.
3. Define a default prefix and a low-cardinality default tag set.
4. Create an options or convention object so applications can customize prefixes, tag keys, and tag values at startup.
5. Implement `MeterBinder` accepting the convention along with the state object; register meters into the passed-in registry.
6. Avoid depending on a concrete registry and avoid reading application environment configs directly in the core library.
7. Write unit tests with `SimpleMeterRegistry` for names, tags, types, and values.
8. Test export using an actual registry adapter if backend names and labels are part of the operational contract.
9. Document tags, vocabularies, expected cardinality, and the impact of changing prefixes or keys.

`MeterBinder` lets a library register instrumentation into the application's registry without owning the backend. A convention object passed into the binder enables applications to customize canonical names and tags to match internal standards, while the library preserves the meaning of the measurements. By separating library conventions, registry naming conventions, and `MeterFilter` policies, shared instrumentation becomes easier to integrate, test, and maintain.
