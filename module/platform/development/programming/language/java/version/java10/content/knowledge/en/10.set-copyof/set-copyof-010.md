# Possibility of Reusing a Suitable Source Set When Using `Set.copyOf`

## 1. Core Issue and Objectives

Since **Java 10**, `Set.copyOf(Collection<? extends E>)` creates an **unmodifiable `Set`** from the elements of a `Collection`. An important characteristic of this API is that it **does not necessarily allocate and copy a brand-new set on every call**: when the input collection is already a suitable **unmodifiable Set**, the implementation may **reuse the source set itself**.

This is both an optimization opportunity and a point easily misunderstood:

- **Contracts you can rely on:** the result forbids structural modification; subsequent changes to the source collection are not reflected in the resulting set; the result cannot contain `null`.
- **Details you must not rely on:** whether the JVM allocates a new `Set`, whether `result == source` is `true`, what the concrete implementation class is, or in what order elements are iterated.

In modern Java, you should not write business logic based on the **object identity** of collections produced by `Set.of` and `Set.copyOf`. The right question is: **do the data and behavior satisfy the contract?** rather than **was a new object allocated every single time?**

After this lesson, you will be able to:

1. Explain when `Set.copyOf` *may* reuse a suitable unmodifiable source set.
2. Distinguish an **unmodifiable set created by a factory** from an **unmodifiable view** wrapping a mutable source set.
3. Understand why `Set.copyOf` from a mutable source must produce a **structural snapshot independent of subsequent changes**.
4. Avoid drawing conclusions from `==`, `System.identityHashCode`, iteration order, or implementation class names.
5. Handle `null`, duplicate elements, mutable elements, generics, equality/hashing, and multi-threaded scenarios.
6. Run a Java 17+ example with deterministic stdout that does not depend on optimization details of a particular JDK.

**Knowledge scope:** covers only rules and APIs still applicable in current Java. `Set.of` (Java 9+) is used as input examples; `Set.copyOf` (Java 10+) is the focus.

## 2. The `Set.copyOf` Contract in Java

Declaration:

~~~java
static <E> Set<E> copyOf(Collection<? extends E> coll)
~~~

Breakdown:

| Part | Meaning |
| --- | --- |
| `<E>` | Generic element type parameter. |
| `Collection<? extends E>` | Source may be a `Set`, `List`, or other suitable collection; **does not have to** be a `Set`. |
| `coll` | Source reference; must be **non-`null`**. |
| Returned `Set<E>` | A set that does not permit structural additions, removals, or updates through the result itself. |
| Data | Contains the source's elements with set semantics (no duplicates under equality). |
| After source changes | The resulting set **does not reflect** later element additions, removals, or structural changes on the source. |
| `null` | `null` source or `null` element → `NullPointerException`. |
| Source is already an unmodifiable `Set` | Per the *Implementation Note*, calling `copyOf` **generally does not need** to create a copy. |

The `Set.copyOf` documentation also specifies: if the source collection has duplicate elements, the result keeps **an arbitrary representative element** from each group of equal elements. No promise is made on which element is chosen when distinct objects return `true` from `equals`.

Remember to separate two layers of information:

- **API contract:** unmodifiability, resulting set contents, independence from source changes, NPE on `null`.
- **Implementation Note:** optimization typically avoids copying if the input collection is already a suitable unmodifiable `Set`.

An *Implementation Note* **does not turn reusing the same instance into a guarantee that applications may depend on**.

## 3. What Does "Reusing the Source Set" Mean?

### 3.1. Creating an Unmodifiable Copy from an Already Stable Source

~~~java
import java.util.Set;

// Inside a method:
Set<String> source = Set.of("alpha", "beta");
Set<String> result = Set.copyOf(source);
~~~

`Set.of` returns an unmodifiable `Set`. If the runtime recognizes that `source` already meets the required conditions, it **may** keep the same `source` instance when returning `result`. There is no need to allocate another structure holding the exact same `"alpha"`, `"beta"` elements.

However, **do not assert**:

~~~java
// Must not be used as an invariant or required condition:
boolean mustReuse = (source == result); // NOT guaranteed to be true
~~~

