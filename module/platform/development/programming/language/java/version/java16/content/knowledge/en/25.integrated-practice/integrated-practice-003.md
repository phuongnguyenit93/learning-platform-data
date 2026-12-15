# Building a Type-Filtering Pipeline with instanceof, mapMulti, and toList

An integration data stream often receives many types of objects: valid business events, malformed strings from external sources, null values, or data types from another system. Before processing, the application must filter for the right type; then a single event may be transformed into one or more output records.

Java 16 provides three features well-suited for building this pipeline:

- **Pattern matching for instanceof** checks the type and creates a safely cast variable right inside the matching branch.
- **Stream.mapMulti()** emits zero, one, or more elements for each input element.
- **Stream.toList()** terminates the pipeline and collects results into an unmodifiable list.

This practice builds an order event processing pipeline. The pipeline accepts mixed data, retains only objects implementing **OrderEvent**, transforms each event type into audit entries, and can emit multiple entries for a single event. The final result is collected using **toList()**.

## 1. Real-World Problem

Suppose an application receives data from multiple adapters. Adapters return **Object** because data may arrive from different plugins or integration libraries.

The input source may contain:

- Order creation events.
- Payment events.
- Order cancellation events.
- Strings that do not belong to the protocol.
- Null values.
- A new **OrderEvent** implementation added later.

The application needs to:

1. Check the data type.
2. Discard values that are not order events.
3. Identify the specific event type.
4. Transform the event into audit entries.
5. Allow a single event to produce multiple entries.
6. Collect results in source order if the stream has an encounter order.

This is a type-filtering problem combined with a one-to-many transformation.

## 2. Declaring the Data Model with Records

Java 16 made records an official feature. Records are well-suited for representing data flowing through a pipeline because the compiler automatically generates the canonical constructor, accessors, equals(), hashCode(), and toString().

We define a common interface for events and three concrete records:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

interface OrderEvent {
}

record OrderCreated(
        String orderId,
        BigDecimal total
) implements OrderEvent {
    OrderCreated {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(total, "total");
    }
}

record OrderPaid(
        String orderId,
        BigDecimal amount
) implements OrderEvent {
    OrderPaid {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amount, "amount");
    }
}

record OrderCancelled(
        String orderId,
        String reason
) implements OrderEvent {
    OrderCancelled {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(reason, "reason");
    }
}

record AuditEntry(
        String orderId,
        String action,
        String detail
) {
}
~~~

**OrderEvent** is the common supertype. The records give each event type a clear structure.

OrderEvent is a regular interface so the model can still accept new implementations when the system adds more event types.

Records have shallow immutability: component fields are final, but if a component references a mutable object, that object's state can still be modified. In this example, String and BigDecimal are immutable types and therefore fit event data well.

## 3. Creating a Mixed Data Source

To simulate data from an adapter or plugin, we create a collection with element type Object:

~~~java
import java.util.Arrays;
import java.util.List;

List<Object> rawEvents = Arrays.asList(
    new OrderCreated("OD-101", new BigDecimal("125.00")),
    "invalid event payload",
    new OrderPaid("OD-102", new BigDecimal("125.00")),
    null,
    new OrderCancelled("OD-103", "customer request"),
    new OrderCreated("OD-104", new BigDecimal("15.00"))
);
~~~

The source has six elements:

| Position | Value | Desired Handling |
| --- | --- | --- |
| 1 | OrderCreated | Keep and produce entries |
| 2 | String | Ignore |
| 3 | OrderPaid | Keep and produce entries |
| 4 | null | Ignore |
| 5 | OrderCancelled | Keep and produce entries |
| 6 | OrderCreated | Keep and produce entries |

Arrays.asList(...) preserves null elements in the source. Each call to rawEvents.stream() creates a new stream whose encounter order follows the element order in the collection.

In a real application, the source could be a Collection<Object>, results read from a message broker, or an adapter. Downstream pipeline stages do not depend on how the source was constructed.

## 4. Filtering Types with Pattern Matching for instanceof

The traditional style checks the type and casts separately:

~~~java
if (value instanceof OrderEvent) {
    OrderEvent event = (OrderEvent) value;
    process(event);
}
~~~

Pattern matching for instanceof combines these two steps:

~~~java
if (value instanceof OrderEvent event) {
    process(event);
}
~~~

If value is an OrderEvent, the JVM performs the type check and the pattern variable event is created with type OrderEvent. This variable is only in scope where the compiler can verify that the type test succeeded.

In Java 16, pattern matching for instanceof is a finalized feature and does not require enabling a preview flag. This is JEP 394.

