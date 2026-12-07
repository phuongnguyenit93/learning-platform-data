# Testing MeterFilter Denial, Tag Transformation, and Identity Collisions

MeterFilter decides which meters are registered, transforms `Meter.Id` before registration, and can configure distribution statistics for Timer or DistributionSummary. A faulty filter can drop important metrics, strip necessary tags, merge two distinct series, or conflict with backend rules.

Testing MeterFilter requires verifying both the result inside MeterRegistry and the data that an exporter registry actually publishes. SimpleMeterRegistry is well suited for unit tests because it keeps meters in memory; when rules depend on Prometheus or a specific backend, add integration tests with that registry.

## 1. How Does MeterFilter Participate in Registration?

A meter is created from a name and tags. The registry applies registered MeterFilters before storing the meter. A filter can:

1. Accept or deny the meter.
2. Transform the name, tags, description, or base unit of `Meter.Id`.
3. Configure distribution statistics for Timer and DistributionSummary.

Filters are applied in the order they are configured. ID transformations are chained sequentially; accept or deny decisions are evaluated across filters according to `MeterFilterReply` rules.

~~~mermaid
flowchart TD
    A["Instrumentation creates meter with name + tags"] --> B["MeterFilter 1: map / accept"]
    B --> C["MeterFilter 2: map / accept"]
    C --> D["Next MeterFilter"]
    D --> E{"Registration result"}
    E -->|DENY| F["Return NOOP meter"]
    E -->|ACCEPT or not DENY| G["Create or retrieve meter by transformed ID"]
    G --> H["MeterRegistry"]
~~~

Three values of `MeterFilterReply`:

| Reply | Meaning | Result |
|---|---|---|
| DENY | Reject registration | Registry returns a NOOP meter; recorded data is discarded |
| NEUTRAL | Undecided | Continue evaluating remaining filters |
| ACCEPT | Accept immediately | Stop evaluating subsequent accept decisions and register meter |

Important note: filters only take effect when a meter is registered. Configure the registry and add all MeterFilters before instrumentation creates meters. Adding a filter after meters already exist does not retroactively transform existing meters.

## 2. Using SimpleMeterRegistry for Unit Tests

SimpleMeterRegistry keeps measurements in memory and does not send data to monitoring systems. It allows fast verification of:

- Whether a meter was registered.
- Whether a denied meter became NOOP.
- What the transformed name and tags are.
- Whether two registrations share the same meter ID.
- Whether the meter count stays within limits.

Example Gradle dependencies if the project is not yet BOM-managed:

~~~gradle
testImplementation("io.micrometer:micrometer-core")
testImplementation("org.junit.jupiter:junit-jupiter")
~~~

When a project uses Spring Boot or the Micrometer BOM, there is no need to specify versions manually for BOM-managed dependencies.

Each test should create its own registry. Avoid using `Metrics.globalRegistry` in unit tests because meters and filters can persist across multiple tests, making results dependent on execution order.

## 3. Testing a Filter That Denies Meters

The convenience filter `denyNameStartsWith` rejects any meter whose name starts with the specified prefix:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class MeterFilterDenyTest {

    @Test
    void deniedMeterIsNoopAndIsNotRegistered() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        registry.config()
            .meterFilter(MeterFilter.denyNameStartsWith("debug."));

        Counter denied = registry.counter("debug.events");
        denied.increment();

        assertEquals(0.0, denied.count());
        assertNull(registry.find("debug.events").counter());
        assertTrue(registry.getMeters().isEmpty());
    }

    @Test
    void allowedMeterStillRecordsValues() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        registry.config()
            .meterFilter(MeterFilter.denyNameStartsWith("debug."));

        registry.counter("business.orders").increment();

        assertEquals(
            1.0,
            registry.get("business.orders").counter().count()
        );
    }
}
~~~

The first test verifies two behaviors: the meter does not appear in the registry and incrementing the NOOP meter produces no data. Checking only that the returned Counter value is 0 is insufficient; verify that the meter is unregistered using `registry.find` or `registry.getMeters`.

You can test a more complex condition using a predicate:

~~~java
registry.config().meterFilter(
    MeterFilter.deny(id ->
        id.getName().startsWith("internal.")
            && "true".equals(id.getTag("sensitive"))
    )
);
~~~

The predicate receives `Meter.Id`, so it can inspect the name, tag keys, and tag values present at registration time. Do not use the predicate to read per-call dynamic request context.

## 4. Testing Whitelists and ACCEPT/DENY Ordering

A common pattern to keep only a desired metric group is accepting the wanted prefix and then denying everything else:

~~~java
@Test
void acceptPrefixThenDenyEverythingElse() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    registry.config()
        .meterFilter(MeterFilter.acceptNameStartsWith("http."))
        .meterFilter(MeterFilter.deny());

    registry.counter("http.server.requests").increment();
    registry.counter("database.query.errors").increment();

    assertNotNull(registry.find("http.server.requests").counter());
    assertNull(registry.find("database.query.errors").counter());
    assertEquals(1, registry.getMeters().size());
}
~~~

Meters with prefix `http.` receive reply `ACCEPT` and are registered without checking subsequent accept decisions. Remaining meters receive `NEUTRAL` from the first filter and are then rejected by the `deny` filter.

Filter order is part of the configuration. Changing the order or adding a broad ACCEPT/DENY filter can alter outcomes. Write tests for key branches rather than testing only a single representative metric.

## 5. Testing Tag Value Transformation

`MeterFilter.replaceTagValues` replaces a tag's value using a mapping function. This is useful for normalizing high-cardinality values into finite groups.

For example, URLs containing user IDs are normalized to a route template:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import static org.junit.jupiter.api.Assertions.*;

@Test
void normalizesDynamicUriAndMergesEquivalentMeters() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    registry.config().meterFilter(
        MeterFilter.replaceTagValues(
            "uri",
            uri -> uri.matches("^/users/\\d+$") ? "/users/{id}" : uri
        )
    );

    Counter first = registry.counter(
        "http.server.requests",
        "uri", "/users/42"
    );

    Counter second = registry.counter(
        "http.server.requests",
        "uri", "/users/84"
    );

    assertSame(first, second);

    first.increment();
    second.increment();

    assertEquals(
        2.0,
        registry.get("http.server.requests")
            .tag("uri", "/users/{id}")
            .counter()
            .count()
    );
    assertEquals(1, registry.getMeters().size());
}
~~~

The two initial IDs had different `uri` values. After the filter replaces the tag value, both become the same ID and the registry returns the same Counter. This is intentional aggregation: two requests matching the same route template are merged into one time series.

This result also shows why testing identity after transformation is important. If the replacement function accidentally merges two distinct business groups, measurements lose granularity even though the meter appears to work normally.

## 6. Testing ignoreTags and renameTag

`ignoreTags` removes specified tag keys from every meter. When a tag is removed, meters that previously differed only by that tag can become the same ID and merge.

~~~java
@Test
void ignoredTagCanCauseTwoIdsToBecomeOne() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    registry.config().meterFilter(
        MeterFilter.ignoreTags("requestId")
    );

    Counter first = registry.counter(
        "job.completed",
        "queue", "email",
        "requestId", "req-1"
    );

    Counter second = registry.counter(
        "job.completed",
        "queue", "email",
        "requestId", "req-2"
    );

    assertSame(first, second);

    first.increment();
    second.increment();

    assertEquals(
        2.0,
        registry.get("job.completed")
            .tag("queue", "email")
            .counter()
            .count()
    );
}
~~~

`renameTag` renames a tag key in meters matching a prefix:

~~~java
registry.config().meterFilter(
    MeterFilter.renameTag(
        "http.server",
        "path",
        "uri"
    )
);
~~~

After transformation, meters starting with `http.server` use the `uri` tag instead of `path`. Check both the old and new key names in tests to avoid dashboards or queries still relying on the old schema.

Do not rename a tag if the target key already exists without clearly defining how the two values should be handled. Two keys renamed to the same target key can produce unexpected IDs or lose information.

## 7. Testing Custom map on Meter.Id

When a filter needs to change multiple parts of `Meter.Id` at once, implement `MeterFilter.map`:

