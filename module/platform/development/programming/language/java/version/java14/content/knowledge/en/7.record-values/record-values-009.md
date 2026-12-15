# Testing Value-Equal Copies and Nested Component Data in Records (Java 16+)

## 1. What Does "Value-Equal Copy" Mean?

A `record` is a data class whose components (*record components*) are declared right in its header. Since **Java 16**, records have been an official language feature requiring no preview flags. For example:

```java
record Position(int x, int y) {}
```

Calling `new Position(3, 5)` twice creates two distinct objects. However, the compiler-generated `equals()` and `hashCode()` methods compare **component values**, so two instances with the same `x` and `y` are considered **equal by value**.

```java
// Illustrative snippet inside a method body:
Position first = new Position(3, 5);
Position second = new Position(3, 5);

System.out.println(first == second);      // false: distinct references
System.out.println(first.equals(second)); // true: equal component values
```

Distinguish three concepts:

- **Same object (`==`):** two variables refer to the exact same instance. Two `new` calls normally create two distinct instances.
- **Value equality (`equals`):** a default record compares each component according to the component's type and its corresponding `equals` or primitive comparison rule.
- **Structural copying (*deep copy*):** creating new nested child instances where needed. Two records can be `equals` **without deep copying**, because `equals` is not responsible for cloning objects.

**Focus of this lesson:** testing record copies with `equals`, `hashCode` consistency, the state of **nested components** (records inside records, lists of records, nested lists), and protecting values against mutable data.

## 2. The Record Copy Invariant

An important rule in the Java specification:

> For a record `R(c1, c2, ..., cn)`, if you retrieve the values via the accessors of an object `r` and pass them to the canonical constructor to create a new `R`, the copy must equal the original object under `equals`.

```java
// Illustration for a record R with two components.
R copy = new R(original.c1(), original.c2());
boolean sameValue = original.equals(copy); // must be true
```

`R` here is merely **illustrative notation**, not a defined class name. For an actual `record Position(int x, int y)`:

```java
Position original = new Position(3, 5);
Position copy = new Position(original.x(), original.y());

System.out.println(original.equals(copy));           // true
System.out.println(original.hashCode() == copy.hashCode()); // true
System.out.println(original == copy);                  // false
```

This rule remains meaningful when a record has object or collection components. Yet **"copy" here means constructing a new instance from accessor values**, without guaranteeing that every deeply nested object will be cloned.

If you customize an **accessor**, **canonical constructor**, or **`equals`/`hashCode`**, maintaining the copy invariant is your responsibility. The compiler cannot verify that arbitrary customizations preserve it.

### Test Assertions You Should and Should Not Write

| Check | Expected result | Rationale |
| --- | --- | --- |
| `original.equals(copy)` | `true` when components are equivalent | Verifies value equality / copy invariant |
| `original.hashCode() == copy.hashCode()` | `true` whenever `equals` is true | `equals`/`hashCode` contract |
| `original == copy` | `false` when creating two distinct instances | Distinguishes object identity |
| `original.items().equals(copy.items())` | `true` when elements have equivalent values | `List.equals` compares ordered elements |
| `original.items() == copy.items()` | **Do not assert `false` by default** | Copies may safely share unmodifiable lists |
| `a.hashCode() != b.hashCode()` when `!a.equals(b)` | **Must not be required** | Hash collisions can validly occur |

For equal records, hash codes **must match**; the reverse is not required.

## 3. Nested Data: What Does `equals` Actually Compare?

Suppose a model has a record holding a list of records, where each child record holds a list of tags:

```java
record Item(String sku, List<String> tags) {}
record Order(String orderId, List<Item> items) {}
```

In this example, compiler-generated `Order.equals` compares:

1. `orderId` via `String` equality semantics.
2. `items` via `List.equals` semantics: both lists must have the same size, **same order**, and equal elements at each index.
3. Each `Item` in turn compares `sku` and `tags` per its own components' semantics.
4. `tags` has type `List<String>`, so it compares strings in order.

