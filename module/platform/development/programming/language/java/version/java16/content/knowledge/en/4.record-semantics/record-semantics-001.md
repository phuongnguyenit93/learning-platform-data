# Record `equals` and the Requirement for the Exact Same Record Type

**Topic:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Semantics · **Platform:** Java 16 and later.

Records became a standard feature in Java 16 and remain a concise, expressive way to represent data in modern Java. When declaring a `record`, the compiler generates `equals(Object)`, `hashCode()`, and `toString()` based on the **record components**. Therefore, understanding the exact equality comparison rules helps avoid bugs when using records as `Map` keys, `Set` elements, or data transfer values between layers in an application.

## 1. Core Rule

With the **compiler-generated `equals(Object)`**, two record objects are equal if and only if they **simultaneously** satisfy:

1. The object being compared belongs to the **exact same record class at runtime** (not merely having the same components, and not merely implementing the same interface).
2. Every corresponding pair of components has equal values according to the comparison rules of that component's type.

`null` is not equal to any non-`null` record. Two variables pointing to the exact same record object are naturally equal; more importantly, two **different objects** can still be equal if they have the same record type and equal components.

```java
record CustomerId(long value) {}
record OrderId(long value) {}

CustomerId a = new CustomerId(42);
CustomerId b = new CustomerId(42);
OrderId order = new OrderId(42);

System.out.println(a == b);          // false: two different objects
System.out.println(a.equals(b));     // true: same CustomerId, same value
System.out.println(a.equals(order)); // false: CustomerId is different from OrderId
System.out.println(a.equals(null));  // false
```

The most important point: `CustomerId(42)` and `OrderId(42)` are **not equal** even though both hold a `long` value equal to `42`. This prevents confusing a customer ID with an order ID, even when their underlying values coincide.

### Complete Runnable Example from Java 16

Save the following snippet as `RecordEqualityDemo.java`, compile with `javac RecordEqualityDemo.java`, and run `java RecordEqualityDemo`.

```java
public class RecordEqualityDemo {
    record Point(int x, int y) {}
    record Position(int x, int y) {}
    record CustomerId(long value) {}
    record OrderId(long value) {}

    public static void main(String[] args) {
        Point p1 = new Point(3, 5);
        Point p2 = new Point(3, 5);
        Position position = new Position(3, 5);

        System.out.println(p1 == p2);                 // false
        System.out.println(p1.equals(p2));             // true
        System.out.println(p1.equals(position));       // false
        System.out.println(p1.equals(new Point(3, 6))); // false
        System.out.println(p1.equals(null));           // false

        CustomerId customerId = new CustomerId(7);
        OrderId orderId = new OrderId(7);
        System.out.println(customerId.equals(orderId)); // false
    }
}
```

The two declarations `record Point(int x, int y)` and `record Position(int x, int y)` have the same component count, names, and types, yet still create **two independent record classes**. The default `equals` does not apply *structural equality* across different record classes.

## 2. Why Must It Be the Exact Same Record Class?

A record class is **implicitly `final`**: a record cannot be extended to create a subclass. A record can `implements` interfaces, but implementing the same interface does not make different records the same type for equality comparison.

```java
interface HasCode {
    String code();
}

record CountryCode(String code) implements HasCode {}
record ProductCode(String code) implements HasCode {}

HasCode country = new CountryCode("VN");
HasCode product = new ProductCode("VN");

System.out.println(country.equals(product)); // false
```

Here, the declared type of the variables is `HasCode`; the `equals` call still executes on the actual object (`CountryCode` or `ProductCode`). The default `equals` rule checks the **runtime record class**, not the declared type of the reference variable.

You can roughly picture the type-checking step as comparing `this.getClass()` with `other.getClass()`. This is only an **explanatory model**; the Java specification does not require the compiler to generate `equals` code using that exact algorithm or check order.

## 3. How Are Components Compared?

After passing the same-record-class check, the default `equals` uses the rule corresponding to the **declared type of each component**:

| Component type | Equality rule | Consequence to remember |
| --- | --- | --- |
| Primitive types (`int`, `long`, `boolean`, etc.) | Equivalent to `compare(a, b) == 0` of the corresponding wrapper class. | Equal primitive values are considered equal. |
| `float`, `double` | Equivalent to `Float.compare` / `Double.compare` returning `0`. | Two `NaN` values are considered equal; `+0.0` and `-0.0` are **not** equal. |
| Reference types (`String`, another record, `List`, ...) | Equivalent to `Objects.equals(a, b)`. | Both `null` are equal; non-`null` depends on the component object's `equals`. |
| Arrays (`int[]`, `String[]`, ...) | Reference type, so it uses `Objects.equals` semantics. | Two distinct array objects with the same contents are **not** automatically equal. |

