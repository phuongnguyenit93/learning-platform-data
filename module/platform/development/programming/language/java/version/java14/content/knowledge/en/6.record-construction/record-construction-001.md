# Explicit Canonical Constructor When Constructing a Record in Java

> **Scope:** Java 14 – *Record construction* – **Explicit canonical constructor**. `record` was introduced as a preview feature in Java 14, but **became a standard feature in Java 16**. This article uses **current record semantics and syntax**, running on Java 17+ without `--enable-preview`. Do not use rules from preview versions that have since changed.

## 1. What is a canonical constructor?

A `record` describes a group of data with components (*record components*) declared in the header:

~~~java
record Point(int x, int y) {}
~~~

Here, `x` and `y` are **record components**. The compiler generates the supporting members according to the record contract, including:

- A `private final` backing field corresponding to each component.
- Accessors `x()` and `y()` (not `getX()`/`getY()` per the JavaBean convention).
- `equals`, `hashCode`, and `toString` methods based on the record components.
- A **canonical constructor** accepting **exactly one parameter for each component in the exact order and type**, for example `Point(int x, int y)`.

When no constructor is declared, the compiler generates an **implicit** canonical constructor, semantically equivalent to taking the values and assigning them to the corresponding fields. For instance, `new Point(2, 3)` creates a `Point` with `x() == 2`, `y() == 3`.

An **explicit canonical constructor** (the normal form, or *normal canonical constructor*) is a constructor written by the programmer with the **full parameter list**, allowing data validation and normalization, and then **explicitly assigning the record's final fields**.

Minimal example, placed in a Java file with the record declaration:

~~~java
record Point(int x, int y) {
    Point(int x, int y) { // explicit canonical constructor
        this.x = x;
        this.y = y;
    }
}
~~~

Key distinction: in a **normal explicit** constructor, Java **does not automatically append component assignments at the end of the body**. The author must ensure every component field is initialized on every normal completion path of the constructor. In contrast, a **compact canonical constructor** has an automatic assignment mechanism at the end; see section 5.

## 2. When should you write a canonical constructor yourself?

Write an explicit constructor when record creation must satisfy **data invariants** or when you need to decide what values are actually stored in the fields:

1. **Input validation:** non-null/non-empty name, positive quantity, valid value range.
2. **Normalization:** stripping leading/trailing whitespace, normalizing formats according to domain rules.
3. **Defensive copying:** preventing callers from mutating the record's data through a mutable `List`/array after construction.
4. **Explicit assignment per field:** needing to clearly see the final value of each component.
5. **Enforcing a single unified construction point:** overloaded constructors must go through the canonical constructor, avoiding invalid record creation.

A record is suitable for **data objects with a stable structure**, not for turning a complex design with lots of mutable state into an immutable one by itself. A record cannot declare additional ordinary instance fields beyond those generated from its components; it can still declare methods, overloaded constructors, static fields/static methods, and implement interfaces. A record is implicitly `final`; it cannot extend an arbitrary class.

## 3. Syntax and mandatory constraints

Given the following record:

~~~java
public record Product(String sku, int quantity) {
    public Product(String sku, int quantity) {
        // Validation, normalization...
        this.sku = sku;
        this.quantity = quantity;
    }
}
~~~

Remember the rules **that apply in modern Java**:

| Element | Rule for an explicit canonical constructor |
| --- | --- |
| Name | Matches the record name exactly, here `Product` |
| Parameter list | **Names, types, and order** correspond to all record components: `String sku, int quantity` |
| `varargs` | If a component uses `...`, the corresponding canonical parameter must also be varargs |
| Access level | The constructor must have at least the access level **of the record**; a `public record` requires a `public` canonical constructor |
| Type parameters | A canonical constructor **must not declare its own generic type parameters**; the record itself can be generic |
| `throws` | A canonical constructor **must not have a `throws` clause** |
| `this(...)` / `super(...)` | The body of a canonical constructor **must not contain an explicit constructor invocation** |
| Field initialization | Every `final` component field must be assigned according to definite assignment rules before the constructor completes normally |
| Number of canonical constructors | There can be **only one** canonical constructor; you cannot declare both the normal form and the compact form at the same time |

**Explanation of parameter names:** specifically for a canonical constructor, you cannot rename `sku` to `code` even though both are `String`. The name-matching condition is a record-specific rule, stricter than most ordinary class constructors.

