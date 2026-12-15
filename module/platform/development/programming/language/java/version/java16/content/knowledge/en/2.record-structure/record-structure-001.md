# Records and the Transparent Data Carrier Model

## 1. Why Does Java Need `record`?

In Java applications, many objects exist solely to **carry a fixed set of data**: information returned from an API, query results, validated configuration parameters, or a value passed between layers. With regular classes, developers often have to repeatedly write fields, constructors, accessor methods, `equals()`, `hashCode()`, and `toString()`.

Starting in **Java 16**, `record` is an official language feature (JEP 395), continuing to be supported in modern Java **without needing to enable preview**. A `record` declares a class whose *data shape* is expressed right in the declaration header:

```java
record Point(int x, int y) {}
```

`Point` carries exactly two components (`record components`), `x` and `y`. Making this data structure public is a modeling commitment: consumers of the `Point` type know that the meaning of a value is determined by those two components. This is the essence of the phrase **transparent data carrier**.

Lesson objectives:

- Understand what `record` expresses about design, beyond helping you write less code.
- Know the components and methods that the compiler provides.
- Distinguish field immutability from the immutability of all referenced data.
- Know when to choose `record` and when a regular class is still needed.

## 2. From Manual Data Carrier Classes to `record`

Consider a data type that only stores coordinates. One way to write it with a regular class is:

```java
import java.util.Objects;

final class PointValue {
    private final int x;
    private final int y;

    PointValue(int x, int y) {
        this.x = x;
        this.y = y;
    }

    public int x() { return x; }
    public int y() { return y; }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof PointValue p)) {
            return false;
        }
        return x == p.x && y == p.y;
    }

    @Override
    public int hashCode() {
        return Objects.hash(x, y);
    }

    @Override
    public String toString() {
        return "PointValue[x=" + x + ", y=" + y + "]";
    }
}
```

When using `record`, the corresponding description is much more concise:

```java
record Point(int x, int y) {}
```

The compiler generates the essential members based on the `int x, int y` list. Both types can represent coordinate values; `record` makes this intent clear and avoids forgetting to update `equals()` or `hashCode()` when adding new components.

### What the Compiler Provides

| Member | For `record Point(int x, int y)` |
| --- | --- |
| Stored data | Two `private final` fields corresponding to `x` and `y`. |
| Canonical constructor | Constructor accepting both `x` and `y` in the exact declaration order. |
| Accessor methods | `public int x()` and `public int y()`, **not** `getX()`/`getY()`. |
| `equals(Object)` | Compares record objects of the same type based on component values. |
| `hashCode()` | Computed from the components, consistent with `equals()`. |
| `toString()` | Representation of the type with component names and values, useful for logging/debugging. |

Usage example:

```java
Point first = new Point(3, 7);
Point second = new Point(3, 7);

System.out.println(first.x());             // 3
System.out.println(first.equals(second));  // true
System.out.println(first == second);       // false: these are two objects
System.out.println(first);                  // Point[x=3, y=7]
```

Key point to understand: `record` is still a **reference-type class**; objects are created with `new`, and the `==` operator still compares references. It is the compiler-provided `equals()` that expresses the *value semantics* of a record. Do not rely on the exact format of `toString()` for storage or data exchange, as it is not a serialization protocol.

## 3. "Transparency" Is a Design Decision

With a regular class, the author can choose which details are internal state, hiding or changing the internal representation. Conversely, a record's component list defines an important part of the **type's public API**.

```java
public record CustomerSummary(long id, String name, String tier) {}
```

Consumers can call `id()`, `name()`, `tier()` and expect two `CustomerSummary` instances with the same three component values to be equal. Adding, removing, renaming, or changing the type of a component can alter constructors, accessors, and comparison semantics, so it must be treated as an **API contract change**. If the data is a DTO already used by other systems, manage the versioning process deliberately.

`record` **does not mean the class cannot contain behavior**. You can still add business methods derived solely from the components:

```java
public record Rectangle(double width, double height) {
    public double area() {
        return width * height;
    }
}
```

`area()` is appropriate behavior because it is derived from the declared data, without needing hidden state that can change independently.

