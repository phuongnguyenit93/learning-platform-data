# Choosing Immutable Collections at Stage Boundaries

In a DATA_PROCESSING pipeline, a `List<Order>` may flow across multiple stages: reading data → normalizing → filtering → transforming → enriching with reference tables → grouping/aggregating → writing results. When one stage hands a collection to the next, the question is not merely **whether to use `ArrayList` or `HashMap`**, but: **may the receiver mutate the sender's data, may the sender keep mutating data after handoff, and on retry/checkpoint can the exact same snapshot be reproduced?**

For instance, a filter holds a `List` wrapped with `Collections.unmodifiableList`, yet the reader stage continues calling `add` on the original `ArrayList`. From the receiver's viewpoint, the supposedly “immutable” list suddenly gains elements. Or a `Map<String,List<Payment>>` is passed through `Map.copyOf`, while the inner `ArrayList`s remain mutable; batch statistics can shift after already being verified. Under parallel execution, this is not merely an API design concern: it causes **races, corrupted metrics, irreproducible bugs, and skewed checkpoint state**.

This lesson in the **Collections in Java** chapter explains how to **choose immutable collections at stage boundaries** using Java 17, Java Collections, and the Stream API. Learners distinguish **read-only views**, **immutable snapshots**, and **deep immutability**, recognize where internal mutable collections remain appropriate, design clear handoff APIs, and apply these principles to batch, streaming, processing state, windows/joins, and distributed execution.

> **Principle:** inside a stage, use mutable collections in a controlled manner when they serve the algorithm. **Before transferring ownership** to another stage, build an immutable snapshot at the right depth: lock down the collection structure, lock down elements holding business state, attach versions/provenance, and define how subsequent versions are created. “No setter on the list” is insufficient to claim a snapshot never changes.

## 1. What Is a Stage Boundary?

A boundary occurs whenever data changes **owner or lifecycle**:

```text
SOURCE/DECODER (mutable buffers)
     |
     |  publish validated snapshot
     v
NORMALIZE (local temporary ArrayList)
     |
     |  StageBatch<CanonicalOrder>
     v
FILTER / TRANSFORM (immutable inputs)
     |
     |  List<EnrichedOrder> + referenceSnapshotId
     v
JOIN / ENRICH (local hash index)
     |
     |  immutable enriched batch
     v
GROUP / WINDOW (mutable private accumulator)
     |
     |  Map<GroupKey, FinalTotal> snapshot
     v
SINK / CHECKPOINT (versioned, idempotent publication)
```

Key boundaries worth noting:

- **Between two methods on the same thread:** immutable inputs still clarify API contracts, though not every intermediate structure requires copying.
- **Between producer and consumer across an executor/queue:** requires a snapshot unmodifiable after `submit`, paired with *safe publication* between threads.
- **Between batch processing and staging/checkpoint storage:** requires a versioned frozen snapshot that can be serialized and checksummed.
- **Between keyed state and output changelogs:** internal mutable accumulators can keep evolving, yet an already-emitted v1 result must stay intact while state advances to v2.
- **Between distributed workers:** serialization/deserialization and state ownership govern consistency; in-JVM `List.copyOf` does not create durable checkpoints or atomic network delivery.

A well-designed API states **who creates, who owns, who may update, when data is frozen, and which version is active**.

## 2. “Immutable” Has Multiple Levels

| Level | Example | Collection Structure Mutable? | Inner Elements Mutable? |
|---|---|---|---|
| **Mutable collection** | `ArrayList<Order>`, `HashMap<Key,State>` | Yes | Depends on element type |
| **Unmodifiable view** | `Collections.unmodifiableList(list)` | Not **via view** | Can mutate **via backing list** or element objects |
| **Shallow unmodifiable snapshot** | `List.copyOf(list)` | No | Yes if elements are mutable |
| **Immutable elements + snapshot** | `List.copyOf(listOfImmutableRecords)` | No | No, if all records and nested fields are immutable |
| **Deep immutable snapshot** | Copy structure and all needed mutable children | No | Not via any reachable alias |
| **Persisted snapshot** | Immutable artifact + manifest/commit marker | Per storage contract | Requires serialization/versioning/commit and pinned readers |

**Unmodifiable** states only that the collection API forbids certain mutation methods. **Immutable snapshot** further requires **observable values** not to change throughout the snapshot's lifetime; if elements are mutable or backing storage shifts, that fails.

### Counterexample: A View Is Not a Snapshot

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.add("C");           // Still allowed: source is mutable.
System.out.println(view);  // [A, B, C] -> view shifts with source.

try {
    view.add("D");
} catch (UnsupportedOperationException expected) {
    // View blocks writes THROUGH the view, not to the original source.
}
```

If `view` is handed over a queue to another thread while the source thread keeps mutating `source`, missing synchronization causes **races or unstable observations**; the wrapper does not make the underlying `ArrayList` thread-safe.

### Snapshotting Structure with `List.copyOf`

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> snapshot = List.copyOf(source);

source.add("C");
if (!snapshot.equals(List.of("A", "B"))) {
    throw new AssertionError("Snapshot unexpectedly changed");
}

try {
    snapshot.add("D");
    throw new AssertionError("Mutation should fail");
} catch (UnsupportedOperationException expected) {
    // Cannot add elements through the snapshot.
}
```

What `List.copyOf` guarantees here is that **snapshot structure does not change**. It does not promise a brand-new physical instance in every case; for inputs already suitably unmodifiable, the runtime may reuse the object. Code must never rely on `snapshot != source` to prove isolation, but instead rely on **the object's immutability contract**.

## 3. Picking the Right Java 17 Tool

| Tool | Result | Nulls? | Key Notes |
|---|---|---|---|
| `List.of(...)` | Unmodifiable list of fixed elements | No `null` elements | Build directly from known values |
| `List.copyOf(source)` | Unmodifiable snapshot list | No `null` elements | **Shallow** snapshot; elements stay references |
| `Set.of(...)` | Unmodifiable set | No `null`s | Duplicate values at construction throw |
| `Set.copyOf(source)` | Unmodifiable set | No `null`s | Silently deduplicates; do not use to detect duplicates |
| `Map.of(...)` / `Map.ofEntries(...)` | Unmodifiable map | No `null` keys/values | Duplicate keys in factory throw |
| `Map.copyOf(source)` | Unmodifiable snapshot map | No `null` keys/values | Shallow; mutable values stay mutable |
| `Collections.unmodifiableList(source)` | Read-only **view** | Follows source | Live mutable alias ⇒ view keeps changing |
| `Collections.unmodifiableMap(source)` | Read-only **view** | Follows source | Does not freeze mutable keys/values |
| `new ArrayList<>(source)` | Structural copy, yet **mutable** | Allows `null` | Must wrap/snapshot before publishing |
| `Stream.toList()` (Java 16+) | Unmodifiable list in encounter order, if any | Allows `null` | Does not promise concrete type or modifiability |
| `Collectors.toUnmodifiableList()` | Unmodifiable list | No `null`s | Useful at stream terminal |
| `Collectors.toList()` | No guarantee on type/mutability | Collector-dependent | **Never** treat as an immutable boundary |

In Java 17, `List.of`/`copyOf`, `Set.of`/`copyOf`, and `Map.of`/`copyOf` are standard library APIs requiring no third-party dependencies. Choose tools by **semantics**, not merely because “the name sounds immutable.”

### Exceptions You Must Actively Handle

```java
import java.util.List;
import java.util.Map;
import java.util.Set;

List.of("A", null);         // NullPointerException
List.copyOf(java.util.Arrays.asList("A", null)); // NullPointerException
Set.of("A", "A");           // IllegalArgumentException
Map.of("k", 1, "k", 2);     // IllegalArgumentException

Set<String> unique = Set.copyOf(List.of("A", "A"));
// unique.size() == 1; duplicates do not throw in Set.copyOf.
```

The exception-throwing lines above **illustrate calls that fail** and should not be executed back-to-back without `try/catch`. In particular, if duplicate event IDs violate the data contract, `Set.copyOf` can **hide occurrence counts**; verify uniqueness before converting to a Set.

### Encounter Order Does Not Mean Stable Order Everywhere

