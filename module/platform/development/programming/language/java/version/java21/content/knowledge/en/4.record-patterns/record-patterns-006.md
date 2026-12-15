# Declaring Component Patterns with Explicit Types or `var`

## 1. Record Patterns and Component Patterns

In Java 21, a **record pattern** lets you test whether a value belongs to a record class while extracting the record's components into pattern variables for direct use. This feature became a standard feature in Java 21 under JEP 440; when compiling Java 21 code, preview features do not need to be enabled.

For example, declare a record representing coordinates:

```java
record Point(double x, double y) {}
```

You can test and extract both components using a record pattern:

```java
static void printPoint(Object value) {
    if (value instanceof Point(double x, double y)) {
        System.out.println("x = " + x + ", y = " + y);
    }
}
```

`Point(double x, double y)` is a record pattern. The two patterns inside the parentheses are **component patterns**. Java checks whether the outer value is a `Point`, then retrieves each component via its corresponding accessor and tests it against the declared pattern.

A component pattern can be:

- **A type pattern with an explicit type**: specifies a data type and a variable name, such as `String name` or `double x`.
- **A type pattern using `var`**: specifies only `var` and a variable name, such as `var name`, letting the compiler infer the type from the corresponding component.
- **A nested record pattern**: uses another record pattern as a component pattern to further deconstruct a child record.

The component pattern list must have the exact same count and order as the record components in the record declaration. Each component is processed by its corresponding position.

## 2. Declaring Component Patterns with Explicit Types

With explicit types, you write the variable's type directly inside the component pattern. This type can be a primitive type or a reference type, provided the pattern matches the corresponding component type.

```java
record Point(double x, double y) {}
record Person(String name, int age) {}

static void printDetails(Object value) {
    if (value instanceof Point(double x, double y)) {
        // x and y have type double
        System.out.println(Math.hypot(x, y));
    }

    if (value instanceof Person(String name, int age)) {
        // name has type String, age has type int
        System.out.println(name + " - " + age);
    }
}
```

Here, `double x`, `double y`, `String name`, and `int age` are all pattern variable declarations in component positions. Java 21 allows primitive type patterns in component positions when the type matches the component type, such as `double` for a `double` component. This rule applies in the context of record patterns; do not infer that `value instanceof int number` can be used as a standalone type pattern.

Explicit types are especially useful when a component is declared with a more general type, but the program only wants to handle a specific subtype:

```java
record Message(Object payload, String source) {}

static void handle(Object value) {
    if (value instanceof Message(String text, String source)) {
        // Enters this branch only when payload is a String.
        System.out.println(source + ": " + text.toUpperCase());
    }
}
```

The `payload` component is declared as `Object`, but the `String text` pattern requires the runtime value to be castable to `String`. If `payload` is an `Integer` or an incompatible type, the entire record pattern does not match and the `if` body does not run.

Explicit types make intent clear and narrow the variable's type right at the point of use. When checking a subtype is needed, this is usually more readable than receiving an `Object` variable and casting manually.

## 3. Declaring Component Patterns with `var`

If a component's type is already clear from the record declaration or from the parameterized type of the record pattern, `var` can be used so the compiler infers the pattern variable's type.

```java
record Point(double x, double y) {}

static void printPoint(Object value) {
    if (value instanceof Point(var x, var y)) {
        // The compiler infers both x and y to have type double.
        System.out.println(Math.hypot(x, y));
    }
}
```

`Point(var x, var y)` serves the same deconstruction purpose as `Point(double x, double y)`. The difference is that the variable types are inferred from the component types instead of being repeated in the source code.

For records with reference-type components, `var` also takes the declared component type:

```java
record Person(String name, int age) {}

static void printPerson(Object value) {
    if (value instanceof Person(var name, var age)) {
        // name has type String; age has type int.
        System.out.println(name + " - " + age);
    }
}
```

The type is inferred from the component type after applying the type of the record pattern. `var` does not wait until runtime to deduce the concrete type of the contained object. For example, if a component is declared as `Object`, a variable declared with `var` still has static type `Object`, even when the actual runtime object is a `String`.

