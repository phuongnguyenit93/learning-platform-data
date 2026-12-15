# The equals and hashCode Contract and Its Impact on Java Collections

> **Scope:** Java 8 — Collection. This lesson explains the two `Object` methods, how the Java Collections Framework identifies equivalent elements/keys, consequences of violating the contract, and design practices that remain valid in current JDKs.

## 1. Why Do These Two Methods Matter?

In Java, objects can be compared by **reference identity** or by **logical equality**. The two concepts are not identical:

- The `==` operator on **two reference-type variables** checks whether they point to **the same object**. On primitive types, `==` compares primitive values.
- The `equals(Object)` method checks **class-defined equality**. `Object.equals` defaults to reference identity, yet many classes such as `String`, wrappers, and value objects override it to compare contents.
- The `hashCode()` method returns an `int` supporting hash-based data organization. It is **not a unique ID** and cannot replace `equals`.

Example:

~~~java
String first = new String("JAVA");
String second = new String("JAVA");

System.out.println(first == second);       // false
System.out.println(first.equals(second));  // true
System.out.println(first.hashCode() == second.hashCode()); // true
~~~

This is an **illustrative snippet** inside a Java method, not a standalone program. The two `new String(...)` calls create two distinct objects carrying the same contents; `String.equals` compares contents, so they have the same hash code per contract.

Direct impact: `HashSet` treats these two strings as a single logical value; `HashMap` treats them as **the same logical key**. If you use a custom class without properly implementing `equals` and `hashCode`, elements that appear duplicate may still be stored as multiple entries.

### 1.1. "Equality" Must Be Defined According to Business Semantics

For example, two products sharing SKU code and market:

~~~text
ProductKey("P-01", "VN")
ProductKey("P-01", "VN")
~~~

If business logic treats these two pairs of data as the same key, `equals` must return `true`, regardless of whether they were created by two separate `new` calls.

However, if an object is an **entity with a lifecycle** whose ID is not assigned upon creation, ID-based equality may require a dedicated strategy. There is no single formula valid for every domain object: first select the **logical identifying attributes**, and only then implement the methods.

## 2. The Object.equals(Object) Contract

Classes implementing `equals` must obey the fundamental properties in the Javadoc:

| Property | Rule | Example |
| --- | --- | --- |
| **Reflexive** | For non-null `x`, `x.equals(x)` is `true` | A product code always equals itself |
| **Symmetric** | `x.equals(y)` and `y.equals(x)` must return the same result | One direction cannot be true while the reverse is false |
| **Transitive** | If `x.equals(y)` and `y.equals(z)`, then `x.equals(z)` | Cannot have an equality chain where start and end differ |
| **Consistent** | Repeated calls return the same result when relevant data does not change | Do not rely on random clocks |
| **Non-null** | For non-null `x`, `x.equals(null)` is `false` | Do not throw an error just from comparing against null |

These rules must hold for **every valid pair/triple of objects**, not only data used in a single unit test.

### 2.1. Symmetry Is an Easy Mistake with Inheritance

Suppose class `Animal` considers any objects with the same name equal, while subclass `Pet` adds an owner condition. If `Animal.equals` accepts `instanceof Animal` while `Pet.equals` requires the same exact class, you can end up with `a.equals(p) == true` and `p.equals(a) == false`.

Handling this requires systematic design:

1. Prefer **immutable value objects** and consider marking them `final` if each value type should have its own equality definition not altered by subclasses.
2. When inheritance is needed, define clearly whether subtypes can equal each other, choose `getClass()` or another suitable design, and **test symmetry/transitivity**.
3. Avoid blindly adding new fields to a subclass's `equals` when the superclass allows equality via `instanceof` without checking the overall contract.

`getClass() == other.getClass()` and `instanceof` are not "one always right, one always wrong" for every system; the choice depends on whether subtypes share the same identity model. The runnable example in Section 6 uses `final` classes to avoid inheritance issues altogether.

### 2.2. The Right Method Is Override, Not Overload

Signature to override:

~~~java
@Override
public boolean equals(Object other)
~~~

This is an **illustrative method signature**, not a standalone compiling program.

Common mistake:

~~~java
// Creates only an overload; does NOT override Object.equals(Object).
public boolean equals(ProductKey other) {
    // ...
    return false;
}
~~~

Declaring `equals(ProductKey)` does not replace `Object.equals(Object)`. Collections typically work with `Object` references or APIs taking `Object` parameters, so this overload fails to satisfy the contract.

**Good habit:** always write `@Override` when defining `equals` and `hashCode`. The compiler will catch signatures that do not actually override an existing method.

## 3. The Object.hashCode() Contract

Fundamental rules:

1. **Consistent within the same execution:** as long as information used by `equals` is unchanged, repeated calls to `hashCode()` on the same object must return the same `int`.
2. **Two objects equal under `equals` must have the same hash code:** if `a.equals(b) == true`, then `a.hashCode() == b.hashCode()` is mandatory.
3. **Two objects unequal under `equals` do not have to have different hash codes.** Hash **collisions** are permitted; final distinction still rests on equality.

Implication to remember:

~~~text
a.equals(b) == true
    ==> a.hashCode() == b.hashCode()
~~~

**The converse is false:**

~~~text
a.hashCode() == b.hashCode()
    DOES NOT imply a.equals(b) == true
~~~

Hash codes do not need to be unique, do not need to be positive, and must not be treated as a durable key across processes/JVMs. The Java API does not promise an object's hash code will be identical across different runs of an application.

### 3.1. Why Are Both Methods Needed?

A hash-based collection such as `HashSet` or `HashMap` uses the hash to locate a **lookup region / candidate group**, and then uses `equals` when disambiguating keys with related hashes. This is a conceptual model, not a guarantee of bucket count or internal algorithm across all JDKs.

| Situation | Contract Outcome |
| --- | --- |
| `equals == true` and same `hashCode` | Valid: two equivalent keys/values |
| `equals == false` yet same `hashCode` | Valid: collision; two distinct keys can coexist |
| `equals == true` yet different `hashCode` | **Violation**; hash-based lookup and deduplication can fail |
| `hashCode` changes after inserting object into HashSet/HashMap | Can cause `contains/get/remove` to fail to find the object |

Optimizing lookup speed never justifies breaking equality rules. A "well-distributed" hash code reduces collisions, yet **cannot substitute for implementing `equals` correctly**.

### 3.2. Objects.hash Is Optional

Available since Java 7:

~~~java
@Override
public int hashCode() {
    return Objects.hash(sku, region);
}
~~~

This is an illustrative snippet for a class with fields `sku` and `region`, requiring `import java.util.Objects;`. `Objects.hash` is convenient and aligns with comparing the corresponding fields.

You can write `hashCode` manually with standard formulas or use code generation, provided it obeys the contract. Avoid hashing from one set of fields while `equals` compares a different set in a way that allows equal objects to yield different hashes.

### 3.3. Hash Collisions Do Not Create Equality

Example of two objects intentionally given the same hash code:

~~~java
@Override
public int hashCode() {
    return 7;
}
~~~

This is an **illustrative method**. Returning constant `7` formally **does not violate** the contract if `equals` is correct, yet usually causes poor performance on large datasets because many objects share the same hash. Thus it should not be used in production; it is only useful when learning and testing collision handling.

## 4. Implementing equals/hashCode for a Java 8 Value Object

For a value identified by the pair `sku` and `region`, design a class:

- `final`: prevents subclasses from altering comparison behavior.
- `private final` fields: discourages state changes after insertion into a Set/Map.
- Constructor validates inputs appropriately; here requiring two non-null strings.
- `equals(Object)` compares the exact two business fields.
- `hashCode()` computes from those exact same two fields.
- `toString()` is for display only, **not** how equality is defined.

~~~java
import java.util.Objects;

public final class ProductKey {
    private final String sku;
    private final String region;

    public ProductKey(String sku, String region) {
        this.sku = Objects.requireNonNull(sku, "sku");
        this.region = Objects.requireNonNull(region, "region");
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof ProductKey)) {
            return false;
        }
        ProductKey that = (ProductKey) other;
        return sku.equals(that.sku) && region.equals(that.region);
    }

    @Override
    public int hashCode() {
        return Objects.hash(sku, region);
    }

    @Override
    public String toString() {
        return sku + "@" + region;
    }
}
~~~

This is a **standalone compilable class** when saved as `ProductKey.java`; the example with `main` in Section 10 uses an equivalent nested `ProductKey` class so it can run directly from a single file.

### 4.1. Why Often Choose final Fields?

When a `ProductKey` is used as a `HashMap` key, the fields `equals`/`hashCode` depend on **must not change while it serves as a key**. `final` fields of type `String` both help enforce this and make the object safer to share across components.

However, **`final` does not make every object deeply immutable**. If a `final List<String> codes` field references a mutable List, the List's contents can change and alter equality/hash results. Consider defensive copies and immutable collections per application contract.

### 4.2. Nulls and Field Comparison

If properties can be null, use `Objects.equals(a, b)` for safe comparison:

~~~java
return Objects.equals(this.code, other.code)
        && Objects.equals(this.description, other.description);
~~~

This is an illustrative expression inside `equals`. `Objects.equals(null, null)` returns `true`; `Objects.equals(null, "X")` returns `false`. In the main code above, the constructor rejects null, so `sku.equals` can be called directly.

**Do not call `x.equals(...)` when `x` may be null:** that throws `NullPointerException` before producing a comparison result.

### 4.3. Should Every Field Be Included in equals?

