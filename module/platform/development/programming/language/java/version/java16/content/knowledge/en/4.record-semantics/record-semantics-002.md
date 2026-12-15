# Comparing Reference Components with `Objects.equals` Semantics

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records were standardized as a permanent feature in Java 16. For a `record` that does not explicitly declare `equals(Object)`, Java automatically provides an `equals` method to compare the record components. Specifically for **reference-type** components such as `String`, `List`, `BigDecimal`, another record, or an array, the comparison has **semantics equivalent to `java.util.Objects.equals(a, b)`**. This rule continues to apply in modern Java versions and is the focus of this lesson.

Understanding this rule helps choose the right component types for value objects, predict outcomes when a record contains `null` or collections, and avoid bugs when records participate in `HashMap`/`HashSet`.

## 1. Default `equals` Contract of a Record

Consider the declaration:

```java
record Profile(String name, String email) {}
```

When comparing two `Profile` instances, the **compiler-provided** `equals` method returns `true` when:

1. The right-hand object is an instance of the **same record class** `Profile` at runtime.
2. The `name` component of both objects is equal under `Objects.equals` semantics.
3. The `email` component of both objects is equal under `Objects.equals` semantics.

You can visualize the equivalent condition:

```java
// Illustrative code for semantics, NOT code the compiler is required to emit.
boolean equivalent(Profile left, Object candidate) {
    if (!(candidate instanceof Profile right)) {
        return false;
    }
    return java.util.Objects.equals(left.name(), right.name())
        && java.util.Objects.equals(left.email(), right.email());
}
```

In the `Profile` example, the default accessors simply return the component values, so the illustrative code behaves accurately. **The specification does not require the compiler to emit actual calls to `Objects.equals`, does not fix the algorithm or comparison order**, and the default comparison relies on the **component fields**, not on developer-overridden accessors.

> This lesson covers the **default** `equals(Object)`. Java permits explicitly declaring `equals` and `hashCode` in a record; a custom implementation may change how values are compared, provided it preserves the `Object` and record contracts.

## 2. What Does `Objects.equals(a, b)` Actually Mean?

The behavior is simply described as follows:

```java
import java.util.Objects;

// Expression describing the semantics of Objects.equals(a, b):
boolean equal = (a == b) || (a != null && a.equals(b));
```

In the semantics above, `a` and `b` are previously declared reference-type variables. `Objects.equals` handles `null` safely and, when both are non-`null`, relies on the `equals` provided by the type of the left-hand object.

| Left component | Right component | `Objects.equals` | Explanation |
| --- | --- | --- | --- |
| `null` | `null` | `true` | Both are `null`. |
| `null` | `"A"` | `false` | Only one side is `null`. |
| `"A"` | `null` | `false` | Only one side is `null`. |
| `new String("A")` | `new String("A")` | `true` | `String.equals` compares contents. |
| `"A"` | `"a"` | `false` | `String.equals` is case-sensitive. |
| Same object | Same object | `true` | Same reference. |

Reference comparison with `==` and value comparison with `equals` are two different concepts:

```java
record Badge(String title) {}

String s1 = new String("JAVA");
String s2 = new String("JAVA");

System.out.println(s1 == s2);                       // false
System.out.println(java.util.Objects.equals(s1, s2)); // true
System.out.println(new Badge(s1).equals(new Badge(s2))); // true
```

The two strings are distinct objects yet have the same contents. Because `String` implements character-by-character `equals`, records containing them are equal as well.

### What If There Is `null` in a Record?

By default, records **do not automatically forbid `null`** for reference components.

```java
record Contact(String phone, String email) {}

Contact a = new Contact(null, "a@example.org");
Contact b = new Contact(null, "a@example.org");
Contact c = new Contact("123", "a@example.org");

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // false
```

Two `null` `phone` components do not throw `NullPointerException` when using the default `equals`. However, if business rules require non-null data, validate in the canonical constructor:

```java
import java.util.Objects;

record Contact(String phone, String email) {
    Contact {
        Objects.requireNonNull(email, "email");
    }
}
```

A `null`-checking rule is a data-modeling decision, independent of `Objects.equals` handling `null` safely.

## 3. Rules Table by Component Type

A record **does not decide on its own whether two referenced objects have equal values**. It delegates to the `equals` semantics of the component's own type:

| Component type | How `equals` typically behaves | Effect on record |
| --- | --- | --- |
| `String` | Compares character sequences, case-sensitively. | Two strings with the same content are equal even if separate instances. |
| Another record | Compares same record class and nested record components. | Supports multi-level value comparison. |
| `List` | Compares elements in order using `equals`. | Same elements in different order are usually not equal. |
| `Set` | Compares set membership, independent of iteration order. | Two sets with the same members are equal. |
| `Map` | Compares key → value mappings. | Two maps with the same mappings are equal. |
| `Optional` | Compares emptiness or the contained value. | Two equivalent `Optional`s are equal. |
| `BigDecimal` | `equals` checks both value and `scale`. | `1.0` and `1.00` are not equal under `equals`. |
| Arrays `int[]`, `String[]`, ... | Arrays do not override `Object.equals`: compares same array object. | Two distinct arrays with the same elements are not equal by default. |
| Regular class without `equals` override | Inherits identity comparison from `Object`. | Two distinct instances are not equal even if internal fields match. |
| Class with custom `equals` | Follows the contract implemented by that class. | The record inherits the component's comparison semantics. |

