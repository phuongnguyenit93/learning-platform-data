# MultiGauge for Gauge Sets with Changing Members

In many systems, a quantity being tracked is divided into groups that can appear or disappear over time. For example, order counts by status, message counts by type, task counts by queue, or connection counts by pool. This set of groups is not always fixed when the application starts.

If you register a separate Gauge for each group manually in code, the application must manage adding, updating, and removing meters whenever groups change. Micrometer's **MultiGauge** solves this problem by managing a set of Gauges with the same name and common tags; each row creates a Gauge with its own tags. When the source data changes, the application registers a new snapshot to update the set of rows.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, MultiGauge is a useful advanced meter when you need to track a small, bounded, and moderately changing set of criteria. This article covers how to design rows, update snapshots, handle rows that no longer exist, manage the MultiGauge lifecycle, and control cardinality.

## 1. When should you use MultiGauge?

Suppose an order processing service has the statuses NEW, PAID, SHIPPED, and CANCELLED. The set of statuses may change based on business workflows or configuration. Operators want to know how many orders are currently in each status.

Each status can be represented as its own Gauge:

~~~text
orders.by.status{status="NEW"} 12
orders.by.status{status="PAID"} 35
orders.by.status{status="SHIPPED"} 21
~~~

When there are no longer any orders in the NEW status, the corresponding row should be removed from the current metrics set. When a new system-allowed status appears, a new row can be registered.

MultiGauge is suitable when:

- The set of groups is small or bounded by a business catalog.
- Groups can appear or disappear depending on query results.
- Each group needs a Gauge with the same metric name distinguished by tags.
- The application can periodically take a data snapshot and re-register the set of rows.

Typical examples are SQL queries with GROUP BY status, GROUP BY queue_name with a controlled queue catalog, or task counts across a finite set of states.

MultiGauge is not a solution for exporting every record or every user as a Gauge. If each row corresponds to a userId, orderId, requestId, or a nearly unique value, cardinality will grow rapidly. Detailed per-entity data should be handled via logs, traces, or appropriate business data queries.

## 2. MultiGauge manages multiple Gauges under one name

MultiGauge is a managing object (virtual meter), not a single time series. It creates and removes actual Gauges in the MeterRegistry.

Each Gauge managed by MultiGauge has:

- A common name specified by the builder.
- Common tags configured on the builder or registry.
- Row-specific tags to distinguish each group.
- A value read from a Number or from an object and a value-reading function.

For example, creating a MultiGauge by order status:

~~~java
import io.micrometer.core.instrument.MultiGauge;
import io.micrometer.core.instrument.MeterRegistry;

public class OrderStatusMetrics {
    private final MultiGauge ordersByStatus;

    public OrderStatusMetrics(MeterRegistry registry) {
        this.ordersByStatus = MultiGauge.builder("orders.by.status")
                .description("Number of orders grouped by status")
                .baseUnit("orders")
                .register(registry);
    }
}
~~~

Here ordersByStatus manages Gauges named orders.by.status. Rows will add the status tag such as NEW, PAID, or SHIPPED. If the registry already has common tags like service, environment, and region, those tags are also applied according to the registry configuration.

Keep a reference to the MultiGauge object in a field with a sufficiently long lifecycle, such as a field of a Spring singleton. Do not create a MultiGauge in a local variable and drop the reference after registering rows. Rows are not guaranteed to continue being reported if the MultiGauge itself has been garbage-collected, even if the source objects of the rows are still alive.

## 3. Creating rows with tags and snapshot values

The simplest approach is using MultiGauge.Row.of(Tags, Number). The Number value is used as the Gauge value for the current snapshot.

Example:

~~~java
import io.micrometer.core.instrument.MultiGauge;
import io.micrometer.core.instrument.Tags;

List<MultiGauge.Row<?>> rows = Arrays.asList(
        MultiGauge.Row.of(Tags.of("status", "NEW"), 12),
        MultiGauge.Row.of(Tags.of("status", "PAID"), 35),
        MultiGauge.Row.of(Tags.of("status", "SHIPPED"), 21)
);