Not necessarily. A `ProductKey` identified by `sku + region` does not need display attributes like a description label or fluctuating price in equality. Only select fields according to the value type's **equality semantics**.

If you need to compare all properties as a snapshot, you can include all necessary fields; in that case ensure they remain stable. What matters is that the rule is clear, consistent, and tested.

## 5. Impact on HashSet and HashMap

### 5.1. HashSet Deduplicates by Equality

For `Set<E>`, an element `e` is newly added when no currently stored element equals `e` under the `equals` contract. `HashSet` uses hashes to organize lookup, yet must obey the equality relation.

~~~java
Set<ProductKey> products = new HashSet<>();
boolean first = products.add(new ProductKey("P-01", "VN"));
boolean second = products.add(new ProductKey("P-01", "VN"));

// first == true, second == false, products.size() == 1
~~~

This is an **illustrative snippet** requiring the `ProductKey` class from Section 4 plus `Set`/`HashSet` imports. Calling `new` twice does not automatically make them two distinct elements if `equals` considers them equal.

If a class does not override `equals`, default `Object` only checks reference identity; two `new ProductKey(...)` calls would then be treated as two distinct elements. Thus, duplicate-element bugs are usually **equality model bugs**, not `HashSet` bugs.

### 5.2. HashMap Replaces the Value When the Key Already Exists

~~~java
Map<ProductKey, String> inventory = new HashMap<>();
inventory.put(new ProductKey("P-01", "VN"), "old");
String previous =
        inventory.put(new ProductKey("P-01", "VN"), "new");

// previous == "old"
// inventory.size() == 1
// inventory.get(new ProductKey("P-01", "VN")) == "new"
~~~

This is an **illustrative snippet**. When a new key is considered equal to an existing key, `put` replaces the value associated with that logical key; it does not create a second entry. `HashMap` still distinguishes unequal keys even when hash collisions occur.

**Important limitation:** Do not rely on the iteration order of `HashMap`, `HashSet`, or a specific bucket count. The primary contract here is **equality relation and key → value mapping**.

### 5.3. Overriding equals While Forgetting hashCode

Suppose two `ProductKey`s are defined as equal via `equals` yet retain the original `Object.hashCode`. Because two objects' default hashes **are not forced to match when you customize `equals`**, hash-based collections can fail to recognize equal keys; `contains`/`get`/`remove` may misbehave.

Practical rule: **if you override `equals`, you must override `hashCode` compatibly**. The reverse is not required by the language, though you should understand why you would alter hashing without altering equality; for most value objects, both methods go together.

### 5.4. Hash Collisions Are Still Handled Properly

Two unequal objects sharing the same `hashCode` can coexist in a `HashSet`. The lookup mechanism checks equality across the relevant candidates. Hence the condition:

~~~text
sameHashCode(a, b) == true
~~~

is **not equivalent** to:

~~~text
a.equals(b) == true
~~~

Do not use `hashCode` as a substitute for a business key, globally unique identifier, or security fingerprint; `int` has a finite range, so collisions are possible.

## 6. List, Set, and Map Have Different Equality Contracts

The `Collection` interface itself does not mandate that all implementations compare structure the same way. Specialized interfaces such as `List`, `Set`, and `Map` each have their own contract:

| Type | Equal When | Consequence |
| --- | --- | --- |
| `List` | Same size; elements at each corresponding position are equal under `equals` | **Order matters**, duplicate elements are allowed |
| `Set` | Same size and contain equivalent elements | **Order does not determine equality** |
| `Map` | Same set of equivalent key → value mappings | **Entry order does not determine equality** |
| `HashSet` / `HashMap` | Follow Set/Map contracts and use hashing internally | Require keys/elements with `hashCode` compatible with `equals` |
| `TreeSet` / `TreeMap` | Use natural ordering or a Comparator to organize and identify elements/keys | Require `compare(...) == 0` **consistent with `equals`** to satisfy the Set/Map contract |

### 6.1. Lists Preserve Duplicates

~~~java
List<String> list = Arrays.asList("A", "B", "A");

System.out.println(list.size());        // 3
System.out.println(list.contains("A")); // true
~~~

This is an **illustrative snippet**. A `List` can hold multiple equal elements; `contains` checks membership by equality rather than enforcing uniqueness.

Two Lists:

~~~java
Arrays.asList("A", "B").equals(Arrays.asList("B", "A"))
~~~

returns `false` because element positions differ. Although both contain `A` and `B`, `List` includes ordering as part of its equality contract.

### 6.2. Sets Do Not Depend on Element Order

~~~java
Set<String> left = new HashSet<>(Arrays.asList("A", "B"));
Set<String> right = new HashSet<>(Arrays.asList("B", "A"));

System.out.println(left.equals(right)); // true
~~~

