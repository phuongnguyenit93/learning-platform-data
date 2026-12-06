# Immutability and Data Ownership Between Pipeline Stages

> **Chapter:** Data Models  
> **Module:** DATA_PROCESSING — Designing normalization, filtering, transformation, grouping, join, and aggregation pipelines with Java Collections and the Stream API; extending to batch, streaming, and distributed processing.

A pipeline receives data in one stage, processes it, and passes it to the next stage. If two stages hold references to the same mutable object, results can depend on **when** each side reads or writes the data. In batch jobs, bugs surface as wrong aggregates or unexpectedly mutated inputs. In streaming, bugs may appear only under concurrent execution, event replay, or window closing.

To control this, distinguish two concepts:

- **Immutability:** an object's observable state never changes after construction.
- **Data ownership:** which stage is permitted to modify data, which stages may only read it, and when write permission is handed off.

The two complement each other: immutable objects are safe for multiple consumers to reference concurrently; mutable objects remain useful for performance when **only one owner** modifies them and no shared reference leaks upon handoff.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain why sharing mutable objects across `normalize → filter → transform → group → aggregate` causes bugs.
2. Distinguish `final`, shallow unmodifiable views (*unmodifiable*), data snapshots (*snapshot*), and deeply immutable objects.
3. Design DTOs, `record` types, and stage input/output contracts so downstream stages cannot accidentally mutate upstream data.
4. Use `List.copyOf`, `Map.copyOf`, `Stream.toList`, and side-effect-free transformations in Java.
5. Know when internal mutable state is appropriate for grouping, windowing, and distributed processing, and when snapshots are required.

## 2. Why Does Sharing Mutable Data Cause Bugs?

Suppose a reader stage returns `List<Order>`. The normalization stage modifies elements in place while a reporting stage concurrently totals the same list. The reporting stage can no longer tell which records are raw and which are normalized. When re-running a batch, outputs can differ from the first run if earlier inputs were mutated.

A short example:

```java
List<String> source = new ArrayList<>(List.of("hcm", "hn"));
List<String> forwarded = source; // Both variables point to the same List

forwarded.set(0, "HCM");
System.out.println(source); // [HCM, hn]: upstream source data changed
```

The bug is not whether calling `set` is valid syntax. The bug is a **handoff contract that fails to specify who owns write rights**. Even in a single thread, aliasing (multiple references to one object) suffices to create subtle side effects. Across multiple threads, it escalates to data races; calling `parallelStream()` does not automatically manage ownership.

### Visualizing Ownership Boundaries

```mermaid
flowchart LR
    A["Mutable source data"] -->|"Snapshot / input validation"| B["Immutable input DTO"]
    B -->|"Read-only"| C["Normalize + Filter + Transform"]
    C -->|"Immutable results"| D["Group / Aggregate"]
    D -->|"Stage-local temporary state"| E["Internal mutable accumulator"]
    E -->|"Package result"| F["Immutable snapshot for sink"]
```

Critical boundaries sit **where data enters from uncontrolled sources** and **where data exits to another stage**. Within a single stage's private scope, mutating local buffers or accumulators reduces allocations—provided they are never shared while still mutating.

## 3. Levels of "Unchangeability" in Java

| Mechanism | What is guaranteed | What is NOT guaranteed |
| --- | --- | --- |
| `final List<Item> items` | Variable/field `items` cannot be reassigned after initialization | The `List` itself or individual `Item`s can still be mutated |
| `Collections.unmodifiableList(source)` | Modifying methods cannot be called through the returned view | If another holder mutates `source`, the view reflects those changes |
| `List.copyOf(source)` | Returned list is unmodifiable; structural edits to `source` afterward do not affect it | Elements are copied by reference; mutable elements can still change |
| `stream.toList()` (Java 16+) | Returned list rejects `add`, `set`, `remove` | Does not deep-copy elements |
| `record` with immutable components | Compact structure, `final` fields, clean accessors | `record` does not automatically freeze nested `List`s, arrays, `Date`s, or mutable objects |
| Deeply immutable DTO | No public API path exists to change observable state | May require copying cost at system boundaries |

Example contrasting a view with a snapshot:

```java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("B");
System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
```

`List.copyOf` and `Map.copyOf` reject `null` elements (and `Map.copyOf` rejects `null` keys or values). When inputs may omit fields, define error, skip, or transformation policies **before** creating snapshots.

### Shallow Immutability Is Not Deep Immutability

```java
StringBuilder note = new StringBuilder("pending");
List<StringBuilder> notes = List.copyOf(List.of(note));

note.append("-paid");
System.out.println(notes.get(0)); // pending-paid

// Convert each element to an immutable value before passing downstream:
List<String> safeNotes = notes.stream()
    .map(StringBuilder::toString)
    .toList();
```

