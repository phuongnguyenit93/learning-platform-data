# Looking Up Meters Using find, get, Name, and Tag Sets

`MeterRegistry` not only creates and manages meters but also provides APIs to look up registered meters. Two commonly used lookup methods are `find(name)` and `get(name)`. Both start with the metric name and can then add criteria by tags and meter type such as Counter, Gauge, Timer, or DistributionSummary.

Lookups are very useful when checking whether a meter exists, reading measurements in tests, verifying instrumentation, or finding all meters belonging to a group. However, looking up in a registry only operates on meters currently registered in that registry's memory; it does not query historical data in Prometheus or another metrics backend.

## 1. Looking Up Meters by Name and Tags

In Micrometer, a meter is identified by its name and tag set. For example, the two meters below share a name but differ in tags, so they are two distinct meters:

```java
Counter webOrders = registry.counter(
    "orders.created",
    "channel", "web"
);

Counter mobileOrders = registry.counter(
    "orders.created",
    "channel", "mobile"
);
```

You can visualize them as:

```text
orders.created{channel=web}
orders.created{channel=mobile}
```

When looking up only by the name `orders.created`, the registry can match both meters. When adding `channel=web`, the result is narrowed down to the meter carrying that tag.

The metric name is the starting point of the query. Tags help select the right dimension of data. If the name and tags are not enough to uniquely identify a single meter, retrieve all matching results instead of assuming there is only one meter.

## 2. Using find() When the Result Might Not Exist

`MeterRegistry.find(String name)` starts a search and returns a `Search` object. You can chain conditions with `tag(...)` or `tags(...)`, and then retrieve the meter of the desired type.

Example:

```java
Counter counter = registry.find("orders.created")
    .tag("channel", "web")
    .counter();

if (counter != null) {
    double count = counter.count();
    // Use the recorded number of created orders
}
```

If no matching meter exists, `counter()` returns `null`. Therefore, `find()` is appropriate when a meter might not be registered yet, such as in conditionally configured applications, in tests, or when an optional component has not been initialized.

You can search by multiple tags at once:

```java
Timer timer = registry.find("http.server.requests")
    .tags(
        "method", "GET",
        "status", "200"
    )
    .timer();
```

`tags(...)` accepts key/value pairs, so the number of arguments passed must be even. If you only need a single condition, using `tag(key, value)` makes the code easier to read.

### Retrieving All Matching Meters

If a single name has multiple tag combinations, you can use `meters()` to retrieve all meters meeting the criteria:

```java
Collection<Meter> orderMeters = registry.find("orders.created")
    .meters();

for (Meter meter : orderMeters) {
    System.out.println(meter.getId());
}
```

When there are no matches, `find(...).meters()` returns an empty collection. The `meter()` method returns the first matching meter, or `null` if none exists.

Because `meter()` and typed accessors such as `counter()` only retrieve a single result, do not use them when the search criteria might match multiple tag combinations and the application needs to process all of them. In that case, use `meters()`, `counters()`, `timers()`, or the corresponding collection accessor.

## 3. Using get() When the Meter Must Exist

`MeterRegistry.get(String name)` creates a `RequiredSearch`. It works similarly to `find()` in how conditions are added, but with required semantics: if no meter satisfies all search conditions, Micrometer throws `MeterNotFoundException`.

Example:

```java
Counter counter = registry.get("orders.created")
    .tag("channel", "web")
    .counter();

double created = counter.count();
```

The snippet above assumes that the meter `orders.created{channel=web}` has definitely been registered. If that assumption is wrong, the call throws an exception instead of returning `null`.

You can use `get()` when the existence of a meter is a mandatory condition, such as in tests verifying instrumentation or in configuration checks after components have initialized.

### Comparing find() and get()

| Criterion | `find(name)` | `get(name)` |
|---|---|---|
| Search type | `Search` | `RequiredSearch` |
| When no meter matches | Returns `null` or an empty collection depending on accessor | Throws `MeterNotFoundException` |
| When to use | The meter may not exist yet | The meter must exist |
| Supports filtering by tags | Yes | Yes |
| Supports retrieving by meter type | Yes | Yes |

Choose the API based on the processing flow's expectation. If a missing meter is a normal state, `find()` allows conditional handling. If a missing meter indicates a configuration or instrumentation bug, `get()` makes the error fail loudly.