What is true, stable, and testable:

~~~java
System.out.println(source.equals(result)); // true
System.out.println(result.size());          // 2
System.out.println(result.contains("alpha")); // true
~~~

Here `equals` confirms **both sets have the same elements**. It does not care whether the runtime allocated a new instance or reused `source`.

### 3.2. The Resulting Set Is Always Unmodifiable

~~~java
var source = Set.of("alpha", "beta");
var result = Set.copyOf(source);

// result.add("gamma"); // At runtime: UnsupportedOperationException
~~~

`Set<E>` declares `add`, so the call above **compiles**; it throws `UnsupportedOperationException` at runtime because the result is unmodifiable.

For `Set.of` and `Set.copyOf`, structural mutation methods are rejected per contract. Do not rely on "no-op" mutation calls to infer exception behavior across other unmodifiable collections, because individual implementation contracts may differ.

### 3.3. An Empty Set May Also Be Reused

~~~java
var emptySource = Set.<String>of();
var emptyResult = Set.copyOf(emptySource);

System.out.println(emptyResult.isEmpty()); // true
~~~

Runtimes may optimize empty or small sets specially. Yet **do not guess caching mechanisms**, object allocation counts, or identity based on size 0, 1, or 2. The contract only requires a compliant result.

### 3.4. A `Set.copyOf` Result Is Also a Suitable Source for Subsequent Calls

~~~java
var first = Set.copyOf(Set.of("read", "write"));
var second = Set.copyOf(first);
var third = Set.copyOf(second);

System.out.println(first.equals(second)); // true
System.out.println(second.equals(third));  // true
~~~

Chained calls are valid. The runtime is allowed to skip redundant copying because these sets are already suitable unmodifiable results. **You do not need to force creating a new copy** through an intermediate mutable collection if the goal is merely obtaining an unmodifiable set.

This is very practical across service layers, DTOs, or constructors: each layer can call `Set.copyOf` as a **contract-normalizing step** without knowing whether an earlier layer already froze the set.

## 4. The Opposite Case: A Mutable Source Requires a Stable Snapshot

Suppose the source is a `HashSet`:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

// Inside a method:
var mutable = new HashSet<>(List.of("one", "two"));
Set<String> snapshot = Set.copyOf(mutable);

mutable.add("three");

System.out.println(mutable.contains("three"));  // true
System.out.println(snapshot.contains("three")); // false
~~~

A valid `Set.copyOf(mutable)` must **not change structurally** merely because `mutable` gains another element later. That is why a snapshot independent of the backing mutable set is required.

If `Set.copyOf` simply returned `mutable` itself, this example would break the contract: the result would be modifiable and would reflect `mutable.add("three")`. Optimization can never sacrifice correctness.

### 4.1. Two Questions When Deciding Whether Reuse Is Possible

**Question 1:** Does the source object already reject updates through itself?

**Question 2:** Is the source set **stable in membership**, or can it still be updated via another reference/backing collection?

A `Set` that appears "unmodifiable" through one reference can still **change indirectly** if it is a view wrapping a mutable source. Therefore, understanding **unmodifiable views** is essential before concluding a source can be safely reused.

## 5. Factory-Created Unmodifiable `Set` vs. Unmodifiable View

### 5.1. `Set.of`: Unmodifiable Source with No Mutable Backing Set

~~~java
var fixed = Set.of("A", "B");
var result = Set.copyOf(fixed);
~~~

`fixed` is not a read-only view over a `HashSet` being updated externally. It is a factory-created set that is structurally unmodifiable. This is the clearest example of a **suitable source where the runtime can take advantage of reuse**.

Do not equate "structurally unmodifiable set" with "completely immutable elements": if `fixed` holds mutable objects, those objects' states can still change. Section 9 explains this.

### 5.2. `Collections.unmodifiableSet`: A Pass-Through View Over the Source

~~~java
var backing = new HashSet<>(List.of("A", "B"));
Set<String> view = Collections.unmodifiableSet(backing);

backing.add("C");
System.out.println(view.contains("C")); // true
~~~

`view` blocks `view.add(...)`, yet **does not isolate contents** from changes made through `backing`. It is a **live view**, not a snapshot.

