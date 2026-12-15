# Ignoring Unused Lambda Parameters While Keeping the Function Contract Clear

## Unnamed Variables and Patterns

In module `JAVA_VERSION_JAVA22` — learning features introduced in Java 22 that remain useful in modern Java — the underscore `_` can be used as an unnamed variable. This feature was finalized in Java 22 via JEP 456, so it can be used as standard Java syntax on JDK 22 and later without enabling preview mode.

A useful case is a lambda parameter required by the functional interface's contract, which the lambda body does not need to use. Instead of choosing a name such as `ignored` or `unused`, we can write `_` to directly express the intent to ignore that parameter.

For example, `Map.forEach` accepts a `BiConsumer`, so the lambda must take two parameters: key and value. If only the key is needed, you can write:

```java
Map<String, Integer> scores = Map.of(
    "Lan", 9,
    "Minh", 8
);

scores.forEach((student, _) ->
    System.out.println("Score recorded for " + student)
);
```

`student` is the key of type `String`; `_` is the value parameter of type `Integer` that is intentionally ignored. The lambda still accepts both parameters specified by `BiConsumer`.

## 1. Why Does a Lambda Still Need Unused Parameters?

The signature of the functional interface determines the number and types of parameters that the lambda must accept. The lambda body may only need a subset of them, yet cannot arbitrarily omit parameters from the list.

For example, `java.util.function.BiConsumer<T, U>` has the abstract method `accept(T, U)` taking two arguments. When passing a lambda to an API requiring a `BiConsumer`, the lambda must conform to both parameter positions, even if only one position is used.

Before unnamed variables existed, developers typically chose names such as `ignored`, `unusedValue`, or `notUsed`:

```java
scores.forEach((student, ignoredScore) ->
    System.out.println("Score recorded for " + student)
);
```

That name is still a variable that could be referenced in the body. With `_`, the source code clearly indicates that the parameter belongs to the function's contract, while the current logic does not need its value.

## 2. Syntax of `_` in Lambda Parameter Lists

In a lambda, `_` occupies exactly one parameter position. It can be used in the first, middle, or last position, depending on which parameter is unneeded:

```java
// Ignore the second parameter
scores.forEach((student, _) -> printStudent(student));

// Ignore the first parameter
Map<String, Integer> attempts = new HashMap<>();
attempts.put("login", 2);

attempts.computeIfPresent("login",
    (_, currentCount) -> currentCount + 1
);
```

`Map.computeIfPresent` takes a function with two parameters: the key and the current value. The example only needs the current value to compute the new attempt count, so the key is represented by `_`.

If none of the parameters are needed, `_` can be placed in all positions:

```java
BiFunction<Integer, Integer, Integer> alwaysZero = (_, _) -> 0;
```

The two `_` tokens represent two independent parameters. They do not cause a name conflict like two ordinary variables with the same name, because each is an unnamed variable and cannot be referenced in the lambda body.

For a functional interface with only one parameter, the syntax still keeps one parameter position:

```java
Function<String, String> fallbackLabel = _ -> "Uncategorized";
```

For a functional interface with no parameters, the lambda continues to use an empty list `() -> ...`; do not add `_` because the function contract has no parameter to ignore.

## 3. Parameter Types and the Functional Interface Contract Remain Intact

The type of the `_` parameter is still determined from the lambda's target type, just like other type-inferred lambda parameters. The `_` merely removes the variable name from the source code; it does not remove the parameter position and does not alter the abstract method's signature.

In the example:

```java
BiConsumer<String, Integer> report = (student, _) ->
    System.out.println("Recording " + student);
```

The compiler still verifies that the lambda is compatible with `BiConsumer<String, Integer>`:

- The first parameter has type `String` and is named `student`.
- The second parameter has type `Integer` but has no name for use inside the lambda body.
- The lambda body must still satisfy the `void` return type of `BiConsumer.accept`.

This preserves the contract of the API receiving the lambda. For instance, you cannot change `(student, _)` to `(student)` when passing it to `Map.forEach`, because that API expects a callback accepting both key and value.

Using `_` also does not eliminate the argument from the callback invocation. The caller still invokes the function per contract with all arguments; `_` only conveys that the lambda body does not read the parameter at that position. It is not a mechanism for deferring or skipping evaluation of the argument expression.

## 4. Combining Named and Unnamed Parameters

Within the same lambda, keep names for parameters that are meaningful to the logic and use `_` for unused parameters. This style lets readers immediately spot which data participates in the processing.

Example of updating an attempt count in a map:

```java
Map<String, Integer> attempts = new HashMap<>();
attempts.put("login", 2);

attempts.computeIfPresent("login", (_, currentCount) -> {
    int nextCount = currentCount + 1;
    System.out.println("New attempt count: " + nextCount);
    return nextCount;
});
```

The key does not affect the computation, so it is written as `_`. The current value is needed to produce the new value, so it retains the name `currentCount`.

If the logic later needs to use a previously ignored parameter, replace `_` with a meaningful name. The compiler will then check references to the variable according to standard rules.

## 5. Limitations to Remember

- `_` cannot be referenced in the lambda body. For example, `(value, _) -> use(_)` is invalid because there is no variable named `_` to pass to `use`.
- Each `_` occupies one position in the parameter list. The parameter count must still match the abstract method of the functional interface.
- Only use `_` when the parameter is truly unnecessary. If the value plays a role in business logic or might be needed in current logic, give it a descriptive name.
- `_` is no substitute for choosing the right functional interface. If the API requires a `BiFunction`, the lambda must still return the appropriate result type; ignoring a parameter does not change that requirement.
- Unnamed variable syntax is a language feature standardized since Java 22. The project must be compiled at the corresponding source level or newer to use this syntax.

## 6. When Should It Be Used?

Use unnamed lambda parameters when an API supplies more data than the current logic needs, and the ignored parameter position is still required to match the callback signature. Common cases include:

- Iterating over a map when only the key or only the value is needed.
- Updating a map when the computation function only needs the current value without the key.
- Implementing a callback with multiple parameters where the logic depends on only a subset of them.
- Writing constant lambdas whose result does not depend on any input parameter.

There is no need to use `_` just to shorten code. Its purpose is to clarify the intent to ignore data while preserving the exact function signature. If a parameter name helps explain business logic or helps readers understand the callback, keep using that name.

## Conclusion

The unnamed lambda parameter `_` helps make clear that a parameter is retained due to the functional interface's contract, even though the lambda body does not need to use its value. The parameter count, parameter types, and lambda return type are still checked as before. Name the data that actually participates in processing and use `_` for positions that are intentionally ignored.

## References

- [JEP 456: Unnamed Variables & Patterns](https://openjdk.org/jeps/456)
- [Java Language Specification, Java SE 22 — Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se22/html/jls-15.html#jls-15.27)
