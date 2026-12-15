# Explicit type arguments in record patterns

A record pattern tests whether a value is of a record type while deconstructing the record's components into typed variables. When a record is declared as generic, a record pattern can specify type arguments explicitly or let the compiler infer them from context.

In Java 21, record patterns are a finalized language feature. Specifying explicit type arguments makes clear which type parameters the pattern uses and the static types of the extracted components. However, the pattern must still obey Java's type compatibility rules: converting from the type of the tested value to the record type in the pattern must not require an unchecked conversion.

## 1. Record patterns with generic records

Consider a generic record:

```java
record Box<T>(T value) {}
```

The record `Box` has one type parameter, `T`. When declaring a variable:

```java
Box<String> box = new Box<>("Java 21");
```

`T` is substituted with `String` in the reference type of `box`. Thus, the `value` component has static type `String` in this context.

A basic record pattern has the form:

```java
RecordType<TypeArguments>(componentPattern1, componentPattern2, ...)
```

With generic records, the `<TypeArguments>` part can be written explicitly. For example:

```java
record Box<T>(T value) {}

static void printBoxContents(Box<String> box) {
    if (box instanceof Box<String>(String text)) {
        System.out.println("Box contains: " + text);
    }
}
```

In the pattern `Box<String>(String text)`:

- `Box<String>` explicitly states that the record pattern uses the type argument `String` for `T`.
- `(String text)` is the component pattern applied to the `value` component.
- If the pattern matches, the variable `text` has static type `String` and `String` methods can be called directly on it.

A record pattern invokes the corresponding accessor to obtain the component value and applies the component pattern to that value. For `Box<T>`, the accessor for the `value` component is `value()`.

## 2. Purpose of explicit type arguments

Type arguments written in a record pattern determine how the record type is parameterized at compile time. They affect the static types of components and which type checks the component patterns can perform.

Example with a record that has two type parameters:

```java
record Pair<L, R>(L left, R right) {}

static void printPair(Pair<String, Integer> pair) {
    if (pair instanceof Pair<String, Integer>(
            String left, Integer right)) {
        System.out.println(left + " / " + right);
    }
}
```

In this example, the type arguments `String, Integer` correspond to `L` and `R` respectively. The component patterns `String left` and `Integer right` check each component value and declare variables with concrete types.

The order of type arguments must match the declaration order of the record's type parameters. If declared as `Pair<L, R>`, then `Pair<String, Integer>` means `L = String` and `R = Integer`.

Parameterized types can also be used with nested types:

```java
record Box<T>(T value) {}

static void printNestedBox(Box<Box<String>> nested) {
    if (nested instanceof Box<Box<String>>(
            Box<String>(String text))) {
        System.out.println(text.toUpperCase());
    }
}
```

The outer pattern specifies that its component is a `Box<String>`; the inner pattern further extracts the String value. Writing type arguments at each level makes the nested data structure explicit.

## 3. Explicit type arguments vs. inferred type arguments

Java can infer the type arguments of a record pattern from the type of the tested value. Therefore, it is not always necessary to write the full `<...>` section.

In this example:

```java
record Box<T>(T value) {}

static void printBoxContents(Box<String> box) {
    if (box instanceof Box(var text)) {
        System.out.println(text.toUpperCase());
    }
}
```

The compiler infers the pattern `Box(var text)` to be equivalent to:

```java
Box<String>(String text)
```

The declared type of `box` provides the information that the record is parameterized as `Box<String>`. From that, the compiler infers the component type and the type of the pattern variable `text`.

With a record that has multiple type parameters:

```java
record Pair<L, R>(L left, R right) {}

static void printPair(Pair<String, Integer> pair) {
    if (pair instanceof Pair(var left, var right)) {
        System.out.println(left + " / " + right);
    }
}
```

The compiler infers a pattern equivalent to `Pair<String, Integer>(String left, Integer right)`. Thus, `left` has type `String` and `right` has type `Integer`.

Type argument inference applies in contexts that accept patterns, including:

- `instanceof` expressions.
- `switch` statements.
- `switch` expressions.

Example in `switch`:

```java
record Pair<L, R>(L left, R right) {}

static void describe(Pair<String, Integer> pair) {
    switch (pair) {
        case Pair(var left, var right) ->
            System.out.println(left + ", #" + right);
    }
}
```

Here the compiler infers the type arguments from the selector's `Pair<String, Integer>` type. The `var` component patterns receive the types corresponding to the record components after inference.

### When should you write them explicitly?

Consider writing explicit type arguments when:

- You want readers to immediately see which parameterized type the record pattern uses.
- The record has multiple type parameters and reading the pattern could otherwise confuse their order.
- Nested patterns have multiple generic levels.
- You want to clearly show the relationship between the record type and the types of the component patterns.

You can let the compiler infer them when the expression's type already makes the parameterization clear and the pattern is short and readable. Both styles are valid Java syntax when type compatibility rules are satisfied.

## 4. Compatibility rules and unchecked conversions

Not every generic record type can be used arbitrarily in a record pattern. Java only allows testing a value against a parameterized record type when the value can be converted to the record type in the pattern without requiring an unchecked conversion.

The following example is invalid:

```java
record Box<T>(T value) {}

static void inspectRawBox(Box box) {
    // Compile-time error:
    // Box cannot be safely converted to Box<String>.
    if (box instanceof Box<String>(var value)) {
        System.out.println(value);
    }
}
```