- `List.copyOf` and `Stream.toList()` retain element order from an ordered list/stream.
- `Set.copyOf`/`Set.of` do not promise stable iteration order for canonical serialization.
- `Map.copyOf` does not preserve insertion order from a `LinkedHashMap`.
- When output hashes/manifests/checksums require determinism, **sort by business key** before serializing or use an immutable **ordered snapshot** with explicitly guaranteed order.

Never compute a business checksum by iterating a `HashMap` assuming the hash stays identical across JVM versions, worker counts, or rebuilds.

## 4. `Arrays.asList` and `Collections.unmodifiable*` Are Commonly Misunderstood

`Arrays.asList(array)` returns a **fixed-size list backed by the array**:

```java
import java.util.Arrays;
import java.util.List;

String[] codes = {"A", "B"};
List<String> fixedSize = Arrays.asList(codes);
codes[0] = "C";
if (!fixedSize.get(0).equals("C")) {
    throw new AssertionError("List should reflect array changes");
}

fixedSize.set(1, "D");  // Permitted: array element changes.
// fixedSize.add("E") throws UnsupportedOperationException.
List<String> stable = List.copyOf(fixedSize);
codes[1] = "E";
if (!stable.equals(List.of("C", "D"))) {
    throw new AssertionError("Copied snapshot should be stable");
}
```

**Fixed-size does not mean immutable.** A `List` blocking `add/remove` while allowing `set` can still corrupt downstream data.

### When Is an Unmodifiable View Still Useful?

A view helps when:

- The backing collection **belongs to a single owner** and is not mutated while the view is used.
- An API wants to stop callers from directly mutating an internal mutable collection, while the contract **intentionally permits observing updates**.
- Explicit synchronization/protocol covers source and readers; the view itself **adds no synchronization**.

For example, a dashboard reading a **live view** may want live updates. Yet a stage output requiring reproducibility and consistent retries **must never** expose an unpinned live view as a snapshot.

Wrapping `new ArrayList<>(source)` produces a **structural snapshot**:

```java
List<String> frozenStructure =
    java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(source)
    );
```

Still, this is a **shallow snapshot** and may hold mutable elements. When inputs contain no nulls and elements are immutable, `List.copyOf` is cleaner. When nulls carry business meaning, model them via **`Optional` or an explicit `MISSING` value object** rather than expecting `List.copyOf` to accept nulls.

## 5. Shallow Immutability Cannot Protect Mutable Elements

This is a severe bug when each record holds mutable state:

```java
import java.util.ArrayList;
import java.util.List;

final class MutableOrder {
    final String orderId;
    long amountCents;

    MutableOrder(String orderId, long amountCents) {
        this.orderId = orderId;
        this.amountCents = amountCents;
    }
}

MutableOrder order = new MutableOrder("O1", 1000L);
List<MutableOrder> snapshot = List.copyOf(List.of(order));
order.amountCents = 9000L;

if (snapshot.get(0).amountCents != 9000L) {
    throw new AssertionError("The element was still mutable");
}
```

The list never changed size or references, yet **the order amount changed** after “handoff.” If the snapshot was checksummed, written to an outbox, or passed to another thread, subsequent reads see a different number.

### Use Immutable Records for Elements

```java
import java.util.List;
import java.util.Objects;

record OrderAmount(String orderId, long amountCents) {
    OrderAmount {
        Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank() || amountCents < 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
    }
}

List<OrderAmount> stable = List.copyOf(
    List.of(new OrderAmount("O1", 1000L))
);

// No setter exists to alter the amount in OrderAmount.
// For a new amount, construct OrderAmount("O1", 9000L)
// and a new StageBatch version.
```

**Records are not automatically deeply immutable.** A record with `long`, `String`, `Instant`, or nested immutable records can be an immutable value object. Yet a record containing a mutable `List`, mutable `Map`, `Date`, `byte[]`, or mutable domain object **only has final reference fields**, so inner contents remain mutable.

## 6. Immutability of Nested Collections: `Map<Key,List<Row>>`

`Map.copyOf` freezes only **the map structure**, not each inner list value:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> t1 = new ArrayList<>(List.of("E1"));
Map<String, List<String>> mutableIndex = new HashMap<>();
mutableIndex.put("T1", t1);
Map<String, List<String>> shallow = Map.copyOf(mutableIndex);

t1.add("E2"); // shallow.get("T1") now contains E2.
shallow.get("T1").add("E3"); // Allowed because value is an ArrayList.
```

To create a **two-level nested structural snapshot** for a map with non-null keys/values:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static <K, V> Map<K, List<V>> freezeGrouped(
        Map<K, ? extends List<? extends V>> mutable) {
    Map<K, List<V>> copy = new HashMap<>();
    for (var entry : mutable.entrySet()) {
        copy.put(entry.getKey(), List.copyOf(entry.getValue()));
    }
    return Map.copyOf(copy);
}
```

This helper **copies two collection levels**, without cloning `V` objects. If `V` is an immutable record, this suffices. If `V` is `MutableOrder`, each row remains mutable; **deep-copy/convert each row** to an immutable value object before freezing.

### Snapshots Do Not Replace Uniqueness Checks

If `Map<Key,List<Row>>` serves an N:1 join, a key with two rows is a **contract error**. Freezing with `List.copyOf` does not fix wrong cardinality. Conversely, for an N:M join, multiple rows are valid; preserve **all matches and individual row identities** rather than collapsing into `Map<Key,Row>` and dropping rows.

### Map Keys Must Also Be Stable

A mutable object used as a `HashMap` key can change `hashCode/equals` after insertion, causing `get` to miss. `Map.copyOf` does not turn a mutable key into an immutable key.

In DATA_PROCESSING, use keys like:

```java
record JoinKey(String tenantId, String sku) {}
record GroupKey(String tenantId, String category,
                java.time.Instant windowStart,
                java.time.Instant windowEnd) {}
```

Validate, normalize, and populate every field with immutable values so **join/group keys never shift between hashing, checkpointing, and lookup**.

## 7. Defensive Copies Must Happen on Both Input and Output

Copying only in the constructor while returning mutable references from getters exposes state; copying only in the getter while keeping mutable references from the constructor is equally insufficient.

### Wrong Pattern with a Record Holding `List`

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeBatch(List<String> eventIds) {}
List<String> source = new ArrayList<>(List.of("e1"));
UnsafeBatch bad = new UnsafeBatch(source);
source.add("e2");
// bad.eventIds() was mutated despite the record having no setter.
```

### Correct Pattern When Elements Are Immutable

```java
import java.util.List;
import java.util.Objects;

record EventId(String value) {
    EventId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Blank eventId");
        }
    }
}

record EventBatch(
    String batchId, String sourceSnapshotId, List<EventId> eventIds
) {
    EventBatch {
        Objects.requireNonNull(batchId, "batchId");
        Objects.requireNonNull(sourceSnapshotId, "sourceSnapshotId");
        eventIds = List.copyOf(eventIds);
    }
}
```

In the record's compact constructor, reassigning `eventIds` ensures the **field is initialized with the snapshot** once construction completes. The accessor returns an unmodifiable `List`; `EventId` wraps immutable `String`, so callers can mutate neither structure nor contents.

### Pattern with Arrays: Both Constructor and Getter Must Copy

```java
import java.util.Objects;

final class BinaryPayload {
    private final byte[] bytes;

    BinaryPayload(byte[] source) {
        this.bytes = Objects.requireNonNull(source).clone();
    }

    byte[] copyBytes() {
        return bytes.clone();
    }

    int size() {
        return bytes.length;
    }
}

byte[] input = {1, 2, 3};
BinaryPayload payload = new BinaryPayload(input);
input[0] = 9;
byte[] observed = payload.copyBytes();
observed[1] = 8;
if (payload.copyBytes()[0] != 1
        || payload.copyBytes()[1] != 2) {
    throw new AssertionError("Mutable bytes escaped");
}
```

**Never put `byte[]` inside a record expecting default `equals` to compare byte contents.** Default array comparison uses reference identity, not `Arrays.equals`. When byte-content value semantics are needed, write an immutable class with `Arrays.equals/hashCode` or store a digest and verification policy, still copying arrays on input and output.

## 8. Stream API: Which Terminal Operations Create an Immutable Boundary?

In Java 17, Stream pipelines commonly end with `collect` or `toList`. Yet **never infer** immutability merely because a pipeline looks functional.

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("  sku-a ", "SKU-B", "sku-a");

List<String> immutable = source.stream()
    .map(String::strip)
    .map(String::toUpperCase)
    .toList(); // Java 17: unmodifiable list.

List<String> alsoImmutable = source.stream()
    .map(String::strip)
    .collect(Collectors.toUnmodifiableList());

List<String> unspecifiedMutability = source.stream()
    .map(String::strip)
    .collect(Collectors.toList());

// Never treat unspecifiedMutability as an immutable boundary:
// Collectors.toList() makes no guarantees regarding mutability.
```

