# Explicit Accessors and the Rule of Preserving Observed Values

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Each record component has a public compiler-generated accessor. For example, a `name` component produces a `name()` method to read its value. Records also allow explicitly declaring accessors when mutable data needs protection, such as returning a copy of an array.

When writing an explicit accessor, preserve its intended role: returning the value corresponding to the component. A record is expected to act as a *transparent carrier*: if a copy is created by passing the values obtained from the original record's accessors to the canonical constructor, that copy must equal the original record under `equals`. This is the **copy invariant** of records.

This lesson focuses on writing explicit accessors while preserving value semantics, especially when normalizing data and protecting arrays.

## 1. Accessors Auto-Generated from Record Components

Given the declaration:

```java
record User(String username, int age) {}
```

The compiler provides two public accessors with matching signatures:

```java
public String username()
public int age()
```

Usage:

```java
User user = new User("linh", 25);

System.out.println(user.username()); // linh
System.out.println(user.age());      // 25
```

Accessors have these properties:

- Method name matches the component name.
- Takes no parameters.
- Return type matches the component type.
- Declared `public` so the component can be read externally.
- When not explicitly declared, returns the component value stored in the record.

A record can explicitly declare an accessor in its class body. An explicit accessor must keep the exact name, take no parameters, have the matching return type, and be `public`:

```java
record User(String username, int age) {
    public String username() {
        return username;
    }
}
```

In this example, the explicit accessor still returns the exact stored value. The observable behavior of the record does not change.

## 2. Accessors Are Part of the Data Representation Contract

Records are designed so components describe an instance's data. Public accessors are how consumers retrieve those values. Therefore, an accessor should not silently return a value different from the stored component.

Example of why not to normalize in an accessor:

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

The original record stores `"  Linh  "`, whereas the copy constructed from the accessor stores only `"Linh"`. Under default `equals`, the two stored component values differ, so the two records are not equal.

This violates the copy invariant expectation: if a new record is created by passing the original record's accessor results to the canonical constructor, the new record must equal the original record under `equals`.

**Right approach:** normalize data upon record construction, in the canonical constructor, so the component field stores the normalized value immediately. The auto-generated accessor then returns the exact stored value:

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

The compact constructor receives the component parameters, allowing validation and reassignment before the compiler assigns them to component fields. Thus it is the appropriate place for validation, normalization, and enforcing invariants.

## 3. What Is the Copy Invariant?

The copy invariant describes consistency among accessors, the canonical constructor, and `equals`:

1. Read each component of a record via its public accessor.
2. Pass the read values to the canonical constructor to create a new record of the same type.
3. The new instance must equal the original instance under `equals`.

Example:

```java
record Coordinates(int x, int y) {}

Coordinates point = new Coordinates(10, 20);
Coordinates copy = new Coordinates(point.x(), point.y());

System.out.println(point.equals(copy)); // true
```

This is an important expectation for records because callers rely on components to copy, transform, or reconstruct values. An accessor returning data altered incompatibly with `equals` makes the record unpredictable.

The copy invariant does not mean the two reference variables must point to the same instance. The copy is a distinct instance, yet must be equal by value:

```java
System.out.println(point == copy);      // false
System.out.println(point.equals(copy)); // true
```

## 4. When Should You Declare an Explicit Accessor?

A classic case is a component referencing a mutable object that the record does not want callers to mutate directly. The accessor can return a *defensive copy*.

Example with an array:

```java
record BytePayload(byte[] bytes) {
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

This accessor does not return a direct reference to the internal array. Callers receive a new array and can modify the copy without directly modifying the array stored in the record.

However, overriding only the accessor is not enough to make a record immutable:

```java
record BytePayload(byte[] bytes) {
    public byte[] bytes() {
        return bytes.clone();
    }
}

byte[] source = {1, 2, 3};
BytePayload payload = new BytePayload(source);

source[0] = 99; // Still mutates internal array because constructor did not copy.
```

The input array remains the exact reference stored in the component. To protect both input and output, copying is needed in both the constructor and accessor.

## 5. Defensive Copying for Arrays Must Also Preserve the Copy Invariant

For array components, there is a catch: Java arrays use identity-based `Object.equals` and `Object.hashCode`, not content-based. If an accessor returns a copied array and the canonical constructor copies that array again, the two records hold two arrays with different references. Default `equals` will treat them as unequal.

Therefore, if an array represents a value compared by content, implement all four parts together:

- Constructor copies the input array.
- Accessor returns an array copy.
- `equals` compares array contents.
- `hashCode` computes from matching array contents.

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

Verification:

```java
byte[] input = {1, 2, 3};
BytePayload payload = new BytePayload(input);

input[0] = 99; // Does not affect internal array.

byte[] returned = payload.bytes();
returned[1] = 88; // Modifies only the returned copy.

System.out.println(Arrays.toString(payload.bytes())); // [1, 2, 3]