~~~java
registry.config().meterFilter(new MeterFilter() {
    @Override
    public Meter.Id map(Meter.Id id) {
        if (id.getName().startsWith("legacy.")) {
            return id
                .withName("service." + id.getName().substring(7))
                .withTag("source", "legacy");
        }
        return id;
    }
});
~~~

You can verify the name and tag after mapping:

~~~java
@Test
void customMapRenamesMeterAndAddsSourceTag() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    registry.config().meterFilter(new MeterFilter() {
        @Override
        public Meter.Id map(Meter.Id id) {
            if (id.getName().startsWith("legacy.")) {
                return id
                    .withName("service." + id.getName().substring(7))
                    .withTag("source", "legacy");
            }
            return id;
        }
    });

    registry.counter("legacy.orders").increment();

    assertEquals(
        1.0,
        registry.get("service.orders")
            .tag("source", "legacy")
            .counter()
            .count()
    );
    assertNull(registry.find("legacy.orders").counter());
}
~~~

`map` should be a deterministic transformation based on `Meter.Id` and static configuration such as application name or region. Do not use `map` to pull user IDs, request IDs, or current request data. `MeterFilter` runs at meter registration time; per-request dynamic data must be supplied in instrumentation or an `ObservationConvention`.

## 8. Limiting Cardinality with maximumAllowableTags

`maximumAllowableTags` limits the number of distinct values for a tag key on meters whose name starts with a prefix. When the limit is exceeded, the `onMaxReached` filter is applied to new meters.

~~~java
@Test
void deniesMetersAfterTagValueLimit() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            2,
            MeterFilter.deny()
        )
    );

    registry.counter(
        "http.server.requests", "uri", "/orders"
    ).increment();

    registry.counter(
        "http.server.requests", "uri", "/products"
    ).increment();

    registry.counter(
        "http.server.requests", "uri", "/customers"
    ).increment();

    assertEquals(2, registry.getMeters().size());
    assertNull(
        registry.find("http.server.requests")
            .tag("uri", "/customers")
            .counter()
    );
}
~~~

In the example, the first two `uri` values are registered; the third is denied because it exceeds the limit. You can replace `MeterFilter.deny()` with another filter to handle meters past the threshold according to your desired policy.

`maximumAllowableTags` is a guardrail at the registry level, not a substitute for route normalization and proper tag design in instrumentation. If the filter denies meters beyond the threshold, measurements for those meters are dropped. Log or emit a warning when the limit is hit to detect cardinality bugs rather than treating metric loss as normal.

`maximumAllowableMetrics` can also cap the total number of registered meters. When using a total cap, ensure critical metrics get a chance to register before less important ones; this cap does not inherently understand business priority.

## 9. Distinguishing Identity Collision from Tag Schema Differences

Meters in Micrometer are identified by name and tag set. Two situations should be distinguished:

| Situation | Meaning | Possible outcome |
|---|---|---|
| Two distinct IDs normalized by a filter into the same name and tags | Identity collision after mapping | Registry shares one meter; measurements are merged |
| Same metric name but meters have different sets of tag keys | Inconsistent metric schema | Specific registry/backend may warn or reject a meter |

Example of collision after mapping:

- ID A: `http.server.requests`, `uri=/users/42`
- ID B: `http.server.requests`, `uri=/users/84`
- After normalization: both have `uri=/users/{id}`

The two IDs have become one identity. If both represent the same route template, aggregation is correct. If they represent two groups that must be tracked separately, the filter is losing classification data.

Tag key differences are a separate issue. Two meters with the same name where one has a `method` tag and the other has a `status` tag create two different label schemas. Prometheus strongly recommends that all series belonging to the same metric family have a consistent set of label keys. Depending on the Prometheus client and version, inconsistent schemas may generate warnings or prevent a meter from registering; therefore, instrumentation should keep the same set of tag keys for a given metric name.

A stable design is to always emit the full set of tag keys, using fallback values for inapplicable dimensions:

~~~java
registry.counter(
    "api.calls",
    "method", "GET",
    "status", "200"
).increment();

registry.counter(
    "api.calls",
    "method", "POST",
    "status", "500"
).increment();
~~~

