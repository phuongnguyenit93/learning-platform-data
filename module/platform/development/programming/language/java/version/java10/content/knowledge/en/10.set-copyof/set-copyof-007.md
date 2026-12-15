# Impact When the Source Set Changes After `Set.copyOf` (Java 10+)

## 1. Goal and Short Answer

`Set.copyOf(Collection<? extends E>)` was added in **Java 10**. The method returns a `Set` that **cannot be modified through its API** (*unmodifiable set*), containing the elements taken from the source collection at the time of copying. If the source is a standard mutable `HashSet`, adding or removing elements in the source **after calling `Set.copyOf` does not change the membership of the resulting set**.

However, `Set.copyOf` **does not deep-copy each element object**. If the source holds a reference to a mutable object, the resulting set still holds a reference to that exact object. Consequently, mutating the object's state can be observed through the resulting set, and is especially dangerous if the mutated state participates in `equals()` or `hashCode()`.

This lesson distinguishes four operations that are often conflated:
1. **Adding/removing elements in the source set** after copying.
2. **Changing the state of an element object** referenced by both the source and the result.
3. **Modifying the resulting set** via `add`, `remove`, `clear`.
4. **Observing `Collections.unmodifiableSet(source)`** — a *view* wrapping the source, distinct from `Set.copyOf(source)`'s snapshot.

The rules and APIs presented still apply in modern Java. The standalone lab program uses JDK 17+; no preview features are needed.

## 2. What Does `Set.copyOf` Snapshot?

Suppose:

~~~java
Set<String> source = new HashSet<>(List.of("A", "B"));
Set<String> copy = Set.copyOf(source);
~~~

This is an illustrative snippet inside a method, importing `java.util.Set`, `HashSet`, `List`. Before modifying the source:

- `source` contains two elements `"A"`, `"B"`.
- `copy` contains the two corresponding elements.
- `copy` does not support structural mutation operations such as `add`, `remove`, `clear`.
- `String` is immutable, so sharing references to strings does not allow altering the contents of an existing string.

With a mutable `HashSet` input, you can picture:

~~~text
source (mutable HashSet)       copy (unmodifiable Set)
        |                              |
        v                              v
     {"A", "B"}                    {"A", "B"}
        |                              |
        +------ String "A" ------------+
        +------ String "B" ------------+
~~~

The two sets have **independent membership structures after copying**, though the element values are not necessarily new objects. Even though both sets have the same contents, **there is no guarantee on element iteration order** of the `Set.copyOf` result.

### 2.1. `copyOf` Is Not a View Tracking Every Source Change

~~~java
Set<String> source = new HashSet<>(List.of("A", "B"));
Set<String> copy = Set.copyOf(source);

source.add("C");
source.remove("A");

System.out.println(source.contains("C")); // true
System.out.println(copy.contains("C"));   // false
System.out.println(source.contains("A")); // false
System.out.println(copy.contains("A"));   // true
~~~

The copy still contains `"A"` even though the source removed it; the copy does not gain `"C"` merely because the source added `"C"`.

Note the **condition of the example**: `source` is a plain mutable `HashSet` and `copy` completed **before** the modifications. Do not equate this outcome with a concurrent read when multiple threads are modifying the source during `copyOf`.

### 2.2. What About Adding/Removing Through the Copy Itself?

~~~java
// copy.add("D");    // Compiles, but throws UnsupportedOperationException.
// copy.remove("A"); // Also throws UnsupportedOperationException.
// copy.clear();     // Also throws UnsupportedOperationException.
~~~

The error occurs at **runtime** when executing the operation, not because Java forbids calling these methods on type `Set` at compile time. The `Set` interface declares those methods; the implementation returned by `Set.copyOf` does not support modification.

You may catch `UnsupportedOperationException` for demonstration, yet in application code treat this as an **unmodifiable contract** and avoid using exceptions for normal control flow.

## 3. Comparing `Set.copyOf(source)` and `Collections.unmodifiableSet(source)`

Both results forbid structural edits through the returned reference, yet their **relationship with the source** differs:

~~~java
Set<String> source = new HashSet<>(List.of("A", "B"));

