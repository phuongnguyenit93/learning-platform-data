# Identifying Catch Clauses with Identical Handling (Multi-catch)

> **Lesson from Java 7 – Multi-catch.** Java 7 introduced the `catch (A | B e)` syntax so multiple exception types can share a single handling block. The lasting value of this feature in modern Java is clearly expressing **when exceptions of different types share the same handling policy**, avoiding code duplication while preserving semantics, exception types, and diagnostic capability. The examples use Java 17+ and explicitly note APIs introduced after Java 7 where applicable.

## 1. The problem to solve: catch clauses with duplicate behavior

A `try` block can throw multiple kinds of exceptions. When handling each type individually, you can inadvertently repeat the exact same decision:

```java
try {
    // Read and parse input data.
} catch (NumberFormatException error) {
    return "INVALID_INPUT";
} catch (DateTimeParseException error) {
    return "INVALID_INPUT";
}
```

Both clauses have the same behavior: returning an invalid-input error code. If this is the **true contract of the validation layer**, they can be combined:

```java
try {
    // Read and parse input data.
} catch (NumberFormatException | DateTimeParseException error) {
    return "INVALID_INPUT";
}
```

The two blocks above are **illustrative snippets inside a method returning `String`**, not standalone Java programs. `NumberFormatException` has existed since early Java; `DateTimeParseException` belongs to `java.time` (Java 8). The `catch (A | B e)` syntax was introduced in Java 7 and remains fully valid in Java 17+.

**Core rule:** combine only when both exceptions require **the same handling policy** at the current layer. Multi-catch is not responsible for inferring on its own that two errors are equivalent; that judgment belongs to the application designer.

## 2. What counts as “identical handling”?

Two catch clauses are considered equivalent when, for **the same handling layer**, they produce the same decision and the same significant effects.

| Aspect to compare | Can combine when | Should keep separate when |
| --- | --- | --- |
| Error classification | Same error category at the current boundary | One error is caused by user input, the other by infrastructure |
| Outcome for caller | Same response, same status, or same domain error type | Different HTTP status codes, messages, or return contracts |
| Recovery | Same fallback, retry decision, and retry limit | Only one error requires retry/backoff |
| Transaction | Same rollback/compensation decision | One error requires rollback while the other can continue |
| Observability | Same severity, metric, and audit policy | One type requires a dedicated operational alert |
| Subtype information | No subtype-specific methods needed | Must read `SQLException.getSQLState()` or specific properties |
| Inheritance relationship | Alternatives are not subtypes of one another | One exception inherits from the other |

**Having identical lines of code is not enough.** Two clauses that both call `log.error(...)`, where one retries and the other returns a permanent failure, do not share the same policy. Conversely, two exceptions from different sources can be merged if at the current boundary they both represent an “invalid input record” and have the same handling.

### 2.1. Process for reviewing a catch chain

1. Read the entire `try` block and identify which calls can throw each exception type.
2. Read the **entire** body of each `catch` clause: are there any `return`, `throw`, retry, rollback, log/metric recording, or state mutations?
3. Compare the effects on the caller and the system. Do not compare just the literal lines of code.
4. Check the exception hierarchy: a parent–child pair cannot appear together in a multi-catch.
5. Confirm that the code inside the catch body only uses methods common to the combined error types.
6. Refactor into `catch (A | B e)` if valid, then run tests for **every error path**.

If any condition is not met, keep the clauses separate or extract only the common code into a helper.

## 3. Practical example: uniformly rejecting records with invalid data

Suppose we receive a `yyyy-MM-dd,quantity` string. A record is rejected when the date cannot be parsed or the quantity cannot be parsed. At this validation layer, both errors carry the meaning **invalid record**, so they can be combined.

