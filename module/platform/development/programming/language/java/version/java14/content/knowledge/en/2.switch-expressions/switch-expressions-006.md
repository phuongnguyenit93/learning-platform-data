# The `default` Branch and Policy for Unexpected Values in `switch` Expressions (Java 14+)

> Goal: understand when `default` is required, choose appropriate behavior when unexpected values appear, and avoid hiding business logic bugs. `switch` expressions were standardized in Java 14 and remain standard syntax in modern Java releases.

## 1. What Does `default` Mean?

A `switch` **expression** produces a value (or terminates with an exception). Therefore, its branches must be **exhaustive**: the compiler must be able to prove that every possible value of the selector expression is handled.

- For `int`, `String`, and value domains that cannot be exhaustively enumerated with ordinary `case` labels, a catch-all branch—typically `default`—is required.
- `default` is selected only when no `case` branch matches; it does **not** automatically mean "ignore error" or "valid value."
- For an `enum`, if **all existing enum constants** are listed, a `switch` expression can be exhaustive without `default`.
- The `case ... ->` syntax does not fall through to the next branch (no fall-through); if multiple statements must execute before returning a result, use a `{ ... yield value; }` block.
- `default -> throw new ...` is valid: this branch terminates with an exception, so no dummy value needs to be returned.

Example missing the final branch on a string, which **does not compile**:

```java
String action = switch (command) {
    case "CREATE" -> "create";
    case "CANCEL" -> "cancel";
    // Compile error: switch expression does not cover all String values.
};
```

Adding an explicit policy makes the expression exhaustive:

```java
String action = switch (command) {
    case "CREATE" -> "create";
    case "CANCEL" -> "cancel";
    default -> throw new IllegalArgumentException("Unsupported command: " + command);
};
```

The snippets above illustrate expressions inside a method that has a `command` variable; a standalone runnable program is in section 3.

## 2. Choosing a Policy Based on Data Source and Business Impact

| Situation | Suggested `default` policy | Reason |
|---|---|---|
| External data used only for **display** (e.g., a new status from a partner) | Return a neutral label `UNKNOWN`/`OTHER`, optionally recording an event for monitoring | UI continues working without misinterpreting an unknown status |
| Input command with a fixed set of supported actions (`CREATE`, `CANCEL`) | `throw new IllegalArgumentException(...)` or return a valid API error result | Prevents executing unintended actions; errors accurately reflect unsupported input |
| An internal state considered impossible | `throw new IllegalStateException(...)` or an appropriate domain exception | Exposes invariant violations so the root cause can be fixed |
| Authorization decision or sensitive operation | **Deny by default** (`default -> false` / `DENY`) | New, unrecognized values must never accidentally grant access |
| Closed `enum` where every constant has distinct behavior | Typically **list all `case` labels and omit `default`** | Adding a new enum constant and recompiling prompts the compiler to flag missing handling |

Practical principles:

1. **Do not let a default value create a fake success path.** `default -> 0`, `default -> null`, or `default -> ""` often makes invalid data look like valid data. Use them only when those values are specified as valid outcomes.
2. **Distinguish invalid data from unknown-but-acceptable data.** For example, a partner status might display as "other", whereas payment or order-state transition commands must adhere strictly to an allowlist of actions.
3. **Errors need context.** When throwing an exception, include the domain/rejected value (after redacting sensitive data). At HTTP/API boundaries, map input errors to an appropriate response rather than letting raw exceptions act as business outcomes.
4. **Observe new values.** With an intentional fallback, count or log unknown codes at an appropriate level without exposing PII and without flooding logs. Otherwise, an "other" policy can mask silent protocol changes from partners.
5. **Normalize intentionally.** `switch` on `String` performs exact, case-sensitive matching; do not blindly `trim()` or change case unless the data contract allows it, as doing so may silently accept malformed input.

## 3. Complete, Runnable Java 17+ Example

Create the file `DefaultPolicyDemo.java` with the following content (also compatible with Java 14 `switch` expression syntax):