**Notes:**

- `Stream.toList()` preserves encounter order when the source has one, yet promises no concrete list type and allows `null`. `Collectors.toUnmodifiableList()` rejects `null`.
- Intermediate `map/filter` operations are lazy; the result list exists only once the terminal operation executes. Never hold a Stream over a mutable source and run it after another thread mutates that source.
- Never rely on `Collectors.toList()` currently returning an `ArrayList` as an API contract; the spec promises neither type, thread safety, nor mutability.
- Calling `toList()` on `Stream<MutableOrder>` freezes only **the list structure**, not each `MutableOrder`.

### Ensure Lambdas Do Not Mutate Shared Inputs

```java
// WRONG if input is shared or stream runs in parallel:
// sourceOrders.parallelStream().forEach(row -> sharedMap.put(...));

// Better with pure transformations:
// var normalized = inputSnapshot.rows().stream()
//     .map(this::normalizeIntoImmutableRecord)
//     .toList();
```

`map` functions should have **no side effects** on shared state, especially with `parallelStream`. An unmodifiable output collection does not make lambda side effects thread-safe or idempotent. With parallel collectors, accumulators/combiners must follow associativity contracts without leaking mutable state across stages before completion.

### Group with a Collector, Then Freeze Both Map and Lists

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Row(String group, String eventId) {}
List<Row> input = List.of(
    new Row("A", "e1"),
    new Row("A", "e2"),
    new Row("B", "e3")
);

// groupingBy normally creates mutable map + lists; freeze before handoff.
Map<String, List<Row>> working =
    input.stream().collect(Collectors.groupingBy(Row::group));

Map<String, List<Row>> groups = new HashMap<>();
working.forEach((group, rows) ->
    groups.put(group, List.copyOf(rows))
);
Map<String, List<Row>> snapshot = Map.copyOf(groups);

working.get("A").clear(); // Does not alter snapshot.
if (snapshot.get("A").size() != 2) {
    throw new AssertionError("Nested snapshot was not isolated");
}
```

For shorter code, `Collectors.collectingAndThen` can be used at the appropriate depth:

```java
import static java.util.stream.Collectors.*;

Map<String, List<Row>> groupedSnapshot = input.stream()
    .collect(collectingAndThen(
        groupingBy(Row::group, toUnmodifiableList()),
        Map::copyOf
    ));
```

**Not every downstream collector produces deeply immutable state.** Grouping into `Map<Key,MutableSummary>` and calling `Map.copyOf` still keeps the same `MutableSummary`; convert to an immutable `Summary` before emitting results.

### Map Collectors Must Guard Against Collisions

```java
import java.util.Map;
import java.util.stream.Collectors;

record Reference(String tenant, String sku, String category) {}
record RefKey(String tenant, String sku) {}

var catalog = List.of(
    new Reference("T1", "SKU-A", "BOOK"),
    new Reference("T2", "SKU-A", "DEVICE")
);

Map<RefKey, Reference> byKey = catalog.stream()
    .collect(Collectors.toUnmodifiableMap(
        r -> new RefKey(r.tenant(), r.sku()),
        r -> r
    ));
```

`Collectors.toUnmodifiableMap` rejects null keys/values and **throws `IllegalStateException` on duplicate keys without a merge function**. In an N:1 Catalog contract, failing is often **better** than a merge function picking “latest” without versions or tie-breakers. For N:M, switch to `Map<Key,List<Reference>>`, retaining all matches.

## 9. Full Java 17 Example: Immutable Snapshots Across normalize → enrich → aggregate

The following example fits in a single **`ImmutablePipelineDemo.java`** file and runs on Java 17. Data has three orders across two tenants, an N:1 Catalog by `(tenantId,sku)`, two hour windows, and three grouped outputs. Every boundary passes immutable records + `List.copyOf`/`Map.copyOf`, while the aggregation stage uses a **local** `HashMap` for efficient accumulation.

Contracts:

1. **RawOrder** belongs to a source snapshot; `sourceSnapshotId` is stable across retries.
2. **Normalize** produces new `CanonicalOrder`s, validates/deduplicates `eventId` within the batch, and normalizes `sku` under `Locale.ROOT`.
3. **Enrich** looks up the immutable N:1 `CatalogSnapshot` and **fails** on missing references; this lesson chooses failing on missing references, while production may use a reject branch or LEFT JOIN.
4. **Aggregate** groups by tenant, category, and UTC hour window; uses `Math.multiplyExact` and `Math.addExact` for money.
5. **Publish** receives `AggregationSnapshot` with input/reference provenance; real sinks also require idempotency, versioning, and checkpoints.

### 9.1. Standalone Runnable Code

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ImmutablePipelineDemo {
    private ImmutablePipelineDemo() {}

    record RawOrder(
        String eventId, String tenantId, String sku,
        long units, long unitPriceCents, Instant eventTime
    ) {
        RawOrder {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(eventTime, "eventTime");
            if (eventId.isBlank() || tenantId.isBlank()
                    || sku.isBlank() || units <= 0
                    || unitPriceCents < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record JoinKey(String tenantId, String sku) {
        JoinKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Invalid join key");
            }
        }
    }

    record CanonicalOrder(
        String eventId, JoinKey key, long units,
        long unitPriceCents, Instant eventTime
    ) {}

    record EnrichedOrder(CanonicalOrder order, String category) {}

    record GroupKey(
        String tenantId, String category,
        Instant windowStart, Instant windowEnd
    ) {}

    record Totals(long eventCount, long totalCents) {}

    record StageBatch<T>(
        String sourceSnapshotId, String transformVersion, List<T> rows
    ) {
        StageBatch {
            Objects.requireNonNull(sourceSnapshotId, "sourceSnapshotId");
            Objects.requireNonNull(transformVersion, "transformVersion");
            rows = List.copyOf(rows); // Defensive snapshot at boundary.
        }
    }

    record CatalogSnapshot(
        String referenceSnapshotId, Map<JoinKey, String> categories
    ) {
        CatalogSnapshot {
            Objects.requireNonNull(referenceSnapshotId);
            categories = Map.copyOf(categories);
        }
    }

    record AggregationSnapshot(
        String sourceSnapshotId, String transformVersion,
        String referenceSnapshotId, Map<GroupKey, Totals> totals
    ) {
        AggregationSnapshot {
            Objects.requireNonNull(sourceSnapshotId);
            Objects.requireNonNull(transformVersion);
            Objects.requireNonNull(referenceSnapshotId);
            totals = Map.copyOf(totals);
        }
    }

    static StageBatch<CanonicalOrder> normalize(
            StageBatch<RawOrder> input) {
        Set<String> seen = new HashSet<>();
        List<CanonicalOrder> normalized = new ArrayList<>();

        for (RawOrder raw : input.rows()) {
            // Dedup by eventId within THIS batch, not by amount.
            if (!seen.add(raw.eventId())) {
                throw new IllegalStateException(
                    "Duplicate eventId: " + raw.eventId()
                );
            }
            JoinKey key = new JoinKey(
                raw.tenantId().strip(),
                raw.sku().strip().toUpperCase(Locale.ROOT)
            );
            normalized.add(new CanonicalOrder(
                raw.eventId(), key,
                raw.units(), raw.unitPriceCents(), raw.eventTime()
            ));
        }
        return new StageBatch<>(
            input.sourceSnapshotId(),
            input.transformVersion(),
            normalized
        );
    }

    static StageBatch<EnrichedOrder> enrich(
            StageBatch<CanonicalOrder> canonical,
            CatalogSnapshot reference) {
        List<EnrichedOrder> enriched = canonical.rows().stream()
            .map(row -> {
                String category = reference.categories().get(row.key());
                if (category == null) {
                    throw new IllegalStateException(
                        "Missing catalog key: " + row.key()
                    );
                }
                return new EnrichedOrder(row, category);
            })
            .toList(); // Unmodifiable list, record elements.

        return new StageBatch<>(
            canonical.sourceSnapshotId(),
            canonical.transformVersion(),
            enriched
        );
    }

    static AggregationSnapshot aggregate(
            StageBatch<EnrichedOrder> rows,
            CatalogSnapshot reference) {
        Map<GroupKey, Totals> acc = new HashMap<>();
        for (EnrichedOrder enriched : rows.rows()) {
            CanonicalOrder order = enriched.order();
            Instant start =
                order.eventTime().truncatedTo(ChronoUnit.HOURS);
            GroupKey key = new GroupKey(
                order.key().tenantId(),
                enriched.category(),
                start, start.plus(1, ChronoUnit.HOURS)
            );
            long amount = Math.multiplyExact(
                order.units(), order.unitPriceCents()
            );
            acc.merge(
                key, new Totals(1L, amount),
                (left, right) -> new Totals(
                    Math.addExact(
                        left.eventCount(), right.eventCount()
                    ),
                    Math.addExact(
                        left.totalCents(), right.totalCents()
                    )
                )
            );
        }
        // Do not hand mutable acc to receiver.
        return new AggregationSnapshot(
            rows.sourceSnapshotId(), rows.transformVersion(),
            reference.referenceSnapshotId(), acc
        );
    }

    public static void main(String[] args) {
        Instant at = Instant.parse("2026-11-28T10:15:00Z");
        List<RawOrder> mutableInput = new ArrayList<>(List.of(
            new RawOrder("e1", "T1", " sku-a ", 2, 500, at),
            new RawOrder("e2", "T1", "SKU-B", 1, 2000, at),
            new RawOrder("e3", "T2", "SKU-A", 3, 100, at)
        ));
        StageBatch<RawOrder> input = new StageBatch<>(
            "source-S1", "transform-v1", mutableInput
        );

        Map<JoinKey, String> mutableCatalog = new HashMap<>();
        mutableCatalog.put(new JoinKey("T1", "SKU-A"), "BOOK");
        mutableCatalog.put(new JoinKey("T1", "SKU-B"), "OFFICE");
        mutableCatalog.put(new JoinKey("T2", "SKU-A"), "DEVICE");
        CatalogSnapshot catalog =
            new CatalogSnapshot("catalog-v1", mutableCatalog);

        // Source mutates AFTER handoff.
        mutableInput.clear();
        mutableCatalog.clear();

        if (input.rows().size() != 3
                || catalog.categories().size() != 3) {
            throw new AssertionError("Input alias leaked");
        }
        StageBatch<CanonicalOrder> canonical = normalize(input);
        StageBatch<EnrichedOrder> enriched = enrich(canonical, catalog);

        ExecutorService workers = Executors.newFixedThreadPool(2);
        AggregationSnapshot result;
        try {
            // Data shared across executor cannot be mutated by producer.
            result = CompletableFuture.supplyAsync(
                () -> aggregate(enriched, catalog), workers
            ).join();
        } finally {
            workers.shutdown();
        }

        Instant start = at.truncatedTo(ChronoUnit.HOURS);
        Totals books = result.totals().get(
            new GroupKey("T1", "BOOK", start,
                         start.plus(1, ChronoUnit.HOURS))
        );
        Totals office = result.totals().get(
            new GroupKey("T1", "OFFICE", start,
                         start.plus(1, ChronoUnit.HOURS))
        );
        Totals device = result.totals().get(
            new GroupKey("T2", "DEVICE", start,
                         start.plus(1, ChronoUnit.HOURS))
        );

        if (result.totals().size() != 3
                || !books.equals(new Totals(1, 1000))
                || !office.equals(new Totals(1, 2000))
                || !device.equals(new Totals(1, 300))
                || !result.referenceSnapshotId().equals("catalog-v1")) {
            throw new AssertionError("Incorrect pipeline output");
        }

        try {
            result.totals().clear();
            throw new AssertionError("Result should be immutable");
        } catch (UnsupportedOperationException expected) {
            // Result map forbids structural modification.
        }
        System.out.println("3 immutable groups, total=3300 cents.");
    }
}
```