Save as `RecordValidationDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeParseException;

public class RecordValidationDemo {
    static String validateRecord(String raw) {
        String[] parts = raw.split(",", -1);
        if (parts.length != 2) {
            return "REJECTED";
        }

        try {
            LocalDate day = LocalDate.parse(parts[0]);
            int quantity = Integer.parseInt(parts[1]);

            if (quantity < 0) {
                return "REJECTED";
            }
            return "ACCEPTED: " + day + " / " + quantity;
        } catch (DateTimeParseException | NumberFormatException error) {
            return "REJECTED";
        }
    }

    public static void main(String[] args) {
        System.out.println(validateRecord("2026-11-04,3"));
        System.out.println(validateRecord("not-a-date,3"));
        System.out.println(validateRecord("2026-11-04,oops"));
        System.out.println(validateRecord("2026-11-04,-2"));
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 --release 17 RecordValidationDemo.java
java RecordValidationDemo
```

Stdout:

```text
ACCEPTED: 2026-11-04 / 3
REJECTED
REJECTED
REJECTED
```

**Mechanism breakdown:**

- `LocalDate.parse` throws `DateTimeParseException` when the date string is invalid; `Integer.parseInt` throws `NumberFormatException` when the string is not a valid integer.
- These are two exception classes with **no parent–child relationship**, so `DateTimeParseException | NumberFormatException` is valid.
- Both return `REJECTED`. This is the specific policy of this example, not a rule that all parse errors must always be combined.
- Negative quantity is checked directly without throwing an exception to represent an expected business condition.
- `raw.split` is outside the `try` block; passing `null` still throws `NullPointerException`. Not catching that programming bug in the multi-catch is intentional.
- `LocalDate`/`DateTimeParseException` are Java 8 APIs, while the multi-catch declaration syntax was introduced in Java 7. This combination remains an appropriate style in modern projects.

If the application needs to return **per-field** errors such as `INVALID_DATE` and `INVALID_QUANTITY`, the policy has changed; in that case, catch them separately or represent more detailed error information.

## 4. Counterexample: two catches that cannot be combined from a business perspective

Reading a port from a configuration file has two error groups:

- `NumberFormatException`: the data was read, but its content does not represent an integer → invalid configuration.
- `IOException`: the file could not be read → filesystem or permission problem.

The two situations require different actions. If combined into a single generic error status, the caller loses the ability to distinguish **fixing configuration data** from **remediating the environment**.

Save as `ConfigPolicyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ConfigPolicyDemo {
    static String readPort(Path file) {
        try {
            String text = Files.readString(file, StandardCharsets.UTF_8);
            int port = Integer.parseInt(text.trim());

            if (port < 1 || port > 65535) {
                return "INVALID_CONFIG";
            }
            return "PORT=" + port;
        } catch (NumberFormatException error) {
            return "INVALID_CONFIG";
        } catch (IOException error) {
            return "UNAVAILABLE";
        }
    }

    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("port-config-", ".txt");
        try {
            Files.writeString(file, "8080", StandardCharsets.UTF_8);
            System.out.println(readPort(file));

            Files.writeString(file, "not-a-number", StandardCharsets.UTF_8);
            System.out.println(readPort(file));
        } finally {
            Files.deleteIfExists(file);
        }
        System.out.println(readPort(file));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ConfigPolicyDemo.java
java ConfigPolicyDemo
```

```text
PORT=8080
INVALID_CONFIG
UNAVAILABLE
```

`Files.readString` and `Files.writeString` were introduced in **Java 11**, built on the `Path`/`Files` foundation from Java 7. In the example, the temporary file is deleted in `finally`, and the final read goes through the `IOException` clause. The printed output does not depend on the temporary file name.

The pair `NumberFormatException | IOException` is **syntactically valid**, but multi-catch should not be used here because the outcomes differ. If an experimental task genuinely permits ignoring both a missing file and invalid data, that is a **new policy that must be confirmed**, not something inferred solely from the exception list.

## 5. Syntax rules for multi-catch in Java 7+

Syntax:

```java
try {
    // Operations that may throw multiple exception types.
} catch (FirstException | SecondException error) {
    // The same handling policy for every alternative.
}
```

The catch declaration uses **`|`**, not `||`. You can declare more than two alternatives as long as they are valid and the exception types **do not inherit from one another**.

### 5.1. Two sibling types: syntactically valid

```java
try {
    executeImport();
} catch (IOException | SQLException error) {
    reportImportFailure(error);
}
```

