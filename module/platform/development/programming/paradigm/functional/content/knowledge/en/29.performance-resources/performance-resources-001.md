# Trade-offs Between Immutable Data, Copying, and Local Mutation

Functional programming emphasizes **immutable data** because a value that does not change after creation makes reasoning, composition, and data sharing safer. However, on a real machine, every version of data has a cost: **memory, object allocation, cache accesses, copying, garbage collection, and CPU time**. If a program creates a copy of an entire list for each element, the cost can far exceed an equivalent algorithm using a local mutable buffer.

The design question is not an extreme choice between "everything is immutable" and "everything is mutable". A more useful question is:

> **What needs to be immutable at the observable boundary of the program, what can change temporarily inside a computation, and how is the cost of each choice measured?**

For example, a service receives a list of transactions and produces a total amount report. We can copy the entire list every time we add a line, or accumulate the result in a variable/container **that only exists within the call**, and then return an **immutable result object**. Both can yield the same result to the caller, but their performance characteristics differ greatly.

This lesson belongs to the **Performance and Resources** chapter of the **FUNCTIONAL_PROGRAMMING** module. We focus on trade-offs between **immutability, copy, copy-on-write, structural sharing, and local mutation**; connecting them to **pure functions, aliasing, persistent data structures, concurrency, GC, cache locality, and benchmarking**. Examples mainly use **Java 17**, with references to the Java Stream API and the effect model of an object-oriented program.

## Learning Objectives

After studying this lesson, you can:

1. Distinguish **immutability of reference binding**, **shallow immutability**, **deep immutability**, and **observational immutability**.
2. Identify **aliasing** bugs when two places point to the same mutable object, even when the reference field is marked `final`.
3. Compare `List.copyOf`, `Collections.unmodifiableList`, `new ArrayList<>(...)`, `Stream.toList()`, and `Collectors.toList()` according to their actual contracts.
4. Explain **defensive copy**, **copy-on-write**, and **structural sharing**; know when each approach is appropriate.
5. Calculate the complexity order of **repeated full copying** versus **one-time local accumulation** and persistent data structures.
6. Organize **unleaked local mutation** inside a function while preserving an immutable, easily testable interface.
7. Distinguish **thread safety** from **immutability**; recognize snapshot sharing and safe object publication.
8. Evaluate memory cost, allocation rate, GC, locality, boxing, and data representation on the JVM.
9. Design reliable benchmarks using **JMH**, without drawing performance conclusions from a single measurement.
10. Select a strategy suited to the goals of **latency, throughput, memory, clarity, and safety**.

## 1. Define Before Optimizing: What Is Immutable?

In Java, a `final` variable cannot be reassigned after initialization, but the object it points to **may still change**.

```java
import java.util.ArrayList;
import java.util.List;

class FinalReference {
    public static void main(String[] args) {
        final List<String> names = new ArrayList<>();
        names.add("An");
        names.add("Bình");

        // names = new ArrayList<>(); // Does not compile.
        System.out.println(names); // [An, Bình]
    }
}
```

Here, **the binding of the name `names` to a list** is fixed, while the list itself remains mutable. This is not data immutability in the functional programming sense.

### 1.1. Three Layers of Immutability

| Concept | What Is Guaranteed | What Cannot Be Automatically Inferred |
| --- | --- | --- |
| **`final` reference** | Field/variable is not reassigned after initialization per Java rules | Referenced object does not change |
| **Shallow immutability** | Structure/fields at the enclosing object level are not changed | Child objects may still be mutable |
| **Deep immutability** | No observable change across all shared components per contract | Any reference through external systems has zero effect on I/O |

Example:

```java
import java.util.List;

record Item(String id, int quantity) {}

record Report(List<Item> items) {
    Report {
        items = List.copyOf(items);
    }
}
```

`Report` defensively copies the list, and `Item` contains `String` and `int`, so there are no mutable children in the example model. This object can easily be treated as an **immutable value object by its public data**, provided `id` has a valid contract. However, if `Item` contained a `StringBuilder` or `byte[]`, `List.copyOf` **does not automatically deep-copy** the inner values.

### 1.2. Observational Immutability

An implementation can use counters, buffer arrays, or a mutable `ArrayList` or `HashMap` internally, provided they **are not shared externally while being modified** and the public result does not change after being returned.

```text
Immutable input
      |
      v
  Processing function
      |
      +-- local mutable buffer (owned only by the function)
      |      |
      |      +-- temporary add / update / merge
      |
      v
 Immutable snapshot returned
```

This is a common balance on the JVM: **protect the observable boundary**, without requiring the elimination of every assignment inside the algorithm. However, "local" does not automatically mean pure: if a callback calls an API, mutates input parameters, accesses static mutable state, or returns a mutable alias, side effects can still leak out.

## 2. Aliasing: The Root of Many "Never Mutated the Data" Bugs

*Aliasing* occurs when multiple variables/components reference **the same object**. Modifying through one alias can be observed through another alias.

```java
import java.util.ArrayList;
import java.util.List;

class AliasExample {
    public static void main(String[] args) {
        List<String> original =
            new ArrayList<>(List.of("A", "B"));

        List<String> alias = original;
        alias.add("C");

        System.out.println(original); // [A, B, C]
    }
}
```

Multithreading is not needed for a bug to occur. It only takes two parts of the code believing they have independent ownership of the same list.

### 2.1. "Creating an Unmodifiable Wrapper" Can Still Observe Changes

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

class UnmodifiableView {
    public static void main(String[] args) {
        List<String> base = new ArrayList<>(List.of("A"));
        List<String> view = Collections.unmodifiableList(base);

        // view.add("B"); // UnsupportedOperationException.
        base.add("B");

        System.out.println(view); // [A, B]
    }
}
```

`Collections.unmodifiableList(base)` returns **a view that disallows modification through the view itself**. It does not create a separate snapshot; modifications through the `base` alias remain visible. Therefore, an "unmodifiable" wrapper **is not sufficient to guarantee immutability over time** if the backing collection is still modified elsewhere.

### 2.2. Defensive Snapshot

```java
import java.util.ArrayList;
import java.util.List;

class DefensiveSnapshot {
    public static void main(String[] args) {
        List<String> base = new ArrayList<>(List.of("A"));
        List<String> snapshot = List.copyOf(base);

        base.add("B");

        System.out.println(snapshot); // [A]
        // snapshot.add("C"); // UnsupportedOperationException.
    }
}
```

`List.copyOf` creates **an unmodifiable list** that does not reflect subsequent structural changes of the mutable source list. It also rejects `null` elements. The JDK **is allowed to reuse** a source list that is already an appropriate unmodifiable type, so you should not assume there is always a new copy or always an allocation.

## 3. Distinguishing Copying APIs and Unmodifiable Lists

Although they all return a `List<T>`, the APIs have different contracts:

| API | Can Result List Be Modified? | Creates Structurally Independent Snapshot? | Notes |
| --- | --- | --- | --- |
| `new ArrayList<>(source)` | Yes | Yes, copies elements by reference | Shallow copy, reasonable when mutable operations are needed |
| `List.copyOf(source)` | No | Does not reflect structural mutations of mutable source | Rejects `null`, may reuse unmodifiable source |
| `Collections.unmodifiableList(source)` | Not through the view | **No**, usually a view of the source | If mutable source changes, view sees it |
| `source.stream().toList()` (Java 16+) | No | Returns Stream result list at consumption time | `Stream.toList()` allows `null` elements; does not guarantee deep immutability |
| `source.stream().collect(Collectors.toList())` | No specific mutability guarantee | Collects data from Stream into a result list | No guarantee on implementation, thread safety, or serialization |
| `Collectors.toUnmodifiableList()` | No | Unmodifiable result list | Does not accept `null` elements |

**Note:** You cannot infer from a `List<T>` API that the result is **deeply immutable**. The APIs listed above mainly speak to **list structural mutability**, and do not automatically copy child objects.

### 3.1. A Side-by-Side Demonstration in the Same Program

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

class ListChoices {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("A"));

        List<String> mutableCopy = new ArrayList<>(source);
        List<String> immutableSnapshot = List.copyOf(source);
        List<String> liveView = Collections.unmodifiableList(source);
        List<String> streamResult = source.stream().toList();
        List<String> collectorResult =
            source.stream().collect(Collectors.toList());

        source.add("B");
        mutableCopy.add("local");

        System.out.println(source);           // [A, B]
        System.out.println(mutableCopy);      // [A, local]
        System.out.println(immutableSnapshot); // [A]
        System.out.println(liveView);         // [A, B]
        System.out.println(streamResult);     // [A]

        // collectorResult contains data at collection time,
        // not automatically updated by source.add("B").
        System.out.println(collectorResult);  // [A]
    }
}
```

Testing whether a list is modifiable must be based on **the API contract**, not on an implementation observed incidentally in one JDK version. For example, `Collectors.toList()` may return an `ArrayList` in one runtime, but the documentation does not promise that will always be the case; if a mutable `ArrayList` is needed, explicitly use `toCollection(ArrayList::new)` or `new ArrayList<>(...)`.

### 3.2. Shallow Copy and Mutable Elements