This is an **illustrative snippet**. Do not infer from the lines above that `HashSet` will print `[A, B]` in a fixed order; what is guaranteed is equality by element membership.

### 6.3. A Collection's Own Hash Has Specific Meaning

The `Set.hashCode()` contract is defined as the sum of its elements' hash codes, with `null`'s hash defined as `0`. `List.hashCode()` uses an order-sensitive combination per the specification. `Map.hashCode()` is the sum of its entries' hash codes.

This ensures two Sets/Maps/Lists that are **equal under their interface contract** also have compatible hash codes. However, it does **not** mean a Set/Map can casually be used as an element/key in a hash collection and then continue to be mutated: if contents changing its hash are modified, the mutable-key problem still arises.

## 7. TreeSet/TreeMap: Comparator Differs from hashCode

`TreeSet` and `TreeMap` organize elements using **natural ordering** (`Comparable.compareTo`) or `Comparator.compare`. They **do not rely on `hashCode` to identify equivalent elements**. For `TreeSet`, two elements are considered duplicates from the structure's perspective when ordering comparison returns `0`.

Because the `Set` contract speaks in terms of `equals`, for `TreeSet` to behave consistently with `Set`, ensure:

~~~text
compare(a, b) == 0
    is equivalent to a.equals(b) == true
~~~

If ordering comparison and `equals` are inconsistent, `TreeSet`/`TreeMap` still has well-defined behavior under the comparator, yet can **violate the general `Set`/`Map` contract**. That is not a `hashCode` issue; it is a different equivalence relation.

### 7.1. Classic Example: BigDecimal("2.0") and BigDecimal("2.00")

~~~java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));      // false
System.out.println(a.compareTo(b));   // 0
~~~

This is an **illustrative snippet**. `BigDecimal.equals` checks both numeric value **and scale**; `compareTo` compares numeric value, so these two representations are numerically equal yet unequal under `equals`.

~~~java
Set<BigDecimal> hashed = new HashSet<>();
hashed.add(new BigDecimal("2.0"));
hashed.add(new BigDecimal("2.00"));

Set<BigDecimal> sorted = new TreeSet<>();
sorted.add(new BigDecimal("2.0"));
sorted.add(new BigDecimal("2.00"));

// hashed.size() == 2
// sorted.size() == 1
~~~

With `HashSet`, `equals` is `false`, so two separate elements are kept. With `TreeSet`, `compareTo` returns `0`, so the second insertion does not create a new element. This illustrates the well-known inconsistency between `BigDecimal`'s natural ordering and `equals`.

**Do not write**: "TreeSet deduplicates using hashCode". `hashCode` is not `TreeSet`'s equivalence criterion.

### 7.2. A Comparator by Length Can Drop Distinct Values

~~~java
Set<String> byLength = new TreeSet<>(
        Comparator.comparingInt(String::length));
byLength.add("ab");
byLength.add("cd");

// size == 1, because compare("ab","cd") == 0.
~~~

This is an **illustrative snippet**. Under `String.equals`, `"ab"` differs from `"cd"`; the comparator only compares length and treats them as equal. If the goal is sorting by length **while keeping distinct strings**, add an appropriate tie-breaker:

~~~java
Comparator<String> lengthThenText =
        Comparator.comparingInt(String::length)
                .thenComparing(Comparator.naturalOrder());

Set<String> fixed = new TreeSet<>(lengthThenText);
fixed.add("ab");
fixed.add("cd"); // size == 2.
~~~

This snippet is a **Java 8 illustration**. The `compare(a,b)==0` relation of the new comparator matches two strings being equal under `String.equals` (for non-null String inputs).

## 8. Do Not Mutate State Participating in equals/hashCode While Stored in a Set/Map

### 8.1. The Mutable Key Problem

Example of an object with a mutable `code` field:

~~~java
final class MutableKey {
    String code;

