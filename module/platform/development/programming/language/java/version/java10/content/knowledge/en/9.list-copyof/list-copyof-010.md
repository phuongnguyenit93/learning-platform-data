# Comparing the Contracts of `List.copyOf`, `new ArrayList`, and `Collections.unmodifiableList` (Java 10+)

## 1. Three APIs Serving Three Different Purposes

When you have a source collection and want a `List` to use elsewhere, Java offers several approaches. These three approaches **do not share the same contract**:

```java
List<String> source = new ArrayList<>(List.of("An", "Binh"));

var editable = new ArrayList<>(source);
var view = Collections.unmodifiableList(source);
var snapshot = List.copyOf(source);
```

The snippet above uses `List`, `ArrayList`, and `Collections` from `java.util`; the lines inside a method are illustrative code, not yet a standalone program.

- `new ArrayList<>(source)`: creates **a new, editable list** and copies the source's element references into it in iteration order.
- `Collections.unmodifiableList(source)`: returns **a view that cannot be modified through the view**, yet is **backed by `source` itself**. Anyone holding a reference to `source` can still modify it; changes will be visible through the view.
- `List.copyOf(source)`: returns **an unmodifiable list**, holding **a snapshot of the elements** at creation time in iteration order. Modifying the source later does not change the structure or element slot contents of the result.

**Do not equate "unmodifiable" with "snapshot."** A view that forbids direct modification can still change because the underlying data changes. Nor equate "snapshot" with "deep copy": both `new ArrayList<>(source)` and `List.copyOf(source)` hold **references to elements**, without deep-copying every object.

`List.copyOf` was introduced in Java 10 and remains a current API. `new ArrayList<>(Collection)` and `Collections.unmodifiableList` are also current APIs, not removed syntax or deprecated libraries.

## 2. Contract Comparison Table

| Property | `new ArrayList<>(source)` | `Collections.unmodifiableList(source)` | `List.copyOf(source)` |
| --- | --- | --- | --- |
| Result kind | A new `ArrayList` | A `List` view that cannot be modified directly | An unmodifiable `List` |
| Add/remove/replace elements via **result** | Allowed | No; mutating operations throw `UnsupportedOperationException` | No; mutating operations throw `UnsupportedOperationException` |
| Does result structure change if source is edited after creation? | No | **Yes**, because the view is backed by source | **No**, because it is a snapshot |
| Accepts `null` elements in source? | Yes | Yes, if source permits `null` | **No**; throws `NullPointerException` |
| Accepts `null` source itself? | No; throws `NullPointerException` | No; throws `NullPointerException` | No; throws `NullPointerException` |
| Deep-copies element objects? | No | No; uses the same source | No |
| Preserves element order? | Follows source iterator order at creation time | Follows the order currently exhibited by source | Follows source iterator order at creation time |
| Can you rely on each call creating a distinct identity? | `new ArrayList` is a new instance | Do not use a view as an identity/lock mechanism | **No**; value-based instance, may be reused |
| Primary purpose | Need a **modifiable** copy | Want to expose a **read-only view that updates with the source** | Want an **unmodifiable snapshot**, independent of source structural changes |

Distinguishing **modifiability through the returned reference** from **changeability due to external mutations** is the crux of this topic.

## 3. `new ArrayList<>(source)`: Structurally Independent and Modifiable Copy

The constructor `ArrayList(Collection<? extends E>)` creates a list with elements in the order provided by the source's iterator. This is a new `ArrayList` object, detached from the original list's structure:

```java
var source = new ArrayList<>(List.of("A", "B"));
var copy = new ArrayList<>(source);

source.set(0, "X");  // source: [X, B]
source.add("C");     // source: [X, B, C]
copy.add("D");       // copy: [A, B, D]
```

The state after those three operations is:

```text
source = [X, B, C]
copy   = [A, B, D]
```

The `source = ...` lines above **show state**, not printed output from the preceding Java snippet. The constructor only copies the collection of element references at call time; editing `source` does not alter `copy`'s structure and vice versa.

