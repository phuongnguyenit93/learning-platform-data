# Combining generic records with sealed hierarchies

When a data model has multiple variants that share a general payload type, you can combine **generic records** with a **sealed hierarchy** to describe that structure. Generics let the model be reused across multiple data types; a sealed interface restricts the set of variants; Record Patterns in Java 21 deconstruct each variant directly inside `switch`.

For example, an API operation can return either a success or a failure result. The success result carries data of type `T`, while the failure result carries an error code and a message. Both belong to the same `ApiResult<T>` type, so callers can work against a shared contract while preserving concrete data types.

The related features were finalized in the following versions:

- Generic types have been part of Java since Java 5.
- Records became a finalized feature in Java 16.
- Sealed classes and sealed interfaces became a finalized feature in Java 17.
- Record Patterns and pattern matching for `switch` became finalized features in Java 21.

## 1. Reviewing generic records

Records can declare type parameters just like classes and interfaces. The type parameter list is placed after the record name and before the record component list:

```java
public record Pair<K, V>(K key, V value) {
}
```

`Pair<K, V>` is a general-purpose record. `K` represents the type of `key`, and `V` represents the type of `value`. Instances can be created with different types:

```java
Pair<String, Integer> quantity = new Pair<>("books", 12);
Pair<Long, String> owner = new Pair<>(1001L, "An");

String key = quantity.key();
Integer value = quantity.value();
```

The compiler infers type parameters from context when using the diamond operator `<>`. Generated accessors preserve the corresponding component types, so `quantity.key()` has type `String` and `quantity.value()` has type `Integer`.

Generic records can also declare type bounds:

```java
public record Measurement<T extends Number>(T value, String unit) {
}
```

With `T extends Number`, the `value` component can only use `Number` or one of its subtypes. This lets code inside the record invoke behaviors guaranteed by `Number` while preserving the value's concrete type.

Records still follow standard record rules: components are stored in `private final` fields, the canonical constructor and accessors are generated automatically, and records are `final` classes. Adding type parameters does not make a record extensible.

## 2. Building a parameterized sealed hierarchy

You can declare a parameterized sealed interface to represent a group of results. Permitted subtypes also declare type parameters and forward them to the supertype:

```java
public sealed interface ApiResult<T>
        permits ApiResult.Success, ApiResult.Failure {

    record Success<T>(T data) implements ApiResult<T> {
    }

    record Failure<T>(String code, String message) implements ApiResult<T> {
    }
}
```

In this model:

- `ApiResult<T>` is the general contract for a result.
- `Success<T>` is the success variant, holding data of type `T`.
- `Failure<T>` is the failure variant, holding an error code and message while retaining `T` to represent the same expected result kind.
- The `permits` clause restricts which types may directly implement `ApiResult`.

Records nested inside an interface are implicitly `public static`. Each record declares its own type parameter `T` and implements `ApiResult<T>`. Repeating `T` in the record declaration is required because type parameters of a static member type are not inherited from an enclosing type's instance.

Results can be created with concrete data types:

```java
ApiResult<String> textResult =
        new ApiResult.Success<>("Completed");

ApiResult<Integer> countResult =
        new ApiResult.Success<>(42);

record User(String id, String name) {
}

ApiResult<User> userResult =
        new ApiResult.Failure<>("USER_NOT_FOUND", "User does not exist");
```

`Failure<User>` is still an `ApiResult<User>` even though it does not store a `User` object. That indicates this result belongs to an operation expected to return a `User`, but the operation failed. If the model needs to store extra failure data, appropriate record components can be added, such as a correlation ID or structured error details.

## 3. Preserving type relationships between variants and supertype

When a subtype implements a sealed generic interface, type parameters must be passed consistently:

```java
sealed interface BoxResult<T> permits BoxResult.Value {
    record Value<T>(T data) implements BoxResult<T> {
    }
}
```

This declaration ensures `BoxResult.Value<String>` is a `BoxResult<String>`, `BoxResult.Value<User>` is a `BoxResult<User>`, and the type of `data` is preserved at compile time. In the earlier model, `Success<T>` applies the same rule when implementing `ApiResult<T>`.

Avoid omitting the supertype's type arguments or using raw types:

```java
// Avoid: raw types discard type information and can produce warnings.
Pair rawPair = new Pair("books", 12);
```

In modern Java code, use fully parameterized types. If the concrete data type is not yet known, the wildcard `?` explicitly expresses that this is an undetermined type:

```java
ApiResult<?> result = new ApiResult.Success<>("Some value");
```

`ApiResult<?>` can reference `ApiResult<String>`, `ApiResult<User>`, or another valid parameterization. When reading through a wildcard type, callers must not assume a concrete data type for the value.

## 4. Deconstructing generic records with Record Patterns in Java 21

Java 21 allows using Record Patterns in `switch` `case` labels. When the supertype and variants share the parameter `T`, patterns can be written with that same type parameter:

```java
static <T> String describe(ApiResult<T> result) {
    return switch (result) {
        case ApiResult.Success<T>(var data) ->
                "Success: " + data;

        case ApiResult.Failure<T>(var code, var message) ->
                "Failure: " + code + " - " + message;
    };
}
```

The `describe` method is a generic method with type parameter `T`. The selector has type `ApiResult<T>`, so the patterns use `ApiResult.Success<T>` and `ApiResult.Failure<T>` to maintain the same type relationship.

In the success branch, `var data` is inferred as type `T`, not `Object`. In the failure branch, `code` and `message` are inferred as `String`. No manual casts are needed to extract the record components.

You can write explicit types in component patterns to emphasize data types:

```java
static void printTextResult(ApiResult<String> result) {
    switch (result) {
        case ApiResult.Success<String>(String data) -> System.out.println(data);
        case ApiResult.Failure<String>(String code, String message) ->
                System.out.println(code + ": " + message);
    }
}
```

`var` is useful when the type is already clear from the record declaration; explicit types are useful when readers need to see the data contract immediately at the handling site.

## 5. Why can switch be exhaustive?

`ApiResult<T>` is a sealed interface declaring two permitted variants: `Success<T>` and `Failure<T>`. In the `describe` method, the two Record Patterns cover both variants. Thus, the switch expression does not need a `default` branch and can still be verified as exhaustive by the compiler.

If a new variant is added, such as `Loading<T>`, that type must be added to `permits` and its corresponding record declared:

```java
public sealed interface ApiResult<T>
        permits ApiResult.Success, ApiResult.Failure, ApiResult.Loading {

    record Success<T>(T data) implements ApiResult<T> {
    }

    record Failure<T>(String code, String message) implements ApiResult<T> {
    }

    record Loading<T>(String operationId) implements ApiResult<T> {
    }
}
```

After this change, switches handling `ApiResult<T>` need to be reviewed to handle `Loading<T>`. When recompiling against the updated sealed hierarchy definition, the compiler can report that the switch is no longer exhaustive. This is a major benefit of restricting the variant set: model changes are surfaced wherever the model is analyzed.

Do not add `default` mechanically if your goal is to let the compiler help catch new variants. At open boundaries or when an explicit fallback policy is required, a catch-all branch may be appropriate; this choice should reflect application requirements.

## 6. Using wildcards when the concrete data type is unknown

A method can accept `ApiResult<?>` when it only needs to handle the shape of the result without knowing the exact payload type:

```java
static String describeUnknown(ApiResult<?> result) {
    return switch (result) {
        case ApiResult.Success(var data) ->
                "Success with value: " + data;

        case ApiResult.Failure(var code, var message) ->
                "Failure: " + code + " - " + message;
    };
}
```

The wildcard indicates that the type argument is some concrete type that is unnamed at this site. In record patterns, Java 21 infers type arguments from the selector type; here, the parameter of `Success` is the capture corresponding to the `?` wildcard. `var data` has that capture type; it can be passed to APIs expecting `Object`, or invoke behaviors guaranteed by type bounds if the wildcard has a bound.

If you only read data, `ApiResult<?>` is often a suitable choice. If you need to produce a result of the same type as the input or pass the payload to a similarly typed variable, a generic `<T>` method usually expresses that relationship more clearly:

```java
static <T> ApiResult<T> identity(ApiResult<T> result) {
    return result;
}
```

Do not replace wildcards with the raw type `ApiResult`. Raw types skip generic checks and can compromise compile-time type safety.

## 7. Understanding type erasure when using generic patterns