Consequently, an `Order` rebuilt with **fresh `Item` instances holding the same values** still compares `equals` to the original. This is nested delegation through each component type's `equals` method. It is **not** an automatic "deep equals" for all Java types.

Several cases must be distinguished:

- **Record inside record:** the child record uses its own `equals`, and the parent record uses that result.
- **`List` / `Map` / `Set`:** follows the corresponding collection's equality contract. `List` is order-sensitive; `Set` and `Map` do not depend on iteration order for equality.
- **Arrays (`int[]`, `String[]`):** Java arrays **do not override `Object.equals`** to compare contents; default records compare array components by **reference identity**. Two distinct arrays with identical elements still make two records **unequal**.
- **Custom mutable objects:** the record uses that object's `equals`. If the object does not define value-based equality, results may depend on references; if the object mutates, the parent record's equality result can change too.

**Testing consequence:** never assume "nested means recursively value-equal" by intuition. Identify the component type at every level and how `equals` behaves at each level.

## 4. Complete Java 17+ Program: Testing Copies, Nested Data, and Arrays

Create **`RecordCopyValueDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class RecordCopyValueDemo {
    public record Item(String sku, List<String> tags) {
        public Item {
            sku = Objects.requireNonNull(sku, "sku").strip();
            if (sku.isEmpty()) {
                throw new IllegalArgumentException("sku rỗng");
            }
            tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
        }
    }

    public record Order(String orderId, List<Item> items) {
        public Order {
            orderId = Objects.requireNonNull(orderId, "orderId").strip();
            if (orderId.isEmpty()) {
                throw new IllegalArgumentException("orderId rỗng");
            }
            items = List.copyOf(Objects.requireNonNull(items, "items"));
            if (items.isEmpty()) {
                throw new IllegalArgumentException("thiếu item");
            }
        }
    }

    // Copies both the outer list and each inner list.
    public record Groups(List<List<String>> groups) {
        public Groups {
            Objects.requireNonNull(groups, "groups");
            groups = groups.stream()
                    .map(group -> List.copyOf(
                            Objects.requireNonNull(group, "group")))
                    .toList();
        }
    }

    // Copies only the outer list: still exposes mutable inner lists.
    public record ShallowGroups(List<List<String>> groups) {
        public ShallowGroups {
            groups = List.copyOf(groups);
        }
    }

    // Demonstrates that array-backed records do not compare contents automatically.
    public record ArrayBox(int[] data) { }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        List<String> tagsInput =
                new ArrayList<>(List.of("gift", "priority"));
        List<Item> itemsInput = new ArrayList<>();
        itemsInput.add(new Item("  SKU-1  ", tagsInput));
        Order original = new Order(" ORD-9 ", itemsInput);

        // Copy invariant: use accessors directly.
        Order copied = new Order(original.orderId(), original.items());

        // Rebuild nested Items as new instances with the same values.
        Order rebuilt = new Order(original.orderId(),
                original.items().stream()
                        .map(item -> new Item(item.sku(), item.tags()))
                        .toList());

        check(original.equals(copied), "copy invariant");
        check(original.equals(rebuilt), "nested values equality");
        check(original.hashCode() == rebuilt.hashCode(), "hash contract");
        check(original != rebuilt, "different instances");
        check(original.items().get(0) != rebuilt.items().get(0),
                "nested copied instance");

        System.out.println("copyEqual=" + original.equals(copied));
        System.out.println("rebuiltEqual=" + original.equals(rebuilt));
        System.out.println("sameReference=" + (original == rebuilt));
        System.out.println("hashConsistent=" +
                (original.hashCode() == rebuilt.hashCode()));

        // Mutate inputs after creating the record.
        tagsInput.add("changed");
        itemsInput.clear();
        check(original.items().size() == 1, "outer stable");
        check(original.items().get(0).tags()
                .equals(List.of("gift", "priority")), "inner stable");
        System.out.println("stableTags=" +
                original.items().get(0).tags());

        List<String> inner = new ArrayList<>(List.of("A"));
        List<List<String>> outer = new ArrayList<>();
        outer.add(inner);
        Groups nested = new Groups(outer);
        Groups nestedCopy = new Groups(nested.groups());
        ShallowGroups shallow = new ShallowGroups(outer);
        ShallowGroups shallowSnapshot =
                new ShallowGroups(List.of(List.of("A")));

        inner.add("B");
        outer.clear();

        check(nested.equals(nestedCopy), "deep collection copy");
        check(nested.groups().get(0)
                .equals(List.of("A")), "nested immutable");
        check(shallow.groups().get(0)
                .equals(List.of("A", "B")), "shallow mutation");
        check(!shallow.equals(shallowSnapshot),
                "shallow equality drift");

        System.out.println("deepCopyRows=" + nested.groups());
        System.out.println("shallowRows=" + shallow.groups());
        System.out.println("shallowStillEqual=" +
                shallow.equals(shallowSnapshot));

        ArrayBox array1 = new ArrayBox(new int[] {1, 2});
        ArrayBox array2 = new ArrayBox(new int[] {1, 2});

        check(Arrays.equals(array1.data(), array2.data()),
                "array content");
        check(!array1.equals(array2), "array identity");
        check(array1.equals(new ArrayBox(array1.data())),
                "array copy invariant");

        System.out.println("arrayContentEqual=" +
                Arrays.equals(array1.data(), array2.data()));
        System.out.println("arrayRecordEqual=" +
                array1.equals(array2));
        System.out.println("arrayCopyInvariant=" +
                array1.equals(new ArrayBox(array1.data())));
    }
}
```

