# Restrictions on Component Field Assignment in Java Record Compact Constructors

## 1. The most important rule

For a `record`, the names in the **record header** are *record components*. Each component has a corresponding instance field implicitly declared by Java with **`private final`** modifiers. When writing a **compact canonical constructor** (often shortened to *compact constructor*), the programmer **must not manually assign** to those component fields inside the constructor body.

Example:

```java
record Person(String name, int age) {
    Person {
        name = name.trim(); // CORRECT: reassigns the implicit parameter "name"
        if (age < 0) {
            throw new IllegalArgumentException("age must be >= 0");
        }
        // this.name = name; // WRONG: cannot assign component field directly
        // this.age = age;   // WRONG: Java auto-initializes after constructor body
    }
}
```

**Distinguish the two assignment targets:**

- `name = name.trim();`: the left-hand side `name` is the **implicit constructor parameter**, which can be modified to normalize input.
- `this.name = name;`: the left-hand side `this.name` is the object's **`private final` component field**; assigning to it in a compact constructor is a compile-time error.
- If the compact constructor body completes **normally**, Java automatically assigns the final parameters to the component fields in the order declared in the header. Therefore, you **do not need** to write field initialization statements.

Records became a standard feature in **Java 16** (JEP 395), and these rules remain in current Java. The examples in this lesson use Java **17+**, without relying on the earlier preview records.

## 2. Which constructor are we talking about?

```java
record Product(String code, int quantity) {
    Product {
        // Compact constructor: DO NOT repeat the parameter list.
    }
}
```

`Product { ... }` is a **compact canonical constructor**. Its signature and parameter list are inferred by Java from `(String code, int quantity)` in the header. This differs from a **normal canonical constructor**:

```java
record Product(String code, int quantity) {
    Product(String code, int quantity) {
        // Normal canonical constructor: explicitly declares all parameters.
        this.code = code;
        this.quantity = quantity;
    }
}
```

The two examples above are **alternative versions** of the same record; **do not place both constructors in the same record**, because both represent the canonical constructor.

| Characteristic | Compact canonical constructor | Normal canonical constructor |
| --- | --- | --- |
| Syntax | `Product { ... }` | `Product(String code, int quantity) { ... }` |
| Component parameters | Implicit from header | Explicitly written |
| Reassign parameter to normalize? | Yes: `code = code.trim()` | Yes, unless parameter is declared `final` |
| Allowed to write `this.code = code;`? | **No** | **Yes**, and all component fields must be initialized per *definite assignment* rules |
| Who initializes component fields? | Java auto-assigns when compact constructor body completes normally | Explicit constructor is responsible for initialization |
| Best suited for | Validation, normalization, defensive copying of inputs | Needing explicit field-initialization control in full constructor form |

**Do not confuse:** The "forbid `this.code = ...`" rule applies to a **compact constructor body**. Assigning component fields in a **normal canonical constructor** is valid when satisfying rules for `final` fields; they are two distinct declaration forms.

## 3. Mechanism of Java assigning fields after a compact constructor

Consider:

```java
record Interval(int start, int end) {
    Interval {
        if (start > end) {
            int temp = start;
            start = end;
            end = temp;
        }
    }
}
```

With `new Interval(9, 3)`, the conceptual flow is:

1. Initial implicit parameters: `start = 9`, `end = 3`.
2. The check `start > end` is true, so the two **parameters** are swapped: `start = 3`, `end = 9`.
3. The compact constructor body ends normally.
4. **Java implicitly assigns** `this.start` from parameter `start` (3) and `this.end` from parameter `end` (9).
5. The record is completely initialized. `new Interval(9, 3)` produces `Interval[start=3, end=9]`.

To understand the effect, you can picture the following automatic operations at the **semantic level** (do not copy into a compact constructor):

```java
// SEMANTIC ILLUSTRATION of the end of a compact constructor, NOT valid code to paste in:
this.start = start;
this.end = end;
```

Per the specification, Java initializes component fields in **the order components are declared in the header**. If the constructor body throws an exception, the constructor **does not complete normally**, so no successfully initialized instance is returned.

### Why are `start` and `this.start` different?

