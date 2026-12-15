# Refactoring Code with Unnamed Variables While Preserving Clear Intent and Useful Error Handling

Unnamed variables and unnamed patterns use the underscore character `_` to express that a value is declared or checked without the program needing to keep a name to use it later. This feature helps eliminate dummy names like `ignored`, `unused`, or `unusedColor` from source code, while clearly informing readers which parts of the data do not participate in the logic.

The feature was standardized in Java 22 under JEP 456. It has been an official part of the language since Java 22, not a preview feature; examples in this article do not require `--enable-preview`. The feature remains in the Java SE 27 language documentation as of 24/11/2026.

After this lesson, you will be able to:

- Choose the right positions to use `_` for local variables, loops, resources, exceptions, and lambda parameters.
- Distinguish unnamed variables from unnamed patterns in record patterns and type patterns.
- Refactor code without changing the behavior of initializer expressions or error-handling logic.
- Recognize cases where a variable name is still needed for logging, cause analysis, or using the value.

## 1. Why Should You Use Unnamed Variables?

In legacy code, a variable was often named `ignored` even though it was never read:

```java
int total = 0;
for (Order ignored : orders) {
    total++;
}
```

The name `ignored` indicates the variable is unused, yet still creates an identifier that readers might think plays a role in the logic. With Java 22, you can write:

```java
int total = 0;
for (Order _ : orders) {
    total++;
}
```

The loop still iterates over each element and increments `total` exactly once per element. The `_` variable expresses that the current element's value is unnecessary.

Unnamed variables are still initialized like normal variables. Initializer expressions are still evaluated, method calls and side effects still occur, and exceptions are still thrown if an expression fails. The difference is that the program has no name to read that value.

For example, calling `queue.remove()` still retrieves and removes the element from the queue when writing `Order _ = queue.remove();`. `_` does not cause the call to be skipped and does not automatically handle exceptions that `remove()` may throw.

## 2. Positions Where Unnamed Variables Can Be Declared

Java 22 allows `_` in several specific declaration contexts. The table below summarizes common positions.

| Position | Example | Meaning |
|---|---|---|
| Local variable in a block | `int _ = validateAndGetVersion(config);` | Evaluates the expression without keeping a name to use the result. |
| Initialization section of a basic `for` | `for (int i = 0, _ = startTimer(); i < limit; i++)` | Runs the initialization expression once, ignoring the return value. |
| Enhanced `for` | `for (Order _ : orders)` | Iterates over elements without reading the current element. |
| Resource of try-with-resources | `try (FileLock _ = channel.lock())` | Only needs the resource lifecycle for automatic closing or release. |
| `catch` parameter | `catch (FileAlreadyExistsException _)` | Handles a known exception type without reading the exception object. |
| Lambda parameter | `(sku, _) -> refreshCatalogEntry(sku)` | The lambda only needs one of the arguments. |

### Local Variables and `var`

An unnamed variable in a local declaration must have an initializer expression:

```java
int _ = validateAndGetVersion(config); // Valid
var _ = loadAndValidate(config);        // Valid

// int _; // Error: unnamed variable in a block requires an initializer.
```

When using `var`, the declaration must still follow type inference rules: it requires an initializer and only one declarator. You cannot declare multiple variables with `var` in the same statement such as `var first = ..., second = ...`.

Do not create an unnamed variable just to replace a method call that can stand alone as an expression statement. For instance, if you only need to call `refreshCache()`, write `refreshCache();`. Use `_` when the declaration construct genuinely requires a variable or when that style clearly conveys that the return value is intentionally discarded.

### Enhanced `for`

This is the easiest case to apply when a loop only cares about the iteration count or each iteration's side effect:

```java
static int countOrders(List<Order> orders) {
    int total = 0;
    for (Order _ : orders) {
        total++;
    }
    return total;
}
```

Each element is still retrieved from the `Iterable` or array and assigned to the unnamed variable on the corresponding iteration. If the loop body needs to read `order.id()`, `order.amount()`, or any property of the element, use a meaningful name instead of `_`.

### Try-with-Resources Resources

Some resources only need to exist within a scope so that `close()` is called automatically. For example, `FileLock` is released when the `try` block exits:

```java
try (FileLock _ = channel.lock()) {
    writeIndex(channel);
}
```

There is no need to name the lock object if the block body only needs to ensure the lock is held while writing the index. The resource is still initialized and closed per try-with-resources rules; if acquiring the lock or closing the resource produces an error, Java's exception handling rules still apply.

An unnamed resource declaration must still have an initializer and the resource's type must implement `AutoCloseable`. A resource specification can contain multiple unnamed resources if each resource has its own declaration.

### Lambda Parameters

When a lambda receives multiple arguments yet uses only some of them, `_` clarifies which part is ignored:

```java
Map<String, BigDecimal> priceBySku = loadPrices();

priceBySku.forEach((sku, _) -> refreshCatalogEntry(sku));
```

`Map.forEach` passes both key and value to the lambda. The code only uses `sku`, so the second parameter needs no name. All parameters in the example use inferred types; do not mix explicit type declarations and inferred types in the same parameter list.

`_` is only supported for lambda parameters, not method or constructor parameters. If you need to ignore a parameter in a method declaration, Java does not allow writing `void process(String _)`; keep a meaningful name or redesign the API if appropriate.

## 3. Using `_` in `catch` While Still Handling Errors Properly

An unnamed `catch` parameter is useful when the exception type already conveys enough information to decide how to handle it. For example, when creating a default config file, an already existing file may be a normal state: the application should keep the existing configuration and only create the file when missing.

```java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

class ConfigFiles {
    private static final String DEFAULT_CONFIG = "mode=safe\n";

    static void createDefaultIfMissing(Path path) throws IOException {
        try {
            Files.writeString(
                    path,
                    DEFAULT_CONFIG,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE);
        } catch (FileAlreadyExistsException _) {
            // File already exists: keep the existing configuration.
        }
    }
}
```

`CREATE_NEW` requests creating a new file and reports `FileAlreadyExistsException` if the path already exists. The application handles this known situation specifically by preserving the current file. Other `IOException` errors still propagate to the caller because the method declares `throws IOException`.

This is an important point when refactoring: `_` only omits the name of the exception object, not the handling branch. The `catch` body must still reflect the correct business behavior. In the example above, that behavior is keeping the existing configuration; in other cases, the behavior might be returning a fallback value, retrying per policy, or switching to an alternate flow.

If you need to log, preserve the cause, distinguish error codes, or include the exception in user messages, continue using a name:

```java
catch (IOException ex) {
    logger.error("Cannot create configuration file: " + path, ex);
    throw ex;
}
```

Do not change `catch (Exception ex)` to `catch (Exception _)` solely to silence an unused variable warning. Catching an overly broad exception type and ignoring it can hide permission errors, storage device errors, or programming bugs. Only use an unnamed parameter when the exception type has been chosen intentionally and the handling action does not need the exception object's contents.

## 4. Unnamed Patterns in Record Patterns

An unnamed pattern appears in the component list of a record pattern. It matches the corresponding component without creating a variable for the program to use.

```java
record Point(double x, double y) {}
enum Color { RED, GREEN, BLUE }
record ColoredPoint(Point point, Color color) {}

static double distanceFromOrigin(Object value) {
    if (value instanceof ColoredPoint(Point point, _)) {
        return Math.hypot(point.x(), point.y());
    }
    throw new IllegalArgumentException("Expected a ColoredPoint");
}
```

The logic only needs `point` to calculate the distance. The `color` component still belongs to the record and is still considered during record pattern matching, yet there is no need to declare a variable like `Color color` if that value is unused.

There is another way to write it when you want to omit the variable name while still specifying the component's type:

```java
if (value instanceof ColoredPoint(Point point, Color _)) {
    System.out.println(point.x());
}
```

`Color _` is still a type pattern: it preserves the `Color` type check without providing a name to read the value. Meanwhile, a standalone `_` in the component list is an unnamed pattern, matching the corresponding component without specifying a type or name.

An unnamed pattern can only be used as a component of a record pattern. Writing `value instanceof _` is invalid because `_` is not a top-level pattern. If you want to check that a value belongs to a type without keeping a variable, use a type pattern such as `value instanceof String _` or use a regular type check when pattern matching is unnecessary.

One detail to remember: a record pattern still retrieves components through the record's corresponding accessors. `_` omits binding the value to a variable, rather than guaranteeing that the component's accessor will not be invoked. If an accessor is customized and throws an exception, pattern matching can fail with `MatchException`. Record accessors should have simple, stable behavior and avoid side effects.

## 5. Combining Unnamed Patterns with `switch`

Pattern matching for `switch` and record patterns became official features prior to Java 22. JEP 456 adds the ability to omit variable names in these patterns.

```java
sealed interface Employee permits Salaried, Freelancer, Intern {}

record Salaried(String name, long salary) implements Employee {}
record Freelancer(String name) implements Employee {}
record Intern(String name) implements Employee {}

static String describe(Employee employee) {
    return switch (employee) {
        case Salaried salaried -> "Salary: " + salaried.salary();
        case Freelancer _, Intern _ -> "Other employee";
    };
}
```

The `Freelancer` and `Intern` branches do not need to read any components, so each type pattern uses `_`. Java allows combining multiple patterns into the same `case` label when they do not declare named pattern variables. This is useful when multiple data types share the same handling behavior.