If you need to freeze the data:

~~~java
var backing = new HashSet<>(List.of("A", "B"));
var liveView = Collections.unmodifiableSet(backing);
var snapshot = Set.copyOf(liveView);

backing.add("C");

System.out.println(liveView.contains("C")); // true
System.out.println(snapshot.contains("C")); // false
~~~

Because `snapshot` must not reflect structural changes to `liveView` after copying, the runtime must satisfy that constraint. When the backing collection can change, **do not infer from the word "unmodifiable" on a view that `Set.copyOf` will return the exact `view` reference**.

Exact points to remember:

- Javadoc notes that when the source is an unmodifiable `Set`, `copyOf` **generally** does not create a copy.
- Yet a view wrapper can be **unmodifiable from the outside** while **not immutable in membership** because the source is mutated through another reference.
- The contract of not reflecting source changes takes precedence over any optimization assumption. **User code must not assume reuse for a view with a mutable backing collection**.

### 5.3. Comparing Three Kinds of Sources

| Source Passed to `Set.copyOf` | Membership Mutability | Practical Meaning |
| --- | --- | --- |
| `Set.of("A", "B")` | Structurally unmodifiable through source | Runtime may reuse instance; identity not guaranteed. |
| `Set.copyOf(...)` from valid data | Structurally unmodifiable | Suitable for potential reuse on subsequent calls. |
| Mutable `HashSet` or `LinkedHashSet` | Elements can be added/removed | Result is a snapshot immune to later changes. |
| `Collections.unmodifiableSet(hashSet)` | View can change if `hashSet` is mutated | Requires a snapshot per contract; do not assume reuse. |
| Custom read-only Set | Depends on actual contract and backing structure | Do not guess identity; verify behavior guaranteed by API. |

An **unmodifiable view** remains useful if the goal is giving readers read-only access to **always-current data**. Yet it does not replace `Set.copyOf` when you want to freeze a state.

## 6. Rely on Equality, Not Reference Identity

### 6.1. What Does `Set.equals` Say?

Two Sets are equal according to `equals` when they have the same size and contain the same elements under Set equality, **independent of iteration order**.

~~~java
Set<String> left = Set.of("north", "south");
Set<String> right = Set.copyOf(left);

System.out.println(left.equals(right));  // true
System.out.println(right.equals(left));  // true
~~~

That is what applications can rely on. It represents data and does not depend on runtime details.

### 6.2. `==` Only Checks Same Instance, and Must Not Be Used as a Contract

~~~java
// A technical experiment one might observe, not a guarantee:
boolean sameReference = (left == right);
~~~

`sameReference` may be `true` or `false` depending on implementation, JDK version, and how the source was built. Never write tests like:

~~~java
// WRONG EXPECTATION: assert source == Set.copyOf(source);
// WRONG EXPECTATION: assert source != Set.copyOf(source);
~~~

Both **"always the same object"** and **"always a new object"** are assumptions not guaranteed by Javadoc.

### 6.3. Value-Based Instances and What to Avoid

Sets produced by `Set.of`/`Set.copyOf` are described as **value-based**. Therefore:

- Do not use `==`/`!=` to drive business decisions or copy counts.
- Do not use `System.identityHashCode(result)` as a durable identifier.
- Do not use a factory Set instance itself as a **monitor lock** with `synchronized(result)` for thread coordination.
- Do not build caches assuming every `Set.copyOf` with identical contents returns the exact same instance.

Use `equals`/`hashCode` in the value sense; if a synchronization lock is needed, create a dedicated lock object independent of value-based collections.

~~~java
private final Object lock = new Object();

// Placed inside an appropriate class:
void doWork() {
    synchronized (lock) {
        // operation needing protection
    }
}
~~~

The snippet above is not synchronization needed just to *read* an immutable dataset; it illustrates avoiding using a value-based collection as a lock.

## 7. Possible Memory Optimizations, Not a Guaranteed Metric

One motivation for `copyOf` is making it easy to produce an **unmodifiable collection value** at API boundaries. For a source already satisfying the contract, an implementation may:

- Return the existing instance directly without copying elements.
- Use a storage representation optimized for an unmodifiable `Set`.
- Reuse internal representations for empty or small sets.
- Choose to allocate a new object if the implementation needs or prefers to.

Yet Javadoc **does not guarantee** any of the following:

1. Zero allocation in all unmodifiable source cases.
2. Always O(1) time complexity.
3. Specific memory consumption.
4. Concrete runtime classes, such as internal JDK class names.
5. Element traversal counts or hash implementation details.
6. The source set and returned set always being the same reference.

**Right optimization mindset:** use `Set.copyOf` at data boundaries per contract; if performance truly matters, measure with benchmarks tailored to your workload, JDK version, and data size rather than checking `==` or guessing how many times Java copies.

### 7.1. Do Not "Optimize" Yourself by Skipping Snapshot When Source Is Mutable

~~~java
static Set<String> publish(Set<String> incoming) {
    return Set.copyOf(incoming);
}
~~~

This snippet is appropriate when `publish` must return an unmodifiable set isolated from subsequent modifications to `incoming`. Do not replace it with `return incoming;` just to "save a copy", as that leaks a mutable source.

When a caller passes `Set.of(...)`, the implementation **has the opportunity to skip copying**. When a caller passes a `HashSet`, correctness requires a snapshot. Thus `copyOf` is very useful for **standardizing the contract at a single boundary**.

## 8. Conditions Making a Source Unsuitable for Blind Reuse

### 8.1. Contains `null`

~~~java
var nullable = new HashSet<String>();
nullable.add(null);

// Set.copyOf(nullable); // NullPointerException at runtime
// Set.copyOf(null);     // NullPointerException at runtime
~~~

`Set.copyOf` does not automatically strip `null`, turn it into an empty set, or return the contract-violating source. It **rejects** a `null` source or `null` element.

A `HashSet` source can hold `null`, whereas a set created by `Set.copyOf` cannot; this is a contract difference to handle at data boundaries.

### 8.2. Source Is a `Collection` Rather Than a Set

~~~java
var input = List.of("x", "x", "y");
var result = Set.copyOf(input);

System.out.println(result.size());         // 2
System.out.println(result.contains("x"));  // true
System.out.println(result.contains("y"));  // true
~~~

A `List` can contain duplicates, whereas a `Set` cannot. Hence `Set.copyOf(List.of("x", "x", "y"))` produces a result with two distinct elements. It cannot simply return the same `input` reference because it is not a `Set` and contains duplicates.

If two distinct objects are equal under `equals`, the implementation may keep **an arbitrary representative**. If business logic requires "prefer the latest record" or "prefer the active status", choose your rule explicitly before converting to a Set.

### 8.3. Using `Set.of` with Duplicate Elements Has a Different Rule

~~~java
// Set.of("x", "x"); // throws IllegalArgumentException
~~~

Difference:

- `Set.of("x", "x")`: throws `IllegalArgumentException` due to duplicate arguments.
- `Set.copyOf(List.of("x", "x"))`: succeeds, resulting in one `"x"`.

Do not treat `Set.copyOf` as a syntactic variant of `Set.of`; they have different policies for inputs containing duplicates.

### 8.4. Custom Set Mutated Through Another Path

A custom `Set` implementation might reject `add` while reading data from mutable external state. Calling `Set.copyOf` does not permit assuming that set is *deeply immutable* or that its exact instance can be returned. Any optimization must obey the **observable behavior** promised by the API.

## 9. `Set.copyOf` Is a Shallow Copy, Not Element Immutability

Whether the runtime copies the structure or reuses the source set instance, the elements can still be the **exact same objects**:

~~~java
class Label {
    private String name;

    Label(String name) {
        this.name = name;
    }

    void rename(String next) {
        name = next;
    }

    String name() {
        return name;
    }
}
~~~

Inside a method:

~~~java
var label = new Label("draft");
var source = Set.of(label);
var snapshot = Set.copyOf(source);

label.rename("edited");
System.out.println(snapshot.iterator().next().name()); // edited
~~~

In this example `Label` does not override `equals`/`hashCode`, so changing `name` does not change the object's identity-based equality. Even so, the observable **element** state changed. This proves **unmodifiable Set does not mean immutable element**.

