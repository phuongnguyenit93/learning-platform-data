# Secondary Constructors and the `this(...)` Delegation Requirement

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record`. This lesson explains secondary (non-canonical) constructors, the requirement to delegate to the canonical constructor, and Java 25's important change regarding where `this(...)` can appear.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish a record's canonical constructor from secondary constructors.
- Explain why every non-canonical constructor must delegate via `this(...)` to another constructor of the same record.
- Organize overload chains so they ultimately reach the canonical constructor.
- Use secondary constructors to provide default values or convert input forms.
- Identify delegation cycles and invalid `super(...)` calls.
- Apply Java-version-appropriate rules: starting in Java 25, valid statements can appear before `this(...)`.
- Avoid accessing the object under construction in code running before the constructor call.

## 1. Canonical Constructor and Secondary Constructors

A record describes data through components in the record header:

```java
public record UserProfile(String username, int age) {}
```

With this declaration, the canonical constructor has a signature matching `UserProfile(String username, int age)`. If no explicit constructor is declared, the compiler generates the canonical constructor to initialize all component fields.

You can declare the canonical constructor explicitly in full form:

```java
public record UserProfile(String username, int age) {
    public UserProfile(String username, int age) {
        this.username = username;
        this.age = age;
    }
}
```

Or in compact form:

```java
public record UserProfile(String username, int age) {
    public UserProfile {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("username is required");
        }
        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }
    }
}
```

Beyond the canonical constructor, a record can declare constructors with different parameter lists. Those constructors are called **non-canonical constructors** or secondary constructors.

Example:

```java
public record UserProfile(String username, int age) {
    public UserProfile(String username) {
        this(username, 0);
    }
}
```

The constructor `UserProfile(String username)` is a secondary constructor because it does not have a parameter list matching all components in the header. It provides a convenient way to construct a record when the caller only has a username.

## 2. Mandatory Requirement: Secondary Constructors Must Delegate via `this(...)`

Every non-canonical constructor in a record must contain an **alternate constructor invocation** using `this(...)`. That call transfers initialization to another constructor of the same record.

Each constructor body can contain at most one constructor invocation. Therefore, you cannot place multiple `this(...)` calls inside `if` branches to choose an initialization path; compute the arguments in the prologue first and then perform a single delegating call.

Valid example:

```java
public record UserProfile(String username, int age) {

    public UserProfile(String username) {
        this(username, 0);
    }
}
```

`this(username, 0)` invokes the canonical constructor `UserProfile(String username, int age)`. The canonical constructor is responsible for initializing component fields and enforcing data validation rules.

A secondary constructor cannot manually assign component fields instead of delegating:

```java
// WRONG: a secondary constructor cannot initialize component fields directly.
public record UserProfile(String username, int age) {
    public UserProfile(String username) {
        this.username = username;
        this.age = 0;
    }
}
```

This snippet is invalid because the secondary constructor does not call another constructor via `this(...)`. A record's component fields are `private final` and are initialized through the canonical constructor.

This rule ensures every object creation path goes through the same standard initialization mechanism. As a result, invariants placed in the canonical constructor are applied consistently.

## 3. The Delegation Chain Must End at the Canonical Constructor

A record can have multiple overloads. A secondary constructor can call the canonical constructor directly or call another secondary constructor. Regardless of how it is organized, the call chain must end at the canonical constructor.

Example:

```java
public record ConnectionConfig(
        String host,
        int port,
        boolean secure
) {
    public ConnectionConfig {
        if (host == null || host.isBlank()) {
            throw new IllegalArgumentException("host is required");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("invalid port");
        }
        host = host.strip();
    }

    public ConnectionConfig(String host, int port) {
        this(host, port, true);
    }

    public ConnectionConfig(String host) {
        this(host, 443);
    }

    public ConnectionConfig() {
        this("localhost");
    }
}
```

Delegation chain:

```text
new ConnectionConfig()
        |
        v
ConnectionConfig(String host)
        |
        v
ConnectionConfig(String host, int port)
        |
        v
ConnectionConfig(String host, int port, boolean secure)
        |
        v
