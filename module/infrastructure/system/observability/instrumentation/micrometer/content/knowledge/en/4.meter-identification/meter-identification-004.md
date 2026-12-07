# Dot-Separated Naming Convention and Conversion to Receiving System Names

In Micrometer, a meter name is a stable identifier for a quantity to be observed. The common convention is to write names in lowercase and separate components with dots, such as `http.server.requests`, `jvm.memory.used`, or `payment.authorization`. When exporting data, the registry can convert this name into the format required by the receiving system—for example, replacing dots with underscores for Prometheus.

The key point is that the name in application code and the name appearing in the backend can differ. Application code should maintain a consistent logical name; the registry handles the conversion through a naming convention. As a result, the same instrumentation can work across multiple metrics systems without scattering backend-specific naming rules throughout business code.

## 1. Logical Names and Exported Names Are Two Separate Layers

When registering a meter, the application creates an identifier consisting of a name, meter type, tags, and metadata such as description or base unit. For example:

~~~java
Timer.builder("http.server.requests")
        .description("Time spent handling an HTTP request")
        .tag("method", "GET")
        .tag("outcome", "success")
        .register(meterRegistry);
~~~

In this code snippet, `http.server.requests` is the logical name chosen by the application. `method` and `outcome` are classification dimensions. When the registry collects or exports data, it applies the naming convention appropriate for the backend.

Micrometer provides the `NamingConvention` abstraction to perform this conversion. Basically, a convention can transform:

- The meter name based on the original name, meter type, and base unit.
- Tag key names.
- Tag values.

Each `MeterRegistry` has a naming convention tailored to its receiving system. Therefore, the logical name registered by the application does not necessarily match verbatim the name appearing on the scrape endpoint or in the backend UI.

Illustrative example:

| Identity Layer | Value |
|---|---|
| Logical name in Micrometer | `http.server.requests` |
| Logical tags | `method=GET`, `outcome=success` |
| Typical name seen in Prometheus | `http_server_requests_seconds_count`, `http_server_requests_seconds_sum` |
| Labels in Prometheus | `method="GET"`, `outcome="success"` |

For a Timer, the Prometheus registry represents the observation count and total duration as time series in seconds. If histograms are enabled, additional bucket time series may be exported. The example above only illustrates common rules; exact final names depend on the registry version, configuration, and meter type.

Do not change the name in code to `http_server_requests_seconds_count` merely because the backend displays it that way. That is the registry's representation of a Timer, not the logical name that should be used to register the meter.

## 2. Why Use Dots in Logical Names?

Dots break names into meaningful, readable components. A well-structured name tells developers which domain and component a measurement belongs to and what it describes.

Examples:

| Logical Name | Meaning |
|---|---|
| `http.server.requests` | Duration or count of server-side HTTP requests |
| `jvm.memory.used` | Amount of JVM memory currently in use |
| `payment.authorization` | Payment authorization operation |
| `orders.queue.depth` | Depth of the orders queue |
| `cache.evictions` | Number of entries evicted from the cache |
| `database.connections.active` | Number of active database connections |

Several principles should be applied consistently across the module:

1. Use lowercase so names do not depend on casing conventions of a programming language or backend.
2. Use dots to separate parts of a name, avoiding mixing multiple separator styles in the same system.
3. Choose words that accurately describe the quantity or operation, avoiding overly generic names like `value`, `count`, or `duration`.
4. Keep names stable across deployments. Renaming a meter can break existing dashboards, alerts, and queries that rely on the old time series.
5. Do not include IDs, timestamps, usernames, or request data in meter names.
6. Avoid whitespace, control characters, and unnecessary special characters. Only use characters permitted by the system's shared convention.

There is no single naming template that fits every domain. You can adopt a structure like `<domain>.<component>.<measure>` or `<domain>.<operation>` and document it as an internal convention. For instance, `orders.queue.depth` describes the state of the orders queue; `payment.authorization` describes the payment authorization operation. What matters is that teams on the same project follow the same organization.

Do not cram the meter type into the name if the API already expresses it. For example, `payment.authorization.timer` is usually unnecessary when the meter is already a Timer. Likewise, do not append `_total` to a Counter name just because Prometheus typically represents Counters with this suffix; the registry can apply that rule automatically.

