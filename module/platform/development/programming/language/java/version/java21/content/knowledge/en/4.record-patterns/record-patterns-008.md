# Handling Null Records and Nullable Components

Record patterns in Java 21 let you check a record type and extract its components in a single expression. However, a record pattern does not automatically make data non-null. A record instance itself can be `null`, each reference-type component can also be `null`, and a component can hold another record whose components may in turn be `null`.

To use record patterns safely, you must distinguish a `null` record itself from `null` values inside the record. Java 21 standardized record patterns and pattern matching for `switch`, so the examples below use official syntax without enabling preview features.

## 1. Two Places Where `null` Can Appear

Consider two nested records:

```java
record Address(String city) {}

record Person(String name, Address address) {}
```

Java does not automatically enforce non-null constraints on reference-type components. If the constructor performs no checks, all three of the following cases are valid:

```java
Person missingPerson = null;
Person missingAddress = new Person("An", null);
Person missingCity = new Person("An", new Address(null));
```

| Data | Null Value | Meaning |
|---|---|---|
| `missingPerson` | The `Person` object itself | There is no record object to deconstruct. |
| `missingAddress` | The `address` component | There is a `Person`, but no `Address`. |
| `missingCity` | The `city` component of `Address` | Both `Person` and `Address` exist, but there is no city name. |

Record patterns handle each level according to specific rules. Do not assume that matching the outer record means all inner components are non-null.

## 2. Null Rules for Record Patterns in Java 21

The most important rule is: **a record pattern never matches a `null` value for the record being tested**. For example:

```java
Person person = null;

if (person instanceof Person(var name, var address)) {
    // Does not run: person is null.
}
```

The `instanceof` expression returns `false` when the operand is `null`; it does not throw `NullPointerException` solely because of this check.

For components, the rule is subtler. A type pattern directly in the component list matches `null` if that pattern is *unconditional* for the declared type of the component. For example, for a component declared as `String`, both `String name` and `var name` can receive `null`:

```java
Person person = new Person(null, null);

if (person instanceof Person(String name, var address)) {
    // Pattern matches.
    // name == null and address == null.
}
```

This does not mean every type pattern matches `null`. If a component is declared as `Object`, the pattern `String value` is narrower than the component type; it does not match when the component value is `null`.

```java
record Envelope(Object value) {}

Envelope envelope = new Envelope(null);

boolean broadPattern = envelope instanceof Envelope(Object value);
// true: Object is a broad type, unconditional for the Object component.

boolean narrowPattern = envelope instanceof Envelope(String value);
// false: String is not unconditional for the Object component.
```

Common cases can be summarized as follows:

| Pattern | When the Corresponding Value Is Null |
|---|---|
| Outer record pattern, e.g., `Person(...)` | Does not match. |
| Nested record pattern, e.g., `Address(...)` | Does not match if the `address` component is null. |
| `var value` placed directly in the component list | Matches, and variable `value` receives null. |
| Type pattern unconditional for the component type, e.g., `String s` for a component declared as `String` | Matches, and variable `s` receives null. |
| Type pattern narrower than the component type, e.g., `String s` for a component declared as `Object` | Does not match. |

Therefore, a matching record pattern does not guarantee that the extracted variables are all non-null. If code needs to call methods on a component, check for null separately or use a guard before using it.

During deconstruction, Java retrieves component values by calling the record's corresponding accessors. If a customized accessor throws an exception, pattern matching can complete abruptly with `MatchException` having the original exception as its cause. That is an error during component retrieval, distinct from a component normally returning `null`.

## 3. Checking Records with `instanceof`

When using `instanceof`, treat checking the outer record and checking the value of each component as two separate concerns.

### Extracting components without assuming non-null

`var` in the component list infers its type from the record declaration and can accept `null`:

```java
static String describe(Object value) {
    if (value instanceof Person(var name, var address)) {
        String safeName = java.util.Objects.toString(name, "(no name)");
        String addressState = address == null
                ? "no address yet"
                : "has address";

        return safeName + ": " + addressState;
    }

    return value == null
            ? "No Person"
            : "Value is not a Person";
}
```

If `value` is `null`, the record pattern does not match and the `if` branch is skipped. If `value` is a `Person`, the pattern matches even when `name` or `address` is `null`; therefore, the body still needs to handle nullable components.

### Deconstructing nested records

You can write a nested record pattern to proceed only when the inner nested component exists:

```java
static String cityOf(Object value) {
    if (value instanceof Person(var name, Address(var city))) {
        if (city == null) {
            return "No city yet";
        }

        return city;
    }

    return "No Person or Address";
}
```

In this example:

- `Person` must be non-null; otherwise the outer pattern does not match.
- `name` can be `null`, because `var name` is an unconditional component pattern.
- `address` must be non-null, because `Address(...)` is a nested record pattern and a record pattern does not match `null`.
- `city` can still be `null`; `var city` receives that value and must be checked before returning or calling methods on it.

If you need to require both `name` and `city` to have values, combine conditions with `&&`:

```java
if (value instanceof Person(var name, Address(var city))
        && name != null
        && city != null) {
    return name + " lives in " + city;
}
```

Pattern variables can only be used within the scope where the pattern has matched. In an `&&` expression, subsequent conditions can use `name` and `city`; they also perform null checks before the body is executed.

## 4. Handling Null with `switch` Pattern Matching

Java 21 allows `case null` in a `switch` whose selector has a reference type. This is a clear way to handle the case where the passed-in record itself is `null`.

```java
static String describe(Person person) {
    return switch (person) {
        case null -> "No Person";

        case Person(var name, var address) -> {
            String safeName = java.util.Objects.toString(name, "(no name)");

            String addressText = switch (address) {
                case null -> "no address yet";
                case Address(var city) ->
                        java.util.Objects.toString(city, "no city yet");
            };

            yield safeName + ": " + addressText;
        }
    };
}
```