Both series have `method` and `status`. If a dimension is unknown, use a bounded value like `unknown` or `none` per application convention.

## 10. Testing Tag Schema with PrometheusMeterRegistry

SimpleMeterRegistry does not model every exporter constraint. For applications exporting to Prometheus, include an integration test that creates a `PrometheusMeterRegistry` and checks the exposition output:

~~~java
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PrometheusMeterIdentityTest {

    @Test
    void metersWithSameNameUseSameTagKeys() {
        PrometheusMeterRegistry registry =
            new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

        registry.counter(
            "api.calls",
            "method", "GET",
            "status", "200"
        ).increment();

        registry.counter(
            "api.calls",
            "method", "POST",
            "status", "500"
        ).increment();

        String exposition = registry.scrape();

        assertTrue(exposition.contains("method=\"GET\""));
        assertTrue(exposition.contains("method=\"POST\""));
        assertTrue(exposition.contains("status=\"200\""));
        assertTrue(exposition.contains("status=\"500\""));
    }
}
~~~

This is an integration check against the newer Prometheus client, using package `io.micrometer.prometheusmetrics`. If the project uses the legacy `simpleclient` registry, package names and constructors differ; keep dependencies and APIs aligned with the project's BOM.

You can register a listener to collect meter registration failure reasons:

~~~java
List<String> registrationFailures = new ArrayList<>();

registry.config().onMeterRegistrationFailed(
    (id, reason) -> registrationFailures.add(reason)
);
~~~

When testing a case that intentionally creates an inconsistent schema, inspect the listener, logs, and scrape output according to the behavior of the Prometheus client version in use. Do not assume all client versions report errors identically. The most reliable test ensures instrumentation always produces the same set of tag keys for a metric name.

## 11. Testing Collisions Where Filters Merge Two IDs

A test should explicitly verify when aggregation is intentional:

~~~java
@Test
void mappingCollisionIsIntentionalAndObservable() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    registry.config().meterFilter(
        MeterFilter.replaceTagValues(
            "region",
            region -> region.equals("north") || region.equals("south")
                ? "domestic"
                : region
        )
    );

    Counter north = registry.counter(
        "orders.created", "region", "north"
    );
    Counter south = registry.counter(
        "orders.created", "region", "south"
    );

    assertSame(north, south);

    north.increment(3);
    south.increment(2);

    assertEquals(
        5.0,
        registry.get("orders.created")
            .tag("region", "domestic")
            .counter()
            .count()
    );
}
~~~

If business requirements need to compare `north` and `south`, the test above should fail by design: both regions are being merged into `domestic`. Keep those values separate or merge only truly equivalent values.

An identity test should verify all three things:

1. Does the post-filter ID have the expected name and tags?
2. Are meters from different sources merged into the same ID?
3. If merged, does the aggregation match the business meaning?

## 12. Testing map and accept Ordering

Filters can combine ID transformations with accept/deny decisions. Write tests to ensure configured ordering does not cause unintended side effects.

For example, adding common tags before denying meters:

~~~java
import io.micrometer.core.instrument.Tags;

registry.config()
    .meterFilter(MeterFilter.commonTags(
        Tags.of("application", "checkout")
    ))
    .meterFilter(MeterFilter.denyNameStartsWith("debug."));
~~~

When testing, verify that allowed meters receive the `application=checkout` tag and meters with the `debug.` prefix do not appear. If there are multiple `map` filters, verify the final ID after all transformations rather than testing only a single filter in isolation.

Do not rely on arbitrary Spring bean declaration order. If one policy must run before another, configure the order explicitly where the registry is created or use Spring's ordering mechanism appropriate for the application version.

## 13. Testing MeterFilter in Spring Boot

In Spring Boot, you can declare a `MeterFilter` as a bean to apply it to Boot-managed registries:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricsFilterConfiguration {

    @Bean
    MeterFilter denyDebugMeters() {
        return MeterFilter.denyNameStartsWith("debug.");
    }
}
~~~

An integration test with `ApplicationContext` should verify that the filter bean is actually attached to the `MeterRegistry` used by the application:

~~~java
@SpringBootTest
class MetricsFilterIntegrationTest {

    @Autowired
    MeterRegistry registry;

