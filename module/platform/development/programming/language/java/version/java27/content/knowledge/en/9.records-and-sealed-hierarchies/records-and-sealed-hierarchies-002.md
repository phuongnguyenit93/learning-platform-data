# Canonical Constructors and Compact Constructors in Records

In Java 27, a `record` is a kind of class intended for data described by a fixed set of **record components**. For example, `record Point(int x, int y)` states that a point has two components, `x` and `y`. Java automatically generates the boilerplate commonly written by hand in data-carrying classes: `private final` fields, accessors, `equals`, `hashCode`, `toString`, and the **canonical constructor**.

However, in real-world applications, input data is not always valid or already in normalized form. An email address might have leading or trailing whitespace; a numeric range might have `start > end`; a passed-in list might be modified after the object is created. In these situations, a record needs a checkpoint to **validate** and **normalize** data.

This lesson belongs to the chapter **Records and Sealed Hierarchies**, in the module **JAVA_VERSION_JAVA27 – Java 27 and Related Knowledge**. The content focuses on the two ways to define a **canonical constructor**: the full form (*normal canonical constructor*) and the shorthand form (*compact constructor*). Both are stable Java features that continue to be supported in Java SE 27; preview features do not need to be enabled to use them.

## 1. Recap: how does a record describe data?

Consider a simple record:

```java
public record Point(int x, int y) {
}
```

In the header `(int x, int y)`, `x` and `y` are **record components**. For each component, Java provides a corresponding `private final` field and a `public` accessor with the same name. Therefore, callers use `point.x()` and `point.y()`, not auto-generated getters like `getX()`.

```java
Point point = new Point(3, 5);

System.out.println(point.x());       // 3
System.out.println(point.y());       // 5
System.out.println(point);           // Point[x=3, y=5]
System.out.println(point.equals(new Point(3, 5))); // true
```

Record fields are `final` and cannot be reassigned after initialization. A record itself is also implicitly a `final` class, so it cannot be subclassed. A record can `implements` interfaces, including a `sealed` interface if permitted in the hierarchy, though this **does not change** the constructor rules covered here.

Note: the `final` modifier on fields does not make an object with reference components such as `List` or arrays deeply immutable. Defensive copying is explained in section 8.

## 2. What is a canonical constructor?

The **canonical constructor** is the constructor whose parameters correspond to **all record components in the exact same order**. It serves as the central initialization path of the record, ensuring each component field receives a value.

For the record:

```java
record Coordinate(double latitude, double longitude) {}
```

The canonical constructor has the corresponding parameters `(double latitude, double longitude)`. If no constructor is declared, Java generates the canonical constructor automatically. In terms of data assignment semantics, it is equivalent to:

```java
record Coordinate(double latitude, double longitude) {
    Coordinate(double latitude, double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }
}
```

The two code snippets above are **two alternative versions**; do not write both constructors in the same record.

A canonical constructor can exist in three forms:

1. **Implicit canonical constructor:** no constructor is written; the compiler generates it automatically.
2. **Explicit normal canonical constructor:** the full parameter list is written out and component fields are assigned explicitly.
3. **Compact canonical constructor:** only the record name and body are written; the compiler provides the parameter list and assigns the fields automatically after the body completes normally.

In all three cases, the goal is to produce a complete record from determined component values.

## 3. Implicit canonical constructor: when is nothing else needed?

If input data does not require normalization or business-rule validation, the minimal declaration is sufficient:

```java
public record Pixel(int red, int green, int blue) {}
```

Callers can create `new Pixel(256, -10, 500)` because **the record does not guess** the 0–255 business bounds. The compiler only checks that the passed arguments match the `int` type.

This leads to the rule:

> Not writing a constructor is valid when every value of the component types is acceptable; if only a subset of the domain is valid, validation must happen at the initialization boundary.

When a record must enforce invariants, such as all three color channels being within 0–255, you should add an **explicit canonical constructor**.

## 4. Normal canonical constructor: full declaration

A normal canonical constructor declares the full parameter list, and each parameter's name must match the corresponding component name:

```java
public record Pixel(int red, int green, int blue) {
    public Pixel(int red, int green, int blue) {
        requireChannel(red);
        requireChannel(green);
        requireChannel(blue);

        this.red = red;
        this.green = green;
        this.blue = blue;
    }

    private static void requireChannel(int value) {
        if (value < 0 || value > 255) {
            throw new IllegalArgumentException("Channel must be 0..255");
        }
    }
}
```

