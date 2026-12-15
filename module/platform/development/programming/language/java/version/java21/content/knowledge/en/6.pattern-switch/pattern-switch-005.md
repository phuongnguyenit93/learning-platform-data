# Combining Constant Cases and Pattern Cases in One Switch

In Java 21, a `switch` statement or expression can combine **constant case labels** with **pattern case labels**. Constant cases handle specific known values, such as status strings or enum constants. Pattern cases handle values by type and structure while allowing data to be bound to variables for immediate use in the corresponding branch.

Combining both kinds of cases lets a single `switch` handle both special values and general data groups. When writing them, pay attention to label order to prevent a later label from being covered (dominated) by an earlier one, and handle `null` explicitly. Pattern matching for `switch` and the `when` guard syntax are official features in Java 21, requiring no preview flags.

## 1. Two kinds of case labels in the same switch

A **constant case label** matches a specific value. Common examples are string literals, integer constants, and enum constants:

```java
case "READY" -> "Ready";
case "FAILED" -> "Failed";
```

A **pattern case label** matches by the type or structure of a value. A pattern can create variables for the handling branch to use:

```java
case String text -> "Text: " + text;
case Integer number -> "Integer: " + number;
```

A constant case answers the question "is the value equal to this exact constant?". A pattern case answers "does the value match this type or structure?". Because a broad pattern can cover many specific values, label order directly affects compilation.

## 2. Example combining constant cases and pattern cases

Constant expression labels such as string literals are valid only with selector types specified by Java, which includes `String`. Therefore, use a `String` selector when you need to combine string literals with a pattern for the remaining strings:

```java
public class PatternSwitchDemo {
    static String describeText(String value) {
        return switch (value) {
            case null -> "No value";

            // Constant cases: match only these exact strings.
            case "PING", "HEALTH" -> "Status check request";
            case "STOP" -> "Stop request";

            // Guarded pattern: matches only empty or whitespace-only strings.
            case String text when text.isBlank() -> "Blank string";

            // Type pattern: handles all remaining strings.
            case String text -> "Text: " + text;
        };
    }

    public static void main(String[] args) {
        System.out.println(describeText("PING"));
        System.out.println(describeText("   "));
        System.out.println(describeText("Java 21"));
        System.out.println(describeText(null));
    }
}
```

Compile and run with JDK 21:

```shell
javac --release 21 PatternSwitchDemo.java
java PatternSwitchDemo
```

Output:

```text
Status check request
Blank string
Text: Java 21
No value
```

In this example, `"PING"`, `"HEALTH"`, and `"STOP"` are constant cases. The pattern `String text` handles other strings; `String text when text.isBlank()` specifically filters blank strings. The final unguarded pattern is the catch-all pattern for the `String` selector type, so the switch expression covers all non-null string values; `case null` handles the remaining case.

Do not copy these literals as-is into `switch (value)` if `value` has type `Object`: `String` constant expression labels are not compatible with an `Object` selector. When the selector is `Object`, you can use type patterns and record patterns; for example:

```java
record Command(String name, int priority) {}

static String describeObject(Object value) {
    return switch (value) {
        case null -> "No value";
        case Command(String name, int priority) ->
                "Command " + name + ", priority " + priority;
        case String text when text.isBlank() -> "Blank string";
        case String text -> "Text: " + text;
        case Integer number -> "Integer: " + number;
        case Number number -> "Other number: " + number;
        default -> "Other type: " + value.getClass().getSimpleName();
    };
}
```

The second snippet uses `Object` and contains only pattern labels along with `null`/`default`. It lets you identify multiple runtime types, though it does not distinguish `String` literals like `"PING"` via constant cases.

## 3. Case ordering and dominance rules

A case label is *dominated* when a preceding label already covers every value that the label could match. A dominated label cannot execute and the compiler reports an error.

### Place constants before patterns that cover them

Valid:

```java
static String describe(String value) {
    return switch (value) {
        case "READY" -> "Ready";
        case String text -> "Other string: " + text;
        case null -> "No value";
    };
}
```

Invalid:

```java
static String describe(String value) {
    return switch (value) {
        case String text -> "String: " + text;
        // ERROR: the String label above already covers all strings, including READY.
        case "READY" -> "Ready";
        case null -> "No value";
    };
}
```

