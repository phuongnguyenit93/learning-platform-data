# Deduplicating Stream-Wide or Adjacent Elements

In an event stream, the same information can appear multiple times. An order notification system might receive the same `eventId` again due to retry mechanisms; a sensor might emit the same state repeatedly in succession; a data-merging source might re-emit a previously seen record. Deduplication helps a pipeline reduce redundant processing, but you must clearly define what "duplicate" means and how long the comparison scope lasts.

In Project Reactor, the two operators commonly used for this purpose are `distinct()` and `distinctUntilChanged()`. `distinct()` drops a key that has already appeared anywhere earlier in the subscription. `distinctUntilChanged()` only drops an element whose key matches the immediately preceding element. The two operators produce different results when a value reappears after a different value.

This topic belongs to the **Data Transformations** chapter of REACTIVE_PROGRAMMING. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; it also practices `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When transforming data, choose an appropriate identifying key, understand the state cost retained by the operator, and test both the data and emission order.

## Stream-Wide Duplicates vs. Adjacent Duplicates

Consider the following input stream:

```text
Input:  A ── B ── A ── C ── C ── B ── A ──|
```

If duplicates are removed across the entire stream, the first occurrence of each value is kept:

```text
distinct():
        A ── B ───────── C ───────────────|
```

If only elements matching the immediately preceding element are removed, a value reappearing after another value is still emitted:

```text
distinctUntilChanged():
        A ── B ── A ── C ───── B ── A ────|
```

In this example, the two consecutive `C`s are collapsed into one. The second `A` is still kept because the element immediately before it is `B`; the `B` near the end is also kept because immediately before it is `C`.

| Criterion | `distinct()` | `distinctUntilChanged()` |
|---|---|---|
| Comparison scope | All keys seen so far in the subscription | Only the key of the immediately preceding element |
| `A, B, A` | `A, B` | `A, B, A` |
| State retained | Set of all keys seen so far | One most recent key |
| Memory | Grows with the number of unique keys | Typically constant with respect to element count |
| Suited for | Deduplicating events or identifiers already processed across the entire subscription scope | Collapsing consecutive emissions with the same state or same value |

## `distinct()` Drops Keys That Have Appeared Anywhere Before

`Flux.distinct()` compares elements using the object's `equals()` and `hashCode()`. The first occurrence is emitted; subsequent elements equal to one seen earlier are dropped.

```java
import reactor.core.publisher.Flux;

Flux<String> values = Flux.just("A", "B", "A", "C", "B", "D");

values
    .distinct()
    .subscribe(System.out::println);
```

Output:

```text
A
B
C
D
```

`distinct()` does not sort the data. It keeps the first occurrence in source order and drops subsequent occurrences of the same value. If the source emits `A, B, A`, the result is `A, B`, not `A, B, A`.

### Identifying Duplicates by Key

In real applications, two different objects may represent the same business event. We often want to compare by a stable key instead of the entire object. `distinct(keySelector)` accepts a key extraction function:

```java
import reactor.core.publisher.Flux;

record OrderEvent(String eventId, String orderId, String status) {}

Flux<OrderEvent> uniqueEvents = incomingEvents()
    .distinct(OrderEvent::eventId);
```

Here, two `OrderEvent` instances are considered duplicates if they share the same `eventId`, even if `orderId` or `status` differs. This is the right choice when `eventId` is the unique identifier of the event and the source may resend the same event.

The key must reflect the right business rule. If you use `orderId` instead of `eventId`, all events for the same order will be treated as duplicates, including `ORDER_CREATED`, `PAYMENT_CONFIRMED`, and `ORDER_SHIPPED`. Distinguish event identifiers from entity identifiers.

You can normalize the key before comparing. For example, if device codes are case-insensitive:

```java
Flux<DeviceEvent> uniqueByDeviceCode = deviceEvents()
    .distinct(event -> event.deviceCode().toUpperCase(Locale.ROOT));