This constructor is **canonical** because its parameter list matches the record header in order, types, and names. It validates the data before assigning the component fields. If a value is invalid, `IllegalArgumentException` is thrown and the object is not successfully created.

Characteristics of the normal form:

- Writes out a parameter list identical to the record header.
- Initializes each component field once according to **definite assignment** rules; the compiler reports an error if a field remains uninitialized along any path that can complete the constructor.
- Can normalize data by computing values beforehand and then assigning them to fields, though you must explicitly write `this.component = ...`.
- Suitable when you want to show the assignment steps explicitly, or when the initialization body is complex enough that explicit assignment syntax makes it easier to read.

Example of normalization in a normal canonical constructor:

```java
import java.util.Objects;

public record Category(String code, String title) {
    public Category(String code, String title) {
        String cleanCode = Objects.requireNonNull(code).strip();
        String cleanTitle = Objects.requireNonNull(title).strip();

        if (cleanCode.isEmpty() || cleanTitle.isEmpty()) {
            throw new IllegalArgumentException("Blank category data");
        }

        this.code = cleanCode;
        this.title = cleanTitle;
    }
}
```

Note: a normal canonical constructor **must not** declare a `throws` clause, must not be a generic constructor, and must not contain an explicit constructor invocation such as `this(...)` or `super(...)`. To handle invalid data, unchecked exceptions such as `IllegalArgumentException` are typically thrown. If an API needs to handle checked exceptions, consider a factory method with an explicit `throws` clause rather than trying to add `throws` to the canonical constructor.

## 5. Compact constructor: shorthand syntax, still canonical

A compact constructor omits the `(parameters)` part in its declaration, yet still implicitly receives parameters with the same names as the record components.

```java
public record Pixel(int red, int green, int blue) {
    public Pixel {
        requireChannel(red);
        requireChannel(green);
        requireChannel(blue);
    }

    private static void requireChannel(int value) {
        if (value < 0 || value > 255) {
            throw new IllegalArgumentException("Channel must be 0..255");
        }
    }
}
```

This is an **alternative version** of the `Pixel` example in section 4. The key difference is that the compact constructor body **does not contain** the statements:

```java
this.red = red;
this.green = green;
this.blue = blue;
```

Those assignments are inserted implicitly by the compiler **after the compact constructor body completes normally**, in the exact order of the record components in the header. Thus, it is a convenient place to validate inputs before the data becomes the record's state.

### 5.1. Execution flow of a compact constructor

```text
new Pixel(10, 20, 30)
        |
        v
Create implicit parameters:
red=10, green=20, blue=30
        |
        v
Run body: validate / normalize parameters
        |
        +-- exception --> Record creation fails
        |
        v
Body completes normally
        |
        v
Compiler assigns:
this.red = red;
this.green = green;
this.blue = blue;
        |
        v
Record is initialized successfully
```

The name `red` inside the compact constructor refers to the **implicit parameter**, not direct access to an uninitialized field. That is why you can modify the parameter before the compiler performs the final assignment.

### 5.2. Normalizing by reassigning parameters

Example of a product code that needs extra whitespace trimmed and conversion to uppercase:

```java
import java.util.Locale;
import java.util.Objects;

public record ProductCode(String value) {
    public ProductCode {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z0-9_-]{3,20}")) {
            throw new IllegalArgumentException("Invalid product code");
        }
    }
}
```

Usage:

```java
ProductCode code = new ProductCode(" ab-12 ");
System.out.println(code.value()); // AB-12
```

The assignment `value = ...` only reassigns the **parameter**. Once the body finishes, the compiler assigns the normalized result to `this.value`. In the normal form, you would have to write the field assignment yourself.

**This is the central distinction:** a compact constructor contains validation/normalization code; a normal canonical constructor contains both validation/normalization **and** the field assignment statements.

## 6. Comparing the two declaration styles