`case String text` matches every non-null value of type `String`. Hence, if placed first, it leaves the constant case `"READY"` no opportunity to match. Place specific constants before the corresponding broad pattern.

### Place specific patterns before general patterns

Valid:

```java
static String describe(Object value) {
    return switch (value) {
        case Integer number -> "Integer: " + number;
        case Number number -> "Number: " + number;
        default -> "Other type";
    };
}
```

Invalid:

```java
static String describe(Object value) {
    return switch (value) {
        case Number number -> "Number: " + number;
        // ERROR: Number already includes Integer.
        case Integer number -> "Integer: " + number;
        default -> "Other type";
    };
}
```

`Integer` is a subclass of `Number`, so a preceding `Number` pattern covers `Integer` values. The same principle applies to other inheritance relationships: place narrow patterns before broad patterns whenever both can match the selector.

### Guarded patterns and unguarded patterns

A guarded pattern uses the `when` keyword to add a boolean condition. Place the guarded case before an unguarded pattern of the same type:

```java
static String describe(Object value) {
    return switch (value) {
        case String text when text.isBlank() -> "Blank string";
        case String text -> "Non-blank string: " + text;
        default -> "Other type";
    };
}
```

A guard can restrict a pattern to match only a subset of values of that type. If an unguarded pattern comes first, it accepts all values of the type and makes the subsequent guarded branch unreachable.

Inside a guard, pattern variables are already bound and can be used directly, such as `text.isBlank()`. If the guard returns `false`, case evaluation continues with subsequent labels in order. A guard does not replace the pattern's type check; it adds a condition after the pattern matches.

## 4. Combining multiple constant cases for the same action

When multiple constants share the same handling, they can be placed in a single label, separated by commas:

```java
static String statusMessage(String status) {
    return switch (status) {
        case "NEW", "QUEUED" -> "Pending processing";
        case "DONE", "SUCCESS" -> "Completed";
        case "ERROR", "FAILED" -> "An error occurred";
        default -> "Unknown status";
    };
}
```

Constants in the same label must have types compatible with the selector and must not repeat in a way that creates duplicate labels. This syntax also applies to enum constants:

```java
enum Priority {
    LOW, NORMAL, HIGH
}

static String describe(Priority priority) {
    return switch (priority) {
        case LOW -> "Can be handled later";
        case NORMAL -> "Handle on schedule";
        case HIGH -> "Prioritize handling";
    };
}
```

With a selector of an enum type, enum constants are matched by enum value. When all enum constants are listed, the `switch` expression can be exhaustive without `default`; if the enum is extended with new constants in a later compiled version, branches should be recompiled and reviewed.

## 5. Handling `null`, `default`, and exhaustiveness

`null` has dedicated rules in pattern switch:

- `case null` matches when the selector has value `null`.
- `default` handles the remaining non-null values that have not matched any label.
- `default` does not automatically match `null`.
- If the selector is `null` and the switch has no `case null`, evaluating the switch throws `NullPointerException`.

For example, `default` does not protect the program from null:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> text;
        default -> "Other type";
    };
}
```

Calling `describe(null)` throws `NullPointerException`. If you want to handle null, add an explicit branch:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "No value";
        case String text -> text;
        default -> "Other type";
    };
}
```

If null and remaining values share the same action, Java 21 allows writing `case null, default -> ...`. Use the combined form only when you genuinely want to handle null identically to all unmatched cases.

For a **switch expression**, the branches must cover the cases required by the compiler so the expression produces a result along every path. `default` is often used to cover unlisted values. With a nullable selector, the fact that an expression is exhaustive for regular values does not mean null is automatically handled; decide explicitly whether `case null` is needed or `NullPointerException` is acceptable under the input contract.

For a traditional **switch statement** using only traditional selectors and constant labels, Java retains legacy compatibility rules regarding exhaustiveness. However, in Java 21, a switch statement with a pattern label or `case null` is an *enhanced switch statement* and must also be exhaustive. You can use `default` or fully cover the selector type using appropriate patterns. Label-matching and null-handling rules still need attention in both forms.

## 6. Using switch expressions and switch statements