The variable `box` uses the raw type `Box`, so the compiler has no parameterized type information to prove that the value conforms to `Box<String>`. This conversion requires an unchecked conversion and is rejected in a record pattern.

The proper solution is to preserve generic type information in declarations and APIs:

```java
record Box<T>(T value) {}

static void inspectBox(Box<String> box) {
    if (box instanceof Box<String>(var value)) {
        System.out.println(value.toUpperCase());
    }
}
```

If the program truly must accept a `Box` whose component type is unknown in advance, keep that type as a wildcard:

```java
record Box<T>(T value) {}

static void inspectUnknownBox(Box<?> box) {
    if (box instanceof Box<?>(var value)) {
        System.out.println(value);
    }
}
```

In this case, `?` denotes an unknown component type. The variable `value` is not treated as String or any other concrete type; it can be used via the general safe type inferred by the compiler.

If you need to process according to the component's actual type, check the component itself with an appropriate component pattern. For example, for a component value that might be a String:

```java
static void printStringFromUnknownBox(Box<?> box) {
    if (box instanceof Box<?>(String text)) {
        System.out.println(text.strip());
    }
}
```

The `Box<?>` pattern preserves the unknown nature of the type argument, while the component pattern `String text` checks whether the component value is a String. This differs from assuming the entire record has type `Box<String>`.

## 5. Type arguments and type erasure

Generics in Java are implemented with type erasure. Type argument information such as `String` or `Integer` does not create a separate runtime class for each parameterization.

For example, `Box<String>` and `Box<Integer>` share the exact same runtime class `Box`. You cannot use reflection or ordinary runtime class checks to accurately distinguish between these two parameterizations.

That does not mean type arguments in record patterns are useless. Type arguments still play an important role at compile time:

- Determining the static types of component patterns.
- Helping the compiler check operations on pattern variables.
- Enabling compatibility checks between the selector type and the record pattern type.
- Helping the compiler infer the types of variables declared in component patterns.

However, do not think of `Box<String>` in a pattern as a runtime requirement to locate generic metadata confirming the object was originally created with `new Box<String>(...)`. Java does not store type arguments that way. Runtime checks still rely on checkable record classes and concrete component patterns.

In particular, do not use raw types to bypass type-safety rules. When generic information is lost, the compiler may be unable to prove the required conversion and reject the pattern.

## 6. Type arguments with bounded generic records

A generic record can declare bounds on its type parameters. Type arguments in a record pattern must satisfy those bounds.

For example:

```java
record Measurement<T extends Number>(T value) {}

static double toDouble(Measurement<Integer> measurement) {
    if (measurement instanceof Measurement<Integer>(var value)) {
        return value.doubleValue();
    }
    return 0.0;
}
```

Because `T` is bounded by `Number`, valid parameterized types must satisfy this bound. In the pattern, `Measurement<Integer>` substitutes `Integer` for `T`, so `value` is inferred as `Integer` and can invoke `doubleValue()`.

A type argument that does not satisfy the bound is rejected by the compiler:

```java
// Invalid because String does not extend Number.
// Measurement<String>(var value)
```

Type bounds continue to be checked at compile time just as in ordinary generic declarations.

## 7. Common errors

| Syntax or scenario | Cause | Resolution |
|---|---|---|
| Using a raw type and matching with a concrete type argument | Requires an unchecked conversion from the raw type to the parameterized type | Preserve the generic type or use a wildcard if the component type is unknown |
| Writing type arguments in the wrong order | Does not match the order of type parameters in the record declaration | Check the record declaration before writing the pattern |
| Calling a method not available on the inferred component type | Pattern variable has its static type from the type argument, not from developer assumptions | Check the component type and choose the appropriate API |
| Writing a type argument that violates a bound | Violates the type parameter's bound | Use a type that satisfies the declared bound |
| Confusing type arguments with runtime generic checks | Generic type arguments are erased at runtime | Use component patterns to check component values when needed |
| Abusing raw types to make a pattern compile | Loses type safety and can cause unchecked errors | Keep parameterized types or use wildcards intentionally |

When the compiler reports an error on a generic record pattern, check in order: the record declaration, the static type of the selector value, the written type arguments, the type bounds, and the type of each component pattern.

## 8. Guidelines for choosing a style

You can follow these rules when designing record patterns:

1. If the selector type already provides clear generic information and the pattern is simple, letting the compiler infer it usually keeps code concise.
2. If the record has multiple type parameters or deeply nested patterns, writing explicit type arguments can clarify intent.
3. If the selector type has unknown parameterization, use wildcards like `Box<?>` and check components with component patterns.
4. Avoid raw types because they discard information needed for safety checks.
5. Use `var` for components when the inferred type is already clear; use a concrete type pattern when you need an additional type check on the component value.

## 9. Support scope in Java 21

Record patterns were finalized in Java 21 via JEP 440. Generic record patterns support both explicit type arguments and compiler-inferred type arguments from context. This feature can be used directly in Java 21 source code without enabling `--enable-preview`.

When applying it, remember:

- Explicit type arguments clarify the parameterized type of the record pattern and the static types of components.
- If type arguments are omitted, the compiler can infer them from the selector type and pattern context.
- A parameterized pattern is valid only when the required conversion does not demand an unchecked conversion.
- Type erasure means generic type arguments are not runtime tags to distinguish objects of the same generic class.

Understanding these rules correctly helps you leverage record patterns with generics while preserving Java 21's static type checking and safety.

## References

- [Oracle Java SE 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html)
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440)