| Criterion | Normal canonical constructor | Compact constructor |
| --- | --- | --- |
| Syntax | `Record(Type a, Type b) { ... }` | `Record { ... }` |
| Parameter list | Written explicitly; names and types match components | Provided implicitly by the compiler |
| Value validation | Supported | Supported |
| Value normalization | Supported | Supported, typically by reassigning parameters |
| Assigning component fields | Developer assigns them following the rules | Compiler assigns automatically after body completes |
| Direct assignment `this.component` | Allowed during proper initialization | Prohibited inside the compact body |
| Can be the canonical of a public record | Yes, if declared `public` | Yes, if declared `public` |
| Use case | Wanting explicit control and visibility over initialization | Preferred for clear, low-boilerplate validation/normalization |

Both forms are **canonical constructors**; a compact constructor is not an auxiliary constructor and does not create a separate initialization path.

## 7. Mandatory compilation rules

### 7.1. Cannot have two canonical constructors at the same time

The following snippet is invalid because both constructors represent the same canonical signature:

```java
record Point(int x, int y) {
    Point {
        // compact canonical
    }

    // Error: a compact canonical constructor already exists
    // Point(int x, int y) {
    //     this.x = x;
    //     this.y = y;
    // }
}
```

Choose **one** form: normal or compact. You cannot combine them to "validate in compact and assign fields in normal".

### 7.2. Normal canonical constructor must match names, types, and order

For `record Person(String name, int age)`, a valid full constructor must use `(String name, int age)`.

```java
record Person(String name, int age) {
    Person(String name, int age) {
        this.name = name;
        this.age = age;
    }
}
```

Renaming the parameter `name` to `fullName` in this constructor is **invalid**. With the same type list, the compiler recognizes it as a canonical declaration and requires parameter names to match the components. Changing the parameter order might form a constructor with a different signature (when the types differ), but that is no longer a canonical constructor and must obey the non-canonical constructor rules in section 9.

If the last component is varargs, the corresponding canonical parameter must also be declared as varargs. For example, with the header `record Tags(String category, String... labels)`, the normal canonical constructor is written `Tags(String category, String... labels)`.

### 7.3. Compact constructor must not assign component fields directly

This code is invalid:

```java
record Point(int x, int y) {
    Point {
        // this.x = x; // Compilation error: assigning component field in compact constructor
        // this.y = y; // Compilation error
    }
}
```

The compiler assigns them automatically. If you want to change a value, only reassign the parameter `x` or `y`:

```java
record NonNegativePoint(int x, int y) {
    NonNegativePoint {
        x = Math.max(0, x);
        y = Math.max(0, y);
    }
}
```

### 7.4. No `return` or other constructor calls in a compact body

A compact constructor must not contain a `return` statement, not even `return;`. When an input condition fails, throw an appropriate exception instead of exiting the constructor with `return`.

The compact body also must not contain an explicit constructor invocation such as `this(...)` or `super(...)`. Since this is the **canonical** constructor, it cannot delegate initialization responsibility to another constructor in that way.

### 7.5. Visibility rules

An explicitly declared canonical constructor must have access **at least as permissive as the record's access level**. For example, a public record must have a public canonical constructor:

```java
public record UserId(long value) {
    public UserId {
        if (value <= 0) {
            throw new IllegalArgumentException("User ID must be positive");
        }
    }
}
```

If `public` is omitted before the `UserId` compact constructor in a public record, the declaration causes a compilation error. For a non-public (package-private) top-level record, the canonical constructor cannot be declared `private`; package-private or `public` is valid. For nested records, the record's visibility may differ, but the rule against narrowing access still applies per the JLS.

A compiler-generated canonical constructor has the same access level as the record.

### 7.6. Canonical constructors cannot have a `throws` clause

The Java SE 27 JLS forbids a `throws` clause on a normal canonical constructor; the compact form has no syntactic position for such a declaration. You cannot write a canonical constructor with `throws IOException` to push a checked exception onto callers.

You can throw `IllegalArgumentException`, `NullPointerException`, or other appropriate unchecked exceptions. If initialization depends on I/O that may throw a checked exception, perform it in an external factory or service, then pass the processed data into the record.

## 8. Defensive copying: protecting a record's shallow immutability

Record fields are `private final`, yet if a component holds a mutable object, that object's contents can still be modified. This is a practical issue for many records that hold lists, maps, or arrays.

### 8.1. Incorrect example: keeping the caller's list reference

```java
import java.util.ArrayList;
import java.util.List;

record Course(String name, List<String> lessons) {}

List<String> source = new ArrayList<>(List.of("Intro"));
Course course = new Course("Java 27", source);
source.add("Records");

System.out.println(course.lessons()); // [Intro, Records]
```