## 5. Using mapMulti to Filter and Narrow Types

filter() only decides whether to keep or drop an element. After filter(value -> value instanceof OrderEvent), the static type of the stream is still Stream<Object>. To turn it into Stream<OrderEvent>, an extra cast step is required.

You can use mapMulti() to combine type checking, extracting the typed variable, and emitting valid elements:

~~~java
Stream<OrderEvent> orderEvents = rawEvents.stream()
    .<OrderEvent>mapMulti((value, downstream) -> {
        if (value instanceof OrderEvent event) {
            downstream.accept(event);
        }
    });
~~~

Meaning of this snippet:

- Each value is tested using pattern matching.
- If it is an OrderEvent, that object is emitted via downstream.accept(event).
- If it is the wrong type or null, nothing is emitted.
- The output type is explicitly narrowed to OrderEvent.

This is a transformation from one Object element into zero or one OrderEvent element.

### Why Specify the Output Type?

mapMulti() has the general signature:

~~~java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
)
~~~

Here T is the input element type and R is the emitted element type. With a lambda that takes a Consumer as a parameter, the compiler sometimes cannot infer R from the lambda body alone.

The syntax:

~~~java
.<OrderEvent>mapMulti(...)
~~~

explicitly specifies the output type as OrderEvent. This is the pattern used in the Stream API documentation for filtering Number into Integer.

## 6. Using mapMulti to Expand One Event into Multiple Entries

After filtering, every element is an OrderEvent. Next, we transform each event type into one or more AuditEntry values.

Business rules:

- OrderCreated always produces one ORDER_CREATED entry.
- If the total meets the threshold of 100.00, emit an additional HIGH_VALUE entry.
- OrderPaid produces one PAYMENT_RECEIVED entry.
- OrderCancelled produces one ORDER_CANCELLED entry.
- Any unhandled OrderEvent implementation emits no entries.

Code:

~~~java
BigDecimal highValueThreshold = new BigDecimal("100.00");

Stream<AuditEntry> auditStream = orderEvents
    .<AuditEntry>mapMulti((event, downstream) -> {
        if (event instanceof OrderCreated created) {
            downstream.accept(new AuditEntry(
                created.orderId(),
                "ORDER_CREATED",
                "total=" + created.total()
            ));

            if (created.total().compareTo(highValueThreshold) >= 0) {
                downstream.accept(new AuditEntry(
                    created.orderId(),
                    "HIGH_VALUE",
                    "threshold=" + highValueThreshold
                ));
            }
        } else if (event instanceof OrderPaid paid) {
            downstream.accept(new AuditEntry(
                paid.orderId(),
                "PAYMENT_RECEIVED",
                "amount=" + paid.amount()
            ));
        } else if (event instanceof OrderCancelled cancelled) {
            downstream.accept(new AuditEntry(
                cancelled.orderId(),
                "ORDER_CANCELLED",
                "reason=" + cancelled.reason()
            ));
        }
    });
~~~

Here pattern matching creates specifically typed variables:

- created has type OrderCreated.
- paid has type OrderPaid.
- cancelled has type OrderCancelled.

No manual casts are needed to read record components.

An OrderCreated can emit one or two AuditEntry items. OrderPaid and OrderCancelled each emit one element. If no branch matches, the mapper does not invoke the consumer, so zero output elements are produced.

This is the key difference between map() and mapMulti():

| Operation | Output elements per input element |
| --- | --- |
| map() | Exactly one |
| filter() | Zero or one |
| flatMap() | Zero, one, or more elements from a sub-stream |
| mapMulti() | Zero, one, or more elements emitted via a consumer |

## 7. Collecting Results with Stream.toList()

toList() is a terminal operation added to the Stream API in Java 16.

Completing the pipeline:

~~~java
BigDecimal highValueThreshold = new BigDecimal("100.00");

List<AuditEntry> auditEntries = rawEvents.stream()
    .<OrderEvent>mapMulti((value, downstream) -> {
        if (value instanceof OrderEvent event) {
            downstream.accept(event);
        }
    })
    .<AuditEntry>mapMulti((event, downstream) -> {
        if (event instanceof OrderCreated created) {
            downstream.accept(new AuditEntry(
                created.orderId(),
                "ORDER_CREATED",
                "total=" + created.total()
            ));

            if (created.total().compareTo(highValueThreshold) >= 0) {
                downstream.accept(new AuditEntry(
                    created.orderId(),
                    "HIGH_VALUE",
                    "threshold=" + highValueThreshold
                ));
            }
        } else if (event instanceof OrderPaid paid) {
            downstream.accept(new AuditEntry(
                paid.orderId(),
                "PAYMENT_RECEIVED",
                "amount=" + paid.amount()
            ));
        } else if (event instanceof OrderCancelled cancelled) {
            downstream.accept(new AuditEntry(
                cancelled.orderId(),
                "ORDER_CANCELLED",
                "reason=" + cancelled.reason()
            ));
        }
    })
    .toList();