    @Test
    void springManagedRegistryAppliesDenyFilter() {
        registry.counter("debug.internal.events").increment();
        registry.counter("checkout.orders.created").increment();

        assertNull(
            registry.find("debug.internal.events").counter()
        );

        assertNotNull(
            registry.find("checkout.orders.created").counter()
        );
    }
}
~~~

If the application has multiple registries, verify that the filter is applied to the right registry and does not accidentally block metrics on another backend. Filters are per-registry configuration; do not assume a secondary or manually created registry outside Spring receives the same beans.

## 14. Minimum Test Suite for a MeterFilter Policy

A filter policy should have test cases corresponding to its decisions:

| Group | Test case | What to verify |
|---|---|---|
| Deny | Meter matches condition | Not registered; recording operations become NOOP |
| Allow | Meter does not match condition | Still registered and recording |
| Accept/Deny chain | Whitelisted and non-whitelisted meters | Right outcome according to filter order |
| Transform | Tag value or key is normalized | Final ID has exact expected name and tags |
| Collision | Two IDs become one after map | Single meter and intended aggregation or detected collision |
| Cardinality cap | Tag values exceed limit | Excess meters handled according to `onMaxReached` |
| Backend schema | Same metric name has consistent tag keys | Exporter registry scrapes expected data |
| Spring Boot | Filter bean auto-configured | Application-managed registry applies the filter |

Do not test a `MeterFilter` implementation solely by calling `map()` or `accept()` directly. Create meters through `MeterRegistry` to verify the full filter chain and registration behavior.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding filters after meters were registered | Existing meters are not transformed | Configure filters before instrumentation |
| Checking only that returned Counter equals 0 | Fails to distinguish a NOOP meter from an unincremented real meter | Check `registry.find` and `registry.getMeters` |
| Assuming DENY throws an exception | Wrong test expectation; code continues with NOOP | Verify meter is unregistered and data is dropped |
| Using ACCEPT without understanding order | A broad filter may let unintended meters through | Test ACCEPT, NEUTRAL, and DENY branches |
| Overly broad tag normalization | Multiple data groups merged together | Verify post-mapping identity and aggregation meaning |
| Using MeterFilter to read request context | Dynamic tags mismatch registration lifecycle | Pass request data in instrumentation |
| Renaming tag keys without updating dashboards | Legacy queries no longer find series | Manage schema and tag migrations |
| Same metric name missing tag keys on some meters | Exporter/backend may reject or interpret inconsistently | Emit full tag key set with fallback values |
| Testing only with SimpleMeterRegistry | Misses constraints of Prometheus or other backends | Add integration tests with the target registry |
| Using global registry in tests | Meters/filters leak across tests | Create a separate registry for each test |

## 16. Pre-Production Checklist for MeterFilter

- [ ] Registry is configured before the first meter is registered.
- [ ] Each filter has tests for both DENY and allowed branches.
- [ ] Tests verify denied meters are NOOP and absent from the registry.
- [ ] Ordering of ACCEPT, NEUTRAL, and DENY is tested.
- [ ] Post-map name and tags are verified via `MeterRegistry`.
- [ ] Cases where two IDs merge are checked against business meaning.
- [ ] Tag values are normalized to route templates or finite groups.
- [ ] `maximumAllowableTags` has an appropriate `onMaxReached` policy and alerting.
- [ ] The same metric name always uses the same set of tag keys.
- [ ] Integration tests exist with Prometheus or the target registry.
- [ ] Registration failures are observed when the exporter provides a callback.
- [ ] Spring Boot registries and secondary registries have the expected filter configuration.
- [ ] Unit tests use isolated registries without global state.

MeterFilter serves as both a cost-control layer and part of the metrics schema. Tests must verify that blocked meters truly become NOOP, tags are normalized properly, and post-transformation IDs do not collide unexpectedly. Finally, verify tag schemas with an actual exporter registry: a simple `MeterRegistry` may accept mismatched IDs, whereas Prometheus strongly recommends keeping a consistent set of label keys for the same metric name.

## References

- [Micrometer Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [MeterFilter API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/config/MeterFilter.html)
- [MeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html)
