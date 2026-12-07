# Updating, Replacing, and Cleaning Up Stale Rows in MultiGauge with an Explicit Policy

Some metrics need to reflect a set of objects that changes over time. For example, a system may want to publish order counts by status, message counts per queue, or connection counts per pool. The list of statuses, queues, or pools may change when configuration is updated or when an object no longer exists.

Micrometer provides MultiGauge to register multiple Gauges with the same name but different tags. Each input data row creates a separate Gauge. When the set of rows changes, the application must explicitly decide which old rows are kept, updated, or removed. This policy directly affects the correctness of dashboards and alerts.

## 1. What problem does MultiGauge solve?

A regular Gauge is suitable when the application has a single specific state value to read. MultiGauge is suitable when the number of dimensions or rows to track is only known at runtime and can change.

For example, a database query returns order counts by status:

| status | orders |
| --- | ---: |
| pending | 18 |
| paid | 240 |
| shipped | 72 |

The application can publish the same orders.by.status metric with different status tags:

- orders.by.status{status=pending} = 18
- orders.by.status{status=paid} = 240
- orders.by.status{status=shipped} = 72

When there are no longer any orders in pending status, the source query might not return a pending row. At that point, the application must decide whether the old pending series should disappear or remain with its last value.

MultiGauge manages this set of Gauges with a single registration taking a list of Rows. Each Row provides tags and either a value or an object with a value-reading function.

## 2. Separating meter identity from each Row

MultiGauge has a base meter identity consisting of name, common tags, description, and configuration attributes. Each Row adds its own tags to form the identity of a child Gauge.

Example:

~~~java
MultiGauge orderCounts = MultiGauge.builder("orders.by.status")
        .description("Number of orders grouped by status")
        .tag("application", "orders-api")
        .register(registry);
~~~

In the example, the name orders.by.status and the tag application=orders-api are the shared parts. Rows can add status=pending, status=paid, or status=shipped.

The identity of each child Gauge is built from the meter name, common tags, and the Row's tags. Therefore:

- Rows must use the same consistent tag schema.
- Tag combinations must distinguish each tracked row.
- Do not create two Rows with the same identity carrying two different values.
- The name and common tags should remain stable over the meter's lifecycle.

If two rows both have status=paid, their identities collide. If you need to distinguish by region, add a region tag with a finite value domain; do not create a new metric per record.

A MeterFilter can rename a meter or remove/modify tags before the registry registers the Gauge. Two originally different Rows can become the same meter ID after filtering. Check the final tag set after filters and avoid filter configurations that strip away distinguishing dimensions between rows.

Keep a reference to the MultiGauge object itself in a field of a sufficiently long-lived bean or component. MultiGauge manages its child Gauges; if the MultiGauge object is garbage-collected, registered rows are not guaranteed to keep publishing, even if each Row's source object still exists.

## 3. Registering the initial set of Rows

The following example builds rows from aggregated data:

~~~java
import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.MultiGauge;
import io.micrometer.core.instrument.Tags;
import org.springframework.stereotype.Component;

@Component
public class OrderStatusMetrics {

    private final MultiGauge orderCounts;

    public OrderStatusMetrics(MeterRegistry registry) {
        this.orderCounts = MultiGauge.builder("orders.by.status")
                .description("Number of orders grouped by status")
                .register(registry);
    }

    public void publish(List<OrderStatusCount> counts) {
        List<MultiGauge.Row<?>> rows = counts.stream()
                .map(item -> MultiGauge.Row.of(
                        Tags.of("status", item.status()),
                        item.count()))
                .toList();

        orderCounts.register(rows, true);
    }
}
~~~

The example uses an OrderStatusCount record with two fields status and count. The publish method converts each aggregated result into a Row, then registers the entire set of rows.

The second boolean argument in register controls replacing existing Rows that have the same tag identity. When set to true, MultiGauge updates the existing Gauge to track the value or reading function from the new Row. When set to false, an already registered Gauge with the same tags is kept unchanged and does not receive the new value.

One important point to remember: in both modes, Rows registered previously that are absent from the new list are removed from MultiGauge. Each register call is a reconciliation of the current Row set, not a delta append operation. Therefore, the overwrite option does not decide whether absent rows are cleaned up; it only decides how rows with duplicate identities are handled.

## 4. Understanding overwrite=true

With overwrite=true, Rows with the same identity as an already registered row are updated with the new value or reading function. Rows registered previously that are no longer in the new list are also cleaned up from MultiGauge. This is the right choice when each refresh produces a full snapshot and values need to reflect the latest snapshot.

Example:

First registration:

~~~java
List<MultiGauge.Row<?>> firstRows = List.of(
        MultiGauge.Row.of(Tags.of("status", "pending"), 18),
        MultiGauge.Row.of(Tags.of("status", "paid"), 240),
        MultiGauge.Row.of(Tags.of("status", "shipped"), 72)
);
orderCounts.register(firstRows, true);
~~~

Next run, no pending orders remain:

~~~java
List<MultiGauge.Row<?>> currentRows = List.of(
        MultiGauge.Row.of(Tags.of("status", "paid"), 252),
        MultiGauge.Row.of(Tags.of("status", "shipped"), 80)
);
orderCounts.register(currentRows, true);
~~~

After the second registration, the old pending row is cleaned up from MultiGauge. The paid and shipped rows continue to be published with values from the new snapshot.

The case of a new empty set also has a clear meaning:

~~~java
orderCounts.register(List.of(), true);
~~~

If an empty list is a complete and valid snapshot, all previously registered rows are removed. Cleanup of absent rows also happens with overwrite=false; therefore, never call register with an empty list simply because the source query failed.

## 5. Understanding overwrite=false

With overwrite=false, MultiGauge keeps the already registered Gauge if a new Row has the same tag identity. The new value or reading function of that Row does not replace the existing definition. However, old Rows that do not appear in the new list are still cleaned up. Thus, overwrite=false does not turn register into a partial update operation.

For example, a process receives a new Row for the paid status:

~~~java
List<MultiGauge.Row<?>> changedRows = List.of(
        MultiGauge.Row.of(Tags.of("status", "paid"), 252)
);
orderCounts.register(changedRows, false);
~~~

If status=paid was registered previously, the new value 252 does not replace the old value when overwrite=false. Other rows absent from changedRows are still removed from MultiGauge. Therefore, do not pass a delta directly into register if you intend to maintain the full current set.

This mode is useful when you want to register a row once and do not want an existing row's definition with the same tags to be replaced by a later registration. For typical snapshot data, overwrite=true is usually more appropriate because it updates current values.

If the source emits delta-style events, maintain the full state in a separate structure: apply each change to that structure, then pass the entire current set to register. When values of existing rows need updating, use overwrite=true. If a complete snapshot cannot yet be built, do not call register until sufficient data is available.

## 6. Deciding the policy from data semantics

| Input type | Meaning when a row is absent | Appropriate policy |
| --- | --- | --- |
| Aggregated query returning all current statuses | An absent row means that status currently has no data; existing row values need updating | overwrite=true |
| Full snapshot of queue or pool list | An absent row means the queue or pool was removed | Send the full snapshot; typically use overwrite=true to replace remaining row values |
| Events notifying only newly changed rows | Data does not yet represent the full current set | Merge deltas into full state, then register the full state |
| Pagination not yet finished loading all data | An absent row might simply be on an unread page | Wait until all pages are loaded before calling register |
| Source query failed or timed out | Current set is unknown | Do not call register; keep published snapshot and record the error |
| Valid snapshot with no rows | No objects remain in the set to publish | Call register with an empty list; old rows are cleaned up |
| Wanting to keep previously registered definition for matching tags | A new Row with the same ID must not replace the current value | Use overwrite=false while still providing the full set of Rows to keep |

A safe operational rule: every call to register must receive the complete list of Rows that should continue to be published. Call it only when the application is certain the input list is complete and reading the source succeeded.

## 7. Do not turn query errors into an empty snapshot

A common mistake is catching an exception when reading data and substituting an empty list:

~~~java
List<OrderStatusCount> counts;
try {
    counts = repository.countByStatus();
} catch (RuntimeException error) {
    counts = List.of();
}

publish(counts);
~~~

If publish uses overwrite=true, a database error will cause all current rows to be deleted from MultiGauge. Dashboards may appear as if there are zero orders, when in reality the application simply failed to read the data.

Distinguish three states:

1. **Snapshot succeeded with data:** publish the new rows with overwrite=true.
2. **Snapshot succeeded and is empty:** publish an empty list with overwrite=true if empty is a valid state.
3. **Failed to obtain snapshot:** keep the previously published data or mark the collection failure with a separate metric; do not pretend the current set is empty.

Example:

~~~java
public void refresh() {
    List<OrderStatusCount> counts;
    try {
        counts = repository.countByStatus();
    } catch (RuntimeException error) {
        refreshFailures.increment();
        return;
    }

    List<MultiGauge.Row<?>> rows = counts.stream()
            .map(item -> MultiGauge.Row.of(
                    Tags.of("status", item.status()),
                    item.count()))
            .toList();

    orderCounts.register(rows, true);
}
~~~