### 9.2. Why Are These Immutable Boundaries?

| Stage | Internally Used Mutable Data | Frozen Data at Handoff |
|---|---|---|
| Source | `mutableInput` | `StageBatch<RawOrder>` via `List.copyOf` |
| Reference loader | `mutableCatalog` | `CatalogSnapshot` via `Map.copyOf` |
| Normalize | `HashSet` checking duplicates, `ArrayList` building output | `StageBatch<CanonicalOrder>` |
| Enrich | Local `Stream` + lookup | `StageBatch<EnrichedOrder>` |
| Aggregate | Local `HashMap<GroupKey,Totals>` | `AggregationSnapshot` via `Map.copyOf` |
| Async executor | Thread pool receives references to snapshots | Objects cannot be mutated by producer after submit |

Every row in the example is a record made solely of `String`, `long`, `Instant`, or nested records holding immutable values. There are no `byte[]`, `Date`, mutable lists inside records, or references to mutable state. Thus **shallow collection copies suffice for this specific value-object structure**.

Conversely, if `RawOrder` contained `Map<String,Object> attributes` holding mutable objects, `List.copyOf` in `StageBatch` **would no longer suffice**. You must convert attributes into a typed immutable schema and defensive-copy nested branches before the boundary.

### 9.3. What the Example Does Not Prove

- No durable snapshot/checkpoint or network serialization; `List.copyOf` is purely an in-Java-heap object contract.
- No idempotent sink/transaction; `AggregationSnapshot` can be written twice on source replay unless the sink enforces stable result keys/output versions.
- `HashSet` catches duplicates only **within the batch**, not replays of the same eventId in another batch.
- No late events, CDC UPDATE/DELETE, sliding/session windows, or out-of-order revisions; real applications need keyed state, watermarks/timers, and retraction/version guards.
- Missing catalog is an **error** in this problem, not the only option: a LEFT JOIN can emit unmatched rows with a dedicated status.
- No backpressure or spilling; input is small and fits in RAM. Large datasets need chunking, bounded buffers, and appropriate stream processing.

### 9.4. Why Not Make Every Stage Perform Single-Element Immutable Updates?

If each event appends via `List.copyOf(old + new)`, each copy costs O(n), producing O(n²) total cost over n events in naive implementations. The example chooses **an exclusive mutable accumulator within one stage**, then snapshots **once at the batch/window boundary**. This balances clarity and performance.

## 10. Freeze at the Right Moment: Before Async Handoff

A counterexample with an asynchronous task:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

List<String> work = new ArrayList<>(List.of("E1"));
var future = CompletableFuture.supplyAsync(() -> work.size());
work.add("E2");
// future may read 1 or 2; ArrayList is shared without synchronization.
```

`future.join()` is **non-deterministic** for business logic: the task can run before or after the edit, and unsynchronized concurrent read/write on `ArrayList` creates a data race.

Freeze the snapshot **before** submitting:

```java
List<String> immutableWork = List.copyOf(work);
var safeFuture = CompletableFuture.supplyAsync(
    () -> immutableWork.size()
);
work.add("E3");
int size = safeFuture.join(); // Equals size when snapshot was created.
```

Because `immutableWork` holds only immutable `String`s, another thread cannot alter snapshot contents via aliases. Sharing `List<MutableRecord>`, however, remains unsafe; freeze **elements** beforehand.

### Safe Publication and the Java Memory Model

In Java, using an immutable structure **does not replace** safely handing off references across threads. Use `ExecutorService.submit`/`execute`, `BlockingQueue.put/take`, `CompletableFuture`, `volatile`, or synchronization adhering to the **happens-before** contract of the chosen primitive.

- Build the object/collection snapshot completely, then submit the task; actions prior to `ExecutorService.submit` become visible to the task per `ExecutorService` memory-consistency guarantees.
- Never publish an incomplete buffer reference into a shared plain field polled by another thread without synchronization; `final` fields have special JMM semantics, yet do not constitute a complete handoff protocol for arbitrary state.
- After submitting an immutable snapshot, the producer **must never mutate any mutable object still referenced by that snapshot**.
- Never treat `Collections.synchronizedList` as a deep immutable snapshot: it synchronizes individual wrapper calls, while backing values remain mutable and iteration requires external synchronization.
- For mutable keyed state, use a single-writer owner, locking, or atomic `ConcurrentHashMap.compute`, then **copy to immutable output** before sharing widely.

### Boundary Between Two Threads vs. Between Two Machines

`List.copyOf` builds in-JVM objects. Across a network, data is serialized to bytes; the receiver must deserialize, validate schema, and build **new immutable objects** for its own boundary. Not mutating local objects on one thread **does not** guarantee a network request arrives once, in order, or with consistent checkpoints.

## 11. Internal Mutable Accumulator, External Immutable Result

An aggregation stage may update state millions of times. Forcing a fresh `Map.copyOf` after **every event** wastes time and memory needlessly. The typical design is:

```text
Operator ownership (single-writer or lock-coordinated)
    |
    +-- mutable map/keyed state
    +-- process events 1,2,3,... within one boundary
    +-- verify count/sum/dedup/version
    |
    +--> freeze immutable result snapshot vN
           |
           +--> publish to sink
           +--> handoff to another thread
           +--> serialize checkpoint/output
    |
    +-- continue processing events -> state vN+1
         snapshot vN must remain intact
