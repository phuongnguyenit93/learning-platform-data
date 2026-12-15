# Implementation Class and Object Identity Non-Guarantees for Read-Only Collections (Java 10+)

## 1. Why Does This Topic Matter?

Java provides factory methods that create collections **unmodifiable through the collection API** (*unmodifiable collection*):

```java
var names = java.util.List.of("An", "Binh");
var roles = java.util.Set.of("USER", "ADMIN");
var scores = java.util.Map.of("An", 9, "Binh", 8);
```

`List.of`, `Set.of`, and `Map.of` have existed since Java 9. Since **Java 10**, `List.copyOf`, `Set.copyOf`, and `Map.copyOf` were added to create unmodifiable collections from an input collection/map. During the same release, Java 10 introduced `var` for local variables, making idioms like `var names = List.of(...)` common.

A common point of confusion is that *unmodifiable* behavior **does not mean** the API promises to return a specific implementation class or a brand-new object with a unique identity. The specification of these factories states what you are allowed to rely on:

- **Guaranteed:** contents and the corresponding interface contract (`List`, `Set`, `Map`); specified mutating operations throw `UnsupportedOperationException`; rules for `null`, duplicates, and ordering depending on type.
- **Not guaranteed:** the specific internal class used to store data; whether collections from two calls share the same reference; any operation relying on **object identity** having stable meaning.
- **Not implied:** that because a collection cannot be structurally modified, objects **inside** it are also immutable, or that the collection itself can be used as a reliable synchronization lock.

This lesson focuses on **the boundaries of the API contract**, how to use unmodifiable collections properly, and how to avoid code that depends on JDK implementation details.

## 2. Which Guarantees Can You Rely On?

| Collection creation API | Key content guarantees | Things you must not assume |
| --- | --- | --- |
| `List.of(...)` | Unmodifiable list; **exact order of arguments**; rejects `null` elements | Internal implementation class, reference identity of the result |
| `Set.of(...)` | Unmodifiable set; contains no `null`; duplicate elements at creation cause `IllegalArgumentException` | **Iteration order**, implementation class, and identity |
| `Map.of(...)` / `Map.ofEntries(...)` | Unmodifiable map; rejects `null` keys/values; duplicate keys at creation cause `IllegalArgumentException` | **Entry/key iteration order**, implementation class, and identity |
| `List.copyOf(collection)` | Unmodifiable list; takes elements in **input iteration order**; subsequent structural changes to input do not change the result list | Always creating a new object, deep-copying elements, implementation class |
| `Set.copyOf(collection)` | Unmodifiable set; no `null`; subsequent edits to input collection do not change result | Iteration order; which specific element is kept when input has equal elements; always creating a new object |
| `Map.copyOf(map)` | Unmodifiable map; rejects `null` keys/values; subsequent mapping changes in input map do not change result | Iteration order, deep copy of keys/values, or new object identity |

These characteristics are a stable contract of the modern Java Collections Framework, **independent of internal class names in any specific JDK release**.

### 2.1. Disallowing Collection Modification Through the API

```java
var list = java.util.List.of("A", "B");
// list.add("C"); // Syntactically valid, yet throws UnsupportedOperationException at runtime.
```

Methods that alter structure or replace elements such as `add`, `remove`, and `set` fail on a list returned by `List.of`. Similarly, `Set.of` disallows adding/removing elements and `Map.of` disallows `put`, `remove`, or updating mappings.

**Do not use calling a mutator method as a way to check "which collection class this is"**: that only tests the call's behavior, without identifying an implementation class or stable identity.

### 2.2. `null` and Duplicate Elements/Keys

```java
// List.of("A", null);          // Throws NullPointerException.
// Set.of("A", "A");            // Throws IllegalArgumentException.
// Map.of("x", 1, "x", 2);      // Throws IllegalArgumentException due to duplicate key.
// Map.of("x", null);           // Throws NullPointerException.
```

`List.of("A", "A")` is **valid**, because `List` allows duplicate elements. With `Set.copyOf` from a collection having duplicates, the result is a deduplicated set; if multiple objects are equal, **do not rely on which specific object will be retained**. This rule differs from `Set.of`, which rejects duplicate arguments.

### 2.3. Different Guarantees on Ordering

```java
var list = java.util.List.of("A", "B", "C");
System.out.println(list); // [A, B, C], order guaranteed by List
```