    MutableKey(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey
                && Objects.equals(code, ((MutableKey) other).code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}
~~~

This is an **illustrative class**, requiring `import java.util.Objects` and placement in a suitable file. Both methods look compatible as long as the object is not mutated. Now look:

~~~java
MutableKey key = new MutableKey("A");
Set<MutableKey> keys = new HashSet<>();
keys.add(key);

key.code = "B"; // MUTATES field participating in hash/equality.

boolean found = keys.contains(key);
~~~

The code above **no longer guarantees `found == true`**. When an object resides in a `HashSet` and its hash code changes, the internal structure does not automatically move the element to a new position. `contains` or `remove` can fail, and the old object can even remain present when iterating the set.

Similarly, mutating the state of a **`HashMap` key** can make `map.get(key)` return `null` even though the entry still exists. Do not rely on a small experiment appearing to work: per the Set/Map Javadoc, the consequences of mutating fields used for element/key comparison while inside the structure are unspecified.

### 8.2. Solutions

- Prefer **immutable value object** keys whose `equals`/`hashCode` fields never change.
- If a logical identifier must be updated, **remove using the old key first**, create a new key, and add/put again; do so only when transactional and concurrency conditions are controlled.
- Do not include mutable lists/maps/sets as part of a key unless there is a valid data-freezing design.
- For ORM/entities, consider database-assigned IDs assigned after persisting; avoid hashing on an ID that transitions from `null` to a value while the entity is already used as a key.
- Do not use `System.identityHashCode` as a "fix" when domain logic expects content equality; it has a different meaning.

### 8.3. HashMap with Immutable Keys and Mutable Values

Changing the **value** of a `HashMap` entry is normal business usage, because a map organizes lookups by **key**, not `value.hashCode()`. For example, `map.put(existingKey, newValue)` is a valid operation. Distinguish that from mutating fields that alter **`key.hashCode()`**.

## 9. How Do Stream.distinct, Collectors.toSet, and groupingBy Relate?

### 9.1. distinct() Defines Uniqueness via equals

`Stream.distinct()` removes duplicate elements according to `Object.equals(Object)`. For **ordered** streams, when multiple equal elements exist, the result stably retains **the first occurrence in encounter order**. For unordered streams, there is no guarantee which representative is kept when distinct objects compare equal.

~~~java
List<String> values = Arrays.asList("x", "y", "x", "z");
List<String> unique = values.stream()
        .distinct()
        .collect(Collectors.toList());

// unique = [x, y, z]
~~~

This is an illustrative snippet. Deduplication uses **`equals` semantics**; `hashCode` must never be treated as a substitute for `equals` in disambiguation.

### 9.2. Collectors.toSet()

~~~java
Set<ProductKey> uniqueProducts = products.stream()
        .collect(Collectors.toSet());
~~~

This is an illustrative snippet assuming `products` is a collection of `ProductKey`. The collector returns a Set with deduplication by equality. **Do not** rely on concrete Set type, mutability, serializability, or iteration order of the result; `Collectors.toSet()` is an **unordered collector**.

Difference from `distinct().collect(toList())`: the latter returns a **List** preserving encounter order of first occurrences when the source is ordered, whereas `toSet` promises no iteration order.

### 9.3. groupingBy Uses Map Keys

~~~java
Map<String, List<ProductKey>> byRegion = products.stream()
        .collect(Collectors.groupingBy(ProductKey::getRegion));
~~~

This is an **illustrative snippet** requiring `ProductKey` to have a `getRegion()` getter (the class in Section 4 did not declare getters) and importing `Collectors`/`Map`/`List`. `groupingBy` uses the classifier result as the Map key; the key type's equality/hashCode determines which elements are grouped together in the resulting Map.

A classifier creating a **new key object for each element** still groups properly if the key objects have correct `equals/hashCode`. Otherwise, the same logical value can get split across separate keys. With `groupingByConcurrent`, the same key-equivalence principle applies in a `ConcurrentMap`, along with additional concurrency/ordering rules.

## 10. Complete Java 8 Program and Verifiable Stdout

Save the entire program below as **EqualityCollectionsDemo.java**. The code uses Java 8 APIs, avoids printing HashSet/HashMap iteration order, and does not rely on any specific JVM hash code values.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

public final class EqualityCollectionsDemo {

    static final class ProductKey {
        private final String sku;
        private final String region;

        ProductKey(String sku, String region) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.region = Objects.requireNonNull(region, "region");
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) {
                return true;
            }
            if (!(other instanceof ProductKey)) {
                return false;
            }
            ProductKey that = (ProductKey) other;
            return sku.equals(that.sku)
                    && region.equals(that.region);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, region);
        }

