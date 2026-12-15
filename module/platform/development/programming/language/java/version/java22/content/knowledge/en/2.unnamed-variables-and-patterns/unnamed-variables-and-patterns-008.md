# Using Unnamed Patterns to Ignore Components of Nested Record Patterns

Java 22 finalized Unnamed Variables & Patterns under JEP 456. With a record pattern, the `_` character can stand in for a component that the program does not need to check or use. When record patterns are nested multiple levels deep, we can extract only the needed data deep inside and ignore the remaining components right in place.

This technique makes patterns more concise, avoids creating variables only to leave them unused, and highlights the data that the handling branch actually needs. This is an official feature since Java 22; source code using it does not need to enable preview and continues to work in modern JDKs.

## 1. Reviewing Nested Record Patterns

A record pattern checks whether a value belongs to the specified record type, then proceeds to check the record's components in declaration order. If a component is also a record, we can place another record pattern at that position. This process is called recursive deconstruction.

For example, consider three records:

```java
record Point(int x, int y) {}
record ColoredPoint(Point point, String color) {}
record CanvasItem(ColoredPoint center, String id, String description) {}
```

`CanvasItem` contains a `ColoredPoint`; `ColoredPoint` in turn contains a `Point`. To extract the inner `x` coordinate, you could write the pattern:

```java
if (value instanceof CanvasItem(
        ColoredPoint(Point(int x, int y), String color),
        String id,
        String description
)) {
    System.out.println("x = " + x);
}
```

The pattern above checks the structure of all three records and creates variables for all components. Yet if the program only needs `x`, the variables `y`, `color`, `id`, and `description` are unnecessary. Unnamed patterns allow ignoring those positions directly.

## 2. Using `_` to Ignore Components at Each Level

Replace the unneeded patterns with `_`:

```java
if (value instanceof CanvasItem(
        ColoredPoint(Point(int x, _), _),
        _,
        _
)) {
    System.out.println("x = " + x);
}
```

Reading the pattern from outside in:

| Position | Pattern | Meaning |
| --- | --- | --- |
| `CanvasItem(...)` | Outermost record pattern | Value must be a non-null `CanvasItem`. |
| `ColoredPoint(...)` | First nested record pattern | The `center` component must be a non-null `ColoredPoint`. |
| `Point(int x, _)` | Second nested record pattern | The `point` component must be a non-null `Point`; extract `x` and ignore `y`. |
| `_` after `Point(...)` | Unnamed pattern | Ignores `color` of `ColoredPoint`. |
| Last two `_` | Unnamed patterns | Ignore `id` and `description` of `CanvasItem`. |

Each `_` occupies the exact position of a component in the record declaration. It creates no variable, needs no distinct name, and can be repeated multiple times in the same pattern. The number of components in the pattern must still equal the number of record components of the corresponding record.

An unnamed pattern also does not require the value to be non-null. Thus, the `color`, `id`, or `description` components in the example can be `null` and the pattern will still match. We are ignoring those values completely.

## 3. Complete Example with instanceof

Create the file `NestedRecordPatternDemo.java`:

```java
record Point(int x, int y) {}
record ColoredPoint(Point point, String color) {}
record CanvasItem(ColoredPoint center, String id, String description) {}

public class NestedRecordPatternDemo {
    static void printCenterX(Object value) {
        if (value instanceof CanvasItem(
                ColoredPoint(Point(int x, _), _),
                _,
                _
        )) {
            System.out.println("Center x coordinate: " + x);
        }
    }

    public static void main(String[] args) {
        CanvasItem item = new CanvasItem(
                new ColoredPoint(new Point(12, 8), null),
                null,
                "Marker point"
        );

        printCenterX(item);
    }
}
```

Output:

```text
Center x coordinate: 12
```

In this example, the program only needs the `x` coordinate. The `y` value, color, identifier, and description do not participate in processing. The ignored components are still read according to the record structure when the pattern matches, yet no variables are created to reference them.

## 4. Distinguishing Ignored Components from a Null Nested Record

There is an important detail when combining unnamed patterns and record patterns: `_` always matches the component's value, including `null`, whereas a record pattern does not match a `null` value.

The following example still matches because `color`, `id`, and `description` are ignored with `_`:

```java
CanvasItem item = new CanvasItem(
        new ColoredPoint(new Point(12, 8), null),
        null,
        "Marker point"
);

printCenterX(item); // Prints the x coordinate
```

