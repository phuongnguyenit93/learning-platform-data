# Distinguishing default, unconditional patterns, and null handling

In Java 21, `switch` can inspect an object's runtime type using patterns. When writing a switch expression or an enhanced switch statement, you must ensure the `case` labels cover the value domain required by the compiler. Three concepts that are easy to confuse are `default`, a pattern that covers an entire type (*unconditional pattern*), and the `case null` label.

`default` is the fallback branch for values not handled by earlier labels. An unconditional pattern can cover every value belonging to the selector type and also lets you declare a pattern variable to use. Both can make a `switch` type-exhaustive, yet neither automatically handles a `null` selector.

## 1. When must a switch be exhaustive?

A `switch` is considered *exhaustive* when its labels cover every value the selector type can provide under Java's rules. This is a compile-time requirement that catches missing branches before the program runs.

In Java 21:

- A **switch expression** must always be exhaustive because it must produce a value or terminate with an exception along every execution path.
- An **enhanced switch statement** must be exhaustive. A switch statement belongs to this group if it uses a pattern label or a `null` label, or if its selector type is outside the traditional switch types: `char`, `byte`, `short`, `int`, `Character`, `Byte`, `Short`, `Integer`, `String`, and enums.
- A **traditional switch statement** using only constant labels on the traditional types may omit `default` and need not enumerate every value. This rule is preserved for compatibility with older Java code.

For example, a switch expression with selector `Object` lacks branches for many object types and is therefore not exhaustive:

```java
static int sizeOf(Object value) {
    return switch (value) { // Compile error: not exhaustive
        case String text -> text.length();
        case Integer number -> number;
    };
}
```

A switch statement with pattern labels must also be exhaustive, even though its body only performs actions and returns no value:

```java
static void printValue(Object value) {
    switch (value) { // Compile error: enhanced switch statement is not exhaustive
        case String text -> System.out.println(text);
        case Integer number -> System.out.println(number);
    }
}
```

Add a `default` branch to cover the remaining types:

```java
static void printValue(Object value) {
    switch (value) {
        case String text -> System.out.println(text);
        case Integer number -> System.out.println(number);
        default -> System.out.println("Other type");
    }
}
```

## 2. `default` and unconditional patterns

The compiler checks the *type coverage* of `case` labels. For a reference-typed selector, the following two forms are commonly used to cover every non-`null` value:

```java
static String withDefault(Object value) {
    return switch (value) {
        case String text -> "String: " + text;
        default -> "Value of another type";
    };
}

static String withTotalPattern(Object value) {
    return switch (value) {
        case Object object -> "Value: " + object;
    };
}
```

`default` has type coverage for all types. It catches values not handled by preceding labels and declares no pattern variable. The pattern `Object object` is *unconditional* for a selector whose static type is `Object`: every non-null value of that type matches the pattern, and the variable `object` is bound to the matched value.

The two forms differ in intent:

| Label | Meaning | Has pattern variable? | Handles null selector? |
|---|---|---|---|
| `default -> ...` | Fallback branch for any value not matched earlier | No | No |
| `case Object object -> ...` with selector `Object` | Unconditional pattern for type `Object` | Yes | No |
| `case String text -> ...` with selector `Object` | Matches only `String` values | Yes | No |
| `case null -> ...` | Matches `null` specifically | No | Yes |
| `case null, default -> ...` | Combines `null` and remaining values | No | Yes |

Whether a pattern is unconditional depends on the selector type. For instance, `case CharSequence chars` is unconditional when the selector has type `CharSequence`, but provides only partial coverage when the selector has type `Object`. Similarly, `case String text` does not cover all of `Object`.

A guarded pattern does not automatically cover an entire type. For example, `case String text when text.isBlank()` matches only strings satisfying the condition. When all strings must be handled, add an unguarded `case String text` pattern or an appropriate fallback branch.

## 3. Type coverage from enums and sealed hierarchies

Not every `switch` needs `default`. The compiler can prove exhaustiveness from the list of enum constants or the permitted subtypes of a sealed type.

### Enum: listing all constants