This is an **illustrative snippet**, assuming `executeImport` can throw both checked exceptions and `reportImportFailure` is already defined. `java.io.IOException` and `java.sql.SQLException` must be imported. These two types have no subtype relationship. However, they should only be combined when both file errors and SQL errors are handled identically at the data import boundary.

### 5.2. Two parent–child types: invalid

Example **intentionally not compiling**:

```java
// FileNotFoundException is a subtype of IOException:
catch (FileNotFoundException | IOException error) {
    // ERROR: alternatives inherit from each other.
}

// NumberFormatException is a subtype of IllegalArgumentException:
catch (NumberFormatException | IllegalArgumentException error) {
    // ERROR: alternatives inherit from each other.
}
```

If all `IOException`s share the same policy, a single parent-type catch suffices:

```java
catch (IOException error) {
    // Catches IOException and its subtypes, including FileNotFoundException.
}
```

If `FileNotFoundException` needs a separate response, place the specific clause before the general one:

```java
catch (FileNotFoundException error) {
    // Classify missing file.
} catch (IOException error) {
    // Other I/O errors.
}
```

These are illustrative catch fragments that must follow an appropriate `try` block. Placing `catch (IOException)` before `catch (FileNotFoundException)` makes the trailing subclass clause unreachable and causes a compile error.

**Takeaway from this step:** distinguish **policy equivalence** from **inheritance relationship**. When two subtypes share a parent and all subtypes in that group share the same policy, catching the parent type may make sense. If you only want to catch a few subtypes, you can use multi-catch among subtypes with **no parent–child relationship** to avoid catching unintended errors.

## 6. The exception variable in multi-catch and method access limits

With `catch (IOException | SQLException error)`, the compiler infers a **common type** for the variable `error`. Handling code inside can call methods available on that common type, such as `getMessage()`, `getCause()`, and `getSuppressed()` from `Throwable`.

You cannot directly call `error.getSQLState()` because that method belongs to `SQLException`, not `IOException`. If SQL state determines retry or error mapping, keep separate catch clauses to access the appropriate subtype.

**The multi-catch parameter is implicitly final:** it cannot be reassigned:

```java
catch (IOException | SQLException error) {
    error = new IOException("replacement"); // ERROR: cannot reassign
}
```

This is an intentional compile-time error, not code to run. If you want to create an application-layer error, throw a new exception and **preserve the cause**:

```java
catch (IOException | SQLException error) {
    throw new ImportFailureException("Import failed", error);
}
```

The second snippet assumes the application has `ImportFailureException(String, Throwable)`. If the same domain error is used for both causes under the caller's contract, using multi-catch avoids duplicating the translation. During debugging, `getCause()` on the new exception still points to the original error type.

## 7. Clauses with shared code but different behavior

Not every piece of duplication should be eliminated with multi-catch.

**Example A: same logging, different outcome.**

```java
catch (NumberFormatException error) {
    logFailure(error);
    return BAD_REQUEST;
} catch (IOException error) {
    logFailure(error);
    return SERVICE_UNAVAILABLE;
}
```

This is a snippet using application-defined helpers/status constants. Although both call `logFailure`, one error must return bad request while the other reports service unavailable. Keep the catches separate; calling a shared helper already resolves the logging duplication.

**Example B: same status, different side effect.**

```java
catch (SocketTimeoutException error) {
    scheduleRetry(error);
    return TEMPORARY_FAILURE;
} catch (AccessDeniedException error) {
    alertOperator(error);
    return TEMPORARY_FAILURE;
}
```

This is a snippet with hypothetical helpers/constants. The timeout branch requires a retry; the permission-denied branch requires alerting operations. Returning the same status is not enough to consider the two behaviors identical. `SocketTimeoutException` and `AccessDeniedException` both extend `IOException` without inheriting from each other; combining them is syntactically valid, yet doing so would lose a critical distinction.

**Example C: same outcome, same side effect.**

```java
catch (NumberFormatException error) {
    rejectedCount++;
    return false;
} catch (DateTimeParseException error) {
    rejectedCount++;
    return false;
}
```