```

`Locale.ROOT` ensures normalization follows a stable rule independent of the host machine's locale. Only normalize when the data contract confirms those casing variants represent the same key.

## `distinctUntilChanged()` Only Compares the Immediately Preceding Element

`distinctUntilChanged()` keeps the first element, then only emits an element if it differs from the immediately preceding element according to the comparison rule:

```java
Flux<String> states = Flux.just(
    "IDLE", "IDLE", "RUNNING", "RUNNING", "IDLE", "IDLE"
);

states
    .distinctUntilChanged()
    .subscribe(System.out::println);
```

Output:

```text
IDLE
RUNNING
IDLE
```

When the state transitions from `RUNNING` back to `IDLE`, the value `IDLE` is emitted again because it differs from the immediately preceding state. This operator is well suited for UI state streams, sensor signals, or consecutive repeated updates that do not change state.

### Key-Based Comparison with `distinctUntilChanged(keySelector)`

`distinctUntilChanged(keySelector)` lets you specify which part of an object determines consecutive equality:

```java
record SensorReading(String sensorId, double temperature) {}

Flux<SensorReading> readings = sensorReadings()
    .distinctUntilChanged(SensorReading::temperature);
```

This example only emits a reading if the temperature differs from the immediately preceding reading. If a sensor sends `21.5, 21.5, 21.7, 21.5`, the result keeps `21.5, 21.7, 21.5`. It does not suppress the return to `21.5` because `21.7` appeared in between.

For events with multiple attributes, choose an appropriate key or composite value. For example, if you only care about consecutive changes in order status:

```java
Flux<OrderEvent> stateChanges = orderEvents()
    .distinctUntilChanged(OrderEvent::status);
```

Note: this code compares status across all adjacent events within a single subscription. If the stream interleaves events from multiple orders, a `PAID` status for order A may still be emitted after `CREATED` for order B. When you need to compare per order, you must group by `orderId` or maintain the latest state per key; plain `distinctUntilChanged(status)` does not maintain a separate latest value per entity.

### Customizing How Two Keys Are Considered Equal

You can pass a comparator to `distinctUntilChanged` when the comparison is not the default `equals()`:

```java
Flux<String> normalized = Flux.just("ready", "READY", "Ready", "busy", "BUSY")
    .distinctUntilChanged(String::equalsIgnoreCase);
```

The result is `ready`, `busy`. The comparator receives the previous key and the current key; returning `true` means the two keys are considered equal so the current element is dropped. If you need complex rules, consider extracting a normalized key to express intent more clearly.

## Comparing Objects: `equals()` and `hashCode()` Must Be Consistent

When calling `distinct()` without a key selector, Reactor relies on Java's equality contract. If a class does not override `equals()` and `hashCode()`, two objects with identical contents may still be treated as distinct because the default comparison is usually identity-based.

Example using a `record`:

```java
record ProductCode(String value) {}

Flux<ProductCode> codes = Flux.just(
    new ProductCode("P-01"),
    new ProductCode("P-02"),
    new ProductCode("P-01")
);

codes.distinct().subscribe(System.out::println);
```

A `record` automatically generates `equals()` and `hashCode()` based on its record components, so the two `ProductCode("P-01")` instances are considered equal. For regular classes, you must implement these two methods consistently: if `equals()` returns `true`, `hashCode()` must return the same value.

Do not use mutable objects as keys if the fields participating in `equals()`/`hashCode()` can change after an element has been added to the set. Mutating a key can break hash-set lookups. Immutable keys such as UUIDs, event IDs, or records containing only immutable data are generally safer.

## State Lifecycle and Memory Cost

`distinct()` needs to remember every key seen throughout the current subscription. For small finite streams, this cost is usually acceptable. For infinite streams, the key set can grow without bound if new keys keep arriving:

```text
Continuous source: id-1, id-2, id-3, id-4, ...
distinct state:    {id-1, id-2, id-3, id-4, ...}
```

If every event has a new ID, `distinct()` will retain nearly every ID encountered until the subscription ends. Therefore, using `distinct()` on a long-lived stream can become a source of heap retention. Before choosing the operator, define the deduplication scope: the entire session, a time window, a batch, or only adjacent elements.

In contrast, `distinctUntilChanged()` only needs to store the key of the most recent element to compare with the next element. Its auxiliary state is typically constant in size relative to the number of elements, making it better suited for infinite streams when the business requirement is only to drop consecutive identical emissions.

### Customizing the Key Store of `distinct`

Reactor lets you customize the store used to keep keys via the `distinct` overload accepting `keySelector`, `storeSupplier`, `distinctPredicate`, and `cleanup`. This is useful when you need to choose a custom storage structure or check mechanism:

```java
Flux<OrderEvent> unique = orderEvents()
    .distinct(
        OrderEvent::eventId,
        HashSet::new,
        Set::add,
        Set::clear
    );
