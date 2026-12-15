# `Set.copyOf`: `NullPointerException` When the Source or Any Set Element Is `null`

## 1. Rules to Remember

`Set.copyOf(Collection<? extends E> source)` was added in **Java 10** and remains a standard API in modern Java. It accepts a `Collection` and returns an **unmodifiable `Set`** containing the distinct elements of the source at the time of the call.

**Two cases guaranteed to throw `NullPointerException`:**

1. **The source object itself is `null`**: e.g., `Set.copyOf(source)` when `source == null`.
2. **The source contains at least one `null` element**: e.g., `Set.copyOf(Arrays.asList("A", null, "B"))`.

There are no exceptions for `HashSet`, `ArrayList`, `LinkedHashSet`, or any other `Collection` that permits storing `null`. **The source's `null`-tolerance is not inherited by `Set.copyOf`**.

On the other hand, **non-`null` duplicate elements do not cause an error**: `Set.copyOf(List.of("A", "A", "B"))` is valid and retains only one value equal to `"A"`. Distinguish the causes so you do not misdiagnose a `NullPointerException` as a duplicate error.

> **Scope:** This lesson focuses on `Set.copyOf` and `null` rules. Examples use only still-applicable Java knowledge/APIs; the complete runnable program is compatible with Java 10+ and runs on JDK 17+.

## 2. Signature, Input, and Output

Method signature in `java.util.Set`:

~~~java
static <E> Set<E> copyOf(Collection<? extends E> coll)
~~~

This is an **abbreviated API signature**, not a declaration you write yourself. `coll` must be a **non-`null`** `Collection` and every element in it must also be **non-`null`**.

~~~java
import java.util.Collection;
import java.util.List;
import java.util.Set;

// The following lines are placed inside a method:
Collection<String> source = List.of("A", "B");
Set<String> result = Set.copyOf(source);

// Or using local variable type inference:
var result2 = Set.copyOf(source); // Set<String>
~~~

`Set.copyOf` accepts a `Collection`, not just a `Set`. For example, a valid `List<String>` can be converted into an unmodifiable `Set<String>`. A plain `Iterable<String>` is **not enough** to pass directly unless it is also a `Collection`.

The output has these properties to know:

- **Unmodifiable:** operations that modify the set such as `add` or `remove` are rejected with `UnsupportedOperationException`.
- **Contains no `null`:** every element accepted at creation time is non-`null`.
- **No duplicates under `equals`:** if the source contains equal elements, only one representative element is retained.
- **No guaranteed iteration order:** do not rely on `toString()` or an iterator to assume an order.
- **Does not reflect subsequent structural changes to the source:** with a mutable source, an `add`/`remove` on the source after copying does not update the resulting set.

## 3. Case 1 — The Entire Source Is `null`

~~~java
import java.util.Collection;
import java.util.Set;

// Example inside a method:
Collection<String> source = null;

// Set<String> snapshot = Set.copyOf(source);
// If executed: throws NullPointerException
~~~

The variable `source` has a **valid declared type `Collection<String>`**, but its reference value is `null`. `Set.copyOf` needs a `Collection` object to read elements from, so the call is rejected.

Even though an empty `Set` can be created via `Set.of()`, `Set.copyOf(null)` **does not treat a missing source as empty**. `null` and an empty collection are two different states:

~~~java
Collection<String> empty = java.util.List.of();
var safe = Set.copyOf(empty); // Valid: empty Set

Collection<String> missing = null;
// var unsafe = Set.copyOf(missing); // Throws NullPointerException
~~~

**A common scenario:** a lookup method returns `null` to indicate "no data yet", and that result is passed straight to `Set.copyOf`:

~~~java
Collection<String> loadTags() {
    return null; // Example of a missing source; not a recommended design.
}

// In the calling method:
// var tags = Set.copyOf(loadTags()); // Throws NullPointerException
~~~

*`loadTags` is an illustrative method placed in a class. Avoid returning `null` like this when the API can return an empty collection instead.* When you control API design, prefer returning an empty collection over `null` if the business meaning is "no elements".

## 4. Case 2 — The Source Exists, but Contains a `null` Element

