# Pattern dominance and unreachable branches

In Java 21 pattern matching for `switch`, the order of `case` labels directly affects which branch is selected. If an earlier label already covers every value that a later label can match, the later label is **dominated**. This is a compile-time error that helps catch branches that can never be selected under Java's type rules.

Understanding pattern dominance helps order branches from specific cases to general cases, combine `when` guards properly, and avoid common pitfalls when using type patterns, record patterns, or sealed hierarchies. The material below uses the pattern switch syntax finalized in Java 21.

## 1. What is pattern dominance?

A `case` label is dominated when every value that could match that label has already been handled by a preceding label. Because `switch` evaluates labels in order, the later label will never have a chance to be selected.

Example:

```java
static void describe(Object value) {
    switch (value) {
        case Object object -> System.out.println("An object");
        case String text -> System.out.println("A string"); // Compile error
    }
}
```

`String` is a subtype of `Object`. Every value matching `String text` also matches `Object object`, so the `String` branch is dominated by the first label. The compiler reports an error rather than allowing an unreachable branch to remain.

You can visualize this relationship as:

```text
Object
  └── String
```

When `Object` is checked first, the dedicated branch for `String` loses all classification value. To handle strings specifically, place the narrower type first:

```java
static void describe(Object value) {
    switch (value) {
        case String text -> System.out.println("A string: " + text);
        case Object object -> System.out.println("An object: " + object);
    }
}
```

`String` does not dominate `Object`, because many other objects are not strings. The two branches above can coexist.

## 2. Rules between type patterns

For type patterns, a more general type pattern can dominate a more specific type pattern. Example:

```java
static void inspect(CharSequence value) {
    switch (value) {
        case CharSequence sequence -> System.out.println(sequence.length());
        case String text -> System.out.println(text.toUpperCase()); // Dominated
    }
}
```

`String` implements `CharSequence`, so every string matches the `CharSequence` branch. The `String` branch must come first:

```java
static void inspect(CharSequence value) {
    switch (value) {
        case String text -> System.out.println(text.toUpperCase());
        case CharSequence sequence -> System.out.println(sequence.length());
    }
}
```

A useful rule of thumb is to place subtypes before supertypes when both require separate handling. The more general branch is placed afterward to catch the remaining values.

Not every pair of types with an inheritance relationship somewhere always causes dominance. What matters is whether the preceding pattern covers every value the subsequent pattern could match, based on the selector type and Java's type conversion rules.

## 3. Record patterns can also dominate each other

A record pattern checks not only the outer record type but also each component. Therefore, dominance can occur at the component level and applies recursively to nested records.

Example:

```java
record Box(Object value) {
}

static String describe(Box box) {
    return switch (box) {
        case Box(Object value) -> "Any payload";
        case Box(String text) -> "Text: " + text; // Dominated
    };
}
```

Both patterns describe the `Box` record. In the first pattern, the `Object value` component covers every value that could match the `String`-typed component in the second pattern. Consequently, the second pattern is dominated.

Reversing the order preserves both cases:

```java
static String describe(Box box) {
    return switch (box) {
        case Box(String text) -> "Text: " + text;
        case Box(Object value) -> "Any payload";
    };
}
```

This rule also applies to nested records. For example, if a `Response` record contains a `Box`, a broad pattern on the `Box` component can dominate a narrower pattern at the same nested position. When reading a long pattern, compare the record structure from outside in and check each pair of corresponding component patterns.

Note: a record pattern is not considered unconditional for the entire record type, because `null` does not match a record pattern. However, two record patterns of the same record class can still be compared for dominance based on their corresponding component patterns.

## 4. `when` guards change how dominance is determined

A `when` guard adds a condition after a value has matched the pattern. Because guards are evaluated at runtime, the compiler generally cannot prove whether that condition is true or false for all values.

The following example is valid:

```java
static String classify(String text) {
    return switch (text) {
        case String value when value.length() == 2 -> "Two characters";
        case String value -> "Other string";
    };
}
```

The first pattern handles only two-character strings. If the pattern matches but the guard returns `false`, the `switch` continues checking subsequent labels. Therefore, an ordinary guarded pattern does not dominate an identical unguarded pattern.

