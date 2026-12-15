# Observed Type of the Catch Parameter in Java Multi-catch

**Topic:** Java 7 — Multi-catch  
**Lesson:** Observed type of the catch parameter  
**Scope:** Type rules applied by the compiler to the exception variable in `catch (A | B ex)`, the difference from the actual runtime class, method accessibility, common interfaces, `instanceof`, `final`, and `precise rethrow`. All of this knowledge **still applies on modern JDKs**; the examples run on Java 17+.

Multi-catch is a Java 7 feature that lets you handle **multiple exception types in a single block** when they genuinely share the same handling policy:

```java
try {
    operation();
} catch (IOException | SQLException ex) {
    System.out.println(ex.getMessage());
}
```

This is an **illustrative snippet**, assuming `operation()` can throw both checked exceptions and the classes are imported. The key question is not only “which errors are caught?” but **“inside the catch body, what type does the compiler view `ex` as having?”**

## 1. The static type of the catch parameter differs from the runtime type of the exception

Separate two concepts:

- **Static / declared type** of the parameter is the type the compiler uses to check assignments, method calls, member access, and overload resolution. For multi-catch, this type is the **least upper bound** (`lub`) of the listed exception types.
- **Runtime type** is the actual class of the object that was `throw`n, such as `IOException`, `FileNotFoundException`, or `SQLException`. Multi-catch **does not create a new exception object**, does not alter the cause or stack trace, and does not turn an `SQLException` into an `IOException` instance.

Example:

```java
catch (IOException | SQLException ex) {
    Exception general = ex; // Valid.
    // IOException onlyIo = ex; // Invalid.
    System.out.println(ex.getClass().getSimpleName());
}
```

This is **illustrative** code, not a complete Java class. The two exception types in these alternatives share the appropriate superclass `Exception`, so the compiler permits `Exception general = ex`; however, it cannot guarantee `ex` is an `IOException` on every execution.

**A common pitfall:** seeing a log line print `SQLException` does not make the compiler treat `ex` as `SQLException` on every line inside the `catch` body. The compiler must safeguard **both possibilities** of the multi-catch.

## 2. Exact formula: least upper bound (LUB)

According to the Java Language Specification (JLS §14.20), if a parameter is written as `catch (D1 | D2 | ... | Dn ex)`, then **the declared type of `ex` is `lub(D1, D2, ..., Dn)`**. For a single-type `catch (D ex)`, the declared type is `D`.

```text
    catch (D1 | D2 | ... | Dn ex)
             |
             v
  declared type = lub(D1, ..., Dn)
             |
             v
  compiler checks members, assignments,
  overloads, and expressions using ex
```

LUB does not mean “always pick `Exception`”, nor is it a general-purpose union type usable anywhere in the program. It is the result of analyzing the **class + interface hierarchy** of the listed types.

| Alternatives | Type observed by compiler in catch body | Reason |
| --- | --- | --- |
| `IOException \| SQLException` | `Exception` | The two classes have no common superclass more specific than `Exception`. |
| `ClassNotFoundException \| IllegalAccessException` | `ReflectiveOperationException` | Both exceptions inherit from `ReflectiveOperationException`. |
| Two different exceptions implementing `Retryable` | LUB can include the `Retryable` interface component | Methods of the shared interface can be called directly if Java can prove it. |

**Be precise when phrasing this:** LUB can be an *intersection type* containing interface information. Therefore, claiming “a multi-catch can only call methods of `Exception`” is **oversimplified and can be wrong**.

### 2.1. Diagram for the IOException and SQLException pair

```text
                 Throwable
                     |
                 Exception <-- observed at compile time in the example
                 /       \
         IOException   SQLException
              |
    FileNotFoundException
```

At runtime, the parameter still holds the actual object. For example, `ex.getClass()` can reveal the subclass, while the compiler selects overloads and validates methods based on the static type of `ex`.

### 2.2. Multi-catch does not create a general-purpose union type