```

Example:

```java
import java.util.HashMap;
import java.util.Map;

record Stats(long count, long cents) {}

Map<String, Stats> working = new HashMap<>();
working.merge("BOOK", new Stats(1, 1000),
    (a, b) -> new Stats(
        Math.addExact(a.count(), b.count()),
        Math.addExact(a.cents(), b.cents())
    ));

Map<String, Stats> version1 = Map.copyOf(working);
working.merge("BOOK", new Stats(1, 2000),
    (a, b) -> new Stats(
        Math.addExact(a.count(), b.count()),
        Math.addExact(a.cents(), b.cents())
    ));
Map<String, Stats> version2 = Map.copyOf(working);

if (!version1.get("BOOK").equals(new Stats(1, 1000))
        || !version2.get("BOOK").equals(new Stats(2, 3000))) {
    throw new AssertionError("Published snapshot was modified");
}
```

This snippet is safe because `Stats` is an immutable record; replacing the value with `LongAdder` or a mutable accumulator and calling `Map.copyOf(working)` would leave **both maps pointing to the same incrementing accumulator**. Always **convert mutable counters into immutable `Stats` snapshots** before publishing.

### Consistency Across Multiple Keys

If a worker owns a `HashMap` and a second thread calls `Map.copyOf` while the worker updates, copying **does not create a consistent snapshot**: it risks races, exceptions, or mixed state. Take snapshots:

- Inside the **same owner thread** at a clean processing boundary;
- Or while holding a suitable lock/read-write lock;
- Or via runtime-guaranteed state-backend snapshot/COW mechanisms;
- Or via immutable persistent state / atomic root reference when properly designed.

**Never call `Map.copyOf` from a side thread and assume it captures an atomic snapshot of a concurrently mutated map.**

### A Snapshot Is a Version, Not “Freeze All Changes Forever”

A streaming pipeline may emit immutable outputs v1, v2, v3 for the same window as late events arrive. Immutability means **v1 never changes once emitted**, not that **v2 cannot be emitted later**. Sinks use result key + version to determine the active version—never sum v1, v2, and v3 as three separate payouts.

## 12. List or Map? Choose by Processing Operation and Contract

Do not convert every collection to a `Set` to “dedup” or a `Map` for “fast lookup.” Choose the **business model** first:

| Requirement | Internal Collection | Boundary Snapshot | Risks to Consider |
|---|---|---|---|
| Preserve event order in batch | `ArrayList<Event>` | `List.copyOf` | Immutable elements, stable encounter order |
| Lookup N:1 reference | `HashMap<JoinKey,Ref>` | `Map.copyOf` | Detect duplicate keys, right tenant/version |
| N:M join | `Map<Key,ArrayList<Ref>>` | `Map<Key,List<Ref>>` freezing each list | Do not drop valid matches |
| Dedup event IDs | `HashSet<EventId>` | `Set.copyOf` if state must be published | Set tracks identity only, not duplicate counts |
| Group by window | `Map<GroupKey,MutableStats>` | Immutable `Map<GroupKey,Stats>` | Freeze snapshot at right watermark/version |
| Sorted report | `TreeMap<Key,Result>` | Immutable sorted sequence or guarded ordered view | `Map.copyOf` drops order |
| Pending join | `Map<Key,Deque<Pending>>` | Deep immutable pending snapshot | Never drop events, times, or versions |
| Top-K | `PriorityQueue<Candidate>` | `List.copyOf` after comparator sort | Queue iteration is not sorted output |
| Per-key latest CDC | `HashMap<EntityKey,VersionedEntity>` | `Map.copyOf` with immutable values | Revision guards and tombstones |
| Multi-value mapping | `Map<Key, List<Value>>` | Nested immutable map/list | Mutable elements remain dangerous |

### A `HashMap` Does Not Become Immutable Just Because a Public API Returns `Map`

A method with return type `Map<K,V>` can return a reference to an internal `HashMap`:

```java
final class UnsafeCatalog {
    private final Map<String, String> rows = new HashMap<>();
    Map<String, String> export() { return rows; } // Leaks mutable state.
}
```

Returning `Map<String,String>` does not stop callers from calling `put/clear`. Two proper approaches depending on contract:

```java
final class CatalogStore {
    private final Map<String, String> working = new HashMap<>();

    synchronized void put(String key, String value) {
        working.put(key, value);
    }

    synchronized Map<String, String> snapshot() {
        return Map.copyOf(working);
    }
}
```

Here `synchronized` prevents concurrent `put` and `snapshot` **within the same store**; `String` values are immutable. Yet another callback receiving `working` directly or mutating outside the lock breaks that guarantee. In production, rely on explicit ownership protocols and snapshot versions rather than isolated `synchronized` methods.

### Avoid Converting Event Streams into `Set` When Duplicates Carry Meaning

Two records sharing `amount=1000` with different eventIds are two valid transactions. Two deliveries sharing `eventId` are duplicate deliveries that may need deduplication. Converting `List<Order>` into `Set<Order>` relies on whole-record `equals/hashCode`, which may **not match business event identity**.

Deduplication contracts must separate:

- **Delivery identity** or source position;
- **Business event identity**;
- **Entity ID/revision**;
- **Content equality**.

Collection immutability keeps received data intact; it does not decide which records are business duplicates.

## 13. Incremental and CDC: Create New Versions, Never Mutate Published Ones

Suppose a customer state projection holds:

```text
entity=KH01, revision=5, tier=STANDARD
entity=KH02, revision=2, tier=GOLD
```

When a CDC update advances `KH01` to revision 6, never take the mutable `Customer` object from snapshot v5 and mutate `tier` directly. Doing so silently corrupts **snapshot v5** inside caches/reports.

### Immutable After-Image with Revision Guard

```java
import java.util.HashMap;
import java.util.Map;

record CustomerState(long revision, String tier, boolean deleted) {}

Map<String, CustomerState> current = new HashMap<>();
current.put("KH01", new CustomerState(5, "STANDARD", false));

Map<String, CustomerState> snapshotV5 = Map.copyOf(current);

CustomerState incoming = new CustomerState(6, "GOLD", false);
current.compute("KH01", (key, old) -> {
    if (old != null && incoming.revision() <= old.revision()) {
        // Example does not overwrite same revision with different payload.
        return old;
    }
    return incoming;
});
Map<String, CustomerState> snapshotV6 = Map.copyOf(current);

if (!snapshotV5.get("KH01").tier().equals("STANDARD")
        || !snapshotV6.get("KH01").tier().equals("GOLD")) {
    throw new AssertionError("Historical version was changed");
}
```

**This is only a local example** of snapshotting. Real CDC requires explicit checks for:

1. **Same revision + same event/payload** ⇒ replay creates no new effect.
2. **Same revision + different payload** ⇒ CONFLICT, never silently skip.
3. **Lower revision** ⇒ stale, never overwrite backward.
4. **Higher revision with missing patch sequence** ⇒ may need gap detection/replay.
5. **DELETE/tombstone** ⇒ maintain revision fence so old UPSERTs cannot resurrect the entity.

Calling `Map.copyOf(current)` before the consumer checkpoints/commits the sink captures an in-RAM version that **is not yet durable**; coordinate snapshots/commits with source offsets and outputs.

### When the Group Key Changes

An entity moving from category BOOK to MEDIA and amount from 1,000 to 1,500 cents requires:

```text
old contribution: BOOK  +1000
new contribution: MEDIA +1500