With record patterns, you can extract the exact components needed and discard the remaining components:

```java
record Order(String id, Customer customer, BigDecimal total) {}
record Customer(String name, String tier) {}

static String orderLabel(Object value) {
    return switch (value) {
        case Order(String id, _, _) -> "Order " + id;
        case null -> "No order";
        default -> "Unsupported value";
    };
}
```

Here, the program only extracts `id`; `customer` and `total` need no variables. `case null` is written explicitly because `switch` on a `null` value throws `NullPointerException` if there is no label handling `null`.

Distinguish the two forms below:

```java
case String _       -> "A string"; // Type pattern: checks type String.
case Order(String id, _, _) -> id;  // Record pattern: ignores two components.
```

`String _` is a type pattern with an unnamed pattern variable. The two `_` tokens in `Order(...)` are unnamed patterns for the record components. Neither provides a value to reference in the `case` branch body.

## 6. How to Refactor Safely

When encountering variables named `ignored`, `unused`, `unusedValue`, or similar names, check why they were declared before replacing them with `_`.

1. **Identify the declaration's purpose.** If the variable only exists because syntax requires a binding, or the return value is intentionally discarded, `_` can express intent more clearly.
2. **Preserve the initializer expression.** Do not delete method calls, element extractions, or resource-opening operations simply because the variable is unused. Those expressions may have side effects or throw exceptions.
3. **Preserve pattern matching conditions.** With `Color _`, the `Color` type check remains. With `_` in a record component list, the component is accepted without specifying a type or name.
4. **Preserve `catch` behavior.** Only drop the exception name when the `catch` body does not need its information. Do not turn a handling branch that logs, classifies errors, or rethrows into an empty branch.
5. **Re-read the surrounding expression.** If the value is genuinely needed for logic, keep a descriptive name. If only a type check is needed, use an unnamed type pattern. If no record component binding is needed, use an unnamed pattern.

For example, the following change is equivalent in intent if the `ignored` variable is genuinely unread:

```java
// Before
for (Order ignored : orders) {
    processed++;
}

// After
for (Order _ : orders) {
    processed++;
}
```

Conversely, you must not change the following snippet if the logic needs `ex` for logging:

```java
catch (IOException ex) {
    logger.error("Import failed", ex);
    throw ex;
}
```

Here, the named variable is required to pass the exception object to the logger and rethrow that exact object. Replacing it with `_` removes that access and causes the code not to compile.

## 7. Limitations and Common Mistakes

| Case | Result |
|---|---|
| Reading `_` as an expression, e.g. `System.out.println(_)` | Invalid: `_` is not a referenceable variable name. |
| Declaring `int _;` in a block | Invalid: unnamed local variables require an initializer. |
| Using `_` as a field name, record component, or method/constructor parameter | Invalid: these positions are not in the supported list. |
| Writing `value instanceof _` or `case _ ->` | Invalid as a top-level pattern. Use a typed pattern or `default` depending on intent. |
| Using `catch (Exception _)` and ignoring all errors | Can hide serious errors; catch a specific exception type and handle per business logic. |
| Using `_` for a value that needs to be logged, returned, or used in the next step | Inappropriate: keep a descriptive name. |

The `_` character has been a keyword since Java 9 and therefore cannot be used as an ordinary variable name. Java 22 opens up special declaration positions for unnamed variables and unnamed patterns; it does not turn `_` into an identifier that can be read or written like an ordinary variable.

No preview flag is needed to use JEP 456. However, distinguish this feature from primitive type patterns such as `case int _`: primitive types in `instanceof` and `switch` are a separate evolution introduced as a preview feature in Java 23 and still in preview status in Java 27. The examples in this article use stable syntax available in Java 22.

## 8. Conclusion

`_` is an intentional way to indicate that a binding or a data component does not need a name for later use. Unnamed variables suit local variables, enhanced `for`, try-with-resources, `catch`, and lambda parameters. Unnamed patterns help record patterns and pattern matching in `switch` focus solely on components meaningful to the logic.

When refactoring, preserve expression evaluation, pattern matching conditions, and exception handling behavior. Use `_` when the value genuinely does not need to be referenced; keep a name when logging, analyzing errors, or using the data is required. JEP 456 has been an official feature since Java 22 and remains current Java syntax.

## References

- [JEP 456: Unnamed Variables & Patterns](https://openjdk.org/jeps/456)
- [Oracle Java SE 22: Unnamed Variables and Patterns](https://docs.oracle.com/en/java/javase/22/language/unnamed-variables-and-patterns.html)
- [Oracle Java SE 22: Unnamed Variables and Patterns — JLS changes](https://docs.oracle.com/en/java/javase/22/docs/specs/unnamed-jls.html)
- [Oracle Java SE 27: Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [Oracle JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html)