This `|` symbol is syntax exclusively for **exception alternatives in a catch parameter**:

```java
// Wrong: declaring a variable with a union type:
// IOException | SQLException ex;

// Wrong: separating exceptions in throws with |:
// void work() throws IOException | SQLException { }

// Correct in a throws declaration:
// void work() throws IOException, SQLException { }
```

All lines above are commented out, so they are not a standalone program. Do not extrapolate the multi-catch union syntax to Java syntax for fields, local variables, or return types.

## 3. Complete example: static type determines overload resolution

Create the file `CatchObservedTypeDemo.java`:

```java
import java.io.IOException;
import java.sql.SQLException;

public class CatchObservedTypeDemo {
    static String describe(Exception ex) {
        return "overload=Exception";
    }

    static String describe(IOException ex) {
        return "overload=IOException";
    }

    static void process(boolean fileError) {
        try {
            if (fileError) {
                throw new IOException("file");
            }
            throw new SQLException("database", "42000");
        } catch (IOException | SQLException ex) {
            Exception general = ex;

            System.out.println(
                    "runtime=" + ex.getClass().getSimpleName());
            System.out.println(describe(ex));
            System.out.println("message=" + general.getMessage());

            if (ex instanceof SQLException sql) {
                System.out.println(
                        "sqlState=" + sql.getSQLState());
            }
        }
    }

    public static void main(String[] args) {
        process(true);
        process(false);
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 CatchObservedTypeDemo.java
java CatchObservedTypeDemo
```

**Exact stdout output:**

```text
runtime=IOException
overload=Exception
message=file
runtime=SQLException
overload=Exception
message=database
sqlState=42000
```

Point-by-point analysis:

1. `process(true)` creates a real `IOException`; `process(false)` creates a real `SQLException`. The `runtime=...` lines accurately reflect the **runtime type**.
2. Even though `describe(IOException)` exists, both calls to `describe(ex)` invoke **`describe(Exception)`**. **Overloading is resolved at compile time** using the static type of `ex`, which is `Exception` in this multi-catch.
3. `Exception general = ex` compiles and references **the same object**; assigning to a superclass does not strip the cause or stack trace.
4. `getMessage()` is available in the API inherited from `Throwable`, so it can be called on the common type.
5. `SQLException.getSQLState()` is **not** part of the `Exception` API. Only after `if (ex instanceof SQLException sql)` does Java 17 allow calling `sql.getSQLState()`, because the pattern variable `sql` is confirmed by the compiler to be `SQLException`.

The `instanceof SQLException sql` snippet uses **pattern matching for instanceof** (finalized in Java 16). It is appropriate when learning modern Java, though it was not part of the original Java 7 syntax.

### 3.1. Subtype members do not appear automatically

The following lines **are invalid if uncommented** inside `catch (IOException | SQLException ex)`:

```java
// IOException io = ex;          // ex could also be SQLException.
// ex.getSQLState();             // Exception does not have this method.
// SQLException sql = ex;        // ex could also be IOException.
```

These are **intentionally invalid commented lines**. When subtype-specific members are needed, use `instanceof` to narrow the type or split the `catch` clauses.

### 3.2. Distinguishing overload from override

The example choosing between `describe(Exception)` and `describe(IOException)` is **overloading**, evaluated by the static type of the argument expression. If an exception subclass **overrides an instance method**, Java still performs dynamic dispatch according to the runtime class when invoking that method through `ex`. Multi-catch does not disable object polymorphism.

## 4. When exceptions share a more specific superclass

`ClassNotFoundException` and `IllegalAccessException` both extend `ReflectiveOperationException`. In this case, their LUB is `ReflectiveOperationException`, which is more specific than `Exception`.

Create `CommonParentCatchDemo.java`:

```java
public class CommonParentCatchDemo {
    static void access(boolean missing)
            throws ClassNotFoundException, IllegalAccessException {
        if (missing) {
            throw new ClassNotFoundException("missing class");
        }
        throw new IllegalAccessException("private member");
    }

    static void run(boolean missing) {
        try {
            access(missing);
        } catch (ClassNotFoundException | IllegalAccessException ex) {
            ReflectiveOperationException common = ex;
            System.out.println(
                common.getClass().getSimpleName()
                + ":" + common.getMessage());
        }
    }

    public static void main(String[] args) {
        run(true);
        run(false);
    }
}
```

```bash
javac -encoding UTF-8 CommonParentCatchDemo.java
java CommonParentCatchDemo
```

```text
ClassNotFoundException:missing class
IllegalAccessException:private member
```

The line `ReflectiveOperationException common = ex;` proves that **the compiler knows the more specific parent type**. At runtime, `getClass().getSimpleName()` still returns the actual thrown class.

The types listed in a multi-catch must satisfy the validity rules for the catch block; they do not have to share a narrow superclass to be used, though the compiler permits calling only those members guaranteed by the LUB.

## 5. When exceptions share an interface

Java allows exceptions to implement an interface describing a shared business contract. The following example checks whether an error is suitable for retrying without knowing specifically which exception was thrown.

Create `SharedInterfaceCatchDemo.java`:

```java
public class SharedInterfaceCatchDemo {
    interface Retryable {
        boolean canRetry();
    }

    static final class InputProblem extends Exception
            implements Retryable {
        private static final long serialVersionUID = 1L;

        InputProblem(String message) {
            super(message);
        }

        @Override
        public boolean canRetry() {
            return true;
        }
    }

    static final class OutputProblem extends Exception
            implements Retryable {
        private static final long serialVersionUID = 1L;

        OutputProblem(String message) {
            super(message);
        }

        @Override
        public boolean canRetry() {
            return false;
        }
    }

    static void run(boolean input) {
        try {
            if (input) {
                throw new InputProblem("input");
            }
            throw new OutputProblem("output");
        } catch (InputProblem | OutputProblem ex) {
            System.out.println(
                ex.getMessage() + ":retry=" + ex.canRetry());
        }
    }

    public static void main(String[] args) {
        run(true);
        run(false);
    }
}
```

```bash
javac -encoding UTF-8 SharedInterfaceCatchDemo.java
java SharedInterfaceCatchDemo
```

```text
input:retry=true
output:retry=false
```

The `canRetry()` method exists only on `Retryable`, not on `Exception`. The line `ex.canRetry()` **still compiles** because both `InputProblem` and `OutputProblem` implement this interface and LUB inference preserves the shared contract.

**Takeaway:** the “observed type” can carry interface components, so it **does not necessarily contain only methods of the nearest superclass**. If you remove `implements Retryable` from one exception, the code above is no longer guaranteed to have `canRetry()` for every alternative; the compiler will reject the direct call.

This interface design should only be used when **there is genuinely a shared contract** between the two errors. Do not replace your entire exception-handling design with a proliferation of interfaces solely to make multi-catch shorter.

## 6. Narrowing the type when specialized handling is needed

If most work is shared but a few operations differ, there are three options:

| Pattern | Appropriate when | Limitation |
| --- | --- | --- |
| `catch (A \| B ex)` using common methods | Both errors share the same handling policy: logging, wrapping, mapping to one status | Specific methods are not automatically available on the LUB type. |
| `catch (A \| B ex)` + `instanceof` | Shared handling, with a few minor branches needing type-specific info | When there are many separate branches, the code becomes hard to read. |
| Separate `catch (A ex)` and `catch (B ex)` | Both errors need different retry, rollback, error reporting, or authorization | May have a small amount of shared code to extract into a helper to avoid duplication. |

Illustrative example:

```java
try {
    operation();
} catch (IOException | SQLException ex) {
    System.err.println(ex.getMessage());

    if (ex instanceof SQLException sql) {
        System.err.println("SQLState=" + sql.getSQLState());
    } else if (ex instanceof IOException io) {
        System.err.println("I/O=" + io.getMessage());
    }
}
```