```

In this example, `HashSet` stores the `eventId` values; `Set::add` returns `true` if the new key was added and `false` if the key already existed; `Set::clear` cleans up the store when the subscription ends. You need to import `java.util.HashSet` and `java.util.Set`. This structure still has to store every unique key within the subscription scope, so it does not by itself eliminate the risk of memory growth. The custom overload only lets you change how keys are stored and checked; bounding the deduplication scope still needs to be designed separately.

## Per-Subscription Scope and Position in the Pipeline

Deduplication operator state is created per subscription. Two independent Subscribers subscribing to the same pipeline can each have their own key set; each side deduplicates over the data observed by its own subscription.

Where you place the operator also changes the sharing scope. If you deduplicate before multicasting, Subscribers share a single deduplicated result from upstream. If you deduplicate after sharing, each Subscriber maintains its own deduplication state:

```java
Flux<Event> source = eventSource();

// Single upstream deduplication before sharing results
Flux<Event> sharedUnique = source
    .distinct(Event::eventId)
    .publish()
    .refCount(1);

// Each Subscriber maintains its own downstream deduplication state
Flux<Event> sharedThenUnique = source
    .publish()
    .refCount(1)
    .distinct(Event::eventId);
```

In the first case, a single upstream subscription performs deduplication and distributes the result. In the second case, each downstream subscription can maintain its own set of keys. If the number of Subscribers is large, this can multiply total deduplication memory by the number of receivers. Place the operator at the boundary that matches your business semantics and sharing lifecycle.

## Deduplicating Within Windows or Over Time

By default, `distinct()` has subscription-wide scope and does not automatically expire keys after a period of time. If you only want to remove repeated events within a time interval or a batch, express that scope explicitly. A simple approach for bounded chunks is splitting into batches and applying `distinct` inside each batch:

```java
Flux<Event> perBatchUnique = eventSource()
    .buffer(100)
    .flatMap(batch -> Flux.fromIterable(batch)
        .distinct(Event::eventId));
```

This example splits the source into batches of at most 100 elements and deduplicates within each batch. The same `eventId` can reappear in the next batch. `flatMap` may alter relative order between batches if processing is asynchronous; if batch order must be preserved, consider `concatMap`.

For a time-based scope, you can combine `window(Duration)` and deduplicate inside each window:

```java
Flux<Event> uniquePerMinute = eventSource()
    .window(Duration.ofMinutes(1))
    .flatMap(window -> window.distinct(Event::eventId));
```

Each window has its own key set, so old keys are not retained forever after the window closes. You should consider how windows are opened, closed, and emitted; `flatMap` allows windows to be processed concurrently/interleaved, so if output order is a strict requirement, use an order-preserving combination approach. Also decide whether event time or processing time defines the window if data can arrive late.

## Combining with Other Operators

Deduplication is often placed near data normalization or before expensive side effects. For example, normalize event codes and then remove duplicate IDs before writing to a database:

```java
Flux<Event> persisted = eventSource()
    .map(this::normalize)
    .distinct(Event::eventId)
    .concatMap(repository::save);