For `Set.of("A", "B", "C")` or `Map.of("A", 1, "B", 2)`, **iteration order is unspecified** and can change across runs, JDK versions, or implementations. Do not write tests assuming `Set.of` always iterates in exact argument order.

If ordering is needed, choose a structure or copy with a **well-defined ordering contract**, such as sorting results in a `List` or using a collection matching the ordering requirement; do not infer from an order observed on one machine.

## 3. No Guarantee of a Concrete Implementation Class

A method declares returning an interface:

```java
java.util.List<String> names = java.util.List.of("An", "Binh");
```

The contract the developer receives is **an unmodifiable `List<String>`** with the documented properties. The JDK may use different internal classes based on element count, memory optimizations, or implementation version. Therefore:

- Do not cast to `ArrayList`, `LinkedList`, or an internal class you saw in a debugger.
- Do not compare strings from `getClass().getName()` against a specific JDK class name to drive business logic.
- Do not assume collections with one, two, or more elements must share the same internal class name.
- Do not use reflection to construct objects of these internal classes or depend on their private field layouts.

Intentional example illustrating **unsafe** thinking:

```java
// Do not write:
// boolean isExpected = list.getClass().getName()
//         .equals("java.util.ImmutableCollections$ListN");
// var arrayList = (java.util.ArrayList<String>) java.util.List.of("A");
```

The first line relies on internal details; the second casts contrary to the contract and can fail at runtime. The name `ImmutableCollections$ListN` here is merely an **example of an internal implementation name observed in one JDK**, not an API-guaranteed class name or something an application should use.

The right approach is to work through **interfaces** and standard methods:

```java
java.util.List<String> names = java.util.List.of("A", "B");
System.out.println(names.size());   // 2
System.out.println(names.get(0));  // A
```

With `var`, the rule is the same:

```java
var names = java.util.List.of("A", "B"); // Static type List<String>
```

`var` receives the **static return type `List<String>`** of the factory method. It does **not** turn the declaration into the concrete runtime class observed by `getClass()`.

## 4. No Guarantee of Object Identity

Collections created by `List.of`/`List.copyOf`, `Set.of`/`Set.copyOf`, and `Map.of`/`Map.copyOf` belong to the **value-based instances** category per the API documentation.

This means users must treat instances that are **equal by value** as interchangeable. JDK providers are free to **create new objects or reuse existing ones** for factory results. Thus, code must not depend on whether two calls:

```java
var left  = java.util.List.of("A", "B");
var right = java.util.List.of("A", "B");
```

return **the same reference** or **two different references**. The expressions `left == right` and `left != right` are syntactically valid reference comparisons, yet **their boolean value is not a stable promise of the factory API**. They may differ across implementations; do not write tests or business conditions based on that result.

### 4.1. Comparing Contents with `equals`

For collections:

```java
var a = java.util.List.of("A", "B");
var b = java.util.List.of("A", "B");
System.out.println(a.equals(b)); // true
```

`List.equals` compares **elements in order**. For `Set.equals`, order is not a deciding factor; for `Map.equals`, key–value mappings determine equality. For example:

```java
var setA = java.util.Set.of("red", "blue");
var setB = java.util.Set.of("blue", "red");
System.out.println(setA.equals(setB)); // true

var mapA = java.util.Map.of("x", 1, "y", 2);
var mapB = java.util.Map.of("y", 2, "x", 1);
System.out.println(mapA.equals(mapB)); // true
```

`hashCode()` under the collection contract is also content-based, consistent with `equals`. **Do not substitute `System.identityHashCode`** when the intent is to compare or group collections with equivalent contents.

### 4.2. Do Not Use Value-Based Collections as Synchronization Locks

Because identity is not guaranteed, avoid:

```java
// Should not be used as a synchronization design:
var items = java.util.List.of("A", "B");
synchronized (items) {
    // Code assuming items' identity is a stable lock.
}
```

Even though `synchronized` may currently compile, the API documentation warns **not to use value-based instances for synchronization**, as behavior can be unpredictable and may change in future releases.

Instead, use a lock with privately controlled identity:

```java
final Object lock = new Object();
var items = java.util.List.of("A", "B");

synchronized (lock) {
    System.out.println(items.size());
}
```