The code that created the record was able to mutate the state observed through the record after construction, even though `lessons` is a `final` field.

### 8.2. Using a compact constructor to create a snapshot

```java
import java.util.List;
import java.util.Objects;

public record Course(String name, List<String> lessons) {
    public Course {
        name = Objects.requireNonNull(name, "name").strip();
        if (name.isBlank()) {
            throw new IllegalArgumentException("Course name is blank");
        }

        lessons = List.copyOf(Objects.requireNonNull(lessons, "lessons"));
    }
}
```

`List.copyOf` produces an unmodifiable list whose `String` elements are also immutable. Given a mutable `ArrayList` as input, the record's list will not reflect subsequent structural changes to that `ArrayList`; callers also cannot invoke `course.lessons().add(...)` to mutate the snapshot. `List.copyOf` rejects null elements.

Usage example:

```java
List<String> source = new java.util.ArrayList<>(List.of("Intro"));
Course course = new Course(" Java 27 ", source);

source.add("Extra");
System.out.println(course.name());    // Java 27
System.out.println(course.lessons()); // [Intro]
```

Note: `List.copyOf` protects **the collection structure**, not by deep-copying each element. If elements belong to a mutable class, the data inside those elements can still be mutated. Choose immutable element types or perform intentional deep copying.

### 8.3. Arrays as record components require extra care

With arrays, not only the constructor but also the accessor can expose internal data:

```java
import java.util.Objects;

public record BytePayload(byte[] data) {
    public BytePayload {
        data = Objects.requireNonNull(data, "data").clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }
}
```

The compact constructor clones the input; the accessor returns another clone, preventing external code from mutating the internal array. However, the generated `equals` and `hashCode` for a record containing an array still rely on the component value per Java rules; arrays default to comparing **references**, rather than automatically comparing element contents. Thus, two `BytePayload` instances holding different byte arrays with identical contents are not automatically equal under `equals`. For value types where content comparison is desired, consider a suitable representation or explicitly implement a comparison policy (consistent with `hashCode` and the accessor).

## 9. Non-canonical record constructors: must delegate toward canonical

A record may have **non-canonical constructors** to provide default values or convenience for callers. An auxiliary constructor cannot directly set component fields as an independent initialization path; it must **delegate to another constructor of the same record via `this(...)`**, ultimately reaching the canonical constructor.

```java
public record PageRequest(int page, int size) {
    public PageRequest {
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }
        if (size <= 0 || size > 200) {
            throw new IllegalArgumentException("size must be 1..200");
        }
    }

    public PageRequest(int page) {
        this(page, 20); // Auxiliary constructor delegates to canonical
    }
}
```

`new PageRequest(2)` also passes through all checks in the canonical constructor. This design avoids duplicating validation rules and ensures no initialization path bypasses invariants.

**Note for Java 27:** Constructor bodies in current Java may allow certain valid statements before an explicit constructor invocation, under the rules of *flexible constructor bodies*. Therefore, the rule for records should not be stated as "`this(...)` must always be the very first statement" in all cases. The accurate requirement for records is that a **non-canonical constructor must contain an alternate constructor invocation**, obeying the initialization rules of the JLS. For simple cases, placing `this(...)` at the very beginning as shown in the example is clearest.

Do not declare both normal and compact canonical constructors in the same record. An auxiliary constructor is only valid when its signature differs from the canonical one.

## 10. Validation vs. normalization: choosing clear business behavior

**Validation** rejects invalid values. **Normalization** transforms permitted inputs into a canonical representation. Compact constructors support both, though choosing the policy is the designer's responsibility.

### 10.1. Checking numeric ranges

```java
public record ClosedRange(int start, int end) {
    public ClosedRange {
        if (start > end) {
            throw new IllegalArgumentException("start must be <= end");
        }
    }

    public boolean contains(int value) {
        return start <= value && value <= end;
    }
}
```

We **reject** `new ClosedRange(10, 5)`. If the domain has a reason to allow swapping endpoints, you can normalize instead of throwing an exception, provided that convention is clearly documented for API consumers.

### 10.2. Normalizing monetary values without relying on binary floating-point numbers

```java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Objects;

public record Money(String currency, BigDecimal amount) {
    public Money {
        currency = Objects.requireNonNull(currency, "currency")
                .strip()
                .toUpperCase(Locale.ROOT);
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code");
        }

        amount = Objects.requireNonNull(amount, "amount");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
    }
}
```

