# Inferring type arguments from the selector or instanceof expression type

Java 21 finalized Record Patterns through JEP 440. An important convenience is that the compiler can infer type arguments when you write a record pattern for a generic record while omitting the `<...>` part. The static type of the expression under test provides the information used to determine the component types inside the pattern.

This makes patterns more concise while retaining concrete data types when the compiler has enough information. Note that this is compile-time type inference; the JVM does not inspect an object's actual generic type arguments at runtime.

## 1. Generic records and record patterns

Suppose a generic record is declared:

```java
record Box<T>(T value) {}
```

`Box<T>` has one component `value` of type `T`. When writing a record pattern, you can explicitly specify the type argument:

```java
case Box<String>(var value) -> ...
```

Or omit the type argument so the compiler infers it:

```java
case Box(var value) -> ...
```

When the inferred type argument is `String`, the pattern variable `value` also has type `String`. You can invoke `String` methods directly without casting.

## 2. Inference from the switch selector type

For patterns in `switch`, the compiler uses the static type of the selector to infer type arguments for record patterns. For example:

```java
record Box<T>(T value) {}

static void printBox(Box<String> box) {
    switch (box) {
        case Box(var value) -> {
            // value has type String
            System.out.println(value.toUpperCase());
        }
    }
}
```

The selector `box` has static type `Box<String>`, so `Box(var value)` is interpreted with type argument `String`. The component pattern `var value` receives the component type after substituting `String` for `T`.

You can write the full `Box<String>(var value)` to be explicit, though it is usually unnecessary when the selector type already provides sufficient information.

## 3. Inference from an instanceof expression

Record patterns can also appear in `instanceof` expressions. When the type argument is omitted, the compiler infers it from the static type of the expression on the left-hand side of `instanceof`.

```java
record Box<T>(T value) {}

static void inspect(Object candidate) {
    if (candidate instanceof Box(var value)) {
        // candidate has static type Object, so value has type Object
        Object data = value;
        System.out.println(data);
    }
}
```

In this example, the variable `candidate` is only declared with type `Object`. The compiler does not know that the actual object may have been created from `new Box<String>(...)`, so the component pattern can only use the general type `Object`.

When the expression has a more specific generic type, that information is used during inference. The example below checks whether the component is an `Integer`:

```java
record Box<T>(T value) {}

static void inspectNumber(Box<Number> candidate) {
    if (candidate instanceof Box(Integer value)) {
        // The type argument of Box is inferred as Number.
        // The Integer component pattern matches only when value is an Integer.
        System.out.println(value.intValue());
    }
}
```

The static type of `candidate` is `Box<Number>`, so the type argument of the record pattern is inferred as `Number`. The component pattern `Integer value` is a narrower condition: it matches only if the actual component value is an `Integer`. If the component is another `Number` subtype, such as `Double`, the condition does not match.

## 4. Inference in nested record patterns

The compiler can propagate type information across multiple levels of record patterns. Once the type argument of the outer record is inferred, its component types are determined as well; the inner record pattern continues inferring from those component types.

```java
record Box<T>(T value) {}
record Envelope<T>(Box<T> payload) {}

static void inspect(Envelope<String> envelope) {
    switch (envelope) {
        case Envelope(Box(var text)) -> {
            // envelope is inferred as Envelope<String>
            // payload is inferred as Box<String>
            // text has type String
            System.out.println(text.toUpperCase());
        }
    }
}
```

There is no need to write `Envelope<String>(Box<String>(var text))`. The static type of the `Envelope<String>` selector supplies the information to infer both the outer pattern and the inner pattern in turn.

## 5. The static type determines the extent of inference

Inference is based on the type the compiler sees in the source code, not on the generic type the programmer knows the object was instantiated with at runtime.

| Static type of the expression | Inferable component type |
|---|---|
| `Box<String>` | `String` |
| `Box<Number>` | `Number` |
| `Box<?>` | Capture type of the wildcard; cannot be assumed to be `String` by default |
| `Box` raw type | Generic information is lost; component is typically treated as `Object` |
| `Object` | `Object` due to the information limit of the selector |

