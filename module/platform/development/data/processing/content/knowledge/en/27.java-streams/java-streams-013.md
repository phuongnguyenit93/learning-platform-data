# Result Contracts of Stream.toList and Collectors.toList

> **Chapter:** Java Stream  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joins, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, failures, and result reconciliation.

Suppose a Java 17 pipeline reads transactions, normalizes fields, filters `PAID` status, and produces a result list to pass to a customer-enrichment stage. A developer may pick between two very similar expressions:

```java
List<Sale> a = sales.stream()
    .filter(s -> s.status() == Status.PAID)
    .toList();

List<Sale> b = sales.stream()
    .filter(s -> s.status() == Status.PAID)
    .collect(Collectors.toList());
```

Both statements can produce lists containing **equal elements in the same order**, yet they do not share the same **mutability contract**. The list returned by `Stream.toList()` is **unmodifiable**: every mutator call on it throws `UnsupportedOperationException`. Meanwhile, `Collectors.toList()` makes **no guarantee** that the resulting list is mutable, nor does it guarantee its concrete implementation class, serializability, or thread safety; if a mutable `ArrayList` is required, request it explicitly via `Collectors.toCollection(ArrayList::new)` or an intentional defensive copy.

That distinction causes bugs during refactoring:

```java
// Before:
List<Sale> selected = sales.stream()
    .filter(this::isPaid)
    .collect(Collectors.toList());

// Downstream code appends an item:
selected.add(supplement);

// Refactoring assumed to be mere syntax shortening:
List<Sale> selected = sales.stream()
    .filter(this::isPaid)
    .toList();

// selected.add(supplement); // UnsupportedOperationException.
```

And it is not just `add`. Results may be returned from APIs, cached, shared across threads, serialized, sorted in place, or used as verification snapshots. Without understanding the contract, a developer can expose a list to unintended mutation, or conversely try to mutate a read-only list and break a downstream stage.

**Core rule:** Never pick a terminal operation by syntax brevity. Choose based on the **result contract**: whether the list may be structurally modified, whether its elements are immutable, whether encounter order is guaranteed, whether `null` is allowed, whether a concrete collection type is required, who owns the data, and whether state must persist across retries and checkpoints.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the contracts of `Stream.toList()` and `stream.collect(Collectors.toList())` and trace how both APIs evolved across Java versions.
2. Explain how an **unmodifiable list** differs from **immutable elements**, structural snapshots, and unmodifiable views over a backing list.
3. Choose `Collectors.toCollection(ArrayList::new)` when a mutable list of a concrete type is needed, and `Stream.toList()` when a read-only result is desired.
4. Compare `Collectors.toUnmodifiableList()`, `List.of(...)`, `List.copyOf(...)`, and `Collections.unmodifiableList(...)`, detailing `null` policies and copying behavior.
5. Understand encounter order, unordered/parallel streams, and the difference between **element order** and **task completion order**.
6. Spot false assumptions about runtime class names, serializability, object identity, synchronization, memory footprint, and performance.
7. Write self-contained Java 17 checks proving invariants: content, ordering, unmodifiability, nullable elements, shallow snapshots, and explicit mutable collectors.
8. Design `List<T>` APIs with clear ownership to prevent corruption across normalize, enrich, dedup, grouping, and join steps.
9. Place terminal materialization at proper boundaries in batch, streaming, and distributed pipelines without confusing in-RAM `toList` with sink commits or checkpoints.
10. Build regression suites for refactoring between the two APIs covering `add`, `sort`, `replaceAll`, `removeIf`, `null` inputs, parallel ordering, and replay.

## 2. Positioning Both APIs in Java Streams

A Java Stream is a **lazy** pipeline of element operations. `map`, `filter`, `flatMap`, `distinct`, and `sorted` are intermediate operations. `toList()` and `collect(...)` are **terminal operations**—they consume the pipeline to materialize a result.

```mermaid
flowchart LR
    A["Source: List / file chunk / query result"] --> B["filter: select records"]
    B --> C["map: normalize / project"]
    C --> D["distinct / sorted if needed"]
    D --> E{"Terminal operation"}
    E --> F["Stream.toList(): unmodifiable List"]
    E --> G["collect(Collectors.toList()): List, mutability unguaranteed"]
    E --> H["collect(toCollection(...)): requested collection type"]
```

A concrete example:

```java
List<String> input = List.of(" hcm ", "HN", " hcm ");

List<String> output = input.stream()
    .map(value -> value.strip().toUpperCase(Locale.ROOT))
    .distinct()
    .toList();
// ["HCM", "HN"]
```

Here `map` transforms values, `distinct` drops duplicates per `equals`, and `toList` materializes the result. There is **no** guarantee `output` is an `ArrayList`, and `output.add("DN")` is disallowed.

### Version Milestones to Know

| API | Java version | Key purpose/contract |
| --- | --- | --- |
| `Stream.collect(Collector)` with `Collectors.toList()` | Java 8+ | Collects into a `List`; mutability/type unguaranteed |
| `Collectors.toCollection(Supplier)` | Java 8+ | Lets caller supply the collection factory |
| `Collections.unmodifiableList(List)` | Pre-Stream API | Wraps an existing list in an unmodifiable **view** |
| `List.of(...)` | Java 9+ | Unmodifiable list, disallows `null` |
| `List.copyOf(Collection)` | Java 10+ | Unmodifiable list, disallows `null`, structural copy/snapshot per contract |
| `Collectors.toUnmodifiableList()` | Java 10+ | Unmodifiable list, rejects `null` elements |
| `Stream.toList()` | Java 16+ | Unmodifiable list preserving encounter order if present; may be value-based |

In this module targeting **Java 17**, `Stream.toList()` is available. If a project still compiles for Java 8 or Java 11, choose an API supported by the actual runtime/compiler target; do not blindly rewrite Java 11 code to `.toList()` expecting it to build.

**Terminology note:** `stream.toList()` is a method on object `Stream<T>`, not a promise that `IntStream`/`LongStream`/`DoubleStream` share a `List`-returning method. On primitive streams, use `boxed().toList()` when a boxed list is needed:

```java
List<Integer> numbers = IntStream.range(1, 4)
    .boxed()
    .toList();
// [1, 2, 3]
```

If you only need sum, count, or min/max, avoid unnecessary boxing and materialization: use primitive terminal reductions like `sum()` or `count()`.

## 3. Core Contract Comparison Table

| Property | `stream.toList()` | `stream.collect(Collectors.toList())` |
| --- | --- | --- |
| Terminal operation | Yes | Yes, via `collect` |
| Return type | `List<T>` | `List<T>` |
| Preserves encounter order if present | Yes | Yes, per collector contract on ordered streams |
| **List mutability** | **Unmodifiable**; mutators throw `UnsupportedOperationException` | **No guarantee** of mutable or unmodifiable |
| Can request `ArrayList`? | No | Not via `toList()` collector; use `toCollection(ArrayList::new)` |
| Concrete implementation class | Unguaranteed | Unguaranteed |
| Result serializability | Unguaranteed | Unguaranteed |
| Thread-safety of returned list | Not guaranteed thread-safe across object graphs | Thread-safety unguaranteed |
| Object identity | Result **may be value-based**; avoid `==`, identity hash/locking | Never treat accidental class/identity as a business contract |
| Needs a `Collector` argument? | No | Uses the collector built by `Collectors.toList()` |
| Time/memory complexity | Materializes N output items; depends on pipeline | Materializes N output items; depends on pipeline |
| Creates durable data/checkpoints? | No | No |
| Makes elements `T` immutable? | No | No |

Both can preserve **contents and encounter order** in a deterministic sequential pipeline. Yet **"equal contents" does not mean "drop-in interchangeable everywhere"**. If downstream calls `list.add`, `sort`, or casts to `ArrayList`, the two results are not compatible.

### Note on Current JDK Implementations

Many JDK versions happen to return a mutable `ArrayList` from `Collectors.toList()`. That is an **implementation detail**. Never document or build APIs assuming "`Collectors.toList()` always returns an `ArrayList` safe to mutate", because the contract promises no such thing.

Likewise, never rely on the internal class name of `Stream.toList()`'s return value or assume it is always a specific `ImmutableCollections` subtype. JDKs may swap implementations freely while honoring the contract.

