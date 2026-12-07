# Name mismatches between Java code, Actuator, and backend systems

A single metric can appear under different names at each layer of an observability system. In Java code, Micrometer typically uses lowercase dot-separated names. Spring Boot Actuator uses the canonical meter name for lookups. The target registry applies its own naming convention, which can change separators, normalize characters, and add units or suffixes by meter type. The receiving system may also apply its own namespace, mapping, or display rules.

Therefore, seeing **http.server.requests** in Java while not finding that string in Prometheus is not enough to conclude the metric is missing. You need to identify which layer changed the name, then compare the Meter ID, Actuator response, and actual export payload.

This lesson belongs to the Troubleshooting chapter of the Micrometer module: using counters, gauges, timers, distribution summaries, and controlled tags; integrating Spring Boot; exporting metrics to monitoring systems; and interpreting measurements consistently.

## Objectives

After this lesson, you can:

- Distinguish the name in Java calls, the Meter ID name, the Actuator lookup name, and the export name.
- Explain why the same meter has different names in Prometheus, Atlas, Graphite, or InfluxDB.
- Distinguish NamingConvention from MeterFilter.
- Inspect metrics with `/actuator/metrics` and `/actuator/prometheus`.
- Identify the impact of MeterRegistryCustomizer, common tags, and specific registries.
- Recognize unit suffixes, meter types, and tag normalization.
- Detect metrics that were renamed, denied, registered into another registry, or merged due to missing tag filters.
- Write tests verifying Meter IDs and exported data.
- Establish a repeatable investigation workflow when metric names do not match.

## Which naming layers does a metric pass through?

Do not treat the name string shown across all tools as a single value. A meter passes through these layers:

| Layer | Where observed | Meaning |
|---|---|---|
| Instrumentation name | Java builder, annotation, or binder | The name string requested by code for registration |
| Meter ID | Meter.getId() in the registry | Meter identity after transformations by MeterFilter |
| Actuator name | /actuator/metrics/{name} | Canonical name used to look up the meter in the Spring-managed registry |
| Export name | /actuator/prometheus, OTLP, or other registry | Name converted according to the target registry's NamingConvention |
| Backend name | Prometheus, Grafana, Atlas, Datadog, or other platform | Name processed by ingestion, namespace, or UI rules of the receiving system |

Two mechanisms are commonly confused:

- MeterFilter can modify the Meter ID before the meter is registered, such as renaming the meter or tags.
- NamingConvention converts names and tags to the target registry's convention upon export. It does not necessarily change the canonical name code uses to look up the meter.

The Spring Boot metrics endpoint looks up meters by the canonical name in Meter ID, which usually matches the name in code unless a MeterFilter renames it. This endpoint does not use names normalized specifically for a monitoring backend. For example, if `jvm.memory.max` is displayed as `jvm_memory_max` by Prometheus, the selector at `/actuator/metrics` remains `jvm.memory.max`. If a MeterFilter renames the Meter ID to `business.payment.calls`, the Actuator selector must also use the post-filter name.

## Example: one Timer name, many export names

Micrometer recommends lowercase dot-separated names:

~~~java
Timer authorizationTimer = Timer.builder(
        "business.payment.authorization"
    )
    .description("Duration of authorization processing")
    .tag("provider", "gateway-a")
    .register(registry);
~~~

The canonical name of the meter is `business.payment.authorization` unless a filter renames it. Upon export, each registry applies its own convention. An example illustrated by Micrometer documentation for the Timer `http.server.requests`:

| Receiving system | Name per naming convention |
|---|---|
| Prometheus | http_server_requests_duration_seconds |
| Atlas | httpServerRequests |
| Graphite | http.server.requests |
| InfluxDB | http_server_requests |

With Prometheus, a Timer may be represented by a metric family with samples such as count, sum, and bucket depending on distribution configuration. Thus, the base name can appear with suffixes such as `_count`, `_sum`, or `_bucket`. Exact names and suffixes depend on meter type, unit, histogram configuration, and registry version.

For a Counter, Prometheus typically uses the `_total` suffix to represent cumulative counts. For instance, the canonical name `business.payment.authorizations` may be displayed as `business_payment_authorizations_total`. Do not manually append `_total` to the Java name just because you see that suffix in Prometheus; the registry may apply it automatically and produce duplicate suffixes.

## Why do Actuator and Prometheus use different names?

Spring Boot provides two endpoints commonly used during investigation:

- `/actuator/metrics`: diagnostic endpoint looking up meters by canonical name and tags.
- `/actuator/prometheus`: exposition endpoint for Prometheus, using the Prometheus registry's format and naming convention.