**Key contract points:**

- The result supports `add`, `remove`, `set`, `clear`, and other valid mutating operations.
- `ArrayList` allows `null` elements. The `new ArrayList<>(source)` constructor rejects only when the source collection itself is `null`.
- This is a **shallow copy**: if an element is a mutable object, both source and copy can reference that same object.
- `ArrayList` does not automatically synchronize operations across threads; separate concurrency design is needed if the same copy can be modified concurrently.

Choose this constructor when you need to **work on a copy**, such as sorting, removing elements, or adding elements without affecting the original list.

## 4. `Collections.unmodifiableList(source)`: Read-Only Yet *Live* View

`Collections.unmodifiableList(source)` creates an **unmodifiable view** of the passed-in list. View users cannot modify the list through the view:

```java
var source = new ArrayList<>(List.of("A", "B"));
var view = Collections.unmodifiableList(source);

// view.add("C");  // throws UnsupportedOperationException at runtime
// view.set(0, "X"); // also throws UnsupportedOperationException
```

However, the `source` reference can still be modified:

```java
source.set(0, "X");
source.add("C");
System.out.println(view); // [X, B, C]
```

**Core point:** the view only forbids changes **through the view itself**. It **does not lock**, **does not freeze**, and **does not prevent** holders of `source` from modifying the backing list. Therefore, `view` tracks the current contents of `source`.

Calling `Collections.unmodifiableList` is useful when **intentionally exposing live-updating data** while preventing callers from mutating directly. For example, a class can return a view of an internal list and allow changes only through controlled management methods. Nevertheless, callers observe new states, and if multiple threads access it, appropriate synchronization/publication mechanisms are needed.

**Do not treat an unmodifiable view as a snapshot:** obtaining a view at time T1 does not guarantee it keeps T1 contents when the backing list changes at T2.

## 5. `List.copyOf(source)`: Unmodifiable Snapshot That Rejects `null`

`List.copyOf(Collection<? extends E>)` returns an unmodifiable `List` containing the elements iterated from the source collection at call time:

```java
var source = new ArrayList<>(List.of("A", "B"));
var snapshot = List.copyOf(source);

source.set(0, "X");
source.add("C");

System.out.println(source);   // [X, B, C]
System.out.println(snapshot); // [A, B]
```

You cannot alter `snapshot` by calling `add`, `remove`, or `set` on it. Conversely, editing the structure of `source` after creating `snapshot` does not change the snapshot either.

Things to remember about the contract:

1. **No `null` elements:** if the source collection contains one or more `null` elements, calling `List.copyOf(source)` throws `NullPointerException`.
2. **No `null` collection:** `List.copyOf(null)` throws `NullPointerException`.
3. **Unmodifiable:** mutator operations on the result throw `UnsupportedOperationException`.
4. **Preserves elements in source iteration order:** with a List source, this order is the List order; duplicate elements are retained.
5. **Does not automatically deep-copy elements:** element objects can continue to be modified through other references.
6. **Value-based:** do not base logic on the identity of the returned instance; the factory may allocate a new object or reuse an existing one.

In particular, if the source is already a suitable **unmodifiable List**, the `copyOf` implementation **can generally reuse** the same instance without allocating another physical copy. Hence, calling `copyOf` does not promise generating a distinct object and you should not verify correctness via `original == snapshot`.

**Important:** the possibility of instance reuse does not waive the snapshot contract. If the input is an **unmodifiable view that still reflects backing list edits**, the result of `List.copyOf(view)` must still satisfy the rule of **not reflecting subsequent source changes**. Do not deduce "because the input forbids modification through the view, `copyOf` definitely keeps that view as-is."

## 6. Trying Source Edits: Three Different Results

Suppose the initial data is:

```java
var source = new ArrayList<>(List.of("An", "Binh"));
var editable = new ArrayList<>(source);
var view = Collections.unmodifiableList(source);
var snapshot = List.copyOf(source);

source.set(0, "Chi");
source.add("Dung");
editable.add("Em");
```

After execution:

| Reference | Contents | Why? |
| --- | --- | --- |
| `source` | `[Chi, Binh, Dung]` | Source list modified directly. |
| `editable` | `[An, Binh, Em]` | Copy structurally detached from source, with `Em` added separately. |
| `view` | `[Chi, Binh, Dung]` | View looking directly at backing `source`. |
| `snapshot` | `[An, Binh]` | `List.copyOf` preserves state at creation time. |

**Which actions fail?**

```java
view.add("X");      // UnsupportedOperationException at runtime
snapshot.add("X");  // UnsupportedOperationException at runtime
editable.add("X");  // valid
```

Java allows **compiling** all three calls because the declared type is `List` or `ArrayList`, which has the `add` method. For the two unmodifiable objects, the runtime contract of the implementation is what determines throwing the exception. Do not equate compiling `add` with a specific List permitting modification.

## 7. `null`: Where Choosing an API Changes the Outcome

`ArrayList` permits `null` elements, and an unmodifiable view exhibits that exact content if the backing list contains `null`. `List.copyOf`, however, actively rejects it:

```java
var source = new ArrayList<String>();
source.add("A");
source.add(null);

var copy = new ArrayList<>(source);              // [A, null]
var view = Collections.unmodifiableList(source); // [A, null]
// var snapshot = List.copyOf(source);           // NullPointerException
```

This case is critical when receiving data from an API that might contain `null`: switching from `new ArrayList<>(source)` to `List.copyOf(source)` does not just change **mutability**, it also changes the **data acceptance contract**.

There are two valid approaches depending on the domain:

- If `null` is invalid data: filter, normalize, or reject bad input before creating the snapshot, then use `List.copyOf`.
- If `null` carries genuine meaning and must be preserved: consider another structure/contract. For example, `Collections.unmodifiableList(new ArrayList<>(source))` can create an **unmodifiable view** over a copy that contains `null`, provided the backing copy is not mutated or exposed through another path. This is not a `List.copyOf` instance and does not share the same value-based specification.

Do not silently delete all `null`s just to be able to use `List.copyOf` if the business logic needs to distinguish "no element" from "an element whose value is null."

## 8. Both Copy and Snapshot Are Shallow: Mutable Elements Still Change

Independence of **list structure** does not guarantee independence of **element object state**.

```java
var builder = new StringBuilder("draft");
var source = new ArrayList<StringBuilder>();
source.add(builder);

var editable = new ArrayList<>(source);
var snapshot = List.copyOf(source);
var view = Collections.unmodifiableList(source);

builder.append("-done");

System.out.println(editable); // [draft-done]
System.out.println(snapshot); // [draft-done]
System.out.println(view);     // [draft-done]
```

Here all the lists hold **the same reference** to one `StringBuilder`. No `add` or `set` occurred on `snapshot`; we only mutated the element object from outside. Thus an "unmodifiable" list can still **appear to change** when printed.

To achieve a snapshot that is **deeply immutable in business semantics**, either make the elements immutable as well or create element copies per custom rules before placing them into the list. `List.copyOf` does not substitute for designing immutable value objects.

With `String`, `Integer`, and other common immutable types, sharing element references normally does not cause this issue. Still, inspect the nature of **each element type**, rather than judging immutability solely by the container.

## 9. `List.copyOf(Collections.unmodifiableList(source))` Is Not a Live View

Because a view does not allow direct modification, some mistakenly assume calling `copyOf` on it will keep reflecting the source:

```java
var source = new ArrayList<>(List.of("A", "B"));
var view = Collections.unmodifiableList(source);
var snapshot = List.copyOf(view);

source.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
```

`List.copyOf` has **a contract of a snapshot independent of subsequent modifications to the input collection**, even when that collection is an unmodifiable view. A wrapper forbidding direct modifications **does not mean the backing list no longer changes**.

Compare with:

```java
var first = List.of("A", "B");
var second = List.copyOf(first);
// Do not rely on first == second to test the program.
```

With `List.of`, the source is already an unmodifiable value-based list and may be reused. Yet this reuse is an **implementation choice**, not an identity guarantee for applications to rely on.