## 4. How Are Metric Names Matched?

`find(name)` and `get(name)` start with a specific metric name. Example:

```java
Meter meter = registry.find("orders.created").meter();
```

The name is matched by exact name value, not as a substring search like text search. If you need to find multiple names matching a condition, the `Search` API supports a predicate for names:

```java
import io.micrometer.core.instrument.search.Search;

Collection<Meter> orderMeters = Search.in(registry)
    .name(name -> name.startsWith("orders."))
    .meters();
```

Predicates help list meters by prefix convention, but they should be used deliberately. In applications with many meters, a broad prefix query can return a large collection. For business code that needs a specific meter, an exact name is clearer and less expensive.

## 5. How Are Tags Matched?

Tag conditions in `Search` mean that a meter must contain the requested key/value pairs. This is matching against the specified tags; it does not necessarily require the meter to have only those exact tags.

For example, suppose the registry contains these meters:

```text
orders.created{channel=web}
orders.created{channel=web, region=sg}
orders.created{channel=mobile}
```

The query:

```java
Collection<Meter> webOrders = registry.find("orders.created")
    .tag("channel", "web")
    .meters();
```

can return both meters with `channel=web`, including the meter that also has the `region=sg` tag.

If you need one exact meter, pass the complete expected tag set:

```java
Counter webOrdersInSingapore = registry.find("orders.created")
    .tags(
        "channel", "web",
        "region", "sg"
    )
    .counter();
```

Key points to remember:

- `tag(key, value)` filters by a single tag pair.
- `tags(key1, value1, key2, value2)` filters by multiple tag pairs.
- `tagKeys(...)` can restrict results by the presence of tag keys without specifying values.
- Tag conditions combine together to narrow results.
- If the criteria can still match multiple meters, `meters()` or collection accessors prevent missing results.

Do not assume `tags(...)` performs an exact equality comparison on the entire tag set. If you need a single meter, specify every tag dimension present in that identity and verify the result in tests.

## 6. Looking Up by Meter Type

After specifying the name and tags, you can request the meter by its specific type:

| Accessor | Returned Meter Type |
|---|---|
| `counter()` | Counter |
| `gauge()` | Gauge |
| `timer()` | Timer |
| `summary()` | DistributionSummary |
| `functionCounter()` | FunctionCounter |
| `functionTimer()` | FunctionTimer |
| `longTaskTimer()` | LongTaskTimer |
| `timeGauge()` | TimeGauge |
| `meter()` | Any Meter matching the search criteria |

Example:

```java
Timer requestTimer = registry.find("http.server.requests")
    .tag("method", "GET")
    .timer();

DistributionSummary payloadSize = registry.find("http.request.size")
    .tag("format", "json")
    .summary();

Gauge queueDepth = registry.find("worker.queue.depth")
    .tag("queue", "email")
    .gauge();
```

With `find()`, if there is no meter of the requested type, the accessor returns `null`. With `get()`, if no meter satisfies the criteria and requested type, the accessor throws `MeterNotFoundException`.

Type constraints are very helpful when a single metric name has multiple meters across different tags or when checking a specific instrumentation. They also catch wrong assumptions: if code expects a Timer while the registry only has a Counter with that name and tags, a Timer query cannot return the Counter.

## 7. Complete Example with SimpleMeterRegistry