However, if `center` is `null`, the nested pattern `ColoredPoint(...)` does not match:

```java
CanvasItem itemWithoutCenter = new CanvasItem(
        null,
        "shape-02",
        "No center"
);

printCenterX(itemWithoutCenter); // Prints nothing
```

Similarly, if `center` is non-null but its `point` component is null, the `Point(int x, _)` pattern also does not match. Nested record patterns require that structure to actually exist in order to continue decomposing components.

If you do not need to check or decompose `center`, you can replace the entire nested pattern with `_`:

```java
if (value instanceof CanvasItem(_, _, _)) {
    System.out.println("This is a CanvasItem");
}
```

This pattern matches a `CanvasItem` with a null or non-null `center`, because all three components are ignored. The `value` itself must still be a non-null `CanvasItem` object.

## 5. Using Unnamed Patterns in switch

Unnamed patterns can also appear in record patterns of `case` labels. This is useful when classifying multiple data shapes where each branch only cares about a few components.

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "Null value";
        case CanvasItem(ColoredPoint(Point(int x, _), _), _, _) ->
                "Center x coordinate: " + x;
        case CanvasItem(_, _, _) ->
                "CanvasItem without a matching Point center";
        default -> "Other data type";
    };
}
```

The first branch only matches when the full `CanvasItem`, `ColoredPoint`, and `Point` structure is present. The second branch catches the remaining `CanvasItem` instances, including cases where the `center` component is null. `case null` is written explicitly because `default` does not match null values in switch.

## 6. When to Use `_` and When to Keep a Type Check?

In a record pattern's component list, `_` can be used to ignore a value completely. If you still need to check the component's type without using its value, you can use a type pattern with an unnamed variable.

```java
record Envelope(Object payload) {}

static boolean containsString(Object value) {
    return value instanceof Envelope(String _);
}
```

`Envelope(_)` accepts any `payload` value, including null. Meanwhile, `Envelope(String _)` requires `payload` to match the type pattern `String`; it creates no `String` variable for use inside the branch body. Because the component's declared type is `Object`, a null value does not match this `String` type pattern.

Choose according to your intent:

| Form | Meaning |
| --- | --- |
| `Envelope(_)` | Unconcerned with the type or value of `payload`; null is also accepted. |
| `Envelope(String _)` | Matches only when `payload` satisfies the `String` type pattern, without retaining the value in a variable. |
| `Envelope(String payload)` | Checks the type and creates the `payload` variable for further use. |

## 7. Common Mistakes

- **Using `_` as a top-level pattern:** `value instanceof _` is invalid. Unnamed patterns can only be used as elements in a record pattern's component list.
- **Referencing `_`:** `_` is not a readable variable name. You cannot print, return, or pass `_` as a value.
- **Missing or extra components:** A record pattern must have the exact number of patterns corresponding to the number of record components. An ignored component still requires a `_` placeholder.
- **Confusing `_` with a record pattern:** `Point(_, _)` still requires the object to be a non-null `Point`. The two `_` only ignore `x` and `y`; they do not skip checking the `Point` record.
- **Overlooking null checks at nested levels:** If a record pattern like `Point(...)` is needed, the corresponding component cannot be null. Only `_` always matches null.
- **Creating unnecessary variables:** If a value is unused, prefer `_` instead of naming a variable and leaving it unreferenced.

## 8. Compiling and Running

Unnamed Variables & Patterns has been an official feature since Java 22 under JEP 456. With JDK 22 or later, compile and run the example without `--enable-preview`:

```bash
javac --release 22 NestedRecordPatternDemo.java
java NestedRecordPatternDemo
```

When using a newer JDK, you can compile for the project's target JDK version. There is no need to keep preview flags just because this feature previously appeared as a preview in Java 21.

## 9. References

- [JEP 456: Unnamed Variables & Patterns](https://openjdk.org/jeps/456) — goals and design of the feature finalized in Java 22.
- [Java SE 22 — Unnamed Variables and Patterns](https://docs.oracle.com/en/java/javase/22/language/unnamed-variables-and-patterns.html) — syntax and usage of unnamed patterns.
- [Java SE 22 — Record Patterns](https://docs.oracle.com/en/java/javase/22/language/record-patterns.html) — decomposing records and using nested record patterns.
- [Java Language Specification, Java SE 22, section 14.30](https://docs.oracle.com/en/java/javase/22/docs/specs/unnamed-jls.html) — official rules on unnamed patterns, null matching, and pattern matching.
