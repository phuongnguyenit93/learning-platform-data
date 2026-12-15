# Record Patterns Syntax Finalized in Java 21

Record Patterns allow you to test whether a value belongs to a `record` type and extract the record's components within the same pattern expression. Instead of checking the type, casting, and then calling each accessor, a program can directly describe the data structure to match.

This feature was standardized in Java 21 through [JEP 440: Record Patterns](https://openjdk.org/jeps/440). Starting with Java 21, Record Patterns can be used in standard source code without enabling preview features. Record Patterns work alongside `instanceof` and the `case` labels of pattern matching for `switch`, which was standardized in [JEP 441](https://openjdk.org/jeps/441).

## 1. Basic Syntax

A record pattern has the general form:

```java
RecordType(pattern1, pattern2, ..., patternN)
```

- `RecordType` must be the name of a `record` class.
- Each `pattern` corresponds to a record component in declaration order.
- The number of component patterns must equal the number of record components of the record.
- A component pattern can be a type pattern, a `var` pattern, or a nested record pattern.

An example declaring a two-component record and extracting its values with `instanceof`:

```java
record Point(int x, int y) {}

static void printPoint(Object value) {
    if (value instanceof Point(int x, int y)) {
        System.out.println("x = " + x + ", y = " + y);
    }
}
```

`Point(int x, int y)` both tests whether `value` is a `Point` and extracts its two components through the accessors `x()` and `y()`. The variables `x` and `y` are initialized only when the entire pattern matches; they can be used inside the `if` block after the check succeeds.

Using conventional type checking, a program has to obtain the `Point` object and then call each accessor. A record pattern combines those two operations into a more concise syntactic construct while clearly expressing the shape of data required by the branch.

## 2. How a Record Pattern Matches Data

When testing a value against a record pattern, Java performs the following general steps:

1. Check whether the value can be converted by a type test to the record type named in the pattern.
2. Invoke the corresponding accessor to obtain the value of each record component.
3. Test each component value against its corresponding pattern. If a component pattern is itself a record pattern, the process is performed recursively.
4. Only when all component patterns match are the pattern variables in the construct initialized and made available for use.

A record pattern applies only to a `record` class; writing the name of a normal class in the form `SomeClass(...)` is invalid. The component patterns must be compatible with their corresponding component types, and all components must be accounted for.

Component extraction relies on the record's accessors rather than reading fields directly from outside. If the record declares an explicit accessor, that accessor is invoked. If an accessor completes abruptly by throwing an exception, pattern matching completes abruptly by throwing `MatchException`, with the exception thrown by the accessor as its cause.

The `null` value does not match a top-level record pattern. Therefore, the following code does not enter the `if` branch when `value` is `null`:

```java
if (value instanceof Point(int x, int y)) {
    // Runs only when value is a non-null Point and its components match.
}
```

## 3. Using `var` to Infer Component Types

When component types are already declared in the record, `var` can be used so the compiler infers the types of the pattern variables:

```java
record Point(int x, int y) {}

static int sum(Object value) {
    if (value instanceof Point(var x, var y)) {
        // x and y are inferred as int.
        return x + y;
    }
    return 0;
}
```

`var` avoids repeating component types when the record structure already provides sufficient information. Even if you only need one component, you still must write patterns for the remaining components. You can name an unused variable, such as `var ignored`:

```java
if (value instanceof Point(var x, var ignored)) {
    System.out.println(x);
}
```

In standard Java 21 syntax, every component still has a named pattern as shown in the example above.

## 4. Nested Record Patterns

A component can be tested with another record pattern. This makes it possible to traverse multiple layers of data without writing repeated type checks and accessor calls.

```java
record Point(int x, int y) {}
record Rectangle(Point upperLeft, Point lowerRight) {}

static void printRectangle(Object value) {
    if (value instanceof Rectangle(
            Point(int left, int top),
            Point(int right, int bottom))) {
        System.out.println("left=" + left + ", top=" + top);
        System.out.println("right=" + right + ", bottom=" + bottom);
    }
}
```

The outermost pattern requires a `Rectangle`. The first component must match `Point` and provides `left` and `top`; the second component must match `Point` and provides `right` and `bottom`. If a nested component is `null`, its corresponding record pattern does not match and the entire outer pattern fails to match as well.

An example with business data where an address is nested inside a customer:

```java
record Address(String city, String country) {}
record Customer(String name, Address address) {}

static void printCustomer(Object value) {
    if (value instanceof Customer(
            String name,
            Address(String city, String country))) {
        System.out.println(name + " lives in " + city + ", " + country);
    }
}
```

This code handles only the case where `value` is a `Customer` and `address` is a non-null `Address`. If `address` can be null and the program still needs to process that customer, capture the component as `var address`, then check `address == null` before accessing the address components:

```java
if (value instanceof Customer(var name, var address)) {
    if (address == null) {
        System.out.println(name + " has no address");
    } else {
        System.out.println(name + " lives in " + address.city());
    }
}
```

## 5. Record Patterns with Generic Records

Record Patterns support records with type parameters. You can specify the type arguments explicitly or let the compiler infer both the type arguments and the pattern variable types.

```java
record Box<T>(T value) {}

static void printBox(Box<String> box) {
    if (box instanceof Box<String>(String text)) {
        System.out.println(text);
    }

    if (box instanceof Box(var text)) {
        // text is inferred as String from the type Box<String>.
        System.out.println(text);
    }
}
```

During type inference, the compiler uses the type of the expression and the type constraints of the record. This mechanism also applies to nested patterns, such as `Box(Box(var text))` when the expression has type `Box<Box<String>>`.

Testing a generic record type must be type-safe. A record pattern cannot be used to require an unchecked conversion. For example, if a variable has the raw type `Box`, the pattern `Box<String>(var value)` is invalid because the compiler cannot safely verify that the underlying value is a `Box<String>`.

## 6. Using Record Patterns in `switch`

Java 21 finalized pattern matching for `switch` through JEP 441. Record patterns can be used as `case` labels, combined with `when` to add a condition to a branch:

```java
record Point(int x, int y) {}

static String describe(Object value) {
    return switch (value) {
        case null -> "null";
        case Point(int x, int y) when x == y -> "point on diagonal";
        case Point(int x, int y) -> "Point(" + x + ", " + y + ")";
        default -> "not a point";
    };
}
```

The branch with `when` matches only a `Point` satisfying the condition `x == y`. If the condition is false, Java continues checking subsequent `case` labels. The next `Point(int x, int y)` branch handles the remaining points.

In a pattern switch, branch order matters. A general pattern can make more specific patterns after it unreachable. For example, placing `case Point p` before `case Point(int x, int y)` causes the first branch to cover every non-null `Point` value, so the subsequent record pattern branch fails to compile because it is dominated by the preceding branch. Place specific branches before general branches.

If the `switch` selector evaluates to `null`, the switch throws `NullPointerException` when no `case null` label is present. Add `case null` if your logic needs to handle null values as shown in the example above.

## 7. Scope of Pattern Variables

A pattern variable is in scope only where the compiler determines that the pattern has matched. You can use the variable immediately in a subsequent condition of the `&&` operator and inside the corresponding branch:

```java
if (value instanceof Point(int x, int y) && x == y) {
    System.out.println("Point lies on the diagonal.");
}
```

Here, `x` and `y` are guaranteed to be initialized when the right-hand side of `&&` is evaluated. If the pattern does not match, the right-hand side is not evaluated and the `if` block does not run.

Do not use pattern variables outside the flow-scoped region determined by the compiler. If you need to use the data after the check branch, assign it to a variable with an appropriate scope inside the matched branch.

## 8. Common Mistakes and How to Avoid Them

| Mistake | Why It Happens | How to Fix It |
| --- | --- | --- |
| Using a record pattern with a normal class | A record pattern requires the named type to be a record class. | Use `RecordType(...)` only with `record` types; for normal classes, use a type pattern and call the appropriate methods. |
| Missing or extra component patterns | The number of patterns must equal the number of record components in declaration order. | Check the `record` declaration and provide one pattern for each component. |
| Using a nested record pattern when a component can be null | `null` does not match a nested record pattern. | Capture the component with `var`, check for null, and then process further if needed. |
| Using a generic type that causes an unchecked conversion | The expression's type does not provide enough information to verify the record pattern's type argument safely. | Use a specific checked generic type or a pattern whose type argument matches the expression's type. |
| Placing a general pattern before a specific pattern in a switch | A general pattern can dominate a subsequent pattern. | Place specific branches before general branches and verify `when` guards. |
| Forgetting to handle null in a switch | A pattern switch does not treat a record pattern as matching null. | Add `case null` if business logic requires a null-handling branch. |
| Trying to use a pattern variable outside the matched branch | Pattern variables follow flow-scoping rules. | Use variables only within the scope where the compiler guarantees the pattern has matched. |

## 9. Compiling Source Code with Java 21

Record Patterns and pattern matching for `switch` are standard features in Java 21. When compiling source code targeting Java 21, preview flags are not required:

```bash
javac --release 21 RecordPatternDemo.java
java RecordPatternDemo
```

If a project uses Maven or Gradle, configure the Java release level to 21 in the project's compiler configuration and ensure the build runs on JDK 21. Simply installing JDK 21 on a machine does not automatically change the project's `source`, `target`, or `release`.

## 10. Official References

- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440): design goals and finalization status in Java 21.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): how patterns are used in `switch` and related rules.
- [Oracle Java 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html): syntax, generic record patterns, type inference, and nested record patterns.
- [Java Language Specification, Java SE 21 — Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30): pattern matching rules, pattern variable initialization, and behavior when an accessor completes abruptly.
- [Oracle Java 21 — Java Language Changes](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html): confirms Record Patterns and pattern matching for `switch` as standard features in Java 21.
