# Combining Exception Types with `|` in Multi-catch (Java 7+)

> **Focus:** The `catch (A | B exception)` syntax, the meaning of `|`, the rules checked by the compiler, the type of the exception variable, and proper usage in modern Java code. This feature was introduced in Java 7 and remains valid and useful on Java 17, 21, and newer JDKs. This lesson avoids deprecated APIs; standalone examples are designed for JDK 17+.

## 1. Why does Java allow combining exception types?

A `try` block can cause multiple types of exceptions. Sometimes, even though the technical root causes differ, the calling layer needs to react **the same way** to several error types. Writing identical `catch` clauses duplicates logic, making them prone to drift when modified.

Before combining, you might see:

```java
try {
    // Parse input data.
} catch (NumberFormatException error) {
    return "INVALID_INPUT";
} catch (DateTimeParseException error) {
    return "INVALID_INPUT";
}
```

With the same data-rejection policy:

```java
try {
    // Parse input data.
} catch (NumberFormatException | DateTimeParseException error) {
    return "INVALID_INPUT";
}
```

These two snippets are **illustrations placed inside a method returning `String`**, requiring a real `try` block and appropriate operations. `DateTimeParseException` lives in `java.time.format` (a Java 8 API); using it inside Java 7 multi-catch syntax is completely normal on modern JDKs.

Key takeaway: **the `|` symbol lets you list multiple exception types in a single `catch` declaration**. When one of those types is thrown from the `try` block, the same `catch` body is executed. This symbol does not handle errors by itself, does not turn the classes into a new class, and does not discard the original exception.

## 2. Exact syntax

General structure:

```java
try {
    riskyOperation();
} catch (FirstException | SecondException error) {
    handle(error);
}
```

This is **syntax illustration code**: the exception classes and the `riskyOperation`/`handle` methods must be replaced with actual application components.

| Component | Meaning |
| --- | --- |
| `try` | Scope containing operations that may throw exceptions |
| `FirstException`, `SecondException` | Exception types that require the same handling block |
| `\|` between types | Separator for *alternatives* in a `catch` declaration |
| `error` | **One** catch parameter variable, referencing **the exception object that occurred** |
| `catch` body | Runs when the exception matches any alternative |
| Subsequent `catch` blocks | Can handle other error types following reachability/ordering rules |

### 2.1. `|` is not `||`

In `catch (A | B e)`, `|` is a grammatical delimiter separating types. It is not evaluated as a bitwise OR operation and is not a boolean expression.

Writing `catch (IOException || SQLException e)` is **a syntax error**. `||` is used for boolean expressions like `if (ready || retryAllowed)`, not between exception class names.

### 2.2. More than two types can be combined

It is not limited to two alternatives:

```java
catch (IOException | SQLException | ParseException error) {
    reportFailure(error);
}
```

This is an **illustrative snippet**, with an application-defined `reportFailure` and a `try` block capable of throwing those three checked exceptions. Required imports:

```java
import java.io.IOException;
import java.sql.SQLException;
import java.text.ParseException;
```

These three exceptions do not inherit from one another. Being able to combine them syntactically **does not mean you should combine them**: combine only if the three error types share the same handling policy in the context at hand.

### 2.3. One error object, handled once

When `SQLException` occurs, Java selects the `catch (IOException | SQLException e)` block, and the variable `e` references that exact `SQLException` object. If `IOException` occurs, `e` references the `IOException` object. Two blocks do not run in sequence, no composite exception is created, and neither `getCause()` nor the stack trace is altered merely by using `|`.

## 3. Runnable example: combining two parse errors

This example processes records formatted as `yyyy-MM-dd,quantity`. Both an invalid date and a non-numeric quantity share the `INVALID` policy.

