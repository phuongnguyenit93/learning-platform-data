# Violations of equals, hashCode, Comparator, and Collection Contracts

## Learning Objectives

In Java, two objects can represent the same business value while being **two distinct objects on the heap**. To check whether they are "equal," programs use `equals`; to place them into hash-based structures, `HashMap` and `HashSet` also depend on `hashCode`; to sort and detect duplicate elements in `TreeSet` or equivalent keys in `TreeMap`, programs use `Comparator` or `Comparable`.

These methods do not exist in isolation. They participate in the **semantic contracts** of the Java Collections Framework. Even a small flaw—such as overriding `equals` while forgetting `hashCode`, subtracting integers to compare them, or mutating a key after inserting it into a map—can cause `contains`, `get`, `put`, `remove`, and sorting operations to yield unexpected results.

After this lesson, you can:

- Accurately state the properties of the `Object.equals` and `Object.hashCode` contracts.
- Explain the relationship among `equals`, `hashCode`, and hash-based collections.
- Write comparators satisfying sign-antisymmetry, transitivity, and equivalence-compatibility for elements comparing as 0.
- Distinguish **object identity**, **value equality**, and **order equivalence**.
- Understand why `HashSet` and `TreeSet` can yield different results when comparison is inconsistent with `equals`.
- Recognize common bug patterns through static analysis, targeted testing, and business-contract review.
- Handle Java tool warnings in the IDE, build, and CI without confusing a **suspicious pattern** with a **guaranteed runtime bug**.

This lesson belongs to the **Rules and Bug Patterns** chapter of the Java source and bytecode static analysis module. It focuses on rules detecting potential bugs related to `equals`, `hashCode`, `Comparator`, `Comparable`, and collections, while highlighting the limits of recognizing bugs via syntactic patterns.

## 1. First: Three Often-Confused Relationships

Consider two objects holding the same customer ID:

```java
record CustomerId(String value) {}

CustomerId first  = new CustomerId("C-102");
CustomerId second = new CustomerId("C-102");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
```

Here:

- `first == second` compares **reference identity**: do they point to the exact same object?
- `first.equals(second)` compares according to the **value-equality contract** defined by `CustomerId`.
- A `Comparator<CustomerId>` defines **sort order**, while using `compare(a, b) == 0` to determine **order equivalence**.

Never assume these three relationships are the same.

### 1.1. Visualizing the Difference

```mermaid
flowchart TD
    A["Two variables first, second"] --> B{"first == second?"}
    B -->|"No"| C["Two different objects"]
    C --> D{"first.equals(second)?"}
    D -->|"Yes"| E["Equal under value contract"]
    E --> F{"comparator.compare(first, second) == 0?"}
    F -->|"Yes"| G["Equivalent for ordered collections"]
    F -->|"No"| H["Comparator distinguishes the two values"]
```

A comparator may intentionally inspect only **one field**; two objects that differ under `equals` can still yield `compare == 0`. That is valid for some sorting purposes, yet carries important consequences when used in `TreeSet` and `TreeMap`.

### 1.2. Contracts, Not Just Syntax

The Java compiler checks that methods have valid declarations, return types, and legal overrides. However, standard `javac` **does not generally prove** that every `equals` implementation is symmetric, every `hashCode` matches `equals`, or every comparator is transitive.

Static analyzers search for **bug patterns suggesting contract violations**, sometimes via AST, bytecode, CFG, or data flow. With complex business logic, tools may emit imprecise warnings or miss subtle deviations.

## 2. Five Core Properties of `Object.equals`

The `equals` contract is defined by the following properties for non-null object references, provided information used in equality comparisons is not modified:

1. **Reflexive (*reflexive*):** `x.equals(x)` must return `true`.
2. **Symmetric (*symmetric*):** `x.equals(y)` and `y.equals(x)` must return the same result.
3. **Transitive (*transitive*):** if `x.equals(y)` and `y.equals(z)` are both `true`, then `x.equals(z)` must also be `true`.
4. **Consistent (*consistent*):** repeated calls must return the same result when data significant to comparison has not changed.
5. **Non-nullity:** for any `x != null`, `x.equals(null)` must return `false`.

Some descriptions call this an **equivalence relation** (*equivalence relation*) on non-null objects. This contract forbids treating `equals` as an arbitrary boolean-returning function.

### 2.1. Violating Reflexivity

```java
final class BrokenKey {
    private final String code;

    BrokenKey(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object obj) {
        return false; // Bug: an object does not even equal itself.
    }

    @Override
    public int hashCode() {
        return code.hashCode();
    }
}
```

In this snippet, `key.equals(key)` is `false`. Still, some collections may use identity checks or specific optimizations and **appear to handle certain operations properly**. Do not rely on a single `HashSet.contains(key)` experiment to assume the `equals` contract is valid.

### 2.2. Violating Symmetry Across Superclass and Subclass

A classic trap occurs when a superclass compares using `instanceof` while a subclass adds and requires its own property.

```java
import java.util.Objects;

class DocumentId {
    final String id;

    DocumentId(String id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object obj) {
        if (!(obj instanceof DocumentId other)) {
            return false;
        }
        return Objects.equals(id, other.id);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(id);
    }
}

final class VersionedDocumentId extends DocumentId {
    final int version;

    VersionedDocumentId(String id, int version) {
        super(id);
        this.version = version;
    }

    @Override
    public boolean equals(Object obj) {
        if (!(obj instanceof VersionedDocumentId other)) {
            return false;
        }
        return super.equals(other) && version == other.version;
    }

    @Override
    public int hashCode() {
        return 31 * super.hashCode() + Integer.hashCode(version);
    }
}
```

With:

```java
DocumentId base = new DocumentId("D-7");
DocumentId child = new VersionedDocumentId("D-7", 2);

System.out.println(base.equals(child)); // true
System.out.println(child.equals(base)); // false
```

**Bug:** the comparison is asymmetric. Design options include using `record`, `final` classes, or an explicit, consistent type-discrimination policy. No single `getClass()`/`instanceof` formula fits every hierarchy; choose according to the domain model without breaking symmetry or transitivity.

### 2.3. Violating Transitivity with Varying Comparison Criteria

If a class compares users by "age difference at most 1":

```java
@Override
public boolean equals(Object obj) {
    if (!(obj instanceof AgeGroup other)) {
        return false;
    }
    return Math.abs(age - other.age) <= 1;
}
```

then ages 20, 21, and 22 yield:

```text
20 ~ 21     true
21 ~ 22     true
20 ~ 22     false
```

Hence this **is not an equivalence relation** and is unsuitable for `equals`. There is also overflow risk when subtracting two boundary integers; if "closeness" is desired, define a separate domain method such as `isNearAge` with suitable arithmetic.

**Rule of thumb:** if the requirement is "approximately equal" (*approximately equal*), it generally should not be expressed via `Object.equals`.

## 3. The `hashCode` Contract and Its Mandatory Relation to `equals`

The most important rule:

> **If two objects are equal according to `equals`, they must produce the same `hashCode`.**

Written logically:

```text
x.equals(y) == true  ⇒  x.hashCode() == y.hashCode()
```

The converse is **not required**:

```text
x.hashCode() == y.hashCode()
     DOES NOT imply
x.equals(y) == true
```

**Hash collisions** (*hash collision*) are legal: two unequal objects may yield the same hash code. The contract requires hash codes to remain consistent while data used in `equals` does not change, and requires equal objects to share the same hash code.

### 3.1. Bug Pattern: Overriding `equals` Without Overriding `hashCode`

```java
final class AccountId {
    private final String value;

    AccountId(String value) {
        this.value = value;
    }

    @Override
    public boolean equals(Object obj) {
        if (!(obj instanceof AccountId other)) {
            return false;
        }
        return value.equals(other.value);
    }

    // Bug: inherits Object.hashCode() based on object identity.
}
```

Two distinct instances with the same `value` return `true` from `equals`, yet `Object.hashCode` typically produces identity-based hash codes that need not match. There is no guarantee the two instances' hashes will differ on every runtime; what is certain is that the **implementation fails to guarantee the contract requirement**.

Consequence in `HashSet`/`HashMap`: two keys deemed equal by `equals` may be placed in different hash buckets, causing lookups to fail or duplicate value-equal entries to appear.

### 3.2. Correct and Immutable Implementation

```java
import java.util.Objects;

final class AccountId {
    private final String value;

    AccountId(String value) {
        this.value = Objects.requireNonNull(value);
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof AccountId other)) {
            return false;
        }
        return value.equals(other.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return value;
    }
}
```

Here, `value` is `final` and `String` is immutable. Two `AccountId` instances with the same content will be equal and share the same hash code. For simple value types, one can also use `record AccountId(String value)` if generated semantics fit.

### 3.3. `hashCode()` Can Always Collide Yet Still Be Valid

```java
final class AlwaysCollision {
    private final String id;

    AlwaysCollision(String id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof AlwaysCollision other
                && id.equals(other.id);
    }

    @Override
    public int hashCode() {
        return 1;
    }
}
```

This implementation **does not violate the mandatory constraint** between `equals` and `hashCode`: equal objects definitely share hash 1. However, hash-collection performance can degrade due to excessive collisions. **Contract correctness** and **good hash distribution for performance** are two separate requirements.

## 4. Why Do `HashMap` and `HashSet` Need Both Methods?

Conceptual view of hash lookup:

1. The collection computes the key's `hashCode` to locate the search region/bucket per implementation.
2. Within the relevant region, the collection uses the appropriate equality relation to find the matching key.
3. When `hashCode` and `equals` disagree, a key may be stored in a region that a lookup with an "equal" object never searches.

```text
AccountId("A-1") --hashCode--> region H
AccountId("A-1") --equals----> same key by value

Valid contract: two equal keys must produce the same hash.
Broken contract: two equal keys may produce different hashes.
```

This is an explanatory model, **not a guarantee about bucket details, iteration order, or internal structure** of every Java implementation.

### 4.1. Using Immutable Value Keys

```java
record UserKey(String tenant, String userId) {}

Map<UserKey, String> statuses = new HashMap<>();
statuses.put(new UserKey("T1", "U10"), "ACTIVE");

String status = statuses.get(new UserKey("T1", "U10"));
System.out.println(status); // ACTIVE
```

A `record` automatically generates `equals` and `hashCode` from its declared components. With two immutable `String` components, this is a simple choice for a value key, provided **business equality** matches the chosen component set.

**Version note:** `record` is a standard language feature since Java 16.

### 4.2. Why Does `HashSet` Sometimes Still "Work" with a Broken Class?

A single trial may coincidentally yield matching hashes, or the collection may use reference-identity optimizations during comparison. That **does not** make a contract-violating implementation correct.

Tests should construct **two distinct instances with the same business value**, then verify:

```java
AccountId a = new AccountId("A-1");
AccountId b = new AccountId("A-1");

assert a != b;
assert a.equals(b);
assert a.hashCode() == b.hashCode();
```

This illustrates the required conditions; in actual tests use JUnit or always-enabled assertions rather than relying on the JVM `assert` keyword.

## 5. A More Dangerous Bug: Mutating a Key After Placing It in a Collection