**Design rule:** use `List.copyOf` for **unmodifiable snapshot semantics**, not because of an expectation of "always a new copy" or "always the same object."

## 10. When to Use `Collections.unmodifiableList(new ArrayList<>(source))`?

Sometimes requirements demand both **no modification via the result** and **no reflection of subsequent source changes**, yet the data **can contain `null`**:

```java
var source = new ArrayList<String>();
source.add("A");
source.add(null);

List<String> snapshotView =
        Collections.unmodifiableList(new ArrayList<>(source));
```

This creates a new `ArrayList` and returns a view that cannot be modified directly over that copy. As long as no reference to the backing copy is kept or leaked to other code, the **list structure** cannot be modified externally through the view. Elements remain shallow references; `null`s are preserved.

Differences from `List.copyOf`:

- Can contain `null` per the contract of `ArrayList`.
- It is a **wrapper view** over a modifiable backing list, not a value-based `List.copyOf` instance.
- Involves an extra wrapper layer and a structural copy; one cannot assert cost is always better or worse than `List.copyOf` without context and benchmarks.
- If a reference to the backing copy is accidentally retained and exposed, `snapshotView` can change along with that backing list.

This remains a valid, current API usage, not a legacy workaround. However, when **the source contains no `null`**, and you want an **unmodifiable result independent of the source**, `List.copyOf(source)` usually expresses intent more concisely and clearly.

## 11. Differences in Identity, `equals`, and Sharing Across Multiple Threads

Three lists can have identical contents while carrying different identity contracts:

```java
var source = new ArrayList<>(List.of("A", "B"));
var copy = new ArrayList<>(source);
var view = Collections.unmodifiableList(source);
var snapshot = List.copyOf(source);

System.out.println(copy.equals(view));     // true
System.out.println(view.equals(snapshot)); // true
```

`List.equals` compares **elements by order and by value**. `equals` is the right way to compare **contents**.

For `List.copyOf`, the specification calls the result **value-based**:

- Do not use the result as a monitor in `synchronized(snapshot)`.
- Do not depend on `==` or `System.identityHashCode(snapshot)` to manage business identity.
- Do not assume every `List.copyOf` call returns a separate instance; the factory is allowed to reuse.

Regarding concurrency:

- `new ArrayList<>(source)` creates a modifiable list that is **not automatically thread-safe**.
- `Collections.unmodifiableList(source)` **does not make the backing source thread-safe**. If the source is modified concurrently while reading/iterating the view without proper coordination, race conditions, inconsistent states, or exceptions can occur.
- `List.copyOf(source)` prevents **list structural changes** after copying, but **creating a snapshot from a concurrently modified source** must be coordinated appropriately. It is not an atomic transaction/snapshot of an arbitrary backing list.
- None of these APIs automatically make **mutable element objects** thread-safe. Sharing safety still depends on safe publication of references and element immutability.

If a multithreaded configuration snapshot is needed, typically build the snapshot from a source whose updates are coordinated, then **publish safely** (for example via a `volatile` field or a structure with proper synchronization).

## 12. Complete Example Running on Java 17+

Save the following program into `CopyContractDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class CopyContractDemo {

    static void showFailure(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + "=none");
        } catch (UnsupportedOperationException | NullPointerException ex) {
            System.out.println(name + "=" + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<String>();
        source.add("An");
        source.add("Binh");

        var mutableCopy = new ArrayList<>(source);
        var liveView = Collections.unmodifiableList(source);
        var snapshot = List.copyOf(source);

        source.set(0, "Chi");
        source.add("Dung");
        mutableCopy.add("Em");

        System.out.println("source=" + source);
        System.out.println("mutableCopy=" + mutableCopy);
        System.out.println("liveView=" + liveView);
        System.out.println("snapshot=" + snapshot);

        showFailure("view.add", () -> liveView.add("X"));
        showFailure("snapshot.add", () -> snapshot.add("X"));

        var withNull = new ArrayList<String>(Arrays.asList("A", null));
        var nullableCopy = new ArrayList<>(withNull);
        var nullableView = Collections.unmodifiableList(withNull);
        System.out.println("nullableCopy=" + nullableCopy);
        System.out.println("nullableView=" + nullableView);
        showFailure("copyOf.null", () -> List.copyOf(withNull));

        var element = new StringBuilder("draft");
        var sourceElements = new ArrayList<StringBuilder>();
        sourceElements.add(element);
        var shallowSnapshot = List.copyOf(sourceElements);
        element.append("-done");
        System.out.println("shallowSnapshot=" + shallowSnapshot);

        var copyOfView = List.copyOf(liveView);
        source.add("Giap");
        System.out.println("view.after=" + liveView);
        System.out.println("copyOfView.after=" + copyOfView);
    }
}
```