```java
import java.util.ArrayList;
import java.util.List;

class MutableNode {
    String label;

    MutableNode(String label) {
        this.label = label;
    }
}

class ShallowCopy {
    public static void main(String[] args) {
        MutableNode item = new MutableNode("A");
        List<MutableNode> source = new ArrayList<>(List.of(item));
        List<MutableNode> snapshot = List.copyOf(source);

        item.label = "B";

        System.out.println(snapshot.get(0).label); // B
    }
}
```

`List.copyOf` separates the list structure but **keeps the reference to `MutableNode`**. If you want a deeply immutable value, you should:

- Use child objects that are already immutable, such as records containing only `String`, primitives, or other immutable types.
- Defensively copy each child object when creating the snapshot if copying has a clear definition.
- Avoid leaking mutable references from getters or methods that return data.
- Determine the **required depth of immutability** from the contract, rather than deep-copying the entire object graph by default.

## 4. Records Do Not Automatically Create Deep Immutability

A Java `record` generates `private final` components, accessors, and basic value methods, but **does not automatically copy** arrays, lists, or mutable objects passed into it.

### 4.1. Record Containing a `List`

```java
import java.util.List;
import java.util.Objects;

record Team(String name, List<String> members) {
    Team {
        Objects.requireNonNull(name, "name");
        members = List.copyOf(members);
    }
}
```

Because the elements are immutable `String`s, `List.copyOf` is sufficient to protect the list structure in this model. The compact constructor performs a defensive snapshot before assigning the record field.

It is **incorrect** to write:

```java
// record Team(String name, List<String> members) {}
```

and believe that the record automatically prevents callers from mutating `members`.

### 4.2. Record Containing an Array: Copy Both Input and Output

```java
import java.util.Arrays;
import java.util.Objects;

record BinaryPayload(byte[] bytes) {
    BinaryPayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    int size() {
        return bytes.length;
    }
}

class PayloadExample {
    public static void main(String[] args) {
        byte[] source = {1, 2, 3};
        BinaryPayload payload = new BinaryPayload(source);
        source[0] = 99;

        byte[] exposed = payload.bytes();
        exposed[1] = 88;

        System.out.println(payload.bytes()[0]); // 1
        System.out.println(payload.bytes()[1]); // 2
        System.out.println(payload.size());     // 3
    }
}
```

Copying in the constructor prevents the caller from continuing to mutate the internal buffer. Copying in the accessor prevents the caller from mutating the internal buffer through the returned reference. **In return:** each call to `bytes()` allocates a copy array of length equal to the number of bytes; with large payloads and frequent getter calls, the cost is significant.

Another characteristic to know: a `record` auto-generates `equals`/`hashCode` based on its components. With a `byte[]` component, array comparison semantics **are not byte-by-byte content comparison** like `Arrays.equals`. If the domain requires value equality by array content, you must define consistent `equals` and `hashCode`, or choose another representation with appropriate semantics. Defensive copying **does not automatically fix** array comparison semantics.

### 4.3. Deep Copy Has Its Own Cost and Meaning

With nested structures like `List<List<MutableNode>>`, "deep copy" requires defining **which classes are copied and which aliases must be preserved/not preserved**. With graphs containing cycles or objects representing resources (sockets, connections, locks), a full deep copy often makes no sense.

Defining the domain with **immutable value objects at the component level** can be more efficient and reliable than building a general-purpose graph copier.

## 5. Cost Model: Creating Copies Is Not Free

Suppose a list has \(n\) elements and we want to create a list containing one additional element at the end. With a regular `ArrayList`:

```java
import java.util.ArrayList;
import java.util.List;

static <T> List<T> appended(List<T> original, T next) {
    List<T> result = new ArrayList<>(original);
    result.add(next);
    return List.copyOf(result);
}
```

Considering only the list size and elements held by **reference**, copying an `ArrayList` containing \(n\) elements has **linear \(O(n)\)** cost. Then `List.copyOf` may create another copy/unmodifiable representation. Total time remains \(O(n)\), while the exact number of allocations depends on the JVM/JDK.

\[
T_{\mathrm{copy}}(n) = O(n),\qquad
M_{\mathrm{copy}}(n) = O(n).
\]

This is an **order-of-growth estimate** for copying an entire list of references; it is not a fixed number of microseconds and not a contract that an API always allocates exactly one array.

### 5.1. Repeated Copying in a Loop Can Become \(O(n^2)\)

```java
import java.util.List;
import java.util.ArrayList;

static List<Integer> inefficientRange(int count) {
    List<Integer> result = List.of();

    for (int i = 0; i < count; i++) {
        List<Integer> next = new ArrayList<>(result);
        next.add(i);
        result = List.copyOf(next);
    }

    return result;
}
```

At step \(i\), the program copies approximately \(i\) elements. The total number of elements traversed to copy is approximately:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}{2}
=O(n^2).
\]

Therefore, a loop that creates a full copy after every addition can have **quadratic** cost even though each step looks like only two lines. This **does not prove that all persistent structures are faster**, because structural overhead and constant factors still matter; it only points out a specific anti-pattern with **full-list copying at every step**.

### 5.2. Build One Buffer Then Freeze

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> efficientRange(int count) {
    if (count < 0) {
        throw new IllegalArgumentException("Negative count");
    }

    List<Integer> local = new ArrayList<>(count);
    for (int i = 0; i < count; i++) {
        local.add(i);
    }
    return List.copyOf(local);
}
```

Here there is **one local mutable container**, each `add` has appropriate amortized average cost, and the freeze step is linear in the number of elements. Overall **\(O(n)\)** in the ArrayList model with reasonable capacity; auxiliary memory is \(O(n)\) for the result and construction buffers.

The difference does not lie in `for` vs `Stream` syntax. It lies in **the number of full-structure copies** and whether the mutable container **is leaked** externally during construction.

## 6. Persistent Data Structures and Structural Sharing

A **persistent data structure** is a structure in which, after an update, **the old version remains usable**. The word *persistent* in this context does **not** mean automatically saved to disk.

Instead of copying all data on every update, many persistent structures use **structural sharing**: the new version only creates the nodes that need to change, while most unchanged nodes are **shared** with the old version.

### 6.1. Illustration of an Immutable Tree

Suppose a balanced search tree consists of immutable nodes:

```text
Version V1:

           [8]
         /     \
       [4]     [12]
      /   \    /   \
    [2]  [6] [10] [14]

Insert key 11:

Version V2:

           [8']         <- new node
         /      \
       [4]      [12']   <- [4] is shared
               /    \
             [10']  [14] <- [14] is shared
                \
                [11]    <- new node
```

In a balanced immutable tree, if the path from the root to the update position is about \(O(\log n)\) long, creating a new version may only allocate **the nodes along that path**, instead of \(O(n)\) elements. However, there is also rebalancing cost and differing implementation strategies.

### 6.2. Trade-offs

| Property | Full List Copy | Persistent Tree/Vector with Sharing |
| --- | --- | --- |
| Creating a new version | Usually copies \(O(n)\) references | May only copy a path/nodes, e.g. \(O(\log n)\) |
| Keeping old versions | Yes, if copies are retained | Yes, shares unchanged structural parts |
| Access by index/key | Depends on collection type; ArrayList has fast index access | Depends on structure: tree, trie, branching vector |
| Memory layout | Contiguous array has good locality | Multiple nodes/references, may increase pointer chasing |
| Keeping many versions | Each copy can occupy substantial memory | Saves space if many parts are shared |
| When old versions are still held | No link between copies | Shared nodes stay alive until no version uses them |

**Do not apply a single \(O(\log n)\) figure to every persistent structure.** A persistent linked list prepending at the head can be \(O(1)\) and share the tail; a persistent balanced tree update is typically \(O(\log n)\); a persistent vector/trie has its own branching factor and costs. You must read the complexity and representation of the specific collection type.

### 6.3. The Java Standard Library Does Not Turn `List.copyOf` into a Persistent Vector

`List.copyOf(source)` gives **an unmodifiable list snapshot**; it does not provide persistent update APIs like `list.appended(x)` with structural sharing by contract. Similarly, `Map.copyOf` does not promise path-copying updates.

In Java ecosystems there are specialized persistent/immutable collection libraries. If using them, read their APIs, iterator costs, updates, lookups, thread safety, serializers, and codebase compatibility carefully, rather than inferring from the word "immutable" alone.

### 6.4. Sharing Is Only Safe When the Shared Part Is Not Mutated

If a tree node is shared by multiple versions but contains **a mutable array leaked outside**, one caller can mutate the data and change both the old and new versions. Structural sharing requires **true immutability of the shared part** or very strict ownership.

This is the core relationship:

\[
\text{safe structural sharing}
\;\Rightarrow\;
\text{shared nodes undergo no observable mutation}.
\]

## 7. Copy-on-Write: Copying on Write to Protect Snapshots

**Copy-on-write (COW)** is a strategy in which data can be **read through a stable version**, while each update creates a new version/structure or copies the part that needs updating.

In Java, `CopyOnWriteArrayList` is a concrete example: content-modifying operations typically create **a new backing array**; an iterator observes a snapshot at the time it was created and does not reflect subsequent updates.

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

class CopyOnWriteExample {
    public static void main(String[] args) {
        var listeners = new CopyOnWriteArrayList<String>();
        listeners.add("A");
        listeners.add("B");

        Iterator<String> snapshot = listeners.iterator();
        listeners.add("C");

        while (snapshot.hasNext()) {
            System.out.println(snapshot.next());
        }
        // A, B (no C in the iterator snapshot).

        System.out.println(listeners); // [A, B, C]
    }
}
```

### 7.1. When Is COW Reasonable?

COW is often beneficial when **reads are very frequent and writes are very rare**, data is not too large, and readers need snapshots unaffected by updates. Small listener lists, rarely changing configurations, or frequently read rule sets are examples worth considering.

Conversely, for a large list updated continuously, copying the array on every write can cause:

- High allocation rate.
- Memory bandwidth consumption from copying.
- Larger temporary live data when old iterators/snapshots are still held.
- CPU cost disproportionate to simple business logic.

**There is no rule** that "COW is always faster than a synchronized list." The outcome depends on read/write ratio, data size, reader duration, and contention. Benchmarking on a real workload is necessary.

### 7.2. A COW Snapshot Can Still Be Shallowly Immutable

If elements of `CopyOnWriteArrayList` are mutable objects, the iterator snapshot holds **references to the same objects**. Modifying properties of those objects via another alias can still be observed. COW protects **the list structure modified via its methods**, not by deep-copying elements.

## 8. Local Mutation as an Implementation Detail of a Function

A function can use **mutable local variables** while preserving the property of being **observationally pure**: same valid input → same output, without modifying state observable by the caller.

### 8.1. Filtering and Normalizing with a Local Buffer

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

final class NormalizeNames {
    private NormalizeNames() {}

    static List<String> normalizedNonBlank(List<String> names) {
        Objects.requireNonNull(names, "names");
        List<String> result = new ArrayList<>(names.size());

        for (String name : names) {
            // Contract: elements must not be null.
            Objects.requireNonNull(name, "name");
            String cleaned =
                name.strip().toLowerCase(Locale.ROOT);

            if (!cleaned.isEmpty()) {
                result.add(cleaned);
            }
        }

        return List.copyOf(result);
    }
}
```

Properties:

- The function does not mutate `names` or the input `String`s.
- `result` is a mutable container **created by the function itself**, never returned directly.
- The output is an unmodifiable list snapshot with immutable `String` elements.
- Given the same input list not concurrently mutated, the result is **deterministic**.
- Construction and freezing cost scales **linearly** with the number of elements, instead of making a full copy at every step.

The condition **that the input source is not concurrently mutated** is important: if `names` is an `ArrayList` being updated unsynchronized by another thread, the function has no consistent snapshot guarantee merely because it uses effect-free transformations.

### 8.2. Comparing with Stream

```java
import java.util.List;
import java.util.Locale;

static List<String> normalizedNonBlankStream(List<String> names) {
    return names.stream()
        .map(name -> name.strip().toLowerCase(Locale.ROOT))
        .filter(value -> !value.isEmpty())
        .toList();
}
```

The Stream version also produces an unmodifiable output with `Stream.toList()` and does not mutate the input if callbacks are stateless. **You cannot conclude which version is faster from syntax alone.** The JVM can optimize Streams, while a loop allows fine-grained control of allocation/buffers; the choice should be based on clarity and measurement.

Do not try to use `peek` or `map` to mutate an external list outside the pipeline just to "avoid allocation":

```java
// Anti-pattern: hidden side effect in mapper
// List<String> shared = new ArrayList<>();
// names.stream().map(name -> {
//     shared.add(name);
//     return name.strip();
// }).count();
```

Streams have **laziness and optimizations allowed to skip certain callbacks** when the terminal result does not need them. If adding to `shared` has business significance, do not hide it in a mapper.

## 9. Local Accumulation for Map: Fast Updates, Clear Snapshot

Aggregating quantities by SKU is a classic example. Each line item is a value object; the desired result is an **unmodifiable Map**.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record Sale(String sku, long quantity) {
    Sale {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity < 0) {
            throw new IllegalArgumentException("Invalid sale");
        }
    }
}

final class SaleAggregation {
    private SaleAggregation() {}

    static Map<String, Long> quantitiesBySku(List<Sale> sales) {
        Objects.requireNonNull(sales, "sales");
        Map<String, Long> local = new HashMap<>();

        for (Sale sale : sales) {
            Objects.requireNonNull(sale, "sale");
            local.merge(
                sale.sku(),
                sale.quantity(),
                Math::addExact
            );
        }

        return Map.copyOf(local);
    }
}
```

Example:

```java
import java.util.List;
import java.util.Map;

Map<String, Long> totals = SaleAggregation.quantitiesBySku(
    List.of(
        new Sale("PEN", 2),
        new Sale("BOOK", 1),
        new Sale("PEN", 3)
    )
);

System.out.println(totals.get("PEN"));  // 5
System.out.println(totals.get("BOOK")); // 1
```

Here the mutable `HashMap` lives only for a single call. `Map.copyOf` returns an unmodifiable map snapshot; `String` keys and `Long` values have appropriate immutable semantics. `Math.addExact` prevents **`long` overflow from being masked as a negative quantity**; if overflow occurs, the function fails rather than returning a wrong report as a success.

With a hash map having a reasonable key distribution, adding each item usually has near-constant expected cost per item, so total expected time is near \(O(n)\) plus the snapshot cost. However, this is an **algorithmic assessment**, not a guarantee about worst-case hashing or fixed response time.

### 9.1. Using a Collector Instead of a Loop

```java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

static Map<String, Long> quantitiesBySkuStream(
    List<Sale> sales
) {
    return sales.stream()
        .collect(Collectors.collectingAndThen(
            Collectors.toMap(
                Sale::sku,
                Sale::quantity,
                Math::addExact
            ),
            Map::copyOf
        ));
}
```

The Stream snippet expresses the merge via `toMap` and uses a finisher to freeze the result. When run sequentially on valid data, the result has the same meaning as the loop. **Separate the choice of syntax from the choice of cost model:** a Collector can use controlled internal mutation without making the public API mutable.

### 9.2. Why Not Use a Shared `HashMap` Outside a Parallel Pipeline?

```java
// Anti-pattern:
// Map<String, Long> shared = new HashMap<>();
// sales.parallelStream().forEach(sale ->
//     shared.merge(sale.sku(), sale.quantity(), Long::sum)
// );
```

`HashMap` does not support unsynchronized concurrent updates to the same instance. Output can lose updates or corrupt state. If concurrent reduction is truly needed, use a Collector designed for it, such as `groupingByConcurrent` or `toConcurrentMap`, and evaluate contention by key count. **Parallel Stream does not automatically make local mutation thread-safe if you share the container externally.**

## 10. Ownership Boundaries: Local Mutation Must Truly Be Local

Simply creating a `local` variable in a function is not enough to claim the container belongs exclusively to that function. If it assigns `local` to a mutable input or returns a mutable reference externally, aliasing remains.

### 10.1. Mutating Input Is a Side Effect

```java
import java.util.List;

static void unsafeNormalize(List<String> names) {
    names.replaceAll(String::strip); // Mutates list owned by the caller!
}
```

This function has an effect on the input object. It can be appropriate if the contract clearly specifies **in-place update**, but it must not be advertised as a pure transformation returning new data.

### 10.2. Returning a Mutable Buffer Leaks State

```java
import java.util.ArrayList;
import java.util.List;

static List<String> mutableResult(List<String> source) {
    List<String> local = new ArrayList<>(source);
    return local; // After return, caller can mutate the list.
}
```

The function itself may still yield a deterministic result, but it **does not guarantee an immutable output contract**. If the client holds the list across multiple steps, later steps can observe mutations. The solution depends on the domain: return `List.copyOf(local)`, a record containing a snapshot, or explicitly document that the API returns a mutable collection owned by the caller.

### 10.3. Builder Mutation: Safe Within the Construction Window

```text
Construction phase (mutation permitted):
  create -> append -> append -> validate

Publication boundary (freeze/snapshot):
  build -> immutable value

Usage phase:
  read/share/cache -> do not mutate snapshot
```

A **builder** allows constructing a complex result incrementally, then converting it to a value object at the end. A builder **should not directly return its internal mutable array/list** if the result needs to be immutable; it must freeze, defensively copy, or genuinely transfer ownership safely.

Many persistent structure libraries also provide **transient/builder APIs** to perform batches of updates and then make them "persistent". The cost can be lower than creating a persistent version at each step, though the library's contract determines whether the builder may be used across threads or after freezing.

## 11. Estimating Cost Using Complexity Orders

Let \(n\) be the number of source elements and \(u\) be the number of updates:

| Strategy | Typical Update/Batch Cost | Trade-offs |
| --- | --- | --- |
| Copy entire `List` before each append | \(O(n)\) each time at size \(n\); building \(n\) elements becomes \(O(n^2)\) | Easy to keep each state independent, lots of copying |
| Local mutable `ArrayList` + single freeze | Amortized \(O(1)\) append, \(O(n)\) total build, \(O(n)\) freeze | Must not leak buffer during construction |
| Persistent linked list prepend | \(O(1)\) if tail is shared | Access by index can be \(O(n)\) |
| Persistent balanced tree update | Typically \(O(\log n)\) on balanced tree | Path allocation and pointer chasing |
| Persistent vector/trie | Depends on branching, typically updates by tree height | Specific API/implementation costs |
| `CopyOnWriteArrayList` write | Usually copies array proportional to current element count | Great for read-heavy/write-rare, expensive for frequent writes |
| Local mutable `HashMap` + `Map.copyOf` | Expected near \(O(1)\) update, \(O(n)\) freeze | Do not share mutable map during updates |

These orders describe **algorithmic shape**, not fully accounting for cache misses, boxing, GC, contention, serialization, or child object complexity. Two \(O(n)\) algorithms can still differ several-fold in time and memory on the JVM.

### 11.1. Count Copied Elements Instead of Guessing Cost

Suppose we add \(n=10{,}000\) elements using a full-copy-after-each-append strategy. The number of references traversed for copying, if each step copies \(0\) to \(n-1\), is:

\[
\frac{10{,}000\cdot9{,}999}{2}=49{,}995{,}000.
\]

This number is **not the exact bytes allocated** because that depends on representation, headers, alignment, reuse/allocation, and JIT optimizations. It only proves that the **repeated-copy model** has a vastly different scale of work than traversing \(10{,}000\) elements once.

### 11.2. Complexity Order Alone Is Not Enough to Pick a Library

A persistent vector advertised with \(O(\log n)\) updates can still be slower than `ArrayList` copying on a **very small** dataset due to node allocation, reference indirection, and abstraction code. Conversely, when holding many large versions and updating frequently, sharing can sharply reduce memory footprint.

**Choose based on size, read/write ratio, number of concurrently live versions, and dominant operations.** If the workload has many random lookups, a deep structure with poor locality can be a bottleneck; if it is mostly sequential append followed by sequential read, a linear buffer may be reasonable.

## 12. Memory, Allocation Rate, and GC on the JVM

Even when an algorithm is **functionally correct** and has decent complexity, the JVM still must handle:

- **Allocation:** creating objects, arrays, wrappers, and structural nodes.
- **Live set:** the amount of data still referenced and unable to be reclaimed.
- **GC work:** the cost of tracking, scanning, moving, or reclaiming objects depending on the JVM collector.
- **Memory bandwidth:** the amount of data read/written, e.g. copying large arrays.
- **Cache locality:** whether data resides close together in memory or requires following many references.

### 12.1. High Allocation Is Not Always Slow, Nor Is It Free

Modern JVMs have optimizations such as TLAB, JIT compilation, escape analysis, and some allocation elimination capabilities. Therefore, one cannot claim **every small object created in Java causes major GC**. On the other hand, millions of copies of large lists can create non-negligible allocation pressure and memory bandwidth cost.

When evaluating, distinguish:

1. **Potential allocations visible in code**.
2. **Actual allocations performed by the JVM** after optimization.
3. **Actual measured impact** on throughput, latency, and GC pauses.

Do not turn an inference from (1) directly into a performance claim about (3).

### 12.2. Keeping Old Versions Increases the Live Set

A cache application holding 100 snapshots of a large structure will keep a lot of data **ineligible for GC**. With full copying, each snapshot owns its own array. With structural sharing, multiple snapshots can share nodes; however, even a small old version can keep large nodes alive that are still referenced.

Hence a **version lifecycle** policy is needed: how many snapshots to retain, for how long, when to drop references, whether history is needed or only the latest value.

### 12.3. Do Not Forget Off-Heap Data

A direct `ByteBuffer`, memory-mapped file, native buffer, or I/O source with off-heap resources is not managed like an ordinary heap `ArrayList`. Replacing a mutable array with a "read-only view" **does not automatically guarantee** the backing memory is not mutated through another alias, nor does it automatically solve native resource lifecycle.

Ownership, post-publication immutability guarantees, and close/unmap policies must be designed separately. The topic "immutable" addresses data semantics, not automatically every system resource.

## 13. Locality, Boxing, and Data Representation

Performance is not just operation count. Two containers with the same \(n\) elements can differ greatly in how they access RAM/cache.

### 13.1. Primitive Arrays and Wrapper Lists

```java
int[] primitive = {1, 2, 3, 4};
java.util.List<Integer> boxed =
    java.util.List.of(1, 2, 3, 4);
```

`int[]` stores primitive values contiguously in an array; `List<Integer>` abstracts through `Integer`, which can entail multiple references and boxing depending on representation/optimizations. With millions of integers, the difference in memory and locality can be very important.

This does not mean **primitive arrays are always the best choice**: they are mutable, have no persistent API, and require copying if a snapshot must be guaranteed. An option can be a **local mutable** primitive buffer, then outputting an immutable statistical result instead of returning the entire array.

### 13.2. Use Primitive Streams When Only Aggregation Is Needed

```java
import java.util.List;

List<Integer> values = List.of(1, 2, 3, 4);

int total = values.stream()
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(total); // 10
```

`mapToInt` switches to `IntStream` for primitive integer processing. It can avoid some boxing/unboxing steps in intermediate operations. However, the `List<Integer>` source already holds wrappers; optimizing the source/representation may matter more than an isolated change inside the pipeline.

**Numeric domain note:** `IntStream.sum()` has no overflow reporting policy; if computing money, large dataset sizes, or values near numeric type limits, use numeric types and operations with appropriate overflow contracts.

### 13.3. Structural Sharing and Pointer Chasing

A persistent tree can retain old versions very efficiently, but accessing a key requires traversing multiple nodes and references, which does not necessarily have locality as good as iterating an `ArrayList` or primitive array. If the workload mainly reads millions of elements sequentially once, **a linear structure** may be better suited than a multi-node tree.

**Do not confuse** low allocation count with fast CPU access, or low update complexity with low query latency. Measure the dominant operations.

## 14. Immutability and Concurrency: Snapshots Simplify Data Sharing

A contractually immutable object **needs no locks to protect read-only reads of that data**, because no writer is allowed to mutate the object after publication. This can simplify the concurrency model:

```text
                       version S1
                     /      |      \
                 reader A reader B reader C
                        (read-only)

    writer prepares private S2 -> publish S2
                                   |
                              new readers
```

However, **data immutability** and **safe publication of references** are two different questions. If one thread constructs an object and passes the reference to another thread without proper synchronization rules, observing the contents in the other thread can violate visibility expectations. Use mechanisms such as `volatile`, `AtomicReference`, concurrent collections, locks, or publication rules guaranteed by the Java Memory Model.

### 14.1. `AtomicReference` Enables Snapshot Publication

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

record FeatureRule(String key, boolean enabled) {
    FeatureRule {
        Objects.requireNonNull(key, "key");
    }
}

final class FeatureRuleBook {
    private final AtomicReference<List<FeatureRule>> current =
        new AtomicReference<>(List.of());

    List<FeatureRule> snapshot() {
        return current.get();
    }

    void addRule(FeatureRule rule) {
        Objects.requireNonNull(rule, "rule");
        current.updateAndGet(previous -> {
            List<FeatureRule> next = new ArrayList<>(previous);
            next.add(rule);
            return List.copyOf(next);
        });
    }
}
```

What happens?

1. `current` always points to an **unmodifiable** list consisting of `FeatureRule` records with immutable components.
2. Each update creates a new **local buffer** from the old snapshot.
3. `List.copyOf` freezes the new list before publication.
4. `updateAndGet` uses an atomic update mechanism; if multiple writers contend, the lambda may **be invoked again** with the new version.
5. Readers calling `snapshot()` receive a version consistent at the reference level: while they use the old version, writers can publish a new version without mutating the old data.

**Very important note:** because `updateAndGet` may execute the update function multiple times when contention occurs, the callback must **have no external side effects**. Do not send emails, write audit logs as a "once-only" event, or increment business counters inside the callback assuming it runs only once.

### 14.2. Testing the Snapshot Model

```java
import java.util.List;

class SnapshotExample {
    public static void main(String[] args) {
        FeatureRuleBook book = new FeatureRuleBook();

        List<FeatureRule> old = book.snapshot();
        book.addRule(new FeatureRule("new-ui", true));

        List<FeatureRule> current = book.snapshot();

        System.out.println(old.size());     // 0
        System.out.println(current.size()); // 1
        // old.add(...); // UnsupportedOperationException.
    }
}
```

The old and new snapshots are **different versions**, yet readers do not need locks around reading the structure of each snapshot. However, memory for the old snapshot can only be reclaimed when no references keep holding it.

### 14.3. Performance Trade-offs of Full-List Snapshots

`FeatureRuleBook.addRule` copies the entire list on write. If the list has \(n\) elements and there are \(u\) additions, total copy volume scales near \(O(un)\) once the list is around size \(n\), and can become \(O(u^2)\) if built from 0 by individual additions. This model fits when **readers are many, writers are few, and the list is small/medium**; it is not an optimal structure for millions of events written per second.

When write-heavy, consider:

- Creating a **batch snapshot** after multiple changes in a private buffer.
- Switching to a persistent structure with structural sharing.
- Using a concurrent mutable collection with an appropriate synchronization contract.
- Designing a **state-owning actor/worker**, reading via messages/snapshots.

Nothing replaces understanding **read/write ratios and consistency needs**.

## 15. A Snapshot Is Not Automatically a Transaction

Suppose configuration data includes both `rules` and `version`, but the two fields live in two separate mutable variables:

```java
// Anti-pattern if updating each field non-atomically:
// volatile List<FeatureRule> rules;
// volatile long version;
//
// Writer: rules = newRules; version++;
// Reader: reads rules and version at two different times.
```

A reader can see **rules of the new version with the old version number**, or vice versa, depending on ordering and contention. Immutability of each list does not solve updating **multiple components as a single unit**.

### 15.1. Group Related State into One Value Object

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

record RuleSnapshot(long version, List<FeatureRule> rules) {
    RuleSnapshot {
        rules = List.copyOf(rules);
    }
}

final class VersionedRuleBook {
    private final AtomicReference<RuleSnapshot> state =
        new AtomicReference<>(
            new RuleSnapshot(0L, List.of())
        );

    RuleSnapshot snapshot() {
        return state.get();
    }

    void replace(List<FeatureRule> rules) {
        List<FeatureRule> validated = List.copyOf(rules);
        state.updateAndGet(old ->
            new RuleSnapshot(
                Math.addExact(old.version(), 1L),
                validated
            )
        );
    }
}
```

Because `RuleSnapshot` bundles **version and rules** into one object and a single atomic reference is published, readers observe a matching pair. A single `snapshot()` read gives a single consistent state.

**Limitation:** this mechanism is only atomic at the level of the managed JVM reference. It does **not** turn saving to a database, sending notifications, or changing files at the same time into a distributed transaction. External effects require separate consistency mechanisms.

### 15.2. Avoid Mutation in CAS Callbacks

```java
// DO NOT put once-only side effects into the updater:
// state.updateAndGet(old -> {
//     emailSender.send("updated"); // May run more than once!
//     return new RuleSnapshot(old.version() + 1, newRules);
// });
```

The update function in `AtomicReference.updateAndGet` must be written so it **can be evaluated repeatedly** without changing the external world. Once commit succeeds, if an event must be emitted, use a mechanism suited for idempotency or system transactions/outbox.

### 15.3. Immutable Snapshots Only Help When Elements Truly Do Not Change

If `RuleSnapshot.rules` contains other mutable objects instead of immutable `FeatureRule` records, `List.copyOf` still only copies references. One thread can mutate a child object through an alias, leaving the snapshot "stable" at the list level but **unstable in the values of individual elements**. Always verify the required depth of immutability.

## 16. Comparing Four Strategies by Workload

Even for the same task of "updating a configuration table", different workloads can lead to different structures.

### 16.1. Read-Heavy, Very Rare Writes

Example: a few hundred authorization rules read very frequently, changed only when an administrator updates them.

Worth considering:

- Immutable snapshot published via `AtomicReference` or a `volatile` field.
- `CopyOnWriteArrayList` if it is a small listener/rule list and the API fits.
- Lock-free readers reading snapshots; writers bear the cost of creating new versions.

Condition: contains no mutable child objects modifiable via aliases, and the new snapshot is safely published.

### 16.2. Write-Heavy, Little Need to Retain Versions

Example: counting views per SKU, millions of updates in a short period.

If a single worker owns the state, a mutable `HashMap` inside the worker can be simple and effective. If multiple threads must update, consider a concurrent map/atomic counters or partitioning data by worker and merging afterward. **Copying the whole map after every event** is usually a high-cost anti-pattern.

### 16.3. Many Concurrent Versions, Needing Rollback/Undo

Example: an editor with change history or a UI state model with multiple retained versions.

Persistent data structures with structural sharing are worth considering: each step creates a new version, old versions remain valid, and many unchanged elements are shared. However, you must measure:

- Number of retained versions.
- Depth and number of nodes allocated on update.
- Dominant read operations.
- Serialization cost.
- Compatibility with existing Java APIs.

### 16.4. Batch Processing Producing One Output

Example: reading 500,000 order lines, aggregating quantities by SKU, then outputting one report.

It is often worth considering a **mutable local accumulator** + **one-time freeze** or reducing across partitions with private containers. If streaming is required, do not force loading the entire dataset into RAM just to maintain an "immutable everywhere" style.

| Workload | Preferred to Try First | Risks to Measure |
| --- | --- | --- |
| Read-heavy, write-rare | Snapshot/COW | Each write copies a lot, retaining old versions |
| Write-heavy, single owner | Mutable local/owned state | Ownership, publication timing |
| Write-heavy, multiple writers | Concurrent data structure / partition | Contention, update correctness |
| Many concurrently live versions | Persistent structure + sharing | Retained memory, pointer chasing |
| One-shot batch transform | Local builder/buffer then freeze | Peak memory, double buffering |
| Very large primitive sequences | Appropriate primitive array/stream | Boxing, overflow, memory layout |

## 17. Case Study: Immutable Transaction Report While Avoiding Copy on Every Addition

Requirements:

1. Source is a list of decoded and validated transactions.
2. Produce totals grouped by `category`.
3. Do not mutate input, do not allow caller to mutate result data.
4. If addition overflows `long` range, report an error instead of returning a wrong number.
5. Result does not depend on transaction order for **non-negative, non-overflowing** totals.

### 17.1. Value Model

```java
import java.util.Map;
import java.util.Objects;

record Transaction(String id, String category, long cents) {
    Transaction {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(category, "category");
        if (id.isBlank() || category.isBlank() || cents < 0) {
            throw new IllegalArgumentException(
                "Invalid transaction"
            );
        }
    }
}

record TransactionReport(
    Map<String, Long> totals,
    long grandTotalCents
) {
    TransactionReport {
        totals = Map.copyOf(totals);
        if (grandTotalCents < 0) {
            throw new IllegalArgumentException(
                "Negative grand total"
            );
        }
    }
}
```

In the example, `Transaction` and `TransactionReport` use records with components that are primitives, `String`, or defensively copied `Map<String,Long>`. Since both `String` and `Long` are immutable, the result has appropriate snapshot semantics.

### 17.2. Computation Using Local State

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class TransactionReports {
    private TransactionReports() {}

    static TransactionReport summarize(
        List<Transaction> transactions
    ) {
        Objects.requireNonNull(transactions, "transactions");

        Map<String, Long> local = new HashMap<>();
        long total = 0L;

        for (Transaction tx : transactions) {
            Objects.requireNonNull(tx, "transaction");
            local.merge(
                tx.category(),
                tx.cents(),
                Math::addExact
            );
            total = Math.addExact(total, tx.cents());
        }

        return new TransactionReport(local, total);
    }
}
```

Because `TransactionReport` already calls `Map.copyOf` in its constructor, `TransactionReports.summarize` **does not need to copy the Map a second time before creating the record**. In the normal case, it uses a local mutable Map during accumulation, then creates an output snapshot at the boundary.

**Observable effects:** the function does not mutate `transactions`, does not write to files/network, and does not return a mutable map. For the same unchanged input, the function returns a report with the same totals (Map key iteration order is not guaranteed). On overflow, `Math.addExact` throws `ArithmeticException`; it does not return an incorrect result as success.

### 17.3. Standalone Example

The declarations in Sections 17.1 and 17.2 are placed in the same package:

```java
import java.util.List;

class ReportDemo {
    public static void main(String[] args) {
        List<Transaction> source = List.of(
            new Transaction("T1", "BOOK", 1_500L),
            new Transaction("T2", "PEN", 200L),
            new Transaction("T3", "BOOK", 500L)
        );

        TransactionReport report =
            TransactionReports.summarize(source);

        System.out.println(report.totals().get("BOOK")); // 2000
        System.out.println(report.totals().get("PEN"));  // 200
        System.out.println(report.grandTotalCents());    // 2200
    }
}
```

### 17.4. Source Data Consistency Remains a Separate Boundary

If a repository streams transactions from a database and data changes during reading, the report may reflect **a temporally inconsistent set of transactions**. Immutable output only guarantees that **after the report is created, it is not mutated through the API**; it does not automatically create a database snapshot transaction.

The orchestration layer must determine isolation, pagination, versioning, or snapshot time; it must also handle cursor/connection lifecycle, retries, and mid-stream errors. Do not disguise source errors as an empty transaction list.

## 18. Proper Benchmarking: Measure Rather Than Guess

A common question: "Is using immutable data slower than mutable data?" There is no fixed answer for **all structures and workloads**. You must specify:

- Unit of work to measure: **appending one element, building n elements, lookup, or updating k versions**?
- Data size and distribution: small/medium/large, many duplicate keys or few?
- Number of retained versions, read/write ratio, and thread count.
- Optimization target: **throughput, p99 latency, allocation B/op, peak heap, GC pause, or CPU**?
- Do results have the same **observable contract**? Comparing a shared mutable result with a full immutable snapshot can be an apples-to-oranges comparison.

### 18.1. Do Not Benchmark Java with a Single `System.nanoTime`

Simple measurement anti-pattern:

```java
long before = System.nanoTime();
List<Integer> result = inefficientRange(1_000);
long elapsed = System.nanoTime() - before;

System.out.println(elapsed);
```

The `elapsed` figure is an observation of **a single run**, affected by:

- JVM/JIT warm-up and class loading.
- GC, OS scheduling, and CPU temperature.
- Compiler optimizations and dead-code elimination.
- Pre-cached inputs, branch prediction, CPU frequency scaling.
- Measurement resolution and overhead.

It is insufficient to conclude one design is faster than another. For microbenchmarks on the JVM, consider **JMH**.

### 18.2. JMH Benchmark Skeleton

This example is a **measurement code template** and requires adding the **JMH** dependency in a benchmark project; it does **not** run standalone with only the Java standard library:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class ListBuildingBenchmark {
    @Param({"100", "1000"})
    public int size;

    @Benchmark
    public List<Integer> repeatedCopy() {
        List<Integer> result = List.of();
        for (int i = 0; i < size; i++) {
            List<Integer> next = new ArrayList<>(result);
            next.add(i);
            result = List.copyOf(next);
        }
        return result;
    }

    @Benchmark
    public List<Integer> localBuilderThenFreeze() {
        List<Integer> result = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            result.add(i);
        }
        return List.copyOf(result);
    }
}
```

Both benchmarks return the same **unmodifiable List** result type by contract and the same content on valid inputs; the main difference is the construction strategy. JMH consumes the return value from the benchmark to reduce the risk that the JVM eliminates the computation due to no consumer. When actually running, configure appropriately for the environment and also inspect the **GC profiler** (e.g., JMH `-prof gc` option) to observe allocation.

**Do not fill in fabricated benchmark numbers** without actually running measurements in a described environment. An imaginary table of numbers does not help make right design decisions.

### 18.3. Criteria for Reading Benchmark Reports

| Metric | What Does It Help Answer? | Note |
| --- | --- | --- |
| Average time/op | How long does one operation take on average? | Does not represent p99 by itself |
| Throughput | How many operations per unit of time? | Depends on thread count and workload |
| Allocation B/op | How many heap bytes are created per operation? | Can vary with JIT/JDK |
| GC count/time | How much pressure is placed on the garbage collector? | Depends on GC and heap size |
| Peak live heap | Highest live data during execution? | Very important when retaining multiple versions |
| p95/p99 latency | Tail of the latency distribution in the application? | Needs end-to-end measurement, not just microbenchmarking |

### 18.4. Choosing the Right Baseline

A meaningful benchmark should compare **the same business logic**:

- Same inputs, same filtering conditions and error handling.
- Same ordering semantics and result mutability.
- Same conditions for retaining/not retaining old versions.
- Same resource types, thread limits, and parallelism level.
- If a production workload is needed: representative data volume, hot keys, cache hit rate, mutation rate.

It is unfair to compare an algorithm that skips defensive copying against one that must create deep snapshots, and call the first "more optimal" if it **does not preserve the same invariants**.

## 19. Local Mutation and Side Effects: A Subtle Boundary

Functional programming often encourages **referential transparency** — the ability to replace an expression with its value without changing program behavior in valid contexts. A function using a mutable local buffer can still maintain that property with respect to **input data and public results**.

Example:

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squares(List<Integer> source) {
    List<Integer> local = new ArrayList<>(source.size());
    for (int value : source) {
        local.add(Math.multiplyExact(value, value));
    }
    return List.copyOf(local);
}
```

The function above does not modify `source`, does not hand out a mutable list, and does not depend on time or I/O. Given a source list not mutated during execution, the same input yields the same result or the same arithmetic error (if squaring overflows `int`).

Conversely:

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squaresWithAudit(
    List<Integer> source,
    List<String> externalAudit
) {
    List<Integer> local = new ArrayList<>();
    for (int value : source) {
        externalAudit.add("Processed: " + value);
        local.add(value * value);
    }
    return List.copyOf(local);
}
```

The `externalAudit` parameter is a list **owned by the caller**. The function mutates it, so it has an externally observable side effect; the function is no longer pure in the usual sense even though `local` is copied before returning. If auditing is required, orchestrate it at an effect boundary with a clear contract rather than hiding it inside a mapper/computation.

### 19.1. Reduction with Local Effects Is Not Like a Pure Reducer

```java
import java.util.List;

long total = List.of(1L, 2L, 3L)
    .stream()
    .reduce(0L, Math::addExact);
```

Here `reduce` uses a new accumulated value from `(a,b) → a+b`; no external mutable state is needed. For large data volumes or transformations requiring a complex container, `collect` can use **internal mutation managed by the Collector**. Do not create a shared `ArrayList` and call `parallelStream().forEach(shared::add)`, because that bypasses container splitting/merging rules and thread safety.

### 19.2. Avoid Optimizations That Violate Error Contracts

To save a copy, a function might choose to return **the input itself** when no elements need modification. This is only valid if **the input already fully satisfies the output contract**:

```java
// Unsafe if source is mutable while the API promises an immutable result:
// if (noChangeNeeded) {
//     return source;
// }
```

A mutable `List` can be mutated after return; that breaks output immutability. If the contract allows **returning an immutable collection and sharing when appropriate**, `List.copyOf(source)` is a safer API choice: it can reuse an appropriate unmodifiable source while still protecting against structural mutation of a mutable source.

### 19.3. What to Return on Partial Failure?

Suppose a function iterates 100,000 transactions, processes 70,000 records, and then hits bad data. If the code returns the half-built aggregation map as a "completed report", the caller receives **incomplete data**. A policy is needed:

- **Fail-fast:** throw an error with a clear cause, do not publish a report.
- **Accumulated validation:** collect all errors and return a `Result<Errors,Report>` or similar type.
- **Intentional partial result:** return a report structure clearly stating records read, incomplete status, errors, and exact boundaries; do not pretend it is complete.

For all three, local mutation can be the implementation, but **when to publish the snapshot** and **what publication means** is a domain decision requiring testing.

## 20. Immutability Does Not Replace Resource Ownership

An immutable data structure can be shared more easily, but that does not mean every **system resource** accompanying it can be shared indefinitely:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;
import java.util.List;
import java.util.stream.Stream;

final class FileSnapshots {
    static List<String> readLines(Path path) throws IOException {
        try (Stream<String> lines = Files.lines(path)) {
            return lines.toList();
        }
    }
}
```

Here:

- `Files.lines` creates a lazy source that needs closing.
- `try-with-resources` closes the Stream/file resource immediately upon exiting the scope normally or via error.
- `toList()` creates a result list that cannot be modified through the API.
- The result value does not depend on keeping an open file stream after the function returns.

**Limitation:** the result list can be very large and consume RAM; for large files, batch streaming or incremental aggregation in a local container returning **a small statistical value** may be needed. File data on disk may also change while reading; converting to a List does not automatically provide a consistent filesystem snapshot.

### 20.1. Do Not Retain a Mutable Source Just to Avoid Copying

Holding onto a `ByteBuffer`, database iterator, or view pointing to a shared buffer may save immediate allocations but extends **resource/object lifetime**. If data must outlive cursor closing or buffer reuse, you must clearly define the **minimal necessary copy** and ownership.

A "zero-copy" API can be very useful in a pipeline with controlled lifetime and ownership, but it is often **harder to guarantee immutability and safety** if references are freely distributed across the application.

### 20.2. Mutable Data Is Not Always Forbidden from Sharing

Many concurrent APIs such as `ConcurrentHashMap`, synchronized queues, or actor-owned state are designed to mutate safely according to their contracts. However, **thread safety** does not mean **pure**: reading a changing map can yield results that depend on timing. Choose mutable shared state when the business logic truly requires it, and clearly specify the snapshot/version/consistency guarantees for readers.

## 21. Placing Decisions in the Right Design Layer

An application can be divided into three layers of responsibility:

```text
  Adapter / external sources
  ---------------------------------
  data reading, validation, I/O, cursor
                 |
                 v
  Computation layer
  ---------------------------------
  pure functions, immutable input data
  may use mutable local accumulator
  if effects or aliases do not leak
                 |
                 v
  Result publication boundary
  ---------------------------------
  snapshot/defensive copy/version
  complete error/transaction info
                 |
                 v
         Reader / Cache / API
```

An important question is: **when is immutability needed?**

- If the entire algorithm executes within a single function/scope, it can accumulate using local mutation and freeze on return.
- If multiple versions must coexist **concurrently while the algorithm runs**, persistent data structures/structural sharing may be more suitable.
- If many readers observe one snapshot while one writer updates rarely, copy-on-write/snapshot publication may make sense.
- If many writers update continuously, design ownership, concurrency control, data partitioning, or appropriate concurrent structures.

### 21.1. Optimization Must Not Change Semantics

Example 1: a report orders a list of orders **by creation time**. Using `HashSet` to save duplicate-handling cost can destroy ordering and also information about duplicate counts if the business needs to preserve them.

Example 2: a tax calculation requires exact decimals per policy. Converting `BigDecimal` to `double` to reduce allocation can introduce rounding errors outside allowed thresholds.

Example 3: an API result must be independent of source mutation. Returning `Collections.unmodifiableList(source)` instead of `List.copyOf(source)` can cause the result **to change later** when the mutable source is modified.

**Performance only has meaning after preserving the contract.**

### 21.2. Using More Memory Can Make a System Faster

"Fewest allocations" is not always best. Accepting a copy at the snapshot publication step can:

- Reduce reader lock hold time.
- Simplify concurrency logic and prevent races.
- Avoid re-parsing/re-normalizing data repeatedly.
- Enable deterministic caching of results.

Conversely, copying everything on every event can increase latency, GC, and peak heap. Trade-offs must be viewed across the **whole system**, not just at a single method.

## 22. Testing Immutability Contracts, Aliasing, and Results

### 22.1. Input Must Not Be Mutated

```java
import java.util.ArrayList;
import java.util.List;

class SourceUnchangedTest {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(
            List.of("  An ", " BÌNH ", " ")
        );
        List<String> before = List.copyOf(source);

        List<String> normalized =
            NormalizeNames.normalizedNonBlank(source);

        if (!source.equals(before)) {
            throw new AssertionError("Source mutated");
        }
        if (!normalized.equals(List.of("an", "bình"))) {
            throw new AssertionError("Wrong normalized result");
        }
    }
}
```

For inputs containing only `String`, comparing snapshots with `List.copyOf` makes sense. With mutable elements, shallow list comparison may **fail to detect** internal mutations because both lists still point to the same objects; in that case, deep snapshots, immutable value objects, or component-by-component tests are needed.

### 22.2. Output Does Not Change When Mutable Input Changes After the Call

```java
import java.util.ArrayList;
import java.util.List;

class OutputIsolationTest {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("A"));
        List<String> output = List.copyOf(source);

        source.add("B");

        if (!output.equals(List.of("A"))) {
            throw new AssertionError("Output is not a snapshot");
        }

        try {
            output.add("C");
            throw new AssertionError("Output must reject mutation");
        } catch (UnsupportedOperationException expected) {
            // Matches output contract.
        }
    }
}
```

### 22.3. Deeply Immutable Output When Elements Might Be Mutable

```java
import java.util.List;

