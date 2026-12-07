# Changing Metadata or Tags After a Meter Has Been Registered

In Micrometer, a meter is registered with a specific identity and configuration set. Once the registry has created a meter, you cannot directly mutate that meter's name, tags, description, base unit, or distribution configuration as you would modify properties on an ordinary object.

The most important point is that tags participate in a meter's identity. Re-registering with the same name while changing a tag value normally creates a different meter and a new time series. Re-registering with the same identity while changing the description does not automatically update the existing meter's metadata. Therefore, changes must be designed around the registration lifecycle and a data migration plan.

## 1. Distinguishing Identity, Metadata, and Measured Values

A meter is typically described by the following components:

| Component | Example | Role |
|---|---|---|
| Name | `orders.created` | Identifies the quantity being measured |
| Tag key/value | `channel=web` | Slices measurements into analytical dimensions |
| Meter type | Counter, Gauge, Timer | Defines how measurements are recorded and interpreted |
| Description | Number of successfully created orders | Explains the meter's meaning |
| Base unit | orders, seconds, bytes | Expresses the unit of the value |
| Distribution config | Histogram, percentiles, expected range | Governs how the meter records distributions |

Name and tags form the identity used by the registry to distinguish meters. Two meters with the same name but different tag values are two separate meters. Example:

- `orders.created{channel="web"}`
- `orders.created{channel="mobile"}`

These are two separate time series, even though both measure created order counts.

Description and base unit are metadata describing the meter. They are not tag dimensions for filtering individual events. Histogram or percentile configurations determine how the meter collects and exports distribution statistics.

A meter's semantics must remain consistent throughout its lifecycle. If a metric once represented monetary amounts in VND and switches to USD while keeping the same name and identity, dashboards could sum or compare two quantities that do not share the same unit.

## 2. Why Cannot an Already Registered Meter Be Modified?

### Meter.Id Is an Immutable Identity

Micrometer represents a meter's identity and metadata with `Meter.Id`. This is an immutable object. Operations that produce a new ID, such as changing the name or tags, create a different ID; they do not mutate the ID of a meter already inside the registry.

The registry manages registered meters and prevents duplicate meters with the same identity. When re-registering with the same name and the same tag set, the registry normally returns the existing meter. Passing new description or base unit values through the builder does not mean the old meter's metadata gets updated.

Example:

```java
Counter original = Counter.builder("orders.created")
    .description("Number of successfully created orders")
    .baseUnit("orders")
    .tag("channel", "web")
    .register(registry);

// Same name and same tags, but a new description.
Counter attemptedUpdate = Counter.builder("orders.created")
    .description("Number of confirmed orders")
    .baseUnit("orders")
    .tag("channel", "web")
    .register(registry);
```

The second registration is not an operation that updates the description of the first meter. The registry already holds a meter with that identity, so the application should not rely on the second builder to change metadata of a running meter.

If you need to change a tag value, the outcome differs:

```java
Counter webCounter = Counter.builder("orders.created")
    .description("Number of successfully created orders")
    .baseUnit("orders")
    .tag("channel", "web")
    .register(registry);

Counter mobileCounter = Counter.builder("orders.created")
    .description("Number of successfully created orders")
    .baseUnit("orders")
    .tag("channel", "mobile")
    .register(registry);
```

Because the two counters have different tags, they are two separate meters. The meter for `channel=web` still exists; registering the meter for `channel=mobile` neither modifies nor replaces the old meter.

### Changing Tags Creates New Time Series

Metrics backends store measurements by metric name and tag/label dimensions. When tags change, the backend sees a different time series. For example, previously the application only had:

```text
orders.created{application="orders-service"}
```

After adding a `region` tag, the new meter can appear as:

```text
orders.created{application="orders-service", region="ap-southeast-1"}
```

Both the old and new series may appear together during a transition period. Historical data for the old series can remain in the backend according to retention policies, even after the application stops emitting it.

Therefore, changing tags is a metrics data schema change. Dashboards, queries, alerts, and analytical workflows that depend on that schema must all be reviewed.

## 3. Which Metadata Can Change and How?

### Description

Description explains the meaning of a meter. Set the description right when creating the meter:

```java
Counter.builder("orders.created")
    .description("Number of successfully created orders")
    .register(registry);
```

If you only need to revise the wording in source code, update the builder and roll out a new registry through the application startup lifecycle. Do not assume that calling the builder again on a running registry will update the description of an existing meter.

The description should accurately describe the event or quantity and avoid per-request, time-varying, or per-user text.

### Base Unit

Base unit helps readers and backends understand the unit of the measurement. Use one consistent unit across the entire metric lifecycle.

```java
DistributionSummary.builder("orders.payload.size")
    .description("Order payload size")
    .baseUnit("bytes")
    .register(registry);
```

If you are only refining description wording, you can update it on the next registry initialization. If you are changing the unit or physical meaning of the value, treat it as a metric contract change. Create a new metric name or a new version so old and new data are not misinterpreted together.

For example, if `orders.value` previously recorded VND and a new version records USD, do not continue emitting USD values under the same metric identity as if they were still VND. You can move to a clear name such as `orders.value.usd`, or normalize all data into one unified currency before recording.

### Meter Type

Meter type determines how data is interpreted. Counter, gauge, timer, and distribution summary cannot be swapped merely by changing metadata. If the same name and tags change semantics from event count to current state, choose a new metric name that fits the new meaning.

Example:

- `orders.created`: count of order creation events, using a counter.
- `orders.pending`: number of orders currently pending at observation time, using a gauge.

Using separate names prevents dashboards and operators from confusing cumulative counts with current state.

### Histogram and Percentile Configuration

Histogram settings, percentiles, minimum/maximum expected values, and distribution properties must be configured when the meter is created or via filters applied during registration.

```java
import java.time.Duration;

Timer.builder("orders.payment.duration")
    .description("Payment processing time")
    .publishPercentileHistogram()
    .minimumExpectedValue(Duration.ofMillis(1))
    .maximumExpectedValue(Duration.ofSeconds(10))
    .register(registry);
```

Once a timer has been registered, do not expect changing a builder call to reconfigure the histogram of the existing timer. If you need to change how distributions are collected, plan to create a new registry or migrate to a new metric depending on impact and backend compatibility requirements.

## 4. Changing Tags: Creating a New Meter Instead of Mutating the Old One

Tags represent an analytical dimension with an expected finite value set. When a tag value changes, the registry creates or retrieves the meter matching the new name-and-tag combination.

Example counting orders by channel:

```java
private String normalizeChannel(String channel) {
    return switch (channel) {
        case "web", "mobile", "partner" -> channel;
        default -> "other";
    };
}

public void recordOrderCreated(String channel) {
    registry.counter(
        "orders.created",
        "channel",
        normalizeChannel(channel)
    ).increment();
}
```

Each valid value creates a separate meter:

- `orders.created{channel="web"}`
- `orders.created{channel="mobile"}`
- `orders.created{channel="partner"}`
- `orders.created{channel="other"}`

This is the right pattern when you want to analyze event counts along a low-cardinality, stable dimension.

Do not use tags to describe the continuously changing state of the same object. For example, if you want to know how many jobs are currently in the pending state, measure the count with a gauge. If you want to count how many times jobs transitioned to success or failed, use a counter with an `outcome` tag from a fixed value set.

### Normalizing Tag Values

Raw input data should not be used directly as a tag if it can contain unbounded values. Map it to a finite set of values:

```java
private String normalizeOutcome(String rawOutcome) {
    return switch (rawOutcome) {
        case "success", "rejected", "failed" -> rawOutcome;
        default -> "other";
    };
}
```

Do not attach the following values to tags:

- User IDs, order IDs, or request IDs.
- Emails, phone numbers, access tokens.
- Full URLs or query strings.
- Exception details or free-form error messages.
- Timestamps or random values.
- Arbitrary tenant names if the number of tenants can grow without bound.

Each tag combination can create a time series. If a tag has millions of values, the number of meters and storage costs can grow very quickly.

## 5. Common Tags and MeterFilters Must Be Configured at the Right Time

### Common Tags

Common tags are tags added to many meters in a registry. They are useful for attaching stable information such as application name, environment, or deployment region.