This example focuses on how constructors protect data and is **not a complete Money type for financial products**: a three-letter code does not prove membership in a valid currency catalog; decimal places and rounding policies must be defined by the business domain. `BigDecimal` is an immutable type, suitable for holding the value component without defensive copying.

If you also want to normalize the `scale`, you must decide whether rounding is allowed. Do not silently call `setScale(2)` for every currency without an established rule.

### 10.3. Considering idempotence of normalization

For a normalized record, the result of `new R(r.component1(), ...)` should represent the same data as `r`. For example, `strip()` usually yields a stable result when reapplied. Avoid accessors returning data different from the stored component or inconsistent normalization that causes copying the record to produce unexpected state.

## 11. Interaction with `equals`, `hashCode`, `toString`, and accessors

Records automatically provide these methods based on **component fields**. Constructors affect their outcomes by determining the values written into the component fields.

```java
public record Tag(String value) {
    public Tag {
        value = value.strip().toLowerCase(java.util.Locale.ROOT);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Blank tag");
        }
    }
}
```

```java
Tag a = new Tag(" JAVA ");
Tag b = new Tag("java");

System.out.println(a.value());   // java
System.out.println(a.equals(b)); // true
```

Two different inputs are converted into the same canonical representation, so the records compare equal. If the value can be null, check before calling `strip()`, for instance with `Objects.requireNonNull`; omitting the check throws `NullPointerException` when null appears.

Do not override an accessor to present a transformed value different from the component field in a way that breaks record copying expectations. The JLS describes the expected property that when copying a record via its accessors and calling the canonical constructor, the copy should be equivalent under `equals` to the original (given proper implementation). If a different presentation is needed, use a dedicated method rather than changing the accessor's meaning.

Do not mistake `toString()` for a mechanism that protects sensitive data: the auto-generated form can include component values in the output string. Do not put secrets such as tokens or passwords into a record and then log `toString()` by default. Consider separate types and logging policies when security is required.

## 12. How do records and sealed hierarchies relate?

`record` and `sealed` solve **two different problems**:

- `record` describes state using components; the canonical constructor protects the creation of **a single value**.
- `sealed interface` or `sealed class` restricts the set of types that may directly implement or extend it.

They can work together to model data with a finite set of variants:

```java
public sealed interface PaymentResult
        permits PaymentResult.Success, PaymentResult.Failure {

    record Success(String receiptId) implements PaymentResult {
        public Success {
            if (receiptId == null || receiptId.isBlank()) {
                throw new IllegalArgumentException("Blank receiptId");
            }
        }
    }

    record Failure(String reason) implements PaymentResult {
        public Failure {
            if (reason == null || reason.isBlank()) {
                throw new IllegalArgumentException("Blank reason");
            }
        }
    }
}
```

Here, `PaymentResult` restricts the direct variants; the canonical compact constructors of each record protect the component values for each variant. Nested records are implicitly static, and records are implicitly final, matching Java's requirement that a direct implementation of a sealed interface must be `final`, `sealed`, or `non-sealed`.

This is only an example connecting to the chapter title; this lesson does not require using `sealed` for a record to have a valid canonical constructor.

## 13. An end-to-end runnable example

Save the following content into a file named `Demo.java`. The example includes a public class as the entry point and a package-private record in the same file:

```java
import java.util.List;
import java.util.Objects;

record Enrollment(String student, List<String> subjects) {
    Enrollment {
        student = Objects.requireNonNull(student, "student").strip();
        if (student.isBlank()) {
            throw new IllegalArgumentException("Student name is blank");
        }
        subjects = List.copyOf(Objects.requireNonNull(subjects, "subjects"));
    }

    Enrollment(String student) {
        this(student, List.of());
    }
}

public class Demo {
    public static void main(String[] args) {
        Enrollment first = new Enrollment(
                "  Lan  ", List.of("Java", "SQL"));
        Enrollment second = new Enrollment("Lan");

        System.out.println(first.student());   // Lan
        System.out.println(first.subjects()); // [Java, SQL]
        System.out.println(second.subjects()); // []

        try {
            new Enrollment("   ");
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage()); // Student name is blank
        }
    }
}
```

Compile and run with JDK 27:

```shell
javac Demo.java
java Demo
```