If both genuinely mean “record rejected”, they can be replaced with:

```java
catch (NumberFormatException | DateTimeParseException error) {
    rejectedCount++;
    return false;
}
```

The two snippets in Example C belong inside a method returning `boolean`, with `rejectedCount` already declared. After refactoring, incrementing the counter exactly **once** per error remains unchanged. If the variable is shared across multiple threads, thread safety must be handled separately; multi-catch does not guarantee atomicity.

## 8. When to split try scopes instead of combining catches?

A method sometimes performs multiple phases: parsing input, opening a file, calling a database. If you wrap everything in one huge `try` block and `catch (Exception e)`, the handler may confuse internal code bugs with user input errors.

One solution is to place handling boundaries by responsibility:

```java
int quantity;
try {
    quantity = Integer.parseInt(rawQuantity);
} catch (NumberFormatException error) {
    throw new IllegalArgumentException("Invalid quantity", error);
}

// Proceed to file/database operations only after parsing succeeds.
```

This snippet belongs in a method with a `rawQuantity` variable and subsequent I/O statements. It separates user-data parsing errors from infrastructure errors that have a different policy.

If a `try` block opens resources (file streams, JDBC connections, readers, etc.), use `try-with-resources` where appropriate to close them. Multi-catch decides **which exception types to handle**, whereas try-with-resources solves **resource lifecycle**. Both mechanisms have existed since Java 7 and continue to be used in modern Java.

Do not collapse clauses into `catch (Exception error)` just to shorten code. An overly broad catch can mask programming errors such as `NullPointerException` or misclassify infrastructure failures as data errors.

## 9. Handling the original exception and error propagation

There are three common strategies, but combine catches only when the same strategy applies to every alternative:

1. **Meaningful fallback:** return a substitute value when both situations are permitted to use that fallback.
2. **Error result:** return a failure code/object according to the contract, such as `REJECTED` or `INVALID_INPUT`.
3. **Exception translation:** throw a new domain exception while preserving `cause` for traceability.

Translation example before combining:

```java
catch (IOException error) {
    throw new ImportException("Failed to import data", error);
} catch (SQLException error) {
    throw new ImportException("Failed to import data", error);
}
```

If all of the error types above require the same `ImportException`:

```java
catch (IOException | SQLException error) {
    throw new ImportException("Failed to import data", error);
}
```

This illustrates two alternative versions of a catch chain; `ImportException` is an application-defined class. **Do not omit `error` from the constructor** if tracing the original cause is needed.

Java 7 also introduced *precise rethrow*, allowing the compiler to infer a tighter set of checked exceptions when catching and rethrowing an unmodified exception variable. Even so, that does not replace policy decisions: the caller must still understand which errors can be propagated.

### 9.1. Logging and metrics

When combining two clauses, the log level and user-facing message may be identical, but the actual exception type should still be preserved for investigation. Do not log raw messages from untrusted input data into public channels; log/audit according to the system's data protection standards.

If two errors require **different severity levels or metric labels**, you can keep the catch clauses separate and call a shared helper. Do not turn every error into a single `"error"` string, as that destroys operational diagnostic value.

## 10. Testing a multi-catch refactoring

A refactoring is complete only after testing every error path, rather than running only the happy path:

- Deliberately trigger **exception A** and verify the response, propagated exception, retry, rollback, and side effects.
- Deliberately trigger **exception B** and verify the same properties.
- Verify that exceptions not in the catch list **are not accidentally swallowed**.
- Verify that cause preservation and resource closing work just as before.
- When refactoring from two separate catches to a single combined catch, compare observable behavior at the caller before and after.

The two programs above provide concrete verification tests: `RecordValidationDemo` demonstrates that both date and number errors produce `REJECTED`; `ConfigPolicyDemo` demonstrates that content errors and filesystem errors must take two different outcomes.

It is not necessary to test by matching log output line by line. Test what the contract specifies: error type/domain status, returned data, retry decisions, and essential side effects.

## 11. Common mistakes