With a switch expression, `default` can be omitted if all enum constants are listed:

```java
enum OrderStatus {
    NEW, PROCESSING, COMPLETED
}

static String label(OrderStatus status) {
    return switch (status) {
        case NEW -> "Newly created";
        case PROCESSING -> "Processing";
        case COMPLETED -> "Completed";
    };
}
```

The compiler knows those three constants are all enum values declared at compile time, so the switch expression is exhaustive. If a new constant is added and this code is recompiled, the compiler will require handling the new constant or adding `default`.

Listing all enum constants does not handle a `null` selector value. If `status` can be `null`, `case null` must be added; otherwise the `switch` still throws `NullPointerException` when given `null`.

With an enum selector, a traditional switch statement using only constant labels may still omit constants and omit `default`. If the switch statement uses `case null` or pattern labels, it becomes an enhanced switch statement and must be exhaustive.

### Sealed type: covering permitted subtypes

With a sealed class or sealed interface, the compiler knows the set of permitted subtypes. If the branches cover that entire set, the switch expression does not need `default`:

```java
sealed interface PaymentResult permits Paid, Rejected {}

record Paid(String transactionId) implements PaymentResult {}
record Rejected(String reason) implements PaymentResult {}

static String describe(PaymentResult result) {
    return switch (result) {
        case Paid paid -> "Paid: " + paid.transactionId();
        case Rejected rejected -> "Rejected: " + rejected.reason();
    };
}
```

`Paid` and `Rejected` are all the subtypes declared in `permits`, so the two patterns cover the type domain `PaymentResult`. If another permitted subtype is itself sealed, the compiler can inspect its permitted subtypes as well. If a subtype is `non-sealed`, a pattern for that subtype can cover its future subclasses too.

The example above is exhaustive over the type domain `PaymentResult`; if `result` is `null`, the `switch` still throws `NullPointerException` because there is no `case null`.

The compiler also considers type arguments of generic sealed hierarchies. A permitted subtype may be incompatible with the specific parameterization of the selector, so a branch is not always needed for every subtype listed in `permits`.

## 4. `default` does not replace `case null`

For a reference-typed selector, `null` is handled separately. If the selector is `null` and the `switch` has no `case null` label, Java throws `NullPointerException`. This holds even when the `switch` has `default` or an unconditional pattern such as `case Object object`.

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "String: " + text;
        default -> "Other value";
    };
}
```

The code above is type-exhaustive because it has `default`, yet calling `describe(null)` still throws `NullPointerException`. To handle `null`, add a dedicated label:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "No value";
        case String text -> "String: " + text;
        default -> "Other value";
    };
}
```

If you want to combine `null` with all unmatched values, Java 21 allows `case null, default`:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "String: " + text;
        case null, default -> "Null or other type";
    };
}
```

In Java 21, the `null` label can be combined only with `default`, not directly with another pattern. The `case null, default` label is the final fallback branch. If `null` needs separate handling, place `case null` in its own branch and use `default` for the remaining values.

## 5. Record patterns and null in nested components

Type-level exhaustiveness does not mean every runtime data structure matches a nested record pattern. A record pattern may be considered unconditional for the outer record type even though an inner nested record pattern fails to match when the corresponding component is `null`.

```java
record Detail(String text) {}
record Envelope(Detail detail) {}

