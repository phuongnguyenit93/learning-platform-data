# `List.copyOf`: Possible Reuse of a Suitable Source List (Java 10+)

## 1. The Question: Must `copyOf` Allocate a New Object?

Since **Java 10**, `java.util.List.copyOf(Collection<? extends E> coll)` creates a list **that cannot be modified via the List API** (*unmodifiable list*) containing the elements of the source collection in the source's **iteration order**. This API continues to be supported in current Java releases.

A typical call looks like:

```java
var source = java.util.List.of("Java", "Kotlin");
var result = java.util.List.copyOf(source);
```

`source` is already an unmodifiable list, because it was created by `List.of`. **`List.copyOf` is permitted to reuse a suitable source list**, rather than unnecessarily allocating and copying a new structure.

This commonly leads to two questions:

1. "Is `result` the exact same object as `source`?" — **There is no guarantee on reference identity**. One implementation may reuse it, while another may create a new object. Do not use `==` to write program logic.
2. "What if the source is a mutable list?" — The `List.copyOf` result must still **not reflect subsequent structural modifications to the source**. Therefore, do not confuse it with an *unmodifiable view* backed by a mutable list.

**Contract to remember:** `List.copyOf` guarantees an unmodifiable result with the matching elements; it **does not promise allocating a new object**, does not promise the same identity as the source, and does not deep-copy individual elements.

### Why Is Reuse Permitted?

If the source list already cannot be modified under the required contract, creating a structural copy merely to return the exact same elements can be redundant work. The Java SE 26 API documentation notes in the *Implementation Note* of `List.copyOf` that if the given collection is an unmodifiable List, `copyOf` **will generally not create a copy**.

Pay attention to the distinction between **"generally"** and **"always"**: this is an implementation note about a possible optimization, **not an identity guarantee** in the API. Programmers should rely on contents and behavior, not speculate on how the JDK allocates memory.

## 2. The Exact Contract of `List.copyOf`

API signature, written concisely:

```java
static <E> List<E> copyOf(Collection<? extends E> coll)
```

Meaning:

- The input is `Collection<? extends E>`, so **it does not have to be a `List`**. You can create a List from a Set or another kind of Collection.
- The result is a `List<E>` containing elements in the **iteration order of the input collection** at creation time.
- The result is **unmodifiable**: you cannot add, remove, or replace elements through the result's List API; corresponding mutators throw `UnsupportedOperationException`.
- If the input collection is modified **after the copy is created**, the result does not reflect those changes.
- The input collection **must not be `null`** and **must not contain `null` elements**: if violated, `copyOf` throws `NullPointerException`.
- The type parameter `E` is generic, inferred by the compiler from context and the input's element type; `var` still receives the full static type such as `List<String>`.

Among the guarantees above, **there is no** requirement that "every call returns a brand-new object." Nor is there any requirement to return a concrete implementation class like `ArrayList` or a specific internal class name.

### Comparing Source Cases

| Source passed to `List.copyOf` | Source properties | What you can rely on about the result |
| --- | --- | --- |
| `List.of("A", "B")` | Unmodifiable list with no `null` | Result has `["A", "B"]`, unmodifiable; **may reuse the source**, identity not guaranteed |
| `List.copyOf(other)` | Already unmodifiable, no `null` | Copying again generally needs no reallocation; rely only on content/contract |
| `new ArrayList<>(List.of("A","B"))` | List supporting add, remove, replace | Result does not reflect subsequent structural edits; must not be a view of source |
| `Collections.unmodifiableList(mutable)` | **Unmodifiable view** whose backing list can still be modified | The result of `copyOf` must be independent of subsequent structural edits to the backing list |
| `LinkedHashSet` with iteration order | Non-List collection | Resulting List preserves the set's iteration order at copy time; do not rely on concrete implementation type |
| Collection containing `null` | Invalid for `List.copyOf` | `NullPointerException`; no valid result |

**Key point:** the statement "an unmodifiable List is generally reused" does not mean you may ignore the mutable backing behind a wrapper, or mechanically apply that assumption to **every** custom `List` implementation.

## 3. Suitable Source Case: `List.of` and `copyOf` Results

### 3.1. A List Created by `List.of`