canonical constructor
```

When calling `new ConnectionConfig()`:

1. The no-arg constructor calls `this("localhost")`.
2. The one-arg constructor calls `this(host, 443)`.
3. The two-arg constructor calls `this(host, port, true)`.
4. The canonical constructor validates the data and initializes the component fields.
5. After the delegated constructor completes, any remaining body in the calling constructor (if present) continues executing.

Secondary constructors should focus on supplying default values or converting inputs. General invariant rules belong in the canonical constructor.

## 4. Position of `this(...)`: Java 16 Rule and Java 25 Change

This is an important detail when learning records from Java 16 while writing code for modern Java.

**Prior to Java 25**, if a constructor had a `this(...)` call, that call had to be the first statement in the constructor body. Thus, the code below is invalid under Java 16 through Java 24 language rules in standard release mode:

```java
// Invalid when compiling under Java 16 through Java 24 language rules.
public record UserId(String value) {
    public UserId(long id) {
        if (id < 0) {
            throw new IllegalArgumentException("id must be non-negative");
        }
        this(Long.toString(id));
    }
}
```

Starting in **Java 25**, *Flexible Constructor Bodies* was finalized via JEP 513. A constructor can contain certain valid statements before a `this(...)` or `super(...)` call. For records, a secondary constructor must still delegate via `this(...)`; the change is that preparatory code (a prologue) may appear before that call.

Valid example from Java 25 onward:

```java
public record UserId(String value) {

    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
        value = value.strip();
    }

    public UserId(long id) {
        if (id < 0) {
            throw new IllegalArgumentException("id must be non-negative");
        }

        this(Long.toString(id));
    }
}
```

In `UserId(long id)`:

- The `id` check runs first.
- If `id` is negative, the constructor throws an exception and does not proceed to delegation.
- If valid, `this(Long.toString(id))` invokes the canonical constructor.
- The canonical constructor further checks and normalizes the `String` value.

For projects needing Java 16 through Java 24 compatibility, place `this(...)` at the start of the constructor or use a static helper inside the argument list. If the project compiles with Java 25 or later, you can use preparatory code before the call subject to early construction context restrictions. This feature appeared in preview form in some releases before Java 25; this lesson uses the finalized syntax, requiring no preview flags.

## 5. Early Construction Context: What Is Allowed Before `this(...)`?

Statements before `this(...)` in Java 25+ are in an **early construction context**. They may process input data and prepare arguments, but must not access the instance under construction.

Allowed actions:

- Validating constructor parameters.
- Throwing exceptions if inputs are invalid.
- Declaring and assigning local variables.
- Computing values from parameters.
- Calling `static` methods or referencing static constants.
- Reading and processing another object passed in as a parameter.

Disallowed actions:

- Using `this` to refer to the instance being constructed.
- Reading or writing component fields of the record being constructed.
- Calling instance methods of the record being constructed.
- Using `super` to access instance state or behavior inside the prologue.

Valid example:

```java
public record Dimensions(double width, double height) {
    public Dimensions(Pair<Double> pair) {
        java.util.Objects.requireNonNull(pair, "pair");

        double w = java.util.Objects.requireNonNull(
                pair.first(), "pair.first"
        );
        double h = java.util.Objects.requireNonNull(
                pair.second(), "pair.second"
        );

        this(w, h);
    }

    public Dimensions {
        if (!Double.isFinite(width) || width <= 0) {
            throw new IllegalArgumentException("width must be positive and finite");
        }
        if (!Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException("height must be positive and finite");
        }
    }
}

record Pair<T>(T first, T second) {}
```

The code before `this(w, h)` works solely with parameter `pair` and local variables `w` and `h`. It does not access the `Dimensions` instance being created. After the call, the canonical constructor validates value ranges and initializes the fields.

Invalid example:

```java
// WRONG in an early construction context.
public record UserId(String value) {
    public UserId(long id) {
        System.out.println(this);
        this(Long.toString(id));
    }
}
```

`System.out.println(this)` accesses the instance under construction prior to delegation. Java forbids this operation in code before `this(...)`.

## 6. Local Variables Can Be Used to Prepare Arguments

Java 25+ allows declaring local variables before the constructor call. This is helpful when input requires multi-step conversion.

Example parsing a string into a monetary amount:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record Money(BigDecimal amount, String currency) {

    public Money {
        amount = Objects.requireNonNull(amount, "amount");

        currency = Objects.requireNonNull(currency, "currency")
                .strip()
                .toUpperCase(java.util.Locale.ROOT);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        if (currency.isEmpty()) {
            throw new IllegalArgumentException("currency is required");
        }
    }

    public Money(String amountText, String currency) {
        Objects.requireNonNull(amountText, "amountText");

        BigDecimal parsed;
        try {
            parsed = new BigDecimal(amountText.strip());
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("invalid amount", ex);
        }

        this(parsed, currency);
    }
}
```