~~~

When toList() is called, the intermediate operations execute and the results are accumulated into a List<AuditEntry>.

For a stream with encounter order, the resulting list preserves the order in which elements were emitted. In this example, the source is an ordered stream and the mapper emits entries in the order accept() is called.

### toList() Returns an Unmodifiable List

Elements cannot be added to, removed from, or replaced in the list returned by Stream.toList():

~~~java
auditEntries.add(
    new AuditEntry("OD-999", "MANUAL", "extra")
);
~~~

The statement above throws UnsupportedOperationException.

Key distinctions:

| Collection Approach | Characteristics |
| --- | --- |
| stream.toList() | Returns an unmodifiable List |
| stream.collect(Collectors.toList()) | No guarantees on implementation type or mutability |
| stream.collect(Collectors.toUnmodifiableList()) | Returns an unmodifiable List |
| stream.collect(Collectors.toCollection(ArrayList::new)) | Explicitly creates a mutable ArrayList |

If a list that supports adding or removing elements is needed, use:

~~~java
import java.util.ArrayList;
import java.util.stream.Collectors;

List<AuditEntry> mutableEntries = auditEntries.stream()
    .collect(Collectors.toCollection(ArrayList::new));
~~~

Do not rely on a specific implementation class for Stream.toList(). The API also notes that the returned list may be value-based; avoid using ==, identity hash codes, or synchronizing on the list instance itself.

An unmodifiable list does not automatically make its elements immutable. If an element contains a mutable object, that object's state can still change.

## 8. Complete Program

Save the following code to IntegratedPractice.java. All supporting records and the interface are declared in the same file for easy execution:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

interface OrderEvent {
}

record OrderCreated(
        String orderId,
        BigDecimal total
) implements OrderEvent {
    OrderCreated {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(total, "total");
    }
}

record OrderPaid(
        String orderId,
        BigDecimal amount
) implements OrderEvent {
    OrderPaid {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amount, "amount");
    }
}

record OrderCancelled(
        String orderId,
        String reason
) implements OrderEvent {
    OrderCancelled {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(reason, "reason");
    }
}

record AuditEntry(
        String orderId,
        String action,
        String detail
) {
}

public class IntegratedPractice {

    public static void main(String[] args) {
        BigDecimal highValueThreshold =
            new BigDecimal("100.00");

        List<AuditEntry> auditEntries = Stream.<Object>of(
            new OrderCreated("OD-101", new BigDecimal("125.00")),
            "invalid event payload",
            new OrderPaid("OD-102", new BigDecimal("125.00")),
            null,
            new OrderCancelled("OD-103", "customer request"),
            new OrderCreated("OD-104", new BigDecimal("15.00"))
        )
        .<OrderEvent>mapMulti((value, downstream) -> {
            if (value instanceof OrderEvent event) {
                downstream.accept(event);
            }
        })
        .<AuditEntry>mapMulti((event, downstream) -> {
            if (event instanceof OrderCreated created) {
                downstream.accept(new AuditEntry(
                    created.orderId(),
                    "ORDER_CREATED",
                    "total=" + created.total()
                ));

                if (created.total().compareTo(highValueThreshold) >= 0) {
                    downstream.accept(new AuditEntry(
                        created.orderId(),
                        "HIGH_VALUE",
                        "threshold=" + highValueThreshold
                    ));
                }
            } else if (event instanceof OrderPaid paid) {
                downstream.accept(new AuditEntry(
                    paid.orderId(),
                    "PAYMENT_RECEIVED",
                    "amount=" + paid.amount()
                ));
            } else if (event instanceof OrderCancelled cancelled) {
                downstream.accept(new AuditEntry(
                    cancelled.orderId(),
                    "ORDER_CANCELLED",
                    "reason=" + cancelled.reason()
                ));
            }
        })
        .toList();

        auditEntries.forEach(System.out::println);
    }
}
~~~

Compile and run with JDK 16:

~~~bash
javac IntegratedPractice.java
java IntegratedPractice
~~~

If using a newer JDK and wanting to verify Java 16 compatibility, compile with:

~~~bash
javac --release 16 IntegratedPractice.java
java IntegratedPractice
~~~