```

`map` normalizes the data; `distinct` drops IDs already seen in the subscription; `concatMap` writes sequentially to preserve processing order. However, `distinct` only applies within the current subscription. If the application restarts or multiple instances process events concurrently, in-memory deduplication does not guarantee system-wide uniqueness. For durable duplicate prevention, you need an idempotency key, a unique constraint, or a shared deduplication store at the persistence layer.

If you only want to drop consecutive emissions of the same state before updating a UI:

```java
Flux<Status> visibleChanges = statusSource()
    .map(this::normalizeStatus)
    .distinctUntilChanged();
```

Placing `distinctUntilChanged` after normalization ensures equivalent representations such as `"ready"` and `"READY"` are treated as the same state if `normalizeStatus` maps them to the same form.

## Testing with `StepVerifier`

Tests should verify kept elements, dropped elements, and terminal signals. For `distinct()`, test duplicates at various positions; for `distinctUntilChanged()`, verify that a value repeated after a different value is still emitted:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DistinctOperatorsTest {
    @Test
    void distinctRemovesDuplicatesAcrossTheWholeSequence() {
        Flux<String> result = Flux.just("A", "B", "A", "C", "B")
            .distinct();

        StepVerifier.create(result)
            .expectNext("A", "B", "C")
            .verifyComplete();
    }

    @Test
    void distinctUntilChangedRemovesOnlyAdjacentDuplicates() {
        Flux<String> result = Flux.just("A", "A", "B", "A", "A")
            .distinctUntilChanged();

        StepVerifier.create(result)
            .expectNext("A", "B", "A")
            .verifyComplete();
    }
}
```

You can test a custom key with another test to confirm that two objects sharing the same `eventId` produce only one output, even when other fields differ. If using a comparator, add edge cases such as letter casing or nearly equal values to verify the business rule.

For windowed deduplication, test both sides of the boundary: the same ID repeated within one window must be dropped, while whether the same ID in the next window is emitted again must match the requirement. Use virtual time for time-based windows to keep tests fast and deterministic.

## Common Design Mistakes

**Using `distinct()` on an infinite stream without considering memory.** The set of seen keys grows with the number of unique values. If the business scope is only adjacent elements, `distinctUntilChanged()` is usually more appropriate.

**Using `distinctUntilChanged()` when stream-wide deduplication is needed.** For `A, B, A`, this operator still emits both `A`s. Choose `distinct()` or another deduplication scope if later occurrences must be removed.

**Choosing the wrong key.** Using `orderId` to deduplicate `OrderEvent` can drop valid state transitions for the same order. Choose `eventId` if the goal is to eliminate redeliveries of the same event.

**Relying on object identity.** Two objects with identical data are not necessarily equal if the class does not define `equals()`/`hashCode()`. Use immutable records or an explicit key selector.

**Using mutable keys.** Mutating a field participating in `hashCode()` after it has been stored in the key set can corrupt lookup behavior. Prefer immutable keys.

**Assuming Reactor deduplication guarantees uniqueness across multiple instances.** Operator state exists only within the subscription and process memory. Durable duplicate protection requires idempotency or constraints at the persistence layer.

**Placing deduplication on the wrong side of a sharing boundary.** Placing it before or after `publish()` affects how many times processing occurs and how many key sets are kept. Choose the placement according to the desired sharing scope.

## Self-Check

1. Given input `A, B, A, C, C, B`, how do the outputs of `distinct()` and `distinctUntilChanged()` differ?
2. Why can `distinct()` increase heap usage when applied to an infinite `Flux` with many new keys?
3. An order event stream needs to remove redeliveries of the same event while still preserving different statuses of an order. Which key should you choose?
4. When is `distinctUntilChanged(keySelector)` more suitable than `distinct(keySelector)`?
5. If deduplication is placed before `publish()` instead of after `publish()`, how is the deduplication state shared?
6. Why does deduplication within a single subscription not replace a unique constraint or idempotency in the database?
7. How do you test that an ID can reappear in the next window while appearing at most once within each window?

When you define the comparison scope, business key, and state lifecycle accurately, you can choose `distinct()` to eliminate previously seen keys across the stream or `distinctUntilChanged()` to collapse adjacent duplicates, while keeping memory cost under control and avoiding dropping valid events.
