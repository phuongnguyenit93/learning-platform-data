# JEP 456: Purpose and Scope of Using the Underscore as Unnamed Variables or Patterns

## 1. The Problem JEP 456 Solves

In Java, there are syntactic positions where a variable or pattern must be declared, even though the program does not need to read the corresponding value. For example:

- A `for-each` loop requires a variable to receive each element, even though the loop body might only count the number of elements.
- A `catch` block requires an exception parameter, even though the program only needs to execute the error-handling branch and does not need to read the exception object.
- A lambda requires input parameters, even though the body only returns a fixed result.
- A record pattern must describe the components in exact order, even though the program only cares about a few components.

In source code without preview JEP 443 enabled in Java 21 (or in earlier versions), developers often chose a placeholder name such as `ignored`, `unused`, `ex`, or `color`, and left that variable unused. A placeholder name is still a name that can be referenced, forcing the reader to infer that the value is intentionally ignored.

JEP 456 introduces the single underscore character (`_`) in supported positions to clearly express intent: this value or component must exist to satisfy syntax requirements, but the program does not need to name it to use it. As a result, source code has fewer dummy names, is easier to read, and expresses precisely which parts of the data are relevant.

## 2. Feature Status in Modern Java

Unnamed Variables and Patterns was introduced in Java 21 as a preview feature with JEP 443. JEP 456 finalized the feature in Java 22; starting from Java 22, it can be used without enabling preview. The Java SE 27 language documentation still includes a dedicated chapter for this feature, and Oracle's summary table records it as a permanent feature since Java 22.

Therefore, the examples in this article use the standard syntax of Java 22 and later. When compiling source code with JDK 22 or newer, there is no need to add `--enable-preview` for this feature alone.

## 3. Two Syntax Categories Using the Underscore

JEP 456 includes two related categories with different roles:

| Category | Meaning | Example |
|---|---|---|
| Unnamed variable | Declares a variable without providing a name to read its value later; if there is an initializer expression, that expression is still evaluated. | `for (Order _ : orders)` |
| Unnamed pattern | Omits a component in a record pattern without creating a pattern variable to hold that component. | `case Point(double x, _) -> ...` |

In a type pattern, `_` can also replace the pattern variable name when a type check is still needed. For example, `case Freelancer _ -> ...` checks whether the object has type `Freelancer`, without creating a name to reference that object in the `case` branch.

The common trait is that the program cannot read the value through `_`. It is a reserved keyword for designated positions, not an ordinary variable name and not a wildcard symbol that can be placed arbitrarily in any expression.

## 4. Unnamed Variables: Allowed Declaration Positions

Java allows declaring unnamed variables in the following six contexts.

| Context | Example | When Useful |
|---|---|---|
| Local variable declaration statement in a block | `var _ = iterator.next();` | When the context requires a variable declaration but the initialized value is not used further. |
| Resource declaration in `try-with-resources` | `try (var _ = openResource()) { ... }` | When you need to open and automatically close a resource, without calling methods on the resource variable. |
| Initialization section of a basic `for` loop | `for (int i = 0, _ = start(); i < 3; i++)` | When you need to evaluate an initialization expression that returns a value without keeping that result. |
| Element-receiving variable of a `for-each` loop | `for (Order _ : orders)` | When you need to iterate through each element to perform other work, such as counting elements. |
| Exception parameter of a `catch` block | `catch (IOException _)` | When you need to handle that exception type without reading the exception object. |
| Formal parameter of a lambda | `_ -> "N/A"` | When a lambda must accept a parameter whose value the body does not need. |

Multiple unnamed variables `_` can be declared in the same block. For instance, if an algorithm needs to remove and discard several elements from a queue before selecting the next element, each `Caller _ = q.remove();` declaration clearly indicates that the result of that removal is not used. These declarations do not conflict like variables with duplicate names because there is no name to reference.

### 4.1. Loop Only Needing the Iteration Count

Suppose a program needs to count the number of orders in a collection. The value of each order is not used in the loop body:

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