atomic transition or idempotent effect ledger:
  BOOK  -1000
  MEDIA +1500
  entity revision -> 6
```

Two `Map.copyOf` snapshots before/after the move stop **consumers from seeing mutated objects**, yet **do not provide atomicity across two groups or sinks**. Guarantee the contribution transfer and state versioning via transactions, keyed state checkpoints, or outboxes per runtime. Immutability supports replay/diffing; it does not replace transactions.

## 14. Streaming: Event-Time Windows and Immutable Result Emissions

A streaming operator can hold `HashMap<WindowKey,MutableAccumulator>` and process events continuously. Only at emission boundaries **INITIAL**, **UPDATE**, **FINAL** does it snapshot:

```text
Input events            Window state                 Emitted immutable result
e1 at 10:01 --------> count=1,total=1000
e2 at 10:04 --------> count=2,total=3000
watermark 10:05 ------------------------------------> v1 INITIAL  (2,3000)
late e3 at 10:03 ---> count=3,total=4000
watermark 10:06 ------------------------------------> v2 UPDATE   (3,4000)
watermark 10:07 ------------------------------------> v3 FINAL    (3,4000)
```

Already-emitted v1 **must remain (2,3000)** while the operator updates internal state to (3,4000). If v1 held a reference to `MutableAccumulator`, the sink serializing v1 might observe 3/4000 and emit the wrong version.

### Value Objects for Window Results

```java
import java.time.Instant;
import java.util.Map;

record WindowKey(
    String tenantId, String group,
    Instant startInclusive, Instant endExclusive
) {}

record WindowResult(
    long resultVersion, long eventCount,
    long totalCents, boolean isFinal
) {}

record WindowPublication(
    String sourceSnapshotId,
    String transformVersion,
    Map<WindowKey, WindowResult> values
) {
    WindowPublication {
        values = Map.copyOf(values);
    }
}
```

`WindowPublication` uses `Map.copyOf` to guard map structure; `WindowKey` and `WindowResult` are records with immutable fields. A triggered window can still receive subsequent updates; each update must construct a **new `WindowResult` with a higher version**. When writing to the sink, use `(tenant,group,start,end)` as the result key and `resultVersion` as the version guard; **never sum v1, v2, and v3 together**.

### Allowed Lateness Is a Contract, Not an Arbitrary Map Eviction Timer

When watermarks/allowed lateness permit corrections, the operator must retain state or recomputation info until the proper cutoff. Beyond cutoff, route to late/rejected/backfill paths. Collection immutability does not say **when state can be evicted**; that belongs to business time policies.

### Separate Checkpoint State from Output Snapshots

An **immutable emitted result** for the sink and **checkpointed keyed state** serve different goals:

- Output snapshots need stable version/payload for idempotent publish/retry.
- Checkpoints need consistent state + source offsets + watermarks/timers + dedup/revision markers.
- If the operator crashes after the sink writes v2 but before checkpointing, v2 may be re-emitted; the sink must enforce idempotency/versioning.
- If checkpoints advance before v2 output is safely stored, corrections can be lost.

Never treat `Map.copyOf` as a durable checkpoint: it is only an in-heap Java snapshot.

## 15. Join/Enrichment: Reference Snapshots and Input Snapshots Must Align

A join stage typically takes two inputs:

```text
Order batch (source-S1) --------+
                               |-- enrich --> output
Catalog reference (catalog-v3)-+
```

If the Catalog updates while the join executes, copying immutable input orders **is not enough**. The stage needs an **identified immutable reference snapshot**. If worker A reads Catalog v3 and worker B reads Catalog v4 on the same batch, outputs vary by worker even for identical facts.

### Wrapping a Catalog with Its Snapshot ID

```java
import java.util.Map;
import java.util.Objects;

record CatalogVersion(
    String version, Map<JoinKey, String> categoryByKey
) {
    CatalogVersion {
        Objects.requireNonNull(version);
        categoryByKey = Map.copyOf(categoryByKey);
    }
}
```

This snippet assumes `JoinKey` is defined in the lesson or enclosing class; `JoinKey` must be immutable using the same tenant/namespace on both sides. A snapshot ID **does not automatically verify content**; distributed systems also need checksums, schema/transform versions, and consistent snapshot load/activation protocols.

### Never “Freeze” a Table with Wrong Cardinality

If a catalog is contracted N:1 yet two rows share `(tenant,sku)`, calling `Collectors.toMap` with a merge function picking “last” by arbitrary encounter order **does not make the data right**. Fail/quarantine per data contract or apply explicit version/effective-time tie-breaking.

For N:M joins, group values into `List<Reference>`, freeze each list, and keep **row identities** instead of forcing into a single-valued map. Immutability makes outputs reproducible, yet does not replace checking join fan-out, skew, and counts/bytes.

### Broadcast Joins and Mutable References

A broadcast hash index across workers can share immutable copies:

- Every worker receives **the same version/hash** of the reference.
- Each worker builds/freezes its index at boundaries; never use a live mutable map refreshing mid-flight.
- When reference shifts v3→v4, construct a new snapshot and perform **atomic activation** per epoch/barrier.
- Events requiring as-of v3 joins still use v3 per event-time policy, never dragged onto v4 simply because a cached reference flipped.

If references contain customer/tenant-specific fields, broadcasting snapshots must also respect access controls and data privacy; immutable does not mean privacy-safe.

## 16. Batch and Incremental: Input Snapshots Differ from Progress Checkpoints

In finite batches, a stage can receive a snapshotted `List<CanonicalOrder>` and process chunks. Yet a chunk may **finish computing in RAM** before **durably writing output**. Thus three other layers of “immutability” exist:

| Component | Required Proof | Is `List.copyOf` Alone Enough? |
|---|---|---|
| Input stage not mutated | Immutable elements + snapshot + safe handoff | May suffice within one JVM |
| Durable intermediate artifact | Committed serialization/manifest/checksum/version | No |
| Once-effective sink output | Stable result key, idempotency/transaction, receipt | No |
| Source progress/chunk checkpoint | Persisted offset/range after required obligations | No |

Example:

```text
Source snapshot S1, chunk [100,200)
   |
   v
Canonical StageBatch (immutable in RAM)
   |
   v
Enriched StageBatch (immutable, reference catalog-v3)
   |
   v
Output staging (with manifest/checksum)
   |
   v
Sink commits result (stable runId/chunkId/version)
   |
   v
Checkpoint nextOffset=200
```

If a worker dies after sink commit before checkpointing, chunk `[100,200)` will be re-read; immutable collections ensure **identical input recreates identical values**, while **the sink must prevent duplicate writes**. If the checkpoint advances before the sink and the worker dies, data is lost. Never mark a chunk “DONE” just because `Stream.toList()` returned.

### A Batch Needs Coverage, Not Just Immutable Snapshots

Suppose chunks stand at:

```text
[0,100)   DONE
[100,200) RUNNING
[200,300) DONE
[300,400) DONE
```

Each chunk holding `List.copyOf` does not prove `[100,400)` is complete. To advance a sequential checkpoint, the **contiguous frontier** reaches only 100. For multi-part output snapshots, manifests must verify all mandatory parts; never treat `maxCompletedOffset=400` as proof of zero gaps.

### Changing Source/Reference Snapshots Between Replays

If a chunk replays with the same `chunkId` while Catalog shifted from v3 to v4, enrichment can emit different output. An immutable snapshot locks the version **within one attempt**, yet the system must pin reference versions **across attempts** or explicitly launch a new run/correction. If the same output key yields a different payload, report a conflict/version change per contract rather than silently overwriting.

## 17. Distributed Processing: Immutable Payloads and Data Transport Protocols

When worker A sends stage output to worker B:

```text
Worker A                            Worker B
  Immutable StageBatch
       |
  serialize(schema v3)
       |
       +--- network message -------> deserialize + validate
                                      |
                                      v
                                 immutable records
                                      |
                                      v
                                 keyed state / sink