### 9.1. Exercise Extreme Caution with Mutable Hash/Equality Keys

If a `Set` element mutates state used in `equals` or `hashCode` while belonging to the set, Set behavior can become **undefined under the contract**. Even a `contains` call might fail to find an element that is still visible during iteration.

This limitation applies whether the set is `HashSet`, `Set.of`, or `Set.copyOf`. Reusing or copying **does not fix a flawed element design**.

Recommendation: use immutable values like `String`, `UUID`, immutable records, or classes with stable equality/hashing as Set elements. When freezing a list of mutable objects, map each element into a **suitable immutable value** before creating the Set.

### 9.2. Immutable Value Type Example

~~~java
record Role(String code) {
    Role {
        java.util.Objects.requireNonNull(code);
    }
}

// Inside a method:
var roles = Set.copyOf(List.of(new Role("READ"), new Role("WRITE")));
~~~

With `Role` holding only an immutable `String`, the Set holds elements with normally stable state. If a record holds a reference to a mutable `List`, you must still defensively copy in the constructor; `record` does not automatically deep-freeze every component.

## 10. Iteration Order Is Not Part of the Guaranteed Result

Even when the source is an insertion-ordered `LinkedHashSet`, `Set.copyOf` returns a **Set with no guaranteed iteration order**. The runtime may use another representation or reuse a suitable source at its discretion.

~~~java
var orderedSource = new java.util.LinkedHashSet<String>();
orderedSource.add("first");
orderedSource.add("second");

var result = Set.copyOf(orderedSource);

// Do not use result.toString() print order as an invariant test.
System.out.println(result.contains("first"));  // true
System.out.println(result.contains("second")); // true
~~~

If order is a business requirement, separate the two needs:

- **Unmodifiable membership set:** `Set.copyOf` is suitable.
- **Maintaining a specific order:** use a structure with an ordering contract designed for that purpose, or produce a sorted result list.

Do not add a test assuming `Set.copyOf` always iterates in `LinkedHashSet` order merely because one run happened to do so.

## 11. Concurrency: Do Not Interpret Reuse as an Atomic Snapshot

A `Set` returned by `Set.copyOf` cannot be structurally modified through its own API, yet **the process of copying from a source being mutated concurrently** is not automatically synchronized.

Dangerous scenario:

~~~java
var shared = new HashSet<String>();
// Thread 1: Set.copyOf(shared);
// Thread 2: shared.add("new");
~~~

Without a protocol protecting the source, data can change uncontrollably during traversal/copying. `Set.copyOf` **is not an atomic snapshot transaction** over a `HashSet` undergoing concurrent modifications.

Solutions depending on the application:

1. Read/copy under the same lock protecting the source.
2. Pass a snapshot already created safely by the data-owning component.
3. Use a concurrent collection or copy-on-write data design as appropriate, while still understanding that structure's own snapshot semantics.
4. Ensure *safe publication* of data across threads; do not assume a factory method solves every memory visibility issue automatically.

If the source is truly structurally unmodifiable and immutable elements have been safely published, whether the runtime reuses or allocates a new copy does not alter business requirements: observed data remains stable.

## 12. Choosing APIs in a Project

| Problem | Suitable API | Why |
| --- | --- | --- |
| Known small set of elements inline | `Set.of("A", "B")` | Creates an unmodifiable Set directly; no mutable backing collection. |
| Receiving a collection of unknown mutability, wanting normalized output | `Set.copyOf(input)` | Guarantees a structurally unmodifiable Set and contracted snapshot; opportunity to reuse suitable sources. |
| Already have `Set.copyOf` from a prior layer, need to ensure contract at next layer | `Set.copyOf(previous)` | Valid, likely avoids redundant copying; no need for identity checks. |
| Want readers to see latest updates of an internal source without allowing edits via view | `Collections.unmodifiableSet(backing)` | Creates a live view; **not a snapshot**. |
| Need to continue adding/removing elements | `HashSet` or suitable mutable collection | `copyOf` is not for mutating data. |
| Source has duplicate elements and a Set result is needed | `Set.copyOf(collection)` | Deduplicates by equality; retained representative may be arbitrary. |
| Need meaningful ordering | `List`/`SequencedSet` or a structure with a proper ordering contract | `Set.copyOf` does not promise iteration order. |
| Mutable element data | Convert to immutable values first, then `Set.copyOf` | Structural copy does not provide deep immutability. |