Java implements generics using type erasure. Type parameters such as `T` are primarily checked during compilation; at runtime, parameterized types of the same class share the erased class representation.

Java 21 allows writing explicit type arguments on a generic record pattern when the conversion from the selector type to the pattern type is safely checkable. If type arguments are omitted, the compiler can infer them from the selector type:

```java
record Box<T>(T value) {
}

static void printBox(Box<String> box) {
    if (box instanceof Box<String>(String value)) {
        System.out.println(value);
    }

    // Equivalent inferred result: Box<String>(String value).
    if (box instanceof Box(var value)) {
        System.out.println(value.toUpperCase());
    }
}
```

Conversely, if a variable has raw type `Box`, the compiler cannot safely verify the `String` argument:

```java
static void inspectRawBox(Box box) {
    // Compile-time error: requires unchecked conversion from Box to Box<String>.
    if (box instanceof Box<String>(var value)) {
        System.out.println(value);
    }
}
```

Therefore, keep fully parameterized types on selectors and use generic record patterns with type arguments that can be safely checked or inferred.

This has an important consequence: you cannot use Record Patterns to distinguish two instances of the same generic record simply because they were created with different type arguments.

For example, do not design logic expecting two separate runtime branches like this:

```java
// Do not use generic type arguments as runtime discriminator tags.
case ApiResult.Success<String>(var text) -> ...
case ApiResult.Success<Integer>(var number) -> ...
```

Both cases above point to the same runtime class `ApiResult.Success`; the type arguments `String` and `Integer` do not create two distinct classes. Moreover, patterns with non-reifiable parameterized types may be rejected if there is no safely checkable narrowing conversion from the selector type to the pattern type.

If the application needs to distinguish variants at runtime, represent the difference with separate subtypes in the sealed hierarchy, or use an explicit discriminator field when that is genuinely domain data. Use generics to maintain compile-time type relationships, not as a runtime branching mechanism.

## 8. Generic invariance and wildcards

Generic types in Java are invariant. Even though `String` is a subtype of `Object`, `ApiResult<String>` is not a subtype of `ApiResult<Object>`.

```java
ApiResult<String> strings = new ApiResult.Success<>("Hello");

// Invalid: generic types are invariant.
// ApiResult<Object> objects = strings;
```

When you need to accept a result whose payload is a subtype of a base type, you can use a bounded wildcard:

```java
static void printNumberResult(ApiResult<? extends Number> result) {
    switch (result) {
        case ApiResult.Success(var value) ->
                System.out.println(value.doubleValue());

        case ApiResult.Failure(var code, var message) ->
                System.out.println(code + ": " + message);
    }
}
```

`? extends Number` allows accepting success results carrying `Integer`, `Long`, `Double`, or other subtypes of `Number`. The value `value` can be used as a `Number`. Because the wildcard does not designate a single concrete subtype, you cannot arbitrarily insert a `Number` value into that payload position.

This rule also applies when combining generic records with collections, APIs, and nested data types. Choose wildcards according to whether data is read or written, and use generic methods when you need to preserve relationships between input and output types.

## 9. Nested generic records in data models

A variant of a sealed hierarchy can contain another generic record. For example, a success result can contain a page of data:

```java
import java.util.List;

record User(String id, String name) {
}

record Page<T>(List<T> items, int pageNumber, int pageSize) {
    public Page {
        items = List.copyOf(items);
        if (pageNumber < 0) {
            throw new IllegalArgumentException("pageNumber must not be negative");
        }
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
    }
}

public sealed interface ApiResult<T>
        permits ApiResult.Success, ApiResult.Failure {

    record Success<T>(T data) implements ApiResult<T> {
    }

    record Failure<T>(String code, String message) implements ApiResult<T> {
    }
}
```

You can represent a result containing a page of users as `ApiResult<Page<User>>`. The type indicates the payload is `Page<User>`, while `Page<T>` remains reusable for different element types.

If deep deconstruction across multiple record levels is needed, Record Patterns allow nesting patterns to match the component structure. However, avoid nesting too deeply if it makes `switch` branches hard to read. You can extract processing into small helper methods after matching the outer variant.

`List.copyOf` in the example protects the list structure from changes through the original reference. It does not perform a deep copy of each element; if `T` is a mutable type, the internal state of elements can still change.

