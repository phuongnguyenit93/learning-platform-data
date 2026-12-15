# Canonical Constructor and Component Order Correspondence

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still used in modern Java. This lesson focuses on stable `record` initialization without preview features or deprecated techniques.

## Learning Objectives

After this lesson, you will be able to:

- Explain how a `record`'s **canonical constructor** is determined from the component list.
- Distinguish between the compiler-generated canonical constructor, an explicitly declared canonical constructor, and a **compact constructor**.
- Write data validation, value normalization, and complete field assignments when initializing a record.
- Identify errors caused by mismatched parameter **order, types, or names**; distinguish the canonical constructor from overloaded constructors.
- Avoid reordering components in a way that causes data mismatches when calling constructors positionally.

## 1. What Is a Record's Canonical Constructor For?

Since Java 16, `record` has been an official language feature for representing a fixed-structure group of data. For example:

```java
public record OrderLine(String sku, int quantity) {}
```

In `(String sku, int quantity)`, `sku` and `quantity` are called **record components**. From this declaration, Java provides the corresponding members:

- Two `private final` fields storing the data (`sku`, `quantity`).
- Two `public` accessor methods: `sku()` and `quantity()`.
- `equals()`, `hashCode()`, and `toString()` methods whose behavior is based on component values.
- A **canonical constructor** with parameters corresponding to every component.

If you do not explicitly declare a canonical constructor, the compiler generates a constructor equivalent in behavior to the following:

```java
public record OrderLine(String sku, int quantity) {
    public OrderLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }
}
```

The two snippets above are **two alternative declarations**; do not place both versions of `OrderLine` in the same program. In the example, creating a record looks like this:

```java
OrderLine line = new OrderLine("BK-001", 2);

System.out.println(line.sku());      // BK-001
System.out.println(line.quantity()); // 2
```

The canonical constructor is the initialization path that directly mirrors the *shape of the data* described in the record header. It exists even when the record body is empty.

## 2. Correspondence Rules: Position, Type, and Name

Given the declaration:

```java
public record OrderLine(String sku, int quantity) {}
```

The canonical constructor's parameters are derived **in the exact order of the components in the header**:

| Position | Component in header | Canonical constructor parameter | Field receiving value |
| --- | --- | --- | --- |
| 1 | `String sku` | `String sku` | `this.sku` |
| 2 | `int quantity` | `int quantity` | `this.quantity` |

Therefore, the canonical constructor signature has the parameter type order `(String, int)`, matching the call `new OrderLine("BK-001", 2)`.

There are two sets of rules to distinguish:

1. **For `new` calls:** arguments are passed **positionally**; Java has no named-argument syntax such as `sku = ...` or `quantity = ...`. `new OrderLine(2, "BK-001")` does not match the canonical constructor `(String, int)`.
2. **For an explicit canonical constructor:** each parameter must have the **exact same name and type** as the component at the same position. You cannot keep the same types while renaming the parameters.

The following example is invalid:

```java
// WRONG: parameter at each position does not match the component name in the header.
public record Point(int x, int y) {
    public Point(int y, int x) {
        this.x = x;
        this.y = y;
    }
}
```

Because both components are of type `int`, the signature is still `(int, int)`; this constructor is recognized as a canonical candidate, but it violates the **parameter name at each position** requirement. Simply renaming parameters does not create a different overloaded constructor.

You must also watch out for **two components of the same type** on the caller side:

```java
record FullName(String firstName, String lastName) {}

FullName a = new FullName("Minh", "Trần"); // intended meaning
FullName b = new FullName("Trần", "Minh"); // compiles, data is swapped
```

The compiler cannot tell that the caller swapped the meaning of the two strings. This is why component order is a critical part of the API and must remain consistent from design time onward.

## 3. Writing a Full Explicit Canonical Constructor

Declare an explicit canonical constructor when you need input validation, value normalization, or custom storage handling:

```java
public record OrderLine(String sku, int quantity) {

    public OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        this.sku = sku.strip();
        this.quantity = quantity;
    }
}
```

Usage:

```java
OrderLine line = new OrderLine("  BK-001  ", 2);

System.out.println(line.sku());      // BK-001
System.out.println(line.quantity()); // 2

// new OrderLine("", 2);  -> IllegalArgumentException
// new OrderLine("A", 0); -> IllegalArgumentException
```

Rules for a full canonical constructor:

- The parameter list must correspond to the header in **count, types, order, and names**.
- You must ensure **every component field is initialized** on all execution paths that complete normally; these fields are `final`. The example above assigns both `this.sku` and `this.quantity`.
- The **order of assignment statements** does not have to match the header order. What is required is that the right field receives the right value and all fields are validly initialized.
- An explicitly declared canonical constructor must have access **at least as broad as** the record. Since `OrderLine` is a `public record`, its canonical constructor must be `public`.
- A canonical constructor cannot declare its own type parameters, cannot have a `throws` clause, and cannot explicitly invoke another constructor via `this(...)` or `super(...)`. Throwing unchecked exceptions such as `IllegalArgumentException` inside the constructor body is still valid.

Forgetting to assign a field causes a compilation error:

```java
// WRONG: field y is not initialized.
record Point(int x, int y) {
    Point(int x, int y) {
        this.x = x;
    }
}
```

## 4. Compact Constructor: Same Canonical Constructor, Less Boilerplate

When you only need to validate or normalize data, the **compact** form is often easier to read:

```java
public record OrderLine(String sku, int quantity) {

    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        sku = sku.strip();
    }
}
```

`public OrderLine { ... }` is a **compact canonical constructor**, which has no explicit parameter list. Java automatically derives the parameters `sku` and `quantity` from the record header **in the exact order declared**. After the constructor body completes normally, the compiler automatically performs the corresponding assignments:

```java
// Illustrates the effect of what the compiler adds;
// DO NOT put these lines inside the compact constructor body.
this.sku = sku;
this.quantity = quantity;
```

Therefore, inside a compact constructor body:

- Unqualified names such as `sku` refer to the **implicit parameters**, which can be validated and reassigned for normalization.
- Do not write `this.sku = sku` or `this.quantity = quantity`: a compact constructor does not allow explicit assignment to component fields.
- Do not write a `return` statement or explicit `this(...)` / `super(...)` calls.
- The fields are implicitly assigned **in component declaration order** after the constructor body finishes running.

| Characteristic | Full canonical | Compact canonical |
| --- | --- | --- |
| Parameter declaration | Full parameters written matching header | No parameter list written |
| Validation, normalization | Yes | Yes |
| Component field assignment | Explicitly assign every field with `this.field = ...` | Compiler assigns automatically after constructor body |
| Parameter update capability | Can use processed values when assigning fields | Can reassign implicit parameters |
| Best suited when | You want explicit control over how each field is initialized | You only need constraints and data normalization |

**Choose only one way to declare the canonical constructor within the same record.** You cannot declare both a full version and a compact version with equivalent canonical signatures.

## 5. Overloaded Constructors Do Not Replace the Canonical Constructor

A record can have constructors other than the canonical constructor's parameter list. In that case, an additional constructor must **delegate to another constructor of the same record via `this(...)`**, so that initialization ultimately passes through the canonical constructor.

```java
public record Ticket(String code, int seat) {

    // Secondary constructor: signature (int, String).
    public Ticket(int seat, String code) {
        this(code, seat);
    }
}
```

Both calls are valid:

```java
Ticket a = new Ticket("A-101", 7); // canonical: (String, int)
Ticket b = new Ticket(7, "A-101"); // secondary constructor: (int, String)

System.out.println(a.equals(b)); // true
```

In this example, the canonical constructor `(String, int)` is still implicitly generated because it was not explicitly declared. The `(int, String)` constructor is an **overload**, not a canonical version with reversed order.

Distinguish two situations:

- Reordering parameter **types** into a different signature (for example `(int, String)` instead of `(String, int)`) can create an overloaded constructor, but it must use `this(...)` to route data to the canonical constructor.
- Only swapping the **names** of parameters of the same type (for example `(int y, int x)` instead of `(int x, int y)`) still leaves the signature `(int, int)`, so it does not create an overload; it violates the rules of the canonical constructor.

Prefer a clear and consistent argument order. An overloaded constructor with swapped order is only appropriate when there is a clear reason; otherwise, it makes calls harder to read and error-prone.

## 6. Practical Example: Invariant Checks and Defensive Copying

A record has `final` fields, but if a component points to a mutable object, the data inside that object is **not necessarily immutable**. The canonical constructor is the right place to protect input data.

```java
import java.util.List;
import java.util.Objects;

public record UserProfile(String username, List<String> roles) {

    public UserProfile {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("username is required");
        }

        username = username.strip();
        roles = List.copyOf(Objects.requireNonNull(roles, "roles"));
    }
}
```

