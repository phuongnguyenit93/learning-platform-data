# The `equals`, `hashCode`, and `toString` Contracts in Java 27

When working with classes and objects in **Java 27**, three methods inherited from `java.lang.Object` govern very practical behaviors:

- `equals(Object)` indicates whether two objects are considered **equal** according to the data type's rules.
- `hashCode()` supplies a hash value consistent with the equality rule, allowing structures like `HashMap` and `HashSet` to operate properly.
- `toString()` returns a textual representation of the object so readers can understand its state.

All three methods can be overridden (*override*). However, they are not three independent operations: **changing the definition of equality usually entails changing how the hash code is computed**. The string produced by `toString()` is meant for observation, not implicitly as an identifier key or a data persistence format.

This lesson focuses on the contracts still applicable in Java SE 27, along with modern implementations for regular classes and `record` types.

## 1. Distinguishing the same object from two objects with equal values

For two variables referencing objects, the `==` operator checks **reference identity**: whether both variables refer to the exact same object. Meanwhile, `equals` can express **value equality**, depending on how the class implements it.

```java
String a = new String("java");
String b = new String("java");

System.out.println(a == b);      // false: two distinct String objects
System.out.println(a.equals(b)); // true: identical character sequence
```

`String` overrides `equals` to compare content. Conversely, `Object.equals` by default returns `true` only when two references point to the exact same object, equivalent to `==` for two non-`null` references.

```java
Object first = new Object();
Object second = new Object();

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // false
System.out.println(first.equals(first));  // true
```

There is no rule that *every class needs value-based comparison*. For instance, an object representing a session, connection, or entity with its own lifecycle and identity may need to preserve identity semantics. For an immutable value such as an address code, coordinate, or business key, value-based comparison is usually more fitting.

| Comparison | For Java objects | Question answered |
| --- | --- | --- |
| `a == b` | Reference comparison (when `a` and `b` have reference types) | Is it the exact same object? |
| `a.equals(b)` | Calls `a`'s method | Are they considered equal according to `a`'s type? |
| `Objects.equals(a, b)` | Null-safe comparison | Are the two values equal, even when one or both are `null`? |

For primitive types like `int`, `==` compares values; primitive types do not have an `equals` method.

## 2. The `equals(Object)` contract

The method to override has the signature:

```java
@Override
public boolean equals(Object other) {
    // Return true or false according to the class's equality rule.
}
```

According to the Java 27 `Object.equals` specification, an equivalence relation on non-`null` references must satisfy five rules:

| Rule | Expression or condition | Meaning |
| --- | --- | --- |
| **Reflexive** | `x.equals(x) == true` | An object must equal itself. |
| **Symmetric** | `x.equals(y) == y.equals(x)` | Reversing the comparison order does not change the result. |
| **Transitive** | If `x` equals `y` and `y` equals `z`, then `x` equals `z` | No contradictory "equality" groupings. |
| **Consistent** | Repeated comparisons yield the same result if the compared data has not changed | Does not arbitrarily change results based on time, call count, or external state. |
| **With `null`** | `x.equals(null) == false` when `x != null` | A non-null object never equals `null`. |

For example, if two objects `CustomerKey("VN", "C101")` and `CustomerKey("VN", "C101")` are treated as the same key, equality must hold in both directions and continue to hold when the key components do not change.

### 2.1. Determining which fields define equality

Define `equals` based on **business semantics**, not simply on "comparing every field".

Suppose customer codes can overlap across two data regions. An identifier key needs both `tenantId` and `customerId`:

```text
CustomerKey(tenantId = "north", customerId = "C101")
CustomerKey(tenantId = "south", customerId = "C101")
```

These two values are **different**, even though `customerId` is the same. Conversely, auxiliary attributes such as last lookup timestamp or access count should not participate in `equals` if they do not belong to logical identity.

A helpful design question: "If `equals` returns `true` for two objects, in what situations can the application substitute one object for the other?" The answer should align with the domain semantics.

### 2.2. Overriding the exact signature, avoiding accidental overloading