For example, a meter registered under the name `business.payment.authorization`:

~~~text
GET /actuator/metrics/business.payment.authorization
~~~

When filtering by a tag:

~~~text
GET /actuator/metrics/business.payment.authorization?tag=provider:gateway-a
~~~

Accessing `/actuator/metrics` without passing a name lists available meter names. When passing a name, the response can contain `measurements` and `availableTags`. The measured value is the statistical aggregate of meters matching the name and filtered tags. Omitting tags may sum multiple providers or outcomes into the same measurement.

Prometheus scrape endpoint:

~~~text
GET /actuator/prometheus
~~~

On this endpoint, look for the normalized name, such as `business_payment_authorization_duration_seconds` or the corresponding samples. Do not use the dot-separated canonical name to search inside exposition if the registry converts to snake case.

### Enabling endpoints for diagnostics

Metrics endpoints are not necessarily exposed over HTTP by default. You can explicitly configure the needed endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

To use `/actuator/prometheus`, the application needs the corresponding Prometheus registry, typically the `micrometer-registry-prometheus` dependency. The endpoint must also be permitted by the application's access and security configuration.

In production environments, expose only necessary endpoints and apply proper authentication and authorization. Do not open all of Actuator just to inspect one metric name.

## Distinguishing NamingConvention and MeterFilter

These two mechanisms solve two different problems:

| Mechanism | Timing and scope | Example |
|---|---|---|
| NamingConvention | Converts names/tags per a single registry's convention during export | http.server.requests becomes http_server_requests_duration_seconds on Prometheus |
| MeterFilter | Accepts, denies, alters Meter ID, or configures statistics upon registration | Renames meters, adds/drops tags, or limits tag values |

### NamingConvention

Each Micrometer registry has a naming convention tailored to its target system. A registry may convert dots to underscores, strip invalid characters, or convert names to camel case. Rules may also apply to tag keys.

Do not change names in code to snake case just to fit one backend. Dot notation is Micrometer's portable convention; each registry is responsible for converting to the form appropriate for its backend.

Only customize the naming convention when the receiving system has a specific requirement. You can set a custom convention on a registry:

~~~java
registry.config().namingConvention(myNamingConvention);
~~~

If the application has multiple registries, specify which registry needs the custom convention. Do not assume a naming convention change for Prometheus should also apply to Graphite or OTLP.

### MeterFilter

MeterFilter affects the Meter ID before the meter is registered. Example renaming a group of meters:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(new MeterFilter() {
    @Override
    public Meter.Id map(Meter.Id id) {
        if (id.getName().equals("legacy.payment.calls")) {
            return id.withName("business.payment.calls");
        }
        return id;
    }
});
~~~

Renaming a tag key can use a helper:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(
    MeterFilter.renameTag(
        "business.payment",
        "provider",
        "gateway"
    )
);
~~~

After this filter, the Meter ID has the `gateway` tag; lookup code or dashboards must use the post-transformation key.

Similarly, if a filter renames `legacy.payment.calls` to `business.payment.calls`, Actuator will look up the meter by the new Meter ID name. NamingConvention will still convert that name according to the registry's convention upon export. MeterFilter only takes effect when the meter is registered; adding a filter after a meter already exists does not retroactively rename the existing meter's Meter ID. Therefore, configure filters and common tags before binders or components register meters.

Some commonly used filters:

~~~java
registry.config()
    .meterFilter(MeterFilter.commonTags(
        "service", "checkout",
        "region", "ap-southeast-1"
    ))
    .meterFilter(MeterFilter.ignoreTags("legacy.tag"));
~~~

`commonTags` adds shared dimensions. `ignoreTags` drops the specified tag keys. `replaceTagValues` can normalize certain tag values. `maximumAllowableTags` limits the number of tag values for a meter prefix and tag key.

Filters are applied in registration order. If a filter denies a meter, the registry returns a NOOP meter; code can still call `increment()` or `record()`, but the data is discarded. When a metric does not appear, inspect accept/deny filters as well, not just names.

MeterFilter should behave statically based on Meter ID. If you need tags that depend on request context, attach tags in instrumentation or use an appropriate Observation convention/filter rather than turning MeterFilter into a per-request dynamic processor.

## Checking the Meter ID before checking export names

When a backend name differs from expectations, the first step is to inspect the Meter ID existing in the registry used by the application.

Example:

~~~java
Counter counter = Counter.builder("business.payment.authorizations")
    .description("Number of recorded authorizations")
    .tag("provider", "gateway-a")
    .register(registry);

Meter.Id id = counter.getId();