For example, if a `Box<String>` value is assigned to an `Object` variable, the `String` information is no longer present in the static type of that variable:

```java
Box<String> typed = new Box<>("Java");
Object unknown = typed;

if (unknown instanceof Box(var value)) {
    // value has type Object, not String
    System.out.println(value);
}
```

If the program needs to operate on a specific type, preserve the type information on variables or API inputs, or check the component's type using an appropriate component pattern. Do not assume the compiler can recover lost type arguments when an expression only has type `Object` or a raw type.

## 6. Type inference is not a runtime generic check

Java uses type erasure for generics. At runtime, `Box<String>` and `Box<Integer>` both have the runtime class `Box`; the JVM does not store the type arguments `String` or `Integer` for `instanceof` to inspect.

Record patterns with inferred type arguments still abide by that limitation:

- The compiler infers component types from static types and checks pattern compatibility at compile time.
- At runtime, the pattern identifies the record class and retrieves components through the generated record accessors.
- You cannot use a record pattern to verify that an object genuinely holds a `String` simply because `Box<String>` was written or inferred in source code.
- If data enters from raw types, reflection, serialization, or code with heap pollution, validate the component's actual type before treating it as trusted data.

For example, with a selector of type `Object`, you can check the component type directly:

```java
record Box<T>(T value) {}

static void printText(Object candidate) {
    if (candidate instanceof Box(String text)) {
        // Enters this branch only if the component is a String.
        System.out.println(text.toUpperCase());
    }
}
```

Here the component pattern `String text` performs the type check on the component value. That check is distinct from the JVM checking the generic type argument of `Box`.

## 7. Points to keep in mind

- **Use `var` when the component type is clear:** in `Box<String>` or `Envelope<String>`, `var` takes the inferred type and makes the pattern cleaner.
- **Use a concrete type pattern when filtering data:** `Box(Integer value)` verifies the component is an `Integer`, even when the inferred type argument of the record is `Number` or a compatible broader reference type.
- **Do not confuse static types with runtime object types:** a variable declared as `Object` does not carry `Box<String>` information just because the object was created with that type.
- **Be careful with wildcards and raw types:** wildcards can produce capture types; raw types discard generic information. Do not force these cases into a specific component type.
- **Handle `null` appropriately for the context:** `instanceof` returns `false` when the left-hand expression is `null`. In `switch`, a `null` selector does not match a record pattern and throws a `NullPointerException` unless a matching `case null` branch is provided.
- **Do not add `--enable-preview`:** Record Patterns are already a finalized feature in Java 21 via JEP 440.

## 8. When should you use it?

This kind of inference is especially useful when data models use generic records like `Box<T>`, `Result<T>`, `Page<T>`, `Envelope<T>`, or nested records. It reduces repetitive type arguments while preserving component types within the pattern scope.

| Scenario | Appropriate syntax |
|---|---|
| Selector has type `Box<String>` | `case Box(var value)` so `value` is `String` |
| Selector has type `Envelope<String>` and component is `Box<String>` | `case Envelope(Box(var value))` so `value` is `String` |
| `instanceof` expression has type `Object` | `instanceof Box(var value)`; handle `value` as `Object` |
| Component may be one of several subtypes | Use a component pattern such as `Box(Integer value)` to filter for a concrete type |

## 9. Compiling with Java 21

Record Patterns and type argument inference for record patterns were finalized in Java 21. You can compile source code targeting release 21 without enabling Preview:

```bash
javac --release 21 -d out src/GenericRecordPatternDemo.java
java -cp out GenericRecordPatternDemo
```

Do not use `--enable-preview` for the examples in this article. If a project uses Maven or Gradle, configure the compiler release/toolchain to 21 to ensure syntax and APIs are checked against the right version.

## 10. References

- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440)
- [Java Language Specification, Java SE 21 — Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30)
- [Java Language Specification, Java SE 21 — Type Inference](https://docs.oracle.com/javase/specs/jls/se21/html/jls-18.html)
- [Oracle — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html)
- [Java SE 21 API — java.lang.Record](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Record.html)
