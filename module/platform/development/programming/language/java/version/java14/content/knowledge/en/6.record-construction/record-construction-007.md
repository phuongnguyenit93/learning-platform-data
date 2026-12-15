# Constructor Access Level Rules in Standard Records (Java 16+)

> Lesson from the Java record construction section. `record` appeared as a preview feature in Java 14/15, but has been a **standard feature since Java 16**. The rules and examples below use stable record syntax, still applicable in modern Java (compilable with JDK 17+), without relying on outdated preview guidance.

## 1. What is a canonical constructor and why is its access level constrained?

With the declaration `record Point(int x, int y) {}`, Java defines two **record components**, `x` and `y`. A record has a **canonical constructor** whose parameter list matches the components in order and data types. That constructor is responsible for initializing the record's components. If none is explicitly declared, the compiler generates an implicit canonical constructor; if you want to validate or normalize inputs, you can declare the constructor explicitly.

**Core rule of standard Java:** an explicitly declared canonical constructor must have an access level **at least as accessible as the record itself**. This applies equally to both forms: a **normal canonical constructor** with the full parameter list and a **compact canonical constructor** of the form `RecordName { ... }`.

For example, `public record Ticket(String code) {}` promises external code that the `Ticket` type is visible and has a way to construct instances from its components. Consequently, a `private Ticket(...)` canonical constructor or a `Ticket { ... }` without `public` is invalid inside a `public record`.

### Access level rule table

| Record access level | Valid access level of explicit canonical constructor | Invalid levels |
|---|---|---|
| `public record` | **`public`** | `protected`, package-private (no modifier), `private` |
| `protected record` (valid only in a suitable member position inside a class) | **`protected` or `public`** | package-private, `private` |
| Package-private `record` (no modifier) | **package-private, `protected`, or `public`** | `private` |
| `private record` (member record inside a class) | **`private`, package-private, `protected`, or `public`** | None narrower than `private` |

**Do not confuse type accessibility with constructor accessibility.** Declaring a `public` constructor inside a `private` nested record does not automatically make that record accessible outside the enclosing class. To construct a record from another location, the calling code must have access to **both the record type and the constructor** (and is also subject to module/package rules if applicable).

**Declaration scope:** a top-level record can only be `public` or package-private; `protected`/`private` are invalid at top level. The `protected` and `private` levels in the table apply to **member records** declared inside a class, where those modifiers are permitted. Member records are implicitly `static` nested classes.

## 2. What access level does the implicit constructor have?

When a record does not declare an explicit canonical constructor, the compiler supplies a canonical constructor with an access level matching the record (for a package-private record, the constructor also has package-private access). You do not need to write a constructor manually just to instantiate the record.

```java
// File UserId.java, placed in an appropriate package.
public record UserId(String value) { }
```

In this case, `new UserId("A17")` is allowed wherever `public UserId` is visible: the compiler generated the canonical constructor `public UserId(String value)` in behavior and accessibility. A record component produces a `private final` field and a `public` accessor `value()`; the `private` level of the field **does not** make the canonical constructor `private`.

For a package-private record:

```java
record InternalKey(String value) { }
```

`InternalKey`'s implicit canonical constructor has package-private access; code in the same package can call `new InternalKey("A17")`, whereas code outside the package is restricted by access to the `InternalKey` type.

Records **do not automatically have** a no-arg constructor like ordinary classes: `record Pair(int x, int y) {}` has a canonical constructor taking two parameters. `new Pair()` is invalid unless you explicitly define an additional constructor `Pair() { this(0, 0); }`. For `record Empty() {}`, the canonical constructor inherently has an empty parameter list.

## 3. Normal canonical constructor: must declare sufficiently wide access

A normal canonical constructor repeats the exact parameter names and types corresponding to the components in the record header. For example, `public record Account(String owner, int level)` has the normal canonical constructor `public Account(String owner, int level)`.

```java
import java.util.Objects;

public record Account(String owner, int level) {
    public Account(String owner, int level) {
        this.owner = Objects.requireNonNull(owner, "owner").trim();
        if (level < 0) {
            throw new IllegalArgumentException("level must be non-negative");
        }
        this.level = level;
    }
}
```

This is the **complete example for `Account.java`**. Declaring `public Account` is valid because the record is `public`. With a normal canonical constructor, the programmer initializes component fields per definite assignment rules; you cannot omit a record field. When data is invalid, the constructor is allowed to throw unchecked exceptions (`IllegalArgumentException`) as shown above.

You must not rename canonical parameters to `String name, int value` when the header is `String owner, int level`: the parameters of a normal canonical constructor must have **the same names and types** matching the components. A canonical constructor also cannot declare a `throws` clause or call `this(...)`/`super(...)`; software can use unchecked exceptions for validation errors. These constraints are record constructor rules, independent of access level.

## 4. Compact canonical constructor: shorter syntax, same access rules

A compact constructor omits the parameter list and lets the compiler assign component fields automatically after the constructor body completes normally. It **is still the canonical constructor**, not a different kind of constructor.