The following **does not override** `Object.equals`:

```java
// Wrong if intending to override Object's method.
public boolean equals(CustomerKey other) {
    // ...
}
```

This is an *overload*. Calls through a reference of type `Object` or through frameworks/collections may still invoke the default `equals(Object)`.

Use the exact signature `public boolean equals(Object other)` and annotate with `@Override`. If the signature is wrong, the compiler will report an error rather than silently creating an unintended overload.

## 3. The `hashCode()` contract and its relationship with `equals`

The `hashCode()` method has the signature:

```java
@Override
public int hashCode() {
    // Compute a hash code corresponding to the data used in equals.
}
```

According to the `Object.hashCode` specification, three key principles are:

1. Calling it multiple times on the same object during a single execution must return the same integer, **provided no information used in `equals` has changed**.
2. **If `a.equals(b)` is true, then `a.hashCode() == b.hashCode()` must be true.**
3. If `a.equals(b)` is false, the two hash codes **may still be identical**. This is called a *hash collision*; it does not violate the contract.

The mandatory condition can be summarized concisely:

```text
a.equals(b) == true   =>   a.hashCode() == b.hashCode()

a.hashCode() == b.hashCode()   DOES NOT imply   a.equals(b) == true
```

A hash code is a 32-bit `int`, not a unique identifier key, sequence number, memory address, cryptographic signature, or security value. Nor does the contract **require** hash codes to remain identical across separate JVM runs.

### 3.1. Why do `HashMap` and `HashSet` need both?

Conceptually, when inserting or looking up a key, a hash structure uses `hashCode` to select a candidate search bucket and uses equality to confirm the matching key. Internal algorithm details depend on the implementation, yet the design consequence is:

- Two equal keys returning **different hash codes** may be looked up in different locations, causing `get` or `contains` to miss the expected value.
- Two unequal keys sharing the **same hash code** are still valid. The collection must resolve collisions and continue distinguishing them via equality.
- Choosing a well-distributed hash computation improves performance; however, performance must never come at the cost of violating equality rules.

Therefore, for a class using value equality, implement `equals` and `hashCode` **together**, based on the exact same set of fields. Overriding only `equals` while keeping the default `Object.hashCode` is a common mistake.

## 4. The `toString()` contract

`toString()` returns a representation of an object as a `String`:

```java
@Override
public String toString() {
    return "CustomerKey[tenantId=" + tenantId + ", customerId=" + customerId + "]";
}
```

Java 27 documentation requires a contract-compliant `toString` implementation to return a **non-`null` value**. The string should be concise and contain enough information for readers to recognize key state.

By default, `Object.toString()` produces a format similar to:

```text
com.example.CustomerKey@7a46a697
```

It combines the class name, an `@` sign, and the hexadecimal representation of the hash code from `hashCode()`. The part after `@` **is not necessarily a memory address**. If you only need an identity-based string for diagnostics, modern Java also provides `Objects.toIdentityString(object)`, which does not invoke overridden methods on the object.

The string generated by `toString` is not guaranteed to keep the same format across class versions or JVM runs. Therefore:

- Use it for logging, debugging, and technical display when the information is safe to show.
- Do not use it as a durable database key, schema-bound API message, or formal serialization format.
- Do not leak passwords, access tokens, API keys, sensitive identifiers, or private data merely for debugging convenience.
- Avoid side effects, network/DB queries, overly expensive processing, and infinite recursion when two objects reference each other cyclically.

**`toString` does not directly participate in the `equals` and `hashCode` contract for regular classes.** Two equal objects may have different string representations if a class includes diagnostic information in `toString`. However, for *records*, the specification adds specific expectations covered in a later section.

## 5. Complete example: an immutable value key class

Consider `CustomerKey` as a customer identifier key within a tenant. The class is marked `final` so no subclass extends equality semantics; both `String` fields are `final` and checked to be non-`null`.