**Run with JDK 17 or newer:**

```bash
javac --release 17 -encoding UTF-8 RecordCopyValueDemo.java
java RecordCopyValueDemo
```

`--release 17` compiles against Java 17. The features used (`record`, `List.copyOf`, `Stream.toList`) were standardized in or before this release. No preview flags are needed.

**Exact program output:**

```text
copyEqual=true
rebuiltEqual=true
sameReference=false
hashConsistent=true
stableTags=[gift, priority]
deepCopyRows=[[A]]
shallowRows=[[A, B]]
shallowStillEqual=false
arrayContentEqual=true
arrayRecordEqual=false
arrayCopyInvariant=true
```

The `check` helper throws `AssertionError` if any condition fails, so the program **performs real verification** even when running `java` without `-ea`. Print statements show the values; the assertions determine pass/fail.

## 5. Analyzing Each Test Group

### 5.1. Direct Copies and Multi-Level Rebuilt Copies

`copied = new Order(original.orderId(), original.items())` constructs a copy directly from the record's accessors. `original.equals(copied)` must return `true`.

`rebuilt` also recreates each `Item`:

```java
Order rebuilt = new Order(original.orderId(),
        original.items().stream()
                .map(item -> new Item(item.sku(), item.tags()))
                .toList());
```

The two `Order` instances have **distinct references**, and their corresponding `Item` instances are constructed separately. Yet they share the same `orderId` and lists of equivalent `Item` values, so **`equals` returns `true`**.

`hashConsistent=true` tests only the required contract: **if `a.equals(b)`, then `a.hashCode() == b.hashCode()`**. It does not assert that unequal values have different hashes: hash collisions can occur.

**Do not confuse:** `List.copyOf` inside `Order`'s constructor may reuse an already unmodifiable list; there is no guarantee that `original.items() != copied.items()`. The test asserts only **value** correctness. If distinct internal instances are genuinely required, establish a separate copy contract and assert at the exact level needed.

### 5.2. Why Do Nested Copies Retain Values After Input Mutation?

`Item` executes `tags = List.copyOf(tags)`; `Order` executes `items = List.copyOf(items)`. Afterwards:

```java
tagsInput.add("changed");
itemsInput.clear();
```

These operations mutate only the two mutable lists **held by the caller**, not the state stored in `Item` and `Order`. This tests **aliasing protection**: passing an input object must not allow mutating the record after the constructor finishes.

In this example, `String` is immutable and `Item` holds no hidden mutable state, so every level is protected. If you replaced `List<String>` with `List<MutableCustomer>`, `List.copyOf` **would only snapshot the list**, without making each `MutableCustomer` immutable.