Another collection may **permit** `null`. For example, `ArrayList` and `HashSet` can hold `null`. However, `Set.copyOf` enforces its own rules.

### `ArrayList` or a List Containing `null`

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

var source = new ArrayList<String>();
source.add("A");
source.add(null); // ArrayList allows this
source.add("B");

// var copied = Set.copyOf(source);
// If executed: NullPointerException
~~~

Key point: **the error occurs when calling `Set.copyOf`**, not at `source.add(null)` in this example.

Similarly, `Arrays.asList` can create a list containing `null`:

~~~java
var source = java.util.Arrays.asList("A", null, "B");
// var copied = java.util.Set.copyOf(source); // NullPointerException
~~~

The generic type `List<String>` **does not guarantee non-`null` elements**. The type argument `String` describes the kind of object, yet Java's type system does not eliminate `null` from `List<String>`.

### `HashSet` Containing `null`

~~~java
var source = new java.util.HashSet<String>();
source.add("A");
source.add(null); // HashSet permits one null element

// var copied = java.util.Set.copyOf(source);
// Throws NullPointerException even though the input is already a Set.
~~~

This is a classic example because the name `Set.copyOf` can mislead readers into thinking any `Set` source is automatically safe. **Incorrect:** the source collection type does not determine whether `null` is allowed in the unmodifiable set.

`Set.copyOf` does not filter out `null`, does not replace `null` with an empty string, and does not interpret `null` as a valid missing value.

## 5. Distinguishing Where the Error Occurs When Using `Set.of` or `List.of`

The three expressions below are not the same:

| Expression | Outcome | Why |
| --- | --- | --- |
| `List.of("A", null)` | `NullPointerException` **right at `List.of`** | The `List.of` factory does not accept `null` |
| `Set.of("A", null)` | `NullPointerException` **right at `Set.of`** | The `Set.of` factory does not accept `null` |
| `Set.copyOf(Arrays.asList("A", null))` | `NullPointerException` **at `Set.copyOf`** | `Arrays.asList` allows a list containing `null`, while `copyOf` does not |

If the code is:

~~~java
// Set.copyOf(List.of("A", null));
~~~

then `List.of("A", null)` fails **before** `Set.copyOf` is actually invoked, because Java evaluates the argument first. Therefore, when reading a stack trace, pinpoint exactly which operation threw the exception.

As for **duplicate non-null elements**:

~~~java
var source = java.util.List.of("A", "A", "B");
var copied = java.util.Set.copyOf(source);

System.out.println(copied.size());      // 2
System.out.println(copied.contains("A")); // true
~~~

`Set.copyOf` handles duplicates by keeping an arbitrary representative from each group of equivalent elements. It **does not throw `IllegalArgumentException` merely because the input `Collection` has duplicates**.

By contrast, `Set.of("A", "A")` throws **`IllegalArgumentException`** due to duplicate arguments. Do not apply `Set.of`'s duplicate-checking rule to `Set.copyOf`.

## 6. How Should `null` Be Handled?

Depending on the business contract, there are **three distinct strategies**. Do not choose "filter out" automatically if `null` carries meaning that must be preserved.

### A. Reject Missing Data (Fail Fast)

When the source must be present and every element must be present, validate explicitly:

~~~java
import java.util.Collection;
import java.util.Objects;
import java.util.Set;

// Illustrative snippet inside a method:
Collection<String> input = loadFromService();

Objects.requireNonNull(input, "tags collection must not be null");

for (var tag : input) {
    Objects.requireNonNull(tag, "tags element must not be null");
}

Set<String> tags = Set.copyOf(input);
~~~

`loadFromService()` is a hypothetical method name in the illustrative snippet, not a built-in API. The `Objects.requireNonNull` calls **check proactively** and can provide messages easier to diagnose than `Set.copyOf`'s default message.

If the collection can be modified from another thread during validation/copying, checking beforehand **does not guarantee** the source stays unchanged before `copyOf`. Proper concurrent access management is required; do not treat `Objects.requireNonNull` calls as a synchronization mechanism.

