# `equals`, `hashCode`, and Value Contracts for Collection Keys

Two Java objects can hold **the exact same business data** yet be **two distinct instances**. When an application uses them as `HashMap` keys, `HashSet` elements, or inputs to `Stream.distinct()`, behavior depends directly on how the data type defines **equality** and **hash codes**.

For instance, two requests refer to customer `C-41` in organization `ACME`. We want them to represent **the same logical key**, regardless of being decoded from two separate JSON payloads into two fresh objects.

~~~java
import java.util.HashMap;
import java.util.Map;

record CustomerKey(String tenantId, String customerId) {}

CustomerKey first  = new CustomerKey("ACME", "C-41");
CustomerKey second = new CustomerKey("ACME", "C-41");

System.out.println(first == second);     // false: two different references
System.out.println(first.equals(second)); // true: identical component values

Map<CustomerKey, String> customers = new HashMap<>();
customers.put(first, "Lan");
System.out.println(customers.get(second)); // Lan
~~~

What makes `get(second)` find the entry is not "the JVM guessing two records look alike," but the `equals` and `hashCode` contract implemented by `record` over its components. Writing a custom class while forgetting or breaking either method can cause **duplicate keys**, failed lookups, or subtle bugs when objects mutate.

This lesson belongs to the **Java Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects to **pure functions, immutable data, value modeling, composition, and side-effect handling**: equality checks must stay stable over immutable data, and collection keys require clearly specified semantics.

After this lesson, you will be able to:

- Distinguish **reference identity (`==`)**, **value equality (`equals`)**, and **ordering (`Comparator`)**.
- Master the rules of `equals`, `hashCode`, and their practical behavior in `HashMap`/`HashSet`.
- Write immutable value classes, use `record`, and recognize when `record` alone **is not safe enough**.
- Avoid traps involving **mutable keys**, arrays, `BigDecimal`, `Double`, inheritance, string normalization, and composite keys.
- Design keys for entities, value objects, caches, grouping, and Stream pipelines.
- Test value contracts with edge cases and properties instead of only a few happy-path examples.

## 1. Three Distinct Questions: Identity, Equality, and Ordering

For two reference values `a`, `b`:

| Question | Java Mechanism | Meaning |
| --- | --- | --- |
| **Are they the exact same object?** | `a == b` | Compares **references**; for primitives, `==` compares primitive values per language rules |
| **Are they equal by the type's contract?** | `a.equals(b)` | Compares by class-defined logic; often value equality |
| **What is their relative order?** | `comparator.compare(a,b)` | Negative / 0 / positive for before / equal in order / after |

~~~java
String a = new String("java");
String b = new String("java");

System.out.println(a == b);      // false: two separate instances
System.out.println(a.equals(b));  // true: strings with same content
~~~

`==` is right when checking **same reference**. Yet for most value objects, applications compare **meaningful content**, independent of allocation site.

Notice:

~~~java
record Point(int x, int y) {}

Point p1 = new Point(2, 3);
Point p2 = new Point(2, 3);

System.out.println(p1 == p2);     // false
System.out.println(p1.equals(p2)); // true
~~~

Even though `p1` and `p2` are distinct objects, `record` automatically defines equality from declared components. This is why Java records often fit **value-based data keys**.

### 1.1. Reference Equality Does Not Imply Immutability

~~~java
StringBuilder builder = new StringBuilder("A");
StringBuilder alias = builder;

System.out.println(builder == alias); // true
builder.append("B");
System.out.println(alias);            // AB
~~~

Two names point to one object; mutating via one is visible via the other. This illustrates why **stable value equality** is easier to reason about than **reference identity paired with mutable state**.

### 1.2. `equals` Does Not Mean "All Attributes Match"

An account key might comprise only `(tenantId, accountId)`; display name or balance **should not** participate in that key's equality if business logic identifies accounts by those two IDs.

~~~text
AccountKey = (tenantId, accountId)       -- logical key
AccountSnapshot = (key, name, balance)   -- state that can evolve
~~~

Choosing which fields participate in `equals` is a **domain modeling decision**, not just clicking IDE code generation.

## 2. The `equals` Contract: Five Foundational Rules

Java's `Object.equals` specifies an **equivalence relation** over non-null references. For non-null `x`, `y`, `z`, the core rules are:

| Rule | Statement | Design Meaning |
| --- | --- | --- |
| **Reflexive** | `x.equals(x) == true` | A value equals itself |
| **Symmetric** | `x.equals(y) == y.equals(x)` | Comparison order does not change the result |
| **Transitive** | If `x == y` via `equals` and `y == z`, then `x == z` | Equivalence classes stay consistent |
| **Consistent** | Repeated checks with unchanged relevant state yield the same result | Equality is not random or erratic |
| **Non-null** | `x.equals(null) == false` | A non-null instance never equals `null` |

In the table's explanations, `x == y` denotes **equal according to `equals`**, not Java's `==` operator.

~~~java
record Key(String code) {}

Key x = new Key("K1");
Key y = new Key("K1");
Key z = new Key("K1");

System.out.println(x.equals(x));    // true
System.out.println(x.equals(y));    // true
System.out.println(y.equals(x));    // true
System.out.println(x.equals(z));    // true
System.out.println(x.equals(null)); // false
~~~

**Consistency does not mean results never change if an object mutates.** `Object.equals`'s contract assumes no information used in comparisons was modified. However, **keys stored in hash collections must stay stable while stored**; mutating fields involved in equality/hashing can break retrieval.

### 2.1. Symmetry Is Not Optional

If `a.equals(b)` is `true` while `b.equals(a)` is `false`, a `HashSet` can produce results dependent on insertion order or lookup direction, because internal code may invoke `equals` from either side. That signals **a broken equivalence relation**.

Treat these rules as **behavioral contracts**, not optional "optimization hints."

## 3. The `hashCode` Contract: Equal Values Must Share Hash Codes

`hashCode()` returns an `int`. Core rules:

1. Within a single execution, repeated `hashCode()` calls on the same object must return the same integer **provided no information used in `equals` has changed**.
2. If `a.equals(b)` is `true`, then **`a.hashCode() == b.hashCode()` is mandatory**.
3. If `a.equals(b)` is `false`, distinct hash codes are **not mandatory**: **hash collisions** are legal.

Notation:

\[
a \equiv b \Longrightarrow h(a)=h(b).
\]

The converse **does not hold**:

\[
h(a)=h(b) \;\not\Longrightarrow\; a\equiv b.
\]

Hash codes are not global IDs and are not guaranteed stable across runs, JVMs, or implementations for arbitrary objects. Some standard classes like `String` specify fixed algorithms, yet **never** treat arbitrary `Object.hashCode()` as a durable business ID or cryptographic hash.

### 3.1. Example: Two Distinct Keys with Identical Hashes