--release 16 instructs the compiler to validate syntax and APIs against Java 16.

## 9. Expected Output

The program produces five audit entries:

~~~text
AuditEntry[orderId=OD-101, action=ORDER_CREATED, detail=total=125.00]
AuditEntry[orderId=OD-101, action=HIGH_VALUE, detail=threshold=100.00]
AuditEntry[orderId=OD-102, action=PAYMENT_RECEIVED, detail=amount=125.00]
AuditEntry[orderId=OD-103, action=ORDER_CANCELLED, detail=reason=customer request]
AuditEntry[orderId=OD-104, action=ORDER_CREATED, detail=total=15.00]
~~~

There are six input elements, but only four are OrderEvent instances. The string and null produce no output. Among the four valid events, the order creation event OD-101 emits two entries because its total meets the threshold. The remaining three events each emit one entry.

Count summary:

| Component | Count |
| --- | ---: |
| Input elements | 6 |
| Valid events | 4 |
| Discarded values | 2 |
| Entries from OD-101 | 2 |
| Entries from remaining events | 3 |
| Total output entries | 5 |

## 10. Comparing mapMulti with flatMap

flatMap() also supports transforming one element into multiple elements by returning a sub-stream:

~~~java
Stream<OrderEvent> events = rawEvents.stream()
    .filter(OrderEvent.class::isInstance)
    .map(OrderEvent.class::cast);

Stream<AuditEntry> auditStream = events.flatMap(event -> {
    if (event instanceof OrderPaid paid) {
        return Stream.of(new AuditEntry(
            paid.orderId(),
            "PAYMENT_RECEIVED",
            "amount=" + paid.amount()
        ));
    }

    return Stream.empty();
});
~~~

With flatMap(), the mapper must return a Stream for each element. With mapMulti(), the mapper receives a consumer and invokes it zero or more times to emit elements.

| Criterion | flatMap() | mapMulti() |
| --- | --- | --- |
| How results are emitted | Returns a sub-stream | Calls a consumer |
| Number of results | 0..N | 0..N |
| Coding style | Functional, returns a stream | Imperative, emits elements individually |
| Good fit | Naturally transforms into a sub-stream | Produces a small number of results or branches that may emit nothing |
| Overhead | Creates a sub-stream per result group | Can avoid sub-stream creation in optimized implementations |

The API documentation recommends considering mapMulti() when each element produces a small number of results, possibly zero, or when an imperative style is easier to understand than constructing sub-streams.

Do not conclude that mapMulti() is always faster than flatMap(). The default API implementation may buffer elements internally and delegate to flatMap(). Specific JVMs or stream implementations may provide more optimized implementations. Benchmark on real data and JDKs if performance is a deciding factor.

## 11. When to Use filter and map?

If you only need to filter elements by type without expanding into multiple results, you can combine filter() with map():

~~~java
List<OrderEvent> events = rawEvents.stream()
    .filter(value -> value instanceof OrderEvent)
    .map(value -> (OrderEvent) value)
    .toList();
~~~

Or use Class.isInstance() and Class.cast() when the type to filter is supplied as a Class:

~~~java
List<OrderEvent> events = rawEvents.stream()
    .filter(OrderEvent.class::isInstance)
    .map(OrderEvent.class::cast)
    .toList();
~~~

These two steps work well when you only need to keep one object per valid element.

If you want to test the type and extract a pattern variable in one step, you can use mapMulti():

~~~java
List<OrderEvent> events = rawEvents.stream()
    .<OrderEvent>mapMulti((value, downstream) -> {
        if (value instanceof OrderEvent event) {
            downstream.accept(event);
        }
    })
    .toList();
~~~

When each element goes on to generate multiple results, mapMulti() expresses the intent more clearly.

## 12. Rules for Using the Consumer in mapMulti

The consumer passed into the mapper is the only way to emit elements to the downstream pipeline.

Suppose the input has type Stream<String>. You can call the consumer multiple times:

~~~java
Stream<String> cleaned = input.<String>mapMulti((value, downstream) -> {
    downstream.accept(value);
    downstream.accept(value.toUpperCase());
});
~~~

You can call it zero times to drop an element:

~~~java
Stream<String> nonBlank = input.<String>mapMulti((value, downstream) -> {
    if (value != null && !value.isBlank()) {
        downstream.accept(value);
    }
});
~~~

Do not store the consumer in a field, collection, or variable used after the callback. Do not pass the consumer to another thread or call it after the mapper returns. The API documentation specifies that behavior is undefined if the consumer is used outside the scope of the mapper function.