Inside a compact constructor body, the simple name `start` denotes the **implicit parameter `start`**, not the instance field. This enables validating and adjusting input values:

```java
record NonNegative(int value) {
    NonNegative {
        value = Math.max(0, value); // VALID: updates parameter
    }
}
```

The corresponding field remains `private final int value`. Java has no setter mechanism for component fields after the constructor finishes.

## 4. What is allowed: validating and normalizing parameters

Compact constructors are designed to **validate** data and/or **normalize** parameters before Java automatically stores them in fields.

### 4.1. Rejecting invalid data with exceptions

```java
record Age(int value) {
    Age {
        if (value < 0 || value > 150) {
            throw new IllegalArgumentException("Invalid age: " + value);
        }
    }
}
```

`new Age(25)` succeeds; `new Age(-1)` throws `IllegalArgumentException`. **`throw` is valid** in a compact constructor; it aborts object creation when input data is invalid.

### 4.2. Normalizing strings before storing

```java
record Username(String value) {
    Username {
        value = java.util.Objects.requireNonNull(value, "value").trim();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Username is empty");
        }
        value = value.toLowerCase(java.util.Locale.ROOT);
    }
}
```

`new Username("  ALICE ")` results in `value()` returning `"alice"`. All assignments act on the **parameter `value`**, and Java stores its final version when initializing the component field.

In string processing used for storage/comparison independent of natural language, `Locale.ROOT` avoids unintended dependence on the machine's default locale. Whether to lowercase data is a business decision; do not apply it automatically to case-sensitive information.

### 4.3. Copying reference inputs when needed

```java
record Tags(java.util.List<String> values) {
    Tags {
        values = java.util.List.copyOf(values); // Reassigns the PARAMETER
    }
}
```

`List.copyOf` produces an unmodifiable list and avoids retaining a reference to a source list that could be mutated. Records only guarantee **shallow immutability** for `private final` fields: if a component holds a `List`, array, or mutable object, `final` itself does not freeze the inner data. For a list of mutable elements, element-level copying/design must also be considered.

The example above still follows the rule: replace the `values` parameter with a reference to the protected list; **do not** use `this.values = ...` inside the compact constructor.

## 5. What is forbidden: assigning component fields directly

### 5.1. Direct assignment `this.field = ...` is an error

The following file **intentionally does not compile**:

```java
// BadField.java — intentionally wrong to observe the compiler
record BadField(int value) {
    BadField {
        this.value = value;
    }
}
```

Command:

```bash
javac --release 17 BadField.java
```

The result is a **compile-time error**, such as `cannot assign a value to final variable value`. Java does not "ignore" this assignment and auto-initialize again: assigning a component field in a compact constructor body is prohibited.

Fix:

```java
record FixedField(int value) {
    FixedField {
        if (value < 0) {
            throw new IllegalArgumentException("negative value");
        }
        // No need for this.value = value.
    }
}
```

### 5.2. Compound assignment or increment/decrement on fields is also invalid

All of the following expressions attempt to mutate a **component field** and are **invalid** inside a compact constructor body:

```java
// Intentionally wrong lines if placed inside record Counter(int count) { Counter { ... } }
this.count += 1; // WRONG: compound assignment to component field
this.count++;    // WRONG: incrementing component field
++this.count;    // WRONG: incrementing component field
```

Conversely, `count += 1;` or `count++;` (without `this.`) modifies the **implicit parameter** and is valid when types/operations permit. Carefully distinguish which variable is being assigned, not merely looking for the `=` operator.

### 5.3. Reading an uninitialized field is a separate issue

Inside a compact constructor body, attempting to read `this.value` directly before the auto-initialization point can be blocked by *definite assignment* checks:

```java
// BadRead.java — intentionally wrong
record BadRead(int value) {
    BadRead {
        System.out.println(this.value); // ERROR: value might not have been initialized
    }
}
```

With `javac --release 17`, the example above reports `variable value might not have been initialized`. If you need to inspect or print the input value inside a compact constructor, use the **parameter**:

```java
record DebugValue(int value) {
    DebugValue {
        System.out.println(value); // Correct: reads implicit parameter
    }
}
```