~~~java
record BadDistributionKey(String id) {
    @Override
    public int hashCode() {
        return 1; // Satisfies equality/hash contract, yet distributes poorly.
    }
}

BadDistributionKey a = new BadDistributionKey("A");
BadDistributionKey b = new BadDistributionKey("B");

System.out.println(a.equals(b)); // false
System.out.println(a.hashCode() == b.hashCode()); // true
~~~

`HashSet` still **stores both** because beyond hashing, it checks `equals` within the same lookup bucket. Poor hash distribution simply degrades performance.

**Never** "fix" the contract by giving distinct objects random hashes thinking hashes must be "unique." Hash codes accelerate **lookup**, never replace `equals`.

## 4. `HashMap` and `HashSet` Rely on Both `hashCode` and `equals`

Conceptual model:

~~~text
put(key, value):
    1. Compute key's hashCode.
    2. Locate bucket/region associated with that hash.
    3. Use key equality to check if key already exists.
    4. Insert new entry or overwrite value for equivalent key.

get(queryKey):
    1. Compute queryKey's hashCode.
    2. Locate corresponding bucket/region.
    3. Use equality to locate matching entry.
~~~

This is a **conceptual model**; modern `HashMap` has specific bucket, resizing, and collision-tree details. Callers must not depend on bucket counts or iteration order.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

record ProductKey(String sellerId, String sku) {}

ProductKey first  = new ProductKey("S1", "P100");
ProductKey second = new ProductKey("S1", "P100");

Map<ProductKey, Integer> stock = new HashMap<>();
stock.put(first, 12);

System.out.println(stock.get(second)); // 12
System.out.println(stock.containsKey(second)); // true

Set<ProductKey> keys = new HashSet<>();
System.out.println(keys.add(first));  // true
System.out.println(keys.add(second)); // false: logical key already present
System.out.println(keys.size());      // 1
~~~

`HashSet` deduplicates elements according to `equals`/`hashCode`. `HashMap` maps **logical keys** to values; putting an equivalent key updates the existing entry's value.

### 4.1. Equal Hashes Do Not Mean Equal Keys

~~~java
Set<BadDistributionKey> keys = new HashSet<>();
keys.add(new BadDistributionKey("A"));
keys.add(new BadDistributionKey("B"));

System.out.println(keys.size()); // 2
~~~

Both hashes are `1`, yet `equals` reports they differ. The contract allows this.

### 4.2. Skipping `hashCode` Can Render `equals` Useless

If a class overrides `equals` without overriding `hashCode`, it inherits `Object.hashCode`. Two **`equals`-equal instances** can return **different hashes**, violating the contract.

In `HashMap`, querying with an equivalent instance may look in the wrong bucket and miss the entry. Even pairwise-correct `equals` cannot salvage collection behavior.

**Practical rule:** whenever overriding `equals`, **always** implement a consistent `hashCode` using the exact same fields.

## 5. Broken Example: Overriding Only `equals`

~~~java
final class CustomerIdBroken {
    private final String value;

    CustomerIdBroken(String value) {
        this.value = value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof CustomerIdBroken id
            && value.equals(id.value);
    }

    // Forgot to override hashCode: inherits Object.hashCode.
}
~~~

This can mislead readers:

~~~java
CustomerIdBroken a = new CustomerIdBroken("C-41");
CustomerIdBroken b = new CustomerIdBroken("C-41");

System.out.println(a.equals(b)); // true
// Hashes of a and b may differ: contract violated.
~~~

**Do not write tests asserting two hashes must definitely differ**, as they could collide by coincidence. The bug is **having no contract ensuring equal hashes** when `equals` returns `true`.

### 5.1. The Opposite Mistake: Overriding Only `hashCode`

~~~java
final class CustomerIdAlsoBroken {
    private final String value;
    CustomerIdAlsoBroken(String value) { this.value = value; }

    @Override
    public int hashCode() { return value.hashCode(); }
    // Did not override equals: Object.equals still compares identity.
}
~~~

Two objects with the same `value` share a hash yet **remain unequal under `equals`**. That **does not violate the `hashCode` contract**, since collisions are legal. However, it **fails business requirements** if keys must compare equal by `value`.

Distinguish "violating Java's contract" from "equality design failing domain expectations"—they are two distinct diagnoses.

## 6. Implementing Value Objects with an Immutable Class

In Java 17, when a class manages its own construction, write:

~~~java
import java.util.Objects;

public final class CustomerKey {
    private final String tenantId;
    private final String customerId;

    public CustomerKey(String tenantId, String customerId) {
        this.tenantId = Objects.requireNonNull(tenantId, "tenantId");
        this.customerId = Objects.requireNonNull(customerId, "customerId");
        if (tenantId.isBlank() || customerId.isBlank()) {
            throw new IllegalArgumentException("Key components must be non-blank");
        }
    }

    public String tenantId() {
        return tenantId;
    }

    public String customerId() {
        return customerId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CustomerKey that)) return false;
        return tenantId.equals(that.tenantId)
            && customerId.equals(that.customerId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, customerId);
    }

    @Override
    public String toString() {
        return tenantId + "/" + customerId;
    }
}
~~~

This is a **complete class** suitable for `CustomerKey.java`. Properties:

- `final` prevents subclasses from altering equality semantics.
- Both fields are `private final` and immutable `String`s.
- Constructor rejects `null`/blank inputs per example policy.
- `equals` inspects only **tenant + customer ID**, matching key identity.
- `hashCode` uses **those exact two fields**, so equal keys always share hashes.
- `toString` aids display/diagnostics; **do not substitute it for API schemas or serialization**.

For keys with few fields, `Objects.hash(...)` is readable, though varargs can allocate an array. If profiling proves it is a hot spot, combine hashes manually or optimize appropriately; **do not prematurely optimize without measuring**.

### 6.1. Field Ordering in Hash Functions

There is no requirement to use `Objects.hash` exclusively. Alternative:

~~~java
@Override
public int hashCode() {
    int result = tenantId.hashCode();
    result = 31 * result + customerId.hashCode();
    return result;
}
~~~

This shows an **alternative method** for the class above. As long as `equals`-equal objects have identical field values, they yield identical hash codes. Integer overflow follows standard Java semantics and **does not break the `hashCode` contract**.

Never try to craft **unique** hashes for all field pairs; the output space has only \(2^{32}\) values, so collisions are mathematically unavoidable for large domains.

## 7. `record`: Concise Syntax for Value Models

Java `record` generates constructor, accessors, and `equals`, `hashCode`, and `toString` from record components.

~~~java
record CustomerKey(String tenantId, String customerId) {}
~~~

Equivalent in **value equality** to the longer class above when using the same components. A compact constructor can be added:

~~~java
import java.util.Objects;

record CustomerKey(String tenantId, String customerId) {
    CustomerKey {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(customerId, "customerId");
        if (tenantId.isBlank() || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid customer key");
        }
    }
}
~~~