The outer switch handles two cases: `person` is `null`, or it is a `Person`. In the record pattern branch, `var address` also receives a null value. The inner switch further distinguishes between `address == null` and an existing `Address`. When `Address` exists, `var city` can still receive `null`, so `Objects.toString` provides a safe fallback value.

For a reference-type selector, if the selector value is `null` and the switch has no `case null` label, Java throws `NullPointerException`. Having only `default` is not enough to handle a null selector; `default` handles the remaining non-null values. You can write `case null, default` when you want to combine both cases into a single branch.

### Using a guard to detect a null component

If you need to separate the case where a component is null directly inside a switch, you can use `when` with a general pattern:

```java
static String addressState(Person person) {
    return switch (person) {
        case null -> "No Person";

        case Person(var name, var address) when address == null ->
                java.util.Objects.toString(name, "(no name)")
                        + " has no address yet";

        case Person(var name, Address(var city)) ->
                java.util.Objects.toString(name, "(no name)")
                        + " in "
                        + java.util.Objects.toString(city, "unknown city");
    };
}
```

The pattern `Person(var name, var address)` matches every non-null `Person`, even when `address` is null. The `address == null` guard selects the branch to handle that case. If the guard is false, the switch proceeds to check the nested record pattern `Address(var city)`, which matches only when `address` holds a non-null `Address`.

Guards with the `when` keyword are the stable syntax of pattern matching for `switch` in Java 21. Do not use old preview guard syntax in new code.

## 5. Common Null Pitfalls

| Syntax or Situation | Result | How to Handle |
|---|---|---|
| `value instanceof Person(...)` when `value == null` | Returns `false`. | Handle the non-matching branch if you need to distinguish null from the wrong type. |
| `switch (person)` without `case null`, while `person == null` | Throws `NullPointerException`, even when `default` is present. | Add `case null` or `case null, default`. |
| `Person(..., Address(...))` when component `address == null` | Nested record pattern does not match. | Capture the component with `var` and check it, or use a guard. |
| Pattern `Person(String name, ...)` matches while `name == null` | Valid if the component is declared as `String`; `name` receives null. | Check for null before calling `name.length()`, `name.trim()`, or other methods. |
| `Envelope(String value)` when component `value` is declared as `Object` and is null | Pattern does not match because `String` is not unconditional for `Object`. | Use `var` or a sufficiently broad type pattern, then check the type/value separately. |
| A deeper nested component is null | The nested record pattern at that exact level does not match. | Check at each level or deconstruct step by step. |

Java 21 does not provide `null` as a component pattern inside a record pattern list. To distinguish a null component, use a component pattern that can accept null such as `var` and then check with a guard or conditional statement. `case null` is a label for the switch selector, not syntax to place directly into individual component positions.

## 6. Designing Records with Explicit Null Contracts

Record patterns help process existing data, but they do not replace defining a data contract. If a component is required to have a value, validate it right at the boundary where the record is created.

```java
import java.util.Objects;

record RequiredPerson(String name, Address address) {
    RequiredPerson {
        Objects.requireNonNull(name, "name must not be null");
        Objects.requireNonNull(address, "address must not be null");
    }
}
```

The compact canonical constructor validates the data when the record is created. If null is passed for `name` or `address`, the constructor throws `NullPointerException` right where the data enters the system. Downstream processing can rely on this contract, provided all object creation paths go through the constructor.

If null is a valid business state, make that clear in the component name, documentation, or API and handle it with patterns/guards as in the previous examples. For optional data, you can use `Optional<Address>` with the convention that the `Optional` component itself is non-null:

```java
import java.util.Objects;
import java.util.Optional;

record PersonWithOptionalAddress(String name, Optional<Address> address) {
    PersonWithOptionalAddress {
        Objects.requireNonNull(address, "address must not be null");
    }
}
```

Then, the absence of an address is represented by `Optional.empty()`, while an existing address is represented by `Optional.of(address)`. Checking null for the `Optional` component itself is still necessary to maintain a consistent contract. `Optional` fits when the business domain genuinely has an optional value; there is no need to wrap every component just to avoid writing null checks.

Annotations such as `@Nullable` or `@NonNull` can provide extra information for IDEs, static analysis, or frameworks, but Java 21 does not enforce null safety based solely on declared types or annotation names. Know which tools are reading and checking those annotations.

## 7. Checklist When Writing Record Patterns with Nullable Data

- [ ] Determined whether the selector of `instanceof` or `switch` can be null.
- [ ] For a switch on a reference type, added `case null` if a null selector needs to be handled.
- [ ] Distinguished outer record patterns from nested record patterns: neither matches when its corresponding record value is null.
- [ ] Checked the component's declared type before concluding whether a type pattern matches null.
- [ ] Avoided assuming a pattern match means every pattern variable is non-null.
- [ ] Used a guard or condition to check components before invoking methods on them.
- [ ] Validated required non-null components in the constructor.
- [ ] Documented which components are allowed to be null according to the data contract.

## References

- [Record Patterns — Java Language Updates, Java SE 21](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html): how to declare, nest, and infer types in record patterns; record patterns do not match null values.
- [Pattern Matching for switch Expressions and Statements — Java SE 21](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): `when` guards, pattern labels, and `case null` labels.
- [Java Language Specification, Java SE 21 — §14.30 Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30): null-matching rules for type patterns in component lists, record patterns, and the pattern matching process.
- [Java Language Specification, Java SE 21 — §14.11.1.2](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.1.2): how switch determines applicable labels at runtime.
- [MatchException — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/MatchException.html): exception that can occur during pattern matching, including when a record accessor completes abruptly.