Save as `PipeParseDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeParseException;

public class PipeParseDemo {
    static String parse(String raw) {
        String[] fields = raw.split(",", -1);
        if (fields.length != 2) {
            return "INVALID";
        }

        try {
            LocalDate date = LocalDate.parse(fields[0]);
            int quantity = Integer.parseInt(fields[1]);

            if (quantity < 0) {
                return "INVALID";
            }
            return "OK " + date + " " + quantity;
        } catch (DateTimeParseException | NumberFormatException error) {
            return "INVALID";
        }
    }

    public static void main(String[] args) {
        System.out.println(parse("2026-11-04,3"));
        System.out.println(parse("wrong,3"));
        System.out.println(parse("2026-11-04,abc"));
        System.out.println(parse("2026-11-04,-1"));
    }
}
```

Compile/run on JDK 17+:

```bash
javac -encoding UTF-8 --release 17 PipeParseDemo.java
java PipeParseDemo
```

Stdout:

```text
OK 2026-11-04 3
INVALID
INVALID
INVALID
```

**Trace of each path:**

1. `2026-11-04,3`: date and number parse successfully; `catch` is not entered.
2. `wrong,3`: `LocalDate.parse` throws `DateTimeParseException`; the multi-catch block runs.
3. `2026-11-04,abc`: `Integer.parseInt` throws `NumberFormatException`, also entering the **same** catch block.
4. `2026-11-04,-1`: the number parses validly but violates `quantity < 0`; the method returns `INVALID` via a normal conditional without deliberately throwing an exception.

Passing `raw == null` causes `NullPointerException` at `split` outside `try`; this example intentionally avoids turning an invalid API call bug into a parse error. If the API needs to accept null, add an explicit input check per its contract.

**Versioning:** `catch (A | B e)` was introduced in Java 7. `LocalDate` and `DateTimeParseException` appeared in Java 8. This is a modern example using a Java 7 feature, not a claim that every API in the example existed in Java 7.

## 4. Mandatory rule: alternatives must not inherit from one another

The most important rule of multi-catch is that **no alternative may be a subtype of another alternative** in the same list.

Examples that **fail to compile**:

```java
// FileNotFoundException extends IOException:
catch (FileNotFoundException | IOException error) {
    report(error);
}

// NumberFormatException extends IllegalArgumentException:
catch (NumberFormatException | IllegalArgumentException error) {
    report(error);
}
```

The snippets above only illustrate errors; `report` is a hypothetical helper. Reason: the parent type already encompasses the child type, so placing both in the alternatives list is redundant and prohibited by the Java Language Specification.

If you want to **handle the entire `IOException` family identically**, use a single parent-type catch:

```java
catch (IOException error) {
    report(error);
}
```

If you want to **handle `FileNotFoundException` separately**, and then catch remaining `IOException`s, write two catches in specific → general order:

```java
catch (FileNotFoundException error) {
    reportMissingFile(error);
} catch (IOException error) {
    reportOtherIoFailure(error);
}
```

These snippets must follow a `try` block capable of throwing the corresponding exceptions. **Do not reverse the order:** placing `catch (IOException)` first catches `FileNotFoundException` as well, making the subsequent child catch unreachable and causing a compile error.

### 4.1. Sharing a parent does not mean being parent–child of each other

`SocketTimeoutException` and `FileNotFoundException` are both subtypes of `IOException`, but neither subtype is a parent of the other. Therefore, with respect to type relationships, this combination:

```java
catch (SocketTimeoutException | FileNotFoundException error) {
    // Handle together when intentional.
}
```

can be valid if `try` can actually throw those checked exceptions. Use this only when the application genuinely requires the same response. For instance, timeouts can often be retried, whereas file-not-found errors usually require correcting a path; if the policies differ, keep them separate even though the syntax permits combining them.

### 4.2. There is no “exception negation” operator in catch

Multi-catch can list the types to catch; there is no syntax like `catch (IOException | !FileNotFoundException e)` to automatically exclude a subtype. If you need subtype-specific policies, write the appropriate specific catch clauses and order them properly.

## 5. Checked exceptions and throwability within `try`

Java validates the alternatives **at compile time**. For checked exceptions such as `IOException`, `SQLException`, and `ParseException`:

- The `try` block must be capable of throwing a checked exception matching each alternative, according to the compiler's static analysis.
- If you include a checked exception that cannot be thrown from the `try` block, the compiler may report an error such as *exception is never thrown in body of corresponding try statement*.
- For unchecked exceptions (`RuntimeException` and its subtypes), they do not have to be declared in `throws`, though they must still obey the alternative and catch-ordering rules.

This example **intentionally fails to compile**:

```java
try {
    throw new IOException("file error");
} catch (IOException | SQLException error) {
    System.out.println(error.getMessage());
}
```

If the `try` block has no operation capable of throwing `SQLException`, that checked alternative is redundant and invalid under compile-time checking.

This does not mean an exception must necessarily be thrown **on every run**. It only requires that the code flow or called methods have the potential to throw that checked exception type. This is a static analysis of the language, not an outcome dependent on specific runtime data.

## 6. Runnable example: `IOException | SQLException`

Two common checked exceptions at the data-import layer are `IOException` and `SQLException`. The following program simulates three predictable scenarios, letting you observe that multi-catch does not erase the original exception type.

Save as `CheckedAlternativesDemo.java`:

```java
import java.io.IOException;
import java.sql.SQLException;

public class CheckedAlternativesDemo {
    static void run(int scenario) throws IOException, SQLException {
        if (scenario == 1) {
            throw new IOException("disk");
        }
        if (scenario == 2) {
            throw new SQLException("db");
        }
    }

    public static void main(String[] args) {
        for (int scenario = 0; scenario < 3; scenario++) {
            try {
                run(scenario);
                System.out.println("case " + scenario + ": OK");
            } catch (IOException | SQLException error) {
                System.out.println(
                    "case " + scenario + ": "
                    + error.getClass().getSimpleName()
                    + ", " + error.getMessage()
                );
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 CheckedAlternativesDemo.java
java CheckedAlternativesDemo
```

Stdout:

```text
case 0: OK
case 1: IOException, disk
case 2: SQLException, db
```

**What this example confirms:**

- `run` declares that it can throw both checked exceptions, so both alternatives are accepted by the compiler.
- When the error is `IOException`, `error.getClass().getSimpleName()` still returns `IOException`.
- When the error is `SQLException`, `SQLException` is still identified. Java does not replace the two types with a synthetic class named `IOException|SQLException`.
- Both share the `getMessage()` method, so the catch block compiles and prints accurately.

In real projects, place `IOException` and `SQLException` in a single catch only when the handling policy at that layer is identical. Lower-level diagnostics can still distinguish the root causes through class, cause, and stack trace.

## 7. The type of the `error` variable in multi-catch

A common misconception is thinking `error` can automatically invoke every method of all alternatives. **False.**

In type checking, Java determines a **suitable common type** from the alternatives, following the rules of generics/type inference and *least upper bound*. The variable `error` is **a single parameter variable**. Operations inside the catch body must be valid for that common static type.

Example:

```java
catch (IOException | SQLException error) {
    String message = error.getMessage();  // Valid: Throwable has getMessage
    Throwable cause = error.getCause();   // Valid: Throwable has getCause
}
```

Clauses may need methods present only on a subtype. A case that **does not compile**:

```java
catch (IOException | SQLException error) {
    System.out.println(error.getSQLState());
    // ERROR: the common static type does not guarantee getSQLState().
}
```

`SQLException.getSQLState()` is a method specific to SQL exceptions. If you truly need to inspect `SQLState` to determine retries or error mapping, use a separate `catch (SQLException e)`. On newer JDKs, you can check the runtime type with `instanceof` before calling a specific method, but when the handling approaches already differ, **two separate catches usually express the intent more clearly**.

### 7.1. The variable in multi-catch is implicitly final

Java prohibits reassigning the `error` variable of a multi-catch:

```java
catch (IOException | SQLException error) {
    error = new IOException("other"); // ERROR: cannot be reassigned
}
```

That is an **intentional** compile-time error. If you want to create an exception at the business layer, instantiate a new object and preserve the original cause:

```java
catch (IOException | SQLException error) {
    throw new ImportFailureException("Unable to import data", error);
}
```

This snippet uses a hypothetical application-defined `ImportFailureException` class with a `(String, Throwable)` constructor. Do not reassign the catch variable to “swap” the exception; passing the original cause to the constructor preserves information for tracing.

## 8. Multi-catch and rethrowing exceptions

Catching an exception **does not require swallowing or replacing it**. If the current layer only adds information and then rethrows, the exact same original error object can continue propagating to the caller. Java 7 also added *precise rethrow*: the compiler can infer the specific checked exceptions arising from the `try` block when the catch variable is not reassigned.

Save as `RethrowAlternativesDemo.java`:

```java
import java.io.IOException;
import java.sql.SQLException;

public class RethrowAlternativesDemo {
    static void operation(int scenario) throws IOException, SQLException {
        try {
            if (scenario == 1) {
                throw new IOException("file failed");
            }
            if (scenario == 2) {
                throw new SQLException("sql failed");
            }
        } catch (IOException | SQLException error) {
            System.out.println("observed=" + error.getClass().getSimpleName());
            throw error;
        }
    }

    public static void main(String[] args) {
        for (int scenario = 1; scenario <= 3; scenario++) {
            try {
                operation(scenario);
                System.out.println("completed");
            } catch (IOException | SQLException error) {
                System.out.println("caller=" + error.getClass().getSimpleName());
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 RethrowAlternativesDemo.java
java RethrowAlternativesDemo
```

Stdout:

```text
observed=IOException
caller=IOException
observed=SQLException
caller=SQLException
completed
```

Here, a single catch handles both alternatives and uses `throw error` to propagate **the same object** to the caller. `throws IOException, SQLException` remains the checked-exception contract of `operation`. The code does not turn the error into a generic `Exception` just because two types sit next to `|`.

**Do not use `throw new RuntimeException(error)` solely to avoid declaring `throws`** if that does not match the system's exception contract. If exception translation is needed, name the domain-layer error type, preserve the cause, and consider the impact on callers and tests.

## 9. How do multi-catch, multiple separate catches, and a parent-type catch differ?

The following three forms can differ drastically in scope:

**Multiple separate catches:**

```java
catch (IOException error) {
    handleIo(error);
} catch (SQLException error) {
    handleSql(error);
}
```

Can attach different policies. The two hypothetical helpers accept their respective specialized types.

**One multi-catch:**

```java
catch (IOException | SQLException error) {
    handleSharedFailure(error);
}
```

Executes a shared policy for **the two listed types** (and their corresponding subtypes) if thrown from `try`. The helper must accept an appropriate common parameter type, such as `Throwable`.

**One broad parent-type catch:**

```java
catch (Exception error) {
    handleSharedFailure(error);
}
```

Catches a much wider set of exceptions, including types **not intended to be grouped**. It can mask programming errors and distort API-layer classification. Use a broad catch only when the scope of responsibility genuinely demands it, not as a shortcut to replace multi-catch.

These snippets are three **mutually exclusive alternatives** after a `try` block using hypothetical helpers; do not place all three consecutively in an order that makes later clauses unreachable.

**Key comparison:** `catch (IOException | SQLException e)` can catch subtypes of those two types, but does not by default catch `NumberFormatException` or `NullPointerException`. `catch (Exception e)` typically catches these runtime exceptions as well. Catch breadth is part of the behavioral contract.

## 10. Cases where you should not combine using `|`

Syntactic correctness is not enough to guarantee sound design.

### 10.1. Errors requiring different responses

Suppose:

```java
catch (NumberFormatException error) {
    return "INVALID_CONFIG";
} catch (IOException error) {
    return "FILE_UNAVAILABLE";
}
```

This is a snippet inside a method returning `String`. The two exception types have **no parent–child relationship**, so they could be listed in a multi-catch, yet they **should not** be if one error requires fixing configuration and the other requires checking the filesystem. Combining them loses meaningful status information for the caller.