Create the file `EqualityDemo.java`:

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class EqualityDemo {

    static final class CustomerKey {
        private final String tenantId;
        private final String customerId;

        CustomerKey(String tenantId, String customerId) {
            this.tenantId = Objects.requireNonNull(tenantId, "tenantId");
            this.customerId = Objects.requireNonNull(customerId, "customerId");
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) {
                return true;
            }
            if (!(other instanceof CustomerKey that)) {
                return false;
            }
            return tenantId.equals(that.tenantId)
                    && customerId.equals(that.customerId);
        }

        @Override
        public int hashCode() {
            return Objects.hash(tenantId, customerId);
        }

        @Override
        public String toString() {
            return "CustomerKey[tenantId=" + tenantId
                    + ", customerId=" + customerId + "]";
        }
    }

    public static void main(String[] args) {
        var first = new CustomerKey("north", "C101");
        var second = new CustomerKey("north", "C101");
        var third = new CustomerKey("south", "C101");

        System.out.println(first == second);
        System.out.println(first.equals(second));
        System.out.println(first.equals(third));
        System.out.println(first.hashCode() == second.hashCode());

        Set<CustomerKey> uniqueKeys = new HashSet<>();
        uniqueKeys.add(first);
        uniqueKeys.add(second);
        uniqueKeys.add(third);
        System.out.println(uniqueKeys.size());

        Map<CustomerKey, String> descriptions = new HashMap<>();
        descriptions.put(first, "Valid customer");
        System.out.println(descriptions.get(second));

        System.out.println(first);
    }
}
```

Compile and run with JDK 27:

```bash
javac EqualityDemo.java
java EqualityDemo
```

Output in order:

```text
false
true
false
true
2
Valid customer
CustomerKey[tenantId=north, customerId=C101]
```

**Why does this work?**

- `first` and `second` were created via two `new` calls, so `==` returns `false`.
- Both values have the same `tenantId` and `customerId`, so `equals` returns `true`.
- `hashCode` combines the exact two fields defining equality, so equal keys always yield the same hash code.
- `HashSet` keeps only one element for the `first`/`second` pair; `third` belongs to a different tenant, so it is kept separately.
- `HashMap.get(second)` finds the data associated with `first`.
- `toString` provides a readable string instead of a cryptic default representation.

Choosing `Objects.hash(tenantId, customerId)` is convenient for examples and typical application code. In extremely performance-sensitive code paths, you can compute hashes manually from fields and weigh the cost of varargs calls, while still upholding the exact same contract rules.

## 6. `Objects.equals`, `Objects.hash`, and `Objects.toString`

The `java.util.Objects` utility class is the standard modern API, helping handle common operations:

| API | Meaning | Notes |
| --- | --- | --- |
| `Objects.equals(a, b)` | Safe comparison when one or both references are `null` | Returns `true` if both are `null`, otherwise uses `a.equals(b)`. |
| `Objects.hashCode(value)` | Gets the hash of a possibly `null` object | For `null`, returns 0. |
| `Objects.hash(a, b, ...)` | Combines hashes of a list of components | Used for fields constituting value equality. |
| `Objects.toString(value)` | Gets the string of a possibly `null` object | For `null`, returns the string `"null"`. |
| `Objects.toString(value, defaultText)` | Representation with a default text | Uses `defaultText` when `value == null`. |
| `Objects.toIdentityString(value)` | Default Object-style identity representation | Available since Java 19; does not call overridden `toString`. |

Example with a class allowing a nullable `displayName` field:

```java
@Override
public boolean equals(Object other) {
    return other instanceof Profile that
            && id.equals(that.id)
            && Objects.equals(displayName, that.displayName);
}

