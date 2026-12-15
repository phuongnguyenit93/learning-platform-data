# Component-Derived `hashCode` and Limits on Algorithm Dependence

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records were finalized in Java 16 and automatically provide `equals(Object)`, `hashCode()`, and `toString()` if the developer does not explicitly declare those methods. For `hashCode()`, Java draws on the record components to compute a hash code for the entire record. This rule allows records to work naturally with `HashMap`, `HashSet`, and hash-based data structures.

Importantly, **the result must uphold the `equals`/`hashCode` contract, while the algorithm for combining components is not fixed by the specification**. Therefore, the hash code is suitable for supporting collection lookups, but is not a unique identifier or a value that can be persisted as a stable key across runs.

## 1. Where Does a Record's Default `hashCode` Come From?

Consider the record:

```java
record EmployeeKey(String department, int number) {}
```

If `hashCode()` is not declared manually, the compiler provides it based on the `department` and `number` components. You can picture the idea conceptually:

```java
// Conceptual code, not an algorithm the compiler is required to generate.
int conceptualHash(EmployeeKey key) {
    int departmentHash =
        java.util.Objects.hashCode(key.department());
    int numberHash = Integer.hashCode(key.number());

    // The combining function for the two values is not fixed by spec.
    return combine(departmentHash, numberHash);
}
```

`combine` above is only an illustrative name for a combining operation. There is no guarantee that a record uses addition, multiplication by 31, `Objects.hash(...)`, or any specific formula. Nor should you rely on internal processing order or the final numeric value produced by a particular compiler/JDK.

For reference components:

- `null` is handled safely and contributes a hash code according to the null-reference semantics (`Objects.hashCode(null)` returns `0`).
- If non-`null`, the component's hash code is based on that object's own `hashCode()`.
- If the component is another record, the nested record's `hashCode()` is likewise computed from its components.
- If the component is a collection, the `hashCode()` rule of `List`, `Set`, or `Map` is used through the component object.

For primitive components, the value is hashed according to the rule of its primitive type and corresponding wrapper. No boxing is required in your source code; this is simply how the semantics of the result is understood:

| Component | Corresponding hash rule | Notes |
| --- | --- | --- |
| `boolean` | `Boolean.hashCode(value)` | The two states `true` and `false` have different hash codes. |
| `byte`, `short`, `char`, `int` | Corresponding wrapper (`Byte`, `Short`, `Character`, `Integer`) | Value is converted to an `int` hash code. |
| `long` | `Long.hashCode(value)` | Combines the two 32-bit halves of the `long` value. |
| `float` | `Float.hashCode(value)` | Based on the canonicalized bit representation of `float`. |
| `double` | `Double.hashCode(value)` | Based on the canonicalized bit representation of `double`. |

For `float` and `double`, NaNs are canonicalized when hashing so all NaN forms share the same hash code; `+0.0` and `-0.0` still have different hash codes. This is consistent with the wrappers' `equals` rules: NaN equals NaN, while the two signed zeros are distinct.

For example, two records of the same class with equal components will have the same hash code:

```java
record Point(int x, int y) {}

Point first = new Point(10, 20);
Point second = new Point(10, 20);

System.out.println(first.equals(second)); // true
System.out.println(first.hashCode() == second.hashCode()); // true
```

The two reference variables do not need to point to the same object. The condition is that they are equal under `equals`; the contract requires their hash codes to be equal as well.

## 2. The `Object.hashCode()` Contract to Uphold

The `hashCode()` contract applies to all Java classes, including records:

1. Within the same application execution, if the information used in `equals` comparisons does not change, calling `hashCode()` multiple times on the same object must consistently return the same integer.
2. If `a.equals(b)` is `true`, then `a.hashCode()` and `b.hashCode()` **must be equal**.
3. If `a.equals(b)` is `false`, the two hash codes **may still be equal**. This is a *hash collision*.

Example:

```java
record ProductCode(String value) {}

ProductCode a = new ProductCode("P-100");
ProductCode b = new ProductCode("P-100");
ProductCode c = new ProductCode("P-200");

System.out.println(a.equals(b)); // true
System.out.println(a.hashCode() == b.hashCode()); // guaranteed true

System.out.println(a.equals(c)); // false
// a.hashCode() == c.hashCode() may be true or false.
```

You cannot deduce that two objects are equal solely because their hash codes match. Hash codes have a 32-bit `int` range, whereas the number of possible object values can be vastly larger; collisions are normal.

### Deliberately Demonstrating a Collision

We can create a component whose `hashCode()` always returns the same number while `equals()` still distinguishes values:

```java
final class HashPart {
    private final String value;

    HashPart(String value) {
        this.value = java.util.Objects.requireNonNull(value, "value");
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof HashPart that
            && value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return 1; // Intentionally cause a collision for illustration.
    }
}

record WrappedKey(HashPart part) {}

WrappedKey one = new WrappedKey(new HashPart("A"));
WrappedKey two = new WrappedKey(new HashPart("B"));

System.out.println(one.hashCode() == two.hashCode()); // true
System.out.println(one.equals(two));                  // false
```

The record uses the component's `equals()` and `hashCode()`. Because `HashPart` obeys the contract (equal values share the same hash; the converse is not required), the two `WrappedKey` instances have the same hash yet are not equal. This is a valid scenario.

## 3. A Record's Hashing Algorithm Is Not a Stable API

The Java specification requires a record's hash code to be derived from its components and consistent with `equals`, yet **does not prescribe the exact combining formula**. The algorithm may vary across implementations; nor is the hash code guaranteed to be stable across different runs of the same application.

This has several practical consequences:

- Do not write business logic that depends on a specific hash number, such as assuming `new Point(1, 2).hashCode()` always equals some constant.
- Do not write tests that pin down a specific record hash result if your goal is simply to verify the contract. Test that `equals` implies the same `hashCode`.
- Do not assume `record.hashCode()` is equivalent to `Objects.hash(component1, component2)`. `Objects.hash` has its own algorithm; the specification does not require record implementations to use it.
- Do not use `hashCode()` as an ID, transaction code, storage key, digital signature value, or data exchanged across processes.

Example of what not to write:

```java
record Coordinate(int x, int y) {}

Coordinate coordinate = new Coordinate(4, 9);

// Do not do this: a specific value is not part of the record's contract.
// if (coordinate.hashCode() == 133) {
//     processSpecialCoordinate();
// }
```

If a durable identifier is needed, use the component data as a business key, an explicitly generated ID (`UUID`, database key), or a serialization format with a stable contract. Do not use an internal hash code in place of an identifier.

## 4. Role of `hashCode` in `HashMap` and `HashSet`

Hash-based collections use the hash code to organize and locate candidate buckets of elements. Then they rely on `equals()` to determine whether a key or element is truly equal.

```java
import java.util.HashMap;
import java.util.Map;

record UserKey(String tenant, String username) {}

Map<UserKey, String> users = new HashMap<>();
users.put(new UserKey("acme", "linh"), "Linh");

String name = users.get(new UserKey("acme", "linh"));
System.out.println(name); // Linh
```

The key passed to `get` is a new instance, yet it has the same record class and component values as the key used in `put`. Since `equals` is `true` and `hashCode` is consistent, the collection locates the right mapping.

With `HashSet`, the principle is identical:

```java
import java.util.HashSet;
import java.util.Set;

record Permission(String resource, String action) {}

Set<Permission> permissions = new HashSet<>();
permissions.add(new Permission("invoice", "read"));
permissions.add(new Permission("invoice", "read"));
permissions.add(new Permission("invoice", "write"));

System.out.println(permissions.size()); // 2
```

The first two elements are equal, so the set retains only one equivalent element. The third element has a different `action` component and is not equal to the first, even if their hash codes happen to collide.

A good hash code distributes elements reasonably and reduces collision comparisons, but it can never replace `equals`. For hash collections, both methods must obey a proper contract.

## 5. Mutable Components Can Change the Hash After Record Creation

Record component fields are `final`, which only prevents replacing the reference after initialization. It does not automatically make the referenced object immutable.

For instance, a record holding a `List` can receive a mutable list from outside:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record SearchKey(List<String> filters) {}

List<String> filters = new ArrayList<>(List.of("active"));
SearchKey key = new SearchKey(filters);

Map<SearchKey, String> cache = new HashMap<>();
cache.put(key, "cached result");

filters.add("premium");
// key's hashCode changes because List.hashCode depends on its elements.
// get(key) or remove(key) may fail to find the previously inserted entry.
```

After insertion, the collection organized the key according to its hash state at that time. When the component mutates, the new hash code can lead to a different lookup bucket. This is why data participating in `equals`/`hashCode` should not be mutated while the object is used as a key or element of a hash collection.

### Copying Input Data in the Constructor

For a list of immutable types like `String`, you can copy the list structure right when creating the record:

```java
import java.util.List;

record SearchKey(List<String> filters) {
    SearchKey {
        filters = List.copyOf(filters);
    }
}
```

`List.copyOf` creates a list unmodifiable through the `List` API and prevents structural modification via the input list reference. This method forbids `null` elements and only performs a shallow copy: if elements are mutable objects, element state can still change. In that case, use immutable elements or copy/normalize data at a deeper level.

### Arrays Are a Special Case

Arrays do not override `Object.equals()` and `Object.hashCode()`. Thus, a record with an array component uses array identity semantics and does not automatically compute hashes from individual elements:

```java
record ByteKey(byte[] bytes) {}