ordersByStatus.register(rows, true);
~~~

Each row creates a Gauge named orders.by.status with the row-specific status tag. The values 12, 35, and 21 are the snapshot at registration time. On the next data source query, the application builds a new list of rows and registers it again to update the counts.

Use Tags.of(...) to construct a row's tag set. These tags should uniquely identify a row within the MultiGauge. For instance, for the orders-by-status metric, the status tag is sufficient if each status produces only one result.

If you need an additional classification dimension such as sales channel, a row can use two tags status and channel. However, evaluate the number of combinations before adding tags.

## 4. Updating snapshots and handling rows that no longer exist

MultiGauge is designed to re-register the set of rows whenever the application obtains a new snapshot. Calling register(rows, true):

- Adds new rows to the registry.
- Updates existing rows with the same tags to use the new value.
- Removes old rows that no longer appear in the new list from the registry.
- If multiple rows in the same snapshot share the same meter ID, the last row in iteration order wins.

The overwrite parameter determines how rows with the same tags are handled:

| Call | Row with existing tags | New row | Row no longer in snapshot |
|---|---|---|---|
| register(rows, true) | Updated according to the new row | Added | Removed |
| register(rows, false) | Keeps previously registered definition/value | Added | Removed |

When each registration represents a fresh snapshot from a database or API, overwrite=true is typically preferred. If false is used, an existing row will not receive the new value even if the source data changed.

For example, the first snapshot has NEW=12, PAID=35; the next snapshot has NEW=8, SHIPPED=21. With overwrite=true, the NEW value is updated to 8, the PAID row is removed, and the SHIPPED row is added.

If the new list is empty, rows already managed by MultiGauge will be removed. Therefore, register an empty list only when it is genuinely a valid snapshot meaning no groups remain. If a database query fails or the data source is temporarily unreachable, do not treat that failure as an empty list and wipe out all existing rows. Handle the error separately and keep the most recent valid snapshot until fresh data arrives.

## 5. Spring Boot example fetching counts by status

An application can query order counts by status from a repository. The repository returns a projection containing the status name and count:

~~~sql
SELECT status, COUNT(*) AS order_count
FROM orders
GROUP BY status
~~~

The component holds the MultiGauge in a field and updates rows after each snapshot fetch:

~~~java
import java.util.List;
import java.util.stream.Collectors;

import io.micrometer.core.instrument.MultiGauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OrderStatusMetrics {
    private final MultiGauge ordersByStatus;
    private final OrderRepository orderRepository;

    public OrderStatusMetrics(
            MeterRegistry registry,
            OrderRepository orderRepository) {
        this.ordersByStatus = MultiGauge.builder("orders.by.status")
                .description("Number of orders grouped by status")
                .baseUnit("orders")
                .register(registry);
        this.orderRepository = orderRepository;
    }

    @Scheduled(fixedDelayString = "${metrics.orders.refresh-delay:30000}")
    public void refresh() {
        List<MultiGauge.Row<?>> rows = orderRepository.countByStatus()
                .stream()
                .map(result -> MultiGauge.Row.of(
                        Tags.of("status", result.getStatus()),
                        result.getCount()
                ))
                .collect(Collectors.toList());

        ordersByStatus.register(rows, true);
    }
}
~~~

In the example, countByStatus() returns a list of projections or DTOs with getStatus() and getCount(). Scheduling must be enabled in the application if using @Scheduled. The 30-second refresh interval is illustrative; choose an interval suited to how fast data changes and query cost.

On each refresh, the application performs these steps:

1. Fetch a snapshot of counts by status.
2. Convert each result into a MultiGauge.Row.
3. Register all rows with overwrite=true.
4. MultiGauge updates existing rows, adds new rows, and removes rows that disappeared from the snapshot.

Do not create a new MultiGauge on every refresh. If a new one is created, the old object may still retain previously registered rows and lifecycle management becomes hard to control. Create one MultiGauge for a logical set of metrics and reuse it.

## 6. Rows can read snapshots or changing objects

MultiGauge supports different row types.

**Row from Number** suits snapshot query results:

~~~java
MultiGauge.Row.of(Tags.of("status", "PAID"), 35)
~~~

The value 35 represents the result at registration time. When the count changes, the application fetches a new snapshot and calls register(..., true) to update the row.

**Row from an object and value-reading function** suits cases where the Gauge should read state from an object:

~~~java
AtomicInteger activeWorkers = new AtomicInteger(4);

MultiGauge.Row.of(
        Tags.of("pool", "email"),
        activeWorkers,
        AtomicInteger::get
)
~~~

The value function is invoked when the registry reads the Gauge. The object must have a clearly managed lifecycle and the value must be safe to read when multiple threads operate concurrently. MultiGauge retains the registered rows; the MultiGauge itself must also be kept alive for as long as reporting is needed.

**Row from Supplier** can be used when the value source is a function supplying a Number:

~~~java
MultiGauge.Row.of(
        Tags.of("pool", "email"),
        () -> activeWorkers.get()
)
~~~

Choose the row type based on the data's semantics. If the source is a freshly queried GROUP BY result, a Number snapshot is usually straightforward and stable. If you want to read continuously changing state from an object, use a row with an object and value function or a supplier.

Do not execute database queries inside each Gauge's value function. A single scrape may read many rows; if each row runs its own query, the monitoring system can generate unintended database load. Fetch the snapshot once, then register rows from that result.

## 7. Choosing row-specific tags and controlling cardinality

Row tags define time series identity. A MultiGauge with the status tag can produce one series per status. If region, channel, and payment_method are added, the number of combinations can grow as the product of each tag's value count.

For example, 6 statuses, 4 regions, and 3 sales channels can create up to 6 × 4 × 3 = 72 rows for the same metric. If userId or orderId is added, the number of rows can grow with the number of users or orders and exceed operational limits.

Suitable tags typically have a controlled set of values:

- status: new, paid, shipped, cancelled.
- queue: queue names declared in configuration.
- pool: connection pool or worker pool names.
- region: deployment regions in a managed catalog.
- outcome: success, failure.

Do not use nearly unique values such as userId, orderId, requestId, email, or URLs containing IDs as tags. MultiGauge supports a changing set of rows, but that does not mean turning every business entity into a separate series.

Explicitly constrain the source generating rows, normalize letter casing, and exclude values outside the allowed catalog. If a system allows arbitrary custom statuses, group them into meaningful categories or use logs/traces for detailed investigation.

## 8. Avoiding duplicate row tags and collisions after MeterFilter

Within a single registration, each row should have a distinct combination of tags. If two results both have status="PAID", they map to the same meter ID. With overwrite=true, the last row in iteration order takes precedence; with overwrite=false, the first row takes precedence.

It is best to ensure the source query returns exactly one row per tag combination. For example, a GROUP BY status query naturally produces one row per status. If data comes from multiple sources, aggregate or normalize before building rows.

Also pay attention to MeterFilter. Filters can rename meters, remove tags, or normalize tags. If, after applying filters, two initially distinct rows collapse into the same meter ID, they will compete to register the same Gauge. Check filter configuration and ensure post-transformation tag combinations remain unique.

## 9. Testing MultiGauge

You can use SimpleMeterRegistry to test adding rows, updating values, and removing rows no longer in the snapshot:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Arrays;

import io.micrometer.core.instrument.MultiGauge;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderStatusMetricsTest {

    @Test
    void updatesRowsAndRemovesRowsMissingFromSnapshot() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        MultiGauge ordersByStatus = MultiGauge.builder("orders.by.status")
                .register(registry);

        ordersByStatus.register(Arrays.asList(
                MultiGauge.Row.of(Tags.of("status", "NEW"), 12),
                MultiGauge.Row.of(Tags.of("status", "PAID"), 35)
        ), true);

        assertThat(registry.get("orders.by.status")
                .tag("status", "NEW").gauge().value()).isEqualTo(12.0);

        ordersByStatus.register(Arrays.asList(
                MultiGauge.Row.of(Tags.of("status", "NEW"), 8),
                MultiGauge.Row.of(Tags.of("status", "SHIPPED"), 21)
        ), true);

        assertThat(registry.get("orders.by.status")
                .tag("status", "NEW").gauge().value()).isEqualTo(8.0);
        assertThat(registry.get("orders.by.status")
                .tag("status", "SHIPPED").gauge().value()).isEqualTo(21.0);
        assertThat(registry.find("orders.by.status")
                .tag("status", "PAID").gauge()).isNull();

        registry.close();
    }
}
~~~