## 4. Structural Boundaries of a `record`

The constraints of a record help keep its promise that its state is described by its components:

- A record is **implicitly `final`**, cannot be used as a superclass, and cannot have an arbitrary `extends` clause; its direct superclass is `java.lang.Record`.
- A record **can `implements` interfaces**, declare its own methods, constants, and `static` members.
- It cannot declare additional **instance fields** outside the components or instance initializers; therefore, independent instance state cannot be slipped in.
- Component fields are `private final`: they cannot be reassigned after object initialization completes; no setters are generated by the compiler.
- You can declare generic records, nested records inside classes, and local records when they express data more clearly.

Example of a record implementing an interface:

```java
interface HasCode {
    String code();
}

record CourseId(String code) implements HasCode {
    public boolean isJavaCourse() {
        return code.startsWith("JAVA-");
    }
}
```

Regular constructors still exist if you need additional initialization rules. However, a record should remain a value object, not turn into an entity with a complex lifecycle and mutable state.

## 5. Valid Data Right at Initialization

Records are well suited for data crossing system boundaries if you enforce invariants at creation time. Java supports a **compact canonical constructor**: writing the constructor body without repeating the parameter list.

```java
import java.math.BigDecimal;
import java.util.Objects;

public record ProductPrice(String sku, BigDecimal amount) {
    public ProductPrice {
        sku = Objects.requireNonNull(sku, "sku").strip();
        Objects.requireNonNull(amount, "amount");

        if (sku.isEmpty()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
    }

    public boolean isFree() {
        return amount.signum() == 0;
    }
}
```

When running `new ProductPrice("  SKU-01  ", new BigDecimal("12.50"))`, `sku()` is normalized to `"SKU-01"`. In a compact constructor, the names `sku` and `amount` are **constructor parameters**; after the body finishes, Java automatically assigns their final values to the corresponding fields. Do not write `this.sku = sku` yourself in a compact constructor.

When you need control over individual assignments, you can write a full canonical constructor (`ProductPrice(String sku, BigDecimal amount)`), in which case you must initialize all component fields yourself. Secondary constructors, if any, must delegate to another constructor in the same record via `this(...)` so that they ultimately go through the canonical constructor.

**Rule:** Check for `null`, normalize values, and validate business rules right when creating the record. Placing these rules in the constructor ensures every new object passes through a unified validation point.

## 6. `final` Does Not Mean Deep Immutability

This is the most important limitation when applying records in practice. A record is **shallowly immutable**: you cannot assign a new reference to a component field, but the object that the field points to can still be mutated.

```java
import java.util.List;

record UnsafeOrder(String id, List<String> items) {}
```

If `items` is a mutable `ArrayList`, external code can still add elements through the original list or via `unsafeOrder.items()`. The state represented by the record will change even though the `items` field is `final`.

For a list of immutable elements such as `String`, you can make a defensive copy right in the compact constructor:

```java
import java.util.List;
import java.util.Objects;

public record OrderSnapshot(String orderId, List<String> items) {
    public OrderSnapshot {
        orderId = Objects.requireNonNull(orderId, "orderId").strip();
        if (orderId.isEmpty()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        items = List.copyOf(Objects.requireNonNull(items, "items"));
    }
}
```

`List.copyOf()` creates or reuses a structurally unmodifiable list, preventing changes to the source list from affecting the snapshot; it also rejects `null` elements. However, this is **not a deep copy**: if elements are mutable objects, mutations to those elements themselves can still be observed. When deep immutability is needed, use immutable component types or defensively copy nested objects.

Another pitfall is **arrays**:

```java
record Payload(byte[] bytes) {}

Payload a = new Payload(new byte[] {1, 2});
Payload b = new Payload(new byte[] {1, 2});
System.out.println(a.equals(b)); // false
```

Arrays both have mutable contents and use reference-based `equals()` by default. The automatically generated `equals()` for a record does not turn array comparison into element-by-element comparison. If content-based equality is desired, prefer a suitable immutable value type (e.g., a list of immutable elements with a defensive copy), or design a consistent comparison and copying mechanism yourself.