Run command:

```bash
javac CopyContractDemo.java
java CopyContractDemo
```

**Exact** output:

```text
source=[Chi, Binh, Dung]
mutableCopy=[An, Binh, Em]
liveView=[Chi, Binh, Dung]
snapshot=[An, Binh]
view.add=UnsupportedOperationException
snapshot.add=UnsupportedOperationException
nullableCopy=[A, null]
nullableView=[A, null]
copyOf.null=NullPointerException
shallowSnapshot=[draft-done]
view.after=[Chi, Binh, Dung, Giap]
copyOfView.after=[Chi, Binh, Dung]
```

Step-by-step explanation:

1. `source` has its first element replaced and `Dung` added, so `liveView` observes the same new contents.
2. `mutableCopy` retains `An`/`Binh` from creation time and gets `Em` separately, without reflecting `source` structural changes.
3. `snapshot` keeps `[An, Binh]` despite `source` changing.
4. Both `add` calls through `liveView` and `snapshot` throw `UnsupportedOperationException`.
5. `ArrayList` and the unmodifiable view preserve `null`, whereas `List.copyOf` rejects `null` with `NullPointerException`.
6. Modifying the shared `StringBuilder` element makes even the read-only snapshot appear to change contents; it is not a deep copy.
7. `copyOfView` keeps `[Chi, Binh, Dung]` even though `Giap` is later added to `source`; demonstrating that calling `copyOf` on a view still honors the snapshot contract.

The example uses `var` for local variables, valid since Java 10; `List.copyOf` is also from Java 10. It uses no experimental features, deprecated APIs, or unguaranteed identity dependencies.

## 13. Choosing an API Based on Real-World Needs

| Requirement | Recommended choice | Reason |
| --- | --- | --- |
| Need a separate list to add, remove, sort | `new ArrayList<>(source)` | Structurally independent, modifiable copy |
| Need callers not to modify directly while observing backing data changes | `Collections.unmodifiableList(source)` | Live view over source |
| Need to publish a read-only snapshot when source may change later | `List.copyOf(source)` | Unmodifiable snapshot; disallows `null` |
| Need a read-only snapshot that must preserve `null` | `Collections.unmodifiableList(new ArrayList<>(source))` | Copy structure then wrap in a view, as long as backing copy is not leaked |
| Need a deeply immutable snapshot for mutable data | Copy/convert elements to immutable values then use `List.copyOf` | None of these three APIs automatically deep-copy |
| Need a read-only collection shared across multiple threads | Appropriate snapshot + safe elements + safe publication | "Structurally unmodifiable" does not replace concurrency design |

When designing a class API:

```java
final class Catalog {
    private final List<String> items = new ArrayList<>();

    void add(String item) {
        items.add(item);
    }

    List<String> snapshot() {
        return List.copyOf(items);
    }

    List<String> liveView() {
        return Collections.unmodifiableList(items);
    }
}
```

This is an **illustrative class**; it requires importing `java.util.List`, `ArrayList`, and `Collections`, and must not be used concurrently from multiple threads without synchronization. `snapshot()` intentionally returns data fixed at call time; `liveView()` intentionally returns a view reflecting subsequent `add` calls. Method names and API documentation should express **this distinction**, as callers can depend heavily on it.