record SafeLabel(String text) {}

class NestedImmutabilityTest {
    public static void main(String[] args) {
        List<SafeLabel> labels =
            List.of(new SafeLabel("A"), new SafeLabel("B"));
        List<SafeLabel> snapshot = List.copyOf(labels);

        if (!snapshot.equals(labels)) {
            throw new AssertionError("Wrong values");
        }
    }
}
```

With `SafeLabel` containing only `String`, no mutable children need deep copying. However, the test above **does not prove an arbitrary structure is deeply immutable**; it only illustrates choosing component types with clear invariants. For `byte[]` or mutable objects, you must test mutating data through aliases from both the constructor and accessor.

### 22.4. Testing Overflow Errors

```java
import java.util.List;

class OverflowTest {
    public static void main(String[] args) {
        List<Transaction> source = List.of(
            new Transaction("T1", "A", Long.MAX_VALUE),
            new Transaction("T2", "A", 1L)
        );

        try {
            TransactionReports.summarize(source);
            throw new AssertionError("Expected overflow");
        } catch (ArithmeticException expected) {
            // Must not return a negative/overflowed money report as success.
        }
    }
}
```

### 22.5. Testing Snapshots in a Multi-Writer Environment

For `FeatureRuleBook`, tests should:

- Read an old snapshot, update, and verify the old snapshot still retains its original value.
- Have multiple writers update concurrently and verify **no valid changes are lost** per contract.
- Check that the `updateAndGet` callback has no external side effects.
- Retain a controlled number of old snapshots to observe memory retention.
- Not run just once and conclude all execution schedules are race-free.

### 22.6. Test Matrix for Boundaries

| Scenario | What to Verify |
| --- | --- |
| Mutable input list | Function does not mutate source if promised not to |
| Caller mutates source after receiving output | Result snapshot remains unchanged |
| Caller mutates output list | Rejected if API promises unmodifiable |
| Mutable child object components | No alias lets the "snapshot" change later |
| Record containing array | Copy on entry and exit; if needed, content-based equality |
| Source containing `null` | `List.copyOf` rejects; function needs clear handling rule |
| Empty list | Returns empty result per contract |
| Very large data | Does not create excessive copies or exceed memory budget |
| Total amount overflow | Reports error instead of wrong negative number |
| COW iterator | Does not see structural updates after iterator creation |
| Multi-version snapshot | Old/new values do not cross-mutate |
| Concurrent writers updating | No lost updates per CAS/concurrent structure contract |
| Concurrently mutated input | Contract/synchronization yields consistent result |
| Mid-stream I/O error | Does not return fake complete result; closes resources |

## 23. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`final List` is an immutable list." | `final` only fixes the reference; the inner list may be mutable. |
| "Records automatically guarantee deep immutability." | Records can hold mutable arrays/lists/objects, needing defensive copies and invariants. |
| "`List.copyOf` deep-copies every element." | It mainly copies the structure and retains element references. |
| "`Collections.unmodifiableList` always creates a snapshot." | It is usually a view over a backing list; when source changes, the view reflects it. |
| "`List.copyOf` always allocates a new array." | It may reuse an appropriate unmodifiable source. |
| "`Stream.toList()` and `Collectors.toList()` promise the same mutability." | `Stream.toList()` returns an unmodifiable list; `Collectors.toList()` does not promise mutability. |
| "Immutable means absolutely no assignment or mutable locals." | Local mutation can be used if effects/aliases do not leak and results match the contract. |
| "Because code makes a copy, each element addition is \(O(1)\)." | Copying the full `List` on each addition is \(O(n)\) per step and can be \(O(n^2)\) for n constructions. |
| "A persistent structure is a structure stored on disk." | In FP, persistent means old versions remain usable after updates. |
| "Structural sharing uses no memory." | Still allocates new nodes and keeps shared nodes alive while referenced by snapshots. |
| "Every persistent collection has \(O(\log n)\) updates." | Depends on structure: list, tree, trie, vector have different complexities. |
| "Sharing mutable nodes is always safe since only a new branch is added." | If a shared node is mutated, other versions can change as well. |
| "`CopyOnWriteArrayList` suits every concurrent workload." | COW is good for read-heavy/write-rare; frequent writes incur high copy costs. |
| "Concurrent collection means immutable data." | Concurrent APIs allow safe mutation per contract; values can change over time. |
| "An immutable snapshot automatically guarantees database transactions." | It only protects the published value; source consistency must be designed separately. |
| "`AtomicReference.updateAndGet` callback runs only once." | May be re-evaluated when CAS fails; callback must avoid once-only side effects. |
| "Fewer allocations always make a program faster." | Cache locality, contention, GC, CPU, and version retention all affect performance. |
| "Immutability is always slower than mutation." | Depends on workload; sharing, snapshots, and reduced synchronization can bring benefits. |
| "Mutable is always faster and simpler than persistent." | Mutable shared state requires synchronization, ownership, and concurrency testing, which can carry other costs. |
| "JIT always eliminates all short-lived allocations." | Escape analysis only optimizes when conditions fit, not guaranteed for all JVMs/workloads. |
| "Passing a correctness test once proves there is no race." | Races can appear only under different schedules; requires safe contract design and concurrency testing. |
| "One `nanoTime` measurement suffices for performance conclusions." | Needs JMH/representative benchmark, warm-up, forks, and appropriate metrics. |
| "Reading a file into an immutable List means no RAM cost." | Data immutability does not change the memory demand for the entire file content. |
| "Copying the whole object graph is the best way to be immutable." | Deep copy is often expensive, hard for resource lifecycles, and may not preserve alias/identity semantics. |

## 24. Practice Exercises with Solutions

### Exercise 1 — Does `final` Make Data Immutable?

Given:

```java
final List<String> names = new ArrayList<>();
names.add("A");
```

**Question:** is calling `add` valid? Is the data immutable?

**Answer:** `add` is valid; `final` only prevents reassigning the `names` variable, not mutating the `ArrayList`. For an unmodifiable list snapshot, you need `List.copyOf(names)` or an appropriate immutable structure.

### Exercise 2 — Distinguishing Unmodifiable View and Snapshot

```java
List<String> original = new ArrayList<>(List.of("A"));
List<String> view =
    Collections.unmodifiableList(original);