### 12.1. Pattern for Constructors or Data-Returning APIs

~~~java
import java.util.Collection;
import java.util.Set;

public final class Permissions {
    private final Set<String> codes;

    public Permissions(Collection<String> incoming) {
        this.codes = Set.copyOf(incoming);
    }

    public Set<String> codes() {
        return codes;
    }
}
~~~

In this example:

- The constructor protects the resulting set from structural changes if the caller keeps mutating `incoming`.
- If the caller passes `Set.of(...)` or an equivalent unmodifiable Set, the implementation may avoid unnecessary copying.
- The getter returns the stored unmodifiable set directly without exposing an internal mutable collection.
- The `null` policy is enforced by `Set.copyOf`: missing data is not silently turned into another value.

If permission codes have a business ordering or must store duplicates, using a Set is the wrong data model, not a flaw in `copyOf`.

## 13. Complete Java 17+ Program and Stable Stdout

Create the file **`SetCopyReuseDemo.java`**. The program **does not** print `source == result` because that is not an outcome guaranteed by the JDK. Instead, it tests observable properties.

~~~java
import java.util.*;

public class SetCopyReuseDemo {
    static final class Label {
        private String text;

        Label(String text) {
            this.text = text;
        }

        void rename(String next) {
            text = next;
        }

        String text() {
            return text;
        }
    }

    public static void main(String[] args) {
        var frozen = Set.of("alpha", "beta");
        var copiedFrozen = Set.copyOf(frozen);

        System.out.println("equal contents=" + frozen.equals(copiedFrozen));
        System.out.println("two values=" + (copiedFrozen.size() == 2));

        try {
            copiedFrozen.add("gamma");
        } catch (UnsupportedOperationException ex) {
            System.out.println("update blocked");
        }

        var mutable = new HashSet<>(List.of("one", "two"));
        var liveView = Collections.unmodifiableSet(mutable);
        var snap = Set.copyOf(mutable);
        var copiedView = Set.copyOf(liveView);

        mutable.add("three");

        System.out.println("live view updated=" + liveView.contains("three"));
        System.out.println("snapshot stable=" + !snap.contains("three"));
        System.out.println("copied view stable=" + !copiedView.contains("three"));

        var fromList = Set.copyOf(List.of("x", "x", "y"));
        System.out.println("deduplicated size=" + fromList.size());

        try {
            Set.copyOf(Arrays.asList("ok", null));
        } catch (NullPointerException ex) {
            System.out.println("null rejected");
        }

        var label = new Label("draft");
        var elements = Set.copyOf(Set.of(label));
        label.rename("edited");

        System.out.println(
                "shared element=" + elements.iterator().next().text());
    }
}
~~~

Compile and run commands in the file's directory:

~~~bash
javac -encoding UTF-8 SetCopyReuseDemo.java
java SetCopyReuseDemo
~~~

**Exact stdout:**

~~~text
equal contents=true
two values=true
update blocked
live view updated=true
snapshot stable=true
copied view stable=true
deduplicated size=2
null rejected
shared element=edited
~~~

### 13.1. Why Are These Lines Meaningful?

- **`equal contents=true`:** `Set.copyOf(Set.of(...))` contains the same elements; makes no identity conclusion.
- **`two values=true`:** the result has two distinct elements; does not depend on iteration order.
- **`update blocked`:** attempting `add` on the unmodifiable result throws `UnsupportedOperationException`.
- **`live view updated=true`:** `Collections.unmodifiableSet(mutable)` reads the latest source state.
- **`snapshot stable=true`:** `Set.copyOf(mutable)` does not receive elements added after copying.
- **`copied view stable=true`:** `Set.copyOf(liveView)` is also a snapshot, independent of later updates to the view wrapper.
- **`deduplicated size=2`:** source is a List with repeated `"x"`; result is a Set of two distinct elements.
- **`null rejected`:** input containing `null` is rejected with `NullPointerException`.
- **`shared element=edited`:** result holds the same `Label` element object; structural copying does not make objects immutable.