In Java 21, `var` here is used directly inside the component list of a record pattern. It is not a standalone type pattern syntax like `value instanceof var result`.

## 4. Comparing Explicit Types and `var`

| Criterion | Explicit Type | `var` |
|---|---|---|
| Syntax | `String text`, `double x` | `var text`, `var x` |
| Type source | Type written directly in the pattern | Corresponding component type after record pattern type inference |
| Narrowing a general component type | Possible, e.g., `String` from an `Object` component | No; keeps the type inferred from the component |
| Type visibility in source code | Explicit right at the declaration site | More concise when the type is already obvious from the record |
| Suitable situations | Need to check a subtype or want to emphasize the target type | Component type is already clear, especially for records with many components |

Choose `var` to reduce repetition when the component type is clear enough. Choose an explicit type when you need to check a subtype, when you want readers to see the target type immediately in place, or when the component type is `Object`/an interface while the logic accepts only a specific type.

Do not use `var` assuming it automatically converts an `Object` component to its actual runtime type. If you need a `String` from an `Object` component, use `String text` so the pattern performs the type check.

## 5. Differences When a Component Can Be `null`

This is an important rule when choosing a component pattern type. Distinguish between the outer record value and each individual component value:

- **Outer record is `null`**: does not match any record pattern.
- **Reference-type component**: a direct type pattern in the component list can match `null` if that pattern is *unconditional* for the component's declared type.
- **Subtype pattern**: if the pattern type is narrower than the component type and is not unconditional, `null` does not match that pattern.

Example:

```java
record Person(String name, Object note) {}

static void inspect(Object value) {
    if (value instanceof Person(String name, var note)) {
        // String name is an unconditional pattern for the String component.
        // var note has type Object.
        System.out.println(name);
        System.out.println(note);
    }

    if (value instanceof Person(String name, String note)) {
        // The note component has type Object.
        // Pattern String note matches only when note is a non-null String.
        System.out.println(name + ": " + note);
    }
}
```

In the first pattern, `String name` is unconditional for the component declared as `String`, so the pattern variable `name` can be initialized with `null`. `var note` is inferred as `Object`, which can also receive `null`.

In the second pattern, the `note` component is declared as `Object`, while the pattern requires `String`. This is a conditional type check: `null` does not match `String note`, and a non-`String` value does not match either. Consequently, the entire record pattern fails if `note` is `null` or not a `String`.

This rule is specified in JLS 21, sections 14.30.1 through 14.30.3. When designing data structures, clearly determine which components allow `null` and choose appropriate patterns; do not assume every type pattern in a component list handles `null` the same way.

## 6. Type Inference with Generic Records

With a generic record, component types can depend on the record's type arguments. Java 21 can infer the type arguments of a record pattern and the types of variables declared with `var`.

```java
record Box<T>(T value) {}

static void printBox(Box<String> box) {
    if (box instanceof Box<String>(String text)) {
        System.out.println(text.toUpperCase());
    }

    if (box instanceof Box(var text)) {
        // The compiler infers the pattern as Box<String>(String text).
        System.out.println(text.toUpperCase());
    }
}
```

In the second example, the `Box<String>` type of the expression `box` provides the information for the compiler to infer the type argument `String`. Therefore, `text` has static type `String`, not `Object`.

Generic checks must still be safe. Java does not allow a parameterized record pattern if the check requires an unchecked conversion. For instance, from a raw `Box` variable, you cannot arbitrarily assert that the value is a `Box<String>` with the record pattern `Box<String>(var text)`. Keep accurate generic types in APIs and intermediate variables so the compiler has sufficient information to check.

## 7. Combining Nested Component Patterns

When one record contains another record, you can place a record pattern directly in the corresponding component position. This approach lets you access multi-level data without writing manual chains of accessor calls.