This is an **illustrative snippet**, requiring `operation()` and appropriate imports. `instanceof` checks the **runtime class**, and the compiler gives the `sql`/`io` variables a narrowed type only inside the verified branch. Do not cast `(SQLException) ex` unconditionally in the body without checking, because the actual exception could be `IOException` and the cast would throw an unintended `ClassCastException`.

For operations that genuinely differ (such as SQL-specific rollback versus file-specific retry), prefer splitting into two `catch` clauses for a clearer contract.

## 7. Multi-catch parameter is implicitly final

The JLS specifies that a multi-catch parameter is **implicitly final**, even when the `final` keyword is not written. Therefore it cannot be reassigned:

```java
// Assuming inside catch (IOException | SQLException ex):
// ex = new IOException("changed"); // Compile error.
```

This is **intentionally invalid commented code**. The `final` modifier applies to the **variable reference** `ex`; it does not make the exception object immutable. Where permitted by the API, you can still call methods on the exception object or add suppressed exceptions; what is forbidden is reassigning the parameter variable.

Distinguish between:

- **Multi-catch:** the parameter is **implicitly final** and cannot be reassigned in the block.
- **Uni-catch `catch (Exception ex)`:** the parameter is **not implicitly final**; if not reassigned, it can be **effectively final**. This is a different rule from “implicitly final”, even though both help the compiler regulate certain situations.
- You may write `catch (final IOException | SQLException ex)` to express it explicitly, but multi-catch itself already prohibits reassignment, so adding `final` is not required to enforce that behavior.

## 8. Precise rethrow and what the compiler sees

Java 7 also introduced **precise rethrow**: when rethrowing an eligible `catch` parameter directly, the compiler analyzes which checked exceptions `try` can actually throw, instead of always forcing the method to declare an overly broad type.

This is **different** from the static type of the variable inside the catch body. For example, `catch (Exception ex)` lets the compiler treat `ex` as `Exception` for method calls, yet `throw ex` can be analyzed more precisely if `ex` is **effectively final**.

Create `PreciseRethrowDemo.java`:

```java
import java.io.IOException;
import java.sql.SQLException;

public class PreciseRethrowDemo {
    static void perform(int kind)
            throws IOException, SQLException {
        if (kind == 1) {
            throw new IOException("disk");
        }
        if (kind == 2) {
            throw new SQLException("db");
        }
    }

    static void viaMultiCatch(int kind)
            throws IOException, SQLException {
        try {
            perform(kind);
        } catch (IOException | SQLException ex) {
            System.out.println(
                "multi:" + ex.getClass().getSimpleName());
            throw ex;
        }
    }

    static void viaSingleCatch(int kind)
            throws IOException, SQLException {
        try {
            perform(kind);
        } catch (Exception ex) {
            System.out.println(
                "single:" + ex.getClass().getSimpleName());
            throw ex;
        }
    }

    public static void main(String[] args) {
        try {
            viaMultiCatch(1);
        } catch (IOException | SQLException ex) {
            System.out.println("caller:" + ex.getMessage());
        }

        try {
            viaSingleCatch(2);
        } catch (IOException | SQLException ex) {
            System.out.println("caller:" + ex.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 PreciseRethrowDemo.java
java PreciseRethrowDemo
```

```text
multi:IOException
caller:disk
single:SQLException
caller:db
```

**Notes on the two methods:**

- `viaMultiCatch` catches two checked exceptions and parameter `ex` is implicitly final. `throw ex;` is allowed, and the signature remains `throws IOException, SQLException`.
- `viaSingleCatch` catches the broad type `Exception` but **does not reassign `ex`**, so the parameter is effectively final. The compiler knows `perform` can only throw `IOException` or `SQLException`; thus the method can still accurately declare just those two types, **without having to widen to `throws Exception`**.
- If you add a reassignment to the parameter of a **uni-catch**, the effectively final condition is lost and the analysis of `throw ex` may require a wider `throws` type. Multi-catch disallows reassignment from the start.