## 14. Common Mistakes

| Misconception | Fact |
| --- | --- |
| "`Collections.unmodifiableList(source)` freezes `source`." | No, it only blocks modifications through the view. Anyone holding `source` can still modify it. |
| "`List.copyOf(source)` always creates a new object." | No identity promise; it may reuse a suitable unmodifiable list. |
| "`new ArrayList<>(source)` and `List.copyOf(source)` have the same edit permissions." | `ArrayList` is modifiable; the `copyOf` result is unmodifiable. |
| "`List.copyOf` accepts lists with `null` because Lists generally allow null." | No: `List.copyOf` throws `NullPointerException` if the source has `null`. |
| "If `snapshot` is unmodifiable, objects inside it are immutable too." | False: snapshot is shallow; mutable elements can change via another reference. |
| "If the input is an unmodifiable view, `List.copyOf` becomes a live view." | False: the `List.copyOf` result does not reflect subsequent changes to the source collection. |
| "Seeing `copyOf` equal under `equals` means they share the same monitor." | `equals` compares values; `copyOf` results are value-based, not for identity-based synchronization. |
| "A read-only view is thread-safe." | A view does not synchronize access to the backing list or mutable elements. |

## 15. Self-Check

Assume the necessary imports are present:

```java
var source = new ArrayList<>(List.of("A", "B"));
var a = new ArrayList<>(source);
var b = Collections.unmodifiableList(source);
var c = List.copyOf(source);

source.set(1, "X");
a.add("C");
```

**Question 1:** What are the contents of `a`, `b`, and `c`?

**Answer:** `a` is `[A, B, C]`, `b` is `[A, X]`, and `c` is `[A, B]`. `a` manages its own structure, `b` reflects `source`, and `c` keeps the snapshot.

**Question 2:** What happens if `b.clear()` or `c.set(0, "Y")` is called?

**Answer:** Both operations throw `UnsupportedOperationException` because neither result allows modification through the returned reference.

**Question 3:** If `source` contains a `null` and then `new ArrayList<>(source)`, `Collections.unmodifiableList(source)`, and `List.copyOf(source)` are created, what happens?

**Answer:** The first two APIs preserve `null`; `List.copyOf(source)` throws `NullPointerException`.

**Question 4:** Why is `List.copyOf(Collections.unmodifiableList(source))` still not a live view?

**Answer:** Because `copyOf` has a contract not to reflect subsequent modifications in the input collection. An unmodifiable view can change via its backing list, whereas the `copyOf` result must preserve the elements from creation time.

**Question 5:** If an element is a `StringBuilder` and its contents are edited, do the copy and snapshot show the changed element?

**Answer:** Potentially yes. The APIs listed above do not deep-copy `StringBuilder`; the lists hold the same reference. For deeply immutable data, you must use immutable elements or copy elements yourself.

## Conclusion

**Three contracts must be chosen according to your goal:**

- `new ArrayList<>(source)` — **structurally independent, modifiable copy**.
- `Collections.unmodifiableList(source)` — **view that cannot be modified directly, yet stays live with the backing list**.
- `List.copyOf(source)` — **unmodifiable snapshot, free of `null`, independent of subsequent structural changes to the source**.

None of the three deep-copies elements. To write reliable code, make clear whether an API returns **a copy to edit**, **a live-changing read-only view**, or **a read-only snapshot**. Also check `null` policies, mutable element references, and safety when sharing across threads.

## Official References

- [Java SE 26 — `List.copyOf` and Unmodifiable Lists Contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): specifies snapshot, `null`, value-based properties, and potential instance reuse.
- [Java SE 26 — `ArrayList(Collection)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayList.html#%3Cinit%3E(java.util.Collection)): creates a new list in iteration order, permitting `null` and content edits.
- [Java SE 26 — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): read-only view over a backing list.
- [Oracle Java Core Libraries — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/26/core/creating-immutable-lists-sets-and-maps.html): compares unmodifiable views and snapshots from `copyOf`.