Do not rely on the `value()` accessor during construction to read an incomplete component field state. Normalize all data through the parameters before exiting the compact constructor.

## 6. Control-flow restrictions also affect assignments

### 6.1. Do not write `return` inside a compact constructor body

```java
// BadReturn.java — intentionally does not compile
record BadReturn(int value) {
    BadReturn {
        if (value == 0) {
            return; // ERROR: compact constructor must not have return statements
        }
    }
}
```

With `javac --release 17`, the compiler reports an error like `compact constructor must not have return statements`. Even a value-less `return;` is disallowed in a compact constructor.

If you want to reject an invalid value, use `throw new IllegalArgumentException(...)`; if you want to accept it, let execution reach the end of the constructor body so Java assigns the fields automatically. `return` is not a way to skip initializing certain components.

### 6.2. Do not invoke another constructor via `this(...)` or `super(...)` inside a compact constructor body

A compact constructor must not contain an **explicit constructor invocation**. Since it is itself the canonical constructor, Java already defines the responsibility of initializing all component fields after the body completes normally.

If you want an **additional constructor** accepting a different parameter list, write a separate additional constructor and delegate to the canonical constructor:

```java
record Product(String code, int quantity) {
    Product {
        code = code.trim();
        if (quantity < 0) throw new IllegalArgumentException("negative quantity");
    }

    Product(String code) {
        this(code, 1); // VALID in an additional constructor, not placed in Product { ... }
    }
}
```

Do not add a second compact constructor or declare both a compact constructor and a normal canonical constructor with the same signature in a record.

### 6.3. All component fields are initialized as a single set

Even if a compact constructor validates only one component, Java still automatically assigns **all** component fields after the constructor body. You do not write assignment statements for each field, nor can you choose to "initialize only `name`, leaving `age` uninitialized" on a successfully created object.

```java
record Person(String name, int age) {
    Person {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name required");
        }
        // age is untouched, yet Java still auto-initializes age from its parameter.
    }
}
```

## 7. Standalone example runnable with Java 17+

Save as **`CompactConstructorDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class CompactConstructorDemo {
    record Interval(int start, int end) {
        Interval {
            if (start > end) {
                int temp = start;
                start = end;
                end = temp;
            }
        }
    }

    record Product(String code, int quantity) {
        Product {
            code = Objects.requireNonNull(code, "code")
                    .trim().toUpperCase(Locale.ROOT);
            if (code.isBlank()) {
                throw new IllegalArgumentException("empty code");
            }
            if (quantity < 0) {
                throw new IllegalArgumentException("negative quantity");
            }
        }

        Product(String code) {
            this(code, 1);
        }
    }

    record Tags(List<String> values) {
        Tags {
            values = List.copyOf(values);
        }
    }

    record Explicit(int value) {
        Explicit(int value) {
            if (value < 0) {
                throw new IllegalArgumentException("negative value");
            }
            this.value = value;
        }
    }

    public static void main(String[] args) {
        System.out.println(new Interval(9, 3));
        System.out.println(new Product("  item-7 ", 2));
        System.out.println(new Product(" box ").code());

        ArrayList<String> input = new ArrayList<>(List.of("java"));
        Tags tags = new Tags(input);
        input.add("changed");
        System.out.println(tags.values());

        System.out.println(new Explicit(4).value());

        try {
            new Product("  ", 3);
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac --release 17 CompactConstructorDemo.java
java CompactConstructorDemo
```

Expected output:

```text
Interval[start=3, end=9]
Product[code=ITEM-7, quantity=2]
BOX
[java]
4
Rejected: empty code
```

**Line-by-line explanation:**

1. `Interval[start=3, end=9]`: the two **parameters** `start`/`end` are swapped; Java automatically initializes both component fields with the final values.
2. `Product[code=ITEM-7, quantity=2]`: parameter `code` is trimmed and uppercased; `quantity` stays unchanged.
3. `BOX`: additional constructor `Product(String)` calls `this(code, 1)` to reach the compact canonical constructor; the `code()` accessor observes the normalized data.
4. `[java]`: parameter `values` is replaced with `List.copyOf(values)` before Java initializes the field. Mutating the original list afterward does not alter the stored list.
5. `4`: normal canonical constructor `Explicit(int value)` uses `this.value = value;` **validly**. This directly contrasts with the forbidden assignment in a compact constructor.
6. `Rejected: empty code`: compact constructor catches the blank name and throws an exception; no valid `Product` is returned.