### 5.3. Why Is `Groups` Stable While `ShallowGroups` Changes?

`Groups` copies **each inner list** with `List.copyOf` and collects into an unmodifiable outer list via `Stream.toList`:

```java
groups = groups.stream()
        .map(group -> List.copyOf(
                Objects.requireNonNull(group, "group")))
        .toList();
```

`ShallowGroups` runs only `List.copyOf(groups)`. That stops adding/removing elements on the record's outer list, **but does not stop `inner.add("B")`**, because the `inner` element is still the original mutable `ArrayList`.

Result:

- `nested.groups()` on `Groups` stays `[[A]]`, even after `inner` becomes `[A, B]` and the source outer list is cleared.
- `shallow.groups()` changes from `[[A]]` to `[[A, B]]` after external code mutates `inner`.
- `shallow.equals(shallowSnapshot)` **is initially true**, then becomes `false` after mutating `inner`.

This is why you must test both **outer lists** and **objects/lists at deeper levels**. For trees or complex object graphs, define a copying policy per component type and domain contract; no single `List.copyOf` call deep-copies an arbitrary object graph.

### 5.4. Array-Backed Records: "Same Content" Copies Are Not Automatically `equals`

`ArrayBox` has an `int[]` component. Two `new int[]{1,2}` arrays are two distinct objects:

```java
ArrayBox a = new ArrayBox(new int[] {1, 2});
ArrayBox b = new ArrayBox(new int[] {1, 2});

System.out.println(Arrays.equals(a.data(), b.data())); // true
System.out.println(a.equals(b));                        // false
```

`Arrays.equals` compares `int` elements, while an array's default `equals` compares references. Default records use the reference component's `equals` semantics, so `a.equals(b)` is `false` even though **both arrays contain identical elements**.

Meanwhile, `new ArrayBox(a.data())` makes both records point to **the exact same array**, so `a.equals(new ArrayBox(a.data()))` is `true`. That satisfies the copy invariant yet **does not protect the array from external mutation**.

If a record must hold array data as a value:

1. Consider an immutable collection or value object with matching equality before choosing an array component.
2. If keeping the array, copy on construction and accessor read, and consider implementing `equals`/`hashCode` **consistently** using `Arrays.equals`/`Arrays.hashCode`.
3. Carefully test the copy invariant alongside custom accessors; avoid records whose accessor-reconstructed copies are unequal to the original.

Note: `Arrays.deepEquals` is intended for nested object arrays in appropriate contexts; it does not replace designing equality semantics for arbitrary component types.

## 6. Record Immutability Scope and Its Impact on Tests

Java generates `private final` component fields. **`final` fixes the stored reference, not making referenced objects deeply immutable.** For example:

```java
record UnsafeContainer(List<List<String>> values) {}
```

That record declaration alone prevents modifying neither the outer list nor the inner lists. For nested data, tests must verify specific conditions:

- **Immutable after construction:** mutate the source list or a child object held by the caller; record contents remain unchanged when immutability is part of the contract.
- **Immutable via accessors:** attempt to modify returned collections. If an accessor returns an unmodifiable list, structural mutations must be rejected; if it returns a mutable copy, modifying that copy must not affect the record.
- **Copy equality holds:** `original.equals(copy)` remains `true` despite external mutations to inputs, when components are properly isolated.
- **Stable hashing when used as keys:** if a record serves as a `HashMap`/`HashSet` key, component mutation can shift hash placement and break lookups. Test lookups using equivalent copies.
- **Do not require unconditional deep copying:** if all nested components are already immutable, sharing references between original and copy **poses no mutation risk**. Re-allocating the entire object graph is a separate application decision.

Example with `HashSet` (placed in a method using `original` and `rebuilt` of type `Order` from the main example):

```java
java.util.Set<Order> keys = new java.util.HashSet<>();
keys.add(original);
System.out.println(keys.contains(rebuilt)); // true, because equals/hashCode match
```

Avoid testing that "hash codes of unequal objects must differ." The actual requirement is **equal objects must have equal hashes**; distinct hashes are not required for `!equals`.