`notes` has fixed **structure**, yet the `StringBuilder` inside it changed. To build immutable data models, use value types such as `String`, `BigDecimal`, `Instant`, and `record` types containing only immutable components; if arrays, `Date`, or mutable objects are unavoidable, defensively copy on ingress **and on return**.

## 4. Defining Handoff Contracts for Each Stage

A clear contract answers four questions: can the data be mutated, who may mutate it, how long does the reference live, and when may the next stage consume it?

| Boundary | Input / state | Ownership rule | Handoff artifact |
| --- | --- | --- | --- |
| Source → Ingest | JSON parser, JDBC row, or reusable buffer/list | Ingest validates and snapshots data needed beyond the current read | Immutable DTO |
| Ingest → Normalize | Immutable DTO | Normalize reads input only and constructs new values for changed fields | New DTO or unmodifiable list |
| Normalize → Filter/Join | Normalized values | Never mutate objects used as join/group keys; do not share live structures | Stable result set |
| Filter → Aggregate | Events read multiple times | Aggregate mutates a **private** accumulator during processing | Immutable totals / state snapshot |
| Aggregate → Sink | Output for file, API, queue, or DB | Sink receives stable data unaffected by subsequent updates | Snapshot safe to store, retry, or verify |

There are two safe handoff patterns:

- **Share immutable values:** multiple consumers read the same object, none altering its state. This is usually the simplest default for stage outputs.
- **Exclusive ownership transfer:** one side hands off a mutable buffer and pledges never to access or mutate it again; the receiver becomes sole owner. Java has no type-system enforcement for ownership transfer like some languages, so this contract demands strict discipline and testing.

Notably, passing an `ArrayList` to the next stage **does not automatically confer** exclusive ownership if the sender or another callback retains a reference to that list.

## 5. Java 17 Example: A Pipeline Publishing Only Immutable Values