The mapper must be non-interfering with the stream source and should be stateless. Do not use mapMulti() to mutate the source collection while the pipeline is reading it.

## 13. Ordering and Parallel Stream Processing

The pipeline in this lesson starts with Stream.of(), which is an ordered stream. toList() preserves encounter order if the source is ordered.

If switching to a parallel stream, do not use a shared mutable variable to manually accumulate results:

~~~java
// Do not do this: multiple branches write concurrently to this ArrayList.
List<AuditEntry> result = new java.util.ArrayList<>();
~~~

Emit results through the consumer provided by the pipeline. The Stream API manages passing results across stages and terminal operations.

For a parallel pipeline, the mapper must not depend on state that changes across invocations. The threshold highValueThreshold in the example is an effectively final local variable, so it can be read safely inside the mapper.

However, parallel is not faster by default. With small element counts or lightweight transformations, splitting and coordination overhead can exceed the benefits. Only switch to parallel after measuring with realistic workloads.

## 14. Common Errors

| Error | Cause | Fix |
| --- | --- | --- |
| Compiler cannot infer output type | mapMulti() lambda does not provide enough generic type information | Explicitly write .<OrderEvent>mapMulti(...) or .<AuditEntry>mapMulti(...) |
| ClassCastException | Casting without checking the input type | Use pattern matching with instanceof |
| NullPointerException | Accessing components before filtering out null | Check the type before reading components |
| No output for an event type | Processing branch does not call the consumer | Add an emitting branch or explicitly document that the type is ignored |
| UnsupportedOperationException when adding elements | List from toList() is unmodifiable | Use Collectors.toCollection(ArrayList::new) if a mutable list is needed |
| Duplicate results | Mapper calls the consumer multiple times unintentionally | Define the exact emission count for each input type |
| Results not in expected order | Stream source lacks encounter order or processing does not preserve order | Clarify ordering requirements and choose appropriate source/operations |
| Incorrect results in parallel runs | Mapper mutates shared state | Write stateless and non-interfering mappers |
| Hard-to-reproduce consumer bug | Consumer is saved and called after the callback | Only invoke the consumer directly inside the mapper |

## 15. Extending the Pipeline in Real Applications

Once you have List<AuditEntry>, the application can continue with business processing:

- Save audit entries to a database.
- Send events to a message broker.
- Group by orderId.
- Aggregate event counts by action.
- Convert to JSON for logging or sending to an API.
- Filter by threshold, status, or customer tier.

Example grouping entries by action:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, List<AuditEntry>> entriesByAction =
    auditEntries.stream()
        .collect(Collectors.groupingBy(AuditEntry::action));
~~~

Example counting entries by action:

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Long> countByAction =
    auditEntries.stream()
        .collect(Collectors.groupingBy(
            AuditEntry::action,
            Collectors.counting()
        ));
~~~

These operations use standard Stream and Collectors APIs. No separate pipeline library is needed for straightforward type-filtering and multi-output problems.

## 16. Pipeline Review Checklist

- [ ] The data source has a well-defined element type.
- [ ] Wrong types and nulls are handled intentionally.
- [ ] Pattern variables are only used within scopes verified safe by the compiler.
- [ ] Output types of mapMulti() are explicitly declared when needed.
- [ ] Each branch calls the consumer the exact number of times required.
- [ ] The consumer is not used outside the callback.
- [ ] The mapper does not interfere with the source and does not rely on shared mutable state.
- [ ] toList() is used when an unmodifiable result is desired.
- [ ] ArrayList or another mutable collection is used when business logic needs to modify the list.
- [ ] Confirmed whether encounter order meets requirements.
- [ ] Benchmarked if choosing mapMulti() for performance reasons.

## 17. Conclusion

The pipeline in this lesson combines three finalized features from Java 16. Records represent event types and output entries. Pattern matching for instanceof checks types and introduces safely cast variables. mapMulti() filters out invalid objects, then transforms each event into zero, one, or more audit entries. Finally, toList() executes the pipeline and collects the results into an unmodifiable list.

When building real-world pipelines, choose operations by the output multiplicity required: filter() for filtering, map() for one-to-one, flatMap() or mapMulti() for zero-one-many. Use toList() when the resulting list does not need modification; if a mutable collection is needed, pick an explicit factory. These APIs remain standard components in modern Java and require no preview flags.

## References

- [Java Language Changes — Java SE 16](https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html)
- [JEP 394: Pattern Matching for instanceof](https://openjdk.org/jeps/394)
- [JEP 395: Records](https://openjdk.org/jeps/395)
- [Stream API — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html)
- [Stream API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Collectors API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