@Override
public int hashCode() {
    return Objects.hash(id, displayName);
}
```

*The snippet above illustrates two methods inside a `Profile` class having `id` and `displayName` fields; in real projects, determine clearly whether `displayName` belongs to logical identity before including it in both methods.*

Be careful to distinguish `Objects.hashCode(x)` from `Objects.hash(x)`: they are not obligated to return the same hash code. In particular, with **arrays**, `Objects.hash` uses varargs and can cause confusion; to compare array elements, use the proper `Arrays` utilities.

## 7. `record`: auto-generating all three methods from data components

For a simple group of immutable values, `record` is a modern language choice stably supported in Java 27:

```java
record CustomerKey(String tenantId, String customerId) {
    CustomerKey {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(customerId, "customerId");
    }
}
```

This example requires `import java.util.Objects;` at the top of the file. Unless manually declared, the compiler auto-generates `equals(Object)`, `hashCode()`, and `toString()` from the *record components*. Specifically:

- Two records are equal only if they belong to the **same record class** and their corresponding components are equal.
- For reference-type components, equality follows `Objects.equals`-equivalent rules; for primitive types, it follows the comparison rules of the corresponding wrapper types.
- The hash code combines the components, though the **exact algorithm is not guaranteed fixed**.
- `toString` produces a string containing the record name, component names, and value representations; **do not parse this string to reconstruct data**.

Example:

```java
record Point(int x, int y) {}

var a = new Point(3, 5);
var b = new Point(3, 5);

System.out.println(a.equals(b));                // true
System.out.println(a.hashCode() == b.hashCode()); // true
System.out.println(a);                           // Typical form: Point[x=3, y=5]
```

The exact format of the auto-generated string is not a stable serialization contract. Do not assert against a `toString` format verbatim as if it were a long-term data schema.

### 7.1. "Shallow immutability" is not deep immutability

Record component fields are `final`, yet the referenced value may be a mutable object. For example, `record Holder(int[] values) {}` still holds a mutable array reference.

More importantly, the generated `equals` for an array component uses array reference equality, **not automatic element-by-element comparison**:

```java
record Holder(int[] values) {}

var a = new Holder(new int[] {1, 2});
var b = new Holder(new int[] {1, 2});

System.out.println(a.equals(b)); // false: two separate arrays
```

If arrays should be compared **by content**, you must design *defensive copying* and override the methods consistently.

```java
import java.util.Arrays;
import java.util.Objects;

record Bytes(byte[] data) {
    Bytes {
        data = Objects.requireNonNull(data, "data").clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Bytes that
                && Arrays.equals(data, that.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }

    @Override
    public String toString() {
        return "Bytes[length=" + data.length + "]";
    }
}
```

In the `Bytes` record, the constructor copies the input data, the accessor returns a copy, `equals` uses `Arrays.equals`, and `hashCode` uses `Arrays.hashCode`. Together, these behaviors protect the internal value from mutation via the original array or returned value.

For records, the specification also states an invariant: constructing a new record from the values returned by the accessors of an existing record must yield a record equal to the old record. Hence, when customizing accessors or `equals`, maintain this invariant. For a record's `toString`, equal records are also expected to produce equal string representations (noting rare edge cases where component values are equal yet their own `toString` outputs are inconsistent).

## 8. Classes containing arrays: matching comparison and hashing pairs

Java arrays inherit default identity-based equality/hash behavior. Two arrays with the same elements created via two `new` expressions do not automatically satisfy `equals`.

| Data type | Content comparison | Content hashing | Content representation |
| --- | --- | --- | --- |
| One-dimensional array, e.g. `int[]` | `Arrays.equals(a, b)` | `Arrays.hashCode(a)` | `Arrays.toString(a)` |
| Nested arrays of reference type, e.g. `int[][]` | `Arrays.deepEquals(a, b)` | `Arrays.deepHashCode(a)` | `Arrays.deepToString(a)` |
| `String` | `a.equals(b)` or `Objects.equals(a, b)` | `a.hashCode()` or `Objects.hashCode(a)` | `a.toString()` / the string itself |

```java
import java.util.Arrays;

int[] a = {1, 2, 3};
int[] b = {1, 2, 3};

System.out.println(a.equals(b));            // false
System.out.println(Arrays.equals(a, b));     // true
System.out.println(Arrays.hashCode(a)
        == Arrays.hashCode(b));             // true
System.out.println(Arrays.toString(a));      // [1, 2, 3]
```

If you use `Arrays.deepEquals`, pair it with `Arrays.deepHashCode` for the exact same deep-content semantics. The `deep...` methods are not intended for array structures containing cyclic self-references: the API documentation does not guarantee behavior for such recursive structures.

Note: a field declared `final int[]` locks only the **reference**, without preventing element mutation. If an array field participates in `hashCode`, the object can run into key-mutation issues inside `HashMap` even though the field itself is declared `final`.

## 9. Do not mutate components used in `equals` while acting as a hash key

A subtle bug happens when using a **mutable object** as a `HashMap` key.

Consider a `MutableKey` class whose `equals` and `hashCode` depend on `code`:

```java
final class MutableKey {
    private String code;