For example, with nested records, the comparison propagates to the component's `equals`:

```java
record Address(String city, String street) {}
record Customer(String name, Address address) {}

Customer c1 = new Customer("An", new Address("Hà Nội", "Tràng Tiền"));
Customer c2 = new Customer("An", new Address("Hà Nội", "Tràng Tiền"));

System.out.println(c1.equals(c2)); // true
```

Two separate `Address` objects are still equal because `Address` itself is a record with equal components.

### Note on Floating-Point Numbers

```java
record Measurement(double value) {}

System.out.println(
    new Measurement(Double.NaN).equals(new Measurement(Double.NaN))
); // true

System.out.println(
    new Measurement(+0.0).equals(new Measurement(-0.0))
); // false
```

This is intentional and stable behavior of the default `equals`: it differs from comparing two `double` values with the `==` operator in certain situations. Avoid writing custom `equals` using `==` for `double` or `float` without understanding its impact on reflexivity and `hashCode`.

## 4. "Exact Same Record Type" and Generics: Distinguishing Runtime Type from Type Arguments

A record can be generic. However, Java uses *type erasure*: type arguments such as `String` and `Object` are not preserved as two distinct record classes at runtime.

```java
record Box<T>(T value) {}

Box<String> text = new Box<>("hello");
Box<Object> object = new Box<>((Object) "hello");

System.out.println(text.equals(object)); // true
```

The result is `true` because both are instances of the **same runtime class `Box`**, and both components hold the string `"hello"`. Therefore:

- **Required:** the same runtime record class, for example `Box` with `Box`.
- **Not required:** matching generic type arguments written in source code (`Box<String>` and `Box<Object>` can still be equal).
- **Still required:** the components must be equal; `new Box<>("1")` is not equal to `new Box<>(1)` because `String.equals(Integer)` returns `false`.

Do not equate the phrase "exact same record type" with comparing all generic type arguments in source code.

## 5. Common Pitfalls: Arrays and Mutable Data

Records guarantee that **component fields are `final`**, but do not automatically make referenced objects immutable (*deeply immutable*). This directly affects `equals` and `hashCode`.

### Arrays with the Same Elements Can Still Differ

```java
record Numbers(int[] values) {}

Numbers n1 = new Numbers(new int[] {1, 2, 3});
Numbers n2 = new Numbers(new int[] {1, 2, 3});

System.out.println(n1.equals(n2)); // false
```

Each `new int[]` creates a separate array. Arrays do not override `Object.equals`, so `Objects.equals` compares the identity of the two arrays without iterating over elements.

If content-based array equality is needed, you can use a type with element-based `equals`, such as `List`, and copy it to avoid unintended mutation:

```java
import java.util.List;

record Numbers(List<Integer> values) {
    Numbers {
        values = List.copyOf(values);
    }
}

Numbers n1 = new Numbers(List.of(1, 2, 3));
Numbers n2 = new Numbers(List.of(1, 2, 3));
System.out.println(n1.equals(n2)); // true
```

`List.copyOf` creates a list that cannot be modified through the `List` API; since `Integer` is immutable, element values are also stable. If a component contains mutable sub-objects, mutability at deeper levels must be evaluated.

When an array must be kept as-is, you can implement `equals` using `Arrays.equals` and `hashCode` using `Arrays.hashCode`, while defensively copying in the constructor and accessor. When customizing, these two methods must stay consistent with each other; do not modify `equals` alone.

### Mutable Component After Being Used as a `Map` Key

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record QueryKey(List<String> filters) {}

List<String> filters = new ArrayList<>(List.of("active"));
QueryKey key = new QueryKey(filters);
Map<QueryKey, String> cache = new HashMap<>();
cache.put(key, "cached result");