Set<String> snapshot = Set.copyOf(source);
Set<String> view = Collections.unmodifiableSet(source);

source.add("C");
source.remove("A");
~~~

After the two operations on the source:

| Variable | Current Elements | Explanation |
| --- | --- | --- |
| `source` | `B`, `C` | Original set was modified directly |
| `snapshot` | `A`, `B` | `Set.copyOf` captured membership from the mutable source prior to changes |
| `view` | `B`, `C` | `Collections.unmodifiableSet` is a wrapper looking into the original set |

**Core distinction:**
- **Snapshot:** from a plain mutable `HashSet`, the `Set.copyOf` result is not updated by `source.add/remove` after the time of copying.
- **Unmodifiable view:** a wrapper around `source`. It cannot be modified through the wrapper, yet **any code still holding `source` can modify `source`**, and `view` reflects those changes.
- Neither automatically turns **mutable element objects** into immutable ones.

Example to contrast with a snapshot without relying on Java 10:

~~~java
Set<String> detachedView =
        Collections.unmodifiableSet(new HashSet<>(source));
~~~

The snippet above creates a **shallow copy of the source set** via `new HashSet<>(source)`, then wraps that copy in an unmodifiable view. Later membership changes to `source` do not change `detachedView`; however, element objects may still be shared.

Merely having *unmodifiable* in a method name does not mean the output is a detached snapshot. Check whether the wrapper **wraps the source directly** or **wraps a separate copy**.

## 4. Changing an Element Object's State: The Copy Can Still See It

Suppose each element is a `Product` object with a fixed `id` and a modifiable `label`:

~~~java
final class Product {
    final int id;
    String label;

    Product(int id, String label) {
        this.id = id;
        this.label = label;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Product p && id == p.id;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(id);
    }
}
~~~

*This is an illustrative type definition, not a standalone program. The full program in section 8 uses a similar class.*

Here `equals` and `hashCode` **depend solely on the unchanging `id`**, illustrating mutating `label` without breaking `Set` membership conditions.

~~~java
var original = new Product(1, "Old");
Set<Product> source = new HashSet<>();
source.add(original);

Set<Product> copy = Set.copyOf(source);

original.label = "New";

System.out.println(copy.contains(original)); // true
System.out.println(copy.iterator().next().label); // New
~~~

Two facts hold simultaneously:
- The set `copy` does not support `copy.add(...)` or `copy.remove(...)`.
- The set `copy` still holds **the exact `original` object**, so it sees `label` changed to `New`.

That is a **shallow copy of element objects**. `Set.copyOf` does not invoke any copy constructor, `clone()`, or `deepCopy()` method on each `Product`.

### 4.1. Removing an Object from the Source Does Not Make It Vanish from the Copy

~~~java
source.remove(original);
System.out.println(source.contains(original)); // false
System.out.println(copy.contains(original));   // true
~~~

After creating the snapshot, membership of the source and the result no longer have to match. Because `copy` still references `original`, the object remains accessible through the copy. An element removed from the source **is not necessarily eligible for garbage collection** while the copy still holds a reference to it.

### 4.2. Replacing an Object with Another Does Not Affect the Old Snapshot

`Set` does not have `set(index, value)` like `List`; "replacing" an element corresponds to one or more **remove/add** operations, depending on `equals` and `hashCode` rules:

~~~java
source.remove(original);
source.add(new Product(2, "Replacement"));
~~~

The previously created `copy` still points to `original`; it does not switch to `Product(2, "Replacement")`. Do not use positions or iteration order to describe changes in a `Set`: sets have no element indices under the `Set` contract.

## 5. Important Warning: Mutable Keys with `equals()`/`hashCode()`

A specific hazard with `Set` is **mutating fields that contribute to `equals()` or `hashCode()` while the element is already in the set**.

Suppose `Product.hashCode()` were computed from `label` instead of `id`, and `label` could change. When you add the object to a `HashSet` and then edit `label`, the hashing state can **no longer match** its internal storage slot. Likewise, `Set.copyOf` may use a hash-based representation; thus, **you cannot rely on `contains` or `remove` behaving as if nothing changed** when element mutation alters equality/hashing.