Even when `equals` and `hashCode` are **consistent at any given instant**, a hash collection can still break logically if data used by them changes while the object serves as a key.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class MutableKey {
    private String code;

    MutableKey(String code) {
        this.code = code;
    }

    void setCode(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof MutableKey other
                && Objects.equals(code, other.code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}

Map<MutableKey, String> map = new HashMap<>();
MutableKey key = new MutableKey("A");
map.put(key, "stored");

key.setCode("B");
System.out.println(map.get(key)); // May return null despite the same key reference.
```

At insertion time, the hash was computed from `"A"`. Afterward, the key changed to `"B"` and its current hash differs. `HashMap` does not automatically relocate an entry to a new hash region when the key object's contents are mutated externally.

**Do not assume "same object, so HashMap will always find it."** Lookup depends on the key's hash/equality contract remaining stable while stored in the collection.

### 5.1. Not Fixed Merely by Caching the Hash

If the old hash is cached while `equals` continues to depend on a mutable field, two objects considered equal after a mutation can have different hashes; the contract breaks again. Design **immutable identifiers**, rather than patching with an inappropriate frozen hash number.

Common solutions:

- Use a `record`/`final class` with **truly immutable** fields.
- Use an unchanging identifier such as an immutable ID as the key, rather than mutable operational state.
- If equality-participating data must change, **remove the entry before mutating and re-insert afterward** under a controlled workflow.
- Do not place a mutable `List`/`Set` inside key components if equality/hash depends on that collection's contents.

### 5.2. A `final` Reference Is Not Necessarily an Immutable Key

```java
record TagsKey(List<String> tags) {}

List<String> tags = new ArrayList<>();
tags.add("red");

TagsKey key = new TagsKey(tags);
Set<TagsKey> set = new HashSet<>();
set.add(key);

tags.add("blue"); // Record component is final, yet the List remains mutable.
```

A record prevents reassigning the `tags` field, **not mutating the `List` object it points to**. Because `List.equals` and `List.hashCode` depend on elements, mutating contents changes the record's hash code. When designing immutable keys, copy defensively—such as `List.copyOf(tags)` (Java 10+)—and check whether inner elements are mutable.

## 6. Bug Patterns with Arrays and Records

Java arrays have different semantics from `List`:

```java
byte[] first = {1, 2, 3};
byte[] second = {1, 2, 3};

System.out.println(first == second);       // false
System.out.println(first.equals(second));  // false
System.out.println(Arrays.equals(first, second)); // true
```

Arrays do not override `Object.equals` to compare element by element. Therefore:

```java
record Payload(byte[] content) {}

Payload a = new Payload(new byte[] {1, 2});
Payload b = new Payload(new byte[] {1, 2});

System.out.println(a.equals(b)); // false: array component uses array equality.
```

Records auto-generate `equals` and `hashCode`, yet for array-typed components they **do not turn every array into deep content comparison**. This is an important bug pattern in map keys, deduplication, and caching.

### 6.1. If Content-Based Array Equality Is Intended

A value object can use:

```java
import java.util.Arrays;
import java.util.Objects;

final class ByteKey {
    private final byte[] data;

    ByteKey(byte[] data) {
        this.data = Objects.requireNonNull(data).clone();
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof ByteKey other
                && Arrays.equals(data, other.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }
}
```

Cloning in the constructor prevents callers from mutating the internal array after key creation; avoid exposing the raw array via a getter if immutability is desired. For nested arrays, consider `Arrays.deepEquals`/`deepHashCode` when they match semantics and data types.

### 6.2. Do Not Use Content Equality When Business Needs Identity

Not every object should override `equals`. For instance, an entity with complex lifecycle state, a resource handle, or a unique controller instance may require identity semantics. What matters is **picking the relationship matching business semantics and using it consistently**.

If a key must uniquely identify an entity by ID, use an immutable ID object instead of bundling all mutable entity fields.

## 7. Comparator Is an Ordering Contract, Not Just a Negative/Positive Function

`Comparator<T>` defines an ordering between two values. Its result has three meanings:

- `compare(a, b) < 0`: `a` precedes `b`.
- `compare(a, b) == 0`: `a` is equivalent to `b` **under the comparator**.
- `compare(a, b) > 0`: `a` follows `b`.

**Magnitude is not distance**. The API specifies only negative sign, zero, or positive sign per contract; do not infer "-10 means 10 ranks apart."

### 7.1. Three Important Properties

For a consistent comparator over the domain of elements it claims to support:

1. **Antisymmetry of sign:** `sgn(compare(x, y)) == -sgn(compare(y, x))`.
2. **Transitivity:** if `compare(x, y) > 0` and `compare(y, z) > 0`, then `compare(x, z) > 0`.
3. **Compatibility of zero-equivalence:** if `compare(x, y) == 0`, then for any valid `z`, `sgn(compare(x, z)) == sgn(compare(y, z))`.

In these formulas, `sgn` takes `-1`, `0`, or `1` according to the sign of the result. The contract also requires exception behavior to be consistent under reversal.

### 7.2. An Invalid Comparator Can Make Ordering Depend on Comparison Path

```java
// Illustrating only the three values 0, 1, 2.
Comparator<Integer> cyclic = (a, b) -> {
    if (a.equals(b)) {
        return 0;
    }
    if ((a == 0 && b == 1)
            || (a == 1 && b == 2)
            || (a == 2 && b == 0)) {
        return -1;
    }
    return 1;
};
```

We have:

```text
0 < 1
1 < 2
yet 2 < 0
```

This is an ordering cycle, violating transitivity. Some Java sorting algorithms may detect comparator violations and throw `IllegalArgumentException`, yet **there is no guarantee every input or run will catch it**. Even without throwing an exception, the resulting order may lack consistent meaning.

**Do not treat "sort ran without error" as proof that a comparator obeys its contract.**

## 8. Classic Bug Pattern: Using Subtraction to Compare Integers

Wrong:

```java
Comparator<Integer> broken = (a, b) -> a - b;
```

It can overflow `int`:

```text
a = Integer.MAX_VALUE =  2_147_483_647
b = -1

a - b mathematically = 2_147_483_648
a - b in Java int    = -2_147_483_648  (overflow)
```

`a` is clearly greater than `b`, yet the comparator returns a negative value, placing `a` before `b`. This is a real bug when the value range can approach `int` bounds.

Right:

```java
Comparator<Integer> safe = Integer::compare;
```

Or for objects:

```java
record Job(String id, int priority) {}

Comparator<Job> byPriority =
        Comparator.comparingInt(Job::priority);
```

`Integer.compare` and `Comparator.comparingInt` avoid taking a potentially overflowing difference in this manner.

### 8.1. Be Careful When Comparing `long` as Well

Wrong:

```java
Comparator<Long> brokenLong =
        (a, b) -> (int) (a - b);
```

`long` subtraction can overflow, and casting to `int` can also lose sign information. Use `Long.compare(a, b)` or `Comparator.comparingLong` instead.

### 8.2. Do Not Use a Two-Way Boolean Expression for a Three-Way Comparator

Conceptually wrong:

```java
Comparator<Integer> broken =
        (a, b) -> a > b ? 1 : 0;
```

When `a < b`, the result is 0, treating distinct elements as equivalent; meanwhile the reverse comparison returns 1, breaking sign antisymmetry. A comparator must return negative, 0, and positive consistently.

## 9. Comparator Equivalence Differs from `equals`

A comparator is **strongly recommended** to be consistent with `equals` when used with collections obeying Set/Map contracts; however, the `Comparator` API **does not require in every case** that `compare == 0` implies `equals == true`.

**Consistency with equals** is expressed as:

```text
compare(x, y) == 0  ⇔  x.equals(y) == true
```

When this fails to hold, a sorted structure can still use the comparator to maintain order, yet collections like `TreeSet`/`TreeMap` may behave contrary to `Set`/`Map` equality expectations based on `equals`.

### 9.1. Example: `TreeSet` Comparing Only Age

```java
record Person(String id, int age) {}

Comparator<Person> byAgeOnly =
        Comparator.comparingInt(Person::age);

Set<Person> people = new TreeSet<>(byAgeOnly);
people.add(new Person("U1", 30));
people.add(new Person("U2", 30));

System.out.println(people.size()); // 1
```

The two records differ because their `id` values differ, so `equals` returns false. Yet the comparator inspects only age, returns 0, and `TreeSet` treats the second person as equivalent to the first.

This is not a "TreeSet bug": it behaves properly according to the comparator supplied. **The mistake lies in choosing an ordering mismatched with the intended data deduplication.**

### 9.2. Comparator Tie-Breakers

To distinguish `Person` by both `age` and `id`, one can write:

```java
Comparator<Person> byAgeThenId =
        Comparator.comparingInt(Person::age)
                  .thenComparing(Person::id);

Set<Person> people = new TreeSet<>(byAgeThenId);
people.add(new Person("U1", 30));
people.add(new Person("U2", 30));

System.out.println(people.size()); // 2
```

With `record Person(String id, int age)` and non-null `id`, this comparator returns 0 precisely when both `age` and `id` match, consistent with the record's default equality.

**Caution:** if `Person` gains an additional `name` field that the comparator ignores, consistency with record `equals` can be lost. If business logic defines two people as equal solely by `id`, design both `equals` and the comparator around the same **stable identifier**, rather than automatically including every field.

### 9.3. Comparators Used for Sorting Lists Need Not Match Equality

```java
List<Person> people = new ArrayList<>();
people.add(new Person("U1", 30));
people.add(new Person("U2", 30));

people.sort(Comparator.comparingInt(Person::age));
System.out.println(people.size()); // 2
```

`List.sort` orders elements without **discarding elements for which the comparator returns 0**. Thus an age-only comparator can fit **sorting a list by age group**, yet is unsuitable as the **uniqueness** criterion of a `TreeSet` when keeping all individuals is required.

## 10. `BigDecimal`: A Real-World Counterexample for TreeSet and HashSet

`BigDecimal` has a notable relationship between `compareTo` and `equals`:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.compareTo(b)); // 0
System.out.println(a.equals(b));    // false
```

`BigDecimal.compareTo` compares numeric value, whereas `BigDecimal.equals` also checks **scale**. `2.0` and `2.00` have the same numeric value yet different scale representations.

Consequently:

```java
Set<BigDecimal> hashed = new HashSet<>();
hashed.add(new BigDecimal("2.0"));
hashed.add(new BigDecimal("2.00"));

Set<BigDecimal> sorted = new TreeSet<>();
sorted.add(new BigDecimal("2.0"));
sorted.add(new BigDecimal("2.00"));

System.out.println(hashed.size()); // 2
System.out.println(sorted.size()); // 1
```

This is **behavior explainable directly from the contracts**, not a library bug.

### 10.1. Why Domain Semantics Must Be Decided Explicitly

If a monetary system treats `2.0` and `2.00` as the same amount, normalizing to a specified scale—such as a fixed scale before creating keys—may be needed. If the system must preserve **declared precision or scale**, that information must not be arbitrarily stripped.

Do not mechanically apply `stripTrailingZeros()` or `setScale` without clear requirements; in financial processing, scale, rounding mode, and business boundaries are part of the data contract.

### 10.2. Both `Comparable` and `Comparator` Require Ordering Contracts

`Comparable<T>.compareTo` defines a type's **natural ordering**. `Comparator<T>.compare` is an external ordering chosen for a purpose. Both require sign consistency and transitivity; consistency with `equals` is recommended yet not mandatory for every type, as `BigDecimal` illustrates.

When constructing `TreeSet`/`TreeMap` without a comparator, the collection uses the natural ordering of elements/keys when applicable. When a comparator is passed, the collection uses it to determine both order and equivalence.

## 11. How Each Collection Uses Equality or Ordering

| Collection / operation | Primary mechanism | Consequence |
| --- | --- | --- |
| `HashSet` | `hashCode` and `equals` | Violating hash/equality contract can break lookup or deduplication |
| `HashMap<K,V>` | `hashCode` and `equals` of the **key** | Mutable keys make `get`/`remove` unreliable |
| `LinkedHashSet` | Same as hash-based set, with iteration order per class policy | Preserving order does not remove the `hashCode` requirement |
| `TreeSet` | `Comparator` or `Comparable` | `compare == 0` is treated as equivalent; second element may not be added |
| `TreeMap<K,V>` | `Comparator` or `Comparable` of the **key** | `put` with a key comparing as 0 can overwrite the prior entry's value |
| `ArrayList.contains` | `equals` relation | No hash contract involved in this lookup |
| `List.sort` / `Collections.sort` | `Comparator` or `Comparable` | Sorting **does not remove** equivalent elements |
| `PriorityQueue` | Priority order via comparator/natural order | Does not treat `compare == 0` as requiring deduplication |
| `IdentityHashMap` | Compares keys by **reference identity** | Unlike standard `HashMap`, does not use value equality for keys |

### 11.1. A TreeMap Overwriting Values Example

```java
Map<String, Integer> lookup =
        new TreeMap<>(String.CASE_INSENSITIVE_ORDER);

lookup.put("Admin", 1);
lookup.put("ADMIN", 2);

System.out.println(lookup.size());       // 1
System.out.println(lookup.get("admin")); // 2
```

`String.equals` is case-sensitive, whereas `String.CASE_INSENSITIVE_ORDER` treats these strings as equivalent under comparison. `TreeMap` uses the comparator to identify equivalent keys.

If the system requires case-sensitive usernames, this comparator can cause **data loss or configuration overwrites**. If case-insensitivity is genuinely required, a clear canonicalization policy must be consistent across storage, lookup, database, and authorization.

### 11.2. Null Handling Varies Across Collections

- Standard `HashMap` allows one `null` key and `null` values.
- `TreeMap` with natural ordering normally rejects `null` keys; custom comparators can support `null` if designed properly.
- `Comparator.nullsFirst(...)` and `Comparator.nullsLast(...)` build comparators with explicit `null` policies.
- `Object.equals(null)` must return false on a non-null receiver; calling a method on a `null` reference throws NPE.

Example:

```java
Comparator<String> names =
        Comparator.nullsFirst(String.CASE_INSENSITIVE_ORDER);
```

This places `null` before non-null strings and compares strings case-insensitively. Still, zero comparison may remain inconsistent with `String.equals`; null-safety **does not mean equals-consistent**.

## 12. Mutable Comparators and Unstable Sort Keys

With `TreeSet` or `TreeMap`, not only must keys satisfy the contract: **the ordering defined by the comparator must stay stable while elements/keys reside in the collection**.

```java
final class Task {
    int rank;
    final String id;

    Task(String id, int rank) {
        this.id = id;
        this.rank = rank;
    }
}

Comparator<Task> byRank = Comparator.comparingInt(t -> t.rank);
TreeSet<Task> queue = new TreeSet<>(byRank);

Task task = new Task("T1", 10);
queue.add(task);

task.rank = 5; // Mutating the sort key while inside the TreeSet.
```

The sorted tree **does not automatically rebalance to the new value** when an object field changes. Searches, removals, or range queries may produce unexpected results.

Similarly, comparators depending on the **current time**, mutable global state, or mutable configuration can invalidate the ordering used when constructing the tree.

Solution: use immutable sort keys or remove the element from the collection **before** modifying criteria, then re-insert. For priority queues with continuous updates, consider data structures supporting priority updates rather than mutating objects in place inside the collection and expecting order to update automatically.

## 13. Bug Patterns Static Analyzers Commonly Detect

A source/bytecode analyzer can recognize many patterns without proving every logical property. For example:

| Suspicious pattern | Why warn? | What to verify |
| --- | --- | --- |
| Overrides `equals` without overriding `hashCode` | Risk of breaking hash contract | Does the superclass have a compatible implementation? Is identity equality intended? |
| `equals` returns `true` for incompatible types or always `false` | Can break reflexivity/symmetry | Check paths and type contract |
| `equals` uses field A, `hashCode` uses field B | Equal objects may have different hashes | Is there an invariant tying A and B? |
| Comparator returns `a - b` on `int` | Can overflow and invert sign | Is the value range tightly bounded enough? |
| Comparator returns only 0 and 1 | Can break antisymmetry, equating unequal items | Check all a/b cases |
| `compareTo` inconsistent with `equals` | Sorted collections have different semantics from hash collections | Is this an intentional, documented choice or a business bug? |
| Mutable object used as key | Hash/order may change | Are fields used in equality/ordering actually mutated? |
| Record containing an array | Auto-generated equality uses array identity | Does business logic want identity or content comparison? |
| Comparator omits identity-distinguishing field | `TreeSet` may "lose" elements | Is a tie-breaker needed? |
| `equals` is overloaded rather than overridden | `Object.equals(Object)` is still used by collections | Is the signature `equals(Object)` and marked `@Override`? |

### 13.1. An Easily Overlooked Mistake: Overloading `equals`

```java
final class OrderId {
    final String value;

    OrderId(String value) {
        this.value = value;
    }

    public boolean equals(OrderId other) {  // Overloads, does not override.
        return other != null && value.equals(other.value);
    }
}
```

`equals(OrderId)` is a different method from `Object.equals(Object)`. Collections and many object-comparison APIs invoke the inherited `equals(Object)`, so two objects with the same `value` still fail to compare equal.

Fix:

```java
@Override
public boolean equals(Object obj) {
    return obj instanceof OrderId other
            && value.equals(other.value);
}

@Override
public int hashCode() {
    return value.hashCode();
}
```

`@Override` is helpful: if you accidentally write `equals(OrderId)` with `@Override`, `javac` reports an error. Yet `@Override` only verifies a valid override signature, not that the body obeys the five contract properties.

### 13.2. Why Static Analyzers Cannot Decide Every Case

A pattern like `return a.rank - b.rank` is usually worth flagging because it can overflow. Yet if business logic and code ensure `rank` always stays in `[0, 10]`, that subtraction will not overflow; the warning can be a *false positive* if the tool lacks the precondition.

Conversely, an `equals` method calling multiple helpers, using aliases, reflection, or external state can violate symmetry or transitivity in ways **no simple syntactic pattern** can catch. The absence of warnings does not prove the contract holds on all inputs.

## 14. Fixing `equals` and `hashCode` Reliably

### 14.1. Prefer a Clear Value Model

For data types containing only immutable components:

```java
record MoneyKey(String currency, long minorUnits) {}
```

A record auto-generates consistent `equals`/`hashCode` from its components. If `currency` is canonicalized and objects hold no shared mutable contents, this type works well as a key.

Yet a record's use of all components for comparison may be **unsuitable** for entities whose business identity rests solely on `id`. Deciding which fields participate in equality is part of domain modeling.

### 14.2. Hand-Written Class: Same Set of Fields for `equals` and `hashCode`

```java
import java.util.Objects;

final class RateKey {
    private final String currency;
    private final int year;

    RateKey(String currency, int year) {
        this.currency = Objects.requireNonNull(currency);
        this.year = year;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof RateKey other)) {
            return false;
        }
        return year == other.year
                && currency.equals(other.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(currency, year);
    }
}
```

Two equal values share both `currency` and `year`, so `Objects.hash` produces the same hash. `hashCode` is not required to use `Objects.hash`; other hashing approaches can be valid as long as they obey the contract.

### 14.3. Avoid Depending on Volatile or Environmental Data

```java
@Override
public int hashCode() {
    return (int) System.nanoTime(); // Wrong: inconsistent across calls.
}
```

The hash changes even when equality data does not, breaking the contract. Similarly, a comparator depending on randomness or time can return conflicting orders for the same pair.

If random or shifting priority distribution is needed, compute a **static sort key for the processing session** and compare by that key, rather than letting the comparator return random outcomes per call.

## 15. Designing Comparators Aligned with Business Requirements

Ask three questions before writing one:

1. **What criteria determine order?** E.g., creation timestamp, priority, display name.
2. **Which two objects should be treated as the same element in a sorted set/map?** Merely equal priority or truly identical identity?
3. **Can values mutate while stored in the collection?** Ordering must stay stable during use.

### 15.1. Sorting with Tie-Breakers

```java
record WorkItem(String id, int priority, long createdAt) {}

Comparator<WorkItem> byPriorityThenTimeThenId =
        Comparator.comparingInt(WorkItem::priority)
                  .thenComparingLong(WorkItem::createdAt)
                  .thenComparing(WorkItem::id);
```

For this record with non-null `id`, the comparator returns 0 precisely when all three components match, compatible with auto-generated equality. If business logic permits two distinct `WorkItem`s with the same `id` but different `priority`, consistency still rests on **all three components** of the record.

To sort high priority first, one can write:

```java
Comparator<WorkItem> highPriorityFirst =
        Comparator.comparingInt(WorkItem::priority)
                  .reversed()
                  .thenComparing(WorkItem::id)
                  .thenComparingLong(WorkItem::createdAt);
```

Note that `reversed()` reverses only the **preceding comparator portion** under this chaining structure. Verify ordering and tie-breaker requirements in tests rather than guessing.

### 15.2. Nullable Fields Need an Explicit Policy

```java
record Product(String sku, String displayName) {}

Comparator<Product> byDisplayName =
        Comparator.comparing(
                Product::displayName,
                Comparator.nullsLast(String::compareTo)
        ).thenComparing(Product::sku);
```

This example permits `displayName == null`, while `sku` must be non-null for the secondary comparator to work. If `sku` is also nullable, wrap it with an appropriate null-handling comparator. For `TreeSet`, verify whether comparator equivalence aligns with deduplication goals.

### 15.3. A Comparator Is Not a Validator

A contract-compliant comparator does not prove that `price` is valid, emails are normalized, or users are authorized. Do not treat successful collection sorting as evidence that objects satisfy unrelated business contracts.

## 16. Testing Contracts with JUnit

Static analysis detects patterns well, yet **symmetry, transitivity, and hash consistency** can be further checked with tests, especially for critical domain types.

### 16.1. Testing `equals` and `hashCode`

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

class CustomerIdTest {

    record CustomerId(String value) {}

    @Test
    void equalityHashAndSetMembership() {
        CustomerId a = new CustomerId("C-1");
        CustomerId b = new CustomerId("C-1");
        CustomerId c = new CustomerId("C-2");

        assertNotSame(a, b);
        assertEquals(a, a);        // Reflexive
        assertEquals(a, b);
        assertEquals(b, a);        // Symmetric on sample
        assertNotEquals(a, c);
        assertNotEquals(a, null);
        assertEquals(a.hashCode(), b.hashCode());

        Set<CustomerId> values = new HashSet<>();
        values.add(a);
        assertTrue(values.contains(b));
    }
}
```

This test is useful yet **not a proof over all possible values**. Add boundary samples, subclasses (if inheritance is permitted), objects with nullable fields, and mutable states if the class has them.

### 16.2. Testing Comparator Laws on a Finite Sample Set

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Comparator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ComparatorContractTest {

    record Item(String id, int rank) {}

    @Test
    void comparatorLawsOnRepresentativeItems() {
        Comparator<Item> cmp =
                Comparator.comparingInt(Item::rank)
                          .thenComparing(Item::id);

        List<Item> values = List.of(
                new Item("A", Integer.MIN_VALUE),
                new Item("B", 0),
                new Item("C", Integer.MAX_VALUE),
                new Item("A", Integer.MIN_VALUE)
        );

        for (Item a : values) {
            for (Item b : values) {
                int ab = Integer.signum(cmp.compare(a, b));
                int ba = Integer.signum(cmp.compare(b, a));

                assertEquals(-ab, ba);
                assertEquals(a.equals(b), ab == 0);

                for (Item c : values) {
                    int bc = Integer.signum(cmp.compare(b, c));
                    int ac = Integer.signum(cmp.compare(a, c));

                    if (ab > 0 && bc > 0) {
                        assertTrue(ac > 0);
                    }
                    if (ab == 0) {
                        assertEquals(
                                Integer.signum(cmp.compare(a, c)),
                                Integer.signum(cmp.compare(b, c))
                        );
                    }
                }
            }
        }
    }
}
```

**Why use `Integer.signum`?** Because a comparator may return any negative or positive integer, not necessarily -1 or 1. Using `-cmp.compare(a,b)` directly to check antisymmetry can itself overflow when the result is `Integer.MIN_VALUE`.

In large projects, **property-based testing** can generate more boundary values and random combinations. Still, even thousands of samples do not replace a general proof over unbounded data and logic.

### 16.3. Testing Collection Behavior Directly

```java
record Person(String id, int age) {}

Set<Person> byHash = new HashSet<>();
Set<Person> byAge = new TreeSet<>(
        Comparator.comparingInt(Person::age)
);

Person a = new Person("A", 25);
Person b = new Person("B", 25);

byHash.add(a);
byHash.add(b);

byAge.add(a);
byAge.add(b);

assertEquals(2, byHash.size());
assertEquals(1, byAge.size());
```

This test demonstrates the **deliberately constructed difference** between hash equality and comparator equivalence. If business requires both sets to retain 2 people, the second test shows that the comparator must change.

## 17. Reading Static Analyzer Warnings: From Rule to Real Bug Path

A warning like "equals/hashCode inconsistent" typically rests on a risky pattern, yet confidence depends on the code and rule.

### 17.1. A Systematic Triage Approach

1. **Identify the rule** checking `equals`, `hashCode`, `compareTo`, comparators, or collection usage.
2. **Read the actual implementation** (including inherited methods, generated code, records, or Lombok if present).
3. **State the contract** that must hold: value equality, matching hash, ordering, uniqueness.
4. **Construct counterexample pairs or triples**: two equal objects with different hashes, three values breaking transitivity, two keys yielding compare == 0 despite needing distinction.
5. **Identify the collections used**: `HashSet`, `TreeSet`, `HashMap`, `TreeMap`, or just `List.sort`.
6. **Check whether data is mutable**: fields, arrays, collection components, comparator state.
7. **Check value-range assumptions**: can subtraction really overflow? Is ID always non-null?
8. **Fix the root cause or document an evidenced false positive**; suppress narrowly by rule if needed.
9. **Add contract and collection-behavior tests**, re-run the analyzer, and review API impact.
10. **Record rule, tool version, and analysis scope** in CI/PR results.

### 17.2. Distinguishing Three Evidence Levels

| Conclusion level | Example | What to do? |
| --- | --- | --- |
| **Reproducible bug** | `TreeSet` shrinks from 2 to 1 because comparator checks only age, violating requirement to keep 2 people | Fix comparator and add regression test |
| **Potential warning** | Analyzer sees `a - b` without knowing bounds of `a`, `b` | Verify value range; if no safe bound exists, switch to `Integer.compare` |
| **Justified false positive** | Analyzer thinks `hashCode` is missing yet class inherits a consistent implementation used safely | Record contract evidence and suppression rationale if appropriate |

**Caution:** a subclass `equals` implementation can break the superclass's contract even when each method looks valid in isolation; hence "both methods are present" still does not guarantee correctness.

## 18. What a Rule Typically Cannot Prove

Static analysis checks common patterns well, yet several properties are hard to prove automatically for arbitrary Java programs:

- **General symmetry/transitivity** when `equals` traverses multiple calls, graph structures, or external state.
- **Value ranges bounded** via interprocedural validation, causing overflow rules to warn conservatively.
- **Aliasing and mutation** when keys are stored in collections or escape to callbacks or other threads.
- **Proxy/ORM semantics** when classes are proxied, dynamically subclassed, or hold lazy-loaded state.
- **Concurrency:** stateful comparators may change between comparisons; single-threaded analyzers do not examine every interleaving.
- **Generated code:** `equals`/`hashCode` methods may be generated by records, Lombok, or other tools after the inspected phase.
- **Gap between business needs and API contract:** an age comparator is valid for `sort` yet wrong for deduplicating individuals.

Zero warnings does not prove all these relationships hold. Conversely, a false positive from one rule does not render other rules useless.

### 18.1. With JPA/Hibernate Entities, Exercise Extra Caution

An entity may have a database-assigned ID populated after saving, proxy subclasses, lazy fields, or mutable state. If `equals`/`hashCode` relies on an ID changing from null to a value, placing the entity into a `HashSet` **before persisting** can cause issues. Using `getClass()` can be affected by proxies; using `instanceof` with inheritance can create symmetry/transitivity issues.

No single equality recipe fits all entities and ORM strategies. Base your choice on **ID lifecycle, proxies, inheritance structure, framework identity contracts, and business requirements**, rather than mechanically copying an `equals` template from plain Java classes.

## 19. Connections to Quality, Performance, and Security

Equality/ordering flaws are not merely "slightly off sorting":

- **Deduplication:** `TreeSet` drops valid elements because the comparator lacks distinguishing fields.
- **Caching:** `HashMap` misses equivalent keys due to inconsistent hashes, causing cache misses or duplicate entries.
- **Authorization:** if maps for roles, tenants, or sessions use keys with faulty equality, object selection can violate policy; one must analyze the specific data path before calling it a vulnerability.
- **Monetary math:** `BigDecimal` values with different scales compare equal via comparator yet unequal via `equals`, affecting grouping and duplicate checks.
- **Performance:** poorly distributed hashes increase collisions, while inconsistent comparators can cause sorting algorithms to fail or yield unreliable orderings.

A security report should show the **path from input to impact** and feasibility conditions, rather than declaring any flawed equality a directly exploitable vulnerability without evidence.

## 20. Integrating Rules into the IDE, Build, and CI

In the Java ecosystem, tools such as SpotBugs, PMD, SonarJava, or Error Prone may offer rules for equality, hashCode, and comparators. **Rule names, warning codes, sensitivity, and scope vary by tool and version**, so do not assume a given tool always has a specific rule ID or can prove every contract.

### 20.1. IDE

When the IDE reports "equals overrides but hashCode missing" or suspects a comparator:

- Navigate to implementations, superclasses, and places where the class serves as a key.
- Verify whether `equals(Object)` truly overrides rather than overloads.
- Write tests with two equal instances, `Integer.MIN_VALUE/MAX_VALUE` bounds, and the relevant collections.
- If fixing via a record or tie-breaker, assess impact on persisted data, APIs, and system semantics.

### 20.2. Build

Example with Maven:

```bash
mvn -B clean verify
```

This runs only the plugins and goals configured or bound to lifecycle phases; it **does not automatically enable every analyzer**. Bytecode tools require compiled `.class` files. Source-analysis plugins have their own requirements for classpath, JDK, and rule profile.

Similarly with Gradle, a task takes effect only when declared and **actually invoked** in the pipeline.

### 20.3. CI and Prioritization Strategy

A pragmatic policy:

- **Block reproducible bugs** affecting data, lookups, deduplication, or business behavior.
- **Prioritize hash/equals violations on widely used key types** and comparators that can overflow on unbounded inputs.
- **Investigate warnings in domain context** to avoid "fixing" comparators that intentionally group values in `List.sort`.
- **Track suppressions** with explicit reasons, avoiding disabling an entire bug-pattern group over a single false positive.
- **Store evidence in the PR:** rule ID, analyzer version, regression tests, affected methods, and collections.

Do not turn "green CI" into a claim that "all collection contracts are proven valid." CI automates evidence gathering and risk control within the configured scope.

## 21. Self-Check Exercises

### Exercise 1 — Forgetting `hashCode`

```java
class Tag {
    final String name;
    Tag(String name) { this.name = name; }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof Tag other
                && name.equals(other.name);
    }
}
```

**Question:** where is the problem? What symptom can a `HashSet<Tag>` exhibit?

**Answer:** the class overrides `equals` yet retains `Object.hashCode`. Two objects with the same `name` can be equal yet have different hashes, breaking the contract; `HashSet` may fail to deduplicate or fail to locate elements during lookup. Implement `hashCode` based on `name` or use an appropriate immutable value type.

### Exercise 2 — Do Matching Hashes Prove Equality?

Given two objects `a` and `b` with `a.hashCode() == b.hashCode()`.

**Question:** can we conclude `a.equals(b)` is `true`?

**Answer:** no. Collisions are legal; equal hashes do not imply equality. Only the implication `equals ⇒ equal hashCode` is mandatory.

### Exercise 3 — Subtraction in a Comparator

```java
Comparator<Integer> comparator = (a, b) -> a - b;
```

**Question:** for `a = Integer.MAX_VALUE` and `b = -1`, what sign does the result have? How to fix it?

**Answer:** `int` subtraction overflows into a negative number, wrongly ordering `a` before `b`. Use `Integer.compare(a, b)`.

### Exercise 4 — Lost Elements in `TreeSet`

```java
record Person(String id, int age) {}

Set<Person> values = new TreeSet<>(
        Comparator.comparingInt(Person::age)
);
values.add(new Person("A", 20));
values.add(new Person("B", 20));
```

**Question:** what is `values.size()`? If both people must be kept, how should it be fixed?

**Answer:** size is 1 because the comparator returns 0 when ages match. Add a tie-breaker like `thenComparing(Person::id)` if the identity criterion fits and `id` is non-null, or use `HashSet` if deduplicating by `equals`.

### Exercise 5 — `BigDecimal`

```java
BigDecimal a = new BigDecimal("3.0");
BigDecimal b = new BigDecimal("3.00");
```

**Question:** how do `a.compareTo(b)` and `a.equals(b)` differ? What sizes will `HashSet`/`TreeSet` containing both have?

**Answer:** `compareTo` returns 0, `equals` returns false due to different scales. `HashSet` has 2 elements; `TreeSet` with natural ordering has 1. Pick semantics consistent with business logic if using them as keys.

### Exercise 6 — Mutable Keys

A `MutableKey` is inserted into a `HashMap` when `code = "A"`; afterward `code` changes to `"B"`, while both `equals`/`hashCode` use `code`.

**Question:** is the contract of the two methods enough to guarantee the map finds the key?

**Answer:** not enough. The map requires key equality/hash properties to stay **stable while stored in the map**. After mutation, lookup can fail. Use immutable keys or remove before mutation and re-insert under controlled handling.

### Exercise 7 — `record` with an Array

```java
record Blob(byte[] bytes) {}

Blob a = new Blob(new byte[] {1, 2});
Blob b = new Blob(new byte[] {1, 2});
```

**Question:** does `a.equals(b)` return true by default? How do you compare contents?

**Answer:** no, because the array component uses identity equality. For content equality, implement `equals`/`hashCode` using `Arrays.equals`/`Arrays.hashCode` and copy defensively to prevent mutation.

### Exercise 8 — Overloading `equals`

```java
boolean equals(MyClass other) { ... }
```

**Question:** why might collections still use default equality?

**Answer:** this is an overload, not an override of `equals(Object)`. Declare `@Override public boolean equals(Object obj)` with matching logic and a corresponding `hashCode`.

### Exercise 9 — Non-Transitive Comparator

A comparator declares `0 < 1`, `1 < 2`, yet `2 < 0`.

**Question:** which property is violated? Does running sort once without throwing prove validity?

**Answer:** violates transitivity. No; some inputs fail to expose the bug, yet the comparator still fails to define a consistent order. Fix the comparison relation rather than relying on the algorithm not failing on a given run.

### Exercise 10 — Choosing a Collection by Purpose

**Requirement:** a system must (a) retain every transaction with distinct IDs even if they share the same amount; (b) display transactions in ascending order of amount.

**Suggested answer:** use a `List` to keep all transactions, then `sort` by amount (and ID if a deterministic/useful order is needed). If a sorted set collection is needed, the comparator must include a tie-breaker distinguishing transactions that business logic treats as distinct; do not use an amount-only comparator to deduplicate when keeping all equal-amount transactions is required.

### Exercise 11 — False Positive from Input Domain

An analyzer warns that `return a.rank - b.rank` can overflow, yet both ranks are guaranteed to lie in `[0, 10]` by a service-enforced invariant.

**Question:** could the warning be a false positive? Should the old code be kept?

**Answer:** it can be a false positive **if the invariant holds on all relevant paths**. Still, `Integer.compare` usually expresses intent more clearly, is easier to maintain, and avoids relying on hidden bounds; if suppressing, document invariant evidence and scope. Do not equate "suspected false positive" with "proven safe."

### Exercise 12 — Business Contract Matters More Than Silencing Warnings

A program uses `TreeMap<String, Role>` with a case-insensitive comparator for usernames. The comparator rule reports nothing.

**Question:** can we conclude that username policy and authorization are always right?

**Answer:** no. The comparator may satisfy ordering contracts yet violate account-identity policy; two strings differing under `String.equals` collide under the comparator. Specify whether usernames are case-sensitive, align with database, authentication, and authorization, and test colliding cases.

## 22. Pre-Merge Contract Verification Checklist

- [ ] Determined whether type equality is **identity**, **value**, or **business identifier**.
- [ ] `equals(Object)` genuinely overrides rather than overloads; `@Override` applied where appropriate.
- [ ] `equals` preserves **reflexivity, symmetry, transitivity, consistency, and non-nullity**.
- [ ] Equal objects yield the **same `hashCode`**; hash collisions are not confused with equality.
- [ ] Fields participating in equality/hash stay **stable** while the object serves as a key.
- [ ] If containing arrays or mutable collections, equality and defensive copying are handled appropriately.
- [ ] Comparator preserves **antisymmetry, transitivity, and compare==0 rules**, without relying on uncontrolled mutable state.
- [ ] No potentially overflowing `a - b` subtraction used for integer comparison.
- [ ] Determined whether `compare == 0` matches `equals`; if different, **the choice is intentional and documented**.
- [ ] Appropriate collection chosen: hash-based, tree-based, list sort, or priority queue.
- [ ] Tested cases for **two value-equal instances**, **integer boundaries**, **multiple matching fields**, **null**, and **mutation** where relevant.
- [ ] Checked impact on ORM/proxies/records/generated code when used.
- [ ] IDE and CI actually run the relevant rules on the right modules; suppressions carry rationale.
- [ ] Conclusions distinguish **reproducible bugs**, **potential warnings**, **evidenced false positives**, and **insufficient information**.

## 23. Summary

1. `equals` defines equality under Java's contract; `hashCode` must stay consistent with it. **Equal ⇒ same hash**, yet same hash does not ⇒ equal.
2. `HashMap` and `HashSet` rely on hash/equality; mutable keys or overriding `equals` without `hashCode` can break lookups and deduplication.
3. `Comparator` and `Comparable` define ordering, requiring antisymmetry, transitivity, and proper zero handling. **Integer subtraction** for comparison can overflow and invert signs.
4. `TreeSet`/`TreeMap` treat `compare == 0` as equivalent. A valid comparator inconsistent with `equals` can still violate business requirements; `BigDecimal` is the classic example.
5. `record` generates `equals`/`hashCode`, yet does not automatically turn **array** or mutable components into immutable content-equal values.
6. Static analyzers excel at finding **suspicious patterns**, yet do not automatically prove every contract across all objects, call paths, data, and runtimes. Combine domain modeling, unit/property-based tests, and reviews.
7. In the IDE/build/CI, check **which rules ran**, which types are affected, which collections consume the relation, and how far conclusions extend.

When facing a warning about `equals`, `hashCode`, or comparators, do not merely edit until the red squiggle vanishes. Start by asking: **"Which two values count as the same entity, what defines ordering, and how will collections interpret those two relationships?"** Answering these questions fixes the root defect, upholds Java contracts, and prevents silent data corruption.