System.out.println("name=" + id.getName());
System.out.println("tags=" + id.getTags());
System.out.println("type=" + id.getType());
System.out.println("baseUnit=" + id.getBaseUnit());
~~~

If `id.getName()` already differs from the name in the builder, inspect MeterFilter or customizers. If `id.getName()` is still the canonical name while the backend displays a different string, inspect NamingConvention and the receiving system's rules.

Do not dump the entire list of meters on every request or on a production hot path. Listing the full registry is only suitable for tests, controlled diagnostic endpoints, or a bounded one-off investigation.

### Testing Meter ID with SimpleMeterRegistry

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MeterNameTest {

    @Test
    void keepsCanonicalNameAndExpectedTag() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter counter = Counter.builder("business.payment.authorizations")
            .tag("provider", "gateway-a")
            .register(registry);

        Meter.Id id = counter.getId();

        assertEquals("business.payment.authorizations", id.getName());
        assertEquals("gateway-a", id.getTag("provider"));

        registry.close();
    }
}
~~~

This test checks the name and tag in the Meter ID of a simple registry. It does not check Prometheus names because SimpleMeterRegistry does not export Prometheus exposition. To verify backend names, use the target registry or an integration test that reads the actual export endpoint.

### Testing the effect of MeterFilter

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class MeterFilterNameTest {

@Test
void appliesTagRenameBeforeRegisteringMeter() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    registry.config().meterFilter(
        MeterFilter.renameTag(
            "business.payment",
            "provider",
            "gateway"
        )
    );

    Counter counter = Counter.builder("business.payment.authorizations")
        .tag("provider", "gateway-a")
        .register(registry);

    Meter.Id id = counter.getId();

    assertEquals("business.payment.authorizations", id.getName());
    assertEquals("gateway-a", id.getTag("gateway"));
    assertNull(id.getTag("provider"));

    registry.close();
}
}
~~~

This test proves the tag key was changed directly in the Meter ID. If a dashboard still queries `provider`, results will not match even though the metric was exported successfully.

## Properly configuring the Spring-managed MeterRegistry

Spring Boot auto-configures a composite MeterRegistry and adds corresponding registries when their dependencies are on the runtime classpath. Thus, the same meter can be sent to multiple systems with different naming conventions.

Inject the Spring-managed MeterRegistry into components:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class PaymentMetrics {

    private final Counter authorizations;

    public PaymentMetrics(MeterRegistry registry) {
        this.authorizations = Counter.builder(
                "business.payment.authorizations"
            )
            .description("Number of recorded authorizations")
            .register(registry);
    }

    public void authorizationRecorded() {
        authorizations.increment();
    }
}
~~~

Do not arbitrarily mix the injected registry with static methods on `Metrics` or a standalone manually created registry. Spring Boot may add auto-configured registries to the global composite, but a manually created or non-Spring-managed registry can cause metrics to appear somewhere Actuator does not read.

### Adding common tags before meters are registered

You can use MeterRegistryCustomizer to configure the Spring Boot-managed registry:

~~~java
@Bean
MeterRegistryCustomizer<MeterRegistry> metricsCommonTags() {
    return registry -> registry.config().commonTags(
        "service", "checkout",
        "region", "ap-southeast-1"
    );
}
~~~

MeterRegistryCustomizer is applied before meter binders register meters. This keeps common tags consistent across custom meters and built-in meters. The import package for MeterRegistryCustomizer can vary across Spring Boot lines; use the package matching your project's version.

If you only want to configure a specific registry, declare the customizer with that registry's generic type, such as `PrometheusMeterRegistry`. This avoids accidentally applying a single backend's naming convention or specific configuration to all registries in the composite.

## Common causes of name mismatches

### Normalized separators and characters

Micrometer uses dot notation. Backends may use underscores, camel case, or custom rules. Characters not accepted by a backend may also be stripped or replaced.

Two distinct canonical names can become the same string after normalization. For example, `cache.gets` and `cache_gets` may both be converted to `cache_gets` in a system using underscores. Avoid naming metrics in ways that could collide after conversion; verify naming conventions before standardizing a large group of metrics.

### Units and meter types create suffixes

A Timer measuring duration may be exported in seconds. A Counter may have a `_total` suffix; a histogram may have `_bucket`, `_sum`, and `_count`. These are how the backend represents meter types and units, not necessarily different names registered by code.

Do not manually add backend suffixes to Java names. Keep names meaningful and let the registry handle units and target formats.

### Tag keys renamed or dropped

Tag keys also pass through naming conventions and MeterFilters. For instance, `http.route` can become `http_route` in Prometheus. If a filter renames `provider` to `gateway`, queries using `provider` will not find the corresponding series.