BytePayload copy = new BytePayload(payload.bytes());
System.out.println(payload.equals(copy)); // true
System.out.println(payload.hashCode() == copy.hashCode()); // true
```

In this design:

- Input is copied before storing.
- Internal array is not exposed via the accessor.
- Equality is by content and hash follows the same content.
- A copy constructed from the accessor still equals the original record, so the copy invariant holds.

This is a valid use of an explicit accessor because the returned value is a copy with the same content under the `equals` semantics defined by the record.

## 6. If a Component Is a Collection, Prefer Snapshotting in the Constructor

For collections containing immutable elements like `String`, you usually do not need an explicit accessor. Create an unmodifiable snapshot in the compact constructor:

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
```

The auto-generated accessor returns that unmodifiable snapshot list:

```java
List<String> source = new java.util.ArrayList<>(List.of("java"));
SearchQuery query = new SearchQuery(source);

source.add("records");
System.out.println(query.tags()); // [java]

// query.tags().add("streams"); // UnsupportedOperationException
```

If an explicit accessor is needed to make the snapshot-returning contract explicit, it can return `List.copyOf` of the component:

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

Because `List.equals` compares contents and `List.copyOf` preserves the same elements, a copy created from the accessor still equals the original record. However, once the constructor already stores an unmodifiable list, the auto-generated accessor is usually sufficient; only rewrite the accessor when there is a clear reason.

Note that `List.copyOf` is a shallow copy. If elements are mutable objects, external code can still mutate those elements' state. In that case, use immutable elements or create a deep snapshot tailored to the data domain.

## 7. Avoid Using Accessors to Mask or Transform Business Data

Accessors are not security boundaries, nor should they become places that alter component semantics.

For example, an accessor returning a masked string:

```java
record Credentials(String username, String password) {
    public String password() {
        return "<redacted>";
    }
}
```

This is not a safe way to protect passwords:

- The canonical constructor and component field still store the original password.
- The accessor can no longer provide the real value to business logic needing authentication.
- Creating a copy through accessors produces a record whose password is `"<redacted>"`, which does not equal the original record under default `equals`.
- Sensitive components can still be exposed via other access paths or logs.

Separate responsibilities: accessors return components per the data contract; logging or UI display uses a separate redacted representation. Do not use accessors to substitute for secret-protection mechanisms.

## 8. Notes on Explicit Accessors

| Task | Recommendation | Reason |
| --- | --- | --- |
| Returning immutable components such as `String`, `int`, `LocalDate` | Use auto-generated accessor | No extra logic needed. |
| Normalizing input data | Perform in canonical/compact constructor | Stored value and read value stay consistent. |
| Protecting mutable arrays | Copy in constructor and accessor; define content-based `equals`/`hashCode` if it is a value | Protects data and preserves copy invariant. |
| Protecting collections with immutable elements | Snapshot with `List.copyOf`, `Set.copyOf`, `Map.copyOf` in constructor | Auto-generated accessor can safely return the unmodifiable collection. |
| Masking sensitive data | Use a separate log view or display DTO | Accessors are not security boundaries. |
| Returning data formatted differently from the component | Avoid if it alters observed equality | Can break copy invariant and surprise callers. |

An explicit accessor should also avoid creating side state to cache values unrelated to components. Records do not allow arbitrary instance fields; a record's represented state must originate from its components.

## 9. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| Every record component gets a public compiler-generated accessor if not explicitly declared. | **True** | Name and return type match the component. |
| An explicit accessor can change its name or accept extra parameters. | **False** | It must preserve the component's accessor signature. |
| You can normalize data in an accessor without affecting the record. | **False** | Values read from accessors used to reconstruct a copy can differ from stored components. |
| Normalizing in the compact constructor ensures the auto-generated accessor returns normalized values. | **True** | Components are stored after constructor parameters are normalized. |
| An accessor returning an array copy is always compatible with default `equals`. | **False** | Arrays compare by identity by default; content equality/hash is needed if that is the desired semantics. |
| Copying an array only in the accessor is enough to protect a record. | **False** | The input array can still be mutated if the constructor does not copy it. |
| `List.copyOf` deeply protects all objects inside the list. | **False** | It protects collection structure, without deep-copying elements. |
| The copy invariant requires the copy to be the exact same instance as the original record. | **False** | The copy is a different instance, yet must equal the original under `equals`. |

## 10. Checklist When Writing Explicit Accessors

1. Does the accessor have the exact name, zero parameters, matching return type, and `public` visibility?
2. Does the returned value accurately represent the stored component?
3. If the accessor returns a copy, is the copy equal to the component under `equals` semantics?
4. Does constructing a new record from all accessors preserve the copy invariant?
5. If the component is mutable, did the constructor copy the input?
6. Does the accessor expose an internal mutable reference to callers?
7. If customizing `equals` and `hashCode`, are both methods consistent?
8. Is the accessor being used to normalize, redact data, or change semantics that belong in a constructor or log view?

**Key Takeaway:** Explicit accessors are useful for returning defensive copies, provided they uphold the component contract and copy invariant. Normalize data in canonical/compact constructors; for arrays, combine defensive copying in both constructor and accessor with content-based `equals`/`hashCode`; for collections with immutable elements, prefer constructor snapshots and auto-generated accessors.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, accessor methods and copy invariant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java Language Specification, Section 8.10 — Record Classes and record component accessors](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