## 4. `Stream.toList()`: What Does Unmodifiable Mean Exactly?

An **unmodifiable** list forbids structural or element-reference mutators on the list itself. On `Stream.toList()`, mutator calls fail with `UnsupportedOperationException`:

```java
List<String> regions = Stream.of("HCM", "HN").toList();

regions.add("DN");         // UnsupportedOperationException.
// regions.remove("HN");    // Also disallowed.
// regions.set(0, "DN");    // Also disallowed.
// regions.clear();         // Also disallowed.
```

These lines **do not run sequentially in one block** because the first `add` throws immediately. In tests, wrap each check in an assertion helper expecting `UnsupportedOperationException`.

### Disallowed Operations

| Operation | Reason |
| --- | --- |
| `list.add(element)` | Appends/inserts an element |
| `list.addAll(...)` | Bulk insertion |
| `list.remove(...)` / `removeIf(...)` | Removes elements |
| `list.set(index, value)` | Replaces element reference |
| `list.clear()` | Empties list |
| `list.replaceAll(fn)` | Replaces elements in place |
| `list.sort(comparator)` | Reorders list via mutation |
| `Collections.sort(list)` | Attempts in-place sort |
| `ListIterator.set/add/remove` | Mutates via iterator |

Do not assume mutators only fail when they actually change data. The `Stream.toList()` contract specifies that mutator calls throw `UnsupportedOperationException`; with other wrappers/unmodifiable collections, edge cases of default methods may have nuances. Whenever mutability is required, explicitly allocate a mutable collection rather than trusting no-op mutator edge behavior.

### Still-Valid Operations

```java
List<String> regions = Stream.of("HCM", "HN").toList();

int size = regions.size();              // 2
String first = regions.get(0);          // "HCM"
boolean found = regions.contains("HN"); // true

List<String> other = regions.stream()
    .filter(region -> region.startsWith("H"))
    .toList();                          // New unmodifiable List.
```

You can **read, iterate, filter, and derive new lists**. Unmodifiable does not block data processing; it only blocks **mutating that list instance directly**.

### Materialization Produces a Structurally Detached Read-Only Snapshot

Once `toList()` finishes, the result is not a live view backed by the source structure:

```java
List<String> source = new ArrayList<>();
source.add("HCM");

List<String> result = source.stream().toList();

source.add("HN");
// result still has only one element: "HCM".
```

This contrasts with `Collections.unmodifiableList(source)`, which reflects subsequent modifications made through the original `source` reference. Remember, however, that **this snapshot copies element references**, not deep copies of nested mutable objects.

## 5. `Collectors.toList()`: "No Mutability Guarantee" Is Itself a Contract

The Javadoc of `Collectors.toList()` deliberately gives **no guarantee** on:

- Concrete implementation class.
- Mutability of the returned list.
- Serializability of the returned list.
- Thread-safety of the returned list.

In code reviews:

> `collect(Collectors.toList())` expresses **collect elements into a `List`**. It does not express **I need a mutable `ArrayList`**.

### Why Does the Snippet Below Usually Run Yet Shouldn't Be Relied Upon?

```java
List<String> values = Stream.of("HCM", "HN")
    .collect(Collectors.toList());

// On many JDKs, values.add("DN") happens to work.
// Yet that is NOT an API guarantee of Collectors.toList().
values.add("DN");
```

This merely depicts a common accidental observation, not a portable contract. When guaranteed mutability is needed, replace it with `Collectors.toCollection(ArrayList::new)`.

### Without a Mutability Guarantee, Can It Still Serve Read-Only Callers?

Yes. `Collectors.toList()` works when you simply need **a result list** that downstream only reads without relying on concrete type or mutability. Still, on Java 16+ when read-only intent is desired and you want enforcement, `Stream.toList()` states that contract directly and strictly.

Never assume a collector's list is immutable just because **your current function never mutates it**. Passing that reference elsewhere lets recipients mutate it if the underlying JDK implementation allows it; define ownership explicitly at API boundaries.

## 6. When You Need Guaranteed Mutability: `Collectors.toCollection(ArrayList::new)`

If downstream genuinely needs `add`, `remove`, or in-place `sort`, specify the collection factory explicitly:

```java
ArrayList<String> editable = Stream.of("HCM", "HN")
    .collect(Collectors.toCollection(ArrayList::new));

editable.add("DN");
editable.remove("HN");
editable.sort(Comparator.naturalOrder());
// editable == ["DN", "HCM"]
```

`Collectors.toCollection(Supplier<C>)` lets you choose the collection factory. Passing `ArrayList::new` requests a fresh `ArrayList` per supplier contract, supporting every mutator `ArrayList` offers.

### Do You Specifically Need `ArrayList`?

If downstream wants any mutable `List` without needing the concrete class in the signature:

```java
List<String> editable = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));
```

Some cases pick `LinkedList` if needed, while uniqueness calls for `toCollection(LinkedHashSet::new)` returning a `Set` rather than a `List`. Never shoehorn a `Set` where an API expects a `List`.

### Creating a Mutable Copy from `toList()`

```java
List<String> readOnly = source.stream().toList();
List<String> editable = new ArrayList<>(readOnly);

editable.add("DN"); // Allowed.
```

This is completely valid when an upstream API returns a read-only list and one downstream stage needs a working copy. It pays an O(N) copy and extra allocation; if mutability is always required upfront with no intermediate read-only list needed, `toCollection(ArrayList::new)` directly is clearer.

### Never Leak an Internal Mutable Working List

A service building results in a working `ArrayList` before committing should publish a **read-only copy**:

```java
List<PublicRecord> published = new ArrayList<>(working)
    .stream()
    .toList();
```

Again, this snapshots **only `PublicRecord` references**. If `PublicRecord` itself is mutable, consumers can still mutate fields inside elements. When a truly immutable business snapshot is required, convert elements to immutable DTOs before publishing.

## 7. `Collectors.toUnmodifiableList()` and `List.copyOf(...)`

Close alternatives to `Stream.toList()` regarding list mutability:

```java
List<String> a = Stream.of("HCM", "HN")
    .collect(Collectors.toUnmodifiableList());

List<String> b = List.copyOf(
    List.of("HCM", "HN")
);

List<String> c = Stream.of("HCM", "HN")
    .toList();
```

All three produce unmodifiable lists. However, their **`null` element policies differ**, and you must not assume identical implementation classes or object identities.

| API | Unmodifiable? | Allows `null` elements? | Intended use |
| --- | --- | --- | --- |
| `Stream.toList()` | **Yes** | **Permitted** per Java 17 contract | Materialize stream as read-only list |
| `Collectors.toUnmodifiableList()` | **Yes** | **No**; throws `NullPointerException` | Materialize and forbid nulls |
| `List.of(...)` | **Yes** | **No** | Small/constant lists with no nulls |
| `List.copyOf(collection)` | **Yes** | **No** | Read-only copy from collection, rejecting nulls |
| `Collections.unmodifiableList(backing)` | Unmodifiable view | Depends on backing | Wrap an existing list; backing changes show through |
| `Collectors.toList()` | **Unguaranteed** | Do not rely on it for null validation | General `List` collection with no mutability promise |
| `toCollection(ArrayList::new)` | No, mutable | `ArrayList` accepts nulls | Editable working list |

**Never claim `Stream.toList()` and `Collectors.toUnmodifiableList()` are identical in all respects.** A stream containing `null` immediately disproves that in Java 17.

### Null Example in Java 17

```java
List<String> withNull = Stream.<String>of(
    "HCM", null, "HN"
).toList();

System.out.println(withNull.get(1)); // null
// withNull.add("DN"); // UnsupportedOperationException.

List<String> noNulls = Stream.of("HCM", "HN")
    .collect(Collectors.toUnmodifiableList());
// noNulls is valid and unmodifiable.
```

With `Stream.of("HCM", null, "HN").collect(Collectors.toUnmodifiableList())`, the collector throws `NullPointerException`. `List.copyOf(withNull)` likewise throws `NullPointerException`.

### "Permits Null" Does Not Mean Inputs Should Carry Nulls

In `DATA_PROCESSING`, a `null` may signify missing/invalid source data or a contractually allowed optional value. If a field such as `amount` is mandatory, **validate and classify upstream** rather than letting downstream collection choice decide. Never treat `Collectors.toUnmodifiableList()` throwing NPE as a complete data-quality pipeline—it records neither reason codes nor source positions.