A switch expression produces a value, fitting cases where each branch computes a result. With a `String` selector, you can combine string constants and patterns for remaining strings:

```java
static String category(String value) {
    return switch (value) {
        case "ADMIN" -> "Administrator";
        case String text when text.isBlank() -> "Not entered";
        case String text -> "User: " + text;
        case null -> "No user";
    };
}
```

A switch statement performs actions per branch. The following example uses a `String` parameter; the handler methods are part of the application:

```java
static void dispatch(String commandText) {
    switch (commandText) {
        case "START" -> startService();
        case String command when command.startsWith("LOG-") ->
                writeLog(command);
        case String command -> handleText(command);
        case null -> handleMissingValue();
    }
}
```

The examples use arrow labels (`->`), so there is no fall-through between branches. If a branch of a switch expression needs multiple statements before producing a value, use a block and `yield` to return the result:

```java
static String normalize(Object value) {
    return switch (value) {
        case String text -> {
            String normalized = text.trim();
            yield normalized.isEmpty() ? "EMPTY" : normalized;
        }
        case null -> "NULL";
        default -> "OTHER";
    };
}
```

## 7. Combining pattern cases with record patterns

Pattern cases do more than check general types. With records, you can check structure and extract components right inside the `case` label:

```java
record HttpResult(int status, String body) {}

static String describe(Object value) {
    return switch (value) {
        case HttpResult(int status, String body) when status >= 200 && status < 300 ->
                "Success: " + body;
        case HttpResult(int status, String body) ->
                "HTTP " + status + ": " + body;
        case String text -> "Text: " + text;
        case null -> "No result";
        default -> "Unsupported result type";
    };
}
```

Two record patterns handle `HttpResult`: the first branch has a guard for success statuses, and the next branch handles remaining statuses. Because the second record pattern covers every `HttpResult`, it must appear after the guarded pattern. The `String text` pattern handles string values; `default` handles remaining types.

If a record component can be null, choose suitable component patterns and guards. Nested record patterns or type patterns on a component may fail to match when the component is null; you can use `var` to receive the component value and then check for null in a guard or branch body.

## 8. Common errors and fixes

| Symptom | Cause | Resolution |
|---|---|---|
| Constant case does not compile or is unreachable | A broad pattern earlier already covered the constant value | Place the constant case before the pattern that covers it |
| Narrow pattern is dominated | A general pattern comes first, e.g., `Number` before `Integer` | Place specific patterns before general patterns |
| Guarded case never runs | An unguarded pattern of the same type appeared earlier and caught all values | Move the guarded pattern before the unguarded pattern |
| `switch` throws `NullPointerException` | The selector is null and there is no `case null` | Add `case null` or specify a contract that rejects null |
| Switch expression is not exhaustive | Missing branches to cover some possible values | Add `default` or complete the branches for the selector type |
| Cannot use pattern variable in branch | A variable declared in a pattern is scoped only to its corresponding branch | Use the variable in the guard or body of the branch that bound it |
| Using old guard syntax or wrong version | The current official guard syntax uses `when` | Write `case Type value when condition -> ...` and compile for Java 21 |

When the compiler reports that a label is dominated, inspect all preceding labels. The key question is whether any value can still reach that label after the earlier labels have been evaluated.

## 9. Checklist before finalizing a pattern switch

- Distinguished between constant cases (specific values) and pattern cases (types or structures).
- Placed specific constants before broad patterns that could cover those constants.
- Placed narrow patterns before general patterns within the same type hierarchy.
- Placed guarded patterns before unguarded patterns of the same type.
- Used `when` to add conditions to patterns and referenced pattern variables only after they are bound.
- Determined explicitly whether the selector can be null and handled it with `case null` when needed.
- Ensured switch expressions have enough branches to be exhaustive.
- For switch statements with pattern labels or `case null`, ensured the enhanced switch statement is also exhaustive under Java 21.
- Used arrow labels so each branch has a clear execution scope.
- Compiled with Java 21 without enabling preview for pattern switch and `when` guards.

Combining constant cases and pattern cases allows `switch` to handle both special values and typed groups of objects effectively. By ordering labels by specificity, adding guards in the right places, and handling null explicitly, Java 21 code becomes easier to read, avoids unreachable branches, and clearly expresses every business case.