This is a **syntax-illustration snippet** placed inside a method; in a multithreaded application, the lock must be properly shared among the threads needing synchronization, rather than creating a new lock arbitrarily on every access. When only reading immutable data, many cases **do not need** `synchronized`; cross-thread safety still depends on data publication and the state of internal elements.

### 4.3. Do Not Use Identity as a Data Contract

For value-based collections, avoid using the result of `==`, `System.identityHashCode`, **identity**-based metadata attachment mechanisms, or assuming invariant identity across reuse/reconstruction as a business basis. For example, if you want a key representing a list of items, use `List.equals`/`hashCode` or a dedicated business key, not the object's address or reference identity.

**Distinction:** this remark applies to **collections returned from factories documented as value-based**. Do not conclude that every `ArrayList` instance or every view created by `Collections.unmodifiableList` shares these exact identity semantics.

## 5. `copyOf` Does Not Guarantee Allocating a New Object

The `copyOf` methods do not promise "every call always returns a different object":

```java
var original = java.util.List.of("A", "B");
var copied = java.util.List.copyOf(original);
```

Because `original` is already an unmodifiable list, `List.copyOf` **is allowed to reuse an appropriate instance**. Do not rely on `original == copied` or `original != copied`; the API guarantees the result's properties and contents, not its identity.

Similarly, `Set.copyOf` and `Map.copyOf` may optimize by avoiding a new copy when the input is already suitable. The reason to use `copyOf` is to establish an **unmodifiable contract and decouple the output data structure from a modifiable source**, not to force a new identity.

### 5.1. Structural Copy from a Modifiable Collection

```java
var source = new java.util.ArrayList<>(java.util.List.of("A", "B"));
var snapshot = java.util.List.copyOf(source);
source.add("C");

System.out.println(snapshot); // [A, B]
System.out.println(source);   // [A, B, C]
```

`List.copyOf(source)` takes the elements at the time the result is created. When `source` is structurally modified afterward, `snapshot` does not reflect `add("C")`. `Map.copyOf` behaves similarly with respect to mapping modifications on the input map.

### 5.2. Difference from an Unmodifiable View via `Collections.unmodifiableList`

```java
var source = new java.util.ArrayList<>(java.util.List.of("A", "B"));
var view = java.util.Collections.unmodifiableList(source);
source.add("C");

System.out.println(view); // [A, B, C]
```

`Collections.unmodifiableList(source)` creates an **unmodifiable view backed by the original list**. You cannot call `view.add(...)`, yet if another party modifies `source`, the content observed through `view` changes. Conversely, `List.copyOf(source)` produces a result unaffected by subsequent structural changes to `source`.

| Usage | Modify via result variable | Modify source list afterward | Guaranteed new result object each time? |
| --- | --- | --- | --- |
| `List.of("A", "B")` | No | No modifiable source list passed in | No |
| `List.copyOf(source)` | No | Does not affect result list structure | No |
| `Collections.unmodifiableList(source)` | No | Can reflect changes to `source` | Check the wrapper's own contract; do not use it to infer `List.of` identity rules |

Do not equate an **unmodifiable view** with an **unmodifiable snapshot** in API design.

## 6. An Unmodifiable Collection Can Still Contain Modifiable Elements

*Unmodifiability* describes **collection structure and replacing element references**; it does not guarantee that contained objects are immutable.

```java
class Note {
    String text;

    Note(String text) {
        this.text = text;
    }
}

var note = new Note("ban dau");
var notes = java.util.List.of(note);
note.text = "da sua";

System.out.println(notes.get(0).text); // da sua
```

This is an **illustrative snippet** with class `Note`, which must be declared inside an enclosing class or valid Java location; the complete example in the next section provides a standalone compilable program.

`notes.add(...)` is forbidden, yet `notes.get(0)` still points to the original `note` object, whose `text` field can change. The same applies to **map keys/values** or **set elements**. If a set element or map key has `equals`/`hashCode` depending on mutable state, mutating that state can break lookup assumptions or collection consistency.

When logically immutable data is required, use suitable immutable elements (e.g., `String` or an object whose state cannot change), or perform a deliberate deep copy per business requirements. `copyOf` **is not a deep copy**.

## 7. Complete Java 17+ Program and Verified Stdout