```java
List<ValidationResult> decisions = input.stream()
    .map(this::validateAndClassify)
    .toList();
```

Here `validateAndClassify` should return a well-typed union (`Valid` / `Invalid(reason)`), never `null` to represent errors. `toList()` then yields read-only decision objects.

## 8. Unmodifiable Lists vs. Immutable Object Graphs

A list can forbid `set`/`add`/`remove` while holding references to mutable objects whose internal state can still change.

```java
final class MutableBox {
    String label;
    MutableBox(String label) {
        this.label = label;
    }
}

MutableBox box = new MutableBox("PENDING");

List<MutableBox> snapshot = Stream.of(box)
    .toList();

box.label = "COMMITTED";

System.out.println(snapshot.get(0).label);
// COMMITTED — the element is still the same mutable object.
```

Therefore, keep these distinct:

- **Unmodifiable collection:** structure and element references cannot be changed via the `List` API.
- **Immutable element:** object allows zero observable state changes after construction.
- **Deeply immutable snapshot:** both collection structure and all nested objects are contractually immutable.
- **Detached reference snapshot:** a newly allocated list container that may still share mutable element objects with the source.
- **Durable snapshot:** persisted in durable storage with version/checksum, recoverable across crashes.

`Stream.toList()` alone **never collapses these concepts into one**.

### Immutable DTOs in Java 17

Use `record`s with immutable components:

```java
record PublishedSale(
    String saleId,
    String region,
    String currency,
    BigDecimal amount
) {}
```

`String` and `BigDecimal` are immutable types, making this record well-suited for read-only publication. However, if a record holds a `List<MutableItem>`, immutability is only shallow. Apply defensive copies where appropriate:

```java
record Report(String id, List<String> tags) {
    Report {
        tags = List.copyOf(tags); // Also rejects null elements inside tags.
    }
}
```

If `tags` contained mutable elements, `List.copyOf` still wouldn't deep-copy them. Arrays, byte buffers, mutable dates, or nested maps need explicit copy/ownership strategies.

### Never Treat an Unmodifiable List as Anti-Tampering Verification

Returning a read-only list does not validate **schema, business IDs, source positions, or checksums**. Consumers can still receive business-invalid data or mutable fields. "Collection contract compliance" and "data contract compliance" are two independent checks.

## 9. View vs. Copy: `Collections.unmodifiableList` Differs Sharply from `toList`

`Collections.unmodifiableList(backing)` returns a read-only **view**, copying no backing structure. If another holder retains a reference to `backing` and modifies it, the view reflects those changes.

```java
List<String> backing = new ArrayList<>(
    List.of("HCM")
);

List<String> view =
    Collections.unmodifiableList(backing);

List<String> detached = backing.stream().toList();

backing.add("HN");

System.out.println(view);     // [HCM, HN]
System.out.println(detached); // [HCM]
```

Both `view.add(...)` and `detached.add(...)` throw, yet **their visibility of backing mutations differs**.

### Why Does This Matter for Concurrency?

If one thread writes to the mutable `backing` list while another reads `view`, `unmodifiableList` provides neither thread safety nor a consistent snapshot. Readers can observe mutations between consecutive reads.

When a structural snapshot is needed for reporting, construct a fresh list at a clear synchronization, transaction, or ownership boundary, and convert elements to immutable objects if indirect edits must also be impossible.

Never call `unmodifiableList` hoping to "freeze" an object that code keeps mutating through the original reference.

## 10. Element Order: Encounter Order and Parallel Streams

With an ordered source such as `List`, both list-materializing terminals preserve **encounter order** per contract:

```java
List<String> input =
    List.of("a", "b", "c", "d");

List<String> direct = input.stream()
    .map(String::toUpperCase)
    .toList();

List<String> collected = input.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

// Both direct and collected equal ["A", "B", "C", "D"].
```

### Does Parallel Execution Scramble Returned Order?

On an **ordered stream** such as `List.parallelStream()`, `toList()` preserves encounter order even though tasks run and complete out of order:

```java
List<Integer> ordered = IntStream.range(0, 100)
    .parallel()
    .boxed()
    .toList();

// ordered equals [0, 1, ..., 99].
```

Likewise, `collect(Collectors.toList())` on an ordered stream honors the collector's ordering semantics. However, **side-effect order** inside `parallel().forEach(...)` does not follow encounter order.

### Sources Without Encounter Order

For a `HashSet` or after `unordered()`, never expect a fixed list order:

```java
Set<String> set = new HashSet<>(
    List.of("HCM", "HN", "DN")
);

List<String> output = set.stream().toList();
// Contains all elements; never rely on a specific order.
```

`toList()` preserves encounter order **when the stream has one**; it **does not sort** elements automatically.

### Sorting Before Materialization

```java
List<String> sorted = set.stream()
    .sorted()
    .toList();
// ["DN", "HCM", "HN"].
```

When business logic needs reproducible ordering, place `sorted(comparator)` with proper tie-breakers upstream. Switching between `Collectors.toList()` and `Stream.toList()` does not invent ordering.

### `unordered()` + `limit` Can Change Which Items Are Selected

`list.parallelStream().unordered().limit(3).toList()` is not the way to take the exact first three source elements. Once encounter order is relaxed, the runtime may pick any three qualifying items. It may run faster on some workloads, yet it is non-equivalent whenever business rules demand a positional prefix.

## 11. Lazy Evaluation, Short-Circuiting, and Materialization Timing

Both APIs are terminal operations, initiating pipeline evaluation upon invocation. Intermediate operations stay **lazy**.

```java
Stream<String> pipeline = source.stream()
    .map(String::strip)
    .filter(s -> !s.isBlank());

// No List materialized yet.
List<String> result = pipeline.toList();
```

A `Stream` is not a reusable collection. After `toList()` or `collect()`, the stream is consumed; never run a second terminal operation on it.

### A Terminal Operation Does Not Imply Visiting Every Element

With `limit(3)` upstream, only three passing elements are needed. With `takeWhile`, traversal stops at the boundary. If the source is infinite with no stopping bound, neither `toList()` nor `collect(Collectors.toList())` can safely finish.

```java
List<Integer> small = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .limit(5)
    .toList();
// [2, 4, 6, 8, 10] in a bounded sequential pipeline over an infinite source.
```

Never imagine `toList()` implements backpressure or pagination. It **materializes every requested output item in memory**; it is neither durable storage nor a streaming sink.

### Short-Circuiting Cannot Measure Committed Record Counts

`events.stream().limit(100).toList()` only captures a 100-item prefix; it proves neither that the source had 100 events nor that all events were classified. Reconciling a full snapshot requires locking input boundaries and expected counts separately.

## 12. Object Identity and Value-Based Instances

The `Stream.toList()` contract permits returning a **value-based instance**. This carries important rules:

- Never use `list1 == list2` to check whether two business results match.
- Never use `System.identityHashCode(list)` as a key tracking a report revision.
- Never synchronize on the list (`synchronized(list)`) in protocols expecting stable object identity.
- Never assume each `toList()` allocates a distinct object identity, or that all empty results share one singleton instance.

Compare contents properly:

```java
List<Integer> a = Stream.of(1, 2).toList();
List<Integer> b = Stream.of(1, 2).toList();

boolean sameValues = a.equals(b); // true.
// Never check a == b to test data equality.
```

### Use Business IDs/Versions Instead of Object Identity

Reports should carry `reportId`, `sourceSnapshotId`, `ruleVersion`, `publishedVersion`, and checksums as needed—never an in-memory `List` identity as a version.

Across retries and distributed nodes, two JVMs building identical lists have distinct object instances yet represent the same logical result when contracts and source versions match. **Content, lineage, versions, and transaction status** establish reconciliation, not `==`.

### Regarding `Collectors.toList()`

While its Javadoc does not use the exact phrase "may be value-based", `Collectors.toList()` likewise makes no class or identity promise suitable for business protocols. Never rely on it returning `new ArrayList()` for synchronization or distributed identity.

## 13. Serializability: Never Serialize Simply Because `List` Looks Simple

Neither API promises that its returned list supports Java Object Serialization.