This test verifies:

- The NEW row is updated from 12 to 8.
- The SHIPPED row is added with value 21.
- The PAID row is removed because it is no longer in the new snapshot.

Additional test cases can include:

- Registering a valid empty list and verifying old rows are removed.
- Registering the same tag with overwrite=false and verifying the old value is not replaced.
- Registering the same tag with overwrite=true and verifying the new value is used.
- Verifying there are no duplicate tag rows within a snapshot.
- Checking that the row count stays within the expected cardinality limit.

To test actual update behavior from the database, integration tests for the repository and refresh schedule are needed. SimpleMeterRegistry only verifies in-memory row management by MultiGauge; it does not prove that a Prometheus or OTLP backend has received and stored the metrics.

## 10. Operating the refresh cycle safely

MultiGauge is typically updated from a scheduled snapshot or after a data-changing event. The refresh interval needs to balance data freshness against data source load.

Some principles:

- Do not query the database on every Prometheus scrape; update MultiGauge on an appropriate schedule.
- Use a single aggregated query for the entire row set rather than querying per tag separately.
- Call register only after a complete snapshot has been obtained.
- Distinguish a valid empty snapshot from a query error or connection failure.
- Keep a stable MultiGauge in a long-lived component.
- Avoid two concurrent refreshes if the data source and update policy do not support it.
- Track successful refresh timestamps and refresh errors with separate metrics or logs.

If a query fails, do not register an empty list just to avoid keeping stale numbers. An empty list means the current row set actually has no elements and will remove registered rows. When the data source is unavailable, record a refresh failure, keep the previous snapshot, or apply a well-defined stale-data policy.

## 11. MultiGauge in the metrics pipeline

MultiGauge operates on the application instrumentation side. It creates individual Gauges in the MeterRegistry; the registry then exports them using the configured format or protocol.

For example, with Prometheus, rows may appear as series with the same name and different tags:

~~~text
# TYPE orders_by_status gauge
orders_by_status{status="NEW"} 8
orders_by_status{status="SHIPPED"} 21
~~~

Prometheus scrapes the application endpoint and stores samples over time. Grafana queries Prometheus to display order counts by status. MultiGauge does not query dashboards and is not a store for metric history.

You can query the total number of orders across exported statuses:

~~~promql
sum(orders_by_status)
~~~

Or view a specific status:

~~~promql
orders_by_status{status="PAID"}
~~~

If a row is removed from the registry because it is no longer in the snapshot, that series will stop being exported on subsequent scrapes. The backend may still retain the series' history according to its own retention policy. A row no longer being current does not mean historical data is immediately deleted from the backend.

## 12. MultiGauge design checklist

Before deploying MultiGauge to production, confirm:

- The row set is bounded and each row represents an operationally meaningful group.
- Each row has a unique tag combination after applying MeterFilter.
- MultiGauge is held in a field of a component with an appropriate lifecycle.
- The snapshot is fetched once and converted into a complete list of rows.
- overwrite=true is used when values of existing rows need to be updated.
- Rows no longer in the snapshot are removed in accordance with the data semantics.
- A valid empty snapshot is distinguished from a data source error.
- Unique IDs or sensitive data are not used as tags.
- Tests cover adding, updating, and removing rows.
- Metrics have been verified as exported to the actual registry/backend.

MultiGauge helps manage a set of Gauges with changing members while keeping metric names and tag conventions consistent. When each row has a clear identity, snapshots are updated at the right time, the MultiGauge object has a stable lifecycle, and cardinality is bounded, grouped metrics accurately reflect the current state without leaving stale rows behind or creating excessive time series.
