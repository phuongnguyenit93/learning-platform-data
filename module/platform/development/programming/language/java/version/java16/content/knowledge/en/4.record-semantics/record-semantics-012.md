# The Record Copy Invariant from Its Own Accessors

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records are designed as *transparent carriers* for values: named components, public accessors to read components, and default `equals` to compare data. This transparency is expressed through the **copy invariant**: if you take the values from a record's accessors and pass them to the canonical constructor to create a new record of the same type, the new record must equal the original record under `equals`.

This rule has practical importance when using records for copying, mapping, testing, or passing data across application layers. Explicit accessors, normalizing constructors, and defensive copying all must be designed so the invariant holds.

## 1. Statement of the Copy Invariant

For a record `R` with components `c1`, `c2`, ..., `cn` and an instance `r`, the copy invariant requires:

```java
R copy = new R(r.c1(), r.c2(), ..., r.cn());

assert r.equals(copy);
```

In other words:

1. Call the public accessor for each component on the original instance.
2. Pass the obtained values into the canonical constructor of the same record.
3. The new instance must equal the original instance under `equals`.

This is value equality, not object identity. The copy is typically a distinct instance:

```java
record Point(int x, int y) {}

Point original = new Point(10, 20);
Point copy = new Point(original.x(), original.y());

System.out.println(original == copy);      // false
System.out.println(original.equals(copy)); // true
```

The copy invariant does not require `original` and `copy` to share identity. It requires that the data exposed by the record through its accessors suffices to reconstruct an equivalent value.

## 2. Why Is This Invariant Important?

A record is defined by its components. Consumers rely on accessors to:

- Create a copy with the same value.
- Convert data to another record or DTO.
- Build test data from an existing instance.
- Feed components into a serializer or mapper.
- Compare two instances without knowing internal implementation details.

If accessors return data transformed incompatibly with `equals`, these operations become unpredictable. An object might expose values through accessors yet fail to be reconstructed from those very values.

Example with standard accessors:

```java
record UserProfile(String username, int age) {}

UserProfile user = new UserProfile("linh", 25);
UserProfile recreated =
    new UserProfile(user.username(), user.age());

System.out.println(user.equals(recreated)); // true
```

This is the expected behavior: the readable components are the exact data defining the record's value.

## 3. Data-Transforming Accessors Can Break the Invariant

Do not use an accessor to silently normalize a component if the canonical constructor still stores the original value:

```java
record DisplayName(String value) {
    public String value() {
        return value.strip();
    }
}

DisplayName original = new DisplayName("  Linh  ");
DisplayName copy = new DisplayName(original.value());

System.out.println(original.value()); // Linh
System.out.println(copy.value());     // Linh
System.out.println(original.equals(copy)); // false
```

The original instance stores `"  Linh  "`, whereas the copy stores `"Linh"`. The accessor advertised a value insufficient to reconstruct the stored component. Default `equals` compares the two stored values, yielding `false`.

### Normalize in the Constructor

If business rules require trimming leading and trailing whitespace, normalize before the value is stored in the component:

```java
import java.util.Objects;

record DisplayName(String value) {
    DisplayName {
        value = Objects.requireNonNull(value, "value").strip();
    }
}

DisplayName original = new DisplayName("  Linh  ");
DisplayName copy = new DisplayName(original.value());

System.out.println(original.value()); // Linh
System.out.println(original.equals(copy)); // true
```

The compact constructor receives component parameters and allows validating or reassigning parameters before the compiler assigns them to component fields. After normalization, the auto-generated accessor returns the exact stored value. Therefore reconstructing the record from accessors preserves equality.

This is usually the clearest design: the constructor establishes valid values, and accessors read them.

## 4. Accessors Returning Defensive Copies Can Still Preserve the Invariant

Accessors are not required to return the same internal reference. When a component is a mutable object, an accessor can return a copy to protect internal state. The requirement is that the returned copy has equality semantics matching the stored component.

For a collection holding immutable elements like `String`, you can create a snapshot in the constructor:

```java
import java.util.List;
import java.util.Objects;

record SearchQuery(List<String> tags) {
    SearchQuery {
        tags = List.copyOf(
            Objects.requireNonNull(tags, "tags")
        );
    }
}

SearchQuery original =
    new SearchQuery(List.of("java", "records"));
SearchQuery copy = new SearchQuery(original.tags());

System.out.println(original.equals(copy)); // true
```

`List.copyOf` returns a list unmodifiable via the `List` API. `List.equals` compares element contents and order, so a record reconstructed from the accessor still equals the original record.

If an explicit accessor returns another snapshot:

```java
record SearchQuery(List<String> tags) {
    SearchQuery {
        tags = List.copyOf(tags);
    }

    public List<String> tags() {
        return List.copyOf(tags);
    }
}
```

The copy invariant still holds because the two lists have the same elements under `List.equals`. However, when the constructor already stores an unmodifiable list, the auto-generated accessor is usually enough; only rewrite the accessor if there is a specific reason.

Note that `List.copyOf` is a shallow snapshot. If elements are mutable objects, the copied list still holds references to those exact objects. For deep state stability, use immutable elements or deep-copy according to the data structure.

## 5. Array Components Need Coordinated Handling with `equals` and `hashCode`

Java arrays do not override `Object.equals` and `Object.hashCode`. Thus, a default record holding an array compares components by array identity, not content.

If the accessor returns an array copy, the copy invariant breaks when still using default `equals`:

```java
record BytePayload(byte[] bytes) {
    public byte[] bytes() {
        return bytes.clone();
    }
}

BytePayload original = new BytePayload(new byte[] {1, 2, 3});
BytePayload copy = new BytePayload(original.bytes());

System.out.println(original.equals(copy)); // false
```

The accessor creates a new array. The canonical constructor stores that new array reference. The two arrays have identical contents yet different identities, so array `Object.equals` returns `false`.

If the array represents a value by content, combine four actions:

- Copy the input array in the constructor.
- Return a copy from the accessor.
- Use `Arrays.equals` to compare contents.
- Use `Arrays.hashCode` to produce a consistent hash code.

Complete example:

```java
import java.util.Arrays;
import java.util.Objects;

record BytePayload(byte[] bytes) {
    BytePayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return this == other
            || (other instanceof BytePayload that
                && Arrays.equals(this.bytes, that.bytes));
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
```

Checking the invariant:

```java
byte[] source = {1, 2, 3};
BytePayload original = new BytePayload(source);

source[0] = 99; // Does not alter internal state.

byte[] exposed = original.bytes();
exposed[1] = 88; // Modifies only the copy returned by accessor.

BytePayload copy = new BytePayload(original.bytes());

System.out.println(original.equals(copy)); // true
System.out.println(original.hashCode() == copy.hashCode()); // true
System.out.println(Arrays.toString(original.bytes())); // [1, 2, 3]
```

Here the accessor returns a new array, yet `Arrays.equals` compares contents. The copy created via the canonical constructor therefore still equals the original record. `hashCode` also uses content semantics, satisfying the `equals`/`hashCode` contract.

For nested arrays, use the matching `Arrays.deepEquals` and `Arrays.deepHashCode` pair, along with deep copying if sub-arrays must also be protected.

## 6. Do Not Use Accessors to Mask Sensitive Data

Accessors are not redaction APIs. Returning a masked string can prevent a copy built from accessors from equaling the original record:

```java
record Credentials(String username, String password) {
    public String password() {
        return "<redacted>";
    }
}

Credentials original =
    new Credentials("linh", "secret-value");
Credentials copy =
    new Credentials(original.username(), original.password());

System.out.println(original.equals(copy)); // false
```

The original record stores the real password; the copy stores `"<redacted>"`. Besides breaking the copy invariant, this prevents business logic from reading the real value through the accessor.

Keep accessors true to the data contract and create a separate type for display or logging:

```java
record Credentials(String username, String password) {}
record CredentialsLogView(String username, String passwordStatus) {}

CredentialsLogView toLogView(Credentials credentials) {
    return new CredentialsLogView(
        credentials.username(),
        "REDACTED"
    );
}
```