The reverse order causes an error:

```java
static String classify(String text) {
    return switch (text) {
        case String value -> "Any string";
        case String value when value.length() == 2 -> "Two characters"; // Dominated
    };
}
```

The unguarded `String value` pattern already accepts every string beforehand. The guarded branch after it can never be selected.

There is one important exception: a guard that is a constant expression with value `true` is treated like an unguarded pattern when checking dominance:

```java
static String classify(String text) {
    return switch (text) {
        case String value when true -> "Any string";
        case String value -> "Other string"; // Dominated
    };
}
```

The first branch is equivalent to an unguarded pattern in terms of coverage, so the following branch is dominated. In Java 21, a guard that is a constant expression with value `false` is also a compile error; do not use `when false` to create a disabled branch.

## 5. The compiler does not prove full guard logic

Dominance is a static check under language rules, not a prover for arbitrary conditional expressions in a program. For guards that are not the constant expression `true`, the compiler does not fully analyze the logical content to conclude whether a guard is always true or always false.

Example:

```java
static String classify(Integer number) {
    return switch (number) {
        case Integer value when value > 0 -> "Positive";
        case 1 -> "One";
        case Integer value -> "Other integer";
    };
}
```

This label order is accepted by Java under dominance rules: a guarded pattern does not dominate the constant label `1`. In practice, however, when `number` equals `1`, the guard `value > 0` is already true and the `case 1` branch will never be selected. The compiler does not infer that from the guard expression.

Therefore, to keep code readable and avoid logically shadowed branches, arrange labels in this order:

1. Specific constants.
2. Guarded patterns, from specific conditions to general ones.
3. Unguarded patterns, from specific types to general types.
4. `default` if truly needed.

This ordering is a readable code organization convention; the exact compilation rules remain defined by the JLS.

## 6. Patterns can dominate constant labels

Dominance does not apply only between two patterns. An unguarded pattern can dominate a `case` label containing a constant if that pattern is unconditional for the constant's type.

Example with `Integer`:

```java
static void inspect(Integer number) {
    switch (number) {
        case Integer value -> System.out.println("An integer");
        case 42 -> System.out.println("The answer"); // Dominated
    }
}
```

`Integer value` covers every non-null `Integer` value, including `42`. Hence, `case 42` is dominated.

Similarly with `String`:

```java
static void inspect(String text) {
    switch (text) {
        case String value -> System.out.println("A string");
        case "JAVA" -> System.out.println("Java"); // Dominated
    }
}
```

And with enums:

```java
enum Status { NEW, RUNNING, DONE }

static void inspect(Status status) {
    switch (status) {
        case Status value -> System.out.println(value);
        case NEW -> System.out.println("New status"); // Dominated
    }
}
```

If you need to handle a specific constant separately, place the constant label before the general pattern:

```java
static void inspect(Integer number) {
    switch (number) {
        case 42 -> System.out.println("The answer");
        case Integer value -> System.out.println("Other integer: " + value);
    }
}
```

A guarded pattern does not dominate a constant label under dominance rules. Even so, a guard can prevent the constant label from being selected in practice, as shown in the previous section.

## 7. Relationship between pattern dominance and `default`

`default` is the fallback branch for values that did not match preceding `case` labels. If a preceding unguarded pattern is unconditional for the selector type, it already covers every non-null value of that type and can dominate `default`.

Example:

```java
static void inspect(Object value) {
    switch (value) {
        case Object object -> System.out.println(object);
        default -> System.out.println("Other value"); // Dominated
    }
}
```

`Object object` covers every non-null object when the selector type is `Object`, leaving `default` with no remaining cases to handle. Note that this type pattern does not match `null`; if the selector is `null`, the `switch` still throws `NullPointerException` when there is no null-handling label.

Placing `default` before a pattern label or `case null` is also a compile error. Therefore, if you use `default`, place it at the end of the `switch`. Java allows certain forms of `default` before pure constant labels for compatibility reasons, but you should not rely on that ordering in new code.