The declaration `Order _` indicates that the loop still receives each element, but the loop body does not need to reference that element. The loop still iterates over all of `orders`; `_` does not change the number of iterations or how the loop body executes.

### 4.2. Handling Exceptions Without the Exception Object

If the program only needs to switch to a handling branch when data is invalid, the exception parameter name can be omitted:

```java
static boolean isValidNumber(String value) {
    try {
        Integer.parseInt(value);
        return true;
    } catch (NumberFormatException _) {
        return false;
    }
}
```

`catch (NumberFormatException _)` still catches `NumberFormatException`. The program merely omits naming the exception object; the caught exception type and the `try-catch` control flow remain unchanged.

If you need to log, retrieve the message, or inspect the cause, use a meaningful name instead of `_`:

```java
catch (NumberFormatException exception) {
    logger.warn("Value is not a number: {}", exception.getMessage());
}
```

### 4.3. Lambda Not Using a Parameter

A lambda may need to match a functional type that takes an input, even when its result does not depend on that input:

```java
Function<Order, String> defaultLabel = _ -> "Uncategorized";
```

The parameter still belongs to the lambda's signature and is still passed in when the function is invoked. However, the body has no name to reference this value.

### 4.4. Resource Lifecycle Management

`try-with-resources` requires declaring a resource or providing an appropriate resource variable. If the goal is simply to verify that a resource can be opened and then closed automatically, an unnamed variable can be used:

```java
static boolean canOpen(Path path) {
    try (var _ = Files.newBufferedReader(path)) {
        return true;
    } catch (IOException _) {
        return false;
    }
}
```

Upon exiting the `try` block, the resource is still closed according to `try-with-resources` rules, even when the resource variable has no name for use inside the block body. This example requires imports for `java.io.IOException`, `java.nio.file.Files`, and `java.nio.file.Path`.

### 4.5. Local Declarations and Basic `for` Loops

Unnamed variables can also appear in a local variable declaration statement or the initialization list of a `for` loop:

```java
static int initializeCounter() {
    System.out.println("Starting loop");
    return 0;
}

static void printThreeNumbers() {
    for (int i = 0, _ = initializeCounter(); i < 3; i++) {
        System.out.println(i);
    }
}
```

`initializeCounter()` is still called and still returns an `int` value; the return value is initialized into the unnamed variable and then not used. In practice, only declare an unnamed variable when the context truly requires a declaration. If a method call can stand alone as a statement, there is no need to create a dummy variable just to discard the result.

## 5. Unnamed Patterns in Record Patterns

A record pattern lets you check whether an object belongs to a record type while decomposing the record's components into subpatterns. When a component is irrelevant to the current computation or decision, its corresponding subpattern can be replaced with `_`.

For example, the `ColoredPoint` record contains a point and a color:

```java
record Point(double x, double y) {}

enum Color {
    RED, GREEN, BLUE
}

record ColoredPoint(Point point, Color color) {}
```

Suppose the program only needs to compute the distance between two points, without needing the color:

```java
static double distance(Object first, Object second) {
    if (first instanceof ColoredPoint(Point p1, _) &&
        second instanceof ColoredPoint(Point p2, _)) {
        return Math.hypot(p2.x() - p1.x(), p2.y() - p1.y());
    }

    return -1;
}
```

In `ColoredPoint(Point p1, _)`, the pattern `Point p1` still checks and extracts the point component for use. The `_` pattern in the second position indicates that the color component does not need to be named or checked with a separate type pattern. The unnamed pattern creates no referenceable variable.

### 5.1. Ignoring the Component Completely or Only Omitting the Name?

There are two ways to write this depending on the checking requirement:

```java
// No separate type constraint needed for the second component.
if (value instanceof ColoredPoint(Point point, _)) {
    // Use point.
}

// Still requires the second component to have type Color,
// without keeping that component in a named variable.
if (value instanceof ColoredPoint(Point point, Color _)) {
    // Use point.
}
```

The two forms have different meanings:

- Standalone `_` is an unnamed pattern for the record component. This pattern matches the corresponding component value, including `null`, and imposes no additional type check.
- `Color _` is a type pattern with an unnamed pattern variable. It still checks whether the component can match type `Color`; because it is a type pattern, a `null` value does not match.

