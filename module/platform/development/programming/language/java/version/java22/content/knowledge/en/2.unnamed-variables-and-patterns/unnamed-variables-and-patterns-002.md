# Distinguishing Unnamed Variables, Unnamed Patterns, and Named Pattern Variables

## 1. Why Is It Necessary to Distinguish Them?

Java uses the single underscore (`_`) for several constructs with different meanings. When reading source code, you need to look at the position of `_` and the syntax preceding it to determine whether the program is declaring a variable, ignoring a record component, or checking the type of a value.

The three main concepts in this article are:

- **Unnamed variable:** a variable declaration that has a type and may be initialized, but has no name to read its value.
- **Unnamed pattern:** a standalone `_` in the component list of a record pattern. It ignores the corresponding component without imposing a type condition or declaring a pattern variable.
- **Named pattern variable:** a type pattern such as `Color color`. It checks the value's type and binds the matched value to the variable `color` for use within the scope where the match is confirmed.

In addition to these three concepts, you must recognize the form `Color _`. This is a **type pattern with an unnamed pattern variable**: it still checks type `Color`, without creating a name for the program to reference. This form is often confused with the standalone unnamed pattern `_`.

## 2. Quick Comparison Table

| Syntax | Construct Kind | Performs Type Check? | Has Name to Read Value? | Typical Position |
|---|---|---|---|---|
| `Order _ = nextOrder();` | Unnamed variable | Not a type test; declared type is still `Order` | No | Local variable declaration |
| `TaggedPoint(Point p, _)` | Unnamed pattern | Adds no type condition for the ignored component | Declares no pattern variable | Record pattern component |
| `TaggedPoint(Point p, Color _)` | Type pattern with unnamed pattern variable | Yes, checks whether component matches `Color` | No | Record pattern component |
| `TaggedPoint(Point p, Color color)` | Type pattern with pattern variable named `color` | Yes, checks whether component matches `Color` | Yes, within valid pattern variable scope | Record pattern component |
| `value instanceof Color color` | Type pattern with pattern variable named `color` | Yes, checks `Color` | Yes, when match succeeds | `instanceof`, `switch` |
| `value instanceof Color _` | Type pattern with unnamed pattern variable | Yes, checks `Color` | No | `instanceof`, `switch` |

The most important takeaway: `Color _` is still a **type pattern**. Only the pattern variable name is omitted. Meanwhile, standalone `_` is an **unnamed pattern**, used only as a record pattern component and imposing no separate type condition.

## 3. Unnamed Variables: Declarations with a Value but No Usable Name

An unnamed variable is still a variable declaration. The declaration has an explicit or inferred type, and the initializer expression is still evaluated. The difference is that the program cannot reference the value via the name `_`.

For example, a loop only needs to count the number of orders without reading each order:

```java
record Order(String id) {}

static int countOrders(Iterable<Order> orders) {
    int count = 0;

    for (Order _ : orders) {
        count++;
    }

    return count;
}
```

`Order _` declares the variable receiving each element of the loop. Each iteration still retrieves the next element and executes the loop body; only the element value is not given a name to use.

Unnamed variables are also useful when a call has side effects or when a syntactic construct requires a declaration:

```java
static void processQueue(Queue<Order> queue) {
    Order _ = queue.remove(); // Remove and discard the first order.
    Order _ = queue.remove(); // Another unnamed variable can be declared.
    Order next = queue.remove();

    System.out.println("Processing: " + next.id());
}
```

Two `Order _` declarations in the same block do not cause a name conflict. However, if a method call can be written as a standalone statement and does not require a variable declaration, there is no need to create an unnamed variable solely to discard the result.

In Java 22, unnamed variables are supported in the following positions:

- Local variable declarations in a block, e.g. `var _ = iterator.next();`.
- Resource declarations in `try-with-resources`, e.g. `try (var _ = openResource()) { ... }`.
- The initialization section of a basic `for` loop.
- The iteration variable in a `for-each` loop.
- The exception parameter of `catch`.
- Formal parameters of a lambda.

For example, `catch (IOException _)` still catches `IOException`, and `try (var _ = openResource())` still closes the resource according to `try-with-resources` rules. Unnamed variables are not a substitute for fields or formal parameters of ordinary methods.

## 4. Unnamed Patterns: Ignoring a Record Pattern Component

An unnamed pattern is a standalone `_` in the component pattern list of a record pattern. It means the program does not need to check this component with a separate type pattern and does not need to hold the component in a pattern variable.

Consider the following data types:

```java
record Point(int x, int y) {}
record TaggedPoint(Point point, Object tag) {}
enum Color { RED, GREEN, BLUE }
```

If you only need to extract the point, the `tag` component can be ignored:

```java
static boolean hasPoint(Object value) {
    return value instanceof TaggedPoint(Point point, _);
}
```

The pattern `Point point` checks and binds the first component to the variable `point`. The `_` pattern in the second position matches the `tag` component without imposing additional type conditions. This pattern declares no pattern variable for `tag`.

An unnamed pattern always matches the corresponding component value, even when that value is `null`. Therefore, `TaggedPoint(Point point, _)` can still match when `tag` is `null`, as long as the outermost object is a `TaggedPoint` and the `Point point` pattern matches.

An unnamed pattern can only be used in the component list of a record pattern. It cannot be used as a top-level pattern like `value instanceof _`.

## 5. Type Patterns with an Unnamed Pattern Variable: `Type _`

When writing `Color _`, the `Color` part is still the type of the type pattern. Java still checks whether the value matches type `Color`; `_` simply indicates that the program does not need a name to reference the matched value.