These two blocks are **alternative definitions**, not to be placed with the same `CustomerKey` name in one package/file as-is.

### 7.1. Why Do Records Fit `HashMap` Keys Well?

~~~java
import java.util.HashMap;
import java.util.Map;

record LineKey(String sku, String warehouse) {}

Map<LineKey, Integer> quantities = new HashMap<>();
quantities.put(new LineKey("P100", "HCM"), 5);
quantities.put(new LineKey("P100", "HN"), 2);

System.out.println(quantities.get(new LineKey("P100", "HCM"))); // 5
~~~

Both components are immutable strings, so equality and hash stay stable when objects cannot mutate normally.

Yet claiming **"records are always deeply immutable"** is false. Records prevent reassigning component fields; a component pointing to an array, list, or mutable object can still change. Next we examine the consequences.

## 8. Mutable Keys: Why `Map.get` Can Fail Even with the Exact Same Object

Suppose a key includes `name` in `equals` and `hashCode`, yet the field is mutable:

~~~java
import java.util.Objects;
import java.util.HashMap;
import java.util.Map;

final class MutableKey {
    String name;

    MutableKey(String name) { this.name = name; }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that
            && Objects.equals(name, that.name);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(name);
    }
}

Map<MutableKey, String> values = new HashMap<>();
MutableKey key = new MutableKey("A");

values.put(key, "stored");
System.out.println(values.get(key)); // stored

key.name = "B"; // Alters both equality and hash of the stored key.

System.out.println(values.get(key));
// May be null: the entry sits under the old hash of "A".
~~~

On insertion, the map placed the entry using the key's state **at that moment**. After mutation, lookup hashes the new state and probes elsewhere. **Holding the same object reference does not guarantee finding the entry.**

Even if `get(key)` occasionally succeeds due to bucket coincidence, the data structure **offers no safety contract** when fields governing equality/hash mutate while the key is stored.

### 8.1. Consequences in `HashSet`

~~~java
import java.util.HashSet;
import java.util.Set;

Set<MutableKey> keys = new HashSet<>();
MutableKey key = new MutableKey("A");
keys.add(key);

key.name = "B";
System.out.println(keys.contains(key)); // May be false.
~~~

This is not a `HashSet` bug; the application violated key stability assumptions.

### 8.2. Better Design

~~~java
record ImmutableKey(String name) {}

Map<ImmutableKey, String> map = new HashMap<>();
ImmutableKey oldKey = new ImmutableKey("A");
map.put(oldKey, "stored");

// If a logical ID changes, construct a new key and update the map intentionally.
String value = map.remove(oldKey);
map.put(new ImmutableKey("B"), value);
~~~

Here the key is replaced **via `remove`/`put`**, without mutating an object residing inside the map. Also verify whether business rules even allow changing an identifier; many IDs **should never change** once assigned.

**Key immutability** is a practical application of FP: keys are reasoned about as unchanging values, keeping `equals`/`hashCode` independent of mutation history.

## 9. `final` Fields and Records Do Not Equal Deep Immutability

Consider a record with an array component:

~~~java
record Packet(byte[] bytes) {}

Packet first = new Packet(new byte[] {1, 2});
Packet second = new Packet(new byte[] {1, 2});

System.out.println(first.equals(second)); // false
~~~

**Why?** Java arrays **do not override `Object.equals` by contents**; two distinct array instances remain unequal under default equality even with identical elements. Records generate equality from components, applying reference equality to arrays.

Additionally:

~~~java
byte[] original = {1, 2};
Packet packet = new Packet(original);

original[0] = 9;
System.out.println(packet.bytes()[0]); // 9
~~~

Records do not automatically clone arrays on creation or return. The component field is `final`, yet **the referenced array's contents remain mutable**.

### 9.1. When Content-Based Array Equality Is Truly Needed

Write a value class with **defensive copies**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class PacketKey {
    private final byte[] bytes;

    public PacketKey(byte[] bytes) {
        this.bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof PacketKey that
            && Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

In this class:

- The constructor **clones** the array so callers cannot mutate internal bytes through the input array.
- The accessor returns **a copy**, hiding the internal array.
- `Arrays.equals` compares byte contents.
- `Arrays.hashCode` computes the hash from the same bytes.

For nested object arrays, `Arrays.deepEquals`/`Arrays.deepHashCode` offer deep semantics; still inspect whether **nested objects** are mutable and need true deep copies.

### 9.2. Unmodifiable Collections Are Not Necessarily Deeply Immutable

~~~java
import java.util.List;

record TagKey(List<String> tags) {
    TagKey {
        tags = List.copyOf(tags);
    }
}
~~~

`List.copyOf` gives a list blocking modification at the list level and rejecting `null` elements. Here elements are immutable `String`s, suitable as a value key if **element order and duplicates** matter.

If the list holds mutable objects, `List.copyOf` **does not deep-clone** each object. Mutating properties used in element `equals`/`hashCode` still destabilizes equality/hashing of the list-holding key.

## 10. Inheritance: The Risk of Breaking `equals` Symmetry

Suppose we add a `color` attribute in a subclass:

~~~java
import java.util.Objects;

class Point {
    final int x, y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Point p
            && x == p.x && y == p.y;
    }

    @Override
    public int hashCode() {
        return Objects.hash(x, y);
    }
}

class ColorPoint extends Point {
    final String color;

    ColorPoint(int x, int y, String color) {
        super(x, y);
        this.color = color;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ColorPoint p
            && super.equals(p)
            && Objects.equals(color, p.color);
    }

    @Override
    public int hashCode() {
        return Objects.hash(x, y, color);
    }
}

Point plain = new Point(1, 2);
ColorPoint red = new ColorPoint(1, 2, "red");

System.out.println(plain.equals(red)); // true
System.out.println(red.equals(plain)); // false
~~~

This breaks **symmetry**: the superclass treats the subclass as a `Point` with matching coordinates, while the subclass demands a `ColorPoint` with matching color.

Worse, both objects also **violate the hash contract** when `plain.equals(red)` is `true` because the subclass hash includes color.

### 10.1. Design Strategies

- **Prefer `final` value objects / `record`s** when inheritance is unneeded and equality covers the whole value.
- If equality requires **exact runtime class matching**, use `getClass()` checks paired with matching fields/class in `hashCode`; trade-off: subclasses with identical fields will not equal superclasses.
- For hierarchies genuinely needing cross-subtype equality, design a unified strategy across the entire hierarchy preserving **symmetry and transitivity** clearly, instead of ad-hoc `instanceof` patches in isolated classes.
- Extending via **composition** instead of subclassing avoids many equality conflicts.

The goal is not "`instanceof` is always wrong" or "`getClass()` is always right." The goal is **a domain type with a consistent equivalence relation**.

## 11. `BigDecimal`: `equals` Differs from `compareTo`

`BigDecimal` is a crucial case because it **tracks both numeric value and scale**. Two numbers can be numerically equal while **unequal under `equals`**:

~~~java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.compareTo(b)); // 0
System.out.println(a.equals(b));    // false
System.out.println(a.scale());      // 1
System.out.println(b.scale());      // 2
~~~