Similarly, if `SQLException` needs to evaluate the SQL state to decide on retry while `IOException` needs to alert operations, keep the clauses separate. Multi-catch does not choose retry/backoff behavior on its own.

### 10.2. Only a few lines in common

Two catches calling the same logger does not mean their overall behavior is identical. You can extract logging into a helper while keeping `return`/`throw` and side effects separate:

```java
catch (IOException error) {
    recordError(error);
    return "STORAGE_ERROR";
} catch (NumberFormatException error) {
    recordError(error);
    return "BAD_INPUT";
}
```

This is an illustrative snippet; `recordError` is application-defined. The common part can be reused while the two outcomes remain distinct.

### 10.3. Catching overly general error types

`catch (RuntimeException | IOException e)` may be valid if `try` can throw `IOException`, but catching all of `RuntimeException` risks lumping programming bugs, invalid state, or bad input data into one bucket. Use the specific exceptions that the current layer **actually knows how to handle**.

### 10.4. Wanting only to exclude a single subtype

Do not use multi-catch to “catch every `IOException` except one subtype”. Instead, catch the subtype requiring special handling first, and then catch the parent type when needed. The policy is clearer and avoids inheritance errors.

## 11. Combining with try-with-resources without confusing responsibilities

Multi-catch and try-with-resources are both Java 7 features, yet they serve two distinct goals:

- `try-with-resources` manages the lifecycle of resources implementing `AutoCloseable`.
- `catch (A | B e)` decides which exception types share a single action when an error occurs.

Illustrative code:

```java
try (java.io.BufferedReader reader =
         java.nio.file.Files.newBufferedReader(path, java.nio.charset.StandardCharsets.UTF_8)) {
    int count = Integer.parseInt(reader.readLine());
    useCount(count);
} catch (java.io.IOException | NumberFormatException error) {
    reportInvalidInput(error);
}
```

This is a snippet inside a method where `Path path`, `useCount`, and `reportInvalidInput` are already defined. The `try` block can produce `IOException` when opening/reading/closing the file and `NumberFormatException` when parsing the number. Combine them only if requirements genuinely treat both as having the same handling outcome; if I/O and format errors must be distinguished, keep separate catches.

**An important detail:** if the `try` body throws an exception and `close()` also throws an exception, try-with-resources preserves the close error in `getSuppressed()` on the primary error. Multi-catch does not erase suppressed exceptions. When inspecting errors, preserve this information instead of swallowing it or replacing the exception without a cause.

## 12. Common syntax and reasoning mistakes

| Misconception or bad code | Reason | Correct approach |
| --- | --- | --- |
| `catch (A \|\| B e)` | `\|\|` is boolean OR, not a type separator | `catch (A \| B e)` |
| `catch (IOException \| FileNotFoundException e)` | Parent–child relationship | Catch `IOException`, or split the child clause first |
| `catch (NumberFormatException \| IllegalArgumentException e)` | `NumberFormatException` is a subtype of `IllegalArgumentException` | Choose the parent type or handle separately in proper order |
| `catch (IOException \| SQLException e)` when `try` cannot throw a SQL exception | Unreachable checked alternative | Remove the unused alternative or fix the `try` scope to match responsibility |
| `e.getSQLState()` in `IOException \| SQLException` catch | Variable `e` has a common static type | Keep a separate SQL catch if specific methods are needed |
| `e = new IOException(...)` in multi-catch | Variable `e` is implicitly final | Create a new exception and `throw` it when needed |
| Assuming `\|` creates a new class | The object retains its original class | Use `getClass()`/`getCause()` for diagnostics |
| Using `catch (Exception e)` instead of multi-catch | Catches too many unintended error types | List only the exceptions sharing the policy |
| Combining because two clauses share a single log line | Return result, retry, and rollback policies may differ | Compare full behavior |
| Skipping tests after refactoring | Could drop a branch needing separate handling | Test each exception type |

In the table, `A` and `B` are placeholder type names; replace them with concrete exception classes when writing actual Java source code.