```java
registry.config().commonTags(
    "application", "orders-service",
    "environment", "production"
);
```

Configure common tags before meters are registered. If you add common tags after some meters already exist, older meters keep their old identities while meters registered later may receive the new tags. As a result, the same metric name can appear with inconsistent tag schemas.

In Spring Boot, you can configure them via properties:

```properties
management.metrics.tags.application=orders-service
management.metrics.tags.environment=production
```

Or use a `MeterRegistryCustomizer` to configure the registry at initialization:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
            "application", "orders-service",
            "environment", "production"
        );
    }
}
```

Placing common tags in one central configuration ensures all binders and business meters follow the same convention, provided they are registered after the customizer configures the registry.

### MeterFilter

`MeterFilter` can transform, deny, or configure meters during registration. For example, adding common tags, renaming meters, bounding tag values, or applying distribution settings.

```java
registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "orders.created",
        "channel",
        10,
        MeterFilter.deny()
    )
);
```

This filter limits the number of distinct values for the `channel` tag on the `orders.created` meter. When the limit is exceeded, new meters can be denied according to the chosen filter.

Filters are applied during meter registration. Installing a filter after a meter already exists does not retroactively alter that meter's ID, tags, or configuration. Therefore:

1. Configure filters before binders and business code register meters.
2. Ensure filters do not conflict over names or tags.
3. Check filter ordering when multiple filters transform the same meter.
4. Inspect the actual meter count after application startup.

Do not use filters as an ad-hoc way to mutate the schema of running meters. When a schema already exists, handle changes with a clear migration plan.

## 6. Adding, Renaming, or Removing Tags in a Running System

Common schema changes require different handling:

| Change | Behavior in Registry | Action Needed |
|---|---|---|
| Change tag value | Creates a meter with a different identity | Pick the new value set and update queries |
| Add tag | Creates a new identity combination | Prepare dashboards and alerts to recognize the new tag |
| Remove tag | Creates a new identity with fewer dimensions | Check the risk of merging multiple data groups |
| Rename metric | Creates a different meter | Update queries and transition plan |
| Change description | Does not update already registered meter | Update on the next registry initialization |
| Change base unit | Does not modify metadata of existing meter | Keep old unit or create a new metric if semantics changed |
| Change meter type | Changes measurement semantics | Use a new metric name |
| Change histogram/percentile | Does not reconfigure already registered meter | Configure before registration or migrate in a controlled manner |

### Tag Migration Process

Suppose the system currently exports:

```text
orders.created{application="orders-service"}
```

The operations team wants to break it down further by `channel`.

**Step 1: Finalize the new schema**

Define the tag name, value set, normalization rules, and expected series count. Do not put IDs or unbounded values into tags.

**Step 2: Update instrumentation**

Register the meter with the new tag at the recording site. Verify that tag values are normalized.

**Step 3: Inspect the output**

Read the metrics endpoint or registry to confirm the new meter has the right tags, no unexpected empty tags, and no unanticipated cardinality growth.

**Step 4: Update dashboards and alerts**

Queries that assume the old schema must be reviewed. If new queries group by `channel`, ensure historical data lacking this dimension is handled appropriately.

**Step 5: Choose when to retire the old schema**

Once dashboards and alerts use the new schema, stop recording the old meter. Historical old data can remain in the backend until retention expires.

### Should You Dual-Write Old and New Meters?

Dual-writing can be helpful during a transition period when you need to compare numbers or upgrade dashboards in phases. However, if both meters represent the same event and a query aggregates both, results can be double-counted.

If dual-writing is necessary:

- Separate metric names or schema versions clearly enough that queries can select accurately.
- Specify which dashboards read the old metric and which read the new metric.
- Do not sum two streams of the same event in a single total chart.
- Set a deadline for ending dual-write and criteria for retiring the old metric.

Do not dual-write merely out of caution. Only use it when there is a specific compatibility or migration verification requirement.

## 7. Removing Old Meters from the Registry

Micrometer provides an operation to remove a meter from a registry. When you need to stop exporting a specific meter, you can retain a reference to the registered meter and call:

```java
registry.remove(oldMeter);
```

This removes the meter from the current registry. It does not delete historical data already stored by the backend. Places still holding references to the old meter object must also be checked so they do not keep recording into a meter no longer managed by the registry.

Only remove specific meters once the impact is well understood. Avoid calling `registry.clear()` to handle a small change, because that removes every meter in the registry, including those registered by frameworks and binders.

In many applications, the simplest way to remove old meters is to deploy a new version and let a fresh registry be created during startup. With long-lived registries or plugin systems, explicitly manage meter lifecycles and held references.

## 8. Testing Metadata and Tag Changes

Testing with `SimpleMeterRegistry` helps verify that the registry creates the right meter for each tag combination and retains the metadata set on the first registration.

Example verifying that two tag values create two separate meters:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MeterIdentityTest {

    @Test
    void differentTagValuesCreateDifferentMeters() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter web = Counter.builder("orders.created")
            .description("Number of created orders")
            .tag("channel", "web")
            .register(registry);

        Counter mobile = Counter.builder("orders.created")
            .description("Number of created orders")
            .tag("channel", "mobile")
            .register(registry);

        web.increment(2);
        mobile.increment(3);

        assertEquals(
            2.0,
            registry.get("orders.created")
                .tag("channel", "web")
                .counter()
                .count()
        );

        assertEquals(
            3.0,
            registry.get("orders.created")
                .tag("channel", "mobile")
                .counter()
                .count()
        );
    }
}
```

