# Consistent tag key sets and errors from registering the same name with different structures

In Micrometer, a meter is identified by its name and its set of tags. Two meters with the same name but different tag values are typically distinct series and can coexist. However, when exporting to Prometheus, meters with the same name should be designed with a consistent label structure so the registry and query system understand them as a single metric family with consistent meaning.

A common mistake is adding a tag only when data is present, causing the same metric name to sometimes have `outcome` and sometimes not; or having one code branch use `region` while another uses `zone`. In some older Prometheus registry versions, the second meter could be rejected when its tag key set differed from a previously registered meter. Micrometer 1.17 changed the behavior of the registry using the newer Prometheus Java Client and removed this registration restriction, yet current documentation still strongly recommends keeping tag key sets consistent.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this rule should be applied from instrumentation, common tags, and MeterFilters through to registry tests. You must distinguish differing tag key set errors from registering the same Meter ID with a different type, as well as name collisions after the registry normalizes names for Prometheus.

## 1. Meter ID consists of name and tags

Micrometer uses name and tags to identify a meter. Example:

```java
registry.counter("orders.created", "channel", "web").increment();
registry.counter("orders.created", "channel", "mobile").increment();
```

Both meters share the same name `orders.created` and the same tag key `channel`, but have different tag values. They represent two distinct series:

```text
orders_created_total{channel="web"} 1
orders_created_total{channel="mobile"} 1
```

This is the normal way to dimension data. Tag values can vary as long as they belong to a controlled vocabulary and do not cause unbounded cardinality growth.

By contrast, the following example uses two different tag key sets:

```java
registry.counter("orders.created", "channel", "web").increment();
registry.counter("orders.created", "region", "ap-southeast").increment();
```

The first meter has key `channel`; the second meter has key `region`. Both share the same name, yet their dimension structure is inconsistent. In Prometheus registry versions prior to 1.17, this registration is rejected. In newer versions, the registry using the new Prometheus Java Client removed this restriction, yet you should still maintain a unified tag key structure so dashboards, rules, and queries remain predictable.

## 2. Tag key set and tag values are two different concepts

Distinguish between the tag key set and the values of the tags:

| Meter | Tag key set | Tag values | Assessment |
| --- | --- | --- | --- |
| `orders.created{channel="web"}` | `{channel}` | `web` | Valid |
| `orders.created{channel="mobile"}` | `{channel}` | `mobile` | Valid; same key set as the meter above |
| `orders.created{channel="web",region="ap-southeast"}` | `{channel, region}` | `web`, `ap-southeast` | Different key set from the first two meters |
| `orders.created{region="ap-southeast"}` | `{region}` | `ap-southeast` | Different key set from the first meter |

With the same metric name, keep the keys `channel` and `region` across all branches. When a dimension has no value, use an agreed placeholder value such as `unknown`, `none`, or `other`:

```java
registry.counter(
        "orders.created",
        "channel", channel != null ? channel : "unknown",
        "region", region != null ? region : "unknown")
    .increment();
```

Thus, every series of `orders.created` has the same key set `{channel, region}`. Only the values change per business case.

Choose meaningful sentinels. `unknown` fits when the system has not determined the value; `none` fits when that dimension does not apply; `other` fits when grouping values outside an allowlist. Do not use a random string or unique ID as a placeholder value.

## 3. Registration errors from differing tag key sets in older versions

In older Prometheus registry versions, meters with the same name had to have the same tag key set. Example:

```java
registry.counter("checkout.events", "result", "success").increment();

// Different tag key set: the second meter is not registered.
registry.counter("checkout.events", "failure", "timeout").increment();
```

The registry has already seen metric `checkout.events` with key `result`. On the second registration with key `failure`, it detects a different structure. According to Micrometer 1.12/1.14 documentation, the subsequent registration will not take place and by default may only log a warning and throttle log levels for subsequent occurrences. Therefore, the application can keep running while data for the second meter never appears on the scrape endpoint.