### Nested Records

```java
record Address(String city, String street) {}
record Person(String name, Address address) {}

Person p1 = new Person("Lan", new Address("Huế", "Lê Lợi"));
Person p2 = new Person("Lan", new Address("Huế", "Lê Lợi"));

System.out.println(p1.equals(p2)); // true
```

Here, `Person.address` is a reference type. `Objects.equals` invokes `Address.equals`, which also compares by components; thus two separately constructed addresses with the same contents are still equal.

### Collections: Same Contents Depending on Type Characteristics

```java
import java.util.List;
import java.util.Set;

record Favorites(List<String> ordered, Set<String> categories) {}

Favorites one = new Favorites(
    List.of("Java", "SQL"),
    Set.of("backend", "database")
);
Favorites two = new Favorites(
    List.of("Java", "SQL"),
    Set.of("database", "backend")
);
Favorites three = new Favorites(
    List.of("SQL", "Java"),
    Set.of("backend", "database")
);

System.out.println(one.equals(two));   // true
System.out.println(one.equals(three)); // false: List has different order
```

`Objects.equals` does not interpret the business meaning of collections. `List.equals` and `Set.equals` have their own contracts, and the record reuses those contracts.

## 4. Common Pitfall: `BigDecimal.equals` Differs from `compareTo`

For monetary or decimal values, two numerically equal values may **not** be equal under `BigDecimal.equals`:

```java
import java.math.BigDecimal;

record Amount(BigDecimal value) {}

BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0);          // true: same numeric value
System.out.println(a.equals(b));                  // false: different scale
System.out.println(new Amount(a).equals(new Amount(b))); // false
```

If business requirements consider these two representations equal, define a normalization policy when constructing the record, such as:

```java
import java.math.BigDecimal;
import java.util.Objects;

record Amount(BigDecimal value) {
    Amount {
        value = Objects.requireNonNull(value, "value")
                       .stripTrailingZeros();
    }
}

System.out.println(
    new Amount(new BigDecimal("1.0"))
        .equals(new Amount(new BigDecimal("1.00")))
); // true
```

`stripTrailingZeros()` can change the display representation and `scale` of the value (for example, it may use powers of 10). Apply it when appropriate for the data contract. The key idea is normalizing the stored value before relying on the default `equals`.

## 5. Arrays: `Objects.equals` Is **Not** Deep Comparison

This is a frequent source of confusion for developers new to records:

```java
record Payload(byte[] bytes) {}

byte[] first = {1, 2, 3};
byte[] second = {1, 2, 3};

System.out.println(java.util.Arrays.equals(first, second)); // true
System.out.println(java.util.Objects.equals(first, second)); // false
System.out.println(
    new Payload(first).equals(new Payload(second))
); // false

System.out.println(
    new Payload(first).equals(new Payload(first))
); // true: using the same array
```

Distinguish clearly between:

- `Objects.equals(a, b)`: calls the component's `equals` and handles `null`. For arrays, the default `equals` checks reference identity.
- `Arrays.equals(a, b)`: compares corresponding elements of two arrays of the same type; has overloads for primitive and reference arrays.
- `Arrays.deepEquals(a, b)`: performs deep comparison when elements are nested arrays; applies to `Object[]`.
- `Objects.deepEquals(a, b)`: has deep comparison rules for arrays, **but is not the rule that records automatically apply** to reference components.

If a record represents "a byte sequence by content", you can explicitly implement equality and hashing along with defensive copying:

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

System.out.println(
    new ByteValue(new byte[] {1, 2})
        .equals(new ByteValue(new byte[] {1, 2}))
); // true
```

Pattern matching `instanceof` in the example became a standard feature in Java 16. The `ByteValue` record uses array content as its equality semantics and keeps `hashCode` consistent with `equals`. Calling `clone()` in both constructor and accessor prevents external code from directly mutating the stored array.

If an array is not strictly required, a simpler option is often representing the data as an immutable collection with value-based `equals`.

## 6. `equals` Depending on Mutable Component Objects

Record fields are `final`, yet the referenced object **may still be mutable**. Consequently, values observed via `Objects.equals` and `hashCode` can change over time.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record QueryKey(List<String> filters) {}

List<String> mutableFilters = new ArrayList<>(List.of("active"));
QueryKey key = new QueryKey(mutableFilters);
Map<QueryKey, String> cache = new HashMap<>();
cache.put(key, "result");

mutableFilters.add("premium");
// List.hashCode has changed; lookup by key may fail to find the old entry.
```

When a component is a `List`, `Objects.equals` uses `List.equals`. The record's default `hashCode` also derives from its components. If they change while the record serves as a `Map` key, the value-based key contract can break.