**Explanation of visibility:** for `public record Product(...)` above, the constructor must be `public Product(...)`. For a package-private record, the canonical constructor can be package-private or `public`, but cannot be `private`. Records have been stable since Java 16; do not use the old Java 14 preview rules to decide access modifiers.

**About exceptions:** `throw new IllegalArgumentException(...)` or `throw new NullPointerException(...)` statements **are still valid** inside the constructor. Forbidding a `throws` clause does not mean you cannot throw unchecked exceptions. If you must read a file or call an API that throws a checked exception, consider a **static factory** outside the canonical constructor (section 7).

### A generic record still has a non-generic canonical constructor

~~~java
record Pair<L, R>(L left, R right) {
    Pair(L left, R right) {
        this.left = left;
        this.right = right;
    }
}
~~~

This is a valid standalone record declaration: `L` and `R` are the **record's type parameters**, not new type parameters declared by the constructor itself. The constructor has the exact two parameters from the record header.

## 4. Complete program: validation, normalization, and defensive copying

Practical example: the `Member` record stores a name, level, and list of roles. Input contract:

- `name` is non-null and not just whitespace; the stored value is normalized with `strip()`.
- `level >= 1`.
- `roles` is non-null and cannot be silently mutated by the caller after construction.
- The single-parameter constructor `Member(String name)` supplies valid defaults by **calling the canonical constructor**.