If you want one label to handle both `null` and all other values, Java 21 supports `case null, default`:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "Text: " + text;
        case null, default -> "Not a string or null";
    };
}
```

The combined label `case null, default` must appear at the end of the `switch`. It is dominated if an earlier unguarded pattern is unconditional for the selector type.

## 8. Distinguishing dominance from exhaustiveness

These two concepts are related but answer different questions:

| Concept | Question | Consequence |
|---|---|---|
| Dominance | Is the current label completely covered by an earlier label? | If yes, compile error |
| Exhaustiveness | Does the set of labels cover every case required for the selector? | If not exhaustive in a switch expression or enhanced switch statement, compile error |

A `switch` can have all cases covered yet still fail because one branch is dominated. Conversely, branches may not dominate each other yet still fail to be exhaustive.

Example with a sealed hierarchy:

```java
sealed interface Shape permits Circle, Rectangle {
}

record Circle(double radius) implements Shape {
}

record Rectangle(double width, double height) implements Shape {
}

static double area(Shape shape) {
    return switch (shape) {
        case Circle circle -> Math.PI * circle.radius() * circle.radius();
        case Rectangle rectangle -> rectangle.width() * rectangle.height();
    };
}
```

The two patterns handle the two permitted subtypes, so the switch expression is exhaustive. No `default` is needed.

If you add `case Shape value` at the top, the `Circle` and `Rectangle` branches below it become dominated, even though the `switch` appears to cover every case. If you write only `case Circle circle` and omit `Rectangle`, the `switch` is not exhaustive. Thus, dominance checks ordering and overlap between labels; exhaustiveness checks coverage of the entire `switch`.

## 9. Related errors that are not dominance

Not every `case` label error is dominance:

- **Duplicate constants:** having the same constant value appear multiple times in a switch block is a compile error.
- **Multiple null labels:** a switch block cannot have more than one `null` label.
- **Multiple default labels:** a switch block cannot have more than one `default` label.
- **Invalid guard:** a guard must have type `boolean` or `Boolean`; external variables referenced in a guard must be `final` or effectively final.
- **Constant false guard:** Java 21 does not accept a guard that is a constant expression with value `false`.

When reading error messages, identify whether the error comes from coverage overlap between patterns, duplicate labels, or guard conditions. Fixing the true cause avoids arbitrarily shuffling `case` order.

## 10. Process for reviewing a pattern switch

When adding or modifying `case` branches, review in the following order:

1. Identify the selector type and the subtypes that can appear.
2. List constant branches that should take priority for separate handling.
3. Place specific type patterns before more general patterns.
4. For record patterns, compare both the record type and each corresponding component pattern, including nested components.
5. Place guarded patterns before unguarded patterns of the same structure; remember that a guard other than constant `true` is not used by the compiler to prove dominance.
6. Check `case null` if the input contract allows `null`.
7. Verify that the `switch` is exhaustive; add `default` only when a fallback policy is needed or when an open type set cannot be fully enumerated.
8. Recompile after modifying a sealed hierarchy or adding new variants to catch missing or dominated branches.

## 11. Summary

Pattern dominance is Java's static checking rule: if an earlier `case` label already covers every value a later label can match, the later label is dominated and the program does not compile. The rule applies to type patterns, record patterns, constant labels, and `default` under specific JLS conditions.

Ordinary `when` guards are not used to prove dominance because conditions are evaluated at runtime; a constant `true` guard is treated as unguarded. When writing a `switch`, place specific cases before general ones, inspect nested record pattern structures, and clearly distinguish dominance from exhaustiveness. These principles keep Java 21 switches clear, maintainable, and strictly checked by the compiler.

## References

- [Java Language Specification, Java SE 21 — Switch Blocks, §14.11.1](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.1) — dominance rules for `case` labels, guards, and `default`.
- [Java Language Specification, Java SE 21 — Properties of Patterns, §14.30.3](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30.3) — pattern applicability, unconditional patterns, and dominance relationships between patterns.
- [Oracle Java 21 — Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch-expressions-and-statements.html) — explanation of pattern label ordering and examples of pattern label dominance.
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441) — pattern matching for `switch` finalized in Java 21.
- [JEP 440: Record Patterns](https://openjdk.org/jeps/440) — Record Patterns finalized in Java 21.