List<String> snapshot = List.copyOf(original);

original.add("B");
```

**Question:** what do `view` and `snapshot` contain?

**Answer:** `view` reflects `[A,B]` because it points to the backing list; `snapshot` stays `[A]` because it creates a structural snapshot independent of subsequent modifications to the mutable source. Both disallow modification **through the returned result itself**.

### Exercise 3 — Identifying Shallow Copy

```java
MutableNode node = new MutableNode("A");
List<MutableNode> snapshot = List.copyOf(List.of(node));
node.label = "C";
```

**Question:** what is `snapshot.get(0).label`?

**Answer:** `"C"`. `List.copyOf` keeps the reference to `MutableNode` and does not deep-copy child objects. To remain unchanged later, use a `record` containing `String` or copy each element into a value object.

### Exercise 4 — Calculating Complexity of Full-List Copying

A loop adds \(n\) elements. At iteration \(i\), it creates `new ArrayList<>(result)` where `result` currently holds \(i\) elements, then adds the new element. Compute the order of total references copied.

**Answer:**

\[
\sum_{i=0}^{n-1} i=\frac{n(n-1)}{2}=O(n^2).
\]

Replacing this with one local `ArrayList`, adding all elements, and calling `List.copyOf` once builds the list with total work linear in \(n\) in the usual ArrayList model.

### Exercise 5 — Writing a Function Returning an Immutable List

Given `List<String> raw` of non-null names. Remove empty names after `strip` and return an unmodifiable result; do not mutate `raw`.

**Suggested answer:**

```java
static List<String> cleaned(List<String> raw) {
    List<String> local = new ArrayList<>(raw.size());
    for (String text : raw) {
        String value = text.strip();
        if (!value.isEmpty()) {
            local.add(value);
        }
    }
    return List.copyOf(local);
}
```

The function uses local mutation, does not leak the buffer, and the result has snapshot semantics for the list structure. If the source can contain `null`, you must clearly define whether to reject or normalize it rather than silently guessing.

### Exercise 6 — Record Containing an Array

```java
record Data(byte[] bytes) {}
```

**Question:** why cannot this record be considered deeply immutable? What needs fixing?

**Answer:** the caller can mutate the array passed to the constructor or the array retrieved through the accessor. Copying is needed at both boundaries:

```java
record Data(byte[] bytes) {
    Data {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

Handle `null` per contract (e.g., `Objects.requireNonNull`). If value equality by array content is needed, define consistent `equals`/`hashCode` using `Arrays.equals`/`Arrays.hashCode` or change the representation.

### Exercise 7 — Are Mutable Locals Always Impure?

```java
static int sum(int[] values) {
    int local = 0;
    for (int value : values) {
        local += value;
    }
    return local;
}
```

**Question:** does `local += value` automatically make the function impure?

**Answer:** no. `local` is private state of the call and is not leaked; if the input array is not mutated during execution, the function returns a deterministic result for the data. However, `int` addition can overflow per Java modulo arithmetic; if the contract requires overflow detection, replace it with `Math.addExact` or an appropriate numeric type. If another thread mutates the input array concurrently, determinism is no longer guaranteed.

### Exercise 8 — Why Is `CopyOnWriteArrayList` Not the Choice for Every Dataset?

A system has a list of one million elements and continuously adds thousands of items per second. Should `CopyOnWriteArrayList` be used by default because it is "thread-safe and easy to read"?

**Answer:** not by default. Each write operation typically copies a large array, causing allocations, memory bandwidth usage, and memory retention. COW fits **read-heavy/write-rare** better. For write-heavy workloads, consider concurrent collections, partitioning, batch updates, or another ownership model, then measure with a real workload.

### Exercise 9 — Choosing a Structure for Undo History

An editor needs to retain 100 versions of a large document tree, where each operation usually changes only a small branch. Which strategy should be considered?

**Answer:** a persistent tree or a structure with **structural sharing** is worth considering; it can reuse most immutable nodes between old and new versions. You must measure allocation of new nodes, retained memory when holding multiple versions, traversal locality, and serialization requirements.

### Exercise 10 — Bug from Shared Mutable Map in Parallel Stream

```java
Map<String, Long> totals = new HashMap<>();

sales.parallelStream().forEach(sale ->
    totals.merge(sale.sku(), sale.quantity(), Long::sum)
);
```

**Question:** what is the design bug? Give two ways to fix it.

**Answer:** the mutable `HashMap` is updated concurrently by multiple threads without thread-safety guarantees and can lose data. You can (1) use a sequential Stream and a local map, freezing after merging; or (2) use a Collector with an appropriate concurrency contract, e.g., `toConcurrentMap` with a proper merge function. Overflow and contention must be considered, not just changing the Map type.

### Exercise 11 — Snapshot with `AtomicReference`

A class uses `AtomicReference<List<FeatureRule>>` and `updateAndGet` to add rules. Why should an audit event not be recorded directly inside the updater lambda?

**Answer:** when multiple writers contend, CAS can fail, causing the updater function to be re-evaluated. The audit event could be recorded **multiple times** while only one final update is published. Lambdas should avoid side effects; place auditing at the orchestration layer with a once-only recording/execution mechanism as required.

### Exercise 12 — Integrity Across Multiple Fields

An application stores `volatile List<Rule> rules` and `volatile long version` and updates both fields separately. Why can a reader observe a mismatched pair?

**Answer:** because two separate writes/reads **are not an atomic update of the pair**. Put both into an immutable `RuleSnapshot(version, rules)` record and publish via a single `AtomicReference<RuleSnapshot>`; each `get()` reads an object-level consistent version.

### Exercise 13 — Overflow Case in Money Report

```java
List<Transaction> source = List.of(
    new Transaction("A", "BOOK", Long.MAX_VALUE),
    new Transaction("B", "BOOK", 10L)
);
```

**Question:** should `TransactionReports.summarize(source)` return a negative report or throw an error?

**Answer:** per the contract in Section 17, it must **report an error**; `Math.addExact` throws `ArithmeticException` on overflow. Do not falsify the report just to continue the calculation.

### Exercise 14 — Is the Performance Measurement Fair?

Benchmark A creates a mutable `ArrayList` and returns it; benchmark B creates a `List.copyOf` snapshot and returns an unmodifiable list. A is faster. Can we conclude "immutable is always slower"?

**Answer:** no. A and B **do not have the same contract**: mutable output differs from an immutable snapshot. To evaluate construction strategies, compare approaches that **both return an unmodifiable snapshot**, such as repeated-copy vs local-builder-then-freeze, while inspecting input distribution, allocation, and GC.

### Exercise 15 — Reading a Large File and Memory Budget

An application reads a file of tens of GB just to count non-empty lines. Is `Files.lines(path).toList()` needed to "preserve immutability"?

**Answer:** no. You can read a Stream inside a `try-with-resources` scope and use an aggregation:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonBlank(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
```

The result is a `long` (meaningfully an immutable value), not the entire list of lines, avoiding holding the file content in RAM. The source still must be closed; file read errors must be propagated/handled per contract rather than treating the file as having zero lines.

### Exercise 16 — Does Structural Sharing Guarantee Deep Immutability?

Two versions of a persistent vector share elements of type `MutableNode`. Somewhere, `node.label` is mutated. Is "old version does not change" still guaranteed?

**Answer:** in terms of **vector structure** it may remain intact, but **values observed through elements** change if both versions share the same `MutableNode`. Structural sharing is safe for preserving deep immutability semantics only when shared elements undergo no observable mutation or have strict ownership.

### Exercise 17 — Choosing a Strategy by Workload

Choose between snapshot/COW, mutable local accumulation, and persistent data structures for:

1. A list of 40 listeners, read thousands of times per minute, added/removed a few times per day.
2. A system ingesting 1 million events in a batch, needing only a final report.
3. State history of an editor requiring 200 undo steps, each changing a small part.

**Answer:** (1) COW/snapshot is a good candidate; (2) local mutable accumulation then freeze once, or partition/merge as needed; (3) persistent structure with sharing is a good candidate. All three still require evaluating actual sizes, semantics, memory retention, and benchmarks.

## 25. Checklist for Designing Immutable Data Within Resource Limits

1. **Identify which values must be immutable at boundaries**: APIs, caches, events, data shared across threads, or history versions?
2. **Distinguish `final` from object immutability**: a final field does not protect mutable child objects.
3. **Inspect depth of immutability**: do lists, maps, records, arrays, or object graphs still have any mutable alias?
4. **Choose snapshot over live view when temporal stability is needed**: `List.copyOf` differs from `Collections.unmodifiableList`.
5. **Understand specific Java API contracts**: `Stream.toList`, `Collectors.toList`, `List.copyOf` are not completely equivalent.
6. **Do not deep-copy reflexively**: choose precisely which parts need copying and which are already immutable value objects.
7. **Do not copy the entire collection after every append** when the goal is only building the final result; check for \(O(n^2)\) risk.
8. **Use local mutable buffers when appropriate**: do not leak references while mutating and freeze only once at the boundary.
9. **Keep ownership clear**: who may mutate input, output, builder, backing array, and child objects?
10. **If multiple versions are needed, consider structural sharing** instead of repeated full copies; verify complexity of the specific structure type.
11. **If read-heavy/write-rare, consider COW/snapshot publication**, but measure memory retention and write cost.
12. **If write-heavy, consider owned mutable state/concurrent structures/batching** instead of creating a full snapshot per event.
13. **Do not use a mutable shared accumulator in a parallel stream** unless the API and synchronization strategy are properly designed.
14. **Use safe publication when sharing across threads**: `AtomicReference`, `volatile`, locks, or mechanisms per the Java Memory Model.
15. **Do not put side effects in CAS updaters**: the lambda may be re-evaluated under contention.
16. **Group multiple fields requiring consistency into a single snapshot object** if callers must read them as an atomic version.
17. **Manage old versions**: caches/histories/iterators can extend the live set and GC pressure.
18. **Evaluate representation**: primitive arrays, boxing, locality, pointer chasing, off-heap memory, and ownership.
19. **Do not ignore arithmetic and data errors**: handle overflow, `null`, incomplete results, and fail-fast/partial result contracts.
20. **Do not conflate immutability with non-blocking I/O or transactions**: data sources, cursors/files, and infrastructure consistency require separate policies.
21. **Measure the right workload with JMH or appropriate application metrics**: warm-up, forks, allocation, GC, throughput, and tail latency.
22. **Compare only implementations with the same semantics** regarding mutability, ordering, precision, error handling, and snapshots.
23. **Write tests for aliasing, invariants, and concurrency**: unchanged input, unmodifiable output, nested values, overflow, and version consistency.
24. **Prioritize understandable designs that honor contracts**: optimize only after measured data and clear resource constraints.

**Conclusion:** Immutable data reduces aliasing and simplifies sharing, testing, and reasoning — but **creating full copies at every step is not the only way to achieve those benefits**. When only a final result is needed, **a mutable local accumulator followed by an immutable snapshot** is often a balanced design. When multiple versions must stay alive concurrently, **persistent data structures with structural sharing** can save copying; when reads are frequent and writes are rare, **copy-on-write** can be advantageous. Each option carries different memory, GC, cache access, resource, and concurrency costs. Preserve the **observable contract**, choose structures according to the **real workload**, and use **benchmarks alongside tests** to decide rather than turning "immutable" or "mutable" into an absolute slogan.