## 10. Handling null and validity conditions

Generics and sealed hierarchies do not automatically eliminate `null`. If `ApiResult<T>` can be `null`, `switch` should express an explicit handling policy:

```java
static <T> String describeSafely(ApiResult<T> result) {
    return switch (result) {
        case null -> "No result";
        case ApiResult.Success<T>(var data) -> "Success: " + data;
        case ApiResult.Failure<T>(var code, var message) ->
                "Failure: " + code + " - " + message;
    };
}
```

Without `case null`, switching on a `null` selector throws a `NullPointerException`. On the data creation side, record constructors should validate required components with `Objects.requireNonNull` or appropriate validation rules. The sealed hierarchy controls variant types; constructors protect the validity invariants of data inside each variant.

## 11. When should you combine generic records and sealed hierarchies?

This design pattern fits when there is a shared contract with a finite set of variants, and at least one variant carries data whose type varies by context.

- **API results:** `Success<T>` carries a payload, `Failure<T>` carries error details.
- **Validation results:** `Valid<T>` holds normalized data, `Invalid<T>` holds a list of errors for the expected data type.
- **Query results:** `Found<T>` holds the record, `NotFound<T>` or `Failed<T>` describes remaining outcomes.
- **Processing messages:** a hierarchy can have variants carrying a generic payload, metadata, or structured errors.

There is no need for generics if variants do not share a general data type or if type parameters do not improve type safety. For a simple set of choices carrying no distinct data, an `enum` is usually easier to understand. For systems where external code needs to define additional variants, an open interface may be more suitable than a sealed hierarchy.

## 12. Design principles

1. **Place type parameters at the right level:** use `T` on the sealed interface when the entire result shares the same payload type; declare matching parameters on each record variant.
2. **Keep supertype and subtype types consistent:** implement `ApiResult<T>` with `Success<T>` or `Failure<T>`, avoiding raw types.
3. **Use appropriately typed Record Patterns:** preserve `T` in generic methods, or use wildcards when the payload type is unknown.
4. **Leverage exhaustive switch:** enumerate sealed variants so the compiler helps detect new cases.
5. **Understand type erasure:** do not treat `Success<String>` and `Success<Integer>` as two distinct runtime classes.
6. **Choose wildcards intentionally:** `? extends T` fits when reading values of a subtype; generic methods fit when maintaining type relationships across multiple positions.
7. **Protect data in constructors:** validate required parameters and copy collections when structural protection is needed.
8. **Define a null policy:** handle null in `switch` or ensure the API never returns null.

## 13. Summary

Generic records let you model structured data while preserving concrete component types. A sealed generic interface defines a shared contract and restricts permitted variants. When each record variant implements the sealed interface's type parameters properly, the system gains both model reusability and compile-time type safety.

Java 21 combines these types with Record Patterns and pattern matching for `switch` to analyze each variant, extract component data, and verify branch exhaustiveness. You also need to understand wildcards, generic invariance, and type erasure to avoid confusing compile-time type checks with runtime class identification.

## References

- [Oracle Java 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html) — generic record patterns, type inference, and unsafe conversion limits.
- [JEP 395: Records](https://openjdk.org/jeps/395) — record classes, finalized in Java 16.
- [JEP 409: Sealed Classes](https://openjdk.org/jeps/409) — sealed classes and sealed interfaces, finalized in Java 17.
- [JEP 440: Record Patterns](https://openjdk.org/jeps/440) — Record Patterns, finalized in Java 21.
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441) — pattern matching for switch, finalized in Java 21.
- [Java Language Specification, Java SE 21 — Type Parameters](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.4) — declaration and bounds of type parameters.
- [Java Language Specification, Java SE 21 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.6) — generic type erasure mechanism.
- [Java Language Specification, Java SE 21 — Record Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30) — syntax and semantics of Record Patterns.
- [Java Language Specification, Java SE 21 — Record Pattern Type Inference](https://docs.oracle.com/javase/specs/jls/se21/html/jls-18.html#jls-18.5.5) — type argument inference in generic record patterns.
- [Java Language Specification, Java SE 21 — Sealed Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.1.1.2) — permitted subtypes in a sealed hierarchy.