With `TaggedPoint` above, you can require `tag` to be a `Color` without needing to read that color:

```java
static boolean hasColorTag(Object value) {
    return value instanceof TaggedPoint(Point point, Color _);
}
```

Compare the two patterns:

```java
// The tag component can be any value, including null.
value instanceof TaggedPoint(Point point, _)

// The tag component must match type Color.
value instanceof TaggedPoint(Point point, Color _)
```

Because the declared type of `tag` is `Object`, the pattern `Color _` only matches when the value is actually a `Color`; it does not match `null`. Even when the match succeeds, the program still cannot access the color via `_`.

The `Type _` form can also be used in a top-level type pattern position:

```java
if (value instanceof Color _) {
    System.out.println("Value is a color");
}
```

This is a type pattern with an unnamed pattern variable, distinct from the standalone unnamed pattern `_`. The syntax `value instanceof _` remains invalid because an unnamed pattern cannot be used as a top-level pattern.

## 6. Named Pattern Variables: Checking Type and Keeping the Value for Use

When subsequent code needs to read the matched value, use a named pattern variable:

```java
static String colorName(Object value) {
    if (value instanceof TaggedPoint(Point point, Color color)) {
        return color.name();
    }

    return "No matching color tag";
}
```

`Color color` both checks that the `tag` component is compatible with type `Color` and binds the value to the variable `color`. In the `if` branch where the condition has matched, the program can call `color.name()`.

Pattern variables can also appear at the top level:

```java
static String describe(Object value) {
    if (value instanceof Color color) {
        return "Color: " + color.name();
    }

    return "Not a color";
}
```

The scope of a pattern variable follows Java's flow scoping rules. For example, in the condition `value instanceof Color color && color != Color.RED`, the variable `color` is usable on the right-hand side because the right-hand side is only evaluated when the type test on the left-hand side succeeds. A named pattern variable cannot be used in a branch where Java has not confirmed the match.

## 7. Differences in Type Checking and `null` Values

Do not assume that every type pattern handles `null` identically. The rules depend on the pattern's position:

| Pattern | Position | Does `null` Match? | Reason |
|---|---|---|---|
| `_` | Record pattern component | Yes | An unnamed pattern is always null-matching. |
| `Color color` | Top-level type pattern, e.g. `value instanceof Color color` | No | A top-level type pattern does not match `null`. |
| `Color _` | Top-level type pattern, e.g. `value instanceof Color _` | No | This is still a type pattern; only the pattern variable name is omitted. |
| `Color color` | Record pattern component with declared type `Color` | Yes | A nested type pattern is null-matching if it is unconditional with respect to the component type. |
| `Color _` | Record pattern component with declared type `Object` | No | `Color` is not unconditional with respect to `Object`, so `null` does not match. |

For example, if the record declares the color component with type `Color`:

```java
record ColoredPoint(Point point, Color color) {}

static boolean acceptsNullColor(Object value) {
    return value instanceof ColoredPoint(Point point, Color _);
}
```

In this case, `Color _` is a nested type pattern and is unconditional with respect to the component's declared type `Color`. Under Java's pattern matching rules, it is null-matching. If the component's declared type is `Object`, the same `Color _` type pattern is not unconditional and does not match `null`.

Named pattern variables and unnamed pattern variables follow the same type-checking and null-matching rules when they form the same type pattern. Adding or removing the name only affects the ability to reference the value after matching.

## 8. Which Syntax to Choose in Real Code?

- Use an **unnamed variable** (`Order _`) when the declaration position requires a variable but the program does not need to read that value.
- Use an **unnamed pattern** (`TaggedPoint(Point point, _)`) when you want to ignore a record pattern component completely without adding a type condition.
- Use a **type pattern with an unnamed pattern variable** (`Color _`) when you still need a type check without keeping the value for use.
- Use a **named pattern variable** (`Color color`) when you need to read the matched value in a condition, `if` branch, or `switch` branch.

In `switch`, type patterns that do not declare named pattern variables can be combined in the same `case` label, e.g. `case Integer _, Long _ -> ...`. If you need to use the value of one of the patterns, name it and handle the branches according to Java's pattern-variable rules.

Common mistakes to avoid:

1. Using `value instanceof _` intending to check an arbitrary value. A standalone unnamed pattern is only valid in the component list of a record pattern.
2. Using `_` like a regular variable, such as `System.out.println(_)`. `_` is a reserved keyword, not a referenceable name.
3. Using `Color _` when you actually need to call a method on the color value. Change it to `Color color` and use `color`.
4. Thinking that `Color _` and standalone `_` have the same meaning. The first form still checks the type; the second adds no type condition for the ignored component.

## 9. Java Versions and References

Unnamed Variables and Patterns was introduced as a preview feature in Java 21 with JEP 443 and became an official feature in Java 22 with JEP 456. The examples in this article use the finalized syntax from Java 22; when compiling with JDK 22 or later, you do not need to enable `--enable-preview` for this feature.

- [JEP 456: Unnamed Variables & Patterns](https://openjdk.org/jeps/456) — goals and design of the feature.
- [Oracle Java SE 27: Unnamed Variables and Patterns](https://docs.oracle.com/en/java/javase/27/language/unnamed-variables-patterns.html) — current examples of unnamed variables, unnamed patterns, and unnamed pattern variables.
- [Java SE 22: Unnamed Variables and Patterns — JLS changes](https://docs.oracle.com/en/java/javase/22/docs/specs/unnamed-jls.html) — syntax, declaration, and pattern matching rules of Java 22.
- [Oracle Java SE 27: Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) — release history and permanent status since Java 22.