This is why this error is easily missed if you only check the HTTP endpoint or fail to watch registration logs. Do not rely on the application starting successfully to conclude that all meters were registered.

### Fixing with a fixed key set

Instead of creating different keys per result, use one shared key such as `outcome`:

```java
registry.counter("checkout.events", "outcome", "success").increment();
registry.counter("checkout.events", "outcome", "timeout").increment();
registry.counter("checkout.events", "outcome", "rejected").increment();
```

If there are multiple optional dimensions, always pass all keys:

```java
registry.counter(
        "checkout.events",
        "outcome", "success",
        "payment_method", "card")
    .increment();

registry.counter(
        "checkout.events",
        "outcome", "timeout",
        "payment_method", "unknown")
    .increment();
```

Every series has both keys `outcome` and `payment_method`. Only values change.

## 4. Differences by Micrometer and Prometheus client version

Do not apply an older version's error behavior verbatim to every current application:

| Version/adapter | Behavior regarding tag key sets |
| --- | --- |
| Micrometer Prometheus registry prior to 1.17 | Disallows meters with the same name having different tag key sets; later registered meters may be rejected |
| Micrometer 1.17+ with `micrometer-registry-prometheus` (new Prometheus Java Client) | Removed the restriction requiring the same name to have the same tag key set |
| `micrometer-registry-prometheus-simpleclient` (legacy adapter) | Uses Prometheus Java Client 0.x; verify behavior for the exact deployed adapter version |

Micrometer 1.17 upgraded to the new Prometheus Java Client and removed the registry's tag-key-set restriction. However, current Prometheus documentation still strongly recommends registering meters with the same name using consistent tag key sets. This rule keeps data structured understandably and keeps dashboards/recording rules stable across versions.

Before concluding whether an issue belongs to Micrometer or Prometheus, determine:

1. Actual Micrometer Core version.
2. Artifact in use: `micrometer-registry-prometheus` or `micrometer-registry-prometheus-simpleclient`.
3. Resolved transitive Prometheus Java Client version.
4. Warning/exception messages at the time the meter is registered.

Spring Boot typically manages the Micrometer version via dependency management. Inspect the dependency tree or dependency insight to know the actual version rather than guessing from the Spring Boot version.

## 5. Same Meter ID with a different meter type

A case distinct from differing tag key sets is registering the same Meter ID using two different meter types. Example:

```java
registry.counter("worker.active", "pool", "primary").increment();

Gauge.builder("worker.active", activeWorkers, AtomicInteger::get)
        .tag("pool", "primary")
        .register(registry);
```

Both registrations share the same name `worker.active` and the same tag `pool=primary`, but one meter is a counter and the other is a gauge. This is the same Meter ID with a different type. Core `MeterRegistry` cannot return a meter of the same ID with an incompatible type and throws `IllegalArgumentException` when it detects an existing meter of another type.

Give them different semantic names:

```java
registry.counter("worker.tasks.completed", "pool", "primary").increment();

Gauge.builder("worker.active", activeWorkers, AtomicInteger::get)
        .tag("pool", "primary")
        .register(registry);
```

The counter counts completed tasks; the gauge measures active workers. The two measurements have different semantics and must have separate names.

If the same name and tags are registered repeatedly with the same type, Micrometer typically returns the existing meter so multiple places in the application update the same measurement. This is intentional reuse, not a conflict. Only when types or structures/metadata are incompatible is investigation needed.

## 6. Name collisions after normalization for Prometheus

Micrometer uses canonical names in Java, then the registry converts names according to backend conventions. Therefore, two different canonical names can still collide after normalization or suffixing.

Example noted in the Micrometer 1.17 upgrade guide:

```java
registry.counter("test").increment();
registry.counter("test.total").increment(42);
```

Prometheus appends the `_total` suffix to counters. Both meters above can map to the same Prometheus name `test_total`. From Micrometer 1.17 onward, the registry keeps the first registered meter and rejects subsequent meters if they produce the same Prometheus name. In older versions, collisions could lead to unexpected output without a clear error.