`BigDecimal.equals` checks both value **and scale**. `compareTo` orders by numeric magnitude and returns `0` for representations with different scales.

This affects collections differently:

~~~java
import java.util.HashSet;
import java.util.TreeSet;
import java.util.Set;

Set<BigDecimal> hashSet = new HashSet<>();
hashSet.add(new BigDecimal("2.0"));
hashSet.add(new BigDecimal("2.00"));
System.out.println(hashSet.size()); // 2

Set<BigDecimal> treeSet = new TreeSet<>();
treeSet.add(new BigDecimal("2.0"));
treeSet.add(new BigDecimal("2.00"));
System.out.println(treeSet.size()); // 1
~~~

`HashSet` uses `equals`/`hashCode`; `TreeSet` with natural ordering uses `compareTo == 0`. Each collection follows its own contract consistently.

### 11.1. Choosing an Equality Policy for Monetary Domains

If business rules treat `2.0` and `2.00` as **the same amount**, **normalize** or model money so equality matches intent:

~~~java
import java.math.BigDecimal;

static BigDecimal normalizedNumber(BigDecimal value) {
    return value.stripTrailingZeros();
}
~~~

`stripTrailingZeros()` canonicalizes representations with the same numeric value, though **scale can become negative** for numbers like `100`, and string formatting may emit scientific notation. It does not solve **currency units**, rounding rules, or decimal precision limits on its own.

An alternative when money is tracked in **minor units**:

~~~java
import java.math.BigInteger;
import java.util.Currency;

record MoneyKey(Currency currency, BigInteger minorUnits) {}
~~~

This fits only when the application defines exact **minor units per currency** and decimal-to-integer conversion rules; never blindly multiply every currency by 100. If multiple scales or policies are needed, design a domain-specific money type.

## 12. `Double` and `Float`: `NaN`, Negative Zero, and Precision

For `double`, the **primitive `==` operator** does not behave identically to wrapper `Double.equals`.

~~~java
System.out.println(Double.NaN == Double.NaN); // false
System.out.println(-0.0 == +0.0);             // true

System.out.println(
    Double.valueOf(Double.NaN).equals(Double.valueOf(Double.NaN))
); // true

System.out.println(
    Double.valueOf(-0.0).equals(Double.valueOf(+0.0))
); // false
~~~

`Double.equals` compares canonicalized bit patterns for `NaN` and distinguishes the sign of zero; `Double.hashCode` aligns with those rules. Likewise, `Double.compare` provides a total order separating `-0.0` and `+0.0`.

### 12.1. Why Arbitrary Epsilon Checks Fail in `equals`

A tempting idea:

~~~java
static boolean approximatelyEqual(double a, double b) {
    return Math.abs(a - b) < 0.1;
}
~~~

However:

~~~text
approximatelyEqual(0.00, 0.06) == true
approximatelyEqual(0.06, 0.12) == true
approximatelyEqual(0.00, 0.12) == false
~~~

This violates **transitivity**. Therefore, **never replace `equals` on a collection key with a simple epsilon tolerance check**.

If a domain groups measured values with tolerance, use **explicit quantization/bucketing rules**, or keep `approximatelyEqual` as a separate numeric helper **without claiming it is a key equivalence relation**.

Approximate comparisons also require handling `NaN`, Infinity, very large/small magnitudes, and relative vs. absolute precision—a numerical issue distinct from `equals` contracts.

## 13. Arrays, Nested Objects, and Choosing Equality Depth

Composite data requires asking: **"Equal across which fields and at what depth?"**

| Data | Related Tool | Caveat |
| --- | --- | --- |
| Two `String`s | `String.equals` | Compares UTF-16 code units; does not normalize Unicode or case |
| Two `List`s | `List.equals` | Checks element order and element-wise equality |
| Two `Set`s | `Set.equals` | Checks set membership regardless of order |
| Two `Map`s | `Map.equals` | Checks key/value mappings regardless of iteration order |
| Two primitive arrays | `Arrays.equals` | Compares elements; never use `array.equals(...)` |
| Nested object arrays | `Arrays.deepEquals`/`deepHashCode` | Nested elements must define proper equality |
| Record with array component | Generated component equality | Does not automatically compare array elements |

### 13.1. `List` Compares in Order

~~~java
import java.util.List;

System.out.println(
    List.of("A", "B").equals(List.of("A", "B"))
); // true

System.out.println(
    List.of("A", "B").equals(List.of("B", "A"))
); // false
~~~

If business logic treats two tag lists as **order-insensitive**, `List` is not the most natural equality model. Use an immutable set instead, with clear rules for duplicates and normalization.

### 13.2. `Set` Ignores Order

~~~java
import java.util.Set;

System.out.println(
    Set.of("A", "B").equals(Set.of("B", "A"))
); // true
~~~

Still, **`Set.of` does not make mutable elements inside immutable**. Equality of the entire set still depends on equality of each element.

### 13.3. Cyclic Reference Graphs

For an object graph with reference cycles, naive recursive `equals` causes **infinite recursion**. Not every graph should be compared deeply; equality by **node ID** is often better.

Define value object boundaries clearly: which fields belong to **the value**, and which are merely **entity references**.

## 14. `Comparator` and `TreeSet`/`TreeMap` Use Different Relations from `HashSet`/`HashMap`

A surprising difference:

~~~java
import java.util.HashSet;
import java.util.TreeSet;
import java.util.Set;

Set<String> hashed = new HashSet<>();
hashed.add("Ab");
hashed.add("aB");
System.out.println(hashed.size()); // 2

Set<String> sorted =
    new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
sorted.add("Ab");
sorted.add("aB");
System.out.println(sorted.size()); // 1
~~~

`HashSet` uses `String.equals`, which is case-sensitive. `TreeSet` uses **the supplied comparator**, here treating the two strings as order-equivalent ignoring case.

For sorted collections:

- `compare(a,b) == 0` defines **key equivalence in ordering**.
- That does **not necessarily** match `a.equals(b)`.
- For general `Set`/`Map` contract compatibility, a comparator **should be consistent with `equals`** on the key domain.

### 14.1. A Good `Comparator` Need Not Be Consistent with `equals`

~~~java
record Person(String id, String name) {}

java.util.Comparator<Person> byName =
    java.util.Comparator.comparing(Person::name);
~~~

Two `Person` instances with different IDs and identical names are **unequal by `record.equals`** yet **equal by `byName.compare`**. The comparator is valid for sorting, yet placing it in a `TreeSet` prevents storing **both `Person`s**.