```java
public class DefaultPolicyDemo {
    enum Priority { LOW, MEDIUM, HIGH }

    // Enum domain fully covered: no default needed.
    static String priorityLabel(Priority priority) {
        return switch (priority) {
            case LOW -> "low";
            case MEDIUM -> "medium";
            case HIGH -> "high";
        };
    }

    // Display-only data: neutral fallback is acceptable.
    static String statusColor(String status) {
        if (status == null) return "gray";
        return switch (status) {
            case "READY" -> "green";
            case "WAITING" -> "yellow";
            default -> "gray";
        };
    }

    // Actionable command: reject unrecognized codes.
    static String commandRoute(String command) {
        if (command == null) {
            throw new IllegalArgumentException("command is required");
        }
        return switch (command) {
            case "CREATE" -> "/create";
            case "CANCEL" -> "/cancel";
            default -> throw new IllegalArgumentException(
                "Unsupported command: " + command);
        };
    }

    public static void main(String[] args) {
        System.out.println(priorityLabel(Priority.HIGH));
        System.out.println(statusColor("READY"));
        System.out.println(statusColor("UNRECOGNIZED"));
        System.out.println(commandRoute("CREATE"));

        try {
            System.out.println(commandRoute("REFUND"));
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

Compile and run (JDK 17 or newer):

```bash
javac -encoding UTF-8 DefaultPolicyDemo.java
java DefaultPolicyDemo
```

**Exact stdout:**

```text
high
green
gray
/create
Unsupported command: REFUND
```

The three choices in the same program are intentionally different: `Priority` is a closed domain requiring explicit handling; display color has a safe fallback; command routing rejects unknown values. There is no single `default` policy suitable for all situations.

## 4. `enum`: Why Should `default` Sometimes Be Omitted?

In `priorityLabel`, `LOW`, `MEDIUM`, and `HIGH` cover all of `Priority`, so the compiler accepts it without `default`. Suppose `URGENT` is later added to `Priority` and `priorityLabel` is **recompiled**: the switch lacks handling for `URGENT` and fails to compile, immediately highlighting the update needed.

If `default -> "unknown"` had been written from the start, this omission would be hidden and `URGENT` could silently receive the wrong label. When business requirements state that every enum constant must be handled individually, prefer this compiler check.

Note: when modules are compiled separately, previously compiled switch code can fail at **runtime** if an enum changes and the consuming module has not been recompiled. Do not rely on compiler-synthesized branches as a versioning strategy; synchronize and test whenever modifying an enum.

Conversely, if an `enum` intentionally defines "all other values belong to OTHER," then an explicit `default` remains appropriate. The deciding factor is the **business contract**, not a habit of always adding or always omitting `default`.

## 5. `default` Returning via `yield` or Throwing an Exception

When a branch contains multiple statements yet still returns a value, use `yield` inside a `-> { ... }` block. The following is an **illustrative method** that can be placed inside a class:

```java
static String externalState(String status) {
    if (status == null) return "UNKNOWN";
    return switch (status) {
        case "OK" -> "READY";
        default -> {
            System.err.println("Unknown external status: " + status);
            yield "UNKNOWN";
        }
    };
}
```

When rejection is the right choice, use `default -> throw new ...`; do not place `yield` after `throw` and do not use `break value` to return a switch expression result. The `case ... ->` style has the advantage of preventing accidental fall-through to the next case.

## 6. Commonly Misunderstood Cases

**`null` is not automatically caught by `default`.** In Java 14/JDK 17 `switch` expression syntax, passing `null` as a reference-type selector such as `String` or an `enum` causes `NullPointerException` before any `default` branch applies. Decide explicitly: reject with `Objects.requireNonNull` / an `if` check, or handle `null` separately if the data domain allows it. Since Java 21, `case null` can be used in supported `switch` forms, but that syntax **does not run on Java 14 or 17**.

**`default` does not catch exceptions from other cases.** If a branch calls a method and that method throws an error, `default` does not act like a `catch` block. Exception handling belongs to `try`/`catch` and the application's error policy.

**Syntactic exhaustiveness differs from business validity.** Having `default` makes a `switch` expression exhaustive under compiler rules, yet `default -> "SUCCESS"` for an unrecognized transaction code is still a serious logic bug.

**Choose the right exception for the context.** `IllegalArgumentException` is generally appropriate for invalid input parameters; `IllegalStateException` fits internal violations of expected state. In applications with custom domain error result types, use those types per the API contract.

**Avoid confusing with a `switch` statement.** In a traditional non-pattern `switch` statement, Java allows omitting `default` and silently skipping unmatched inputs. A `switch` expression must be exhaustive. Pattern-based `switch` statements in newer Java versions have their own exhaustiveness rules; do not extrapolate traditional statement rules to all new syntax.

## 7. Minimal Test Scenarios

| Input / change | Expected outcome |
|---|---|
| `commandRoute("CREATE")` | `"/create"` |
| `commandRoute("REFUND")` | `IllegalArgumentException`, indicating the unsupported code |
| `commandRoute(null)` | Input error with message `command is required`, not relying on an accidental NPE |
| `statusColor("READY")` | `"green"` |
| `statusColor("UNRECOGNIZED")` and `statusColor(null)` | `"gray"` because the **display policy** permits fallback |
| Add `URGENT` to enum `Priority`, then recompile | Compiler requires updating `priorityLabel` if the new constant is unhandled |
| Change format/casing of codes from an external system | Tests enforce the normalization contract rather than silently misconverting |

When testing real APIs, also verify client error responses, telemetry/logging of unknown values, no unauthorized privilege grants, and no unintended side-effect operations.

## 8. Checklist When Writing `default`

- Is a new value truly **unsupported**, an **invalid state**, or **displayable via fallback**?
- For commands or authorization, does the unknown branch **fail closed / reject safely**?
- Is `null` handled according to the input contract?
- For an `enum` where every constant requires dedicated handling, should `default` be omitted so the compiler flags enum extensions?
- Have valid values, unknown values, `null`, and adding a new enum value all been tested?
- Is any default value turning an error into fake success data?

## Official References

- Oracle, *Switch Expressions* (Java 14): https://docs.oracle.com/en/java/javase/14/language/switch-expressions.html
- Dev.java, *Branching with Switch Expressions*: https://dev.java/learn/branching-with-switch-expressions/
- Java Language Specification, switch and exhaustiveness rules in modern Java: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html