```java
import java.util.Objects;

public record Product(String code, int quantity) {
    public Product {
        code = Objects.requireNonNull(code, "code").trim();
        if (code.isEmpty()) {
            throw new IllegalArgumentException("code is empty");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

This is a **standalone file `Product.java`**. Writing `public Product { ... }` is mandatory because `Product` is a public record. Parameters `code` and `quantity` are supplied implicitly by the compiler; you can reassign the **parameter** `code = code.trim()` to normalize it. After the compact constructor body, Java automatically assigns the final parameter values to the record fields.

Attempting to assign `this.code = ...` directly inside a compact constructor is a compile-time error; if you want to initialize component fields manually, use a normal canonical constructor. A compact constructor has no parameter list, no `throws` clause, no `return` statements, and no explicit constructor invocations. There can be **only one canonical constructor**: you cannot declare both a normal canonical and a compact canonical constructor in the same record.

**Frequently forgotten detail:** the modifier before a compact constructor is the modifier of the canonical constructor. `Product { ... }` inside `public record Product` **does not** implicitly inherit `public`; if you write an explicit declaration, you must write `public Product { ... }`.

## 5. Additional (non-canonical) constructors are allowed to be `private`

Not every constructor in a record is canonical. A constructor with a parameter list different from the canonical signature is a **non-canonical constructor**. The "at least as accessible as the record" constraint stated above **applies only to the canonical constructor**; non-canonical constructors can use narrower access levels, including `private`, provided they follow normal constructor access rules.

```java
public record Coordinate(int x, int y) {
    public Coordinate {
        if (x < 0 || y < 0) {
            throw new IllegalArgumentException("coordinates must be non-negative");
        }
    }

    private Coordinate(int same) {
        this(same, same); // Delegates initialization to the canonical constructor.
    }

    public static Coordinate onDiagonal(int value) {
        return new Coordinate(value); // Method inside the record can call the private constructor.
    }
}
```

This is a **standalone file `Coordinate.java`**. `new Coordinate(1, 2)` can be called externally wherever the public record is visible; `new Coordinate(3)` **cannot** be called directly from external code because the one-parameter constructor is `private`, whereas `Coordinate.onDiagonal(3)` is valid. Additional constructors must delegate via a call to another constructor of the record (`this(...)`), ultimately leading to the canonical constructor; the example puts `this(...)` first in the body, so it is JDK 17+ compatible.

**Implication for API design:** you cannot declare `public record R(...)` and then make the canonical constructor `private` merely to force all clients to use a factory. A public record has a public canonical constructor by language specification. You can still provide static factories for convenience, validate values in the canonical constructor, and hide unwanted **additional** constructors. If business rules truly forbid clients from invoking a constructor taking all components, consider using an ordinary class instead of a public record.

## 6. Nested records inside a class and choosing `protected` / `private`

Inside a class, a member record can bear access modifiers not allowed on top-level records. The access level of the canonical constructor must match the level of the **nested record**, not automatically that of the enclosing class.

```java
public class Catalogue {
    public record PublicCode(String code) {
        public PublicCode { }
    }

    protected record ProtectedCode(String code) {
        protected ProtectedCode { }
    }

    record PackageCode(String code) {
        PackageCode { }
    }

    private record PrivateCode(String code) {
        private PrivateCode { }
    }
}
```

This is a **standalone illustrative file `Catalogue.java`**. All four declarations are valid. For `private record PrivateCode`, you could write a wider constructor like `public PrivateCode { }`, though doing so does not change the `private` access level of the record type. For `protected record ProtectedCode`, a `protected` or `public` constructor is valid; a package-private or `private` constructor is an error.

A member record inside an `interface` is an **implicitly `public static`** member type; therefore, declaring an explicit canonical constructor inside that record must also satisfy the requirements of a public record. Controlling access across package/module boundaries also requires checking the enclosing class's accessibility and package export rules, in addition to constructor modifiers.

## 7. Complete example: four access levels and an additional constructor

Create a single file named `RecordConstructorAccessDemo.java` with the program below. All records reside inside an enclosing class so that the `protected` and `private` examples appear in valid Java positions.

```java
public class RecordConstructorAccessDemo {
    public record PublicOrder(String code, int count) {
        public PublicOrder {
            if (code == null || code.isBlank()) {
                throw new IllegalArgumentException("code is required");
            }
            if (count <= 0) {
                throw new IllegalArgumentException("count must be positive");
            }
            code = code.trim();
        }

        private PublicOrder(String code) {
            this(code, 1);
        }

        public static PublicOrder one(String code) {
            return new PublicOrder(code);
        }
    }

    record PackageOrder(String code) {
        PackageOrder {
            code = code.trim();
        }
    }

    protected record ProtectedOrder(String code) {
        protected ProtectedOrder {
            code = code.trim();
        }
    }

    private record PrivateOrder(String code) {
        private PrivateOrder {
            code = code.trim();
        }
    }

    public record FullOrder(String code) {
        public FullOrder(String code) {
            this.code = java.util.Objects.requireNonNull(code).trim();
        }
    }