The example is designed using standardized record features, without `--enable-preview`.

## 8. Practical scenario reference table

| What you want to do in a compact constructor | Correct way | Wrong/confused way |
| --- | --- | --- |
| Normalize a name | `name = name.trim();` | `this.name = name.trim();` |
| Clamp to non-negative | `value = Math.max(value, 0);` | `this.value = Math.max(this.value, 0);` |
| Swap two endpoints | Swap `start`, `end` (parameters) | Swap `this.start`, `this.end` |
| Check conditions | `if (x < 0) throw ...;` | Use `return;` to exit early |
| Copy a list | `items = List.copyOf(items);` | `this.items = List.copyOf(items);` |
| Assign all fields | **Let Java do it automatically** | Write `this.field = ...` statements |
| Want manual control over field assignment | Choose a **normal canonical constructor** | Still use compact constructor and assign fields manually |
| Want to add a constructor with fewer parameters | Write an additional constructor calling `this(...)` to canonical | Call `this(...)` inside the compact constructor body |

## 9. Self-check exercises

### Question 1. Which line is valid?

```java
record Total(int amount) {
    Total {
        amount += 10;       // (A)
        // this.amount += 10; // (B)
    }
}
```

**Answer:** (A) is valid because it modifies the parameter. If (B) is uncommented, compilation fails for attempting to modify a component field inside a compact constructor.

### Question 2. When are the fields initialized?

```java
record Label(String value) {
    Label {
        value = value.strip();
    }
}
```

**Answer:** After the compact constructor body completes normally, Java automatically initializes the `private final String value` field from the stripped `value` parameter. The `value()` accessor then returns the normalized string.

### Question 3. Can you have both a compact and a normal canonical constructor?

**Answer:** No, because both represent the canonical constructor and share matching signatures. Choose **one** form; you may still have additional constructors with different parameter lists that delegate to the canonical constructor.

### Question 4. Is `throw` like `return`?

**Answer:** No. `throw` is valid when data is invalid and causes object construction to fail with an exception. `return` is forbidden in a compact constructor body, even `return;`.

### Question 5. Why doesn't `final` make `List<String>` completely immutable?

**Answer:** `final` prevents changing the **component field reference**, not mutating the referenced object. Assigning `items = List.copyOf(items);` to the parameter before the constructor ends helps protect the list structure, though mutable inner elements still require consideration.

## 10. Checklist for production code

- [ ] Inside `RecordName { ... }`, interact only with **implicit parameters** when validating/normalizing; do not manually assign `this.component`.
- [ ] Do not place `return`, `this(...)`, or `super(...)` inside a compact constructor body.
- [ ] When data is invalid, throw an exception; when valid, let the constructor body finish normally.
- [ ] For reference components, consider `Objects.requireNonNull`, `List.copyOf`, or appropriate defensive copies **before** Java's automatic field initialization step.
- [ ] If writing `this.component = ...` manually is truly needed, consider a normal canonical constructor and verify full initialization of `final` fields.
- [ ] Each record has at most one canonical constructor applied; additional constructors must delegate properly.
- [ ] Use JDK 17+ or `javac --release 17` to practice with standard records; old preview features are unnecessary.

## Authoritative references still applicable

- [Java Language Specification, Java SE 26 — `8.10.4.2 Compact Canonical Constructors](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10.4.2): rules forbidding component field assignments in compact constructor bodies, implicit parameters, auto-initialization at the end of the body, forbidding `return` and explicit constructor invocations.
- [Java Language Specification, Java SE 26 — `8.10.3 Record Members](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10.3): each component corresponds to a `private final` field and an accessor.
- [Java SE 27 — Java Language Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/index.html): current Java specification, including record constructor rules.
- [Oracle — Record Classes (Java 25)](https://docs.oracle.com/en/java/javase/25/language/records.html): examples of compact constructors, canonical constructors, and additional constructors.