## 7. Converting Checks into JUnit Jupiter Unit Tests

In a project with a **JUnit Jupiter** dependency, you can write the automated tests below. The snippet assumes `RecordCopyValueDemo` is in the same package or imported appropriately. This is a **JUnit test class**, not standalone code compiled solely with plain JDK `javac`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class RecordCopyValueTest {
    @Test
    void copyFromComponentsKeepsValue() {
        var first = new RecordCopyValueDemo.Order(
                "O-1",
                List.of(new RecordCopyValueDemo.Item(
                        "SKU-1", List.of("gift"))));

        var copy = new RecordCopyValueDemo.Order(
                first.orderId(), first.items());

        assertNotSame(first, copy);
        assertEquals(first, copy);
        assertEquals(copy, first);
        assertEquals(first.hashCode(), copy.hashCode());
    }

    @Test
    void nestedRecordsCompareByValue() {
        var first = new RecordCopyValueDemo.Order(
                "O-1",
                List.of(new RecordCopyValueDemo.Item(
                        "SKU-1", List.of("gift"))));

        var rebuilt = new RecordCopyValueDemo.Order(
                first.orderId(),
                first.items().stream()
                        .map(item -> new RecordCopyValueDemo.Item(
                                item.sku(), item.tags()))
                        .toList());

        assertNotSame(first.items().get(0), rebuilt.items().get(0));
        assertEquals(first, rebuilt);
    }

    @Test
    void nestedCollectionCannotChangeThroughSource() {
        var nestedSource = new ArrayList<>(List.of("A"));
        var original = new RecordCopyValueDemo.Groups(
                List.of(nestedSource));
        var copy = new RecordCopyValueDemo.Groups(
                original.groups());

        nestedSource.add("B");

        assertEquals(List.of(List.of("A")), original.groups());
        assertEquals(original, copy);
        assertThrows(UnsupportedOperationException.class,
                () -> original.groups().get(0).add("C"));
    }

    @Test
    void arraysNeedExplicitContentComparison() {
        var first = new RecordCopyValueDemo.ArrayBox(
                new int[] {1, 2});
        var second = new RecordCopyValueDemo.ArrayBox(
                new int[] {1, 2});

        assertTrue(Arrays.equals(first.data(), second.data()));
        assertNotEquals(first, second);
        assertEquals(first,
                new RecordCopyValueDemo.ArrayBox(first.data()));
    }
}
```

These tests verify the key contracts: **copying via accessors**, **nested value equivalence**, **mutation protection**, and **array exceptions**. They run only in a project configured with JUnit Jupiter and its test runner; JUnit is not bundled in the standard JDK.

In larger projects, add tests covering `null`, empty lists, `null` elements, reversed list order, multi-level nested data, and mutable component objects. Derive these tests from **domain invariants**, not solely from the record header signature.

## 8. When Customizing Accessors/`equals`: Do Not Break the Copy Invariant

Most data records should keep default `equals` and `hashCode`. If you write a custom accessor that transforms values or hides component details, a copy constructed from accessors may **no longer equal** the original:

```java
// Example to avoid: accessor does not return actual component value.
record Clipped(int score) {
    @Override
    public int score() {
        return Math.min(score, 100);
    }
}