```java
var original = java.util.List.of("A", "B");
var again = java.util.List.copyOf(original);

System.out.println(again);                 // [A, B]
System.out.println(original.equals(again)); // true
```

Explanation:

- `List.of` from Java 9 creates an unmodifiable list that disallows `null`.
- `List.copyOf` is from Java 10; it accepts this already-compliant source and may return the same object.
- Whether the current JDK actually reuses it or not, **`equals` must return `true`** because content and element order match.
- The result does not allow `add` or `set`, even when reused.

Style **not to use to assert API behavior**:

```java
var original = java.util.List.of("A", "B");
var again = java.util.List.copyOf(original);

// Do not use this condition to confirm copying succeeded:
// if (again == original) { ... }

// Nor assume this is always true:
// if (again != original) { ... }
```

`==` compares **reference identity**, not content. It is a valid Java expression, but getting `true` or `false` on a particular runtime **does not represent an API guarantee**.

### 3.2. Does Copying Multiple Times Alter Content?

```java
var first = java.util.List.of("A", "B");
var second = java.util.List.copyOf(first);
var third = java.util.List.copyOf(second);

System.out.println(first.equals(second)); // true
System.out.println(second.equals(third)); // true
```

Consecutive copies retain the same content. In terms of **value**, repeating the operation does not change the result; in terms of **identity and allocation**, the documentation neither forces `first`, `second`, and `third` to be the same object nor three distinct objects.

Therefore, do not write tests like "`copyOf(copyOf(x))` must return the same reference as `copyOf(x)`." Test the **public contract behavior**.

## 4. Mutable Source: `List.copyOf` Must Keep a Structural Snapshot

Consider an `ArrayList` source:

```java
var source = new java.util.ArrayList<>(
        java.util.List.of("A", "B")
);
var snapshot = java.util.List.copyOf(source);

source.add("C");

System.out.println(source);   // [A, B, C]
System.out.println(snapshot); // [A, B]
```

`snapshot` is an unmodifiable result holding the two elements of the source at copy time. Even though `source` can be modified afterward, `snapshot` cannot suddenly gain `"C"`.

This explains **the boundary of the reuse optimization**: `copyOf` cannot return an alias to a mutable list where later source edits cause the result to change, because that would violate the `copyOf` contract.

### Do Not Confuse a Snapshot with an Unmodifiable View

`Collections.unmodifiableList` serves a different role: it returns an **unmodifiable view** of a List, yet the view remains **backed** by the original list.

```java
var source = new java.util.ArrayList<>(
        java.util.List.of("A", "B")
);
var view = java.util.Collections.unmodifiableList(source);
var snapshot = java.util.List.copyOf(view);

source.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
```

Both `view.add(...)` and `snapshot.add(...)` are rejected, yet:

- `view` shows `C` because the backing `source` changed.
- `snapshot` does **not** show `C`; `copyOf` must preserve behavior independent of subsequent structural source edits.

Therefore, do not invent the false rule **"whenever a source object rejects `add`, `copyOf` definitely returns the same reference."** An unmodifiable view can have its contents changed indirectly; that differs from a list that has no mutable backing permitted to change.

## 5. Reusing an Object Differs from Deep-Copying Elements

Suppose the list's elements are mutable objects:

```java
class Note {
    String text;
    Note(String text) {
        this.text = text;
    }
}
```

If a `Note` object is stored in the list:

```java
var note = new Note("old");
var source = java.util.List.of(note);
var result = java.util.List.copyOf(source);

note.text = "new";

System.out.println(result.get(0).text); // new
```

The two snippets above are **illustrative and must be placed in valid Java context** (e.g. `Note` declared inside a class, statements inside a method); the full standalone program is in section 9.

`List.copyOf` **does not perform a deep copy**. It holds **element references**, rather than cloning each `Note`. Consequently:

- The result forbids replacing an element at a position with `set`.
- However, if a reference to the element object exists and that object permits state modification, the new state is still observed through the result.
- Even if `copyOf` **allocates a new structure**, that still does **not** mean elements are cloned.
- The optimization of reusing the whole List object (when the source is suitable) is a separate matter from sharing references to **elements**.

When a snapshot must be **deeply immutable for business logic**, use immutable elements or transform each element into an immutable representation; `List.copyOf` alone does not guarantee that.