In the example, when the query fails, the already published rows are kept untouched and the refreshFailures counter records the error. There should also be a mechanism to observe data freshness, such as the timestamp of the last successful refresh, so dashboards do not mistake stale values for current ones.

## 8. Replacing a Row when its value changes

A Row is identified by the meter ID built from the name and tag set. When the same identity is registered again, MultiGauge can replace the existing Gauge definition with the new Row if overwrite=true. With overwrite=false, the registered definition is retained. Therefore, choose the flag according to the update intent and do not embed numeric values into tag values.

For example, the pending value changes from 18 to 25:

~~~java
MultiGauge.Row<?> pendingRow = MultiGauge.Row.of(
        Tags.of("status", "pending"),
        25
);
orderCounts.register(List.of(pendingRow), true);
~~~

For the row with the same tag status=pending, the new registration replaces the tracked value when using overwrite=true. If overwrite=false is used, the already registered Gauge keeps its previous value or reading function. Other rows not mentioned in the new list are cleaned up in both modes. Therefore, the list passed in must be the entire set of rows that should continue to be published.

When a dimension value changes, for example the old status waiting is replaced by queued, the tag identity also changes. The old waiting row does not automatically turn into queued; it is a different meter ID. Use overwrite=true with a complete snapshot to remove the waiting row if it no longer exists.

## 9. Using Row with an object and a reading function

Besides Rows holding a Number value, MultiGauge also supports Rows bound to an object and a function converting the object to a double. This is useful when a Gauge needs to read a current property from a state holder:

~~~java
QueueState state = queueStates.get(queueName);

MultiGauge.Row<?> row = MultiGauge.Row.of(
        Tags.of("queue", queueName),
        state,
        QueueState::depth
);
~~~

When using an object as the reading source, keep a strong reference to the state holder for as long as the Gauge needs to operate. Micrometer Gauges typically use a weak reference so application objects are not kept alive forever solely because a meter is registered in the registry.

If a Row uses a Number value captured from a snapshot, that value represents the refresh run. If a Row uses an object and a reading function, the Gauge observes the object's state at scrape time. The two approaches have different semantics; choose based on the data source and update requirements.

## 10. Cleaning up rows when a dimension no longer exists

Treat MultiGauge's Row set as a collection with a lifecycle:

- A dimension appears for the first time: create a new Gauge.
- Dimension still exists: update the value from the new Row if overwrite=true; with overwrite=false, the already registered Gauge definition is kept.
- Dimension disappears from the register list: delete the old Gauge, regardless of whether overwrite is true or false.
- Dimension is renamed: the new identity appears and the old identity must be cleaned up.
- Entire valid set is empty: delete all old rows via an empty snapshot and overwrite=true.

There is no need to create separate metrics like orders.pending, orders.paid, and orders.shipped if those statuses are merely values of the same dimension. Using a single meter name and a status tag makes queries, dashboards, and alerts more uniform.

## 11. Cardinality and tag policy

MultiGauge makes it convenient to represent a dynamic set of rows, but that does not mean the row count can grow without bound. Each tag combination is a separate Gauge and can create a separate time series in the backend.

Dimensions that are usually controllable:

- status: pending, paid, shipped, cancelled.
- queue: queue names declared in configuration.
- pool: connection pool names of known services.
- region: finite deployment region codes.
- result_type: success, failure, timeout.

Risky dimensions:

- user_id, customer_id, order_id, or request_id.
- Filenames, dynamic URLs, SQL text, or exception messages.
- Unbounded tenant names if the system allows continuous tenant creation.
- Values taken directly from user input.

If a row corresponds to an individual user or individual order, metrics are usually not the right place to store per-object entries. Use logs, traces, or business query systems for detailed data. MultiGauge should represent operationally meaningful groups with bounded value sets.

## 12. Periodic synchronization and avoiding overlapping refreshes

An application may refresh MultiGauge on a schedule, such as reading counts by status from the database every 30 seconds. If two refreshes run concurrently, an older snapshot can overwrite a newer snapshot or remove rows that were just added.

Example scenario:

1. Refresh A starts first and runs a slow query.
2. Refresh B starts later, gets a newer snapshot, and registers first.
3. Refresh A finishes afterward and registers the older snapshot with overwrite=true.
4. New data is replaced by stale data.

To avoid this issue:

- Allow only one refresh to run at a time using a non-overlapping scheduler or an appropriate lock.
- Optionally attach a sequence/version to snapshots and discard older results if a newer refresh has already been applied.
- Call register only after the entire snapshot has been read and normalized.
- Do not hold a lock while performing I/O queries; synchronize only the snapshot application part if needed.
- Set timeouts on the data source and monitor refresh errors.
- Keep MultiGauge in a field with an appropriate lifecycle; do not create a local variable and let it lose its reference after registration.