## 3. Distinguishing Meter Names from Tags

The meter name answers the question: **which quantity or operation is being measured?** Tags answer the question: **along which dimensions is that quantity categorized?**

For example, if you want to measure HTTP request processing duration, the name can be `http.server.requests`. Dimensions like HTTP method, outcome, and status code are expressed via tags:

~~~java
Timer.builder("http.server.requests")
        .description("Time spent handling an HTTP request")
        .tag("method", requestMethod)
        .tag("outcome", outcome)
        .register(meterRegistry)
        .record(requestDuration);
~~~

Provided tag values are controlled, a single logical meter can represent many request groups. The backend stores separate time series for each tag combination.

Do not create names like `http.server.requests.get.success` or `http.server.requests.post.failure` for each combination of method and outcome. That makes names vary with classification dimensions and makes aggregation and comparison difficult. Using one stable name and putting classification dimensions into tags is much clearer.

Tag names also need conventions. Use short, understandable, stable keys like `method`, `outcome`, `status`, `region`, or `provider`. Avoid having two keys with the same meaning—such as `http.method` in one place and `method` in another for the same dimension without a reason.

Tag values must be normalized. For example, if the same status is recorded as `success` in one place, `SUCCESS` in another, and `ok` in a third, the backend treats them as three different values. Pick a stable value set like `success` and `failure`, or use an enum that maps to canonical forms.

## 4. Registries Transform Names Using NamingConvention

Micrometer separates logical naming conventions from backend conventions using `NamingConvention`. A registry uses its convention to transform identifiers when representing meters for the receiving system.

Common convention styles:

| Convention Style | Conversion Example | Use Case |
|---|---|---|
| Dot-separated | `http.server.requests` | Systems accepting dot-delimited segments |
| Snake case | `http_server_requests` | Backends requiring lowercase and underscores |
| Camel case | `httpServerRequests` | Receiving systems using camel case conventions |
| Identity | Preserves name unchanged | Only used when the logical name format is already valid for the backend |

The names above illustrate transformation styles. An actual registry may also append suffixes for meter type or unit, normalize tag keys, and apply specific rules to tag values.

At the API level, `NamingConvention` provides extension points corresponding to meter name, tag key, and tag value. When you need to understand or inspect how a convention behaves, check the rules of the registry in use and the corresponding Micrometer version.

Do not proactively force a single shared convention across all registries if the application sends metrics to multiple backends. A rule suited for Prometheus may not suit Graphite, StatsD, or OTLP. Let each specific registry keep its default convention unless the project has an explicit requirement and has tested the change.

## 5. Converted Names in Some Receiving Systems

### Prometheus

Prometheus typically uses time series names with letters, digits, and underscores. Therefore, dot-separated logical names are usually converted to snake case.

Illustrative examples:

| Logical Meter | Common Exported Form |
|---|---|
| Counter `orders.accepted` | `orders_accepted_total` |
| Timer `http.server.requests` | `http_server_requests_seconds_count`, `http_server_requests_seconds_sum` |
| DistributionSummary `http.request.payload.size` with base unit bytes | `http_request_payload_size_bytes` along with corresponding summary time series |

A Timer can generate count, sum, max, and buckets if histograms are configured. A Counter can be exported with a `_total` suffix. These suffixes belong to the Prometheus registry's export convention; do not manually append them to the logical name only for the registry to append them again.

Label names must also follow Prometheus syntax. The registry can convert tag keys into valid forms, such as `payment.provider` into `payment_provider`. Inspect the scrape output to know the exact label names exported by your registry version.

### Graphite and Hierarchical Path Systems

Some systems use dots to represent segments of a metric path. For these systems, the logical name can be close to the displayed path. However, how tags are converted into paths, how special characters are handled, and how values are separated still depend on the registry or exporter.

Do not assume that names from Prometheus can be copied verbatim to Graphite. Check the convention and data format required by the receiving system's exporter.

### StatsD, OTLP, and Other Systems

StatsD often has its own constraints and rules regarding metric names, measurement types, and tags. OTLP has its own data model for metric name, attributes, and unit. Downstream receiving systems may further transform names during storage or display.