For lists of immutable types like `String`, make a defensive copy in the compact constructor:

```java
import java.util.List;

record QueryKey(List<String> filters) {
    QueryKey {
        filters = List.copyOf(filters);
    }
}
```

`List.copyOf` creates a list unmodifiable via the `List` API, preventing structural mutation through the original reference. This method disallows `null` elements and **does not deep-copy** mutable element objects. If elements are mutable classes, an appropriate immutability strategy is needed for the whole data structure.

## 7. Custom Component `equals` Determines the Outcome

A regular class that does not override `equals` inherits `Object`'s identity comparison behavior:

```java
final class Token {
    private final String code;

    Token(String code) {
        this.code = code;
    }
}

record Session(Token token) {}

System.out.println(
    new Session(new Token("abc")).equals(
        new Session(new Token("abc"))
    )
); // false: the two Tokens are different objects
```

In this case, the record **does not automatically compare the `code` field inside `Token`**. If value-based equality for tokens is desired, either model the token as a `record` or implement consistent `equals` and `hashCode` on `Token`.

Another note: if a component has a custom `equals` that violates reflexivity, symmetry, transitivity, or consistency, the enclosing record can suffer the same issue. A record cannot repair a broken `equals` contract in a component class.

## 8. Custom Accessors Do Not Alter Default Comparison

The values compared are the **component field values**, not the return values of overridden accessors. The following example illustrates why you should not try to use an accessor to normalize values:

```java
record Tag(String text) {
    @Override
    public String text() {
        return text.trim();
    }
}

Tag a = new Tag("green");
Tag b = new Tag(" green ");

System.out.println(a.text().equals(b.text())); // true
System.out.println(a.equals(b));               // false
```

Even though both accessors return `"green"`, the underlying values stored in the two `text` fields remain different. Having an accessor transform data can also break the record copy invariant. If `"green"` and `" green "` should be treated as the same value, normalize **in the constructor**:

```java
import java.util.Objects;

record Tag(String text) {
    Tag {
        text = Objects.requireNonNull(text, "text").trim();
    }
}

System.out.println(
    new Tag("green").equals(new Tag(" green "))
); // true
```

This leverages the default `equals` while keeping a consistent data representation.

## 9. Consequences for `hashCode`, `Set`, and `Map`

For a default record, `hashCode` is generated from the corresponding components and satisfies the contract:

```text
If a.equals(b) == true then a.hashCode() == b.hashCode().
The converse is not required to hold.
```

```java
import java.util.HashSet;
import java.util.Set;

record Role(String name) {}
record User(String login, Role role) {}

Set<User> users = new HashSet<>();
users.add(new User("lan", new Role("admin")));
users.add(new User("lan", new Role("admin")));
users.add(new User("lan", new Role("reader")));

System.out.println(users.size()); // 2
```

`Role` is a record and the two `Role("admin")` instances are equal, so the first two `User` instances are equal; `HashSet` keeps only one equivalent element. A different `role` value makes the third `User` unequal to the previous two.

If you write a custom `equals` for a record with an array or special class component, you must update `hashCode` consistently. Do not rely on specific numeric hash values or component processing orders produced by a particular JDK version: the specification only guarantees the contract, not a fixed hashing algorithm.

## 10. Checklist and Self-Check Questions

When choosing a reference component for a record, ask yourself in turn:

1. Does the component type already implement `equals` matching the business semantics, or does it still compare identity?
2. Is `null` valid? If not, is it checked with `Objects.requireNonNull`?
3. Does the component contain arrays or mutable objects that could alter equality and hashing semantics?
4. Do `List`, `Set`, `Map`, and `BigDecimal` have equality contracts suitable for the data being modeled?
5. Should normalization happen in the canonical constructor while keeping the default `equals`/`hashCode`?

**Self-Check Scenario**

```java
import java.math.BigDecimal;
import java.util.List;

record Item(String code, List<String> tags, BigDecimal price) {}

Item x = new Item("A", List.of("new", "hot"), new BigDecimal("2.0"));
Item y = new Item("A", List.of("new", "hot"), new BigDecimal("2.00"));
Item z = new Item("A", List.of("hot", "new"), new BigDecimal("2.0"));
```

- What does `x.equals(y)` return? **`false`**: the two `BigDecimal` values have different `scale`s.
- What does `x.equals(z)` return? **`false`**: `List` maintains ordered equality semantics.
- If all three components had equal values under `equals` and the same record class, what would the result be? **`true`**.

**Key Takeaway:** In the compiler-generated `equals(Object)` for a record, **reference** components are compared using `Objects.equals` semantics: `null`-safe while depending on the `equals` of the component object itself. Java does not automatically deep-compare the entire object graph. Designing components with value semantics and ensuring data stability are key to making records work properly.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, `equals`/`hashCode` contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java SE 26 API — `java.util.Objects.equals`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html#equals(java.lang.Object,java.lang.Object)).
- [Java Language Specification, §8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