## 13. Checklist when adding `|` to modern code

1. **Exception types:** which types can actually be thrown by calls in the `try` block?
2. **Policy:** do all of them share the same outcome, retry, rollback, and log/metric handling?
3. **Type relationships:** is any alternative a parent or child of another alternative?
4. **Checked exceptions:** can the compiler prove each checked alternative can be thrown?
5. **Catch variable:** does the handler body use only methods valid on the common static type?
6. **Causes:** does wrapping/rethrowing preserve the necessary cause and suppressed exceptions?
7. **Testing:** have you created test cases throwing each exception type to verify the shared policy?
8. **Versioning:** the `|` syntax works from Java 7; are supporting APIs from Java 8, 11, 17, etc. used consistently with the target version?

For a small change from two separate catches to a single catch with `|`, running the compiler and tests is the most direct check. Avoid “fixing compile errors” by broadly catching `Exception` or discarding the error's cause.

## 14. Practice exercises with solutions

**Exercise 1.** Distinguish `|` in `catch (IOException | SQLException e)` from `||` in `if (a || b)`.  
**Answer:** `|` in a catch separates *exception-type* alternatives; `||` is the boolean OR operator in conditional expressions.

**Exercise 2.** An actual runtime exception is `SQLException`, caught by `catch (IOException | SQLException e)`. What is the runtime class of `e`?  
**Answer:** Still `SQLException`, not a new combined type.

**Exercise 3.** Is `catch (IOException | FileNotFoundException e)` valid?  
**Answer:** No, because `FileNotFoundException` extends `IOException`.

**Exercise 4.** Is `catch (IOException | SQLException | ParseException e)` valid?  
**Answer:** It can be valid if the `try` block can throw all three checked exceptions, the types do not inherit from each other, and preceding clauses do not make them unreachable. From a business standpoint, combine them only when they require the same handling.

**Exercise 5.** Can the parameter `e` of a multi-catch be reassigned?  
**Answer:** No; it is implicitly final.

**Exercise 6.** Why doesn't `catch (IOException | SQLException e)` allow calling `e.getSQLState()` directly?  
**Answer:** Because the compiler checks against the common type; `IOException` lacks that method. Separate the SQL clause if specialized logic is needed.

**Exercise 7.** Run `PipeParseDemo` with an invalid date and an invalid quantity. Do both cases enter the same catch body?  
**Answer:** Yes. Only one exception is thrown per execution, and the single catch body matching the list of alternatives runs.

**Exercise 8.** Run `CheckedAlternativesDemo` with the three `scenario` values and observe `getClass().getSimpleName()`.  
**Answer:** `case 0` has no error; `case 1` is `IOException`; `case 2` is `SQLException`. Multi-catch does not alter the exception type.

**Exercise 9.** Suppose one clause needs a retry and the other needs permanent rejection. Should `|` be shared?  
**Answer:** No, because sharing catch syntax does not mean sharing a handling policy.

**Exercise 10.** Write a method whose `try` block calls two methods declared `throws IOException` and `throws SQLException`, respectively. Catch them with multi-catch, print `getClass().getSimpleName()`, then rethrow `e` or translate it into a domain exception with a cause. Verify the `throws` contract and the caller's reaction.

## 15. Official references

- [Java Language Specification 17 — §14.20, The `try` Statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20): syntax of catch alternatives, subtype rules, exception variable, and precise rethrow.
- [Java Language Specification 17 — §11.2, Compile-Time Checking of Exceptions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html#jls-11.2): checked exceptions and conditions under which they can be thrown.
- [Java Language Specification 17 — §4.10.4, Least Upper Bound](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.10.4): the common type used in type analysis.
- [Java SE 17 — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getMessage()`, `getCause()`, and `getSuppressed()`.

**Remember:** Write `catch (A | B e)` to **list independent exception types that can share a single action**; `|` is not `||`, does not create a new runtime exception type, and does not allow parent–child alternatives. In modern Java, continue using multi-catch with specific types, preserve the error's cause, and verify every handling path with tests.