This example uses APIs supported on Java 17+. The output does not depend on randomized Set iteration order, allocation counts, internal JDK implementation classes, or whether the runtime reuses the source.

## 14. Which Tests Are Good and Which Are Bad?

### 14.1. Good Tests: Observable Contract

~~~java
var source = Set.of("A", "B");
var snapshot = Set.copyOf(source);

assert snapshot.equals(source);
assert snapshot.size() == 2;
assert snapshot.contains("A");
assert snapshot.contains("B");
~~~

With `assert`, checks can be enabled via the JVM `-ea` flag, e.g. `java -ea YourClass`. These conditions reflect the data contract.

For a mutable source:

~~~java
var mutable = new HashSet<>(Set.of("A", "B"));
var snapshot = Set.copyOf(mutable);
mutable.add("C");

assert !snapshot.contains("C");
~~~

This condition verifies snapshot isolation from subsequent changes.

### 14.2. Bad Tests: Implementation Details

~~~java
var source = Set.of("A", "B");
var snapshot = Set.copyOf(source);

// AVOID:
// assert snapshot == source;
// assert snapshot != source;
// assert snapshot.getClass().getName().contains("ImmutableCollections");
~~~

One JDK release may reuse and another may allocate a new object. Both can remain API-compliant. Unit tests enforcing internal class names, reference equality, or iteration order produce brittle tests.

If you genuinely need to evaluate performance, use dedicated benchmarks measuring meaningful metrics, rather than turning "Set.copyOf must be O(1)" into a functional assertion.

## 15. Common Pitfalls to Avoid

| Misconception | Consequence | Right Understanding |
| --- | --- | --- |
| "`Set.copyOf` always allocates a new set." | Misjudges performance, writes redundant copies. | Runtime may reuse a suitable unmodifiable Set. |
| "`Set.copyOf` always returns the same reference if source is unmodifiable." | Tests depend on JDK, easily break on upgrades. | Reuse is only an optimization opportunity, **not an identity guarantee**. |
| "Wrapping `HashSet` with `Collections.unmodifiableSet` gives a snapshot." | The view changes when the backing Set changes. | To freeze data, use `Set.copyOf`. |
| "`Set.copyOf(view)` can reflect subsequent source changes." | Violates the snapshot contract. | `copyOf` results do not reflect later changes. |
| "If `copyOf` reuses, elements are immutable too." | Element objects can still change state. | `copyOf` is shallow, not deep-copy. |
| "Changing a field used for `hashCode` of a Set element is fine." | Set lookups/comparisons may stop working right. | Keep element equality/hashing stable. |
| "`Set.copyOf` iterates in `LinkedHashSet` order." | Logic and tests rely on unguaranteed order. | Use another structure if order is part of the contract. |
| "`Set.copyOf(List.of("A", "A"))` throws like `Set.of`." | Misdiagnoses exceptions. | `copyOf` merges duplicates, `of` rejects duplicates. |
| "A `null` source becomes an empty set." | Causes `NullPointerException`. | Handle `null` source/elements before calling. |
| "An unmodifiable result is automatically thread-safe in all cases." | Source data or mutable elements still carry race risks. | Manage concurrency and safe publication by design. |
| "Using the resulting set's identity hash as a key." | Violates guidance for value-based instances. | Rely on contents and use a separate lock when needed. |

## 16. Exercises and Answers

**Exercise 1.** Given:

~~~java
var original = Set.of("A", "B");
var copy = Set.copyOf(original);
~~~

Can we assert `original == copy`?

**Answer:** No. `Set.copyOf` may reuse an already unmodifiable source set, yet it does not promise reference equality. You can assert `original.equals(copy)` and that the result is unmodifiable.

**Exercise 2.** A caller passes a mutable `HashSet<String>` into `Set.copyOf`, then calls `source.add("C")`. Does `"C"` appear in `copy`?