Usage:

```java
import java.util.ArrayList;
import java.util.List;

List<String> inputRoles = new ArrayList<>(List.of("READER"));
UserProfile user = new UserProfile("  linh  ", inputRoles);

inputRoles.add("ADMIN");             // mutating the input list
System.out.println(user.username()); // linh
System.out.println(user.roles());    // [READER]

// user.roles().add("ADMIN"); // UnsupportedOperationException
```

`List.copyOf(...)` creates an unmodifiable list that rejects standard mutating operations and isolates the record's data from a mutable input list. This is **shallow immutability**: if the list contains objects that are themselves mutable, the internal state of each element still needs separate consideration.

In this case, the compact constructor enforces both conditions before the compiler assigns the normalized parameters to the component fields in order: `username`, then `roles`.

## 7. Component Order Affects API and Integration

Suppose you initially declare:

```java
record Metric(String name, long value) {}
Metric m = new Metric("requests", 100L);
```

If you change the header to `record Metric(long value, String name) {}`, the corresponding canonical constructor also changes from `(String, long)` to `(long, String)`. Existing constructor call sites may no longer compile, and previously compiled code may lose binary compatibility.

With components of the same type, changing the order is even more dangerous because existing calls may **still compile while misinterpreting the data**. Therefore:

- Treat the component list and its order as part of the API contract.
- When modifying record structure, check `new` calls, data mappers, and object-construction tools that rely on parameter order.
- Prefer meaningful component names, place components in a stable order, and change them only deliberately.

Java also provides a reflection API to read component order exactly as in the header:

```java
for (var component : OrderLine.class.getRecordComponents()) {
    System.out.println(component.getName());
}
// sku
// quantity
```

`Class.getRecordComponents()` returns components in **declaration order**. This is the reliable way when tools need to inspect record structure; do not infer order from the field list returned by `getDeclaredFields()`.

## 8. Common Mistakes

| Situation | Outcome or fix |
| --- | --- |
| `new OrderLine(3, "BK-001")` with header `(String sku, int quantity)` | Wrong type order; does not match the corresponding canonical constructor. |
| Writing `OrderLine(String code, int quantity)` as canonical constructor for a header with `sku` | Same types, but the first parameter name differs from the component name; compilation error. |
| Writing a full constructor but forgetting to assign `this.quantity` | `final` component field is uninitialized; compilation error. |
| Assigning `this.sku = sku` in a compact constructor | Forbidden; reassign the **parameter** `sku` if needed so Java assigns the field automatically. |
| Declaring a canonical constructor with narrower access than a `public record` | Compilation error; declare the constructor `public`. |
| Declaring both a full canonical and a compact canonical constructor on the same record | Duplicate canonical constructor; keep only one form. |
| Assuming `final` makes every component object immutable | False; use defensive copying for mutable data. |

## 9. Self-Check

**Question 1.** Given `record Size(int width, int height) {}`, which call sets `width = 640`, `height = 480`?

```java
Size a = new Size(640, 480);
Size b = new Size(480, 640);
```

**Answer:** `a`. The constructor receives arguments **positionally**: the first argument corresponds to `width`, and the second corresponds to `height`. Because both are of type `int`, both calls compile.

**Question 2.** Fix the following compact constructor:

```java
// WRONG
record Range(int start, int end) {
    Range {
        if (start > end) {
            throw new IllegalArgumentException("start > end");
        }
        this.start = start;
        this.end = end;
    }
}
```

**Answer:** Remove the two assignment lines for `this.start` and `this.end`. Java assigns the fields automatically when the compact constructor body completes normally:

```java
record Range(int start, int end) {
    Range {
        if (start > end) {
            throw new IllegalArgumentException("start > end");
        }
    }
}
```

**Question 3.** Can `Ticket(int seat, String code)` be added to `record Ticket(String code, int seat)`?

**Answer:** Yes. It is an overloaded constructor as long as it delegates via `this(code, seat)`. The canonical constructor remains tied to the `(String code, int seat)` order in the header.

## Key Takeaways

**The canonical constructor is a direct reflection of the record header at the parameter level: count, types, order, and names all correspond to the components.** The full form requires initializing all fields manually; the compact form lets the compiler assign the fields automatically after validation and normalization finish. At constructor call sites, Java passes arguments positionally, so component order must be designed and maintained carefully.

## References

- [Java Language Specification, Section 8.10.4 — Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4).
- [Oracle Java Language Updates — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