// Inside a method body:
Clipped original = new Clipped(150);
Clipped copied = new Clipped(original.score()); // score becomes 100
System.out.println(original.equals(copied));   // false
```

Because default `equals` inspects the **actual component field** rather than invoking a transforming accessor, `original` stores `150` while `copied` stores `100`. This **violates the spirit of the record copy invariant** and surprises callers.

**Better design:** if the domain invariant requires `score <= 100`, normalize or reject inputs **inside the canonical constructor** so the stored field is valid from creation:

```java
record Clamped(int score) {
    public Clamped {
        score = Math.min(score, 100);
    }
}
```

With `Clamped`, the compiler-generated accessor returns the normalized component directly, so copies made from accessors equal the original. Enforcing normalization at construction also keeps `hashCode` and equality stable because stored data stays consistent.

If you must define custom `equals`/`hashCode` for a special component, test **reflexivity, symmetry, transitivity, consistency, `null` handling, hash contract**, and especially the record's **copy invariant**.

## 9. Practical Testing Checklist

| Test case | How to test | Pass criteria |
| --- | --- | --- |
| Copy via accessors | `new R(original.c1(), ... original.cn())` | `equals` true, matching hash codes |
| Distinct instances | Invoke `new` twice | `==` false when separate instances are expected |
| Nested record copy | Reconstruct every nested record component | Both parent and child compare `equals` by value |
| Equal-content collections | Build `List`s with equivalent elements in same order | `equals` true |
| Differently ordered collections | Reorder elements of a multi-element list | `List.equals` false when order matters |
| Mutate source inputs | Mutate caller collections after construction | Record keeps invariants if copied properly |
| Mutate via accessor | Add/remove elements on returned list | Rejected or leaves record unaffected |
| Nested lists | Mutate inner list after outer-only `List.copyOf` | Test catches mutable alias; use multi-level defensive copy |
| Equal-content arrays | Two distinct array instances with identical elements | `Arrays.equals` true; default record `equals` may be false |
| Custom constructor/accessor | Rebuild copy from accessors when normalizing | Copy invariant remains true |
| Use as hash key | Insert `original` into `HashSet`, look up with equivalent copy | `contains(copy)` true when state is stable |
| Invalid input | Pass `null` or rule-violating values | Validation rejects input; no invalid record created |

**Common pitfalls:**

1. Checking only `==` and concluding two record copies have "different data."
2. Checking only `toString()` (or string formatting) instead of `equals` and key components.
3. Calling `assertNotEquals(hashA, hashB)` for unequal records; that is not part of the `hashCode` contract.
4. Calling `List.copyOf` on an outer list and assuming it deep-copies all inner elements.
5. Comparing two equal-content arrays inside records and expecting `equals` to use `Arrays.equals` automatically.
6. Using records with mutable components that can change after insertion as map keys or set elements.
7. Altering an accessor to return data different from the actual component, breaking copy-via-accessor invariants.
8. Writing unit tests that depend on unspecified ordering (such as `HashMap` iteration order) or object identity of `List.copyOf` results.

## 10. Summary of Design Rules

A record serves as a **reliable value carrier** when:

- Its components fully capture the state to be compared, with no hidden mutating state.
- Nested components have domain-appropriate equality (child records, `List`, `Map`, or suitable value types).
- Mutable data is isolated at the right boundary using immutable component types or proper defensive copies.
- Canonical constructors and accessors preserve the **copy invariant**; `equals`/`hashCode` uphold their contracts.
- Test suites cover direct copies via accessors, multi-level rebuilt copies, distinct object identity, matching hashes on equal values, and post-construction input mutations.

**Self-check questions:**

1. **Are two `Order` instances with distinct `Item` instances yet identical `sku`/`tags` equal?** Yes, when `Order` and `Item` use default component equality and the `List`s preserve order and values.
2. **Why is `List.copyOf` on the outer list alone insufficient?** Because inner elements can be `ArrayList`s or mutable objects; mutating them alters data observed through the record.
3. **Why are two `ArrayBox` instances holding two separate `int[] {1,2}` arrays unequal by default?** Because array equality is reference-based. Content comparison requires a different component type or custom equality.
4. **When using a record as a key, what is the most important test?** Equal-value copies produce consistent `equals` and `hashCode`, and hash-contributing state cannot be mutated externally after insertion.

### Official Documentation

- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): records standardized in Java 16, designed as transparent data carriers.
- [Java Language Specification — Record Classes, §8.10](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10): component `equals`/`hashCode` semantics, copy invariant, and accessors.
- [Java SE 25 API — `java.lang.Record`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html): public API contract and copy invariant.
- [Dev.java — Using Records to Model Immutable Data](https://dev.java/learn/records/): component declarations, canonical/compact constructors, defensive copying, and accessors.
- [Java SE 25 API — `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable collections and null handling.