The log view holds only approved display information. The data record keeps accessors reflecting its components; do not overload an accessor to both hide secrets and serve as a data reader.

## 7. Copy Invariant and Custom `equals`/`hashCode`

Records permit explicitly declaring `equals` and `hashCode`. When customizing, ensure:

1. A new record created from the original record's accessors equals the original record under `equals`.
2. If two records are equal under `equals`, they have the same `hashCode`.
3. Equality accurately reflects the record's value meaning, including rules for each component.

An accessor returning a copy does not automatically break the invariant. Trouble only arises when that copy is treated as unequal under the active `equals`. For example, with arrays, a copy has a different identity yet the same contents; hence content-based equality is needed.

Similarly, if an accessor transforms data, `equals` could be designed around the same normalized form. However, this complicates the contract. In most cases, normalize in the canonical constructor so accessors directly return the stored normalized value.

## 8. How to Test the Copy Invariant

For each record, construct a copy by calling the canonical constructor with its accessors and verify equality:

```java
record Person(String name, int age) {}

Person original = new Person("Linh", 25);
Person copy = new Person(original.name(), original.age());

if (!original.equals(copy)) {
    throw new AssertionError("Record copy invariant violated");
}

if (original.hashCode() != copy.hashCode()) {
    throw new AssertionError("Equal records must have equal hash codes");
}
```

For records with multiple components, pass all accessors to the constructor in the exact component declaration order. Tests should cover:

- Boundary values and `null` cases if permitted by the constructor.
- Data normalized in compact/canonical constructors.
- Snapshotted collections and their inner elements.
- Arrays copied in constructors and accessors.
- Whether explicit accessors return data equivalent to components.
- Whether custom `equals` and `hashCode` share the same semantics.

The copy invariant does not replace business invariant tests or security tests. It focuses on verifying consistency among accessors, constructors, and equality.

## 9. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| The copy invariant requires the copy to be the same instance as the original record. | **False** | The copy is a new instance, yet must be equal under `equals`. |
| Auto-generated accessors typically return the component stored by the constructor. | **True** | With default accessors, the read value reflects the component. |
| You can normalize data in an accessor without considering `equals`. | **False** | A copy constructed from accessors can differ from the stored value. |
| Normalizing in the compact constructor usually helps preserve the invariant. | **True** | Values are normalized before storing; accessors return that exact value. |
| An accessor returning a copy always violates the copy invariant. | **False** | A copy remains valid if component equality treats it as the same value. |
| An array accessor returning `clone()` is still compatible with default `equals`. | **False** | Arrays compare by identity; custom content-based equality is needed if desired. |
| Overriding an accessor to mask passwords is a proper redaction technique. | **False** | It breaks the component-reading contract and can break the copy invariant. |
| The copy invariant guarantees a deeply immutable object graph. | **False** | It only governs the relationship among accessors, constructors, and equality. |

## 10. Checklist for Designing Records That Preserve the Copy Invariant

1. Do accessors return values representing their corresponding components?
2. Is data normalized in canonical/compact constructors rather than in accessors?
3. Does creating a new record from all accessors produce a record equal to the original?
4. If an accessor returns a defensive copy, does the component type use content-based or identity-based equality?
5. For arrays, are defensive copying, `Arrays.equals`, and `Arrays.hashCode` combined?
6. For collections, does the snapshot retain the same contents and are elements immutable?
7. If customizing `equals` and `hashCode`, are they consistent and reflecting the same semantics?
8. Are accessors being used for redaction or returning a representation different from component data?

**Key Takeaway:** The copy invariant requires that a record can be reconstructed from its own accessors and remain equal to the original record under `equals`. Normalize data in constructors; return defensive copies only when equality still recognizes the copy as the same value; for arrays, coordinate accessor, constructor, `equals`, and `hashCode`. This is the foundation for records fulfilling their role as transparent data carriers in modern Java.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, record component accessors and copy invariant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java Language Specification, Section 8.10 — Record Classes and record component accessors](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