    public static void main(String[] args) {
        System.out.println(new PublicOrder("  A-12  ", 2));
        System.out.println(PublicOrder.one("B-3"));
        System.out.println(new PackageOrder(" C-4 "));
        System.out.println(new ProtectedOrder(" P-5 "));
        System.out.println(new PrivateOrder(" S-6 "));
        System.out.println(new FullOrder(" X-7 "));

        try {
            new PublicOrder("BAD", 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17+ (no `--enable-preview` needed):

```bash
javac -encoding UTF-8 RecordConstructorAccessDemo.java
java RecordConstructorAccessDemo
```

**Exact stdout:**

```text
PublicOrder[code=A-12, count=2]
PublicOrder[code=B-3, count=1]
PackageOrder[code=C-4]
ProtectedOrder[code=P-5]
PrivateOrder[code=S-6]
FullOrder[code=X-7]
count must be positive
```

Explanation: `PublicOrder` has a **public compact canonical constructor** to validate and normalize data. The `private` single-parameter constructor is called only inside the record through the `one` factory. `PackageOrder`, `ProtectedOrder`, and `PrivateOrder` demonstrate that constructors at the same access level as their nested records are all valid. `FullOrder` uses a `public` **normal canonical constructor** and assigns the field directly. When `count = 0`, the constructor checks invariants and throws an exception; thus no object holding invalid data is created.

## 8. Common incorrect patterns (snippets intentionally fail to compile)

**Error 1 — omitting `public` on the compact constructor of a public record:**

```java
public record BadTicket(String code) {
    BadTicket { // ERROR: package-private canonical constructor is narrower than public record.
        code = code.trim();
    }
}
```

**Fix:** `public BadTicket { ... }`, or omit the constructor entirely if no validation/normalization is needed.

**Error 2 — declaring a `private` canonical constructor in a public record:**

```java
public record BadId(String value) {
    private BadId(String value) { // ERROR: canonical constructor cannot be private.
        this.value = value;
    }
}
```

**Fix:** change to `public BadId(String value)` or `public BadId { ... }`. Wanting to hide record creation does not allow narrowing a public record's canonical constructor.

**Error 3 — package-private record with a private canonical constructor:**

```java
record InternalRecord(int id) {
    private InternalRecord { // ERROR: package-private record cannot have private canonical.
        if (id < 0) throw new IllegalArgumentException("id");
    }
}
```

**Fix:** use `InternalRecord { ... }` (package-private), `protected InternalRecord { ... }`, or `public InternalRecord { ... }` as intended.

**Error 4 — mistaking a single-parameter overload for canonical when the record has two components:**

```java
public record BadPoint(int x, int y) {
    private BadPoint(int x) {
        this.x = x; // ERROR: additional constructor must delegate, not initialize fields directly.
        this.y = x;
    }
}
```

**Fix:** `private BadPoint(int x) { this(x, x); }`. This overload can be `private` because it **does not** match the canonical signature. This case is a constructor delegation error, not a canonical constructor access-level violation.

**Error 5 — using both compact and normal canonical constructors simultaneously:**

```java
public record BadPair(int left, int right) {
    public BadPair { }
    public BadPair(int left, int right) {
        this.left = left;
        this.right = right;
    } // ERROR: two declarations are both canonical constructors.
}
```

**Fix:** pick one of the two canonical forms; if you want another construction path, that constructor must have a different signature and delegate via `this(...)`.

## 9. Checklist when designing a record's constructors

1. **Determine whether the record is public, protected, package-private, or private.** At top level, choose only public/package-private; protected/private are valid nested-member cases.
2. **Determine whether a constructor is canonical.** The normal canonical signature is based on the component list; a compact constructor is always the canonical constructor.
3. **If canonical is declared explicitly, ensure its access level is no narrower than the record.** A public record requires public canonical; a protected record needs protected/public; package-private cannot be private; a private record permits all levels.
4. **If no validation or normalization logic is needed, consider leaving the canonical constructor implicit.** The compiler generates it with the right access level.
5. **If multiple creation paths are needed, use additional constructors or factories.** Additional constructors can be private, but must forward initialization to another constructor of the record (`this(...)`).
6. **Maintain data invariants in the canonical constructor.** A public record cannot hide its canonical constructor; invalid data must be blocked right at this construction path.
7. **Check from the actual caller location.** A public constructor in a private nested record still does not expose access to the type; conversely, methods inside the enclosing class can validly access private members.
8. **Use a modern target JDK.** Code in this lesson targets standard records from Java 16, so compile with JDK 17+ without preview flags. Do not copy experimental flags or rules from Java 14/15.

## Official reference documentation

- Java Language Specification, §8.10.4 *Record Constructor Declarations* (access rules for canonical and compact constructors): https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4
- Java Language Specification, §8.10 *Record Classes*: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10
- Oracle, *Record Classes* (stable record syntax and usage): https://docs.oracle.com/en/java/javase/17/language/records.html
- Oracle, *Java Language Changes* (records becoming a standard feature in Java 16): https://docs.oracle.com/en/java/javase/17/language/java-language-changes.html