To store **one record per ID** while sorting by name for display, use:

~~~java
java.util.Map<String, Person> byId = new java.util.HashMap<>();
java.util.List<Person> display =
    byId.values().stream()
        .sorted(byName.thenComparing(Person::id))
        .toList();
~~~

Or build comparators over keys designed to reflect the desired equivalence relation.

**Do not conflate** `equals`, `Comparator.compare`, and approximate numeric comparisons; each relation has its own contract.

## 15. `null` and Key Contracts Across `Map` Implementations

`Objects.equals(a,b)` handles `null` safely:

~~~java
import java.util.Objects;

System.out.println(Objects.equals(null, null));  // true
System.out.println(Objects.equals("A", null));   // false
System.out.println(Objects.equals("A", "A"));    // true
~~~

It also supports safe `equals` on nullable fields, provided `hashCode` matches consistently via e.g. `Objects.hashCode(field)`.

Yet each collection has its own `null` policy:

| Collection | Notable `null` Policy |
| --- | --- |
| `HashMap` | Permits one `null` key and `null` values |
| `HashSet` | Permits one `null` element |
| `ConcurrentHashMap` | Forbids `null` keys and `null` values |
| `Map.of`/`Map.copyOf` | Forbids `null` keys and `null` values |
| `Set.of`/`Set.copyOf` | Forbids `null` elements |
| `TreeMap`/`TreeSet` | Null key/element acceptance depends on comparator and API; natural ordering rejects `null` |

**Never assume "because `HashMap` allows `null`, every `Map` does."**

### 15.1. A `null` Value Is Not the Same as "Not Found"

~~~java
import java.util.Map;
import java.util.HashMap;

Map<String, String> map = new HashMap<>();
map.put("A", null);

System.out.println(map.get("A"));       // null
System.out.println(map.get("missing")); // null
System.out.println(map.containsKey("A")); // true
~~~

When a map allows `null` values, `get` returning `null` **cannot** distinguish an absent key from a key mapped to `null`. Use `containsKey` or a clearer API, just as we distinguish **missing value** from **present null**.

In FP architectures, place `Optional`/`Either`/`Result` at API boundaries to express absence explicitly rather than guessing from `null`.

## 16. Entity Equality Differs from Value Object Equality

**Value objects** are normally compared by **meaningful contents**. For example:

~~~java
record Address(String countryCode, String postalCode, String line1) {}
record AccountKey(String tenantId, String accountId) {}
~~~

Two matching `Address` instances represent the same address in the model. Two `AccountKey` instances with identical IDs represent the same logical identifier.

**Entities**, by contrast, have **identity over time**: balance, display name, and status can change while remaining the same business entity.

~~~java
record AccountSnapshot(
    AccountKey key,
    String displayName,
    long balanceCents
) {}
~~~

Two snapshots of the same account at different times can be **unequal under `equals`** if the record compares all components, despite sharing `AccountKey`. That is **not a bug**: snapshot and identity are distinct concepts.

### 16.1. Do Not Automatically Put Mutable Fields Into Entity Equality

If an entity sits in a `HashSet` and its `hashCode` depends on balance, updating the balance breaks lookup. A clean design **separates the stable identity key into its own type**:

~~~java
record AccountId(String tenant, String number) {}

record AccountState(
    AccountId id,
    long balanceCents,
    int version
) {}
~~~

`Map<AccountId, AccountState>` uses an immutable key while state values are replaced with fresh snapshots.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<AccountId, AccountState> states = new HashMap<>();
AccountId key = new AccountId("ACME", "A100");
states.put(key, new AccountState(key, 10_000, 1));

states.put(key, new AccountState(key, 12_000, 2));
~~~

Here **identity** is `AccountId`, and **state** is `AccountState`. Replacing the snapshot never alters the key's hash.

### 16.2. Post-Insert Generated IDs Cause Lifecycle Issues

In ORMs or persistence frameworks, an entity may **lack a database ID before initial persist**. If `equals`/`hashCode` uses an ID that transitions from `null` to a real value, storing the entity in a hash collection before persisting changes its hash upon persist.

Possible strategies:

- Assign a **stable ID at construction** when the domain permits.
- Use only an **immutable key/DTO** with an already-assigned stable ID inside maps/sets.
- Follow framework-recommended equality guidelines when proxies and persistence lifecycles apply.
- Avoid using mutable or ID-less entities as hash keys without understanding the exact contract.

**There is no universal `equals` formula safe for all ORM entities.** The strategy depends on ID generation timing, proxies, inheritance, transactions, and domain identity semantics.

## 17. Key Normalization: Visually Identical Text May Not Be Equal

Java's `String.equals` compares UTF-16 code units without performing **Unicode normalization**, case folding, or whitespace trimming.

Two Unicode representations can look identical while having different code points, so never assume they are `equals` without normalization.

~~~java
import java.text.Normalizer;

String composed = "\u00E9";   // "é" as a single code point
String decomposed = "e\u0301"; // "e" + combining accent

System.out.println(composed.equals(decomposed)); // false

String a = Normalizer.normalize(composed, Normalizer.Form.NFC);
String b = Normalizer.normalize(decomposed, Normalizer.Form.NFC);
System.out.println(a.equals(b)); // true
~~~

If the domain treats both representations as **the same key**, normalize before constructing the value object:

~~~java
import java.text.Normalizer;
import java.util.Objects;

record NormalizedLabel(String value) {
    NormalizedLabel {
        Objects.requireNonNull(value, "value");
        value = Normalizer.normalize(value, Normalizer.Form.NFC);
    }
}
~~~

### 17.1. Case-Insensitive Comparison Must Be Part of the Domain Contract

~~~java
import java.util.Locale;

String canonical = rawInput.toLowerCase(Locale.ROOT);
~~~

`Locale.ROOT` works well for locale-independent technical keys, yet **does not guarantee culturally appropriate identity rules across every language and domain**. Usernames, person names, slugs, product SKUs, and emails each have distinct canonicalization rules.

When keys carry security significance, define allowed rules strictly and avoid normalization that merges distinct accounts/identifiers unintentionally.

### 17.2. Value Keys Should Be Built via Validating Constructors/Factories

~~~java
record TenantKey(String value) {
    TenantKey {
        if (value == null || !value.matches("[A-Z0-9]{2,12}")) {
            throw new IllegalArgumentException("Invalid tenant key");
        }
    }
}
~~~

When only one canonical form is allowed, two objects for the same ID have stable equality/hash. This turns a business constraint into **a data-type invariant**, instead of re-trimming and re-casing on every lookup.

## 18. Composite Keys: Prefer Records Over Ad-Hoc String Concatenation

Suppose a warehouse needs key `(country, orderNumber)`. An error-prone shortcut is string concatenation:

~~~java
String badKey = country + ":" + orderNumber;
~~~