If you want a message reporting the failing index in a `List`, you can loop by index and throw a contextual exception. However, a general `Collection` has no index, so for an arbitrary source a counter during iteration can be used.

### B. Remove `null` Elements, **Only If Data Rules Allow It**

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

var source = new ArrayList<String>();
source.add("A");
source.add(null);
source.add("B");

var filtered = source.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.toList());

var tags = Set.copyOf(filtered); // Set<String> containing A and B
~~~

This approach is **Java 10+ compatible**. `filter(Objects::nonNull)` explicitly skips `null` elements; `Set.copyOf` receives already normalized input.

If using JDK 16+ and preferring shorter syntax, `collect(Collectors.toList())` can be replaced with `toList()`. Note that `Stream.toList()` arrived later than Java 10, so **do not use it when a project genuinely must compile on Java 10**.

**Business warning:** silently filtering `null` discards data. It is only right when requirements specify that `null` denotes an empty entry to ignore rather than an error to report or a meaningful value.

### C. If `null` Must Be Kept as an Element, **Do Not Use `Set.copyOf`**

Some legacy data models or external integrations treat `null` as a valid element. In that case, use a collection that permits `null`, then create a structural copy and wrap it to prevent direct modification:

~~~java
var source = new java.util.ArrayList<String>();
source.add("A");
source.add(null);

var snapshotWithNull = java.util.Collections.unmodifiableSet(
        new java.util.HashSet<>(source));

System.out.println(snapshotWithNull.contains(null)); // true
~~~

- `HashSet` supports a `null` element.
- `new HashSet<>(source)` builds a new set from the source, removing duplicates and keeping at most one `null`.
- `Collections.unmodifiableSet(...)` returns an **unmodifiable view over the newly created set**. Because the new set is not shared externally in this example, subsequent structural changes to `source` do not update the resulting set.
- `snapshotWithNull` is **not** a `Set.copyOf` result. The two APIs have different contracts regarding `null`.

When possible, design data with explicit sentinel values or a type representing "missing" instead of letting `null` be a set element. Still, when a `null`-permitting contract must be preserved, the approach above remains a valid modern API rather than a hack relying on undefined behavior.

## 7. Complete Example: Each Cause of NPE and How to Handle It