Example **intentionally illustrating a risky design**, not code for predicting stdout:

~~~java
// Suppose MutableKey.equals/hashCode depends on key,
// and key can be modified after being added to a Set.
var key = new MutableKey("before");
Set<MutableKey> source = new HashSet<>();
source.add(key);

Set<MutableKey> snapshot = Set.copyOf(source);
key.setKey("after");

// DO NOT assume source.contains(key) or snapshot.contains(key)
// always gives the same result as when key was "before".
~~~

`MutableKey` is a hypothetical type described in the comment, **not defined here**. The snippet only illustrates a situation to avoid; the complete Java 17+ program in section 8 avoids this issue by using an immutable `id` for `equals`/`hashCode`.

**Practical rules:**
- Only use elements with stable `equals`/`hashCode` while they reside in a hash-based set.
- If an object holds mutable data, avoid putting modifiable fields into the identity used as the set key.
- If identity must be based on changeable data, consider **creating a new object** and managing replacement cleanly rather than mutating the key of an object already in the set.
- Do not rely on `Set.copyOf`'s iteration order, and do not try to "repair" a mutated hash hoping a `contains` call will self-recover.

This connects directly to the question "the source set changed": sometimes **the source never called `add/remove`**, yet mutating element state causes set observation and membership checks to become unreliable.

## 6. `Set.copyOf` Has No Guaranteed Iteration Order

When `source` is a `LinkedHashSet`, elements in the source are normally iterated in insertion order; when `source` is a `TreeSet`, elements are iterated according to its comparator. Yet **`Set.copyOf` does not guarantee preserving the source's iteration order**, either before or after the source changes.

~~~java
Set<String> source = new LinkedHashSet<>(List.of("C", "A", "B"));
Set<String> copy = Set.copyOf(source);

// Do not rely on copy.toString() printing [C, A, B].
// Do not rely on copy.iterator().next() returning "C".
~~~

To display **deterministic** output while learning or testing, you can build a sorted collection/list from the set:

~~~java
System.out.println(new TreeSet<>(copy)); // [A, B, C]
~~~

The illustrative snippet above requires importing `Set`, `LinkedHashSet`, `List`, and `TreeSet` from `java.util`.

Creating a `TreeSet` is solely for **ordered display** in the example. It does not mean the `Set.copyOf` copy itself is sorted.

## 7. API Conditions to Know When the Source Changes

### 7.1. `null` Elements

`HashSet` can hold `null`, yet `Set.copyOf` **does not allow `null` elements**:

~~~java
Set<String> source = new HashSet<>();
source.add("A");
source.add(null);

// Set.copyOf(source); // Throws NullPointerException
~~~

A `null` source collection also causes `NullPointerException`. If a source can contain `null`, decide the data contract upfront: filter blank/null values or use a meaningful representation type. Do not silently drop data if business logic needs to know about it.

### 7.2. Duplicate Elements

The parameter of `Set.copyOf` is `Collection`, **not necessarily `Set`**. If the source is a `List` containing elements equal under `equals`, the result is a set and therefore does not keep every duplicate:

~~~java
var source = List.of("A", "A", "B");
var copy = Set.copyOf(source);

System.out.println(copy.size()); // 2
~~~

If multiple objects have **different references yet are considered equal** under `equals`, the API may pick **any one of the duplicates** as the representative. Do not rely on the retained object being the first or last occurrence in the source collection.

This also shows that `Set.copyOf` is an **equality-based set membership snapshot**, not a backup preserving every position of a `List`.

### 7.3. Does Not Always Allocate a Brand-New Set Object

If the passed-in collection is already a **suitable unmodifiable set**, `Set.copyOf` may reuse the instance rather than creating a new copy. Therefore, you should not generally test with:

~~~java
Set<String> original = Set.of("A", "B");
Set<String> copy = Set.copyOf(original);

// Do not require original != copy;
// rely only on the element contract and unmodifiability.
~~~

The main example in this lesson always uses a mutable `HashSet` to illustrate **the source changing after creating the snapshot**. Do not generalize from that to claim `Set.copyOf` must allocate a new object for **every** kind of input.