filters.add("premium"); // Mutates data participating in equals/hashCode
// Looking up key in HashMap after mutation may no longer find the value.
```

The record in the example above keeps the same `filters` reference, yet the contents of the list can still change. Because `List.hashCode` depends on its elements, `QueryKey`'s `hashCode` can also change after insertion into `HashMap`. The right solution is to protect the data when constructing the record:

```java
record QueryKey(List<String> filters) {
    QueryKey {
        filters = List.copyOf(filters);
    }
}
```

## 6. Relationship Between `equals`, `hashCode`, and Collections

By default, a record generates both `equals` and `hashCode` from its components. Keep Java's general contract in mind:

- If `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()` **must** hold.
- If `a.hashCode() == b.hashCode()`, it does **not imply** `a.equals(b)`; *hash collisions* are valid.
- Do not rely on any specific formula or integer value produced by a compiler/JDK for a record's `hashCode`; the specification does not fix the algorithm for combining components.

```java
import java.util.HashSet;
import java.util.Set;

record CustomerId(long value) {}
record OrderId(long value) {}

Set<Object> ids = new HashSet<>();
ids.add(new CustomerId(10));
ids.add(new CustomerId(10)); // Duplicate: same record class + same value
ids.add(new OrderId(10));    // Different record class

System.out.println(ids.size()); // 2
```

When using records as `Map` keys or `Set` elements, the same-record-class rule establishes a clear type boundary: a `CustomerId(10)` key cannot accidentally be treated as an `OrderId(10)` key just because both share the number `10`.

## 7. When Should You Write `equals` Manually?

For records containing only stable values with suitable `equals` (`String`, integers, enums, other records, immutable lists, ...), **keeping the compiler-generated `equals`/`hashCode`** is usually the clearest and safest choice.

If business requirements dictate that two different input forms should be treated as the same value, it is usually best to **normalize the data in the canonical constructor** and rely on the default `equals`:

```java
import java.util.Locale;
import java.util.Objects;

record CategoryCode(String value) {
    CategoryCode {
        Objects.requireNonNull(value, "value");
        value = value.trim().toUpperCase(Locale.ROOT);
    }
}

System.out.println(
    new CategoryCode(" vip ").equals(new CategoryCode("VIP"))
); // true
```

These two records are equal because after normalization they hold the **same value** `"VIP"` while still being the same `CategoryCode` class. This approach ensures all instances maintain a canonical representation instead of introducing special comparison logic into `equals`.

Java still allows explicitly declaring `equals(Object)` in a record. When doing so, the developer must uphold the `Object.equals` contract, consistency with `hashCode`, and the record-specific copy invariant: creating a new record by passing the results of the old record's accessors to the canonical constructor must produce a value equal to the old record. The **same record class + all components equal** rule at the beginning is the rule of the **automatically generated method**; do not claim that Java forbids all customization of `equals`.

## 8. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| Two records with different names but the same components are `equals`. | **False** | Different record classes at runtime. |
| Two objects at different memory addresses cannot be `equals`. | **False** | Records compare component values, not just object identity. |
| Two records implementing the same interface can be `equals` by default. | **False** | Sharing an interface is not the same record class. |
| `Box<String>` and `Box<Object>` are never equal. | **False** | Same runtime class `Box`; depends on the component. |
| `record Data(byte[] bytes)` deeply compares two arrays' contents by default. | **False** | Arrays use reference comparison via `Objects.equals`. |
| Records have `final` fields so all components are definitely immutable. | **False** | The referenced object itself may be mutable. |
| Same record class and all components equal means default `equals` returns `true`. | **True** | This is the contract of the generated implementation. |

## 9. Self-Check Questions

1. Why does `new CustomerId(5).equals(new OrderId(5))` return `false` even though both records only hold the number `5`?
2. Why can `new Box<String>("A")` be equal to `new Box<Object>("A")` even though their generic types are written differently?
3. Why does a record with an `int[]` component require special handling if the problem requires comparison by array contents?
4. What can happen when mutating the contents of a `List` component after using the record as a `HashMap` key?
5. When needing to trim whitespace and normalize a category code to uppercase, why is normalizing in the canonical constructor usually preferable to overriding `equals`?

**Key Takeaway:** With the default `equals(Object)`, **record equality = exact same runtime record class + equality of each component**. This semantics has been stable since Java 16 and continues to apply in modern Java versions.

## Official References

- [Java SE 25 API — `java.lang.Record`, `equals` and `hashCode` contracts](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html)
- [Java Language Specification, §8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10)
- [JEP 395 — Records, finalized in Java 16](https://openjdk.org/jeps/395)