You can also verify that metadata stays as set on the first meter:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MeterMetadataTest {

@Test
void reRegisteringSameIdentityDoesNotUpdateExistingDescription() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    Counter original = Counter.builder("orders.created")
        .description("Initial description")
        .tag("channel", "web")
        .register(registry);

    Counter secondRegistration = Counter.builder("orders.created")
        .description("New description")
        .tag("channel", "web")
        .register(registry);

    assertEquals("Initial description", original.getId().getDescription());
    assertEquals(
        "Initial description",
        secondRegistration.getId().getDescription()
    );
}
}
```

In addition to unit tests, write integration tests verifying:

- Common tags are attached to meters when the registry initializes.
- Binders are registered after registry configuration and receive the right filters.
- Meters denied by filters do not appear on the endpoint.
- New tags appear properly in Prometheus scrape output.
- Dashboards and alerts use the new schema.
- Old and new metrics are not summed together causing double-counting.

Tests should use the exact Micrometer and registry versions deployed by the application. Some formatting details for names, metadata, or histograms depend on the backend and version.

## 9. Common Mistakes When Changing Meters

- **Calling a builder again to edit a description:** builders issue a registration request; they are not APIs for updating an existing meter.
- **Adding common tags after meters have been created:** older meters may lack the new tags, producing an inconsistent schema.
- **Adding filters too late:** filters do not retroactively re-run on already registered meters.
- **Changing tag values per request:** continuously creates new time series and drives up cardinality.
- **Using the same metric name for two different units:** causes queries to aggregate semantically incompatible data.
- **Changing meter type while keeping name and tags:** blurs the metric contract and can trigger registration conflicts.
- **Clearing the entire registry to fix one meter:** wipes out other meters registered by the application, framework, and binders.
- **Dual-writing without updating queries:** can cause measurements to be counted twice.
- **Assuming removing a meter deletes backend history:** the registry and backend have separate data lifecycles.

## 10. Pre-Deployment Change Checklist

- [ ] Identified whether the change affects tags, description, base unit, meter type, or distribution configuration.
- [ ] Verified the current meter and tag schema received by the backend.
- [ ] Confirmed new tags have finite value sets and contain no identifying data.
- [ ] Confirmed units and measurement semantics remain consistent across versions.
- [ ] Configured common tags and MeterFilter rules before meters are registered.
- [ ] Reviewed dashboards, queries, and alerts.
- [ ] Planned handling of historical data and the transition window.
- [ ] Established end criteria for dual-write and prevented double-counting.
- [ ] Added unit tests and integration tests verifying the new meter.
- [ ] Removed old meters only after assessing impact and reference lifecycles.

Once a meter is registered, treat its identity and metadata as a contract with the monitoring system. To change that contract, create meters under the new schema, verify the export path, and migrate dependent queries to the new schema under a controlled plan.