```java
record Point(double x, double y) {}
record Address(String city, String postalCode) {}
record Customer(String name, Address address, Point location) {}

static void printCustomerLocation(Object value) {
    if (value instanceof Customer(
            String name,
            Address(var city, String postalCode),
            Point(var x, var y))) {
        System.out.println(name + " lives in " + city);
        System.out.println("Postal code: " + postalCode);
        System.out.println("Location: " + x + ", " + y);
    }
}
```

The pattern above checks `Customer`, then sequentially checks the `name` component, the `Address` record, and the `Point` record. The variables `city`, `postalCode`, `x`, and `y` are initialized only when all component patterns match.

If `address` or `location` is `null`, the corresponding nested record pattern does not match and the entire outer pattern fails. If `city` is `null`, `var city` can receive `null`; and `String postalCode` is unconditional for the `String` component, so it can also receive `null`. If business logic requires these values to be strictly non-null, add validation where the record is constructed or add explicit check conditions.

## 8. Using Record Patterns in `instanceof` and `switch`

Record patterns can be used in `instanceof` expressions, `switch` statements, and `switch` expressions. Pattern variables can be used only within the scope where the compiler determines that the pattern has matched.

With `instanceof`, you can combine a pattern with conditions using `&&`:

```java
record Point(double x, double y) {}

static boolean isInFirstQuadrant(Object value) {
    return value instanceof Point(var x, var y)
            && x > 0
            && y > 0;
}
```

`x` and `y` are used on the right-hand side of `&&` only after the record pattern matches. If the pattern does not match, the subsequent conditions are not evaluated.

In `switch`, each branch can declare its own component patterns:

```java
record Point(double x, double y) {}

static String describe(Object value) {
    return switch (value) {
        case Point(double x, double y) ->
                "Point(" + x + ", " + y + ")";
        case null -> "No value";
        default -> "Not a point";
    };
}
```

A record pattern does not match a `null` selector. If a `switch` needs to handle `null`, declare a separate `case null`. `default` does not automatically replace a `case null` branch.

## 9. Pattern Matching Mechanism and Limitations to Remember

When checking a record pattern at runtime, Java performs the main steps:

1. The outer value must be non-null and safely castable to the record type in the pattern.
2. Java invokes each record component's corresponding accessor to obtain its value.
3. Each component value is tested against the component pattern at the same position.
4. Only when all component patterns match are the pattern variables in the list initialized and usable.

Component extraction relies on accessor methods. If an accessor completes abruptly by throwing an exception, pattern matching completes abruptly by throwing `MatchException`, with the original cause preserved as its cause. Therefore, record accessors should honor the component contract and avoid unpredictable side effects.

Some practical limitations:

- The number of component patterns must equal the number of record components; you cannot arbitrarily skip positions in the middle of the list.
- Duplicate pattern variable names cannot be declared within the same record pattern.
- `var` in patterns is used directly only at component positions of a record pattern.
- For generic records, type arguments must be inferred or checked without requiring an unchecked conversion.
- Both outer record patterns and nested record patterns do not match a `null` value for their respective record.

## 10. Choosing the Appropriate Declaration Style

Prefer explicit types when you need to check whether a component with a general type, such as `Object`, actually holds a specific subtype. This both performs the type check and provides a variable of the target type for safe use.

Prefer `var` when component types are already clearly defined in the record or inferred from generic type arguments. This style reduces type repetition and keeps the pattern focused on data structure.

With nested records, you can combine both: use record patterns to traverse into the structure, use explicit types where type narrowing is needed, and use `var` where component types are already clear. Whichever style you choose, determine your `null` and generics policies before relying on pattern results.

## 11. Official References

- [Java SE 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html): syntax, `var`, generic records, and nested record patterns.
- [Java Language Specification, Java SE 21 — Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30): component pattern rules, type inference, null matching, and the pattern matching process.
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440): design and standard status of record patterns in Java 21.

When reading record pattern examples, always identify the declared type of each component, the inferred type of each pattern variable, and the matching conditions for each component. These three factors help you choose properly between explicit types and `var`, while avoiding bugs when data may contain `null` or generic types.