If multiple threads are used to construct rows, finish building the list before calling register. Do not mutate the rows collection while MultiGauge is registering.

## 13. Testing row updates and cleanup

You can use SimpleMeterRegistry to verify the overwrite policy:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import io.micrometer.core.instrument.MultiGauge;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MultiGaugeTest {

    @Test
    void overwriteControlsReplacementAndMissingRowsAreAlwaysRemoved() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        MultiGauge gauge = MultiGauge.builder("orders.by.status")
                .register(registry);

        gauge.register(List.of(
                MultiGauge.Row.of(Tags.of("status", "pending"), 18),
                MultiGauge.Row.of(Tags.of("status", "paid"), 240)
        ), true);

        assertThat(registry.find("orders.by.status")
                .tag("status", "pending").gauge()).isNotNull();

        gauge.register(List.of(
                MultiGauge.Row.of(Tags.of("status", "paid"), 252)
        ), false);

        assertThat(registry.find("orders.by.status")
                .tag("status", "pending").gauge()).isNull();
        assertThat(registry.find("orders.by.status")
                .tag("status", "paid").gauge().value()).isEqualTo(240.0);

        gauge.register(List.of(
                MultiGauge.Row.of(Tags.of("status", "paid"), 252)
        ), true);

        assertThat(registry.find("orders.by.status")
                .tag("status", "paid").gauge().value()).isEqualTo(252.0);
    }
}
~~~

Additional tests should cover these cases:

1. overwrite=false preserves the value of a previously registered row with the same tags.
2. overwrite=true replaces the value of a row with the same tags using the new Row.
3. Absent rows are cleaned up under both overwrite modes.
4. A valid empty snapshot cleans up all registered rows.
5. A query failure does not call register with an empty list.
6. No tag combination appears twice in the same snapshot.
7. Deltas are merged into the full state before calling register.
8. Two refreshes cannot be applied out of chronological order.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using overwrite=false thinking absent rows will be kept | Rows not in the new list are still cleaned up; rows with matching tags keep old values. | Send the entire set of Rows to keep; use overwrite=true when current values need replacing. |
| Passing deltas directly to register | Rows not in the delta are cleaned up from MultiGauge. | Merge deltas into the full state and register the entire state. |
| Using overwrite=true on incomplete paginated data | Rows on unloaded pages are cleaned up. | Wait until all pages are loaded before calling register. |
| Turning a query error into an empty list | All current series may be deleted. | Keep old data and record the refresh failure. |
| Using per-record IDs as tags | Cardinality grows very fast. | Group by bounded dimensions with operational meaning. |
| Creating a new MultiGauge on every refresh | Difficult lifecycle management and unintended leftover meters. | Create one long-lived MultiGauge and re-register Rows. |
| Two Rows with the same tags | Two rows compete for the same meter identity. | Ensure each tag combination appears only once. |
| Overlapping refreshes | An old snapshot can overwrite or delete a newer snapshot. | Serialize refreshes or enforce snapshot versioning. |
| Confusing Row count with cumulative event count | Wrong meter type and misinterpretation. | Use MultiGauge for grouped state; use Counter for events. |

## 15. MultiGauge policy design checklist

- [ ] Defined which dimension each Row represents.
- [ ] Meter name and common tags are stable.
- [ ] Each Row's tag combination is unique.
- [ ] Tag value domain is finite and contains no per-record identifiers.
- [ ] Every register call provides the full set of Rows that should continue to be published.
- [ ] overwrite=true is used when values of matching-tag rows need replacing with new data.
- [ ] overwrite=false is used only when keeping the already registered definition of matching-tag rows.
- [ ] Deltas are merged into the full state before calling register.
- [ ] Understood that absent rows are cleaned up regardless of whether overwrite is true or false.
- [ ] Empty snapshots are distinguished from query errors.
- [ ] Refreshes are applied in order and never overwrite newer data with stale snapshots.
- [ ] Tested updating, keeping old rows, and cleaning up stale rows.
- [ ] Verified actual series on the registry and backend.

MultiGauge is useful when an application needs to publish a set of Gauges with changing dimensions. Each register call reconciles the Row set and cleans up absent rows; overwrite only decides whether to replace the definition of matching-tag rows or keep the already registered ones. Therefore, delta data must be merged into a complete set before registration. Distinguishing empty snapshots from collection errors and controlling refresh ordering avoids accidental deletions or retaining stale metrics.

## References

- [Micrometer MultiGauge API 1.17.0](https://javadoc.io/static/io.micrometer/micrometer-core/1.17.0/io/micrometer/core/instrument/MultiGauge.html)
- [Micrometer Gauges reference](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