Another form of collision is that timers automatically generate sub-series such as count, sum, max, or bucket. If an application manually registers a gauge whose name collides with a sub-series generated by a timer, scraping may fail due to duplicate metric names. For example, timer `test` can create `test_seconds_max`, so do not use that exact name for an independent gauge.

Check post-normalization names via the `/actuator/prometheus` endpoint, not just by looking at builder names in Java. When changing meter names, types, or registry versions, re-verify exported names and related dashboards/alerts.

## 7. Using common tags to maintain consistent structure

If certain tags must appear on every meter, you can declare common tags at the registry level:

```java
registry.config().commonTags(
        "application", "order-service",
        "environment", "production");
```

Spring Boot also supports configuring common tags:

```yaml
management:
  metrics:
    tags:
      application: order-service
      environment: production
```

Common tags ensure all subsequently registered meters share the same common dimensions. Avoid re-adding the same key in an individual meter's builder with a different value. The final tag set after applying common tags and filters is the structure that needs to be verified.

If using `MeterFilter` to add, rename, or remove tags, make sure the filter does not cause meters with the same name to end up with different final structures. A filter applied registry-wide can affect meters registered by other libraries or binders.

## 8. Controlling optional tags

Optional tags are a common source of inconsistent key sets. For example, one request has `tenant` and another does not; one branch records `status` and another records `errorCode`. Design the tag schema up front:

```java
private static final String UNKNOWN = "unknown";

void record(String outcome, String tenant) {
    registry.counter(
            "api.operations",
            "outcome", normalizeOutcome(outcome),
            "tenant", tenant != null ? tenant : UNKNOWN)
        .increment();
}
```

`normalizeOutcome` should map to a small value set, e.g., `success`, `rejected`, `timeout`, `error`. `tenant` is only suitable as a tag if the tenant set is bounded and resulting series counts are controllable; if tenants are numerous or continuously growing, do not put tenant IDs into metric labels.

For HTTP metrics, use route templates such as `/orders/{id}` instead of URLs containing actual IDs. For exceptions, use a finite set of error categories such as `timeout`, `validation`, `dependency` instead of arbitrary messages or class names.

## 9. Testing registration errors against the target registry

`SimpleMeterRegistry` is useful for verifying names, tags, and values at the Micrometer core layer. However, it does not fully reproduce Prometheus registry-specific rules. Tests for tag key sets and name collisions need to run with the application's actual Prometheus adapter.

### Testing tag key sets on older versions

With older registries that enforce tag key restrictions, you can configure a registration failure listener to turn warnings into exceptions in tests:

```java
registry.config().onMeterRegistrationFailed((id, reason) -> {
    throw new IllegalArgumentException(reason);
});

registry.counter("test", "first", "1").increment();

// On older restricted registries, this line will fail the test.
registry.counter("test", "second", "2").increment();
```

On Prometheus registry versions that support the shortcut, you can enable strict mode via:

```java
prometheusRegistry.throwExceptionOnRegistrationFailure();
```

The `PrometheusMeterRegistry` type and import package depend on whether the new or legacy Prometheus Java Client adapter is used. Use the class corresponding to the dependency present in the project. On Micrometer 1.17+ with the new adapter, differing tag key sets are no longer a registration error under the old restriction; tests should reflect the behavior of the actual version.

### Testing same ID with a different type

Same name, same tags, and different type is an error in core MeterRegistry:

```java
assertThrows(IllegalArgumentException.class, () -> {
    registry.counter("worker.active", "pool", "primary");
    Gauge.builder("worker.active", activeWorkers, AtomicInteger::get)
            .tag("pool", "primary")
            .register(registry);
});
```

This test can use an in-memory registry because it tests type conflicts for the same Meter ID, independent of Prometheus.

### Inspecting scrape output

In a Spring Boot integration test, register meters with the standard tag key set, call `/actuator/prometheus`, and confirm:

1. Each metric family appears with the expected name.
2. All series of a metric name have the same label keys per the designed schema.
3. Missing value cases use the agreed sentinel.
4. No warnings or registration failures are ignored.
5. No two canonical meters map to the same Prometheus name.

An HTTP endpoint returning 200 does not prove all meters were registered. Inspect the scrape content and registration logs, especially with older versions that may only log a warning when rejecting a meter.

## 10. Investigation procedure when a meter does not appear

When a metric is missing from Prometheus, check in sequence:

1. Confirm instrumentation actually registers the meter and the canonical name used.
2. Check the name and all tag keys/values across every code branch registering the same metric name.
3. Check whether the same Meter ID was registered with a different type.
4. Check whether common tags and MeterFilter altered the final tag structure.
5. Check warning/registration failure logs at the time the meter was created.
6. Identify the Micrometer version and Prometheus registry adapter (new client or legacy client).
7. Check the exported name after normalization and counter/timer suffixes.
8. Call `/actuator/prometheus` to see the actual exposed metric families.
9. Confirm Prometheus scraped the target and the series exists in queries.

Do not merely edit dashboards to ignore a missing metric. If the registry rejected the meter, fix the tag schema or name/type at the registration site so data is exported properly.

## 11. Common errors

| Error | Cause | How to fix |
| --- | --- | --- |
| Same name but code branches use different keys | Optional tags added conditionally | Always pass the full key set and use sentinels for missing values |
| Thinking different tag values are a structural error | Confusing key set with values | Keep keys identical; allow values to vary within a finite vocabulary |
| Using the same name and tags for Counter and Gauge | Same Meter ID but different type | Use separate names per measurement semantics |
| Second meter not exported while app keeps running | Older registry logged a warning and rejected registration | Enable registration failure listener in tests, check logs |
| Assuming all Micrometer versions share the same restriction | Overlooking changes in 1.17 | Identify the specific version and adapter |
| Two Micrometer names collide after normalization | Suffix or naming convention produces the same Prometheus name | Inspect scrape output and choose a different canonical name |
| Timer and gauge create the same sub-series name | Ignoring series generated by timers | Avoid naming gauges to collide with `_count`, `_sum`, `_max`, or `_bucket` |
| Putting IDs into tags to distinguish series | High cardinality growth | Use dimensions with finite value sets; put details in logs/traces |

## 12. Recommended design rules

When designing metrics with multiple recording branches:

1. Choose one metric name for one concept and one stable meter type.
2. Predefine the tag key set for that metric name.
3. Use the same key set across all code branches, even when some dimensions do not apply.
4. Normalize tag values to a finite vocabulary; use `unknown`, `none`, or `other` when appropriate.
5. Use common tags consistently and check final tags after MeterFilter.
6. Avoid registering the same Meter ID with a different type; use separate names for semantically different measurements.
7. Check exported names to detect collisions from naming conventions or suffixes.
8. Test against the right version of the Prometheus registry, not solely SimpleMeterRegistry.
9. Monitor registration failures and scrape output in integration tests.

Stable tag key sets give a metric name a clear, easily queryable structure. With older Micrometer Prometheus registries, this also prevents registration errors that cause meters not to appear. Newer versions relaxed the specific tag key restriction, yet consistent schema design, clear meter types, and conflict-free exported names remain essential so metrics retain their meaning over the application's lifecycle.

## References

- [Micrometer Prometheus Registry 1.18](https://docs.micrometer.io/micrometer/reference/implementations/prometheus)
- [Micrometer Prometheus Registry 1.12: tag key restrictions and registration failures](https://docs.micrometer.io/micrometer/reference/1.12/implementations/prometheus.html)
- [Micrometer 1.17 Migration Guide: Prometheus registry and duplicate names changes](https://github.com/micrometer-metrics/micrometer/wiki/1.17-Migration-Guide)
- [MeterRegistry source: re-registering the same ID and meter type checks](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-core/src/main/java/io/micrometer/core/instrument/MeterRegistry.java)