Tag values may also be normalized or escaped per the backend. Do not assume all tag values are stored verbatim; inspect raw exposition or export payloads.

### Common tags increase dimensionality

Common tags such as `service`, `region`, `instance`, and `stack` are added to many meters. If an Actuator query does not filter tags, measurements may aggregate multiple series. If a backend UI groups by `service` or `instance` by default, displayed values may differ from an aggregated Actuator query.

When comparing, keep the same set of tag filters and the same instance scope. If one view looks at a single provider in one region while the other looks at the sum across all providers and regions, the two numbers cannot be compared directly.

### Meter denied or registered into another registry

A MeterFilter can deny a meter or limit the number of meters/tag values. The registry may return a NOOP meter; code does not necessarily throw an exception when invoking that meter. Additionally, if a component registers meters on a manually created registry instead of the Spring-managed registry, Actuator may not see the meter.

Check the injected MeterRegistry, applied filters, whether the registry actually exports, and whether the target registry is enabled.

### Receiving system applies custom namespaces or mappings

Some platforms allow configuring prefixes, namespaces, integration mappings, or aliases on the agent/collector side. In such cases, the application's raw endpoint may be right while the receiving system's UI shows a different name. Compare the payload at the export point with the final post-ingestion name to determine whether the change happens in the collector or backend.

## Layer-by-layer diagnostic workflow

~~~mermaid
flowchart TD
    A[Metric does not have expected name] --> B{Is Meter ID in Spring registry?}
    B -->|No| C[Check code path, registry, and MeterFilter]
    B -->|Yes| D[Read Meter.Id name and tags]
    D --> E{Can Actuator metrics look it up?}
    E -->|No| F[Check endpoint, registry, and filter]
    E -->|Yes| G[Read raw export endpoint]
    G --> H{Is export name normalized?}
    H -->|Yes| I[Cross-check name and tags at backend]
    H -->|No| J[Check NamingConvention and target registry]
    I --> K[Check namespace, mapping, and query]
    J --> K
~~~

Follow this order to avoid renaming at the wrong layer:

1. **Record the name in code.** Locate the builder, binder, or annotation creating the meter; record name, tag keys, tag values, type, and base unit.
2. **Read the Meter ID.** In tests or diagnostic code, inspect `meter.getId().getName()`, `getTags()`, `getType()`, and `getBaseUnit()`. If the name already differs, check MeterFilter.
3. **Look up via Actuator.** Use the canonical name and add `tag=KEY:VALUE` to narrow scope. If the endpoint does not exist, check exposure and security.
4. **Read raw export.** For Prometheus, fetch `/actuator/prometheus`; locate the normalized name and any count/sum/bucket samples.
5. **Compare tags.** Check both keys and values. Cross-check common tags, tag renames, ignored tags, and query tag filters.
6. **Check the specific registry.** Identify which Spring-managed registry holds the metric; check registry dependencies and enable/disable configuration.
7. **Check the receiving system.** If raw export is correct, inspect collector, namespace, mapping, relabeling, metric renames, or backend display rules.
8. **Check collisions.** Compare canonical names after applying normalization rules; avoid two distinct meters collapsing into the same name.
9. **Add regression tests.** Test the Meter ID and add an integration test for the actual export endpoint so names do not change unexpectedly.

### Quick verification commands

Look up the canonical name in Actuator:

~~~bash
curl -s "http://localhost:8080/actuator/metrics/business.payment.authorization"
~~~

Filter by a provider:

~~~bash
curl -s "http://localhost:8080/actuator/metrics/business.payment.authorization?tag=provider:gateway-a"
~~~

Read Prometheus exposition:

~~~bash
curl -s "http://localhost:8080/actuator/prometheus"
~~~

When checking via browser or terminal, search for both the canonical name and the normalized name. If using PowerShell, you can pipe the `curl.exe` output through `Select-String` with part of the converted metric name.

### Querying Prometheus after confirming the export name

If raw exposition confirms the Counter is exported as `business_payment_authorizations_total`, you can query:

~~~promql
sum(rate(business_payment_authorizations_total[5m]))
~~~

If the Timer exports as family `http_server_requests_duration_seconds`, you can use the count sample to compute throughput:

~~~promql
sum(rate(http_server_requests_duration_seconds_count[5m]))
~~~

Do not copy names from examples into dashboards before verifying the actual endpoint. Registry version, meter type, histogram configuration, and naming convention can cause sample names to differ.

## Testing names at both layers

A unit test with SimpleMeterRegistry checks canonical names and post-filter tags. An integration test with the target registry checks export formatting. These two test types answer two different questions:

| Test | Question |
|---|---|
| Meter ID unit test | Under which name and tags is the meter registered after filters? |
| Actuator integration test | Which name can `/actuator/metrics` look up? |
| Export test | Which name, unit, and tags does the target registry output? |
| Backend smoke test | Which name do the collector and receiving system store/display? |

Have tests for critical metrics used in dashboards or alerts. When changing a meter name or tag key, update queries, recording rules, alerts, and operational docs in sync. Metric name changes can leave old dashboards blank even when instrumentation runs normally.

## Common error table

| Symptom | Possible cause | Resolution |
|---|---|---|
| Java uses dots, Prometheus uses underscores | Prometheus NamingConvention | Look up by canonical name in Actuator, export name in Prometheus |
| Found in Actuator, not found in backend | Wrong export name, registry not exporting, or wrong backend query | Read raw exposition first |
| Actuator cannot find meter | Registered on a different registry, meter not created yet, or filtered out | Check injected registry, Meter ID, and MeterFilter |
| Meter ID name differs from builder name | MeterFilter renamed or mapped tags | Check filters in registration order |
| Counter metric has `_total` suffix | Prometheus convention for counters | Do not manually append suffixes to Java names |
| Timer has seconds/count/sum/bucket suffixes | Registry represents unit and Timer statistics | Cross-check metric family and histogram config |
| Tag query returns little or no data | Tag key/value changed, dropped, or mismatched | Check Meter.Id.getTags() and raw export |
| Actuator returns larger sum than backend | Actuator query sums multiple tag sets or differs in instance scope | Add tag filters and compare matching scopes |
| Metric does not appear while code calls increment | Meter denied and NOOP returned | Check MeterFilter and metrics/tags limits |
| Two very similar names exist | Inconsistent code naming or backend normalization | Standardize canonical names and check collisions |
| Metric appears in another backend but not Prometheus | Composite registry or differing enable/disable config | Check each registry and dependency |
| Common tag missing on some meters | Tag added after meter registration or meter belongs to another registry | Configure customizer before meter binders |
| Old dashboard suddenly blank after deploy | Meter name or tag key changed | Compare Meter ID before/after and update queries in sync |

## Troubleshooting checklist

- [ ] Recorded the metric name in code and the meter type.
- [ ] Identified the Spring-managed MeterRegistry in use.
- [ ] Read the Meter ID after MeterFilters were applied.
- [ ] Checked the canonical name via `/actuator/metrics`.
- [ ] Filtered by the exact tag keys and tag values when comparing.
- [ ] Read raw export from `/actuator/prometheus` or the corresponding registry endpoint.
- [ ] Checked the target registry's naming convention.
- [ ] Checked unit and meter type suffixes.
- [ ] Checked common tags, rename/ignore/replace filters, and filter order.
- [ ] Checked registry dependencies and export enabled status.
- [ ] Verified the collector or backend does not apply a different namespace/mapping.
- [ ] Checked collisions after name normalization.
- [ ] Added tests for Meter ID and export for critical metrics.

## Takeaways

- Names in Java, Meter ID, Actuator selectors, and export names are separate layers.
- Micrometer recommends lowercase dot-separated names to preserve portability.
- `/actuator/metrics` uses the meter's canonical name; do not use Prometheus-converted names as selectors.
- `/actuator/prometheus` displays names per Prometheus conventions, which may change separators and add unit or meter-type suffixes.
- MeterFilter can change Meter ID; NamingConvention converts names per registry upon export.
- MeterFilters apply in order and can deny meters, resulting in NOOP meters.
- Common tags and tag filters affect dimensionality as well as aggregated results.
- Spring Boot can configure multiple registries in a composite; identify the exact registry components use.
- Read raw export before fixing dashboards or renaming metrics.
- Test Meter ID and export in two separate layers.

When metric names differ across Java, Actuator, and backend, trace data from Meter ID to raw export before checking the receiving system. Keeping canonical names stable in instrumentation and letting each registry convert per its convention keeps code portable, dashboards maintainable, and issues easy to isolate.

## References

- [Micrometer: Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html) — dot notation and examples of name conversion across Prometheus, Atlas, Graphite, and InfluxDB.
- [Micrometer: Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html) — deny/accept, Meter ID transformations, common tags, tag renaming, and cardinality limits.
- [Spring Boot: Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — registry auto-configuration, customizers, Actuator metrics endpoint, and Prometheus export.
- [Spring Boot: Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — exposure and access of Actuator endpoints.
- [Prometheus: Metric and label naming](https://prometheus.io/docs/practices/naming/) — metric name, unit, suffix, and label cardinality rules.