        @Override
        public String toString() {
            return sku + "@" + region;
        }
    }

    static final class CollidingKey {
        private final int id;

        CollidingKey(int id) {
            this.id = id;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) {
                return true;
            }
            return other instanceof CollidingKey
                    && this.id == ((CollidingKey) other).id;
        }

        @Override
        public int hashCode() {
            return 7; // Intentionally create collisions for illustration.
        }
    }

    public static void main(String[] args) {
        ProductKey a = new ProductKey("P1", "VN");
        ProductKey b = new ProductKey("P1", "VN");
        ProductKey c = new ProductKey("P1", "SG");

        System.out.println("same reference = " + (a == b));
        System.out.println("equals = " + a.equals(b));
        System.out.println("same hash = "
                + (a.hashCode() == b.hashCode()));
        System.out.println("equals null = " + a.equals(null));

        List<ProductKey> list = Arrays.asList(a, b, c);
        System.out.println("list size = " + list.size());
        System.out.println("list contains equal = "
                + list.contains(new ProductKey("P1", "VN")));

        Set<ProductKey> set = new HashSet<>(list);
        System.out.println("hash set size = " + set.size());
        System.out.println("hash set contains equal = "
                + set.contains(new ProductKey("P1", "VN")));

        Map<ProductKey, String> map = new HashMap<>();
        System.out.println("first put previous = "
                + map.put(a, "old"));
        System.out.println("second put previous = "
                + map.put(b, "new"));
        System.out.println("map size = " + map.size());
        System.out.println("map lookup = "
                + map.get(new ProductKey("P1", "VN")));

        Set<CollidingKey> collisions = new HashSet<>();
        collisions.add(new CollidingKey(1));
        collisions.add(new CollidingKey(2));
        collisions.add(new CollidingKey(1));
        System.out.println("collision set size = " + collisions.size());

        BigDecimal one = new BigDecimal("2.0");
        BigDecimal two = new BigDecimal("2.00");
        Set<BigDecimal> hashedDecimals = new HashSet<>();
        hashedDecimals.add(one);
        hashedDecimals.add(two);
        Set<BigDecimal> sortedDecimals = new TreeSet<>();
        sortedDecimals.add(one);
        sortedDecimals.add(two);

        System.out.println("big decimal equals = " + one.equals(two));
        System.out.println("big decimal compareTo = " + one.compareTo(two));
        System.out.println("decimal hash set size = "
                + hashedDecimals.size());
        System.out.println("decimal tree set size = "
                + sortedDecimals.size());

        List<ProductKey> withDuplicates = Arrays.asList(a, b, c, b);
        List<ProductKey> distinct = withDuplicates.stream()
                .distinct()
                .collect(Collectors.toList());
        System.out.println("distinct = " + distinct);

        Set<String> s1 = new HashSet<>(Arrays.asList("A", "B"));
        Set<String> s2 = new HashSet<>(Arrays.asList("B", "A"));
        System.out.println("set equality = " + s1.equals(s2));
        System.out.println("list equality = "
                + Arrays.asList("A", "B")
                        .equals(Arrays.asList("B", "A")));
    }
}
~~~

Command on **JDK 17+** targeting **Java 8** language level and API:

~~~bash
javac --release 8 EqualityCollectionsDemo.java
java EqualityCollectionsDemo
~~~

**Exact stdout:**

~~~text
same reference = false
equals = true
same hash = true
equals null = false
list size = 3
list contains equal = true
hash set size = 2
hash set contains equal = true
first put previous = null
second put previous = old
map size = 1
map lookup = new
collision set size = 2
big decimal equals = false
big decimal compareTo = 0
decimal hash set size = 2
decimal tree set size = 1
distinct = [P1@VN, P1@SG]
set equality = true
list equality = false
~~~

### 10.1. Checking Each Result Group

1. `a` and `b` are two distinct objects (`== false`), yet share `sku`/`region` so `equals` is `true` and their hash codes match.
2. `List` keeps all three elements, including two equal objects; `contains` recognizes a new object with equivalent logical value.
3. `HashSet` keeps only the two logical keys `P1@VN` and `P1@SG`, regardless of how many times they were instantiated.
4. `HashMap.put(a, "old")` returns `null` because the key is absent; `put(b, "new")` returns `"old"` and replaces the value of the same logical key. Map size stays `1`.
5. Three `CollidingKey` objects all share hash code `7` yet have distinct IDs `1` and `2`; the Set keeps **two** logical elements. The second insertion of ID `1` is a duplicate.
6. `BigDecimal("2.0")` and `BigDecimal("2.00")` are unequal under `equals` yet `compareTo == 0`; hence `HashSet` holds two elements while `TreeSet` holds only one.
7. `Stream.distinct()` preserves the first-appearing representative of each equal group in the ordered stream, returning a List of two values `[P1@VN, P1@SG]`.
8. Two Sets with the same contents are equal despite different insertion orders; two Lists with swapped positions are not equal.

## 11. Advanced Cases That Still Matter

### 11.1. Array Fields: Require Arrays.equals/hashCode

Arrays in Java **do not override `Object.equals` to compare contents**. Two arrays with identical elements still yield `arrayA.equals(arrayB) == false` if they are different instances.

~~~java
byte[] a = {1, 2, 3};
byte[] b = {1, 2, 3};

System.out.println(a.equals(b));          // false
System.out.println(Arrays.equals(a, b));  // true
~~~

This is an **illustrative snippet** with `import java.util.Arrays`.

If a value object has an array field, use `Arrays.equals` for 1D arrays and `Arrays.hashCode` for that field. For nested arrays, consider `Arrays.deepEquals` and `Arrays.deepHashCode`. `Objects.equals(arrayA, arrayB)` **does not replace** `Arrays.equals` when array content comparison is needed.

Defensive copies are required when accepting/returning arrays if the value object must be truly immutable; otherwise callers can mutate byte data after the object has been placed in a Set/Map.