Therefore, treat Micrometer's logical name as the contract on the instrumentation side, and the final name as the contract between the registry/exporter and the backend. When integrating a new system, verify the name, unit, tags, and data type at the receiving end.

## 6. Units of Measurement and Name Suffixes

A meter name should describe the meaning of the quantity. The unit should be declared via the appropriate metadata so the registry can convert and export consistently.

For a Timer, Micrometer measures duration and normalizes it upon export according to the registry's base unit. In Prometheus, duration is typically represented in seconds and the name gets a `_seconds` suffix. Thus, a Timer with logical name `payment.authorization` can be exported as time series starting with `payment_authorization_seconds`.

For a DistributionSummary, if the quantity has a clear unit such as bytes, declare the base unit:

~~~java
DistributionSummary payloadSize = DistributionSummary.builder("http.request.payload.size")
        .description("HTTP request payload size")
        .baseUnit("bytes")
        .register(meterRegistry);

payloadSize.record(payloadBytes);
~~~

The registry can use the base unit to append a suffix or convert units upon export. This helps readers know whether values represent bytes, seconds, or another unit.

Avoid encoding units into names inconsistently—for example, using `response.time.ms` in one place and `response.duration.milliseconds` in another while the registry itself appends a seconds suffix. Choose a stable logical name, declare the unit through the API, and verify the exported unit.

Not every meter needs a physical unit. A Counter often represents event occurrences; a Gauge may represent connection count or queue depth; a DistributionSummary may represent size, count, or another quantity. When no physical unit applies, do not invent misleading suffixes.

## 7. Avoiding Collisions After Conversion

An important risk is that two different logical names can become the same name after normalization.

For example, if a convention converts dots to underscores:

| Logical Name A | Logical Name B | Result After Conversion |
|---|---|---|
| `cache.gets` | `cache_gets` | Both can become `cache_gets` |
| `payment.method.used` | `payment_method_used` | Both can become `payment_method_used` |

When a collision occurs, the backend may reject data, accidentally merge measurements, or make dashboard queries unable to distinguish them. Therefore, choose a single separator style in logical names and avoid mixing manually pre-normalized names with dot-separated names.

Tag keys can also collide when a convention converts characters. If two keys `payment.method` and `payment_method` both normalize to `payment_method`, the classification dimension becomes ambiguous. Tag naming rules should be reviewed alongside meter naming rules.

In addition to conversion collisions, avoid registering the same name and tag set for meters with incompatible meanings or types. For example, do not use the same name for a Counter counting events and a Gauge representing current state. Every name must have one consistent meaning within a registry.

## 8. Cardinality: Do Not Put Dynamic Data in Names or Tags

Cardinality is the number of distinct time series generated from a meter name and tag combinations. Putting per-request varying data into names or tags can cause the number of time series to grow very rapidly.

Do not create meters such as:

- `orders.100001.duration`
- `orders.100002.duration`
- `orders.100003.duration`

This encodes the order ID into the meter name. Use one stable name such as `orders.process.duration` and only add tags with small value sets, such as `channel=web` or `outcome=success`.

Do not use user IDs, order IDs, request IDs, trace IDs, emails, full URLs, or error messages as metric tags. If you need details for investigation, consider putting them into spans or logs in accordance with the system's data policy; still evaluate volume, access controls, and sensitive data.

A stable name does not mean every tag is safe. A meter with a single name that carries a `customer.id` tag with millions of values still creates very high cardinality. Check both names and tags during instrumentation design.

## 9. Organizing Consistent Names in a Spring Boot Application

In a Spring Boot application, services should inject the `MeterRegistry` provided by application configuration and register meters using logical names following shared conventions:

~~~java
@Component
final class OrderMetrics {
    private final Counter accepted;
    private final Timer processing;

    OrderMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("orders.accepted")
                .description("Number of accepted orders")
                .register(registry);

        this.processing = Timer.builder("orders.process")
                .description("Time spent processing an order")
                .register(registry);
    }

    void markAccepted() {
        accepted.increment();
    }

    <T> T recordProcessing(Supplier<T> operation) {
        return processing.record(operation);
    }
}
~~~

Components in an application should share a common dictionary of names and tags. Conventions can be stored in technical documentation or constants to prevent each team from creating variations. Constants are useful when names are used in multiple places, though you should avoid creating a single central class containing every name if it tightly couples modules together.