```java
List<PublishedSale> result = sales.stream()
    .map(this::project)
    .toList();

// Never assume ObjectOutputStream.writeObject(result)
// will succeed just because result is a java.util.List.
```

Moreover, even when a container supports serialization, **every element** must also support that serializer. A `record` is not automatically `Serializable`, and Java Object Serialization is generally discouraged across service trust boundaries.

### Writing to Files, Brokers, or HTTP

Prefer **versioned schemas** (JSON, Avro, Protobuf, or similar) carrying ID, partition, window, `outputVersion`, and checksum. Never depend on a list's runtime subclass or use Java serialization as a cross-system data contract.

For batch jobs, an in-RAM materialized list is just an intermediate step before **staging, validating, and committing a manifest**. A half-written JSON file is not a published result.

## 14. Complete Java 17 Example: Checking Contents, Mutability, Nulls, and Ownership

This self-contained example places both behaviors side by side **without** claiming `Collectors.toList()` is contractually mutable. It also models a `DATA_PROCESSING` slice: 10 transactions, eight `PAID` and two `CANCELLED`, reconciling counts and revenue per currency from the materialized result.

Verified behaviors:

- `Stream.toList()` returns an unmodifiable `List`.
- `collect(Collectors.toList())` yields equal elements in the same order for the pipeline, while the demo **never relies** on mutability.
- `collect(Collectors.toCollection(ArrayList::new))` produces a mutable working list.
- `Collectors.toUnmodifiableList()` rejects `null`; `Stream.toList()` permits `null` on Java 17.
- `Collections.unmodifiableList(backing)` is a live view; `backing.stream().toList()` is structurally detached.
- `toList()` guarantees only **structural** unmodifiability, without freezing mutable elements.
- `parallel().toList()` preserves encounter order on ordered streams.
- Counts and revenue per currency reconcile cleanly without mixing VND and USD.