Therefore, choose the pattern form based on the condition to be checked. Do not omit the type if the component's type is still an important part of the condition.

## 6. Unnamed Type Patterns in `switch`

When you only need to branch by object type without keeping the matched object in a variable, `_` can replace the pattern variable name:

```java
sealed interface Employee
    permits Salaried, Freelancer, Intern {}

record Salaried(String name, long salary) implements Employee {}
record Freelancer(String name) implements Employee {}
record Intern(String name) implements Employee {}

static String category(Employee employee) {
    return switch (employee) {
        case Salaried salaried -> "Salaried employee";
        case Freelancer _, Intern _ -> "Contract or intern staff";
    };
}
```

`case Freelancer _` still checks type `Freelancer`, without creating a variable for use in the branch. Similarly, `case Intern _` checks type `Intern`. Because the patterns in the `case` label do not declare named pattern variables, the two branches can be combined under the same label.

Note that `case Freelancer _` is not a pattern that matches every object type. It only matches objects compatible with type `Freelancer`. If a default branch is needed for the remaining cases, still use `default` according to `switch` rules.

## 7. Limitations to Remember

1. **Only use `_` in positions allowed by the language.** Unnamed variables are supported in the six contexts in section 4. A standalone unnamed pattern is used in the component list of a record pattern. A type pattern like `Freelancer _` can be used in suitable pattern positions, such as a `switch` `case` label.
2. **You cannot read a value through `_`.** Expressions such as `System.out.println(_)` or passing `_` as an argument are invalid because `_` is not a referenceable variable name.
3. **`instanceof _` is not a general-purpose pattern.** A standalone unnamed pattern cannot be used as a top-level pattern; for example, `value instanceof _` is invalid. Use a specific type or a pattern construct suited to the check.
4. **It does not replace names in all declarations.** JEP 456 does not turn `_` into a general naming mechanism for fields, method formal parameters, or arbitrary identifiers. Restrict it to the specified contexts.
5. **Initialization and side effects still occur.** `for (Order _ : orders)` still iterates over every element; `var _ = nextValue()` still evaluates `nextValue()`; resources declared with `_` are still closed automatically. The underscore only indicates that the code does not need to reference the value by name.
6. **You do not always need to declare an unnamed variable.** If a method call can be written directly as a statement without holding the result, prefer the direct form. `_` is useful when the syntactic structure requires a declaration or a pattern.

Additionally, the single underscore has been a reserved keyword since Java 9. `_` cannot be used as an ordinary variable name in modern Java code. Names with additional characters, such as `_ignored`, remain distinct identifiers; however, they do not carry the unnamed variable semantics of JEP 456.

## 8. Adopting It in Projects

For source code requiring Java 22 or later, examples can be compiled with the corresponding JDK without enabling preview:

```bash
javac --release 22 Example.java
```

If the project uses a newer Java version, set `--release` to the language and platform version the project supports. Keep in mind that `--release 22` targets Java 22 compatibility; it does not allow the bytecode to run on a runtime older than Java 22.

When reviewing existing code, placeholder names can be replaced with `_` if the value is genuinely unused and the declaration position falls within the supported scope. Keep meaningful names if the value needs to appear in logs, conditions, calculations, or subsequent processing. The goal is to clarify code intent, not to replace every rarely used variable name with an underscore.

## 9. References

- [JEP 456: Unnamed Variables & Patterns](https://openjdk.org/jeps/456) — goals and design scope of the feature.
- [Oracle Java SE 27: Unnamed Variables and Patterns](https://docs.oracle.com/en/java/javase/27/language/unnamed-variables-patterns.html) — syntax guide and examples on the current Java version.
- [Oracle Java SE 27: Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) — confirms JEP 456 has been a permanent feature since Java 22.
- [Java SE 22: Unnamed Variables and Patterns — JLS changes](https://docs.oracle.com/en/java/javase/22/docs/specs/unnamed-jls.html) — specification of language changes related to unnamed declarations and unnamed patterns.
