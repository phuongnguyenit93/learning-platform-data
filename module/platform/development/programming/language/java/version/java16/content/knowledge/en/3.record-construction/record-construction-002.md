# Access Control of the Canonical Constructor vs. the Record

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record`. This lesson uses language rules standardized since Java 16, without relying on preview features or deprecated practices.

## Learning Objectives

After this lesson, you will be able to:

- Explain why the **canonical constructor** must have an access level compatible with the access level of the `record`.
- Distinguish the access level of an **implicitly generated** canonical constructor from an **explicitly declared** canonical constructor.
- Write the proper modifier for both full and **compact** canonical constructors.
- Identify cases where a constructor is `public` yet the record type itself remains inaccessible from outside.
- Design record APIs with input validation while upholding Java's access control rules.

## 1. Core Rule

A record is a data type whose components are listed in its declaration header. Given:

```java
public record UserId(String value) {}
```

Java provides a **canonical constructor** corresponding to the `String value` component, allowing instantiation with:

```java
UserId id = new UserId("U-001");
```

Regarding **access control**, Java applies two rules:

1. **No canonical constructor declared:** the compiler generates a canonical constructor with **the same access level as the record**.
2. **Canonical constructor declared:** the access level of the canonical constructor must be **at least as broad as the record's access level**. It may be broader if the declaration context allows it.

In other words, when a record is public, its canonical constructor must also be public. This ensures that component-based instantiation remains available to any code that has access to the record type.

**Distinguish two kinds of access:** to execute `new SomeRecord(...)`, the calling code must have access to **both the `SomeRecord` type and the matching constructor**. A `public` constructor does not automatically make the record type `public`.

## 2. `public` Record: Canonical Constructor Must Be `public`

Place the following declaration in `UserId.java`:

```java
public record UserId(String value) {}
```

Without an explicit constructor, Java generates a `public` canonical constructor, semantically equivalent to:

```java
// Alternative version for illustration: do not declare both
// alongside the constructorless version above.
public record UserId(String value) {
    public UserId(String value) {
        this.value = value;
    }
}
```

Thus, code in other packages can call `new UserId("U-001")` when the type is properly exposed on the API boundary (for example, an exported package if using named modules).

If you write the canonical constructor yourself, it must be declared `public`:

```java
import java.util.Objects;

public record UserId(String value) {
    public UserId {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be empty");
        }
    }
}
```

`public UserId { ... }` is a **compact canonical constructor**. It has an implicit parameter `value` derived from the header, and the compiler automatically assigns the component field when the constructor body finishes normally.

The important point here is the **`public` keyword before the constructor name**, because the compact form's access level follows the exact same rule as the full canonical form.

### Invalid example: narrowing access

```java
// WRONG: the canonical constructor is package-private,
// while the record is declared public.
public record UserId(String value) {
    UserId {
        if (value == null) {
            throw new IllegalArgumentException("null value");
        }
    }
}
```

Java reports a compilation error because the explicitly declared canonical constructor has narrower access than the record. Omitting the modifier here creates a **package-private constructor**; it does not mean the compiler will automatically add `public`.

The same error applies to the full form:

```java
// WRONG: private canonical constructor on a public record.
public record UserId(String value) {
    private UserId(String value) {
        this.value = value;
    }
}
```

The fix in both cases: change the canonical constructor's modifier to `public`.

## 3. What Options Does a Package-Private Record Have?

A top-level record can omit `public`. In that case, the record itself is **package-private**:

```java
// File: InternalTag.java
record InternalTag(String code) {}
```

The implicitly generated canonical constructor is also **package-private**. Code in the same package can instantiate it:

```java
InternalTag tag = new InternalTag("INTERNAL");
```

You can declare an explicit canonical constructor with package-private access:

```java
record InternalTag(String code) {
    InternalTag {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code is required");
        }
    }
}
```

Or declare it **broader**, with `public`:

```java
record InternalTag(String code) {
    public InternalTag {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code is required");
        }
    }
}
```

Both options are valid; each snippet is an **alternative version** of `InternalTag`.

However, even though the second version's constructor is `public`, code outside the package **cannot directly reference the `InternalTag` type**, because the record itself remains package-private. This is why you must check the access level of the **type** and the **constructor** separately.

On the other hand, you cannot declare a `private` canonical constructor in a package-private top-level record: `private` is narrower than the type's package-private access.

## 4. Rules Table: Implicitly Generated vs. Explicitly Declared Constructors

The table below covers valid record declarations at top-level or as a member record of a class:

| Record access level | Declaration site | Implicitly generated canonical constructor | Minimum access of explicit canonical constructor |
| --- | --- | --- | --- |
| `public` | Top-level or member | `public` | `public` |
| Package-private (no modifier) | Top-level or member | Package-private | Package-private |
| `protected` | Member of an eligible enclosing type | `protected` | `protected` |
| `private` | Member of an eligible enclosing type | `private` | `private` |

**Notes:**

- A top-level record cannot be declared `protected` or `private`. These two modifiers apply to **member records** in valid contexts.
- The "at least as broad as the record" rule applies to both full and compact canonical constructors.
- The implicitly generated access level **equals** the record's; an explicitly declared constructor's access **may be broader** than the record's. The table shows the **minimum** access, not a requirement that modifiers always match identically.
- Access modifiers are unrelated to component order or types; those are separate rules of the canonical constructor.

## 5. Nested Records in a Class: Consider the Enclosing Class Too

A record declared as a member of a class is a **nested record**, and by language rules it is an **implicitly `static`** member class. Therefore, it does not need an instance of the enclosing class to be instantiated.

Example in `Registry.java`:

```java
public class Registry {