Save as `StreamToListContractsDemo.java` and run with Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class StreamToListContractsDemo {
    enum Status { PAID, CANCELLED }

    record Sale(
        String id,
        String region,
        String currency,
        BigDecimal amount,
        Status status
    ) {
        Sale {
            id = Objects.requireNonNull(id, "id").strip();
            region = Objects.requireNonNull(
                region, "region").strip()
                .toUpperCase(Locale.ROOT);
            currency = Objects.requireNonNull(
                currency, "currency").strip()
                .toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(
                amount, "amount").setScale(
                    2, RoundingMode.UNNECESSARY);
            Objects.requireNonNull(status, "status");

            if (!id.matches("[a-z0-9-]{1,32}")
                    || !Set.of("HCM", "HN").contains(region)
                    || !Set.of("VND", "USD").contains(currency)
                    || amount.signum() < 0) {
                throw new IllegalArgumentException(
                    "Invalid sale");
            }
        }
    }

    record PublishedSale(
        String id,
        String region,
        String currency,
        BigDecimal amount
    ) {}

    static final class MutableLabel {
        String text;
        MutableLabel(String text) {
            this.text = text;
        }
    }

    static Sale sale(
        String id, String region, String currency,
        String amount, Status status
    ) {
        return new Sale(
            id, region, currency,
            new BigDecimal(amount), status
        );
    }

    static PublishedSale project(Sale sale) {
        return new PublishedSale(
            sale.id(), sale.region(),
            sale.currency(), sale.amount());
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectUnsupported(
        Runnable operation, String message
    ) {
        try {
            operation.run();
        } catch (UnsupportedOperationException expected) {
            return;
        }
        throw new AssertionError(message);
    }

    static void expectNullPointer(
        Runnable operation, String message
    ) {
        try {
            operation.run();
        } catch (NullPointerException expected) {
            return;
        }
        throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Sale> input = List.of(
            sale("e01", " hcm ", "VND", "100.00",
                Status.PAID),
            sale("e02", "HCM", "VND", "200.00",
                Status.PAID),
            sale("e03", "HN", "VND", "50.00",
                Status.CANCELLED),
            sale("e04", "HN", "VND", "80.00",
                Status.PAID),
            sale("e05", "HCM", "USD", "10.00",
                Status.PAID),
            sale("e06", "HCM", "VND", "40.00",
                Status.PAID),
            sale("e07", "HN", "VND", "20.00",
                Status.PAID),
            sale("e08", "HCM", "VND", "0.00",
                Status.CANCELLED),
            sale("e09", "HCM", "VND", "30.00",
                Status.PAID),
            sale("e10", "HCM", "USD", "5.00",
                Status.PAID)
        );

        // Both results hold the same 8 projected PAID sales.
        List<PublishedSale> readOnly = input.stream()
            .filter(s -> s.status() == Status.PAID)
            .map(StreamToListContractsDemo::project)
            .toList();

        List<PublishedSale> viaCollector = input.stream()
            .filter(s -> s.status() == Status.PAID)
            .map(StreamToListContractsDemo::project)
            .collect(Collectors.toList());

        check(input.size() == 10
                && readOnly.size() == 8
                && readOnly.equals(viaCollector),
            "List contents / encounter order differ");

        // Stream.toList(): every list mutator is blocked.
        PublishedSale first = readOnly.get(0);
        expectUnsupported(
            () -> readOnly.add(first),
            "Stream.toList must reject add");
        expectUnsupported(
            () -> readOnly.set(0, first),
            "Stream.toList must reject set");
        expectUnsupported(
            () -> readOnly.clear(),
            "Stream.toList must reject clear");

        // Never call viaCollector.add: mutability is not
        // guaranteed by Collectors.toList.
        ArrayList<PublishedSale> editable = input.stream()
            .filter(s -> s.status() == Status.PAID)
            .map(StreamToListContractsDemo::project)
            .collect(Collectors.toCollection(ArrayList::new));

        check(editable.size() == 8,
            "Wrong editable list size");
        editable.remove(0);
        check(editable.size() == 7
                && readOnly.size() == 8,
            "Mutating working copy affected readOnly");

        // Java 17 Stream.toList permits null elements.
        List<String> withNull = Stream.<String>of(
            "HCM", null, "HN"
        ).toList();
        check(withNull.size() == 3
                && withNull.get(1) == null,
            "Stream.toList nullable element contract");

        // The collector and List.copyOf below reject null.
        expectNullPointer(
            () -> Stream.<String>of("HCM", null)
                .collect(
                    Collectors.toUnmodifiableList()),
            "toUnmodifiableList must reject null");
        expectNullPointer(
            () -> List.copyOf(withNull),
            "List.copyOf must reject null");

        // Compare unmodifiable VIEW vs. detached list.
        List<String> backing = new ArrayList<>(
            List.of("HCM"));
        List<String> liveView =
            Collections.unmodifiableList(backing);
        List<String> detached = backing.stream().toList();
        backing.add("HN");

        check(liveView.equals(List.of("HCM", "HN"))
                && detached.equals(List.of("HCM")),
            "View and detached list must differ");

        // Unmodifiable list does NOT deep-freeze elements.
        MutableLabel label = new MutableLabel("PENDING");
        List<MutableLabel> shallow =
            Stream.of(label).toList();
        label.text = "COMMITTED";

        check(shallow.get(0).text.equals("COMMITTED"),
            "Mutable element was expected to remain shared");

        // Ordered parallel stream still preserves encounter order.
        List<Integer> parallelOrder =
            IntStream.range(0, 20)
                .parallel()
                .boxed()
                .toList();

        List<Integer> sequentialOrder =
            IntStream.range(0, 20)
                .boxed()
                .collect(Collectors.toList());

        check(parallelOrder.equals(sequentialOrder)
                && parallelOrder.get(0) == 0
                && parallelOrder.get(19) == 19,
            "Ordered parallel list changed ordering");

        // Revenue per currency: read-only List still serves
        // as input to downstream analytics.
        Map<String, BigDecimal> totalsByCurrency =
            readOnly.stream()
                .collect(Collectors.groupingBy(
                    PublishedSale::currency,
                    Collectors.reducing(
                        BigDecimal.ZERO,
                        PublishedSale::amount,
                        BigDecimal::add
                    )
                ));

        check(totalsByCurrency.get("VND").compareTo(
                    new BigDecimal("470.00")) == 0
                && totalsByCurrency.get("USD").compareTo(
                    new BigDecimal("15.00")) == 0,
            "Wrong currency totals");

        Map<String, Long> countByCurrency =
            readOnly.stream()
                .collect(Collectors.groupingBy(
                    PublishedSale::currency,
                    Collectors.counting()
                ));
        check(countByCurrency.get("VND") == 6L
                && countByCurrency.get("USD") == 2L,
            "Wrong currency counts");

        List<String> sortedIds = readOnly.stream()
            .map(PublishedSale::id)
            .sorted(Comparator.naturalOrder())
            .toList();

        check(sortedIds.size() == 8
                && sortedIds.get(0).equals("e01")
                && sortedIds.get(7).equals("e10"),
            "Unexpected sorted IDs");

        System.out.println(
            "Input=10, PAID=8, CANCELLED=2");
        System.out.println(
            "toList vs Collectors.toList contents: PASS");
        System.out.println(
            "Stream.toList unmodifiable: PASS");
        System.out.println(
            "toCollection(ArrayList::new) mutable: PASS");
        System.out.println(
            "Null contracts: PASS");
        System.out.println(
            "View vs detached snapshot: PASS");
        System.out.println(
            "Shallow element mutability: PASS");
        System.out.println(
            "Ordered parallel equivalence: PASS");
        System.out.println(
            "Currency VND count=6 sum=470.00");
        System.out.println(
            "Currency USD count=2 sum=15.00");
        System.out.println("Reconciliation: PASS");
    }
}
```

Expected output:

```text
Input=10, PAID=8, CANCELLED=2
toList vs Collectors.toList contents: PASS
Stream.toList unmodifiable: PASS
toCollection(ArrayList::new) mutable: PASS
Null contracts: PASS
View vs detached snapshot: PASS
Shallow element mutability: PASS
Ordered parallel equivalence: PASS
Currency VND count=6 sum=470.00
Currency USD count=2 sum=15.00
Reconciliation: PASS
```

### 14.1. Why Did the Demo Not Test `viaCollector.add`?

The goal is **teaching by contract**. If the demo asserted `viaCollector.add(...)` succeeds, learners might falsely assume `Collectors.toList()` promises mutability. Current JDKs may happen to allow it, yet portability tests **must never depend** on behavior the contract omits.

Instead, the demo allocates `ArrayList` via `toCollection(ArrayList::new)` and checks mutability there, making ownership and intent unmistakable.

### 14.2. Why Can a Read-Only List Still Feed Grouping?

"Unmodifiable" forbids **mutating the list**, not reading elements. You can still call `stream()` again on a materialized `List` for `groupingBy`, `counting`, and `reducing`. Those terminal collectors create new aggregate containers without altering the input list as long as behavioral parameters stay non-interfering.

### 14.3. Why Is `withNull` Allowed Yet Discouraged?

That tests **the Java 17 API contract**, not a good data policy. For records missing IDs or amounts, a reliable pipeline emits `FAILED_DATA` or typed validation results with reason codes and source positions rather than passing `null` across stages until a collector throws an uncontextualized NPE.

### 14.4. Why Is VND Sum 470 Instead of 520?

Paid VND amounts are:

\[
100 + 200 + 80 + 40 + 20 + 30 = 470.
\]

`e03` (`50` VND) was `CANCELLED` and contributes nothing; `e08` was also `CANCELLED`. The two USD sales sum to `10 + 5 = 15`. Never combine `470` VND and `15` USD into a single unitless figure.

### 14.5. Is an Unmodifiable List "Thread-Safe"?

Read-only list structure eliminates structural mutation bugs by consumers, yet **does not make element objects immutable**, does not allow concurrent mutation of the source during traversal, and does not provide safe publication across threads by itself. Multi-threaded designs still need proper ownership/`happens-before` edges and immutable DTOs/snapshots.

## 15. Refactoring from `collect(Collectors.toList())` to `toList()`

This is a frequent cleanup when upgrading to JDK 17. Treat it as an observable **contract change**, not mere syntactic shortening.

### Per-Call-Site Checklist

1. **Inspect consumers of the returned list.** Are `add`, `remove`, `set`, `sort`, `replaceAll`, `removeIf`, or `Collections.shuffle` called?
2. **Inspect indirect consumers.** Is the list passed to mutating methods or cached with unclear ownership?
3. **Check concrete target types.** Are there casts to `ArrayList`, APIs demanding mutable lists, or subclass methods?
4. **Check `null`s.** Are null elements allowed or meant to fail? Is `toUnmodifiableList`/validation needed instead of `toList`?
5. **Check ordering.** Does the stream have encounter order, or could `unordered`/`parallel` alter business meaning?
6. **Check DTO immutability.** Could a read-only list hold mutable objects altered downstream?
7. **Check identity/serialization.** Does anything rely on `==`, `synchronized(list)`, class names, or Java serialization?
8. **Check state boundaries.** Is this an in-memory read-only output or something needing staging/commit/ack?
9. **Add contract tests.** Assert not just element contents, but forbidden mutations and reconciliation invariants.
10. **Choose explicitly.** Read-only -> `toList()`; mutable -> `toCollection(ArrayList::new)`; no nulls -> validate/`toUnmodifiableList()`.

### Migration Cases

| Old code | Real requirement | Right replacement |
| --- | --- | --- |
| `collect(toList())` iterated only | Read-only result | `toList()` |
| `collect(toList())` then `sort` | Needs reordering | `sorted(comparator).toList()` if only sorted list is needed, or `toCollection(ArrayList::new)` then sort |
| `collect(toList())` then `add` | Mutable working list | `collect(toCollection(ArrayList::new))` |
| `collect(toList())` returned as DTO | Structural read-only | `toList()` + immutable element DTOs |
| `collect(toList())` passed to mutating API | Consumer owns a copy | `new ArrayList<>(stream.toList())` or `toCollection` |
| `collect(toList())` then `Collections.shuffle` | Needs shuffling | Dedicated mutable `ArrayList` |
| `collect(toList())` cast to `(ArrayList)` | Concrete class wanted | `toCollection(ArrayList::new)`, never cast |
| `collect(toList())` with nullable items | Preserve nulls per contract? | `toList()` if allowed; else validate/filter typed results |
| `collect(toUnmodifiableList())` | Unmodifiable, disallow null | Keep as-is if null rejection is wanted |
| `collect(toList())` in Java 11 | `Stream.toList` unavailable | Keep collector or upgrade target deliberately |

**Never run a blind repository-wide search-and-replace** if callers might mutate the returned list. Sharing the letters `toList` does not guarantee identical behavior.

### Watch Out for Generic Type Inference

`Stream.toList()` returns `List<T>` based on **the stream's inferred element type `T`**. `collect` participates differently in generic target-type inference. Switching to `toList()` at some sites exposes assignment mismatches between `List<Subtype>` and `List<Supertype>` due to invariant Java generics.

Specify the type explicitly when needed:

```java
List<CharSequence> texts =
    Stream.<CharSequence>of("a", "b").toList();
```

If the source is already `Stream<String>`, `List<String>` cannot be assigned directly to `List<CharSequence>`. Widen before the terminal:

```java
List<CharSequence> texts = Stream.of("a", "b")
    .map(value -> (CharSequence) value)
    .toList();
```

Avoid raw/unchecked casts like `(List<CharSequence>)(List<?>)...` to silence errors unnecessarily.

## 16. Why "Unmodifiable List" Does Not Mean "Published Data"

In `DATA_PROCESSING`, a read-only `List` is merely **an in-JVM result of a terminal operation**, existing before any durable persistence happens.

```text
Source FETCHED
 -> Java Stream normalize/filter/project
 -> Stream.toList() [READ-ONLY IN MEMORY]
 -> validate count/amount/identity
 -> stage result / write sink
 -> sink COMMITTED
 -> checkpoint source ACKED
 -> output PUBLISHED / visible
```

If the JVM crashes after `toList()` and before writing the sink, the result is lost completely. If the source was ACKed early, the next run can miss valid records. Hence:

- `Stream.toList()` provides **zero** durability.
- `Collectors.toList()` provides **zero** durability.
- `Collections.unmodifiableList(...)` provides **zero** durability.
- Immutable DTOs do **not** create idempotent sinks.
- Disallowing list edits does **not** stop source replays from duplicating effects on reruns.

Keep **Java collection contracts** separate from **pipeline result contracts**.

### In-Memory Lists vs. Durable Versioned Outputs

A pipeline may build `List<PublishedSale>`, check PAID counts and per-currency totals, then write file parts or run a DB transaction. Only after sink commit or valid manifest publication may downstream readers treat outputs as contractually published.

`toList()` prevents callers from accidentally calling `add` on a shared list, while sink commits, identity deduplication, checkpoints, and reconciliation must still be designed explicitly.

## 17. Batch: Finite Lists and Ownership Boundaries

Batches typically operate over an input snapshot with expected record counts. Chunks can be processed with Java Streams and materialized into per-chunk lists.

```mermaid
flowchart TD
    I["Input snapshot / chunk"] --> N["normalize & validate"]
    N --> F["filter, map, dedup per policy"]
    F --> L["toList(): read-only intermediate result"]
    L --> V{"Validate count / amount / IDs"}
    V -->|FAIL| Q["Quarantine / fail scope / repair"]
    V -->|PASS| S["Stage output part"]
    S --> C["Sink commit / manifest publish"]
```

### When Does `toList()` Make Sense?

- The chunk fits comfortably in RAM.
- Downstream only reads the list to validate or serialize payloads.
- You want a clear boundary between computation and publication.
- Elements are immutable DTOs or have controlled ownership.
- No direct additions or deletions are needed post-materialization.

### When Should `toCollection(ArrayList::new)` Be Used?

- An enrichment step intentionally **appends/inserts derived rows** into a working set.
- In-place sorting/restructuring is needed after materialization.
- A library API **explicitly requires a mutable collection**.
- Intentional in-place edits occur under a single owner.

Even when mutability is needed, keep **working lists private to the stage** and emit only validated snapshots rather than handing mutable lists to outside consumers.

### Avoid Unnecessary Materialization of All N Records

If only counts, sums, or averages per key are needed:

```java
Map<GroupKey, Summary> grouped = chunk.stream()
    .filter(this::isEligible)
    .collect(groupingCollector);
```

This snippet assumes application-defined `GroupKey`, `Summary`, and `groupingCollector`. When the collector holds O(K) state, there is no reason to materialize a `List` of all N accepted records only to group them right afterward. Note, though, that if K ≈ N or collectors accumulate per-key lists, memory can still grow large.

### Staging and Retries

Retrying a chunk must never double-count its logical contribution. Use `(jobId, partition, sourceRange, ruleVersion)` or a matching contribution ID to identify committed outputs; never treat the `List` object's identity as a new chunk marker.

## 18. Streaming: Java `toList()` Has No Watermarks or Checkpoints

On continuous streams, writing:

```java
List<Event> all = eventStream.toList();
```

cannot work for unbounded streams. Java Streams materialize all requested terminal results; on infinite or unbounded sources, this either hangs forever or hits OOM.

In real streaming, materialize only **bounded micro-batches** or **closed windows**:

```text
bounded micro-batch / window snapshot
  -> Java Stream transformations
  -> toList() for read-only payload
  -> validate
  -> transactional sink / idempotent upsert
  -> checkpoint state + source progress
```

### Window State Differs from In-RAM Lists

A 5-minute window holding `(count, sum)` may receive late events. That state needs:

- Window keys like `(tenant, region, currency, windowStart)`.
- Event time and watermarks.
- Allowed lateness and late corrections.
- State TTL and checkpoints aligned with the replay horizon.
- Output versions, upserts, or retractions.
- Idempotent sinks and owner/fencing in distributed mode.

An unmodifiable `List` of snapshot v1 **does not** make v2 overwrite v1 properly in a database or webhook. When late corrections arrive, emit versioned snapshots/deltas under explicit identity and policy.

### Offset Gaps

If a micro-batch calls `toList()` over offsets `100–109` yet the sink has not committed offset `104`, the checkpoint must never jump past `104` merely because the list materialized. Advance ACKs strictly by **durable prefix outcomes/decisions**, not `List.size()`.

## 19. Distributed Processing: Per-Worker Lists Are Not a Global Result

Suppose four workers process source partitions:

```text
worker A -> read-only List partial-A
worker B -> read-only List partial-B
worker C -> read-only List partial-C
worker D -> read-only List partial-D
              |
              v
        global merge / validate / publish
```

Workers can use `Stream.toList()` for unmodifiable local partials. However:

- Worker lists do not form a **global order** automatically.
- Local `toList()` cannot deduplicate duplicates spanning partitions A and B.
- Worker retries can resend the same partial.
- A stale worker can finish after a new owner took over.
- Identical `eventId`s can appear in two different partials.
- A `List` in Worker A's JVM cannot safely be sent to Node B merely by trusting container serializability.

### Global Merges Need Semantic Protocols

Keyed aggregates can merge partials when operators are associative and logical contributions do not duplicate. Still, each partial needs identity, source range/checkpoint epoch, and version:

```text
logicalPartialId = (jobId, sourcePartition, range, epoch)
attemptId        = run attempt A / B / C
ownerEpoch       = fenced commit generation
payloadVersion   = schema/rule/reference version
```

Never let `List.equals` or `List.hashCode` substitute for a commit protocol. Identical list contents can come from different source ranges, while differing contents can be a valid correction for the same range.

### Global Sorting Differs from Per-List Ordering

`sorted().toList()` per worker yields only locally sorted lists. Globally sorted reports require merging by comparator/tie-breaker or key-range shuffles. **Local encounter order preserved by `toList()` never establishes cluster-wide order.**

## 20. Complexity and Performance: Do Not Benchmark on Assumptions

Both `Stream.toList()` and `collect(Collectors.toList())` materialize **a `List` of N output elements**. Neither is O(1) memory merely because syntax is short.

| Stage | Cost considerations |
| --- | --- |
| Upstream `map`/`filter` | Evaluates inputs; cost depends on predicates/mappers |
| `distinct` | State proportional to distinct count D, hash/`equals`, and ordering |
| `sorted` | Typically O(N log N) time; can buffer heavily |
| `toList()` | Holds N output references/elements; allocation/buffering depends on implementation |
| `collect(toList())` | Builds list via collector accumulate/combiner/resizing |
| `toCollection(ArrayList::new)` | Allocates mutable `ArrayList` via factory |
| `new ArrayList<>(readOnly)` | Adds an extra O(N) copy and allocation for mutability |
| `List.copyOf(collection)` | Structural copy per contract; implementation may optimize |
| `parallel().toList()` | Adds split/merge/coordination overhead while keeping ordered contract |
| Serializing result | Scales with element count, payload bytes, schema, and I/O—not List method choice alone |

### Output Size N Is Not Always Raw Input Size

If `filter` rejects 90% of inputs, output size is 10%. If `flatMap` fans out 10x, output can be 10x input. If `distinct` collapses N to D, output holds D items (per business equality). Budget RAM around **actual output cardinality N**.

### Never Claim One API Is Always Faster

A JDK may optimize `Stream.toList()` nicely for sized streams while a collector allocates buffers differently. Actual throughput depends on:

- Java version / JDK implementation.
- N and pipeline shape.
- Source characteristics (`SIZED` / `ORDERED`).
- `parallel` mode, core count, and mapper cost.
- Allocation/GC, escape analysis, and memory headroom.
- Element size, boxing/unboxing, and cache locality.
- Whether mutable copies or null checks are needed afterward.

**Get the API contract right first**, then benchmark on realistic workloads to optimize. Never promise `toList()` always allocates less or runs faster than `Collectors.toList()`.

### Never Materialize Only to Count

```java
long count = sales.stream()
    .filter(s -> s.status() == Status.PAID)
    .count();
```

Calling `toList().size()` allocates an unnecessary `List`. For sums, use `reduce` or appropriate collectors. Pick the terminal operation matching the **actual needed output**, never defaulting blindly to `toList()`.

## 21. State, Concurrency, and Data Ownership

Unmodifiable structures simplify **inter-component contracts**, yet do not replace synchronization or ownership when sources or elements are mutable.

### Races While Traversing a Source

A call like:

```java
List<Event> result = mutableEvents.parallelStream()
    .map(this::transform)
    .toList();
```

must never run concurrently with another thread calling `mutableEvents.add(...)` unless the source explicitly supports concurrent modification per contract. Behavioral parameters must not interfere with the traversed source. Races produce undefined results, dropped items, or `ConcurrentModificationException`.

**An unmodifiable snapshot taken after traversal cannot cure a race that happened during traversal.**

### Immutable DTOs and Cross-Thread Publication

When every element is immutable, handing off an unmodifiable `List` built and published safely under the Java Memory Model prevents shared-state mutation bugs. Even then, use a proper **happens-before** publication mechanism such as a thread-safe queue or guarded lock/field.

An unmodifiable `List` is not a magic memory barrier for arbitrary writes inside mutable nested objects.

### Mutating State Across Runs

Maintain working state in `Map<Key, Accumulator>` or a keyed state backend under clear ownership, emitting immutable snapshots only at **consumer handoff boundaries**. Never use reflection, unsafe casts, or backing array tricks to bypass unmodifiability.

### Java Parallel Collectors

`Collectors.toList()` makes no thread-safety guarantee on the **returned `List`**, even though the Stream framework safely isolates partial accumulators and merges them during `parallel().collect(...)`. Multiple threads still cannot safely call `add` on the returned list afterward.

Do not confuse "collector used safely by parallel Stream internals" with "returns a thread-safe mutable list".

## 22. Bad Data, `null`, and Output API Contracts

Inputs may lack `region` or `amount`. Handle gaps deliberately in at least three ways:

1. **Quarantine / typed validation result:** keep record and reason code, handling terminally per contract.
2. **Policy-driven filter/drop:** exclude valid records outside report scope, such as `CANCELLED`.
3. **Explicit optional modeling:** when schema permits omission, use clear types and documented null policies.

Never let `toList` quirks set business policy: `Stream.toList()` quietly accepts `null`s into downstream lists, whereas `toUnmodifiableList()` throws NPE at the end without naming source offsets or bad fields.

### Recommended Validation Result Model

```java
sealed interface ValidationResult
    permits ValidSale, InvalidSale {}

record ValidSale(PublishedSale sale)
    implements ValidationResult {}

record InvalidSale(
    String sourceId,
    long sourceOffset,
    String reasonCode
) implements ValidationResult {}

List<ValidationResult> decisions = rawSales.stream()
    .map(this::validate)
    .toList();
```

This snippet illustrates the pattern with application-defined `PublishedSale`, `rawSales`, and `validate`. Bad inputs become **typed error values with reasons**, not meaningless `null` elements.

### Reading Results and Reconciling

Across N raw snapshot events, every record must account into an explicit state:

\[
N_{\text{raw}}
=N_{\text{accepted}}
+N_{\text{rejected}}
+N_{\text{invalid}}
+N_{\text{duplicate}}
+N_{\text{pending}}.
\]

Categories must be **mutually exclusive** at a consistent scope/grain. `List.size()` after `filter` never distinguishes business exclusions from data errors on its own; keep decision ledgers/metrics.

### Persist Side Outputs Before Checkpointing

When invalid records go to quarantine, ACK the source only after decisions or side outputs commit per contract. `List<InvalidSale> errors = ...toList()` in memory is not durable quarantine. If the DLQ fails, keep records pending or fail safe rather than ACKing just because an in-RAM error list exists.

## 23. Anti-Patterns to Eliminate

| Anti-pattern | Consequence | Replacement |
| --- | --- | --- |
| "`Stream.toList` and `Collectors.toList` are identical." | Refactor breaks `add`/`sort`/`remove` | Choose by mutability contract |
| "`Collectors.toList` is always an `ArrayList`." | Relies on implementation | `toCollection(ArrayList::new)` when needed |
| "`Stream.toList` makes objects immutable." | Mutable elements still mutate | Immutable DTOs / defensive copies |
| "An unmodifiable `List` is a durable snapshot." | Crashes lose RAM state | Sink commits/checkpoints/manifests |
| "`Collections.unmodifiableList` copies data." | Backing edits leak through | `toList` / `List.copyOf` per null policy |
| "`List.copyOf` deep-copies everything." | Nested mutable objects still mutate | Proper deep copy |
| "`Collectors.toUnmodifiableList` allows nulls like `toList`." | NPE | Validate upstream, choose null policy |
| "`List.of(null)` is valid." | NPE | Typed optionals / validation |
| "Unmodifiable list guarantees thread safety." | Mutable elements/source still race | Immutable state + safe publication |
| Casting `toList()` result to `ArrayList` | `ClassCastException`, contract violation | Never cast; use `toCollection` |
| Comparing result lists via `==` | Reference identity lacks data meaning | `equals`, business IDs/versions |
| Locking long-term on returned list | Value-based instances are unsafe monitors | Dedicated lock/owner object |
| Arbitrary Java serialization of list | Container/elements lack `Serializable` promise | Versioned schema serializer |
| `parallel().forEach` writing shared mutable list | Data races / ordering bugs | `collect` or `toList()` |
| Collecting an infinite stream into a list | OOM or non-termination | Bounded micro-batches/windows |
| Calling `toList().size()` just to count | Wasteful materialization | `count()` |
| Materializing N raw items only to group immediately | Unnecessary RAM pressure | Downstream grouping collector |
| ACKing source upon seeing `toList()` complete | Sink not yet committed | Durable decisions/sink then checkpoint |
| Assuming `toList()` deduplicates events | Multiplies effects on replay | Explicit identity/state resolution |
| Assuming list order is global cluster order | Breaks across worker merges | Global comparator/order protocol |
| Issuing remote I/O inside `map`/`peek` | Uncontrolled retries/side effects | Isolate I/O/outbox + idempotency |

## 24. Practical Test Suite for Both Contracts

| Test | Setup | Expected outcome |
| --- | --- | --- |
| Empty input | `Stream.empty()` | Empty list; `toList` unmodifiable |
| Single element | `Stream.of(x)` | Single matching element |
| Ordered list source | A, B, C | Both yield A, B, C in encounter order |
| Unordered source | `HashSet` | No fixed order assumed without `sorted` |
| Parallel ordered | `IntStream.range(...).parallel()` | Preserves encounter order |
| `Stream.toList.add` | Non-empty list | `UnsupportedOperationException` |
| `Stream.toList.set` | Set element 0 | `UnsupportedOperationException` |
| `Stream.toList.clear` | Clear | `UnsupportedOperationException` |
| `Stream.toList.sort` | Sort in place | `UnsupportedOperationException` |
| `Collectors.toList` | Collect N elements | Check contents; **never require mutability** |
| `toCollection(ArrayList::new)` | Add/remove post-collect | Mutator succeeds |
| `toUnmodifiableList` | Add/remove | Blocked |
| `Stream.toList` with null | `Stream.of("a", null)` | Contains null on Java 17 |
| `toUnmodifiableList` with null | `Stream.of("a", null)` | `NullPointerException` |
| `List.copyOf` with null | Collection containing null | `NullPointerException` |
| `List.of(null)` | Single null arg | `NullPointerException` |
| `Collections.unmodifiableList` | Mutate backing after wrapping | View reflects backing edits |
| `source.stream().toList` | Mutate source after materialize | Result list stays unchanged |
| Mutable element | Mutate object post-`toList` | List reflects object field edit |
| Immutable DTO | Record with immutable fields | Content protected from indirect edits |
| Stream reuse | Second terminal on same stream | Enforce single-use |
| `filter + count` | No list needed | Exact count returned |
| `sorted().toList` | Sorted subset | Comparator/tie-breaker order |
| `parallel().unordered().limit` | Multiple candidates | Never assert specific prefix |
| Concurrent source mutation | Another thread edits list | Tests/design prevent interference |
| Generic widening | `List<CharSequence>` | Proper stream/map typing |
| Refactoring mutable path | Legacy `add`/`remove` calls | Pick mutable API instead of blind switch |
| Serialization | File-persisted DTOs | Explicit schema/serializer, not List subtype |
| Batch staging | In-RAM result uncommitted | Status not `PUBLISHED` |
| Checkpoint gap | Missing offset, list sized | Never ACK past gap |
| Chunk replay | Reprocess same source range | Sink avoids double counting |
| Late correction | Window v1 vs v2 | Proper upsert/retraction |
| Cross-partition duplicate | Same event ID in two lists | Deduplicate by business identity |
| Large N | N ≈ 10^7, small K | Measure RAM/GC, prefer collector |
| High fan-out | `flatMap` yields E >> N | Budget against E output elements |
| Quarantine unavailable | Errors exist yet DLQ fails | Do not blindly ACK |
| Property-based oracle | Diverse input configs | Content/order/contracts hold across refactors |

### Never Test Implementation Details Omitted from the Contract

A test like:

```java
assertTrue(
    stream.collect(Collectors.toList())
        instanceof ArrayList
);
```

tests an **implementation**, not the `Collectors.toList()` contract. When `ArrayList` is genuinely required, use `toCollection(ArrayList::new)` and test that choice.

Similarly, never assert specific internal class names, identity hash values, or Java serialization internals on `toList()`.

### Testing Your Own API Mutability Contracts

If your method promises a mutable list, test `add`/`remove`. If it promises an unmodifiable list, test that mutators throw. If it promises a **deeply immutable report**, test nested elements too—checking `list.add` fails is insufficient.

## 25. Production Observability and Costs

Important production metrics track **inputs, outputs, footprint, and recoverability**, not list implementation class names.

| Metric | Purpose |
| --- | --- |
| `raw_records_total` | Records in source snapshot/range |
| `validated_records_total` | Records passing contract validation |
| `business_rejected_total` | Legitimately filtered records |
| `invalid_records_total{reason}` | Data errors by stable reason code |
| `distinct_logical_ids_total` | Logical events post key-based deduplication |
| `materialized_output_count` | Elements returned by `toList` |
| `materialized_output_bytes` | Actual payload bytes, not count alone |
| `stream_terminal_duration_seconds` | Terminal execution latency |
| `heap_used_bytes` and `gc_pause_seconds` | Memory/allocation pressure |
| `parallel_task_count` / `merge_wait_seconds` | Parallel overhead where instrumented |
| `validation_count_gap` | Input/output classification discrepancy |
| `amount_gap_by_currency` | Reconciliation between accepted and published sums |
| `sink_committed_unique_total` | Durably persisted results/contributions |
| `checkpoint_lag` | Unacknowledged processing backlog |
| `replay_attempts_total` | Reprocessing attempts vs. new events |
| `window_state_bytes` and `watermark_lag` | Streaming/event-time health |
| `manifest_publish_status` | `STAGED`/`VALIDATED`/`PUBLISHED` |

Never attach raw `eventId`s or payloads as time-series metric labels due to unbounded cardinality. Keep detailed lineage in access-controlled audits/traces with bounded retention.

### Benchmarking Properly

1. Use the same input snapshot, JDK/flags, and comparable hardware.
2. Time **terminal completion**, not just lazy pipeline construction.
3. Warm up the JVM and run multiple iterations with an appropriate QA harness.
4. Verify **identical contents** and order before comparing runtime.
5. Vary N, fan-out, filter selectivity, element size, ordered/unordered, and parallelism.
6. Record peak heap, allocation rate, GC, CPU, p95/p99, and final committed items.
7. Never treat a collector change that alters output contents or mutability as an equivalent "optimization".
8. When mutability is required, compare `toCollection` directly vs. `new ArrayList<>(toList())`.

**No single API is universally fastest.** On real workloads, contract clarity usually outweighs tiny differences in list allocation strategy.

## 26. Practice Exercises

A `DATA_PROCESSING` platform on Java 17 reads 10 million events/day across multiple partitions. Each event contains:

```text
tenantId, eventId, revision, status, region, currency,
amount, eventTime, sourcePartition, sourceOffset
```

The pipeline uses Java Collections and Streams to normalize, filter `PAID`, deduplicate, join customer references, group revenue by `(tenantId, region, currency, 5-minute-window)`, emit batch outputs, and push streaming updates. Some stages need temporary working lists for enrichment, others only read to reconcile, and final results publish through sinks/manifests. The team proposes replacing all `collect(Collectors.toList())` with `toList()`.

Complete the following:

1. Build a contract comparison table for `Stream.toList`, `Collectors.toList`, `Collectors.toCollection(ArrayList::new)`, `Collectors.toUnmodifiableList`, `List.of`, and `List.copyOf`.
2. Identify call sites performing `add`, `set`, `removeIf`, `sort`, or `Collections.shuffle` after materialization. Pick the proper API for each with justification.
3. Write a Java 17 check proving `Stream.toList` throws `UnsupportedOperationException` on three different mutators.
4. Write content equality tests comparing `Stream.toList` and `Collectors.toList` via `List.equals`, without checking concrete classes or identity.
5. Explain why code must never assume `Collectors.toList` always returns `ArrayList`.
6. Create a mutable working list via `toCollection(ArrayList::new)`, modify it, and verify a read-only snapshot from the same input stays untouched.
7. Test a `null`-containing source across `Stream.toList`, `Collectors.toUnmodifiableList`, and `List.copyOf`. Design typed validation with reason codes instead of ambiguous NPEs.
8. Create a `record` holding a `List<MutableItem>`; explain shallow immutability and propose a contractually immutable snapshot.
9. Wrap a list with `Collections.unmodifiableList(backing)`, mutate `backing`, and contrast with `backing.stream().toList()`.
10. Build `List<Integer>` via `IntStream.range(...).boxed().toList()`; explain why primitive streams lack a direct `toList()`.
11. Compare ordered sequential and ordered parallel Streams; verify ordering of `toList`/`collect(toList)`.
12. Call `unordered().limit(10)` on a parallel stream and explain why it must not be used when the first ten source-ordered records are needed.
13. Design a `getPublishedReport()` API returning a read-only list of immutable DTOs with `outputVersion`, without using list object identity as a revision.
14. Design staging/validation/commit boundaries for a batch output list, stating exactly when `PUBLISHED` may be set.
15. Inject a failure after `toList()` yet before sink commit; explain why early source ACKs fail recovery.
16. Design an idempotent sink keyed by logical contribution ID so chunk retries never double revenue.
17. Handle an identical `eventId` appearing in two worker lists; show why unmodifiable lists do not solve global deduplication.
18. Design a 5-minute event-time window with late corrections and versioned upserts without summing snapshots.
19. Compare `toList().size()` against `count()` when only a count is needed; analyze materialization cost.
20. Benchmark small/large N, high/low selectivity, high fan-out, ordered/parallel, and record sizes; track heap/GC/latency at identical output.
21. Write at least twelve tests covering mutation contracts, nulls, order, shallow state, serialization policy, source replay, and checkpoints.
22. Produce a reconciliation table `input -> accepted/rejected/invalid/duplicate -> published`, reconciling counts and amounts **per currency**.
23. Draft an Architecture Decision Record for upgrading the JDK and migrating `collect(toList())` to `toList()`: which call sites migrate, which stay, rationale, and mandatory tests.
24. Pick one downstream stage requiring a mutable `List` and one needing read-only access; rewrite both using intent-revealing APIs rather than implementation assumptions.

**Completion criteria:** A reviewer can verify **unmodifiable/mutability contracts, nulls, encounter order, snapshot vs. element immutability, generic targets, list ownership, materialization cardinality/timing, and the boundary between in-RAM Java lists and committed business outputs**.

## Summary

**`Stream.toList()` (Java 16+) returns an unmodifiable `List`**, preserving encounter order when present, offering no class or serializability guarantees, and possibly returning value-based instances. **`Collectors.toList()` (Java 8+) returns a `List` without guaranteeing mutability, concrete implementation, serializability, or thread safety.** Consequently, they can produce equal elements yet **must not be swapped mechanically** if downstream mutates the list.

When a mutable `ArrayList` is needed, use **`collect(Collectors.toCollection(ArrayList::new))`**. When an unmodifiable list **rejecting nulls** is needed, choose `Collectors.toUnmodifiableList()` or `List.copyOf(...)` accordingly; `Stream.toList()` in Java 17 allows null elements. `Collections.unmodifiableList(backing)` is a live view rather than a detached copy. All unmodifiable lists enforce only **structural** immutability: mutable elements inside can still change.

In `DATA_PROCESSING`, choosing the right `List` contract governs ownership across normalize, filter, join, group, and publish stages, yet **never guarantees committed or replay-safe results on its own**. Maintain source identity, schema/rule versions, checkpoints, and sink idempotency; reconcile counts and amounts per currency; and separate in-JVM read-only lists from staged, committed, and published business outputs. **Solid Java Collection contracts are a foundation of reliable pipelines, not the entirety of output guarantees.**