## 6. Results Are Value-Based: Do Not Rely on Identity

Lists created by `List.of` and `List.copyOf` are **value-based instances** per current `List` documentation. This allows implementers to allocate a new instance or reuse an existing one at will.

Appropriate usage:

```java
var a = java.util.List.of("Java", "Kotlin");
var b = java.util.List.copyOf(a);

boolean sameValues = a.equals(b); // true
int count = b.size();             // 2
String first = b.get(0);          // "Java"
```

**Unsafe** assumptions:

- Using `a == b` or `a != b` as a contract to test whether `copyOf` worked or allocated new memory.
- Relying on `System.identityHashCode(b)` to infer caching, uniqueness, or allocation counts.
- Using a value-based instance as a lock monitor in `synchronized (b)`. Documentation warns against using value-based objects for synchronization, because behavior can be unpredictable.
- Casting the result to an internal class or comparing `b.getClass().getName()` against a concrete implementation name.

**Intended use:** `equals` and `hashCode` for comparing contents, along with the `List` interface and standard methods for accessing data. Internal classes, identity, and optimization mechanisms are not part of the contract applications should depend on.

If you truly need a distinct object with application-controlled identity, construct a dedicated object with explicit lifecycle and conventions; **do not rely on `List.copyOf` to force creating a new reference**.

## 7. Conditions for a "Suitable" Source and Boundaries to Know

### 7.1. Source Must Have No `null`

```java
// java.util.List.copyOf(null); // Throws NullPointerException

var source = java.util.Arrays.asList("A", null);
// var result = java.util.List.copyOf(source); // Throws NullPointerException
```

Do not assume an "unmodifiable source" bypasses the `null` rule. Some wrappers or other List types may disallow edits through a reference while still containing `null`; `List.copyOf` must still enforce the null-free contract.

### 7.2. Do Not Infer from Class or Interface Names

Even if an object has static type `List<String>` and does not support `add`, programmers still cannot conclude that Java **must** return the same object from `copyOf`. The permission to optimize is an implementation detail compliant with the contract, not a check based on class names.

There is no requirement that output be `ArrayList`, `LinkedList`, or a specific internal class. The **static type** of `List.copyOf` is `List<E>`.

### 7.3. Order of the Result Comes from the Source Iterator

```java
var orderedSet = new java.util.LinkedHashSet<>(
        java.util.List.of("Z", "A")
);
var list = java.util.List.copyOf(orderedSet);

System.out.println(list); // [Z, A]
```

`LinkedHashSet` guarantees iteration order follows insertion order in this illustrative case, so `List.copyOf` preserves that order.

With a Set **that does not guarantee order**, such as `Set.of("Z", "A")`, `List.copyOf` takes **the iterator order at copy time**, without promising the result will always be `["Z", "A"]`. If the application needs a fixed order, sort or use a source with clearly specified ordering.

### 7.4. Not a Cross-Thread Synchronized Snapshot

`List.copyOf` is not a tool for performing an **atomic snapshot** of a collection being concurrently modified by another thread. If source data can change during copying, apply the source's synchronization/concurrency rules, or construct a stable snapshot beforehand.

The contract "source edits **after** creating the result do not affect the result" does not mean "concurrent reads and edits are automatically safe." Those are two different points in time.

## 8. `var` and Generic Types in the `List.copyOf` Result

`List.copyOf` returns a `List<E>`; using `var` does not turn it into a dynamic type or an internal JDK type.

```java
var source = java.util.List.of("Java", "Kotlin"); // List<String>
var copied = java.util.List.copyOf(source);       // List<String>
```

The compiler infers `E = String` from `source`; `var copied` has static type `List<String>`. Therefore:

```java
String first = copied.get(0); // Valid, first is "Java"
// copied.add(42);            // Generic type error at compile time
// copied.add("C");           // Compiles, but throws UnsupportedOperationException at runtime
```

On `copied.add(42)`, Java rejects it because `42` is incompatible with `String`; on `copied.add("C")`, Java still compiles it because `List.add` exists on the interface, yet the resulting collection is unmodifiable so the runtime operation fails.

**Distinguish compile-time from runtime:** generics check **element types**, whereas the unmodifiable contract restricts **mutability**. The instance-reuse optimization does not affect either rule.