Save the code below to **`UnmodifiableContractDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class UnmodifiableContractDemo {
    static final class Note {
        String text;

        Note(String text) {
            this.text = text;
        }
    }

    public static void main(String[] args) {
        var listA = List.of("A", "B");
        var listB = List.of("A", "B");
        var setA = Set.of("red", "blue");
        var setB = Set.of("blue", "red");
        var mapA = Map.of("x", 1, "y", 2);
        var mapB = Map.of("y", 2, "x", 1);

        System.out.println("listEquals=" + listA.equals(listB));
        System.out.println("setEquals=" + setA.equals(setB));
        System.out.println("mapEquals=" + mapA.equals(mapB));

        var source = new ArrayList<>(List.of("A", "B"));
        var snapshot = List.copyOf(source);
        var view = Collections.unmodifiableList(source);
        source.add("C");
        System.out.println("snapshot=" + snapshot);
        System.out.println("view=" + view);

        var note = new Note("v1");
        var notes = List.of(note);
        note.text = "v2";
        System.out.println("elementAfter=" + notes.get(0).text);

        try {
            snapshot.add("D");
        } catch (UnsupportedOperationException expected) {
            System.out.println("addRejected=true");
        }
        try {
            Set.of("same", "same");
        } catch (IllegalArgumentException expected) {
            System.out.println("duplicateRejected=true");
        }
        try {
            List.of("ok", null);
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 UnmodifiableContractDemo.java
java UnmodifiableContractDemo
```

**Exact output**:

```text
listEquals=true
setEquals=true
mapEquals=true
snapshot=[A, B]
view=[A, B, C]
elementAfter=v2
addRejected=true
duplicateRejected=true
nullRejected=true
```

Interpretation:

1. `List.equals` checks content in order. `Set.equals` and `Map.equals` compare elements/mappings independent of iteration order. Thus the first three lines are all `true`.
2. `snapshot` does not change with `source.add("C")`, while `view` still sees `C` because it is backed by `source`.
3. The `Note` element remains modifiable even inside `List.of(note)`, so `elementAfter` prints `v2`.
4. Calling `add` on the `copyOf` list throws `UnsupportedOperationException`; passing two duplicate elements to `Set.of` throws `IllegalArgumentException`; passing `null` to `List.of` throws `NullPointerException`.

The program **intentionally does not print `getClass().getName()` or the result of `listA == listB`**, because those are not values guaranteed consistently across JDK releases by the API documentation.

## 8. Practical Implementation Scenarios

### 8.1. Returning a Read-Only List from an API

```java
public java.util.List<String> getSupportedLanguages() {
    return java.util.List.of("Java", "Kotlin");
}
```

The `List<String>` signature gives callers a stable contract. Callers can iterate, read elements, and compare with `equals`; they must not cast to a concrete implementation type or assume elements can be added.

If the input list is owned elsewhere and continues to be modified:

```java
public java.util.List<String> snapshotOf(java.util.List<String> source) {
    return java.util.List.copyOf(source);
}
```

The snippet above creates an unmodifiable list that is **structurally independent of subsequent edits to `source`**. The requirement of containing no `null` must be met; if elements are mutable objects and deep immutability is needed, a separate mechanism must be added.

### 8.2. When You Need to Modify a Collection Yourself

If you want to start from unmodifiable data yet still `add`/`remove`, create an appropriate modifiable collection:

```java
var editable = new java.util.ArrayList<>(
        java.util.List.of("A", "B")
);
editable.add("C");
```

Here we **deliberately** choose `ArrayList` when mutable behavior is a design requirement. Do not cast the result of `List.of` to `ArrayList`.

### 8.3. When You Need to Track Source Changes

If the intent is a **view** of the original collection and reflecting external changes is acceptable, `Collections.unmodifiableList(source)` is the API with the right contract. However, do not use that view as proof of an immutable snapshot; changes through the original reference remain visible.

### 8.4. When a Stable Lock or Identifier Is Needed

Use a lock object managed by the application (e.g., `private final Object lock = new Object();`) or an explicit business ID. Do not use the identity of a value-based collection as a synchronization mechanism, identifying key, or long-lived state.

## 9. Common Reasoning Errors

**Error 1 — Checking internal class names.**  
Seeing `getClass()` print a name in a JDK package and hard-coding that name into business logic or tests. **Fix:** test against interfaces and specified API behavior.