`Money(String amountText, String currency)` performs these steps:

1. Check that `amountText` is not null.
2. Parse the string into a `BigDecimal` and handle format errors.
3. Store the result in local variable `parsed`.
4. Call `this(parsed, currency)` to delegate to the canonical constructor.
5. The canonical constructor validates and normalizes the components.

This example uses Java 25+ prologue syntax. If Java 16 through Java 24 compatibility is needed, move the parsing into a static helper called directly inside the `this(...)` argument.

## 7. Java 16-Compatible Approach: Using a Static Helper

Prior to Java 25, you can still validate or transform data before delegating by placing a static helper call inside the `this(...)` argument.

Example:

```java
public record UserId(String value) {

    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
        value = value.strip();
    }

    public UserId(long id) {
        this(toValue(id));
    }

    private static String toValue(long id) {
        if (id < 0) {
            throw new IllegalArgumentException("id must be non-negative");
        }
        return Long.toString(id);
    }
}
```

`this(toValue(id))` remains the first statement. The static method processes data before the canonical constructor is called.

This approach remains valid in modern Java and works well when code must run across multiple Java versions. On Java 25+, you gain the additional option of writing checks or conversions directly in the prologue.

## 8. Secondary Constructors Can Supply Default Values

A common purpose of overloads is letting callers omit components that have default values.

Example:

```java
public record PageRequest(int page, int size, String sort) {

    public PageRequest {
        if (page < 1) {
            throw new IllegalArgumentException("page must be >= 1");
        }
        if (size < 1 || size > 200) {
            throw new IllegalArgumentException("size must be between 1 and 200");
        }
        if (sort == null || sort.isBlank()) {
            throw new IllegalArgumentException("sort is required");
        }
        sort = sort.strip();
    }

    public PageRequest(int page, int size) {
        this(page, size, "createdAt");
    }

    public PageRequest(int page) {
        this(page, 20);
    }

    public PageRequest() {
        this(1);
    }
}
```

Usage:

```java
PageRequest firstPage = new PageRequest();
PageRequest customSize = new PageRequest(2, 50);
PageRequest customSort = new PageRequest(3, 25, "name");

System.out.println(firstPage);
// PageRequest[page=1, size=20, sort=createdAt]
```

The secondary constructors supply default values and then delegate to the canonical constructor. Thus, checks on `page`, `size`, and `sort` still apply to all creation paths.

A record with components still has a canonical constructor—it does not automatically get a no-arg constructor like an ordinary class. If you want `new PageRequest()`, you must declare a no-arg overload and delegate as shown above.

## 9. Secondary Constructors Can Convert Input Types

Overloads are also useful when an API wants to accept a different type than the component type and then convert it to the canonical record form.

Example:

```java
import java.util.Objects;

public record UserName(String value) {

    public UserName {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value is required");
        }
    }

    public UserName(CharSequence input) {
        this(input == null ? null : input.toString());
    }
}
```

`UserName(CharSequence input)` converts the input into a `String` and delegates to the canonical constructor. If input is null, the canonical constructor rejects it according to the record's data policy.

Another example accepting a number:

```java
public record UserId(String value) {
    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
        value = value.strip();
    }

    public UserId(long numericId) {
        this(Long.toString(numericId));
    }
}
```

Both constructors accept different input forms. The numeric constructor converts to a string and calls the canonical constructor, where data rules are enforced centrally.

## 10. Do Not Create Cyclic Delegation Chains

A secondary constructor can invoke another secondary constructor, but the chain must end at the canonical constructor. If constructors call one another in a cycle, the compiler reports an error.

Invalid example:

```java
// WRONG: two secondary constructors call each other recursively.
public record Token(String value, int version, boolean active) {

    public Token(String value) {
        this(value, 1);
    }

    public Token(String value, int version) {
        this(value);
    }
}
```

Here:

- `Token(String value)` calls `Token(String value, int version)`.
- `Token(String value, int version)` calls `Token(String value)` back.
- Neither constructor reaches the canonical constructor `Token(String value, int version, boolean active)`.

Fix:

```java
public record Token(String value, int version, boolean active) {

    public Token {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
        if (version < 1) {
            throw new IllegalArgumentException("version must be positive");
        }
    }

    public Token(String value) {
        this(value, 1, true);
    }

    public Token(String value, int version) {
        this(value, version, true);
    }
}
```

Both secondary constructors call the canonical constructor directly, so there is no cycle.

## 11. Record Constructors Cannot Call `super(...)`

A record's direct superclass is `java.lang.Record`. However, record constructors cannot declare a `super(...)` call. For secondary constructors, the rule requires using `this(...)` to transfer to another constructor of the same record.

Invalid example:

```java
// WRONG: a secondary record constructor cannot call super(...).
public record Tag(String value) {
    public Tag() {
        super();
    }
}
```

Right approach:

```java
public record Tag(String value) {
    public Tag() {
        this("default");
    }
}
```

`this("default")` routes initialization to the canonical constructor `Tag(String value)`. The relationship with the superclass `java.lang.Record` is handled by Java per record rules.

## 12. Do Not Duplicate Validation in Every Overload

A poor design is copying the same validation rules into each secondary constructor. When requirements change, the copies can drift out of sync.

Place common invariants in the canonical constructor:

```java
public record EmailAddress(String value) {

    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
        value = value.strip();
    }

    public EmailAddress(CharSequence input) {
        this(input == null ? null : input.toString());
    }

    public EmailAddress() {
        this("guest@example.com");
    }
}
```

Overloads only convert types or supply defaults. The canonical constructor is where components are validated and normalized, so all construction paths share the same policy.

You can use a Java 25+ prologue for conditions specific to one input form. Still, invariants applying to all ways of creating the record should be checked in the canonical constructor.

## 13. When to Use Overloads vs. Static Factories?

Do not create overloads just to multiply ways of instantiating a record. Each secondary constructor should address a concrete API need.

| Need | Design approach |
| --- | --- |
| Provide simple default values | Overload calling `this(...)` with defaults. |
| Accept another input type | Convert and delegate to the canonical constructor. |
| Shorten common call sites | Add an overload with a clear signature. |
| Choose a configuration with business meaning | Consider a descriptively named static factory. |
| Keep validation consistent | Centralize invariants in the canonical constructor. |

If multiple creation modes have distinct domain meanings, named factory methods like `of(...)`, `from(...)`, or `defaultConfig()` can be easier to read than overloads.

Example:

```java
public record ServerPort(int value) {

    public ServerPort {
        if (value < 1 || value > 65535) {
            throw new IllegalArgumentException("invalid port");
        }
    }

    public static ServerPort http() {
        return new ServerPort(80);
    }

    public static ServerPort https() {
        return new ServerPort(443);
    }
}
```

Factory methods do not replace the canonical constructor; they call a constructor to create a validated record. Their advantage is that the method name clearly describes the intended usage.

## 14. Testing Secondary Constructors