Save the program to **`SetCopyOfNullDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class SetCopyOfNullDemo {
    public static void main(String[] args) {
        // 1. The source itself is null.
        Collection<String> absent = null;
        try {
            Set.copyOf(absent);
        } catch (NullPointerException ex) {
            System.out.println("nullSource=blocked");
        }

        // 2. ArrayList source with a null element.
        var source = new ArrayList<String>();
        source.add("A");
        source.add(null);
        source.add("B");

        try {
            Set.copyOf(source);
        } catch (NullPointerException ex) {
            System.out.println("nullListElement=blocked");
        }

        // 3. Even a HashSet containing null is rejected.
        var withNull = new HashSet<String>();
        withNull.add("C");
        withNull.add(null);

        try {
            Set.copyOf(withNull);
        } catch (NullPointerException ex) {
            System.out.println("nullSetElement=blocked");
        }

        // 4. Filter null only when business rules allow dropping missing values.
        var cleaned = source.stream()
                .filter(Objects::nonNull)
                .collect(Collectors.toList());

        var safe = Set.copyOf(cleaned);

        System.out.println("safeSize=" + safe.size());
        System.out.println("safeHasA=" + safe.contains("A"));
        System.out.println("safeHasB=" + safe.contains("B"));

        // 5. Duplicate elements do not cause Set.copyOf to throw.
        var duplicates = Set.copyOf(Arrays.asList("A", "A", "B"));
        System.out.println("duplicateSize=" + duplicates.size());

        // 6. The returned Set does not support structural modification.
        try {
            safe.add("D");
        } catch (UnsupportedOperationException ex) {
            System.out.println("modifyCopy=blocked");
        }

        // 7. Alternative when the contract genuinely requires keeping null.
        var nullableSnapshot = Collections.unmodifiableSet(
                new HashSet<>(source));
        source.remove(null);

        System.out.println(
                "nullableSnapshotHasNull=" + nullableSnapshot.contains(null));
        System.out.println("sourceHasNull=" + source.contains(null));
    }
}
~~~

Compile and run with **JDK 17+**; the syntax and APIs in the program are compatible with **Java 10 and later**:

~~~bash
javac SetCopyOfNullDemo.java
java SetCopyOfNullDemo
~~~

Deterministic `stdout`, independent of `Set` iteration order:

~~~text
nullSource=blocked
nullListElement=blocked
nullSetElement=blocked
safeSize=2
safeHasA=true
safeHasB=true
duplicateSize=2
modifyCopy=blocked
nullableSnapshotHasNull=true
sourceHasNull=false
~~~

**Result explanation:**

1. `absent` is a `null` reference, so `Set.copyOf(absent)` throws `NullPointerException`.
2. `source` exists, but one of its elements is `null`, so the copy is not created.
3. `withNull` is a `HashSet` containing a `null` element, which is still not accepted by `Set.copyOf`.
4. After filtering `null`, `safe` holds the two distinct values `"A"` and `"B"`.
5. `Set.copyOf` merges the duplicate `"A"` elements, so `duplicateSize` is `2` instead of throwing `IllegalArgumentException`.
6. Calling `safe.add("D")` is rejected with `UnsupportedOperationException`.
7. `nullableSnapshot` is not `Set.copyOf`; it wraps a new `HashSet` and **can contain `null`**. Removing `null` from `source` does not remove `null` from that copied set.

The code intentionally **does not print `safe` or `duplicates` directly** because `Set.copyOf` does not guarantee iteration order. Checking size and membership yields stable results.

## 8. How to Diagnose Issues in Real Applications

When receiving a `NullPointerException` stack trace around set creation, check in order:

1. **Is the passed-in argument `null`?** The source might come from an API, database, cache, or a method with a branch returning `null`.
2. **If a source object exists, does it contain a `null` element?** Do not just check `source != null` and conclude it is safe.
3. **Did the error occur inside `Set.copyOf` or while building the source beforehand?** With `List.of("A", null)` or `Set.of("A", null)`, the exception occurs right in the source factory.
4. **Is the data being modified concurrently?** If possible, proper synchronization or a stable input snapshot is needed, rather than checking beforehand and copying while another thread still mutates the data.
5. **What does `null` mean in business logic?** Should it be rejected, filtered out, replaced with a meaningful value, or preserved in a structure that permits `null`?

You can check for `null` in a single pass when the data is stable:

~~~java
Collection<String> source = java.util.Arrays.asList("A", null, "B");

boolean hasNull = source.stream().anyMatch(java.util.Objects::isNull);
System.out.println(hasNull); // true
~~~

*This is an in-method example.* `hasNull` only reports the data state observed during that pass; it does not lock the collection against concurrent edits.

**Do not rely on specific exception messages.** `NullPointerException` is the exception type guaranteed by the API, but the message text, stack trace location, and implementation details can vary across JDK versions. In tests, assert **the exception type and data semantics**, not the NPE message text.

**Do not catch NPE and default to returning an empty set** unless the system explicitly defines a missing source or `null` element as equivalent to "no data". Doing so can mask upstream defects and cause data to vanish silently.

## 9. Modifying the Source After Copying Succeeds

Once `Set.copyOf(source)` has **succeeded**, the copy does not reflect subsequent structural changes to the source:

~~~java
var source = new java.util.HashSet<String>();
source.add("A");
source.add("B");

var copied = java.util.Set.copyOf(source);

source.add(null); // HashSet allows this, after the copy was already made
source.remove("A");

System.out.println(copied.size());       // 2
System.out.println(copied.contains("A")); // true

// java.util.Set.copyOf(source); // A NEW copy would throw NPE because of null
~~~

The **no `null`** requirement is checked **at the time `copyOf` is called**. `source.add(null)` afterward **cannot insert `null` into the old copy**. However, calling `copyOf` again when the source now contains `null` will be rejected on the new call.

The snapshot here is a **shallow copy**, not a deep copy of element object state. If an element is a mutable object, mutating its state can affect what is observed through the copied set, and is especially dangerous if fields participating in `equals`/`hashCode` are modified. `Set.copyOf`'s rejection of `null` does not make element objects immutable.

## 10. Quick Comparison of Scenarios

| Source / Call | Does `Set.copyOf` Succeed? | Reason |
| --- | --- | --- |
| `List.of()` | Yes | Valid empty source |
| `List.of("A", "B")` | Yes | No `null` elements |
| `Arrays.asList("A", null)` | **No** | Source has a `null` element → NPE |
| `HashSet` containing `null` | **No** | `Set.copyOf` does not accept `null` even if the source does |
| Variable `Collection<String> coll = null` | **No** | The source itself is `null` → NPE |
| `List.of("A", "A")` | Yes | Duplicates are collapsed in `Set.copyOf` |
| `Set.of("A", "A")` | Fails to build source | `Set.of` throws `IllegalArgumentException` on duplicates |
| `List.of("A", null)` | Fails to build source | `List.of` itself throws NPE beforehand |
| `Collections.emptyList()` | Yes | Valid empty source |
| `Collections.unmodifiableSet(new HashSet<>(...))` with `null` | **No** | Read-only does not mean `null`-free |

**Do not read the table as claiming `Set.copyOf` can only throw NPE.** The method is specifically specified to throw `NullPointerException` for a `null` source or `null` element; an application can still encounter other exceptions from data source code, buggy `equals`/`hashCode` methods, or concurrent access violations. Still, for the question "when the source or an element is `null`", NPE is the exact contracted outcome.

## 11. Self-Check Exercises

**Exercise 1.** In the following code, which line throws an exception?

~~~java
var names = new java.util.ArrayList<String>();
names.add("An");
names.add(null);

// var set = java.util.Set.copyOf(names);
~~~

**Answer:** If uncommented, `Set.copyOf(names)` throws `NullPointerException`; the earlier `ArrayList.add(null)` is valid. It is not caused by `"An"` or by generics.

**Exercise 2.** Distinguish the two statements:

~~~java
// A: Set.copyOf(java.util.List.of("A", null))
// B: Set.copyOf(java.util.Arrays.asList("A", null))
~~~

**Answer:** A throws NPE from `List.of` when constructing the argument; B constructs a list containing `null`, and then `Set.copyOf` throws NPE. Both fail, yet **the failure location differs**.

**Exercise 3.** How many elements are in the result?

~~~java
var result = java.util.Set.copyOf(
        java.util.Arrays.asList("A", "A", "B"));
System.out.println(result.size());
~~~

**Answer:** Prints `2`. Duplicate elements do not cause NPE, and `Set.copyOf` keeps only distinct values.

**Exercise 4.** If business logic **requires preserving `null`** as an element value, should you write `Set.copyOf(collection)`?

**Answer:** No. You need a structure that allows `null` and an appropriate modification guard, such as `Collections.unmodifiableSet(new HashSet<>(collection))` when only a structurally unmodifiable copy is needed. If business logic considers `null` invalid data, reject it actively with a reason rather than silently dropping it.

## 12. Takeaways

- **`Set.copyOf(null)` → `NullPointerException`.**
- **`Set.copyOf(collection)` when any element is `null` → `NullPointerException`.**
- A `List`, `HashSet`, or `Collection` source may allow `null`; **that does not mean the copy allows `null`**.
- **`Set.copyOf` does not silently drop `null` elements**; if filtering is desired, clarify the data rule and filter beforehand.
- **Duplicates do not cause NPE:** `Set.copyOf` collapses duplicate elements, whereas `Set.of` with duplicate arguments throws `IllegalArgumentException`.
- **Mutating the source after copying succeeds** does not insert `null` into or change the membership of the resulting set.
- **`Set.copyOf` returns an unmodifiable set**, though it does not automatically make mutable elements deeply immutable.

### Official References

- [Java SE 26 API — `Set.copyOf(Collection)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): rules on non-null source and elements, duplicate behavior, and unmodifiable result.
- [dev.java — Creating and Processing Data with Collections Factory Methods](https://dev.java/learn/api/collections-and-streams/collections-framework/factory-methods/): guide to `copyOf` and data handling since Java 10.