No `--enable-preview` flag is needed, because records, normal canonical constructors, and compact constructors are all stable features. Notice that both the two-parameter constructor and the one-parameter constructor lead to the same validation path of the compact canonical constructor.

## 14. Common mistakes and fixes

| Situation | Result/Issue | Fix |
| --- | --- | --- |
| Public record with non-public canonical constructor | Compilation error due to reduced visibility | Declare `public RecordName { ... }` or `public RecordName(...)` |
| Writing both normal and compact canonical constructors | Duplicate constructor signature error | Choose one canonical form |
| Normal canonical uses parameter names different from components | Compilation error | Use the exact component names and types |
| Normal canonical does not assign all component fields | Definite assignment error | Initialize all fields before the constructor completes normally |
| Compact constructor assigns `this.component` | Compilation error | Reassign the parameter `component = ...` |
| Compact constructor contains `return` | Compilation error | Use conditions/exceptions and let the body complete normally |
| Auxiliary constructor does not contain `this(...)` | Compilation error | Delegate to another constructor of the record |
| Adding `throws IOException` to canonical constructor | Compilation error | Perform I/O externally; consider a factory |
| Mutable `List` input kept directly | Caller can mutate data later | Use `List.copyOf`, and also review element types |
| Array component copied only in constructor | Default accessor still exposes the array | Override accessor to clone; consider `equals`/`hashCode` |
| Using `record` and assuming all data is valid | Implicit constructor does not check invariants | Write a normal or compact canonical constructor to validate |
| Normalization lacks clear policy | Unexpected output values, hard to test | Document normalized and rejected cases |

## 15. When to choose which form?

**Declare no constructor** when the record only represents existing values with no extra rules needed.

**Choose a compact constructor** when the focus is validating inputs, normalizing strings, defensively copying collections, or performing a few clear steps before assigning fields. For most ordinary data-carrying records, this is the concise choice that avoids repeating parameter declarations.

**Choose a normal canonical constructor** when you need to explicitly express the assignment logic for each component field, or when the initialization structure is clearer with assignments visible in the code. When using this form, the developer assumes full responsibility for assigning component fields.

**Choose an auxiliary constructor or static factory** when you want to provide convenient ways to construct the record (defaulting some values, parsing data, or performing actions that may throw checked exceptions). Auxiliary constructors must route initialization to the canonical constructor so invariants are not bypassed.

Before finalizing your design, ask yourself: Are any record components mutable? Can any be null? Is normalization needed? Are the thrown exceptions appropriate for the API? Does reconstructing a copy via accessors still preserve `equals` semantics?

## 16. Summary

The canonical constructor is the central initialization path of every Java record. If omitted, the compiler generates one to assign each component field. If you need to control inputs, you can declare a **normal canonical constructor** with the full parameter list and `this.field = ...` statements, or a **compact constructor** containing only the validation/normalization logic and letting the compiler assign fields automatically.

In Java 27, the key point to remember is that **a compact constructor is still a canonical constructor**, differing only in syntactic form and responsibility for field assignment. It must not assign component fields directly, contain `return`, or make explicit constructor invocations. A normal canonical constructor must match parameter names and types and initialize fields explicitly. Every auxiliary constructor must delegate toward the canonical constructor, ensuring the record's validation rules apply consistently.

When components hold mutable objects, combine constructors with **defensive copying** and consider accessors as well; `final` alone does not provide deep immutability. Choose the constructor form based on invariant enforcement and API clarity, rather than syntactic brevity alone.

## References

- [Java Language Specification, Java SE 27 — §8.10 Record Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10) — record structure and generated members.
- [Java Language Specification, Java SE 27 — §8.10.4 Record Constructor Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10.4) — canonical constructors, accessibility, and auxiliary constructors.
- [Java Language Specification, Java SE 27 — §8.10.4.1 Normal Canonical Constructors](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10.4.1) — parameter name/type constraints, `throws`, and field initialization.
- [Java Language Specification, Java SE 27 — §8.10.4.2 Compact Canonical Constructors](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10.4.2) — implicit parameters, body rules, and timing of field assignment.
- [Java Language Specification, Java SE 27 — §8.8.7 Constructor Body](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.8.7) — constructor invocation rules in Java 27.
- [java.lang.Record — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html) — base record contract and generated methods.
- [java.util.List — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)) — `List.copyOf` and immutable collections.