```

What Java collection snapshots **do not guarantee by themselves**:

1. **No dropped/duplicated messages:** networks/brokers can retry, redeliver, or lose unacked messages.
2. **No reordering:** event-time or entity revision order can differ from arrival order; `List.copyOf` does not sort.
3. **No schema/serialization errors:** records adding fields or changing currency units require version validation.
4. **No single owner:** two workers may process the same key during rescales/split-brains; epochs/fencing/state ownership are needed.
5. **No cluster-wide atomic snapshot:** `Map.copyOf` on workers A and B at different instants does not yield a consistent cluster snapshot.
6. **No backpressure:** producers can still build snapshots faster than consumers drain them, swelling queues/heap.

### Freeze Before Serializing and Preserve Source Provenance

For a transport message:

```text
StageMessage {
  messageId
  sourceSnapshotId
  sourcePartition
  sourceOffsetRange
  schemaVersion
  transformVersion
  referenceSnapshotId
  ownerEpoch
  payloadChecksum
  payloadRows[immutable values]
}
```

The receiver deserializes into immutable stage objects, validating required fields, nulls, units, and versions. Stable `messageId` deduplicates redeliveries; `ownerEpoch` stops stale writers if sinks enforce it; `sourceOffsetRange` tracks progress. Metadata alone **is insufficient** without matching transactions, acks, and retention.

### Never Use Map Iteration Order as a Protocol

Serializing `Map.copyOf` by iterating entries in an unguaranteed order can cause two workers to emit different byte streams for **identical logical data**. A deterministic approach:

```java
import java.util.Comparator;
import java.util.Map;

record Key(String tenant, String category) {}
Map<Key, Long> totals = Map.of(
    new Key("T1", "BOOK"), 1000L,
    new Key("T2", "DEVICE"), 300L
);

var sortedEntries = totals.entrySet().stream()
    .sorted(Comparator
        .comparing((Map.Entry<Key, Long> e) -> e.getKey().tenant())
        .thenComparing(e -> e.getKey().category()))
    .toList();
// Serializer can write sortedEntries in canonical format.
```

Serializers must also standardize encoding, numeric precision, null representation, timestamps/time zones, schema version, and escaping rules; sorting entries **solves only part** of determinism. When keys allow `null` fields, comparators need explicit null policies instead of risking NPEs.

## 18. Performance and Memory: Immutability Does Not Mean Copying Everything Forever

Snapshotting an n-element `List` copies structure at roughly linear cost in elements, while genuinely immutable elements can be **safely shared**. Deep-copying entire object graphs at every stage can cause:

- Higher CPU cost allocating and scanning millions of objects.
- Higher heap/GC and retention as multiple versions stay alive simultaneously.
- Higher serialization/network overhead if stages repackage huge payloads.
- Higher latency in windows/keyed state on hot keys.
- Larger checkpoints when snapshots are misused.

**Never solve this by exposing mutable backing lists to everyone.** Instead choose **snapshot boundaries with real business value**, rather than snapshotting on every individual row.

### Four Optimization Choices

| Scenario | Typically Appropriate Approach | Caveat |
|---|---|---|
| Medium-sized batches | Build locally mutable, then `List.copyOf` when finished | Must verify elements are immutable |
| High-volume streaming | Owned mutable keyed state; emit immutable value snapshots on trigger | Checkpoint/state consistency |
| Many large versioned snapshots | Immutable persistent data structures / structural sharing if suitable | Not built into standard Java Collections |
| Huge files/buffers | Bounded immutable chunks (count/bytes), durable staging/manifest | Never hold all chunks/futures in RAM |
| Reused reference lookups | Immutable `Map` pinned to catalog version | Cache eviction/retention and access control |
| Large groups | Local mutable accumulation/partial merge, then immutable result | Map merge must preserve math and overflow checks |

Persistent-collection libraries can provide structural sharing, yet **are unnecessary when simple Java 17 code suffices**. If adopting non-standard libraries, evaluate versioning, semantics, serialization, and memory footprint. Structural sharing is safe only when **no shared mutable child exists**.

### Copy-on-Write Is Not the Default for High-Throughput

`CopyOnWriteArrayList` copies its backing array on writes, suiting **read-heavy, write-rare** workloads (like handler/config lists). It is **unsuitable** by default for streams continuously appending hundreds of thousands of events due to per-mutation copy cost. Nor does it protect mutable elements inside.

### Quantitative Assessment

Suppose a batch holds `n=1,000,000` immutable records. If each stage calls `List.copyOf`, at least container structures and reference arrays must be managed while record objects may be reused. Retaining input alongside three snapshots simultaneously still incurs substantial memory overhead despite avoiding deep-copying records. Benchmarks should measure:

- Peak heap, allocation rate, GC pauses, and snapshot retention.
- Boundary copy/serialization time, CPU, and durable commit throughput.
- Queue bytes/age, backpressure, and in-flight snapshot count.
- Reference map size, join fan-out, and group cardinality.
- Checkpoint size/recovery time, not just in-RAM `map` speed.

In some cases `List.copyOf` **reuses an already-immutable list**; never estimate exact overhead as `n × 8 bytes` without measuring JVM object layouts, compressed references, and true lifetimes.

## 19. Nulls, Duplicates, Ordering, and Schema Must Be Resolved Before Freezing

An immutable snapshot is a **promise not to mutate later**, not a complete validation pass. Issues to resolve before or during freezing:

| Issue | Example | Explicit Policy |
|---|---|---|
| Null in List | Unparsed source record | Reject/null-safe model; `List.copyOf` forbids null |
| Null Map value | LEFT JOIN reference miss | Use `Optional`/result status or typed nullable row field; `Map.copyOf` forbids null values |
| Duplicate eventId | Broker redelivery | Enforce uniqueness by event identity; never silently shrink counts with `Set.copyOf` |
| Duplicate N:1 dimension key | Two Catalog rows sharing tenant+sku | Fail or tie-break by verified version |
| N:M Join | One fact matches many valid references | Keep list of matches; never force into single-value map |
| Record with mutable child | `record Row(byte[] data)` | Defensive deep copy or immutable wrapper |
| Mutable hash key | Mutating key after `HashMap.put` | Use immutable value keys |
| Source mutates mid-copy | Producer edits `ArrayList` concurrently | Copy within owner/synchronization, never under race |
| Unspecified order | `HashMap`, `Set.copyOf` | Canonical sort before serializing or use ordered snapshot |
| Mixed timezones | Skewed group windows | Use `Instant`/UTC and contracted windows |
| Inconsistent currency units | 100.0 dollars vs. 100 cents | Canonical units, precision, validation |
| Schema/version mismatch | Consumer reads new field under old schema | Versioned schema, explicit reject/migrate |

### Pattern for Expressing Missing Data

If a `category` field can miss in a LEFT JOIN, define a value object:

```java
import java.util.Objects;

sealed interface CategoryLookup
    permits FoundCategory, MissingCategory {}