    // Record type used only internally by Registry.
    private record Entry(String key, int revision) {}

    // Record type publicly exposed through Registry.
    public record Snapshot(String key, int revision) {}
}
```

Two canonical constructors are generated automatically:

- `Registry.Entry` has a **private** canonical constructor, matching the `private` record.
- `Registry.Snapshot` has a **public** canonical constructor, matching the `public` record.

Inside `Registry`, code can instantiate both records:

```java
public class Registry {
    private record Entry(String key, int revision) {}
    public record Snapshot(String key, int revision) {}

    public Snapshot snapshot() {
        Entry entry = new Entry("A-1", 3);
        return new Snapshot(entry.key(), entry.revision());
    }
}
```

From outside, `Registry.Snapshot` can be instantiated (when `Registry` and its package are accessible):

```java
Registry.Snapshot snapshot = new Registry.Snapshot("A-1", 3);
```

Conversely, `Registry.Entry` is `private`, so code outside `Registry` cannot reference it directly.

### Explicit constructors in nested records

```java
public class Registry {

    private record Entry(String key) {
        private Entry {
            if (key == null || key.isBlank()) {
                throw new IllegalArgumentException("key is required");
            }
        }
    }

    public record Snapshot(String key) {
        public Snapshot {
            if (key == null || key.isBlank()) {
                throw new IllegalArgumentException("key is required");
            }
        }
    }
}
```

This example uses the exact minimum access level for each canonical constructor: `private` for `Entry` and `public` for `Snapshot`.

An explicit constructor of a nested record can be broader than the record's access; however, **a public constructor does not broaden access to the record type itself**.

## 6. Check Both Type Access and Constructor Access

Imagine a library with two packages:

```text
src/
  com/example/internal/InternalCode.java
  com/example/api/PublicCode.java
  com/example/client/Client.java
```

A package-private record in the internal package:

```java
// InternalCode.java
package com.example.internal;

record InternalCode(String value) {
    public InternalCode {}
}
```

The canonical constructor here is `public` and **valid**, yet the `InternalCode` type remains package-private. Therefore, code in `com.example.client` cannot write:

```java
// WRONG: cannot access type InternalCode from another package.
com.example.internal.InternalCode code =
        new com.example.internal.InternalCode("X");
```

To allow external callers to use it directly, the library must expose the type in the API with the appropriate access level:

```java
// PublicCode.java
package com.example.api;

public record PublicCode(String value) {
    public PublicCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
    }
}
```

From another package in a suitable environment:

```java
import com.example.api.PublicCode;

PublicCode code = new PublicCode("X");
```

**When the application uses the Java Platform Module System (JPMS):** in addition to the `public` modifier, the API package must be `exports`ed by its module to the consuming code; `requires`/module readability requirements still apply. This is a **module-level access control layer**, and it does not change the canonical constructor's access rules.

Therefore, whenever a `new` call fails with an access error, determine whether you are hitting **type access**, **constructor access**, or a **module boundary**.

## 7. You Cannot Hide the Canonical Constructor of a `public record`

With an ordinary class, you can write a `private` constructor to force callers through a factory method. With a **public record**, however, the canonical constructor must be `public`. This example is invalid:

```java
// WRONG: cannot hide the canonical constructor of a public record.
public record Port(int number) {
    private Port(int number) {
        this.number = number;
    }

    public static Port of(int number) {
        return new Port(number);
    }
}
```

If you want a well-named factory method, you can still provide one, but the canonical constructor must be public and **protect the data invariants itself**:

```java
public record Port(int number) {

    public Port {
        if (number < 1 || number > 65535) {
            throw new IllegalArgumentException(
                    "TCP/UDP port must be between 1 and 65535"
            );
        }
    }

    public static Port of(int number) {
        return new Port(number);
    }
}
```

Both creation paths are valid and go through validation:

```java
Port a = Port.of(8080);
Port b = new Port(8080);