    MutableKey(String code) {
        this.code = code;
    }

    void setCode(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that
                && java.util.Objects.equals(code, that.code);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(code);
    }
}
```

If an instance is used as a key and `setCode` is subsequently called, the key's `hashCode()` may change. The hash table may still have the entry organized under the old hash code:

```java
var key = new MutableKey("A");
var map = new java.util.HashMap<MutableKey, String>();

map.put(key, "Value");
key.setCode("B");  // Avoid mutating keys after put.

String result = map.get(key); // No longer guaranteed to find "Value".
```

Do not mistake this failed lookup for a `HashMap` bug. The issue lies in **mutating data that defines equality while the object is serving as a key**.

How to avoid this bug: use immutable objects (e.g. a `final` class with immutable parts or a record with immutable components), or choose a separate stable key such as `String customerId`. You do not need to put every mutable attribute into `equals`: pick only the fields representing business identity.

For an object with many mutable fields, an immutable `id` field can be a suitable basis for equality; however, clearly define the pre-ID state, where the ID is generated, and whether the ID can ever change. Avoid relying on an ID that appears *after* the object has already been placed into a hash collection.

## 10. Inheritance and the risk of breaking symmetry

Suppose a superclass `Point` considers two objects equal only when `x` and `y` match. A subclass `ColoredPoint` adds `color` and wants to compare color too.

If `Point.equals` accepts any object `instanceof Point` and compares coordinates, while `ColoredPoint.equals` additionally requires color, this can occur:

```text
point.equals(coloredPoint) == true
coloredPoint.equals(point) == false
```

That violates **symmetry**. Variants attempting to patch this with extra conditions often break **transitivity** instead.

Two cleaner design approaches:

1. For **value objects** with a fixed set of equality fields, prefer a `final` class or `record`. No subclass can add state that alters the meaning of `equals`.
2. If an inheritance hierarchy is needed, design the common equality rule upfront. Use `getClass() == other.getClass()` when equality is permitted only between **exact same runtime classes**, and assess its impact on subclasses. In complex hierarchies, avoid ad-hoc combinations of `instanceof` and subclass fields.

The `instanceof CustomerKey that` approach in the complete example above works because `CustomerKey` is a `final` class. Do not copy that pattern blindly into every non-`final` superclass without analyzing subclassing.

## 11. Other pitfalls in value equality

### 11.1. Overriding only `equals` or only `hashCode`

If a class treats two distinct instances as equal by value while retaining `Object`'s default identity-based `hashCode`, two equal instances **are not guaranteed** to share the same hash code. This design violates the contract.

Conversely, overriding only `hashCode` without overriding `equals` does not establish value equality: `Object.equals` still compares identity.

### 11.2. Using `==` to compare object fields

```java
// Unsuitable if name is defined by String content.
return this.name == that.name;
```

Two strings with identical contents that are distinct instances will make this comparison return `false`. When a field participates in content-based equality, call `name.equals(that.name)` if non-null, or `Objects.equals(name, that.name)` if `null` is allowed.

### 11.3. Floating-point data and hashing rules

For `double` or `float`, determine semantics for `NaN` and signed zero. Using `==` to compare `double` fields while hashing with `Double.hashCode` can cause inconsistencies for `+0.0` and `-0.0` (`==` treats them as equal, whereas hashing distinguishes them). Use a consistent rule pair, such as `Double.compare(a, b) == 0` paired with `Double.hashCode(a)` when wrapper-compatible semantics are desired.

For `BigDecimal`, `compareTo` and `equals` have different semantics: `1.0` and `1.00` compare numerically equal under `compareTo`, yet `BigDecimal.equals` also checks scale. Do not arbitrarily replace `equals` with `compareTo(...) == 0` when data goes into hash-based structures.

### 11.4. Mixing secret data into `toString`

```java
@Override
public String toString() {
    return "LoginRequest[userId=" + userId
            + ", token=<redacted>]";
}
```

The idea is to describe useful attributes and **mask sensitive data**. Avoid invoking `toString` on objects containing tokens, passwords, or personal data purely for logging convenience. If structured logs are needed, include only fields permitted by the system's security policy.

### 11.5. Treating hash codes or `toString` as long-term identifiers

`hashCode` is not guaranteed unique and is not stable across JVM runs. `toString` may change format across versions. When a durable identifier is needed, design an explicit ID field and storage rule; when a data exchange representation is needed, use a dedicated format and schema.

## 12. When to use `class`, `record`, or preserve identity?

| Scenario | Usually appropriate design | Notes |
| --- | --- | --- |
| Immutable value with a few components, equality based on all components | `record` | Automatically gets `equals`, `hashCode`, and `toString` from components. |
| Value object that is immutable, has complex validation, or selects specific equality fields | `final class` with all three methods overridden | Explicitly controls fields, validation, and representation format. |
| Object with its own lifecycle and identity, not needing value equality | Keep default `Object.equals`, or define clear business identity | Do not override just because "every class must override". |
| Object containing arrays or mutable collections | Defensive copying / immutable model, choosing content comparison and hashing utilities | `record` does not automatically confer deep immutability. |
| Object used as a `HashMap` key / `HashSet` element | Equality value remains stable while inside the collection | Avoid mutating fields participating in hashing and equality. |
| Object holding sensitive information | Selective or redacted `toString` | Do not rely on auto-generated strings if secrets are present. |

## 13. Thought process when designing contracts

When defining a new object type, ask these questions in sequence:

1. **What does "equal" mean?** Is it based on session identity, business ID, or content?
2. **Which fields participate in equality?** Can fields be `null`, arrays, or mutated after object creation?
3. **Will there be subclasses?** If value equality is the goal and inheritance is unnecessary, consider `record` or `final class`.
4. **Does hashing use the exact same information?** Equal objects must yield identical hash codes, while collisions are allowed.
5. **Can the object enter `HashMap`/`HashSet`?** When yes, components participating in equality should remain stable.
6. **What does `toString` display?** Is it understandable, non-`null`, free of sensitive data leaks, and safe from being treated by other apps as a data exchange format?
7. **Are nested structures used?** For arrays, use `Arrays.equals`/`hashCode` or the corresponding `deepEquals`/`deepHashCode` pair.
8. **Does it fit the rest of the collection ecosystem?** If the class also implements `Comparable` or is used with `Comparator`, consider consistency between equality and sort ordering.

You can remember the core rule in three sentences: **`equals` defines what equality means; `hashCode` must respect that definition; `toString` must describe the object readably and safely.**

## 14. Official Java 27 documentation

- [`java.lang.Object` — `equals`, `hashCode`, `toString`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html): contracts of the three root methods.
- [`java.util.Objects`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html): `equals`, `hash`, `hashCode`, `toString`, `toIdentityString`, and `requireNonNull`.
- [`java.lang.Record`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html): semantics of generated methods and record copying invariants.
- [`java.util.Arrays`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html): `equals`, `deepEquals`, `hashCode`, `deepHashCode`, and array display methods.
- [`java.util.HashMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/HashMap.html): hash table structure, key equality, and operational characteristics.
- [`java.lang.String`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): standard example of character-sequence value equality.
- [Java Language Specification 27 — Record Classes (§8.10)](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10): structure and implicit methods of records.