This mechanism helps keep checked-exception contracts tight without catching and converting everything into `Exception`. It **does not** turn every expression `ex` inside the catch body into `IOException` or `SQLException`.

**Do not use casts to force a throws contract:** `throw (IOException) ex;` will fail if the actual exception is `SQLException`. When translating an error into a business exception type, wrap it properly and **preserve the cause**, such as `new IllegalStateException("operation failed", ex)` if application policy permits.

## 9. Syntax restrictions to remember

### 9.1. Cannot use two alternatives with a subtype/supertype relationship

The following lines will not compile if uncommented:

```java
// FileNotFoundException is a subtype of IOException:
// catch (FileNotFoundException | IOException ex) { }

// SQLException is a subtype of Exception:
// catch (SQLException | Exception ex) { }
```

When a child type is already covered by a parent type, Java **forbids** placing both in the same multi-catch union. If different policies are required, split into two `catch` clauses and catch the **specific type first**, followed by the parent type.

### 9.2. Checked exceptions must have a throwable path

For checked exceptions, the compiler checks whether the `try` block can produce the caught exception type according to reachability/exception analysis rules. If the `try` block only calls an API with `throws IOException` and has no possibility of `SQLException`, writing `catch (IOException | SQLException ex)` can cause an error because `SQLException` is never thrown in that context.

This is why the runnable examples actively create paths throwing both exceptions. Do not list every exception type in the program inside `catch` “just to be thorough”; catch only the types that the `try` block can genuinely throw.

### 9.3. Do not use `var` as the exception parameter

`catch (var ex)` is not valid Java syntax. Multi-catch requires **class types of `Throwable` or its subtypes** separated by `|`; you cannot use a generic type variable `T extends Exception` directly as an exception parameter.

### 9.4. `catch` does not substitute for a handling policy

A syntactically valid pair of exceptions **does not mean** they share the same business meaning. If a file error requires a retry while a database error requires a rollback or rejecting the request, separating the handlers is clearer. Multi-catch is a tool for consolidating **duplicate logic**, not a way to hide important differences.

## 10. Misconceptions about the observed type

| Misconception | Correct understanding |
| --- | --- |
| “`ex` is `IOException` when the first line throws IOException.” | The runtime object may be IOException; however, inside `catch(IOException \| SQLException ex)`, the compiler treats `ex` as the LUB of **both** alternatives. |
| “A multi-catch parameter always has type `Exception`.” | It can be `ReflectiveOperationException` or an LUB including a shared interface; it depends on the hierarchy. |
| “`ex.getClass()` lets you call specific methods right away.” | `getClass()` provides runtime info; calling specific members requires an appropriate static type, e.g., after `instanceof`. |
| “Overloading will pick `describe(IOException)` at runtime.” | Overloading is based on **static type**; dynamic dispatch applies only to an instance method already chosen for invocation. |
| “`A \| B` can be used to declare fields, variables, or `throws`.” | Here `\|` is multi-catch-only syntax; `throws` uses commas. |
| “You can reassign `ex` to change the handled error type.” | A multi-catch parameter is implicitly final; reassignment is blocked by the compiler. |
| “`catch(Exception ex) { throw ex; }` always requires `throws Exception`.” | Precise rethrow can preserve a narrower set of checked exceptions if compile-time conditions are met. |
| “Combining catches does not affect API call paths.” | Changing the static type can change which overload is selected; evaluate separate logic before combining. |
| “`instanceof` is mandatory syntax for every multi-catch.” | No; if using common methods and shared handling, it is unnecessary; narrow only when a subtype-specific API is truly needed. |

## 11. Code review checklist

When reading or modifying code containing multi-catch:

1. **Identify the two (or more) exception types** listed; verify there is no subtype/supertype pair.
2. **Find the LUB** using the class/interface hierarchy; test compiling an assignment to the common type if verification is needed.
3. **Check member access:** do methods called directly on `ex` exist on the common type? If not, split the catch or narrow the type validly.
4. **Review overloads:** which overloaded method will be selected from the static type of `ex`? Does the result match the business logic before combining catches?
5. **Check runtime types:** when branching by subclass is needed, use `instanceof`/pattern matching rather than relying on class name strings.
6. **Check parameter reassignment:** multi-catch is implicitly final. For uni-catch with rethrow, keep the parameter effectively final when precise rethrow is needed.
7. **Check `throws` contracts and causes:** when rethrowing or wrapping, preserve original information and avoid turning a checked exception into a secondary `ClassCastException`.
8. **Test every exception type:** trigger each type individually and verify outputs, execution branches, and error cases.
9. **Evaluate operational policy:** does combining catches genuinely reduce duplication without losing differences in retry, rollback, alerting, or logging?

In real error-handling code, log the **exception object** to preserve the cause/stack trace instead of printing only `getMessage()` or `getSimpleName()`. The small examples in this lesson print strings to check predictable behavior; they are not complete production logging patterns.

## 12. Hands-on exercises

**Exercise 1 — Predict overload resolution:** Run `CatchObservedTypeDemo`. Why is the result still `overload=Exception` when the runtime type is `IOException`? Try splitting into two `catch` blocks and compare the `describe(...)` calls.

**Exercise 2 — Determine the LUB:** Run `CommonParentCatchDemo`, try adding `ReflectiveOperationException r = ex;` and then try `ClassNotFoundException x = ex;`. Explain why the first assignment compiles while the second does not.

**Exercise 3 — Shared interface:** Run `SharedInterfaceCatchDemo`, try removing `implements Retryable` from `OutputProblem`, and recompile. Why is `ex.canRetry()` no longer guaranteed by the compiler for both alternatives?

**Exercise 4 — Narrowing the type:** In `CatchObservedTypeDemo`, use the `instanceof SQLException sql` branch to call `getSQLState()`. Write a version using two separate `catch` blocks and compare clarity.

**Exercise 5 — Precise rethrow:** Run `PreciseRethrowDemo`. Keep the `throws IOException, SQLException` signature on both methods. Try reassigning `ex` in the uni-catch and observe the impact on analyzing `throw ex;`; in the multi-catch, how does the compiler react?

**Exercise 6 — Handling decision:** An API reads a file and then writes data. Combine I/O and SQL errors only if they share the same handling; if one type needs a retry while the other must roll back, write two separate `catch` blocks. Verify that no exceptions are swallowed and the cause is preserved when wrapping.

## 13. Conclusion

- **The declared type in multi-catch is the LUB of the alternatives**, not the runtime type of a specific throw.
- **The runtime class remains intact**, yet the compiler evaluates the LUB for member access, assignments, and overloads.
- **LUB can preserve a common superclass or interface**, such as `ReflectiveOperationException` or `Retryable`; do not assume every case defaults to `Exception`.
- **Use `instanceof` or separate catches** when specialized methods are needed, rather than relying on unchecked casts.
- **Multi-catch parameters are implicitly final**, and precise rethrow rules help keep checked-exception contracts narrow where valid.
- **Multi-catch from Java 7 remains current**; new code on JDK 17+ can pair it with pattern matching for `instanceof` for clear, safe type narrowing.
- **Combine exceptions only when they share a handling policy**, preserve causes, and test every exception type.

## Official references

- [Java Language Specification, §14.20 — The try statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20): LUB, declared type of catch parameter, implicitly final, and alternative constraints.
- [Java Language Specification, §11.2.2 — Exception analysis](https://docs.oracle.com/javase/specs/jls/se21/html/jls-11.html#jls-11.2.2): analysis of throwable exceptions.
- [Dev.java — Catching and Handling Exceptions](https://dev.java/learn/catching-and-handling-exceptions/): modern multi-catch guide.