| Common mistake | Consequence | How to fix |
| --- | --- | --- |
| Combining solely because both clauses log | Loses differences in retry/status/rollback | Compare the full policy |
| Using `catch (Exception e)` to replace all catches | Catches errors outside the current layer's responsibility | Catch only the error types you know how to handle |
| Writing `IOException \| FileNotFoundException` | Compile error due to parent–child relationship | Use the parent type if the policy is identical; separate the child catch first if different |
| Placing a parent catch before a child catch | The child clause becomes unreachable | Place the specific catch first |
| Calling subtype-specific methods on a multi-catch variable | No guarantee the method exists | Split clauses when specialized handling is required |
| Reassigning the `error` variable | The multi-catch variable is implicitly final | Create a new exception when translation is needed |
| Testing only the success case | Fails to detect altered error paths | Test every exception type combined |
| Swallowing all exceptions and returning success | Masks failures and breaks the contract | Return an explicit error or propagate the exception |
| Forgetting to preserve the original exception | Hard to diagnose root cause | Preserve `cause` when wrapping |
| Confusing `\|` with `\|\|` | Invalid catch declaration syntax | Use `catch (A \| B e)` |

## 12. Practice exercises with solutions

**Exercise 1.** Should these two clauses be combined?

```java
catch (NumberFormatException error) {
    return "INVALID";
} catch (DateTimeParseException error) {
    return "INVALID";
}
```

**Answer:** Yes, if both are data errors under the same validation contract. Use `catch (NumberFormatException | DateTimeParseException error)` and `return "INVALID";`.

**Exercise 2.** Both catches call `logFailure(error)` but return `BAD_REQUEST` and `SERVICE_UNAVAILABLE`, respectively.  
**Answer:** Keep two clauses because caller-facing behavior differs; the logging helper can already be shared.

**Exercise 3.** Can `catch (IOException | FileNotFoundException e)` be used?  
**Answer:** No. `FileNotFoundException` inherits from `IOException`. Use the parent-type catch if all `IOException`s share the same policy.

**Exercise 4.** When you need to read `SQLException.getSQLState()` specifically for SQL errors, should it be combined with `IOException`?  
**Answer:** Usually no. Handle `SQLException` separately to access its property and make accurate retry/mapping decisions.

**Exercise 5.** Can `error` be reassigned inside `catch (IOException | SQLException error)`?  
**Answer:** No. A multi-catch parameter is implicitly final. When a new domain exception is needed, instantiate another object and pass `error` as the cause.

**Exercise 6.** Two clauses return the same `FAILED`, but one schedules a retry while the other sends an alert.  
**Answer:** Do not combine them, because the side effects and recovery goals differ.

**Exercise 7 – Hands-on.** Write a function that accepts `yyyy-MM-dd,quantity`, combines both parse errors into `REJECTED`, and tests invalid dates and invalid numbers. Then change the requirement to return `INVALID_DATE` or `INVALID_QUANTITY` to identify when catches must be separated.

**Exercise 8 – Hands-on.** Write a function that reads a config file and parses a port. Design two policies: (a) a prototype import tool that allows ignoring both read errors and format errors; (b) a production server that distinguishes “corrupt config” from “unable to read file”. Explain why you combine or separate them.

**Exercise 9 – Hands-on.** Place `catch (FileNotFoundException)` and `catch (IOException)` in the proper order, then try reversing the order to read the compiler error. Explain based on the inheritance relationship.

## 13. Official references

- [Java Language Specification 17 — §14.20, The `try` Statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20): rules for catching exceptions, multiple alternatives, and exception variables.
- [Java Language Specification 17 — §11, Exceptions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html): checked exceptions and rules for error handling/propagation.
- [Oracle Java Tutorials — Catching and Handling Exceptions](https://docs.oracle.com/javase/tutorial/essential/exceptions/catch.html): overview of catch and multi-catch.

**Remember:** Combine `catch` clauses when multiple exception types genuinely require **the same outcome, the same recovery, and the same effects** at the layer under consideration. When policies differ, keep separate clauses; when types have a parent–child relationship, follow catch ordering and parent-type rules. Java 7 provided this tool, and these principles apply just as fully in modern Java.