### 11.2. BigDecimal: Normalize According to Domain Needs

If business logic needs `2.0` and `2.00` to represent the same numeric value, decide how to normalize or define a suitable key (e.g., using a fixed scale rule). You cannot arbitrarily modify `BigDecimal.equals` since it is a library class that cannot be overridden. Keep in mind `BigDecimal.stripTrailingZeros` can alter scale and representation; check carefully if equality rules affect accounting or display.

### 11.3. Enums and Immutable Types

Enum instance identity is managed by Java; `EnumSet` and `EnumMap` are efficient specialized structures when elements/keys are enums. They do not require manually writing equals/hashCode per enum constant.

With immutable value types such as `String`, `Integer`, `UUID`, or a properly designed identifier class, using them as Set/Map keys is usually far easier to maintain than an entity with many mutable fields.

### 11.4. Records Since Java 16 (Not Part of Java 8 Syntax)

In Java 16+, `record` is an official language feature that generates `equals`, `hashCode`, and `toString` based on record components. Example **for Java 16+ only**:

~~~java
record ProductKey(String sku, String region) {}
~~~

Records fit many value objects, yet **are not automatically deeply immutable** if a component references a mutable object. In addition, a record's equality semantics are determined by all record components; not every domain entity should be turned into a record.

**The runnable code in Section 10 does not use records**, because the module targets Java 8 API/syntax compatibility.

### 11.5. IdentityHashMap Is a Specialized Case

`IdentityHashMap` compares keys using `==` instead of `equals` and uses identity semantics rather than the standard `Map` contract. It serves specialized tasks such as tracking object identity in graph/serialization algorithms or managing visited objects.

**Do not use IdentityHashMap merely to avoid writing equals/hashCode** when business intent is value-based lookup. That would change semantics rather than fix a bug.

## 12. Common Mistakes and How to Avoid Them

### Mistake 1 — Overriding equals While Forgetting hashCode

Two equal objects return different hashes, causing HashSet/HashMap to fail to recognize the same key. **Fix:** implement both using consistent fields, and test.

### Mistake 2 — Comparing with == When Intending String Content Comparison

`a == b` checks identity, not content. **Fix:** `Objects.equals(a,b)` or `a.equals(b)` when `a` is known non-null.

### Mistake 3 — Replacing equals with hashCode

Hash collisions are legal. **Fix:** define equality properly and never draw conclusions solely from matching hashes.

### Mistake 4 — Implementing equals(ProductKey) Instead of equals(Object)

That is an overload, not an override. **Fix:** use `@Override public boolean equals(Object other)`.

### Mistake 5 — Violating Symmetry/Transitivity Under Inheritance

Superclass and subclass use different field sets or conflicting type checks. **Fix:** design equality holistically, prefer final value types where suitable, and test subtype pairs/triples.

### Mistake 6 — Mutating a Key After put or an Element After add

Changing fields participating in hash/equality after inserting into HashMap/HashSet breaks structural assumptions. **Fix:** immutable keys or controlled remove/reinsert.

### Mistake 7 — Using a Comparator Inconsistent with equals

`TreeSet` may treat two unequal objects as one element or vice versa. **Fix:** add an appropriate tie-breaker if the comparator should express the same equality relation.

### Mistake 8 — Expecting List to Deduplicate Automatically

`List` allows duplicates. **Fix:** use `Set` when uniqueness is needed, or `distinct` if you still need an ordered List of unique elements.

### Mistake 9 — Expecting HashSet/HashMap to Have a Fixed Order

Hash-based collections do not promise iteration order. **Fix:** if insertion order is needed, consider `LinkedHashSet`/`LinkedHashMap` per contract; if sorted key order is needed, consider `TreeSet`/`TreeMap` with a suitable comparator.

### Mistake 10 — Comparing Arrays with Object.equals

Two arrays with identical contents may be treated as unequal. **Fix:** `Arrays.equals/hashCode` or deep variants when appropriate.

### Mistake 11 — Using Volatile Attributes to Hash an Entity

For instance, status, display labels, or update timestamps changing can break lookups. **Fix:** choose a stable logical identity or separate a value key from the entity.

### Mistake 12 — Assuming final Fields Guarantee Deep Immutability

`final List<String>` still points to a mutable List. **Fix:** defensive copies, immutable types, or excluding mutable data from equality.

### Mistake 13 — Using hashCode for Security or Durable IDs

`hashCode()` is an `int` for data structures, not a cryptographic hash or unique ID. **Fix:** use UUIDs/domain IDs or dedicated hashing algorithms suited to the purpose.

### Mistake 14 — Using Tests Without Edge Cases

Testing only `a.equals(a)` without testing null, equal-value distinct instances, collisions, inheritance, mutation, and containers. **Fix:** see checklist in Section 13.