## 9. Complete Java 17+ Example

Save the following code in **`ListCopyReuseDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;

public class ListCopyReuseDemo {
    static final class Note {
        String text;

        Note(String text) {
            this.text = text;
        }
    }

    public static void main(String[] args) {
        // Source is already unmodifiable: copyOf may reuse it.
        var source = List.of("Java", "Kotlin");
        var copied = List.copyOf(source);
        System.out.println("sameContent=" + copied.equals(source));

        // Unmodifiable view whose backing is still mutable.
        var mutable = new ArrayList<>(List.of("A", "B"));
        var view = Collections.unmodifiableList(mutable);
        var snapshot = List.copyOf(view);
        mutable.add("C");
        System.out.println("snapshot=" + snapshot);
        System.out.println("view=" + view);

        // Does not deep-copy mutable elements.
        var originalNote = new Note("old");
        var noteCopy = List.copyOf(List.of(originalNote));
        originalNote.text = "new";
        System.out.println("shallowElement=" + noteCopy.get(0).text);

        // copyOf takes order from the source Collection's iterator.
        var ordered = new LinkedHashSet<>(List.of("Z", "A"));
        var orderedCopy = List.copyOf(ordered);
        System.out.println("fromSet=" + orderedCopy);

        try {
            List.copyOf(java.util.Arrays.asList("ok", null));
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }

        try {
            copied.add("X");
        } catch (UnsupportedOperationException expected) {
            System.out.println("addRejected=true");
        }
    }
}
```