Save the entire program to **`RecordCanonicalDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class RecordCanonicalDemo {

    public record Member(String name, int level, List<String> roles) {

        // EXPLICIT canonical constructor: full names/types/order.
        public Member(String name, int level, List<String> roles) {
            String normalizedName =
                    Objects.requireNonNull(name, "name").strip();

            if (normalizedName.isBlank()) {
                throw new IllegalArgumentException("empty name");
            }
            if (level < 1) {
                throw new IllegalArgumentException(
                        "level must be positive");
            }

            List<String> copy = List.copyOf(
                    Objects.requireNonNull(roles, "roles"));

            // Each final field is assigned exactly once.
            this.name = normalizedName;
            this.level = level;
            this.roles = copy;
        }

        // Overloaded constructor: must delegate to the canonical constructor.
        public Member(String name) {
            this(name, 1, List.of("USER"));
        }
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("READER"));

        Member member = new Member("  An  ", 2, source);
        source.add("WRITER"); // modify the original list

        System.out.println(member);
        System.out.println(member.roles());
        System.out.println(new Member("Mai"));
        System.out.println(
                member.equals(new Member("An", 2, List.of("READER"))));

        try {
            new Member("  ", 2, List.of());
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }

        try {
            member.roles().add("ADMIN");
        } catch (UnsupportedOperationException ex) {
            System.out.println("immutable list");
        }
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac -encoding UTF-8 RecordCanonicalDemo.java
java RecordCanonicalDemo
~~~

**Stdout on OpenJDK 17+:**

~~~text
Member[name=An, level=2, roles=[READER]]
[READER]
Member[name=Mai, level=1, roles=[USER]]
true
empty name
immutable list
~~~

**Output explanation:**

1. `"  An  "` is normalized to `"An"` **before** being stored in `this.name`. The `name()` accessor therefore returns the normalized name.
2. `List.copyOf(source)` creates/uses an **unmodifiable** list with a snapshot of the original contents. Adding `"WRITER"` to `source` afterward does not change `member.roles()`.
3. The overloaded constructor `new Member("Mai")` calls `this(name, 1, List.of("USER"))`, so it goes through the same validation and initialization.
4. The compiler-provided `equals` for records is based on the components; two `Member` instances with the same values are evaluated as equal. For a `List` containing strings, the comparison is based on the list contents.
5. A whitespace-only name triggers `IllegalArgumentException`; the list from `List.copyOf` throws `UnsupportedOperationException` when a modification is attempted.
6. A record's `toString` typically displays the record name and components in the format shown in stdout, which is useful for debugging. You should not use the **resulting `toString` string** as a stable storage/interchange format because it is not a data exchange schema.

**Note on immutability:** a record only has `final` reference fields, which **does not automatically make the referenced objects deeply immutable**. `List.copyOf` protects the list structure; if the elements are mutable objects, they can still be modified through other references. Arrays also need special handling: if a component is `byte[]`, copy it in the constructor and when returning from the accessor if you want to prevent modification; furthermore, the default `equals` of a record with an array component does not compare array contents like `Arrays.equals`. Prefer representations that match your business value semantics.

## 5. Comparing the three canonical constructor forms

| Form | Syntax | Who assigns component fields? | When to use |
| --- | --- | --- | --- |
| **Implicit** | `record Point(int x, int y) {}` | Compiler | Only carrying values, no validation/normalization needed |
| **Explicit compact** | `Point { ... }` | Compiler assigns from parameters **after the block body** | Concise validation/normalization |
| **Explicit normal** | `Point(int x, int y) { ... }` | **Programmer must assign manually** | Want to explicitly specify each assignment, data creation flow, and defensive copies |

Example of a **compact canonical constructor**:

~~~java
import java.util.Objects;

record Label(String value) {
    Label {
        value = Objects.requireNonNull(value, "value").strip();
        if (value.isBlank()) {
            throw new IllegalArgumentException("value is blank");
        }
        // Do not write this.value = value; in a compact constructor.
    }
}
~~~

At the end of the `Label { ... }` body, the compiler assigns the `this.value` field from the normalized `value` parameter. Therefore, **you must not assign directly to a component field inside a compact constructor**. Semantically equivalent example using a **normal explicit canonical constructor**:

~~~java
import java.util.Objects;

record FullLabel(String value) {
    FullLabel(String value) {
        String cleaned = Objects.requireNonNull(value, "value").strip();
        if (cleaned.isBlank()) {
            throw new IllegalArgumentException("value is blank");
        }
        this.value = cleaned; // manual assignment required in the normal form
    }
}
~~~

The two records in the examples have **different names** to illustrate them independently. Inside **the same record**, you cannot declare both `Label(String value)` and `Label { ... }`: those are two ways of declaring the same canonical constructor, which causes a compile-time error.

The compact form is not "less modern" or "less safe" than the normal form; choose whichever makes the invariants clearest to read. The goal of this article is to deeply understand the **normal explicit canonical constructor**.

## 6. Overloaded constructors must always go through the canonical constructor

For a record with components `name`, `level`, `roles`, every **non-canonical** constructor must contain a **`this(...)`** call leading to another constructor of the same record, which ultimately reaches the canonical constructor:

~~~java
record Access(String code, int ttlSeconds) {

    Access(String code, int ttlSeconds) {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code required");
        }
        if (ttlSeconds <= 0) {
            throw new IllegalArgumentException("ttl must be positive");
        }
        this.code = code;
        this.ttlSeconds = ttlSeconds;
    }

    Access(String code) {
        this(code, 60); // Java 17–24 requires it first; Java 25+ allows a valid prologue before this(...)
    }
}
~~~

The snippet above is a standalone record declaration usable with Java 16+. `new Access("ABC")` creates a value with `ttlSeconds = 60`. You cannot write an overload that assigns only some fields, because all record fields must be initialized uniformly.

**Distinguish two important rules:**

- In a **canonical constructor**, you must not explicitly call `this(...)` or `super(...)`.
- In a **noncanonical constructor**, a `this(...)` call leading to the canonical constructor is mandatory. Do not mistake that restriction as applying to **every** constructor in a record.

This design prevents construction paths that bypass the invariants established by the canonical constructor.

**Update for Java 25+ (JEP 513 — Flexible Constructor Bodies):** In a noncanonical record constructor, the `this(...)` call is still **mandatory**, but starting in Java 25 it is no longer required to be the first statement. You are allowed to perform validation and parameter preparation statements in a *prologue* before `this(...)`, provided you obey the restrictions on uninitialized objects (no accessing instance state/`this` there). On Java 17–24, `this(...)` must be the first statement as in the `Access(String code)` example above. The following example compiles only at language level **Java 25 or higher**:

~~~java
record ValidatedAccess(String code, int ttlSeconds) {
    ValidatedAccess {
        if (code == null || code.isBlank()) throw new IllegalArgumentException("code");
        if (ttlSeconds <= 0) throw new IllegalArgumentException("ttl");
    }

    ValidatedAccess(String source) {
        String clean = source == null ? "" : source.strip(); // Java 25+ prologue
        this(clean, 60); // delegates to canonical constructor
    }
}
~~~

`javac --release 17` will reject a prologue before `this(...)`; to verify this example, use JDK 25+ with `--release 25` (or the corresponding later version). Source: https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html.

## 7. Input handling, checked exceptions, and static factories

A canonical constructor cannot declare `throws IOException`, `throws SQLException`, or any `throws` clause. When receiving data that may fail externally, consider a **static factory** that performs I/O and passes the result to the canonical constructor for validation. Do not turn a checked exception into an unchecked one merely to bypass the restriction without a clear error contract.

Example of a **standalone record declaration**, using the imports shown:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

record Config(String value) {

    Config(String value) {
        String cleaned = Objects.requireNonNull(value, "value").strip();
        if (cleaned.isBlank()) {
            throw new IllegalArgumentException("Empty configuration");
        }
        this.value = cleaned;
    }

    static Config fromFile(Path path) throws IOException {
        String content = Files.readString(
                Objects.requireNonNull(path, "path"),
                StandardCharsets.UTF_8);
        return new Config(content);
    }
}
~~~

`Config.fromFile(path)` can declare checked I/O exceptions, while every valid `Config` object is still created through the canonical constructor. `Files.readString` is suitable for small configuration files; large files should be read line by line or streamed to avoid holding the entire content in memory. A static factory is an **ordinary method**, not subject to the `throws` restriction of a canonical constructor.

Exceptions in a constructor should carry clear meaning: `Objects.requireNonNull` indicates a missing value violating the contract; `IllegalArgumentException` indicates data that has a value but violates a rule (for example an empty string or negative number). For public APIs, document the contract and possible errors clearly.

## 8. Common compile-time errors

The snippets below are **intentionally wrong** to study the language rules; they are not runnable programs.

### 8.1. Forgetting to assign a field

~~~java
record BadPoint(int x, int y) {
    BadPoint(int x, int y) {
        this.x = x;
        // ERROR: final field y has not been initialized
    }
}
~~~

**Why it fails:** the compiler does not auto-fill `this.y = y` for the normal canonical form. Every normal completion path must initialize `y` according to the rules. Fix by adding `this.y = y;` after checking the relevant conditions.

### 8.2. Parameter does not share the component name

~~~java
record BadName(String name) {
    BadName(String other) {
        this.name = other;
    }
    // ERROR: canonical parameter must be named name
}
~~~

The signature matches component `String name`, but the formal parameter **name** differs, so it is invalid. Fix to `BadName(String name)`.

### 8.3. Weaker visibility than a public record

~~~java
public record PublicId(String value) {
    PublicId(String value) { // ERROR: must be public
        this.value = value;
    }
}
~~~

For a public record, fix to `public PublicId(String value)`. In a real Java file, a top-level public record must be saved with the matching filename, e.g., `PublicId.java`.

### 8.4. Declaring `throws` on a canonical constructor

~~~java
record BadConfig(String value) {
    BadConfig(String value) throws java.io.IOException {
        this.value = value;
    }
    // ERROR: canonical constructor cannot have a throws clause
}
~~~

Move the checked-exception operation out to a factory method, as in the example in section 7.

### 8.5. Assigning a field twice or declaring two canonical constructors

~~~java
record BadAssignment(int count) {
    BadAssignment(int count) {
        this.count = count;
        this.count = 10; // ERROR: final field already assigned
    }
}
~~~

A record also cannot declare **both** `BadAssignment(int count) { ... }` and `BadAssignment { ... }`. Keep exactly **one** canonical constructor form.

### 8.6. Forgetting to delegate in an overloaded constructor

~~~java
record BadOverload(String code, int ttl) {
    BadOverload(String code, int ttl) {
        this.code = code;
        this.ttl = ttl;
    }

    BadOverload(String code) {
        // ERROR: missing this(code, default_value)
    }
}
~~~

Fix to `BadOverload(String code) { this(code, 60); }`. There is no automatic default no-arg constructor unless the record has no components or you define a valid overload yourself.

## 9. Subtle details often confused when designing records

### 9.1. `final` fixes the reference, not deep immutability

~~~java
import java.util.List;

record UnsafeRoles(List<String> roles) {}
~~~

If you pass in `new ArrayList<>(...)` and then mutate that list, the `roles()` component can change its contents even though the record's field is `final`. This causes `equals`, `hashCode`, and observable behavior to change over time. Modern practice is to explicitly decide whether an immutable snapshot is needed, such as copying with `List.copyOf` in the canonical constructor. `List.copyOf` disallows `null` elements; you must account for this constraint when designing the data. With mutable elements, copying only the list **does not create a deep copy**.

### 9.2. Validate before storing

In an explicit canonical constructor, it is easy to control by creating **normalized local variables**, validating all values, and then assigning the fields once:

~~~java
record UserName(String value) {
    UserName(String value) {
        String cleaned = java.util.Objects
                .requireNonNull(value, "value").strip();

        if (cleaned.length() < 3) {
            throw new IllegalArgumentException("Minimum length is 3");
        }
        this.value = cleaned;
    }
}
~~~

If validation throws an exception, the object is not constructed successfully. Avoid assigning an unvalidated value and then writing further assignments to "fix" the `final` field, as that violates definite assignment.

### 9.3. Records do not replace every class

Records fit *value carriers* whose state is represented by their components. If an entity has a lifecycle that changes frequently (for example, an entity needing stable identity and updates to many fields), an ordinary class may be a better fit. Do not choose a record just to get `toString`/`equals` automatically if the data model requires different invariants, setters, lifecycles, or identity.

### 9.4. Use the right compiler version

Use **JDK 17 or newer** for the examples here, because records are already stabilized:

~~~bash
javac --release 17 -encoding UTF-8 RecordCanonicalDemo.java
java RecordCanonicalDemo
~~~

`--release 17` makes the compiler use the API/syntax set compatible with Java 17, though you still need a JDK capable of executing the generated class file version. Do not use `--enable-preview`: that is not a requirement of current records. If a project is forced to use Java 14, records were a preview feature back then; you should not present that preview version as a current production choice.

## 10. Checklist before writing an explicit canonical constructor

- [ ] The record header has the right components, types, order, and intended data semantics.
- [ ] The normal constructor has the **same name as the record**, matching parameter names/types/order, and valid visibility.
- [ ] No separate type parameters, `throws` clause, or explicit `this(...)`/`super(...)` in the **canonical** constructor.
- [ ] Required inputs are validated/normalized according to current business rules.
- [ ] Every `final` component field is assigned exactly once on every normal completion path.
- [ ] All overloaded constructors delegate via `this(...)` to the canonical constructor.
- [ ] For `List`, arrays, or mutable objects, inbound/outbound data defense and `equals` semantics have been decided.
- [ ] Both normal and compact canonical constructors are not declared at the same time.
- [ ] Examples compile on Java 17+ without requiring preview.

## 11. Practice exercises

1. Create `record Temperature(double celsius)` with an explicit canonical constructor that accepts only `Double.isFinite(celsius)` values strictly above absolute zero (`-273.15` °C). Test `Double.NaN`, infinity, and `-300`.
2. Create `record Email(String value)`; check for null, blank, and normalize whitespace according to a contract. Distinguish **validating** from **automatically lowercasing everything**, because the local part before `@` may have case-sensitive semantics depending on the mail system.
3. Add an overload `Member(String name)` for the 3-component record and explain why it must call `this(name, 1, List.of("USER"))`.
4. Convert `Label`'s explicit canonical constructor to a compact constructor, then rewrite it back. Point out who is responsible for assigning `this.value` in each form.
5. Create a record holding a `List<String>`, compare behavior **without copying** vs. `List.copyOf`, and try modifying the original list after creation.
6. Try removing the `this.y = y` assignment in `Point(int x, int y)` and read the compiler error. Try renaming parameter `y` to `other` and observe the different error.
7. Write a static factory `fromFile(Path) throws IOException` for a record; keep the canonical constructor focused solely on validating the read data.

### Java standard references

- [Java Language Specification – Record Classes, `8.10](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10)
- [Java Language Specification – Normal Canonical Constructors, `8.10.4.1](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10.4.1)
- [Java Language Specification – Compact Canonical Constructors, `8.10.4.2](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10.4.2)

**Takeaway:** the canonical constructor is the standard initialization point of a record. When declaring the **explicit normal form**, you must keep the exact component signature, validate/normalize data, and **manually initialize all `final` fields**. Every overload must pass through it; the compact constructor is the shorter form with automatic field assignment.