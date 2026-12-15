# Reference-Type Selectors and Type Constraints in Java 21

Java 21 allows `switch` to accept a selector of any reference type, such as `Object`, an interface, class, record, enum, array, or generic type. As a result, a `switch` can branch on an object's runtime type using patterns like `case String s` or `case int[] values`.

This capability does not mean every pattern is valid for every selector. The compiler inspects the **static type of the selector expression** to determine whether a pattern can match. Incompatible patterns, branches covered by earlier branches, or non-exhaustive switches can all cause errors at compile time.

The examples in this lesson use Pattern Matching for `switch` syntax that became an official feature in Java 21, requiring no preview features.

## 1. Which types can serve as selectors?

According to the Java Language Specification 21, the type of a selector expression in `switch` can be `char`, `byte`, `short`, `int`, or a reference type. This lesson focuses on reference types.

Common reference types include:

| Selector type | Example patterns that can be checked |
|---|---|
| `Object` | `String`, `Integer`, `Point`, `int[]` |
| Interface such as `CharSequence` | `String`, `StringBuilder` |
| Class such as `Number` | `Integer`, `Double` |
| Record | The record itself or a record deconstruction pattern |
| Enum | Enum type patterns or appropriate enum constants |
| Array | `String[]`, `int[]`, `Object[]` if compatible |
| Generic type such as `List<String>` | Compatible subtypes such as `ArrayList<String>` |

For example, a selector with static type `Object` can branch by class, record, enum, or array:

```java
record Point(int x, int y) {}

enum Color {
    RED, GREEN, BLUE
}

static String describe(Object value) {
    return switch (value) {
        case null -> "Null value";
        case String text -> "String: " + text;
        case Color color -> "Color: " + color;
        case Point point -> "Point: " + point.x() + ", " + point.y();
        case int[] numbers -> "int array with " + numbers.length + " elements";
        default -> "Other type";
    };
}
```

`Object` is a broad reference type, so all of the patterns above can be checked. At runtime, only the branch matching the actual value is selected.

Java 21 does not yet support `long`, `float`, `double`, or `boolean` as primitive `switch` selector types, nor top-level primitive type patterns such as `case int n`. If data carries those values stored in wrappers like `Long`, `Float`, `Double`, or `Boolean`, wrappers are reference types so corresponding type patterns can be used. Primitive patterns in a record's component list are a different context; they do not turn primitives into new selector types.

## 2. The selector's static type determines whether a pattern is valid

The compiler does not wait until runtime to test every imaginable type. It uses the selector's static type to check whether the pattern type can intersect with the selector type.

For example, `CharSequence` can refer to a `String` or a `StringBuilder`, because both implement this interface:

```java
static String describeText(CharSequence value) {
    return switch (value) {
        case String text -> "String: " + text;
        case StringBuilder builder -> "StringBuilder: " + builder;
        default -> "Another CharSequence";
    };
}
```

However, `Integer` is a `final` class and does not implement `CharSequence`. No object can be both an `Integer` and a `CharSequence`, so the following pattern is incompatible with the selector:

```java
static String invalid(CharSequence value) {
    return switch (value) {
        case Integer number -> "Number: " + number; // Compile error
        default -> "Other";
    };
}
```

A type pattern declaring a variable of reference type `U` is considered applicable at selector type `T` when `T` is *checked cast convertible* to `U` according to the JLS. This relation allows both the case where `T` is already a subtype of `U` and the case where the type can be narrowed via a safe runtime check. It excludes type pairs that definitely cannot intersect as well as conversions requiring an unchecked cast, so incompatible patterns are rejected at compile time.

Constant labels have their own compatibility rules. Constant expressions like `case "ready"` can only be used with selectors belonging to the group of types for which switch supports constant expressions, which includes `String` and the supported integral types. Therefore, if the selector has static type `Object`, use a type pattern combined with a guard instead of writing `case "ready"`:

```java
static String state(Object value) {
    return switch (value) {
        case String text when text.equals("ready") -> "Ready";
        case String text -> "Other string";
        default -> "Other type";
    };
}
```

This also explains why an interface selector can be checked against many different classes: a non-`final` class might have a subclass implementing that interface. Conversely, a `final` class that does not implement the interface can never unexpectedly be an instance of that interface.

### Using a broad type when branching across unrelated kinds

If a method genuinely accepts many unrelated kinds of objects, declaring the parameter as `Object` may be appropriate:

```java
static String category(Object value) {
    return switch (value) {
        case String text -> "text";
        case Integer number -> "integer";
        case Point point -> "point";
        default -> "other";
    };
}
```