## 13. Checklist and Testing Approach

For an immutable value object `Key`, you can structure tests into these groups:

1. **Reflexive:** `a.equals(a)` is true.
2. **Symmetric:** `a.equals(b) == b.equals(a)`.
3. **Transitive:** if `a` equals `b` and `b` equals `c`, then `a` equals `c`.
4. **Consistent:** identical results when relevant data does not change.
5. **Null:** `!a.equals(null)`.
6. **Hash agreement:** if `a.equals(b)`, then both hash codes match.
7. **Collision tolerance:** unequal objects sharing a hash remain distinguished by Set/Map.
8. **HashSet:** adding two equal instances increments size once; `contains(new Key(...))` succeeds.
9. **HashMap:** putting an equal key replaces value; `get` with an equivalent instance returns the right value.
10. **Ordering:** TreeSet comparator must be consistent with equality if the application expects the Set contract; test at least one pair with equal sort weight yet distinct identity.
11. **Stability:** key parts participating in hash/equality are not mutated after insertion into a collection.
12. **Array/null fields:** compare according to data type, avoid NPE, use `Arrays.equals` or `Objects.equals` as needed.
13. **Stream:** `distinct()`/`Collectors.toSet()` yield sensible logical element counts; do not rely on Set order.
14. **Performance:** under heavy hash collisions, results stay correct yet may be slower; optimize hashing after confirming correctness.

Basic test assertions example (illustrative, using the `ProductKey` class from Section 4):

~~~java
ProductKey a = new ProductKey("A", "VN");
ProductKey b = new ProductKey("A", "VN");
ProductKey c = new ProductKey("A", "VN");

assert a.equals(a);
assert a.equals(b) && b.equals(a);
assert !(a.equals(b) && b.equals(c)) || a.equals(c);
assert !a.equals(null);
assert !a.equals(b) || a.hashCode() == b.hashCode();
~~~

**Note:** Java `assert` only runs when assertions are enabled, e.g., `java -ea ClassName`; in real automated testing, use current test frameworks and assertions with clear messages. Do not rely on `assert`—which is disabled by default—to validate business input in production.

## 14. Choosing a Collection by Equality and Ordering

| Requirement | Usually Suitable Choice |
| --- | --- |
| Keep all elements, including duplicates, and preserve positions | `List` |
| Store only distinct elements by `equals`; no ordering needed | `HashSet` |
| Deduplicate by `equals` and iterate in insertion order | `LinkedHashSet` |
| Set sorted by natural order/comparator | `TreeSet`; ensure comparator is consistent with equals |
| Map by logical key, no ordering required | `HashMap` with stable keys |
| Map preserving insertion order | `LinkedHashMap` |
| Map ordered by keys | `TreeMap` with comparator consistent with equals |
| Keys/elements are enum constants | `EnumMap` / `EnumSet` when appropriate |
| Deduplicated List preserving first occurrences from an ordered stream | `stream.distinct().collect(toList())` |

No collection can fix a broken equality strategy. **Choose the right equality definition first, and the storage structure second.**

## 15. Summary

- `equals(Object)` defines **logical equality** and must be reflexive, symmetric, transitive, consistent, and return false for null.
- `hashCode()` must **match for any two equal objects**; collisions between unequal objects are valid.
- `HashSet` and `HashMap` depend on this contract to identify duplicate elements/keys; **if you override `equals`, you must override `hashCode` compatibly**.
- `List` permits duplicates and compares equality by **position**; `Set` compares equality by membership regardless of order.
- `TreeSet`/`TreeMap` distinguish keys/values via `compareTo` or `Comparator`, so ordering consistent with equals is needed to satisfy the Set/Map contract.
- **Do not mutate fields participating in `equals`/`hashCode` while an object is an element of a hash Set or key of a hash Map.**
- `Stream.distinct` and `Collectors.toSet` are also governed by an object's equality definition.
- Prefer stable value objects, test the contract, and use `Objects.equals`/`Objects.hash` and `Arrays.equals`/`Arrays.hashCode` appropriately.
- These rules still apply to Java 8 and current JDKs; `record` is a Java 16+ option when modeling suitable value objects, not a substitute for understanding the contract.

### Official References

- [Oracle Java SE 8 — Object: equals and hashCode](https://docs.oracle.com/javase/8/docs/api/java/lang/Object.html)
- [Oracle Java SE 25 — Object](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)
- [Oracle Java SE 25 — Set and HashSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html)
- [Oracle Java SE 25 — Map and HashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html)
- [Oracle Java SE 25 — TreeSet: ordering consistent with equals requirement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html)
- [Oracle Java SE 25 — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html)
- [Oracle Java SE 25 — BigDecimal: equals differs from compareTo](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html)
- [Oracle Java SE 25 — Stream.distinct](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