// Port.of(0);    // IllegalArgumentException
// new Port(0);   // IllegalArgumentException
```

When choosing a record for a public API, design around the property of **having a public canonical constructor**. If the design genuinely requires forbidding external code from calling constructors and forcing creation through a factory, an **ordinary class** is usually more suitable.

## 8. Overloaded Constructors Have Their Own Access Control

The "not narrower than the record" rule applies to the **canonical constructor**. An **overloaded (non-canonical) constructor** can use a different modifier, such as `private`, provided that it delegates to another constructor of the same record per Java's rules.

```java
public record UserId(String value) {

    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
    }

    // Secondary constructor, not the canonical constructor.
    private UserId() {
        this("GUEST");
    }

    public static UserId guest() {
        return new UserId();
    }
}
```

Calls from outside:

```java
UserId normal = new UserId("U-001"); // Allowed: public canonical
UserId guest  = UserId.guest();      // Allowed: public factory

// new UserId(); // WRONG from outside: zero-arg overload is private
```

The two constructors have different purposes and rules:

| Constructor | Signature | Access level | Reason |
| --- | --- | --- | --- |
| Canonical | `UserId(String value)` | `public` | A `public` record requires its canonical constructor to be at least `public`. |
| Overloaded | `UserId()` | `private` | An overload has its own modifier and must delegate via `this(...)`. |

Do not infer from a `private` overloaded constructor that the canonical constructor can be `private`.

## 9. Common Misconceptions

| Misconception | What to remember |
| --- | --- |
| "Omitting the modifier on a compact constructor in a `public record` makes Java add `public` automatically." | False. That declares an explicit package-private constructor and violates the canonical constructor's access rule. |
| "The implicitly generated constructor is always `public`." | False. It has **the same access level as the record**. |
| "A record's constructor must have the exact same access level as the record." | Not quite accurate. An **implicitly generated** constructor has the same level; an **explicit** constructor is allowed to be broader. |
| "If the constructor is `public`, any package can use it." | False. The record type itself must be accessible; with JPMS, module boundaries must also be satisfied. |
| "The canonical constructor can be `private` like in a normal class to enforce a factory." | Invalid for a `public record`. |
| "Every constructor in a public record must be `public`." | False. This constraint applies to the **canonical constructor**; overloads can be `private`. |
| "A nested record requires an outer class instance to call its constructor." | False. Member records are implicitly `static`. |

## 10. Practice and Answers

### Exercise 1: Which constructor is valid?

Consider the record:

```java
public record Temperature(double celsius) {}
```

Which version can replace the empty body?

**A**

```java
public record Temperature(double celsius) {
    Temperature {
        if (Double.isNaN(celsius)) {
            throw new IllegalArgumentException("NaN");
        }
    }
}
```

**B**

```java
public record Temperature(double celsius) {
    public Temperature {
        if (Double.isNaN(celsius)) {
            throw new IllegalArgumentException("NaN");
        }
    }
}
```

**Answer:** Only **B** is valid. A omits `public`, giving the explicit canonical constructor narrower access than the record.

### Exercise 2: Why can't it be called from another package?

```java
// package com.example.internal;
record SessionKey(String text) {
    public SessionKey {}
}
```

A class in `com.example.client` tries to call `new SessionKey("abc")` and hits an access error.

**Answer:** `SessionKey` is a package-private type. Even though the canonical constructor is `public`, code outside the package cannot see the type. To expose the type publicly, declare `public record SessionKey` in `SessionKey.java`, and also satisfy module export/readability rules if using JPMS.

### Exercise 3: Can the `private` constructor be kept?

```java
public record AccountId(String value) {
    public AccountId {
        if (value == null) {
            throw new IllegalArgumentException("value");
        }
    }

    private AccountId() {
        this("ANONYMOUS");
    }
}
```

**Answer:** Both constructors are valid. `public AccountId { ... }` is the canonical constructor; `private AccountId()` is an overloaded constructor delegating via `this("ANONYMOUS")`. External code can still call `new AccountId("A-1")` but cannot call `new AccountId()`.

### Exercise 4: Record or class?

A library wants a public data type where external code **must never be allowed to call any constructor directly**, and instances may only be obtained through a factory method that can choose to return cached instances.

**Suggested answer:** An ordinary class with a `private` constructor is usually more appropriate. With a `public record`, the canonical constructor must be `public`, so external code can call that constructor directly.

## Key Takeaways

- An **implicitly generated** canonical constructor has the same access level as its record.
- An **explicit** canonical constructor, including a compact constructor, must have access **at least as broad as** the record.
- Access to a constructor does not guarantee access to its enclosing type; you must also account for enclosing classes, packages, and module boundaries.
- Access control rules for the canonical constructor **differ** from those for overloaded constructors.
- For a `public record`, place validation checks directly in the canonical constructor so every instantiation path is enforced.

## References

- [Java Language Specification — `8.10.4, Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4).
- [Java Language Specification — `6.6, Access Control](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.6).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