If the parameter already has a narrow type such as `CharSequence`, list only types that can be a `CharSequence`. Do not add an impossible pattern merely because the runtime type of some other variable in the program happens to be that type.

## 3. Limitations of generic type patterns

Type patterns with generic types must also satisfy the checked-cast rule. Because Java uses type erasure, the runtime does not retain full information for all type arguments. Consequently, the compiler disallows a pattern that requires an unchecked conversion that the JVM cannot safely verify.

With a selector of static type `Object`, you can check for a `List` using a wildcard:

```java
import java.util.List;

static String inspectList(Object value) {
    return switch (value) {
        case List<?> items -> "List with " + items.size() + " elements";
        default -> "Not a List";
    };
}
```

`List<?>` accepts any element type. By contrast, the pattern `List<String>` is invalid when the selector is `Object`, because the compiler cannot verify that an arbitrary object is a `List<String>` without relying on an unchecked conversion:

```java
static String invalidListPattern(Object value) {
    return switch (value) {
        case List<String> items -> "List<String>"; // Compile error
        default -> "Other";
    };
}
```

Do not memorize an overly broad rule that all parameterized types are forbidden. A generic pattern can still be valid if the selector type permits a checked cast. For instance, when the selector already has type `List<String>`, checking whether the object is an `ArrayList<String>` is valid:

```java
import java.util.ArrayList;
import java.util.List;

static String inspectStrings(List<String> values) {
    return switch (values) {
        case ArrayList<String> arrayList -> "ArrayList, size=" + arrayList.size();
        default -> "Another kind of List<String>";
    };
}
```

In this case, the compiler knows the selector's type argument is `String` and can safely check the narrowing conversion to `ArrayList<String>`. If you replace the pattern with `ArrayList<Integer>`, the compiler reports an error because `List<String>` and `ArrayList<Integer>` have incompatible type arguments.

| Selector | Pattern | Result |
|---|---|---|
| `Object` | `List<?>` | Valid; wildcard allows a safe check. |
| `Object` | `List<String>` | Invalid; requires an unchecked conversion. |
| `List<String>` | `ArrayList<String>` | Valid; checked-cast convertible. |
| `List<String>` | `ArrayList<Integer>` | Invalid; incompatible type arguments. |

When the selector is a generic type, keep type arguments consistent with known data and use wildcards when you only need to check the container type without asserting the element type.

## 4. Top-level patterns must declare a reference type

In Java 21, a top-level pattern in a `case` must declare a variable with an explicit reference type. Thus, writing `case String text` is valid, whereas `case var value` is not valid syntax for a top-level type pattern.

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> text;
        case Object object -> object.toString();
    };
}
```

Here `case Object object` is a broad pattern for the `Object` selector: it matches every non-null value of the selector type. If you want to handle null, you still need to add `case null`; a top-level type pattern does not catch null automatically.

`var` remains useful in the component list of a record pattern, where the component's type is inferred from the record declaration:

```java
record Person(String name, int age) {}

static String describePerson(Object value) {
    return switch (value) {
        case Person(var name, var age) -> name + ", " + age;
        default -> "Not a Person";
    };
}
```

Here `var` is inside a record pattern, not a top-level pattern. The top-level record pattern still has the explicit record type `Person`.

## 5. Null is a special case for reference selectors

A reference-type selector can receive `null`. However, `case null` is a dedicated label; `case String s`, `case Object o`, and `default` do not replace this label.

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "No value";
        case String text -> "String: " + text;
        default -> "Other value";
    };
}
```

If the selector is `null` and the switch lacks a `case null` label, Java throws `NullPointerException` before selecting a branch, even if the switch has `default` or a broad pattern like `case Object o`. You can combine null and remaining values using `case null, default -> ...`; this combined label must appear at the end of the switch block.

`case null` can only be used when the selector has a reference type. It is not a pattern to place inside a record's component list. For a nullable component, capture the component with `var` or an appropriate unconditional type pattern and then check the value in a guard or body.

## 6. Pattern ordering and dominance errors

A value may match multiple patterns. Java evaluates labels in top-to-bottom order, but the compiler reports an error if a label can never be selected because an earlier unguarded label already covers every value it could match. This rule is called *pattern label dominance*.