static String extract(Envelope envelope) {
    return switch (envelope) {
        case null -> "No Envelope";
        case Envelope(Detail(var text)) -> String.valueOf(text);
    };
}
```

The `switch` above is considered exhaustive for type `Envelope`. However:

- `extract(null)` matches `case null`.
- `extract(new Envelope(new Detail(null)))` matches the nested pattern; `var text` receives `null`.
- `extract(new Envelope(null))` does not match the nested `Detail(...)` pattern and can throw `MatchException` because the compiler already treated the `switch` as exhaustive.

If the `detail` component can be `null` by business rules, capture the component at the outer level and handle `null` explicitly before deconstructing further:

```java
static String extractSafely(Envelope envelope) {
    return switch (envelope) {
        case null -> "No Envelope";
        case Envelope(var detail) when detail == null -> "No Detail yet";
        case Envelope(Detail(var text)) ->
                String.valueOf(text);
    };
}
```

The `when detail == null` guard handles the null-component case. The remaining nested record pattern branch handles an existing `Detail`. This avoids assuming that a pattern covering the outer type implies all nested components are non-null.

## 6. When can MatchException occur?

`MatchException` is a runtime exception introduced in Java 21 to signal that pattern matching failed unexpectedly. Several important scenarios include:

1. **A sealed hierarchy changes after compilation:** a `switch` was compiled when the sealed type had only subtypes A and B; later the library is recompiled with subtype C while the class containing the `switch` is not recompiled. A value of C may match no branch and lead to `MatchException`.
2. **An enum changes after separate compilation:** the runtime enum has a new constant unknown to the compiled switch code. Without a suitable fallback branch, a compile-time exhaustive `switch` can throw `MatchException`.
3. **A nested pattern encounters a null component:** nested record patterns can be deemed to cover the outer type, yet fail to match if a record component to be deconstructed is `null`.
4. **A record accessor throws an exception:** a record pattern invokes an accessor to extract a component. If a custom accessor throws an exception, pattern matching ends abnormally and is wrapped in `MatchException`.

Distinguish the two null scenarios: an outer selector being `null` without `case null` throws `NullPointerException`; a nested component being `null` causing a nested record pattern not to match in a `switch` already deemed exhaustive can lead to `MatchException`.

When changing a sealed hierarchy or enum across separately compiled modules, recompile the modules containing switches that depend on that hierarchy.

## 7. Guards, dominance, and label ordering

`case` labels are checked in order. The compiler reports an error if a label cannot be selected because a preceding label already covers all of its values (*dominance*).

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "String";
        case CharSequence chars -> "CharSequence other than String";
        default -> "Other type";
    };
}
```

This order is valid because `String` is narrower than `CharSequence`. Placing `CharSequence` before `String` would dominate the `String` branch because every `String` is a `CharSequence`.

Guards split a type into smaller cases:

```java
static String classify(Object value) {
    return switch (value) {
        case String text when text.isBlank() -> "Empty string";
        case String text -> "Non-empty string";
        default -> "Not a string";
    };
}
```

A pattern with an arbitrary guard is not treated as covering an entire type during exhaustiveness checks. Therefore, a guarded branch typically precedes an unguarded branch of the same type; the unguarded branch takes the remaining values.

## 8. Checklist for choosing the right labels

- [ ] Switch expression is exhaustive.
- [ ] Enhanced switch statement (with pattern/null labels or non-legacy selector) is exhaustive.
- [ ] Confirmed whether `default` is appropriate or whether all enum constants / permitted subtypes can be listed.
- [ ] If using an unconditional pattern, the pattern genuinely covers the selector's static type.
- [ ] Do not confuse `case Object object` with `case null`; that pattern does not match `null`.
- [ ] Added `case null` if a reference selector can be `null` and explicit handling is needed.
- [ ] Checked nullable components before using nested record patterns.
- [ ] Do not use an arbitrary guard as proof of covering an entire type.
- [ ] Specific patterns precede general patterns to avoid dominance.
- [ ] Recompiled dependent modules when a sealed hierarchy or enum changed.

## References

- [Pattern Matching for switch Expressions and Statements — Java SE 21](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): type coverage, sealed hierarchies, guards, dominance, null labels, and `MatchException` when an exhaustive switch fails to match at runtime.
- [Switch Expressions and Statements — Java SE 21](https://docs.oracle.com/en/java/javase/21/language/switch-expressions-and-statements.html): exhaustiveness requirements for switch expressions and enhanced switch statements; exceptions for traditional switch statements.
- [Java Language Specification, Java SE 21 — §14.11 Switch Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11): exhaustive switch blocks, type coverage, and switch execution rules.
- [MatchException — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/MatchException.html): runtime scenarios that can produce `MatchException`, including changed hierarchies, nested patterns encountering null, and accessors throwing exceptions.
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441): design and scope of Pattern Matching for `switch` finalized in Java 21.