If components can contain the delimiter, two distinct pairs **produce identical strings**:

~~~text
("A:B", "C") -> "A:B:C"
("A", "B:C") -> "A:B:C"
~~~

Solution:

~~~java
record OrderKey(String country, String orderNumber) {}

OrderKey first  = new OrderKey("A:B", "C");
OrderKey second = new OrderKey("A", "B:C");

System.out.println(first.equals(second)); // false
~~~

Records compare each component and generate hashes accordingly, immune to concatenation ambiguity or delimiters.

### 18.1. When a Key Must Be Serialized as Text

Design an explicit escaping/length-prefixed schema or structured JSON/Protocol Buffers fields. Never treat `record.toString()` as a durable storage format; it is a diagnostic representation, not a versioned serialization contract.

### 18.2. Using Composite Keys in `Map`

~~~java
import java.util.Map;
import java.util.HashMap;

record OrderLineKey(String orderId, String productSku) {}

Map<OrderLineKey, Long> quantities = new HashMap<>();
quantities.put(new OrderLineKey("O1", "P1"), 3L);
quantities.put(new OrderLineKey("O1", "P2"), 5L);

System.out.println(
    quantities.get(new OrderLineKey("O1", "P1"))
); // 3
~~~

No ad-hoc delimiter string is needed; domain components stay explicit.

## 19. Stream `distinct`, `groupingBy`, and `toMap` All Rely on Key Equality

Equality contracts matter beyond direct `HashMap` calls. Many Java Functional Programming pipelines rely on them **indirectly**.

### 19.1. `distinct`: Deduplicates Using `equals`

~~~java
import java.util.List;

record Item(String sku, String warehouse) {}

List<Item> items = List.of(
    new Item("P1", "HCM"),
    new Item("P1", "HCM"),
    new Item("P1", "HN")
);

List<Item> unique = items.stream().distinct().toList();
System.out.println(unique.size()); // 2
~~~

`Stream.distinct` uses **element equality**, not memory address or display formatting. On ordered streams, it preserves the first encountered element per equivalence class; on unordered streams, first-element stability does not apply.

### 19.2. `groupingBy`: Group Keys Must Have Valid Semantics

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Purchase(String tenant, String sku, long cents) {}
record GroupKey(String tenant, String sku) {}

List<Purchase> purchases = List.of(
    new Purchase("ACME", "P1", 100),
    new Purchase("ACME", "P1", 200),
    new Purchase("BETA", "P1", 300)
);

Map<GroupKey, Long> revenue = purchases.stream()
    .collect(Collectors.groupingBy(
        p -> new GroupKey(p.tenant(), p.sku()),
        Collectors.summingLong(Purchase::cents)
    ));

System.out.println(revenue.get(new GroupKey("ACME", "P1")));
// 300
~~~

`GroupKey` is an immutable record. If replaced by a class overriding `equals` without `hashCode`, grouping can fail to merge equivalent items.

**Note:** `Collectors.summingLong` and standard Java `long` addition can overflow if totals exceed range. For real money, constrain inputs or use overflow-checked aggregation and proper currency units. Correct `equals`/`hashCode` **does not guarantee overflow-free arithmetic**.

### 19.3. How Does `toMap` Handle Duplicate Keys?

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Product(String sku, String name) {}

List<Product> products = List.of(
    new Product("P1", "Pen A"),
    new Product("P1", "Pen B")
);

// Throws IllegalStateException because key "P1" is duplicated:
// Map<String, String> names = products.stream()
//     .collect(Collectors.toMap(Product::sku, Product::name));
~~~

When business logic allows duplicates, supply a **merge function**:

~~~java
Map<String, String> names = products.stream()
    .collect(Collectors.toMap(
        Product::sku,
        Product::name,
        (first, second) -> first
    ));
~~~

This keeps the first encountered name in the chosen sequential order; do not apply `(first, second) -> first` blindly in parallel pipelines or on unordered sources when deterministic output is required.

**Important:** whether `toMap` treats two keys as duplicates depends on the key type's **equality/hash**, not only display strings.

## 20. `HashMap`, `LinkedHashMap`, `ConcurrentHashMap`, and `IdentityHashMap`

Similarly named collections differ in **iteration order, concurrency, and key comparison**.

| Type | Keys Compared By | Usage Characteristics |
| --- | --- | --- |
| `HashMap<K,V>` | `equals`/`hashCode` | Hash lookup; **no iteration order guarantee** |
| `LinkedHashMap<K,V>` | `equals`/`hashCode` | Linked iteration order, insertion order by default |
| `ConcurrentHashMap<K,V>` | `equals`/`hashCode` | Supports concurrent operations; **forbids null keys/values** |
| `IdentityHashMap<K,V>` | **Reference identity (`==`)** | Special-purpose physical instance tracking, not value equality |
| `TreeMap<K,V>` | `Comparator` or natural ordering | Ordered by comparison; keys equivalent when `compare == 0` |

`IdentityHashMap` example:

~~~java
import java.util.IdentityHashMap;
import java.util.Map;

record Key(String value) {}

Map<Key, Integer> identityMap = new IdentityHashMap<>();
identityMap.put(new Key("A"), 1);
identityMap.put(new Key("A"), 2);

System.out.println(identityMap.size()); // 2
~~~

Both records are **`equals`-equal** yet distinct **instances**, so `IdentityHashMap` treats them as two keys. This specialized structure fits tasks like tracking object graphs by identity; **never** substitute it for `HashMap` on business keys.

### 20.1. Correct Keys Do Not Guarantee Thread Safety

Standard `HashMap` **is not safe for concurrent writes without external synchronization**. An immutable record key keeps equality stable without turning `HashMap` into a concurrent collection.

With `ConcurrentHashMap`, understand the semantics of `compute`, `merge`, operation atomicity, and the risk of side-effecting callbacks. Never assume a mapping callback is pure or invoked at most once under contention.

### 20.2. Hash Codes Are Not a Security Mechanism

`Object.hashCode`/`String.hashCode` **are not cryptographic hashes** and are unsuitable as signatures, authentication tokens, secrets, or tamper-proof fingerprints.

When large volumes of keys are controlled by untrusted users, resource limits and collision-flooding protections may be needed; a valid value-object hash **does not solve security or DoS concerns automatically**.

## 21. Case Study: Aggregating Order Lines by Value Key

Suppose a warehouse receives lines `(sku, warehouse, quantity)`. Business logic aggregates quantities with **the same SKU and warehouse**, returning a new list **without modifying the input**.