ByteKey a = new ByteKey(new byte[] {1, 2, 3});
ByteKey b = new ByteKey(new byte[] {1, 2, 3});

System.out.println(a.equals(b)); // false: two arrays with different references
```

If business requirements demand comparison by array content, you must manually implement **both** `equals` and `hashCode` using appropriate methods such as `Arrays.equals` and `Arrays.hashCode`, while considering defensive copying in the constructor and accessor. Overriding only one of the two methods can break the contract.

## 6. If a Component Has Custom `equals`, `hashCode` Must Match

A record depends on the contracts of its components. If a component is a custom class, that class must ensure:

```text
If componentA.equals(componentB) == true
then componentA.hashCode() == componentB.hashCode().
```

If a component implements content-based `equals` but identity-based `hashCode`, a record containing that component could have two equal instances with different hashes. When the record is used as a key, `HashMap`/`HashSet` may fail to behave as expected.

When writing a regular value class, override `equals` and `hashCode` together. With records, the default implementation already does this based on components; customize only when a genuinely special value semantics is required.

## 7. When Should You Override `hashCode` in a Record?

Usually there is no need. If the default `equals` matches the data's meaning, the default `hashCode` is also the choice to keep.

Java allows explicitly declaring `hashCode()` in a record. If you do so, you must ensure any pair of records equal under `equals` has the same hash. If you also customize `equals`, design the two methods as a pair.

Example of a record with custom equality semantics based on array contents:

```java
import java.util.Arrays;
import java.util.Objects;

record ByteValue(byte[] bytes) {
    ByteValue {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return this == other
            || (other instanceof ByteValue that
                && Arrays.equals(this.bytes, that.bytes));
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
```

Here, `equals` and `hashCode` both use array-content semantics; the constructor and accessor clone the array to prevent external mutation. This is an intentional case requiring customization. If you only need a simple value object, prefer components that already have value-based `equals`/`hashCode`.

## 8. Testing the Contract Rather Than Testing the Formula

When testing records, verify the specified properties:

```java
record Money(String currency, long minorUnits) {}

Money first = new Money("VND", 125_000);
Money second = new Money("VND", 125_000);
Money different = new Money("USD", 125_000);

assert first.equals(second);
assert first.hashCode() == second.hashCode();
assert !first.equals(different);
```

When running examples with `assert`, enable assertions with the JVM `-ea` option. There is no need to require `first.hashCode()` to equal a fixed number. A contract test can also verify stability when components do not change:

```java
int originalHash = first.hashCode();
assert first.hashCode() == originalHash;
```

For mutable components, tests must recognize that data mutation can alter the hash. The better approach is usually preventing mutable state from entering a value object used as a key.

## 9. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| Two equal records must have the same `hashCode`. | **True** | This is a mandatory `Object` contract. |
| Two records with the same `hashCode` are definitely equal. | **False** | Hash collisions are valid. |
| A record's hash algorithm is always `Objects.hash(...)`. | **False** | The combining formula is not fixed by the specification. |
| A record's hash code is stable across JDK versions and runs. | **False** | There is no such guarantee in the specification. |
| `final` component fields make it impossible for the hash to change. | **False** | Referenced mutable objects can still change state. |
| Arrays inside a record are automatically hashed by contents. | **False** | Arrays use `equals`/`hashCode` inherited from `Object`. |
| `hashCode` can be used as a unique ID for a record. | **False** | Hashes can collide and are not durable identifiers. |

## 10. Checklist for Designing Records Used in Hash Collections

1. Verify whether default component-based `equals` matches the business meaning.
2. Use components with consistent `equals`/`hashCode`.
3. Avoid mutable components; defensively copy or normalize data when needed.
4. For arrays, clearly decide whether comparison should be by identity or by content; if by content, implement both `equals` and `hashCode`.
5. Do not depend on a specific formula or hash number produced by a particular JDK.
6. Do not use hash codes as IDs, long-term storage keys, or data passed across systems.
7. When testing, verify the contract that `equals` implies the same `hashCode`, rather than asserting a constant hash value.

**Key Takeaway:** A record's default `hashCode()` is derived from its components and must be consistent with `equals()`. Java does not promise a specific combining formula, nor does it guarantee unique hashes or stability across runs. Use hash codes for collection organization and lookup; use components or dedicated business IDs for durable identification.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, `equals` and `hashCode` contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java SE 26 API — `java.lang.Object.hashCode`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html#hashCode()).
- [Java Language Specification, §8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