Compile and run on JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 ListCopyReuseDemo.java
java ListCopyReuseDemo
```

**Exact stdout:**

```text
sameContent=true
snapshot=[A, B]
view=[A, B, C]
shallowElement=new
fromSet=[Z, A]
nullRejected=true
addRejected=true
```

Explanation:

1. `source.equals(copied)` is true because the lists have identical content and order. The program **intentionally does not print `source == copied`** because identity is not guaranteed by the API.
2. `snapshot` keeps `[A, B]` after the backing list adds `C`; `view` sees `[A, B, C]`. This demonstrates the difference between a structurally independent copy and an unmodifiable view.
3. `shallowElement=new` because the `Note` object is shared via element reference, not deep-copied.
4. `fromSet=[Z, A]` because the `LinkedHashSet` in the example has an iteration order defined by insertion order.
5. `List.copyOf` rejects `null`, and the result disallows calling `add`.

The program uses only active Java SE APIs and official syntax, requiring no preview features.

## 10. Choosing an API Based on Real-World Needs

| Requirement | Commonly appropriate choice | Reason |
| --- | --- | --- |
| Constant list, no `null` | `List.of(...)` | Directly creates an unmodifiable List |
| Return an unmodifiable snapshot from a mutable collection | `List.copyOf(source)` | Detaches result structure from later source edits |
| Normalize a List that may already be unmodifiable | `List.copyOf(source)` | Guarantees output contract; implementation may optimize via reuse |
| Unmodifiable view that reflects source changes | `Collections.unmodifiableList(source)` | View wrapper backed by source; not a snapshot |
| List needing additions/removals | `new ArrayList<>(source)` | Explicitly creates a modifiable list |
| Keep element state immutable too | Copy/transform each element to an appropriate immutable type, then `List.copyOf` | `copyOf` does not perform a deep copy |
| Need an object with dedicated identity for synchronization | Dedicated object/lock | `List.copyOf` is not a tool for creating identity |

Example when returning a result to another component:

```java
public java.util.List<String> getSnapshot(java.util.Collection<String> source) {
    return java.util.List.copyOf(source);
}
```

This is a **valid Java method inside a class**; the `List<String>` signature states what API users are allowed to depend on. Callers do not need to—and should not—know whether the result was reused or newly allocated.

### Should You Worry About Manual Allocation Optimization?

If the source is already unmodifiable, using `List.copyOf(source)` can be advantageous when an API wants to normalize the result without necessarily copying data. However, **do not claim specific allocation counts, time complexity, or memory efficiency across all JDKs** without performance requirements and reliable measurements on the target runtime.

For public APIs, prioritize **content contract, unmodifiability, `null` rules, and element reference sharing**; any internal optimization is the prerogative of the Java implementer.

## 11. Common Mental Mistakes

**Mistake 1: "The name is `copyOf`, so surely `result != source`."**  
False. `copyOf` can reuse a suitable source list. Check using `equals` or expected data rather than comparing references.

**Mistake 2: "`result == source` passed on my machine, so it always holds."**  
False. An optimization note is not an identity contract. `==` results should not drive business logic or tests.

**Mistake 3: "Any List where `add` fails can be reused directly."**  
False. `Collections.unmodifiableList(mutable)` is a view backed by a mutable list; `List.copyOf` must ensure the result does not reflect source modifications after copying.

**Mistake 4: "`copyOf` makes a deep copy, so element edits are hidden."**  
False. It shares element references; deep immutability requires separate design.

**Mistake 5: "`copyOf` permits `null` elements because the input is a List."**  
False. A `null` source or element causes `NullPointerException`.

**Mistake 6: "`var` infers the implementation class of `List.copyOf`."**  
False. The static type of the call is `List<E>`; `var` receives that exact type, not a specific internal JDK class.

**Mistake 7: "`List.copyOf` from a Set always returns a List in the order I wrote the Set literal."**  
False. It preserves the **actual iterator order of the source**; if the source does not guarantee order, the result does not promise a fixed order across runs either.

**Mistake 8: "Using `copyOf` makes it safe while the source is being edited concurrently."**  
False. The API does not turn concurrent collection traversal and mutation into an atomic snapshot; source concurrency must be controlled.

## 12. Self-Check Exercises

**Question 1.** Why might `List.copyOf(List.of("A"))` not need to create a new List object?  
**Answer:** The source is already unmodifiable and satisfies the result contract. Reuse is possible, though the API does not guarantee identity.

**Question 2.** `var a = List.of("A"); var b = List.copyOf(a);` — should you assert `a == b`?  
**Answer:** No. That tests identity, which the factory does not guarantee. Assert `a.equals(b)` and unmodifiable behavior if needed.

**Question 3.** `var view = Collections.unmodifiableList(mutable); var copy = List.copyOf(view);`; then an element is added to `mutable`. Does `copy` see the new element?  
**Answer:** No. `copyOf` must preserve the resulting structure against post-copy source modifications; `view` can reflect them because it is a wrapper backed by the source.

**Question 4.** Does `List.copyOf` automatically clone mutable objects that are elements?  
**Answer:** No. The result holds references to elements; object state changes can be visible in both source and result.

**Question 5.** Does `List.copyOf(Arrays.asList("A", null))` return a new List?  
**Answer:** No. The call throws `NullPointerException` because `copyOf` does not allow `null` elements.

**Question 6.** What static type does `var result = List.copyOf(List.of("X"));` have?  
**Answer:** `List<String>`. `var` infers the type from the generic method; it does not infer an internal implementation class name.

## 13. Takeaways

- **`List.copyOf` (Java 10+)** creates an unmodifiable List containing elements in the source's iteration order.
- If the source is a **suitable unmodifiable List**, Java can generally **reuse** it; this does **not** promise the result and source are always the same reference.
- `List.copyOf` results are **value-based**: do not use identity to compare contents, synchronize, or verify how many objects were allocated.
- If the source is a mutable collection or mutable-backed view, the `copyOf` result must not reflect structural source edits made **after** creation.
- `Collections.unmodifiableList` is a **view**, unlike a `copyOf` snapshot.
- `copyOf` **does not deep-copy** elements, rejects `null`, and does not automatically synchronize when the source is edited concurrently.
- Use `equals`/`hashCode`, `List` methods, and the content contract; avoid relying on internal class names or `==` outcomes.

## Official Currently Applicable References

- Java SE 26 — `List.copyOf`: result contract, `null` rules, note on possible reuse of unmodifiable Lists, value-based instances: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)
- Java SE 26 — *Creating Unmodifiable Lists, Sets, and Maps*: comparing `copyOf`, snapshots, and unmodifiable views: https://docs.oracle.com/en/java/javase/26/core/creating-immutable-lists-sets-and-maps.html
- Java SE 26 — `Collections.unmodifiableList`: view backed by the source: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)
- OpenJDK JEP 269 — Convenience Factory Methods for Collections: https://openjdk.org/jeps/269