Self-contained Java 17 example:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class AggregateOrderLines {

    record Line(String sku, String warehouse, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(warehouse, "warehouse");
            if (sku.isBlank() || warehouse.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }

    record LineKey(String sku, String warehouse) {}

    static List<Line> aggregate(List<Line> input) {
        Objects.requireNonNull(input, "input");
        Map<LineKey, Integer> totals = new LinkedHashMap<>();

        for (Line line : input) {
            LineKey key = new LineKey(line.sku(), line.warehouse());
            totals.merge(
                key,
                line.quantity(),
                (oldValue, newValue) -> Math.addExact(oldValue, newValue)
            );
        }

        return totals.entrySet().stream()
            .map(entry -> new Line(
                entry.getKey().sku(),
                entry.getKey().warehouse(),
                entry.getValue()
            ))
            .toList();
    }

    public static void main(String[] args) {
        List<Line> before = List.of(
            new Line("P1", "HCM", 2),
            new Line("P2", "HN", 5),
            new Line("P1", "HCM", 3),
            new Line("P1", "HN", 4)
        );

        List<Line> after = aggregate(before);
        after.forEach(System.out::println);

        System.out.println("Input size: " + before.size()); // 4
        System.out.println("Output size: " + after.size()); // 3
    }
}
~~~

Output in first-seen key order:

~~~text
Line[sku=P1, warehouse=HCM, quantity=5]
Line[sku=P2, warehouse=HN, quantity=5]
Line[sku=P1, warehouse=HN, quantity=4]
Input size: 4
Output size: 3
~~~

Notable points:

1. **`LineKey` includes only grouping identity fields**, excluding `quantity`; if `quantity` were in the key, matching SKU/warehouse lines with different quantities would not merge.
2. `record` supplies equality/hashing from `sku` and `warehouse`, both immutable `String`s.
3. `LinkedHashMap` preserves **first-insertion key order**, keeping output deterministic in input encounter order.
4. `Math.addExact` detects `int` overflow via exception rather than producing corrupt sums; production APIs can map that failure to a typed `Result`.
5. `aggregate` uses a **local mutable map**, yet does not mutate input, never leaks the map, and performs no I/O. It can be treated as **observationally pure** over its defined immutable value inputs.
6. `.toList()` returns a structurally unmodifiable list; each element is a record of strings and primitives with stable value semantics.

### 21.1. Does Functional Programming Forbid All Local Mutable Variables?

No. **Referential transparency** concerns a function's observable behavior: identical inputs produce identical outputs with no external mutation. Using a local unshared builder can be an observationally pure, memory-efficient implementation detail.

By contrast, if `aggregate` mutated a global `Map` or a caller-supplied object, results would depend on call history and become harder to test.

**FP design is not "no `=` signs or no `for` loops"; it is clear data modeling, composition laws, and explicit effect control.**

## 22. Testing `equals` and `hashCode` Against Contracts

Testing a value object requires more than `assertEquals(new Key("A"), new Key("A"))`. Verify **the contract**.

### 22.1. JUnit Jupiter Example

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.HashMap;
import java.util.Map;

class CustomerKeyTest {
    record Key(String tenant, String customer) {}

    @Test
    void satisfiesEqualityAndHashContract() {
        Key a = new Key("ACME", "C-41");
        Key b = new Key("ACME", "C-41");
        Key c = new Key("ACME", "C-41");
        Key other = new Key("ACME", "C-42");

        // Reflexive / non-null
        assertEquals(a, a);
        assertNotEquals(a, null);

        // Symmetric
        assertEquals(a, b);
        assertEquals(b, a);

        // Transitive
        assertEquals(b, c);
        assertEquals(a, c);

        // Equal values must have equal hash codes
        assertEquals(a.hashCode(), b.hashCode());

        // Not every key is equal
        assertNotEquals(a, other);

        Map<Key, String> map = new HashMap<>();
        map.put(a, "Lan");
        assertEquals("Lan", map.get(b));
    }
}
~~~

This snippet requires JUnit Jupiter in the project. Assertions above verify **sample values**, not a general proof.

### 22.2. Property-Based Testing

For inputs `x`, `y`, `z` drawn from the **valid domain**:

~~~text
reflexive:
  x.equals(x) == true

symmetric:
  x.equals(y) == y.equals(x)

transitive:
  if x.equals(y) and y.equals(z) then x.equals(z)

hash consistency:
  if x.equals(y) then x.hashCode() == y.hashCode()

null:
  x.equals(null) == false

stability:
  repeated comparisons on unchanged data yield identical results
~~~

In property-based tests, specifically generate **distinct-reference objects with identical component values**, near-identical objects (differing in one field), boundary cases, and invalid inputs if constructors validate.

### 22.3. Testing Real Collection Behavior

Beyond direct method calls:

- `HashSet.add` with two equivalent keys increases size only once.
- `HashMap.put`/`get` succeeds using **a distinct instance with equal value**.
- Mutable keys do not change hashes while stored.
- `TreeSet`/`TreeMap` are tested **separately** against their comparator when used.
- When key schemas normalize inputs, equivalent raw forms produce the same **canonical key**.

Never write tests asserting **two unequal objects must have different hashes**; Java makes no such promise.

## 23. Common Misconceptions and Bug Signs

| Misconception | Accurate Explanation |
| --- | --- |
| "Two objects with different references cannot be equal." | `equals` expresses **value equality** independent of `==`. |
| "Overriding `equals` alone is enough for `HashMap`." | A consistent `hashCode` is mandatory. |
| "Two unequal objects must have distinct hashes." | **Collisions are legal**; only equal objects must share hashes. |
| "`hashCode` is an ID for the data." | It is an `int` lookup hash, neither unique nor durable. |
| "Equal hashes guarantee equal keys." | `equals` is still required to distinguish collisions. |
| "Mutating a key field after `put` is harmless." | Breaks `get`, `contains`, `remove`, or causes erratic behavior. |
| "`final` fields mean nested objects cannot change." | `final` prevents reassigning the field reference, not deep freezing. |
| "Records compare arrays by content." | Generated record equality delegates to component equality, which for arrays is reference identity. |
| "`Objects.hash` fixes all equality bugs." | You need **the exact same fields** and **sound equality rules**; hashing never replaces business logic. |
| "Using epsilon in `equals` for `Double` is safe." | Approximate equality is generally **not transitive**, invalid as an equivalence relation. |
| "`BigDecimal.compareTo == 0` implies `BigDecimal.equals == true`." | Different scales can yield `equals == false`. |
| "`TreeSet` uses `equals` just like `HashSet`." | `TreeSet` relies on `Comparator`/`Comparable` returning `0`. |
| "`String.equals` recognizes Unicode equivalence." | Normalization/canonicalization policy is needed if required by the domain. |
| "Entity equality must check every mutable field." | Entity identity can be separated from state; stable keys are usually cleaner. |
| "`List.copyOf` makes all child objects immutable." | It does not deep-copy nested elements. |
| "`ConcurrentHashMap` fixes keys whose hashes change." | Concurrent maps still require stable key equality and hashing. |
| "Functional programming forbids local mutable maps." | What matters is **observable effects and shared data**. |

## 24. Practice Exercises with Solutions

### Exercise 1 — Identity and Value

~~~java
record Key(String value) {}

Key a = new Key("K1");
Key b = new Key("K1");
~~~

**Question:** What are `a == b`, `a.equals(b)`, and `a.hashCode() == b.hashCode()`?

**Solution:** `false`, `true`, `true`. Both records are distinct instances with equal components. Equal objects must have equal hashes.

### Exercise 2 — Overriding Only `equals`

A class overrides `equals` to compare `code` without overriding `hashCode`. Why might `HashMap.get(new Key("A"))` miss an entry stored with another `Key("A")`?

**Solution:** Two `equals`-equal objects can have different hashes via inherited `Object.hashCode`. The map hashes to locate buckets, so violating the contract causes lookups to fail. Override `hashCode` using the same `code`.

### Exercise 3 — Hash Collisions

Two objects `a`, `b` have `hashCode() == 1` yet `a.equals(b) == false`. Can both reside in the same `HashSet`?

**Solution:** Yes. Hash collisions are legal; the set distinguishes them via `equals`. However, heavy collisions hurt performance.

### Exercise 4 — Mutable Keys

A key with `name = "A"` is put into a `HashMap`, then mutated to `"B"`. Why can `get` fail even when passing that exact reference?

**Solution:** The entry sits under the old hash, while lookup hashes the new state. Maps do not relocate entries when key fields mutate. Use immutable keys or controlled remove/reinsert.

### Exercise 5 — Records with Arrays

~~~java
record Bytes(byte[] data) {}

Bytes x = new Bytes(new byte[] {1, 2});
Bytes y = new Bytes(new byte[] {1, 2});
~~~

**Question:** Is `x.equals(y)` `true`?

**Solution:** No. Both components are distinct array references; Java arrays do not provide content-based `equals`. For byte-sequence equality, write a class using `Arrays.equals`/`Arrays.hashCode` with defensive copies, or another suitable immutable model.

### Exercise 6 — `BigDecimal`

Compare `new BigDecimal("4.0")` and `new BigDecimal("4.00")` under `equals`, `compareTo`, `HashSet`, and `TreeSet`.

**Solution:** `equals` is `false`; `compareTo` returns `0`. `HashSet` keeps both, whereas `TreeSet` with natural ordering treats them as one ordering key. If business logic treats them as the same amount, define canonical normalization or a `Money` value object with explicit scale/currency.

### Exercise 7 — Choosing Identity for Entities

A system stores accounts with `id`, `displayName`, and `balance`. Should all three fields form the map key?

**Hint:** Generally no. `displayName` and `balance` can change, making keys unstable. An immutable `AccountId` key paired with an evolving `AccountState` value is cleaner.

### Exercise 8 — Distinguishing `TreeSet` and `HashSet`

~~~java
Set<String> a = new HashSet<>();
Set<String> b = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

a.add("Ab"); a.add("aB");
b.add("Ab"); b.add("aB");
~~~

**Answer:** `a.size() == 2`, `b.size() == 1`. `String.equals` is case-sensitive; `TreeSet`'s comparator is case-insensitive.

### Exercise 9 — Is Epsilon Valid for `equals`?

A class considers two numbers equal if their difference is `< 0.1`. Prove which rule it violates.

**Solution:** `0.00` is within `0.1` of `0.06`; `0.06` is within `0.1` of `0.12`; yet `0.00` is not within `< 0.1` of `0.12`. It breaks **transitivity**, making it invalid for hash-key `equals`.

### Exercise 10 — Designing Composite Keys

Two fields `country` and `code` can contain `:`. Should you build keys via `country + ":" + code`?

**Solution:** Risky due to collisions across distinct pairs. Use `record Key(String country, String code) {}` or an explicitly escaped/structured encoding.

### Exercise 11 — `groupingBy` Pipeline

Each sales line has `tenant`, `sku`, and `amount`. Propose a key to sum by **tenant + sku** without merging different tenants sharing an SKU.

**Solution:**

~~~java
record GroupKey(String tenant, String sku) {}

Map<GroupKey, Long> totals = sales.stream()
    .collect(java.util.stream.Collectors.groupingBy(
        s -> new GroupKey(s.tenant(), s.sku()),
        java.util.stream.Collectors.summingLong(Sale::amount)
    ));
~~~

This illustrates the pattern assuming application-defined `Sale` and `sales`. Consider `long` overflow limits and real data grouping rules.

### Exercise 12 — Choosing a Test Suite

To test `equals`/`hashCode` on `CustomerKey`, which cases matter?

**Hint:** reflexive, symmetric, transitive, non-null, equal-field instances share hashes, keys differing in one field are unequal, `HashMap` lookup via another equal instance succeeds, keys remain unmutated while stored, and input normalization if contracted.

## 25. Checklist Before Using an Object as a Key

1. **What does the key represent?** Entity identity, value-object content, or grouping criteria?
2. **Which fields define equality?** Did mutable state, display labels, or auxiliary fields sneak into the key?
3. **Does `equals` obey all five rules?** Especially symmetry and transitivity if inheritance is involved.
4. **Does `hashCode` use the same information as `equals`?** Equal keys must have equal hashes.
5. **Are collisions understood?** Never demand unique hashes or use `hashCode` as an ID.
6. **Is the key immutable while stored in a map/set?** Including nested objects, arrays, lists, or ORM fields?
7. **Does a record have mutable components?** Are defensive copies and custom deep equality needed?
8. **Do numeric types have special equality quirks?** `BigDecimal` scale; `Double` `NaN`/signed zero; approximate checks?
9. **Do strings have a canonicalization policy?** Unicode normalization, case folding, whitespace, technical identifiers?
10. **Hash collection or sorted collection?** `HashMap`/`HashSet` use `equals`/hash; `TreeMap`/`TreeSet` use `compare == 0`.
11. **Does the collection have special `null` or concurrency rules?** E.g., `ConcurrentHashMap`, `Map.of`, `IdentityHashMap`?
12. **Which keys do `distinct`, `groupingBy`, and `toMap` use?** Are duplicate and overflow policies defined?
13. **Have you tested laws and boundary cases?** Distinct instances with equal values, mutation attempts, arrays, and `BigDecimal`?
14. **Are you expecting promises `hashCode` never makes?** Never use it as a durable key, cryptographic hash, or global ID.

**`equals` defines when two values represent the same logical value; `hashCode` enables hash structures to locate that value efficiently.** Both mechanisms work reliably only when they obey their shared contracts and **inputs to equality/hashing stay stable while the object serves as a key**. In modern Java, `record`, immutable classes, typed composite keys, and separating **entity identity** from **mutable state** make this design much simpler. From a Functional Programming perspective, this directly applies value-oriented thinking: **same data, same meaning**, independent of allocation history or hidden mutations, while keeping clear boundaries among data structures, pure transformations, and application side effects.