With an `Object` selector, you can place narrow patterns first and broad patterns later:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "null";
        case String text -> "String";
        case CharSequence chars -> "CharSequence other than String";
        case Object object -> "Another object";
    };
}
```

If you swap the `CharSequence` and `String` labels, the compiler reports an error because every `String` is a `CharSequence`; the preceding `CharSequence` branch already covers every value of the `String` branch:

```java
static String invalidOrder(Object value) {
    return switch (value) {
        case CharSequence chars -> "Character sequence";
        case String text -> "String"; // Error: dominated by the pattern above
        default -> "Other";
    };
}
```

The `Object object` pattern on an `Object` selector is an unguarded broad pattern and acts like a default branch for non-null values. Do not place additional patterns or `default` after it. If null needs separate handling, place `case null` before the broad pattern.

The `when` guard allows splitting one type into multiple cases. A non-constant-true guard is not considered to cover the entire type, so a guarded branch can be placed before an unguarded branch of the same pattern:

```java
static String describeText(Object value) {
    return switch (value) {
        case String text when text.isBlank() -> "Empty or whitespace-only string";
        case String text -> "String: " + text;
        default -> "Not a string";
    };
}
```

Conversely, an unguarded pattern placed earlier dominates a guarded pattern of the same type. Therefore, always place specific branches before general branches. If a guard is a constant expression evaluating to `true`, the compiler treats that label as unguarded when checking dominance.

## 7. Switch must cover valid values

A `switch` expression must always be exhaustive. A `switch` statement must also be exhaustive if it is an enhanced switch: for instance, a switch with a pattern label, `case null`, or a selector whose type falls outside the traditional switch group (`char`, `byte`, `short`, `int`, their wrappers, `String`, and enums). For an `Object` selector, listing only a few types cannot cover every object:

```java
static int length(Object value) {
    return switch (value) { // Error: not exhaustive
        case String text -> text.length();
        case Integer number -> number;
    };
}
```

Add `default` to handle remaining types:

```java
static int length(Object value) {
    return switch (value) {
        case null -> 0;
        case String text -> text.length();
        case Integer number -> number;
        default -> -1;
    };
}
```

With a sealed class or sealed interface, the compiler can determine the permitted subtypes and accept a switch without `default` when all branches are covered:

```java
sealed interface Command permits Start, Stop {}

record Start(String id) implements Command {}
record Stop(String id) implements Command {}

static String handle(Command command) {
    return switch (command) {
        case null -> "No command";
        case Start start -> "Start " + start.id();
        case Stop stop -> "Stop " + stop.id();
    };
}
```

The compiler determines that `Start` and `Stop` are all the permitted subtypes of `Command`, so the two patterns cover the type domain. The `case null` label additionally handles a null selector. Without that label, the switch may still be exhaustive over the type domain, but will throw `NullPointerException` when the selector is null.

Note that compile-time exhaustiveness does not guarantee that a binary-changed hierarchy still matches compiled branches. If a sealed hierarchy changes and a runtime value no longer has a matching branch, a switch considered exhaustive at compile time can throw `MatchException`; recompile dependent modules when updating the hierarchy.

## 8. Checklist for checking selectors and patterns

- [ ] Identified the static type of the selector expression, rather than looking only at expected runtime types.
- [ ] Selector has a type permitted in Java 21: `char`, `byte`, `short`, `int`, or a reference type.
- [ ] Each type pattern has a reference type and is checked-cast convertible from the selector type.
- [ ] Record patterns are compatible with the selector, and each component pattern is compatible with the corresponding component type.
- [ ] For generic types, the pattern does not require an unchecked conversion; use wildcards when only checking the container type.
- [ ] `var` is not used as a top-level type pattern in Java 21.
- [ ] `null` is handled with `case null` if the selector can be null and business logic requires a separate branch.
- [ ] Narrow patterns appear before broad patterns; no branch is dominated.
- [ ] Switch expressions and enhanced switch statements are exhaustive.
- [ ] If the switch relies on a sealed hierarchy, recompilation when the hierarchy changes has been accounted for.

## References

- [Pattern Matching for switch Expressions and Statements — Java SE 21](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): selector types, type patterns, `when` guards, dominance, type coverage, and `case null`.
- [Java Language Specification, Java SE 21 — §14.11 Switch Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11): valid selector types, compatibility of switch blocks, dominance, and exhaustive switches.
- [Java Language Specification, Java SE 21 — §14.30.1–§14.30.3 Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30): pattern kinds, applicability at a selector type, and dominance rules.
- [Java Language Specification, Java SE 21 — §5.5 Casting Contexts](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.5): checked and unchecked narrowing reference conversions used to determine type compatibility.
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441): goals and design rules of the feature finalized in Java 21.