`SimpleMeterRegistry` stores measurements in memory and is suitable for examples and testing lookups without an external backend.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.Collection;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class MeterRegistryLookupTest {

    @Test
    void findsMeterByNameTagsAndType() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter webOrders = registry.counter(
            "orders.created",
            "channel", "web"
        );
        webOrders.increment(3);

        registry.counter(
            "orders.created",
            "channel", "mobile"
        ).increment(2);

        Counter found = registry.find("orders.created")
            .tag("channel", "web")
            .counter();

        assertThat(found).isSameAs(webOrders);
        assertThat(found.count()).isEqualTo(3.0);

        Collection<Meter> allOrderMeters = registry.find("orders.created")
            .meters();

        assertThat(allOrderMeters).hasSize(2);
    }

    @Test
    void findReturnsNullWhenNoMeterMatches() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter missing = registry.find("orders.created")
            .tag("channel", "web")
            .counter();

        assertThat(missing).isNull();
    }

    @Test
    void getThrowsWhenRequiredMeterDoesNotExist() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        assertThatThrownBy(() ->
            registry.get("orders.created")
                .tag("channel", "web")
                .counter()
        ).isInstanceOf(
            io.micrometer.core.instrument.search.MeterNotFoundException.class
        );
    }

    @Test
    void findsTimerByExactNameAndTags() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Timer timer = registry.timer(
            "orders.processing",
            "operation", "create"
        );
        timer.record(() -> { });

        Timer found = registry.find("orders.processing")
            .tags("operation", "create")
            .timer();

        assertThat(found).isSameAs(timer);
        assertThat(found.count()).isEqualTo(1);
    }
}
```

The tests above verify four important behaviors: finding the right meter by name and tags, retrieving all matching meters, handling missing meters with `find()`, and detecting missing required meters with `get()`.

## 8. Inspecting the Entire Registry While Debugging

When you do not yet know which meter names have been registered, you can iterate over the list of existing meters:

```java
registry.getMeters().forEach(meter -> {
    System.out.printf(
        "name=%s, type=%s, tags=%s%n",
        meter.getId().getName(),
        meter.getId().getType(),
        meter.getId().getTags()
    );
});
```

Or use `forEachMeter(...)`:

```java
registry.forEachMeter(meter ->
    log.debug(
        "Meter name={}, type={}, tags={}",
        meter.getId().getName(),
        meter.getId().getType(),
        meter.getId().getTags()
    )
);
```

This is a useful way to inspect instrumentation after the Spring context starts. You can verify whether a bean registered the expected meter, see which common tags are being applied, and spot meters with the same name but different tags.

Do not iterate over the entire registry on every request. This is a diagnostic or verification operation, not an optimal way to fetch measurements on the hot path. If the application needs to read or update a meter frequently, keep a reference to the meter after registration or look it up during component initialization.

## 9. Common Misconceptions

| Misconception | Reality |
|---|---|
| `find()` creates a meter if it does not exist | `find()` only searches for already existing meters |
| `get()` returns `null` when missing | `get()` requires a match and throws `MeterNotFoundException` |
| Passing one tag matches the exact full identity | A meter with additional tags can still match |
| `meter()` always returns all meters with the same name | `meter()` returns the first matching meter; use `meters()` to retrieve all |
| `find(name)` searches for a substring in the name | The name string is matched exactly; use a predicate if name rules are needed |
| Registry lookup reads data from Prometheus | Lookup only inspects meters registered in the current registry |
| Looking up repeatedly on every update is optimal | Prefer holding the meter reference in a field whenever possible |

Another note: `find()` and `get()` do not replace registration APIs such as `registry.counter(...)`, `registry.timer(...)`, or builder `register(registry)`. Registration APIs can create a new meter if it does not exist; lookup APIs only inspect existing meters.

## 10. Checklist for Looking Up Meters

- [ ] Identify the right registry containing the meter you want to find.
- [ ] Use the exact metric name.
- [ ] Add the necessary tag pairs to narrow down the result.
- [ ] Remember that tag conditions can match meters containing extra tags.
- [ ] Choose the accessor matching the meter type.
- [ ] Use `find()` when the result may not exist and handle `null`.
- [ ] Use `get()` when the meter must exist and you want to catch missing meters.
- [ ] Use `meters()` or collection accessors if the query can match multiple meters.
- [ ] Use `getMeters()` or `forEachMeter(...)` when inspecting the entire registry.
- [ ] Keep meter references in the component instead of looking them up repeatedly on the hot path.

`find()` and `get()` allow querying registered meters by name, tags, and type. Use `find()` for optional cases, `get()` for required conditions, and retrieve a collection when multiple tag combinations may exist. Understanding tag matching semantics and registry scope keeps instrumentation checks accurate, prevents reading the wrong meter, and helps diagnose observability configuration.

## References

- [Micrometer MeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html) — describes `find(name)`, `get(name)`, and meter management APIs.
- [Micrometer Search API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/search/Search.html) — search criteria by name, tags, type, and retrieving single or multiple results.
- [Micrometer RequiredSearch API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/search/RequiredSearch.html) — required lookup and exception when no matching meter exists.
- [Micrometer Registry reference](https://docs.micrometer.io/micrometer/reference/concepts/registry.html) — how registries manage meters and recommendations for retaining meter references when appropriate.