When configuring multiple registries, each registry may have its own convention. Do not manually rename meters before registration to cater to one specific backend, because other registries will receive already transformed names. Register using logical names and let each registry perform its conversion.

If a custom convention is truly needed, configure it on the right registry and test all three parts: meter name, tag keys, and tag values. Also check whether the custom convention strips unit suffixes or overrides exporter-specific rules. Overriding the default convention requires a clear justification.

## 10. Verifying Logical Names and Exported Names

A test using only SimpleMeterRegistry can verify that a meter is registered and holds measurements, but it does not prove that the final name matches the production backend. Distinguish two testing layers.

### Checking at the Micrometer Layer

Verify the logical name, meter type, tags, and unit registered by the application. Example:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter.builder("orders.accepted")
        .tag("channel", "web")
        .register(registry)
        .increment();

Meter meter = registry.find("orders.accepted")
        .tag("channel", "web")
        .counter();

assertThat(meter).isNotNull();
assertThat(meter.getId().getName()).isEqualTo("orders.accepted");
assertThat(meter.getId().getTag("channel")).isEqualTo("web");
~~~

This check confirms that the logical name and tags are registered correctly. It does not confirm how Prometheus or another system will display the name.

### Checking at the Exporter Layer

With Spring Boot and Prometheus, inspect the contents of the scrape endpoint, typically `/actuator/prometheus`. Verify:

1. Names are converted to the expected backend format.
2. Counters, Timers, and DistributionSummaries have appropriate suffixes or time series.
3. Units of Timers and meters with base units match the measurement meaning.
4. Tag keys and tag values are converted accurately.
5. No two distinct meters end up with colliding names after normalization.
6. No dynamic IDs or disallowed data appear in labels.

For other registries, use the corresponding endpoint, protocol, or inspection tool. Integration tests should use the exact registry type and exporter version running in the deployment environment.

When switching backends or upgrading Micrometer versions, re-verify exported names. Conversion rules can change across versions or registry types, affecting dashboards, alert rules, and queries using old names.

## 11. Common Naming Mistakes

**Using backend names as logical names.** For example, hardcoding `http_server_requests_seconds_count` for a Timer ties code to Prometheus formatting and can produce duplicated suffixes when the registry converts the name.

**Mixing dots and underscores.** Names like `http.server_requests` are hard to parse and can collide after normalization. Pick one consistent logical convention.

**Putting classification dimensions in the name.** Variants like `requests.get`, `requests.post`, and `requests.delete` multiply names combinatorially. Use `requests` with a `method` tag.

**Putting units in names inconsistently.** Do not mix `duration.ms`, `duration.seconds`, and Timers that automatically normalize to seconds. Declare units via the API and inspect exported names.

**Assuming every backend converts names identically.** Each registry can have its own convention, suffixes, and tag rules. Check at the actual receiving point.

**Ignoring post-normalization collisions.** Two distinct logical names can become a single backend name. Audit the name catalog before deployment and during exporter tests.

## 12. Meter Naming Design Checklist

Before introducing a meter into an application, verify:

- [ ] Logical name is lowercase, dot-separated, and clearly meaningful.
- [ ] Name describes a quantity or operation and contains no dynamic values.
- [ ] Meter type matches the meaning: Counter, Gauge, Timer, or DistributionSummary.
- [ ] Tags represent classification dimensions with controlled keys and value sets.
- [ ] Unit is declared using appropriate metadata instead of arbitrary manual suffixes.
- [ ] Name does not collide with other meters after converting to backend conventions.
- [ ] Exported name has been verified with the actual registry/exporter.
- [ ] Dashboards, alerts, and queries are updated when intentional name changes occur.

## 13. Conclusion

Name meters after application semantics using lowercase and dots, keep names stable, and use tags to represent classification dimensions with controlled cardinality. Each registry's NamingConvention translates logical names, tag keys, and tag values into formats supported by the receiving system; meter type and unit can introduce additional suffixes in the final output.

When integrating a new backend, verify names and units at the export point. This practice keeps instrumentation code semantically consistent while preventing name collisions, unexpected cardinality, and broken queries when changing monitoring systems.