## 7. Complete Example: An Immutable Course DTO at the Application Boundary

Suppose an application returns a course summary card. The record needs a course code, title, and list of tags; the data must be normalized and must not change if the caller continues modifying the initial list.

Save the following code to **`Demo.java`**; runs on Java 16 and later:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class Demo {
    record CourseCard(String code, String title, List<String> tags) {
        CourseCard {
            code = Objects.requireNonNull(code, "code").strip();
            title = Objects.requireNonNull(title, "title").strip();
            tags = List.copyOf(Objects.requireNonNull(tags, "tags"));

            if (code.isEmpty() || title.isEmpty()) {
                throw new IllegalArgumentException("code and title are required");
            }
        }

        boolean hasTag(String tag) {
            return tags.contains(tag);
        }
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("java", "backend"));
        CourseCard first = new CourseCard(" JAVA-16 ", " Records ", source);

        source.add("changed-outside");
        CourseCard same = new CourseCard(
            "JAVA-16", "Records", List.of("java", "backend")
        );

        System.out.println(first.code());             // JAVA-16
        System.out.println(first.title());            // Records
        System.out.println(first.tags());             // [java, backend]
        System.out.println(first.equals(same));       // true
        System.out.println(first.hasTag("java"));     // true
    }
}
```

```bash
javac --release 16 Demo.java
java Demo
```

In this example, `CourseCard` is a nested record inside the `Demo` class (nested records are implicitly `static`). `List.copyOf()` protects the tag list from changes to the `source` variable. The `hasTag()` method shows that a record can still have useful behavior, as long as that behavior is tied to its components.

## 8. When Should You Choose `record`?

| Design Need | Recommendation |
| --- | --- |
| DTO passing data between service and controller layers, response model, query result | Usually suitable: explicit data structure, value-based comparison, minimal boilerplate. |
| Value object such as coordinates, time range, key/value pair, snapshot state | Suitable if all components have stable value semantics and are protected from unintended mutation. |
| Object needing validation/normalization at creation time | Suitable: use the canonical constructor to enforce invariants. |
| Entity needing state changes via setters, base-class inheritance, or identity independent of field values | Choose a regular class; record constraints may conflict with the model. |
| ORM/JPA entity relying on proxies, no-arg constructors, and state management | Do not replace with a record by default; consider using records at the projection/DTO layer, depending on actual framework support. |
| Data containing lists, arrays, or mutable objects | Use only when defensive copying and `equals()`/`hashCode()` semantics have been deliberately designed. |

### Common Pitfalls

1. **Confusing `record` with deep immutability:** `final` fields do not automatically protect mutable objects inside.
2. **Expecting JavaBean-style getters:** `customer.name()` is the default accessor, not `customer.getName()`; specific libraries must be checked for record support.
3. **Treating components as implementation details that can be changed arbitrarily:** components are an important part of the API and comparison semantics.
4. **Putting sensitive data in components and logging the whole record:** the default `toString()` exposes component representations; log only permitted fields.
5. **Using a record for objects with identity and lifecycle:** if two objects have the same data yet must still be treated as two distinct entities, component-based `equals()` may not match business semantics.

## 9. Practice Exercises

1. Convert a `BookSummary` class containing `isbn`, `title`, `author` into a record. Call the accessors and compare two records with the same data using `equals()`.
2. Add a compact constructor to trim leading/trailing whitespace from `isbn`, reject blank ISBNs, and reject `null` for the book title.
3. Add `List<String> categories` to the record; demonstrate that modifying the source `ArrayList` cannot change the internal list after using `List.copyOf()`.
4. Explain why adding `lastViewedAt` to the record header can affect `equals()` behavior even if that field is only used for the UI.

## Key Takeaways

`record` expresses a **transparent data-carrier contract**: the data type, access API, and value-based comparison are tightly bound to the declared components. Use records when data structure and values are central to the design; use the canonical constructor to ensure valid data; and handle mutable components yourself when true immutability is required. This is an official feature since Java 16 and remains a popular choice in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Oracle Java – Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html)
- [Javadoc `java.lang.Record`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html)