### 7.4. Source Modified Concurrently During Copying

`Set.copyOf` is not an atomic snapshot transaction over a collection being mutated without synchronization. If another thread adds/removes elements **while** code is iterating or copying the source, do not assume the output is a point-in-time consistent snapshot. Apply synchronization, ownership, or concurrent/snapshot mechanisms suited to your application's requirements.

Once `copyOf` finishes in a **single-threaded** example, membership changes on the source `HashSet` are not automatically reflected in the snapshot.

## 8. Standalone Java 17+ Program: Source Changes, Views, and Mutable Elements

Create the file **SetCopyOfSourceChangeDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

public class SetCopyOfSourceChangeDemo {
    static final class Item {
        private final int id;
        private String label;

        Item(int id, String label) {
            this.id = id;
            this.label = label;
        }

        void rename(String newLabel) {
            this.label = newLabel;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Item item && id == item.id;
        }

        @Override
        public int hashCode() {
            return Integer.hashCode(id);
        }
    }

    static String sorted(Set<String> values) {
        return new TreeSet<>(values).toString();
    }

    public static void main(String[] args) {
        Set<String> source = new HashSet<>(List.of("A", "B"));
        Set<String> snapshot = Set.copyOf(source);
        Set<String> view = Collections.unmodifiableSet(source);

        System.out.println("snapshot before = " + sorted(snapshot));

        source.add("C");
        source.remove("A");

        System.out.println("source after = " + sorted(source));
        System.out.println("snapshot after = " + sorted(snapshot));
        System.out.println("view after = " + sorted(view));
        System.out.println("snapshot has A = " + snapshot.contains("A"));
        System.out.println("snapshot has C = " + snapshot.contains("C"));

        try {
            snapshot.add("D");
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot add = blocked");
        }

        // Objects shared between the source HashSet and the copy.
        var original = new Item(1, "one");
        var other = new Item(2, "two");

        Set<Item> items = new HashSet<>();
        items.add(original);
        items.add(other);
        Set<Item> objectsCopy = Set.copyOf(items);

        System.out.println("same item reference = "
                + objectsCopy.stream().anyMatch(x -> x == original));

        original.rename("ONE");
        String labelFromCopy = objectsCopy.stream()
                .filter(x -> x.id == 1)
                .findFirst()
                .orElseThrow()
                .label;
        System.out.println("label via copy = " + labelFromCopy);

        items.remove(original);
        System.out.println("source contains first = "
                + items.contains(original));
        System.out.println("copy contains first = "
                + objectsCopy.contains(original));
        System.out.println("copy size = " + objectsCopy.size());

        // A Collection input can contain duplicate elements.
        Set<String> deduplicated = Set.copyOf(List.of("X", "X", "Y"));
        System.out.println("deduplicated size = " + deduplicated.size());

        try {
            Set.copyOf(Arrays.asList("X", null));
        } catch (NullPointerException ex) {
            System.out.println("copyOf null = rejected");
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac SetCopyOfSourceChangeDemo.java
java SetCopyOfSourceChangeDemo
~~~

**Exact output:**

~~~text
snapshot before = [A, B]
source after = [B, C]
snapshot after = [A, B]
view after = [B, C]
snapshot has A = true
snapshot has C = false
snapshot add = blocked
same item reference = true
label via copy = ONE
source contains first = false
copy contains first = true
copy size = 2
deduplicated size = 2
copyOf null = rejected
~~~

### Output Analysis

1. **`source.add("C")` and `source.remove("A")`:** `source` changes to `{B,C}`, while the previously created `snapshot` still holds `{A,B}`.
2. **`view`:** the `Collections.unmodifiableSet(source)` wrapper reflects the backing set after mutation.
3. **`snapshot.add("D")`:** rejected because the `Set.copyOf` result is unmodifiable.
4. **`same item reference = true`:** `objectsCopy` retains the exact `original` object rather than creating a new `Item`.
5. **`original.rename("ONE")`:** `label` changes, and `ONE` can be read through the element in `objectsCopy`.
6. **`items.remove(original)`:** the source set no longer contains `original`, yet the copy still contains that exact object.
7. **`Item.equals`/`hashCode` use only the immutable `id`**, so changing `label` does not alter the membership key and does not cause unpredictable hashing errors.
8. **Duplicate elements:** `Set.copyOf(List.of("X","X","Y"))` has two distinct elements.
9. **`null`:** `Set.copyOf` rejects a collection containing a `null` element.

The example displays `Set<String>` through `TreeSet`, so stdout **does not depend on the unspecified iteration order** of `HashSet` or `Set.copyOf`.

## 9. Comparing Types of Changes After Copying

Assume `source` is a mutable `HashSet<Item>` and `snapshot = Set.copyOf(source)` has completed:

| Action After Copying | Does `snapshot` Membership Change? | Notes |
| --- | --- | --- |
| `source.add(newItem)` | No | The new item only appears in `source`, unless already equivalent to an existing item |
| `source.remove(item)` | No | `snapshot` still holds the captured item reference |
| `source.clear()` | No | `snapshot` does not become empty just because `source` was cleared |
| `source` is reassigned to a different set | No | Reassigning the source variable does not change `snapshot` |
| `item.rename(...)` on a field not participating in equality/hashing | Membership unchanged; **visible item state changes** | Both sets still share the object |
| Modifying a field used in `equals`/`hashCode` of an item | **Do not rely on the outcome** | Can break set lookup behavior |
| `snapshot.add/remove` | Cannot execute | Throws `UnsupportedOperationException` |
| Calling `Collections.unmodifiableSet(source)` then mutating `source` | The view changes with `source` | A wrapper is not a snapshot |

Each row distinguishes **membership** (which objects belong to the set) from **element object state**. Printing an item whose field changed does not prove a new member was added or removed.

## 10. If Data Must Be Truly Independent of the Source

`Set.copyOf` is usually sufficient if elements are immutable, such as strings or well-designed value objects. If elements are mutable and the API requires independence, **defensive copying at the element level** is needed.

### 10.1. Copying Each Element

Suppose `Item` has a copy constructor or `copy()` that fully copies any mutable state needing protection:

~~~java
Set<Item> independent = source.stream()
        .map(Item::copy)
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
~~~

This is an **illustrative snippet** (not a standalone program; the `Item` type in section 8 does not declare `copy()`). Since Java 10, `Collectors.toUnmodifiableSet()` supports creating an unmodifiable set from a stream, while **`Item::copy`** is the step ensuring element object isolation. If the class has nested mutable objects, `copy()` must copy that state according to its contract too.

If `Item::copy` simply calls `new Item(id,label)` with primitives or immutable components as in section 8's model, that may suffice for simple models; if it has a mutable `Address`, handle `Address` accordingly.

### 10.2. Converting to an Immutable Value Object

When only ID and label need to be published, use a record with immutable components:

~~~java
record ItemSnapshot(int id, String label) {}

Set<ItemSnapshot> safe = source.stream()
        .map(item -> new ItemSnapshot(item.id, item.label))
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
~~~

This snippet illustrates **JDK 17+** code inside a class/method with visibility to `Item.id` and `Item.label`. `record ItemSnapshot` consists of `int` and `String`, so the published data holds no reference to the mutable `Item`.

**Do not generalize** that every record is deeply immutable: a record holding a `List<MutableItem>` or a mutable object can still expose mutable state.

### 10.3. Avoiding Costly Copies When Elements Are Immutable

For `Set<String>`, the shared references are immutable `String` objects. Modifying `source` via `add`/`remove` does not alter snapshot contents; `String` objects themselves cannot be mutated in place. In this case, `Set.copyOf` is usually the right choice for publishing an unmodifiable set result.

## 11. Common Mistakes

**Mistake 1 — "When the source set adds a new element, the copy updates automatically."**  
False for `Set.copyOf` created from a mutable `HashSet` prior to the addition. To get a view tracking the source, `Collections.unmodifiableSet(source)` is a different mechanism.

**Mistake 2 — "When the source removes an element, the copy drops that element too."**  
No. The snapshot retains the captured elements; if an element is a mutable object, the copy can still hold a reference to it after it is gone from the source.

**Mistake 3 — "Unmodifiable set means immutable elements."**  
No. `Set.copyOf` prevents modifying the set through its API; it does not freeze object state.

**Mistake 4 — "Mutating a mutable field in an element object changes set membership."**  
Not necessarily. If the field does not participate in `equals`/`hashCode`, membership is unchanged. If it does participate, the mutation can break lookup consistency.

**Mistake 5 — "`Set.copyOf` preserves the order of a source `LinkedHashSet` or `TreeSet`."**  
There is no such contract. If logic needs order, use a data structure and API with an appropriate ordering contract rather than relying on `Set.copyOf` output.

**Mistake 6 — "`Set.copyOf` always creates a new set object."**  
Not necessarily when the input is already a suitable unmodifiable set. Test contents and contract, do not use `source != copy` as a general rule.

**Mistake 7 — "`Set.copyOf` keeps duplicate objects from a source List."**  
No. The result is a set and therefore keeps only distinct elements under equality; for duplicates, do not rely on which object is chosen.

**Mistake 8 — "You can copy while the source is concurrently modified without coordination."**  
Do not assume that. If the source is modified by another thread during copying, an appropriate synchronization or snapshot mechanism is needed to meet consistency requirements.

## 12. Self-Check Questions

**1. Given `source = new HashSet<>(Set.of("A","B"))`, then `copy = Set.copyOf(source)`. If `source.add("C")` is called, what is `copy.contains("C")`?**  
`false` in the scenario where the mutable source was copied before the modification. Snapshot membership does not auto-update.

**2. If `source.remove("A")` is called after copying, is `copy.contains("A")` still `true`?**  
Yes, provided `"A"` was in the set at copy time and no abnormal operation altered the element object's equality.

**3. Why can `Collections.unmodifiableSet(source)` see new elements when the source calls `add`?**  
Because it is a **view** directly wrapping the source set, rather than a detached structural snapshot.

**4. Does `Set.copyOf` clone each element object?**  
No. It stores existing element objects by reference and does not perform a deep copy.

**5. If an element has a mutable `name` field while `equals`/`hashCode` depend only on a `final id`, does changing `name` make the element disappear from the snapshot?**  
No, because the equality/hashing key is unchanged; however, the new name can be observed through the element reference in the snapshot.

**6. What is the concern if `hashCode()` uses a field you mutate after adding the object to a `HashSet`?**  
Lookups or hash-based operations may no longer behave as expected. State participating in equality/hashing should not be mutated while the object is a set element.

**7. How many elements does `Set.copyOf(List.of("A","A","B"))` have?**  
Two distinct elements. The API does not retain multiple equal copies like a `List`.

**8. Should `snapshot.iterator().next()` be used to predict the first element in the source's insertion order?**  
No. `Set.copyOf` does not guarantee iteration order.

**9. Does `Set.copyOf` accept a source containing `null`?**  
No, it throws `NullPointerException`.

**10. When is deep copying needed instead of just calling `Set.copyOf`?**  
When published data must be isolated from mutable objects in the source; create new objects for any mutable state the contract requires isolating, or convert to immutable value objects.

## 13. Lesson Takeaways

- **`Set.copyOf` (Java 10+) creates an unmodifiable membership snapshot from a normal mutable source**, rather than a view tracking subsequent `add`/`remove` changes.
- **Element objects may still be shared by reference**; mutating an object's state can be observed through the snapshot.
- **Do not mutate fields participating in `equals`/`hashCode` while an object is a set element**, especially in hash-based structures.
- **`Collections.unmodifiableSet(source)` is a view**, distinct from `Set.copyOf(source)`'s snapshot mechanism.
- **Do not rely on iteration order, a new set identity, or duplicate selection order** unless the API guarantees it.
- If the API must isolate element state too, use **deep copies or immutable value objects** with a clear contract.

**Current official references:**
- [Java SE 17 — `Set.copyOf(Collection)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)).
- [Java SE 17 — `Collections.unmodifiableSet(Set)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableSet(java.util.Set)).
- [Java SE 17 — `HashSet`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HashSet.html).
- [Java SE 17 — `Collectors.toUnmodifiableSet()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableSet()).