record FoundCategory(String value) implements CategoryLookup {
    FoundCategory {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Empty category");
        }
    }
}
record MissingCategory(String reason) implements CategoryLookup {}
```

Each `EnrichedOrder` then holds a `CategoryLookup` instead of stuffing `null` into `Map.copyOf`. You can cleanly check FOUND/MISSING, route unmatched branches, and avoid accidentally turning missing lookups into a category named `"UNKNOWN"` when disallowed. In Java 17, sealed interfaces and records are standard features; class names here model stage values.

### Never Drop Bad Data Just to Make `List.copyOf` Succeed

`raw.stream().filter(Objects::nonNull).toList()` silently drops records if nulls represent **errors that must be counted and resolved**. Before filtering out, classify and persist rejected/quarantined rows per contract, advancing checkpoints only once error branches are safely handled. A “clean” snapshot achieved by silently discarding inputs is wrong output.

## 20. Testing Collection Boundaries: Aliases, Races, and Replays

A test that merely calls `snapshot.add` and expects `UnsupportedOperationException` **is insufficient**. You must prove **nobody can mutate values through an alias**, no nested-value leaks exist, and replaying from the same snapshot/version reconciles cleanly.

### Test Matrix

| Test | Execution | Expected |
|---|---|---|
| Unmodifiable view remains live | Wrap `ArrayList`, then mutate original | View sees changes; use only under live-view contract |
| List snapshot unchanged | `List.copyOf`, then `source.add/clear` | Snapshot retains original contents |
| Mutable element still leaks | `List.copyOf(List<MutableOrder>)`, mutate an order | Test exposes shallow snapshot |
| Immutable record | `List.copyOf(List<OrderAmount>)` | No path to mutate amount via alias |
| Record with nested list | Constructor without copy vs. with `List.copyOf` | Copied version stays unchanged when input list mutates |
| Map holding Lists | `Map.copyOf` with `ArrayList` values | Test catches mutation of nested list |
| Deep nested boundary | Freeze each list and immutable records | Mutations to source map/lists leave snapshot untouched |
| Array payload | Mutate input array and getter-returned array | Neither mutation affects snapshot |
| Null in factory | `List.of/copyOf` with null | Throws; pipeline enforces reject policy |
| Duplicate event ID | Two rows sharing eventId | Never silently dropped via `Set.copyOf` when auditing required |
| Duplicate N:1 catalog | Two rows sharing `JoinKey` | Fail or tie-break per contract; never arbitrary |
| Stream terminals | `toList`, `toUnmodifiableList`, `Collectors.toList` | Respect exact guarantees of each |
| Map ordering | `Map.copyOf(LinkedHashMap)` | Do not rely on iteration order; canonical serialization |
| Capture race | Producer mutates `HashMap` during snapshot | Requires owner/lock; never copy under race |
| Async handoff | Mutate source after `submit` | Snapshot keeps values when task reads |
| Window update | V1 INITIAL then v2 UPDATE | V1 unchanged; v2 reflects new state |
| CDC stale revision | Revision 6 before 5 | Never overwrites backward; old snapshot stays intact |
| Join reference refresh | Catalog v3→v4 mid-batch | Batch pins single version, never mixes |
| Retry same input snapshot | Recompute same source/reference/transform | Canonical content reconciles |
| Replay same event in another chunk | Different collection instances | Sink deduplicates business ID or reconciles cleanly |
| Hot keys & large groups | Heavy state/list values | Memory bounded; no OOM from per-event copying |
| Multi-worker rescale | Ownership shifts with pending state | Checkpoints/epochs/versions align; stale output blocked |

### Additional Tests for `ImmutablePipelineDemo`

You can place the following checks **inside `main` of `ImmutablePipelineDemo`**, where `input`, `catalog`, and `result` are in scope:

```java
// Source snapshot cannot be mutated via accessor.
try {
    input.rows().clear();
    throw new AssertionError("StageBatch leaked mutable rows");
} catch (UnsupportedOperationException expected) {
    // PASS.
}

// Reference snapshot forbids mutating key/value mappings.
try {
    catalog.categories().put(
        new JoinKey("T1", "SKU-A"), "WRONG"
    );
    throw new AssertionError("Reference snapshot changed");
} catch (UnsupportedOperationException expected) {
    // PASS.
}

// Recompute over the same snapshot/transform/reference.
AggregationSnapshot replay = aggregate(
    enrich(normalize(input), catalog), catalog
);
if (!result.equals(replay)) {
    throw new AssertionError("Same snapshots gave different values");
}
```

Both results `result.equals(replay)` compare by value because:

- `AggregationSnapshot` is a record whose `Map` compares equality by entry values independent of iteration order;
- `GroupKey` and `Totals` are immutable records with value-based equality;
- Source/reference/transform versions stayed identical;
- Integer aggregation via `Math.addExact` processes an identical set of events.

However, **in-RAM object equality does not replace** verifying checksums, serialization, backend commits, and source-range completeness. Furthermore, replacing integer math with floating-point addition lets parallel reduction order alter results due to non-associativity; define precision/tolerance and deterministic reduction accordingly.

### Concurrency Test Without `Thread.sleep`

To verify a stage **does not leak mutable aliases**, build a source, snapshot it, and use a `CountDownLatch` so a worker reads **after** the producer attempts to mutate the source. This test catches live-view aliasing bugs, though it does not prove concurrent mutations on a mutable source are thread-safe:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;

List<String> source = new ArrayList<>(List.of("E1"));
List<String> frozen = List.copyOf(source);
CountDownLatch go = new CountDownLatch(1);

var read = CompletableFuture.supplyAsync(() -> {
    try {
        go.await();
    } catch (InterruptedException error) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(error);
    }
    return frozen.size();
});

source.add("E2");
go.countDown();
if (read.join() != 1 || source.size() != 2) {
    throw new AssertionError("Immutable handoff failed");
}
```

Trying the same with `Collections.unmodifiableList(source)` yields size 2 (live view). Add stress tests with **multiple producers, multiple consumers, and nested-element mutations** to catch unfrozen aliases; for distributed processing, follow up with backend/serialization, restart, replay, and rescale tests.

## 21. Checklist for Choosing Immutable Collections at Stage Boundaries

1. **Where is the real boundary?** Same-owner internal method, cross-thread queue, inter-worker message, checkpoint, or sink?
2. **Who owns the backing collection?** After handoff, can any mutable reference on the producer still alter data?
3. **Unmodifiable view or immutable snapshot?** Should data reflect live changes or freeze point-in-time values?
4. **Does the collection hold nested mutable values?** `List<MutableRow>`, `Map<K,List<V>>`, arrays, `Date`, buffers, object graphs?
5. **Do constructors and getters** defensive-copy all mutable children completely?
6. **Are Record/JoinKey/GroupKey** genuinely immutable across nested fields with stable `equals/hashCode`?
7. **Does null handling** use typed results/validation rather than silently dropping records so `List.copyOf` runs?
8. **Does duplicate policy** verify event IDs, dimension keys, and join multiplicity rather than hiding bugs with `Set.copyOf`?
9. **Is output order required?** Are entries canonically sorted before checksums/serialization when determinism is needed?
10. **Does the Stream collector** guarantee unmodifiable output? Are you wrongly assuming `Collectors.toList` guarantees anything?
11. **Does internal mutable state** have clear ownership/synchronization? Are snapshots captured under owner/lock rather than mid-race?
12. **Are async handoffs** frozen before `submit` and safely published per the Java Memory Model?
13. **Are reference snapshots** versioned/tenant-scoped/schema-pinned throughout joins and replays?
14. **Do batch chunks** carry complete manifests/ranges and checkpoint only after outputs/reject branches are durable?
15. **Do streaming windows** emit immutable INITIAL/UPDATE/FINAL with result versions without mutating v1 as state advances to v2?
16. **Do CDC/entity updates** enforce revision guards, tombstones, before-images, and proper retractions?
17. **Do distributed messages** carry schema/transform/reference versions, checksums, and ownership epochs where needed?
18. **Are immutable snapshots vs. durable checkpoints** clearly separated? In-RAM objects do not survive crashes.
19. **Do idempotent outputs** enforce stable operation/result keys and handle retries/unknown commits beyond in-memory immutability?
20. **Are performance metrics measured** for heap/GC/copy time, queue bytes, hot keys, snapshot retention, and true commit throughput?
21. **Does backpressure** bound outstanding snapshots/chunks, avoiding copying/retaining entire datasets repeatedly?
22. **Do tests verify** aliasing, nested copies, array getters, nulls, duplicates, concurrent reads, replays, late events, rescales, and output correctness?

## 22. Conclusion

**Choosing immutable collections at stage boundaries** establishes a contract specifying **who may mutate data, when data is frozen, and which version is handed off**. In Java 17, `List.copyOf`, `Map.copyOf`, `Set.copyOf`, `List.of`, and `Stream.toList()` construct unmodifiable containers; however, **`Collections.unmodifiable*` is normally just a view**, and `copyOf` is a **shallow snapshot** that leaves mutable elements and nested containers exposed. Therefore use immutable value records, defensive copies, and multi-level freezing before publication.

In DATA_PROCESSING, the practical design is usually **single-owner mutable working state** to normalize, group, join, and update windows efficiently, followed by **immutable stage outputs** carrying snapshots, versions, and provenance for consumers, executors, sinks, or network serializers. Immutability prevents aliasing bugs and makes outputs reconcilable, yet **never supplies transactions, checkpoints, backpressure, idempotency, or distributed ownership by itself**. Combining sound collection boundaries with those protocols enables batch, streaming, and distributed pipelines to scale and recover **without silently mutating handed-off data or publishing inconsistent result versions**.