**Answer:** No, if `"C"` is only added after `copyOf` completes. The snapshot does not reflect subsequent structural modifications to the source.

**Exercise 3.** Why is `Collections.unmodifiableSet(hashSet)` not equivalent to `Set.of(...)` as a source regarding content stability?

**Answer:** The unmodifiable wrapper still reads through `hashSet`, so a caller holding `hashSet` can alter membership via another reference. `Set.of` has no such mutable backing set. Thus you must not assume the runtime reuses such a view as a stable snapshot.

**Exercise 4.** How many elements does `Set.copyOf(List.of("x", "x", "y"))` have?

**Answer:** Two elements (`"x"`, `"y"`). `Set.copyOf` does not throw an exception merely because the source Collection contains duplicates.

**Exercise 5.** Does `Set.copyOf(List.of("A", null))` succeed?

**Answer:** No; `List.of` itself throws NPE upon creation due to `null`. If using `Arrays.asList("A", null)` followed by `Set.copyOf(...)`, the NPE occurs at the `Set.copyOf` call.

**Exercise 6.** If an element is a mutable object whose name field changes after `Set.copyOf`, is the resulting Set guaranteed to be "unchanged in every aspect"?

**Answer:** No. The set does not change via add/remove operations on the Set API, yet element state can change. If that field affects `equals`/`hashCode`, Set behavior can become undefined under the contract.

**Exercise 7.** Measuring `source == Set.copyOf(source)` returns `true` on one JDK. Should you edit unit tests to enforce this identity across every JDK?

**Answer:** No. That is an implementation-specific observation; unit tests should rely on equality, membership, and unmodifiability.

**Exercise 8.** Why doesn't `Set.copyOf` automatically solve concurrency when a source `HashSet` is modified from another thread?

**Answer:** `Set.copyOf` does not guarantee copying atomically from concurrently modified data. For a consistent snapshot, appropriate state protection/publication mechanisms are needed.

## 17. Quick Application Checklist

- [ ] I genuinely need an **unmodifiable set**, rather than a mutable set or an order/duplicate-preserving list.
- [ ] I understand `Set.copyOf` is a **Java 10+** API that continues to work in modern JDKs.
- [ ] I clearly distinguish the **API contract** from the *Implementation Note* about possible reuse.
- [ ] If the source is `Set.of`/`Set.copyOf`, I know the runtime may skip redundant copying, yet I do not expect `==`.
- [ ] If the source is mutable, I rely on a **snapshot** rather than sharing the same source.
- [ ] If the source is `Collections.unmodifiableSet`, I check whether the backing collection can change.
- [ ] I do not use `Set.copyOf` as a deep-copy of elements.
- [ ] Elements have stable `equals`/`hashCode` while in the Set.
- [ ] I define the data's `null` and duplicate policies.
- [ ] I make no assumptions about iteration order.
- [ ] I do not use a value-based collection as a `synchronized` lock or as an ID.
- [ ] If concurrency or performance is critical, I test and benchmark according to contract on the target environment.

## 18. Authoritative Reference Sources

- [Java SE 25 — `Set.copyOf(Collection)` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): specifies unmodifiable result, non-reflection of source changes, and *Implementation Note* on typically avoiding copies of unmodifiable Sets.
- [Java SE 25 — `Set`, Unmodifiable Sets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): `Set.of`/`Set.copyOf`, value-based instances, unguaranteed iteration order, `null`, and duplicates.
- [Oracle Java 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): explains snapshots, reuse possibility, and differences from views.
- [Java SE 25 — `Collections.unmodifiableSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableSet(java.util.Set)): pass-through view over a source, not a snapshot.
- [Java SE 25 — `Collection`, Unmodifiable Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): defines unmodifiable, shallow immutability, and mutable element possibilities.
- [Java SE 25 — `Objects.equals` and equality](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html): supports reading value-checking code and null policies.

**Conclusion:** `Set.copyOf` may **reuse a suitable unmodifiable source Set** rather than allocating a new set. However, only the **API properties** — accurate data, structural unmodifiability, a snapshot unaffected by source changes, and `null` policy — are what an application may rely on. **Do not depend on identity, implementation class, iteration order, or performance assumptions.**