**Error 2 — Using `==` to compare contents.**  
Two `List.of("A", "B")` calls may share or differ in reference depending on implementation. **Fix:** use `equals` when comparing values; note `List` is ordered while `Set` and `Map` compare membership/mappings.

**Error 3 — Assuming `copyOf` always creates a new object.**  
An already unmodifiable source may be reused. **Fix:** rely on the content/snapshot contract instead of identity.

**Error 4 — Using `synchronized(collectionValueBased)`.**  
Identity is not guaranteed to be suitable as a lock. **Fix:** use a separate stable lock or appropriate concurrency design.

**Error 5 — Assuming `unmodifiable` means deeply immutable.**  
Other code can still mutate the state of objects inside. **Fix:** use immutable elements or intentional deep copies.

**Error 6 — Relying on iteration order of `Set.of`/`Map.of`.**  
Order is unspecified. **Fix:** sort before displaying/comparing by position, or choose a type with an appropriate ordering contract.

**Error 7 — Confusing `List.copyOf` with `Collections.unmodifiableList`.**  
One creates a structural result unaffected by source edits; the other is a view backed by the source. **Fix:** pick the right API for snapshot vs. view.

**Error 8 — Confusing `var` with the actual implementation type.**  
`var list = List.of(...)` has static type `List<E>`, and does not make the compiler infer a private JDK class. **Fix:** distinguish an expression's static type from its runtime class.

## 10. Self-Check Questions

**Question 1.** Must two calls to `List.of("A")` return two distinct objects?  
**Answer:** No. The factory may create a new object or reuse one. Do not use `==` to predict outcomes under the API contract.

**Question 2.** Why can `List.of("A", "B")` be safely used with `get(0)` yet should not be cast to `ArrayList`?  
**Answer:** `get(0)` belongs to the `List` contract, and list order is guaranteed; a concrete implementation class is not promised by the API.

**Question 3.** Does `var items = List.copyOf(source);` guarantee `items != source`?  
**Answer:** No. `copyOf` may reuse an already unmodifiable input. The key guarantee is that the result is unmodifiable and subsequent structural changes to the source do not alter the result.

**Question 4.** Why can `Collections.unmodifiableList(source)` still change its visible contents?  
**Answer:** It is a view backed by the source. When someone else modifies `source`, the view observes those changes.

**Question 5.** Must `Set.of("B", "A")` iterate in the order `B` then `A`?  
**Answer:** No. The iteration order of a set created by `Set.of` is unspecified.

**Question 6.** Is `List.of(note)` completely immutable if `note` is a mutable object?  
**Answer:** No. You cannot replace or remove the element via the `List` API, yet the state of the `note` object can still change if a reference remains and the design allows it.

## 11. Takeaways

1. `List.of`, `Set.of`, and `Map.of` are factories creating **unmodifiable collections**; the corresponding `copyOf` methods arrived in Java 10.
2. **The implementation class and identity of results are not guaranteed.** Factories may reuse instances or select internal classes for optimization.
3. These collections are **value-based**: compare content with `equals`/`hashCode`; do not rely on `==`, identity hash codes, or synchronization on the object itself.
4. `List` guarantees element order; `Set.of`/`Map.of` **do not guarantee iteration order**. Rules for `null` and duplicate elements/keys also differ by type.
5. `copyOf` creates an unmodifiable result whose structure does not change with source edits; `Collections.unmodifiableList` is a view reflecting source edits.
6. **Unmodifiable is not automatically deeply immutable.** Mutable elements/keys/values require separate design.
7. `var` infers the static type from the expression—typically `List<E>`/`Set<E>`/`Map<K,V>`—rather than exposing private JDK classes.

## Current Official Documentation

- Java SE 26 — `List`: *Unmodifiable Lists* section, `of` and `copyOf`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html
- Java SE 26 — `Set`: *Unmodifiable Sets* section, `of` and `copyOf`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html
- Java SE 26 — `Map`: *Unmodifiable Maps* section, `of`, `ofEntries`, and `copyOf`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html
- Java SE 25 — `Collections`: `unmodifiableList` as a view backed by the source list: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html
- Java SE 25 — `Collection`: *Unmodifiable Collections* and deep immutability limits: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html
- OpenJDK JEP 269 — Convenience Factory Methods for Collections: https://openjdk.org/jeps/269
- OpenJDK JEP 286 — Local-Variable Type Inference: https://openjdk.org/jeps/286