Test the values produced by each overload and confirm that canonical validation still applies.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PageRequestTest {

    @Test
    void noArgConstructorUsesDefaults() {
        PageRequest request = new PageRequest();

        assertEquals(1, request.page());
        assertEquals(20, request.size());
        assertEquals("createdAt", request.sort());
    }

    @Test
    void overloadStillUsesCanonicalValidation() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new PageRequest(0)
        );
    }
}
```

Cases to test:

- Each overload produces the expected component values.
- Default values are passed accurately.
- Inputs are converted properly.
- Invalid data is still rejected by the canonical constructor.
- Any prologue before `this(...)` uses only parameters, local variables, and static members.
- The delegation chain contains no cycles.
- No secondary constructor initializes component fields directly.

## 15. Common Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Secondary constructor without `this(...)` | Fails the record non-canonical constructor requirement. | Delegate to another constructor of the same record. |
| Calling `super(...)` in a record constructor | Record constructors cannot explicitly call superclass constructors. | Use `this(...)` in secondary constructors. |
| Directly assigning component fields in an overload | Secondary constructors must delegate; fields are initialized by the canonical constructor. | Pass values through `this(...)`. |
| Creating a cyclic `this(...)` chain | Compiler finds no terminating initialization path. | Design the chain to end at the canonical constructor. |
| Using `this` or instance fields before `this(...)` in Java 25+ | Violates early construction context restrictions. | Process only parameters and instance-independent data. |
| Assuming `this(...)` must always be the first statement | That rule changed in Java 25. | Follow the rules matching your project's source level. |
| Duplicating validation in every overload | Creation paths can enforce inconsistent policies. | Put shared invariants in the canonical constructor. |
| Using overloads for multiple domain-named choices | Constructor signatures can become confusing. | Consider clearly named static factories. |

## 16. Practice Exercises

### Exercise 1: Complete the default constructor

Given the record:

```java
public record RetryPolicy(int maxAttempts, long delayMillis) {}
```

Write a no-arg constructor using `maxAttempts = 3` and `delayMillis = 500`.

**Answer:**

```java
public record RetryPolicy(int maxAttempts, long delayMillis) {
    public RetryPolicy() {
        this(3, 500);
    }
}
```

`this(3, 500)` delegates to the canonical constructor.

### Exercise 2: Fix the secondary constructor

The following code is invalid under Java 16 through Java 24 rules:

```java
public record UserId(String value) {
    public UserId(long id) {
        if (id < 0) {
            throw new IllegalArgumentException("id must be non-negative");
        }
        this(Long.toString(id));
    }
}
```

**Answer for Java 16 through Java 24:**

```java
public record UserId(String value) {
    public UserId(long id) {
        this(toValue(id));
    }

    private static String toValue(long id) {
        if (id < 0) {
            throw new IllegalArgumentException("id must be non-negative");
        }
        return Long.toString(id);
    }
}
```

**Answer for Java 25 and later:** you can keep the parameter check before `this(...)`, as flexible constructor bodies have become a finalized feature.

### Exercise 3: Trace the delegation chain

For `record Config(String host, int port, boolean tls)`:

- `Config()` calls `this("localhost")`.
- `Config(String host)` calls `this(host, 443)`.
- `Config(String host, int port)` calls `this(host, port, true)`.

Which constructor does the delegation chain terminate at?

**Answer:** The canonical constructor `Config(String, int, boolean)`. Secondary constructors only pass values along and do not assign fields themselves.

### Exercise 4: Identify the valid prologue

Under Java 25 and later, which snippet is valid in a secondary constructor?

**A**

```java
public record Tag(String value) {
    public Tag(String value, boolean trim) {
        if (value == null) {
            throw new IllegalArgumentException("value is required");
        }
        this(trim ? value.strip() : value);
    }
}
```

**B**

```java
public record Tag(String value) {
    public Tag(String value, boolean trim) {
        System.out.println(this);
        this(trim ? value.strip() : value);
    }
}
```

**Answer:** A is valid because the prologue only reads parameters and checks data. B is invalid because it accesses `this` before the delegating call.

## Key Takeaways

Every secondary constructor of a record must delegate to another constructor of the same record via `this(...)`, and the call chain must terminate at the canonical constructor. You cannot use `super(...)` or directly initialize component fields in a secondary constructor. Starting in Java 25, thanks to Flexible Constructor Bodies, you can place validation and data preparation before `this(...)`, though that code must not access the instance under construction. When Java 16 through Java 24 compatibility is required, keep `this(...)` at the start of the constructor or use a static helper in the arguments.

## References

- [Java Language Specification — Java SE 26, `8.10.4` Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10.4).
- [Java Language Specification — Java SE 26, `8.8.7` Constructor Body](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.8.7).
- [Oracle Java 26 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html).
- [JEP 513 — Flexible Constructor Bodies (finalized in Java 25)](https://openjdk.org/jeps/513).
- [Java Language Specification — Java SE 16, `8.10.4` Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html#jls-8.10.4).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