Scenario: receive orders, normalize region codes, drop empty orders, and sum revenue by region. The code below fits in `ImmutablePipelineDemo.java` and runs on Java 17+. `record Line` uses immutable components; `record Order` copies its list at construction. The aggregation function returns only immutable output values.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class ImmutablePipelineDemo {

    record Line(String sku, int quantity, BigDecimal unitPrice) {
        Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        BigDecimal amount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    record Order(String id, String region, List<Line> lines) {
        Order {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
        }
    }

    // Stage 1: construct new Orders without mutating input Orders.
    static List<Order> normalize(List<Order> orders) {
        return orders.stream()
            .map(order -> new Order(
                order.id().strip(),
                order.region().strip().toUpperCase(Locale.ROOT),
                order.lines()))
            .toList();
    }

    // Stage 2: retain references only to immutable Orders.
    static List<Order> keepNonEmpty(List<Order> orders) {
        return orders.stream()
            .filter(order -> !order.lines().isEmpty())
            .toList();
    }

    // Stage 3: sum by region; never expose the accumulator Map.
    static Map<String, BigDecimal> totalsByRegion(List<Order> orders) {
        Map<String, BigDecimal> totals = orders.stream()
            .collect(Collectors.toMap(
                Order::region,
                order -> order.lines().stream()
                    .map(Line::amount)
                    .reduce(BigDecimal.ZERO, BigDecimal::add),
                BigDecimal::add)); // Merge Orders sharing a region
        return Map.copyOf(totals);
    }

    public static void main(String[] args) {
        List<Line> incomingLines = new ArrayList<>();
        incomingLines.add(new Line("SKU-A", 2, new BigDecimal("12.50")));

        List<Order> batch = List.of(
            new Order(" 001 ", " hcm ", incomingLines),
            new Order("002", "HCM",
                List.of(new Line("SKU-B", 1, new BigDecimal("5.00"))))
        );

        incomingLines.clear(); // Does not affect Order(" 001 ", ...)

        List<Order> normalized = normalize(batch);
        List<Order> accepted = keepNonEmpty(normalized);
        Map<String, BigDecimal> result = totalsByRegion(accepted);

        System.out.println(result); // {HCM=30.00}
    }
}
```

Boundary breakdown:

1. `Order` snapshots `lines` inside its compact constructor. Since `Line` contains only `String`, integer, and `BigDecimal`, elements are immutable too. Calling `incomingLines.clear()` does not erase lines stored inside `Order`.
2. `normalize` constructs new `Order` instances instead of mutating inputs. Uppercasing uses `Locale.ROOT` to avoid machine-locale sensitivity.
3. `keepNonEmpty` merely filters; `Stream.toList()` yields an unmodifiable output list. Elements are safely shared because `Order` itself is immutable.
4. `Collectors.toMap` may use a mutable map internally during reduction; that reference stays private to the stage. `Map.copyOf` seals the result for consumers. When multiple orders share a region, `BigDecimal::add` prevents duplicate-key errors.
5. `BigDecimal` represents monetary totals with exact decimal arithmetic; avoid `double` for money.

Note: calling `Map.copyOf` guarantees callers cannot mutate the returned `Map`; it does not guarantee key iteration order. If reports require deterministic ordering, sort explicitly at presentation/output time.

## 6. Snapshots for Nested Data

With `Map<String, List<Event>>`, copying only the outer `Map` is not enough if inner `List`s remain mutable. For example:

```java
// Assume Event is an immutable record.
Map<String, List<Event>> grouped = new HashMap<>();
grouped.put("HCM", new ArrayList<>(List.of(eventA, eventB)));

Map<String, List<Event>> shallow = Map.copyOf(grouped);

// Copy each list first, then seal the Map.
Map<String, List<Event>> snapshot = grouped.entrySet().stream()
    .collect(Collectors.toUnmodifiableMap(
        Map.Entry::getKey,
        entry -> List.copyOf(entry.getValue())));

grouped.get("HCM").clear();
// shallow.get("HCM") is empty; snapshot.get("HCM") still holds 2 Events.
```

Here `eventA`, `eventB`, and `Event` are illustrative values assumed immutable. `snapshot` captures state **at call time**; clearing the source afterward leaves the snapshot intact. Take snapshots right at the handoff boundary before upstream code can mutate again.

For complex object graphs, place copying policies in DTO constructors or factories:

- Copy lists, sets, maps, and any nested mutable values.
- Convert legacy types like `java.util.Date` to `Instant` or clone temporal values; copy `byte[]` on receipt and on access.
- Specify which fields may legitimately be `null`; do not silently convert `null` to an empty list if the two mean different things.
- Avoid getters that expose mutable internal buffers.

### Key Immutability in Grouping and Joins

Keys in `HashMap`/`HashSet` must maintain stable `equals` and `hashCode` while inside the collection. Mutating a field used in `hashCode` after inserting an object into a map breaks lookups even though the object remains present. For multi-field join keys, use `record JoinKey(String customerId, LocalDate day)` composed solely of immutable fields.

## 7. Mutable State Still Has a Place in Batch and Streaming

"Immutable output" **does not mean** "never use mutable variables". Internal accumulators are often more efficient for large batches:

```java
static Map<String, BigDecimal> aggregate(List<Order> orders) {
    Map<String, BigDecimal> working = new HashMap<>();

    for (Order order : orders) {
        BigDecimal amount = order.lines().stream()
            .map(Line::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        working.merge(order.region(), amount, BigDecimal::add);
    }

    // Never expose the working reference downstream.
    return Map.copyOf(working);
}
```

Here `working` is exclusively owned by `aggregate`. It is not stored inside input DTOs, emitted to listeners, or passed to concurrent callbacks. Inside a Stream collector, mutable accumulators are likewise valid when the collector honors Stream execution rules; never write directly into a shared `HashMap` from `parallelStream().forEach(...)`.

In **streaming**, an operator may maintain state per key or time window, such as total revenue for `(region, windowStart)`. Ownership belongs to the operator/partition managing that key:

```text
Immutable events
    -> partition by key
    -> operator owns state(key, window)
    -> update state sequentially or via explicit synchronization
    -> close window / checkpoint
    -> emit immutable snapshot
```

Governing rules:

- **Internal state** may mutate as events arrive; event objects already emitted downstream must never be silently mutated.
- **Checkpoints or window results** require stable contents for retries, replays, and failure comparison. If windows accept late events, emit explicitly versioned/revised results or changelogs rather than mutating previously emitted result objects.
- **Distributed execution** requires key/partition ownership boundaries and state migration during rebalances. Never assume two JVMs share an object reference; data crossing networks is serialized/deserialized and requires schema, version, and determinism contracts.
- **Backpressure** can extend buffer lifetimes beyond expectations. If a source reuses byte arrays or mutable DTOs before downstream finishes reading them, copy/snapshot or enforce lifecycle-managed buffer ownership with explicit completion acknowledgments.

`ConcurrentHashMap` only guards concurrent map operations; it neither makes stored value objects immutable nor replaces pipeline-wide ownership contracts.

## 8. Choosing Between Copying and Ownership Transfer

Copying everything at every step wastes memory and GC time, especially in high-throughput event streams. Choose based on actual sharing risks.

| Context | Suitable choice | Reason |
| --- | --- | --- |
| Immutable DTO from prior stage | Pass reference; create new objects only for changed values | Avoids pointless copying |
| Mutable collection from external library/SDK | Defensive copy at ingress | Breaks aliasing with uncontrolled code |
| Batch grouping/aggregation | Private mutable accumulator, snapshot on emit | Minimizes hot-loop allocations while keeping stable output |
| Message enqueued asynchronously | Immutable message or pre-enqueue snapshot | Prevents sender from mutating data before consumer reads |
| Large reusable buffers | Exclusive ownership transfer with strict lifecycle rules | Cuts copies, demands zero stray aliases |
| Checkpoint, cache, or retry outputs | Stable snapshot, versioned if needed | Ensures re-reads are unaffected by later updates |

Pragmatic rule: **copy at boundaries with uncontrolled mutable data; safely reuse already-immutable values**. For very large pipelines, measure allocation rate, throughput, and latency before optimizing with object pooling or buffer handoff.

## 9. Verifying Immutability and Ownership Contracts

Effective tests actively exercise aliasing scenarios, rather than testing only with static inputs.

| Verification case | Expected outcome |
| --- | --- |
| Mutate source `List` right after creating `Order` | `Order.lines()` remains unchanged |
| Call `order.lines().clear()` | Throws `UnsupportedOperationException` |
| Mutate child objects inside nested structures | Snapshot unaffected if DTO is deeply immutable |
| Two orders in the same region | Totals sum cleanly without duplicate-key errors |
| Re-run batch with identical logical inputs | Identical results, independent of prior runs |
| Parallel or async pipeline | No stage mutates unprotected shared data |
| Close window and receive late event | Previously emitted result stays intact; update emitted explicitly |

You can test core contracts directly:

```java
List<Line> input = new ArrayList<>();
input.add(new Line("SKU-A", 1, new BigDecimal("10")));
Order order = new Order("001", "HCM", input);

input.clear();
assert order.lines().size() == 1;

try {
    order.lines().clear();
    throw new AssertionError("Expected an unmodifiable list");
} catch (UnsupportedOperationException expected) {
    // Correct: consumers cannot mutate the collection through its accessor.
}
```

In automated test suites, use framework assertions so checks always execute; Java's `assert` only runs when `-ea` is enabled. Also test immutability of **elements**, not merely outer collections.

## 10. Common Design Mistakes and Fixes

| Symptom | Root cause | Fix |
| --- | --- | --- |
| `record` holds a `List` yet contents still "change on their own" | `record` keeps reference to mutable list | Copy in constructor; ensure elements are immutable too |
| `Collections.unmodifiableList` still reflects new items | View still points to underlying mutable list | Snapshot with `List.copyOf` when breaking aliases |
| `Map.copyOf` used, yet inner value lists still mutate | Shallow copy; values are mutable lists | Snapshot each list before building the map |
| `parallelStream` gives intermittently wrong sums | Shared mutable accumulator or input objects | Use proper collectors and immutable inputs; eliminate shared mutation |
| Join/group keys disappear from maps | Fields used in `equals`/`hashCode` mutated | Use immutable value keys |
| Sink retry outputs different data from original | Late snapshot or cached object mutated concurrently | Freeze data at emit time; attach ID/version when needed |
| Memory spikes after every stage | Redundantly copying already-immutable objects | Copy only where isolation of mutation rights is needed |

## 11. Applied Exercise

Design a pipeline consuming transaction events with `transactionId`, `customerId`, `amount`, `eventTime`, and `tags`. Deserializers deliver data via a `List` and potentially reusable maps/lists. The pipeline normalizes customer IDs, filters invalid transactions, groups by customer and 5-minute window, and emits aggregated totals.

Requirements:

1. Define an immutable DTO for the event. Explain how `tags` is handled when the source list or its elements might be mutated.
2. Identify memory ownership at every boundary: deserializer → normalize → filter → keyed window operator → sink.
3. Allow the operator to update totals in memory while ensuring previously emitted window results never change when late events arrive.
4. Specify two tests catching aliasing bugs and one test catching non-deterministic results on replay.

**Completion criteria:** by reading each stage's API and contract, another engineer can tell which values are shared read-only, which are mutated, when snapshots are taken, and who manages data lifecycles.

## Key Takeaways

When processing data with Java Collections and the Stream API, **immutability is a property of the data model and the entire published object graph**, while **ownership is the rule governing who may mutate data at any given moment**. Well-verified pipelines generally ingest immutable DTOs, apply side-effect-free transformations, confine mutable accumulators within stages, and publish stable snapshots. This keeps batch runs reproducible and gives streaming, parallel, and distributed pipelines crisp state boundaries.
