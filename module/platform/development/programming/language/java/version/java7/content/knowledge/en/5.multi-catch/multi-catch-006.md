# Catch Ordering and Detecting Unreachable Clauses in Java (Multi-catch)

## Objective

A `try` block can be accompanied by multiple `catch` clauses, yet **Java does not automatically pick the most specific clause regardless of position**. When an exception occurs, the runtime proceeds in **top-to-bottom declaration order**, choosing the **first** `catch` clause that can accept the exception's runtime type. At the same time, the compiler checks for shadowed clauses and whether checked exceptions can actually be thrown by the `try` block.

Within Java 7, **multi-catch** is the syntax that groups multiple exception types in a single clause, such as `catch (IOException | SQLException ex)`. This syntax remains relevant in modern Java. When using it, you must examine both **inheritance relationships across `catch` clauses** and **relationships among types within the same `|` clause**.

After this lesson, you will:

- Read `catch` selection order at runtime accurately and distinguish it from compile-time error checks.
- Identify a clause completely shadowed by an earlier `catch`, such as `catch (Exception)` preceding `catch (IOException)`.
- Detect a `catch` for a **checked exception** that the `try` block cannot throw according to static analysis.
- Write valid multi-catch blocks with exception types that have no parent–child relationship; understand why the parameter is implicitly `final`.
- Recognize cases that **never execute in a specific scenario yet still compile validly**, avoiding false claims about reachability.
- Verify conclusions using `javac --release 17`, runnable Java examples, and current JLS rules.

**Version scope:** Multi-catch has existed since **Java 7** and remains supported. This lesson cites JLS Java SE 26 for rules that still apply, along with Java 17+ examples for verification. You do not need to run new applications on an outdated JDK 7 to learn this feature.

## 1. Fundamental rule: `catch` clauses are evaluated top to bottom

Consider this simple fragment, assuming `work()` can throw `FileNotFoundException` or `IOException`:

~~~java
try {
    work();
} catch (FileNotFoundException ex) {
    handleMissing(ex);
} catch (IOException ex) {
    handleOtherIo(ex);
}
~~~

**This is an illustrative snippet inside a method**; `work`, `handleMissing`, and `handleOtherIo` are application-defined.

If `work()` throws `FileNotFoundException`, the first clause handles it because its type is `FileNotFoundException`. If it throws another `IOException` that the first clause does not accept, the second clause handles it. An exception not caught by any clause propagates outward to search for an enclosing handler.

You can visualize a portion of the inheritance tree:

~~~text
Throwable
└── Exception
    ├── IOException
    │   └── FileNotFoundException
    ├── SQLException
    └── RuntimeException  (unchecked)
        └── IllegalArgumentException  (unchecked)
~~~

This is only a **partial** view of the Java exception hierarchy; other classes are omitted.

- `FileNotFoundException` is a subclass of `IOException`. `catch (IOException)` also catches `FileNotFoundException`.
- `IOException` and `SQLException` are two distinct branches under `Exception`; both are checked exceptions.
- `RuntimeException` and its subclasses such as `IllegalArgumentException` are unchecked exceptions. They **are still subject to clause ordering rules**.
- `catch (Exception)` can catch most exceptions applications normally handle, including checked exceptions and `RuntimeException`, but **does not catch `Error`s**, which sit on a different branch of `Throwable`.

**There is no mechanism to “inspect all clauses and pick the most specific subclass”.** Java selects the **first matching clause**. For that reason, declaration order is a meaningful part of the code.

Semantics reference: [JLS §14.20.1 — Execution of try-catch](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.20.1).

## 2. Ordering errors: a later clause is shadowed by an earlier one

### 2.1. Cases the compiler catches immediately

If `catch (IOException)` comes first, every `FileNotFoundException` is already caught by that clause. The trailing `catch (FileNotFoundException)` clause has no chance of ever receiving any exception of that type. This is a **compile error**:

~~~java
try {
    readFile();
} catch (IOException ex) {
    System.out.println("IO");
} catch (FileNotFoundException ex) { // ERROR: already caught by IOException
    System.out.println("not found");
}
~~~

This is an **intentionally non-compiling snippet**; `readFile()` simply stands in for an operation that may throw exceptions. The compiler does not need to run the program to see `FileNotFoundException <: IOException`.

How to fix it when you want separate handling for “file not found”:

~~~java
try {
    readFile();
} catch (FileNotFoundException ex) {
    System.out.println("not found");
} catch (IOException ex) {
    System.out.println("other IO");
}
~~~

If both exception types need the **exact same behavior**, you do not need to split them into two clauses. You can use just `catch (IOException ex)`, or when combining with another independent type, use a valid multi-catch.

**Principle:** For multiple `catch` clauses with an inheritance relationship, place the **specific type first and the general type second**. This applies to both checked and unchecked exceptions.

### 2.2. Two other common ordering mistakes

~~~java
try {
    perform();
} catch (Exception ex) {
    // General handling first
} catch (SQLException ex) {    // ERROR: Exception already catches SQLException
    // This clause can never be selected
}
~~~

~~~java
try {
    perform();
} catch (RuntimeException ex) {
    // Already catches RuntimeExceptions
} catch (IllegalArgumentException ex) { // ERROR: subclass of RuntimeException
    // This clause can never be selected
}
~~~

The two blocks above merely illustrate **wrong ordering** and are not standalone programs; `perform()` is a placeholder name. Do not assume unchecked exceptions are exempt from the rule against an earlier clause shadowing a later one.

### 2.3. Non-compiling program to reproduce the error message

Create the file `WrongCatchOrder.java`:

~~~java
import java.io.*;

public class WrongCatchOrder {
    public static void main(String[] args) {
        try {
            throw new FileNotFoundException();
        } catch (Exception e) {
            System.out.println("general");
        } catch (FileNotFoundException e) {
            System.out.println("specific");
        }
    }
}
~~~

Try compiling:

~~~bash
javac --release 17 WrongCatchOrder.java
~~~

**Expected outcome:** `javac` returns a failure exit code (producing no runnable program), because `FileNotFoundException` is already caught by the `Exception` clause above it. The exact English wording, line numbers, and formatting of the error message depend on the compiler, and there is no program stdout to inspect.

To fix it, reverse the two clauses if two distinct handling paths are truly needed, or delete the specific clause if there is only one shared policy. Changing code without altering business intent is the right fix.

## 3. Checked exception analysis: is there anything to catch?

An “unreachable clause” does not arise solely from **inheritance**. For **checked exceptions**, the compiler also analyzes which exceptions the `try` block **can throw statically**.

For example, `IOException` is a checked exception; a block that only prints a string has no operation known to throw `IOException`. Catching `IOException` here is a compile error:

~~~java
try {
    System.out.println("normal");
} catch (IOException ex) { // ERROR: try cannot throw IOException
    System.out.println("io");
}
~~~

This is an **intentionally invalid snippet**, assuming `java.io.IOException` is imported. The compiler does not treat a checked-exception `catch` as “just in case” when static analysis does not allow that exception to occur.

Standalone example `CheckedNotThrown.java`:

~~~java
import java.io.*;

public class CheckedNotThrown {
    public static void main(String[] args) {
        try {
            System.out.println("normal");
        } catch (IOException e) {
            System.out.println("io");
        }
    }
}
~~~

~~~bash
javac --release 17 CheckedNotThrown.java
~~~

**Expected outcome:** compile error, typically phrased as `IOException` is never thrown in the body of the corresponding `try` statement. There is no program stdout since compilation fails.

### 3.1. “Can be thrown” is a code-and-signature concept, not a per-run prediction

The compiler inspects `throw` statements, method/constructor calls, declared `throws` clauses, and resource closing in `try-with-resources`. It does not execute every logic branch to predict exact runtime inputs.

Suppose you have a method:

~~~java
static void load() throws IOException {
    // Current body does not throw IOException
}
~~~

This is an **illustrative method**. A caller invoking `load()` can write `catch (IOException)` because the **signature contract** declares the possibility of throwing that checked exception, even if the current run produces no error. When refactoring and changing a `throws` signature, review caller `catch` blocks because static analysis may change.

An easily overlooked case: the `try-with-resources` body itself throws nothing, yet the resource's `close()` can throw a checked exception. The compiler must account for exceptions from **automatic resource closing**.

### 3.2. Unchecked exceptions and general exceptions

Do not conclude that “if no `throw` statement is visible”, every `catch` is invalid.

- `catch (RuntimeException)` or `catch (IllegalArgumentException)` can be valid even when the compiler does not pinpoint where an unchecked exception is thrown.
- `catch (Exception)` (or a superclass of `Exception`) is allowed by the JLS in checked-exception analysis even when no specific checked exception is thrown; this is an exception in the static checking rules.
- However, **a later clause is still rejected** if an earlier clause already catches that type or a superclass of it. Ordering rules are not bypassed.

Do not add `catch (Exception)` or `catch (Throwable)` just to avoid a compile error. Choose exception types matching recoverability and the application layer's contract.

Reference: [JLS §11.2.1–§11.2.3 — Exception Analysis and Checking](https://docs.oracle.com/javase/specs/jls/se26/html/jls-11.html#jls-11.2.3).

## 4. Multi-catch: two levels of ordering and type checking

Since Java 7, the syntax:

~~~java
try {
    work();
} catch (IOException | SQLException ex) {
    report(ex);
}
~~~

means **the same handler** receives exceptions belonging to either type branch. This is an **illustrative snippet**; `work()` must be able to throw the relevant checked exceptions, and `report()` is application-defined. The benefit is avoiding duplicated code when handling is identical.

### 4.1. Alternatives in the same multi-catch cannot have a parent–child relationship

**Valid:** `IOException | SQLException` because neither class is a subclass of the other.

**Invalid:** `FileNotFoundException | IOException`, because `FileNotFoundException` is a subclass of `IOException`. Reversing it to `IOException | FileNotFoundException` is still wrong; swapping order around `|` does not solve the issue.

A similar error: `IllegalArgumentException | RuntimeException` (child–parent relationship).

Standalone example intentionally failing to compile, `BadMultiCatch.java`:

~~~java
import java.io.*;

public class BadMultiCatch {
    public static void main(String[] args) {
        try {
            throw new FileNotFoundException();
        } catch (FileNotFoundException | IOException e) {
            System.out.println("IO");
        }
    }
}
~~~

~~~bash
javac --release 17 BadMultiCatch.java
~~~

**Expected outcome:** compile error because the multi-catch alternatives are related by subclassing. The simplest way when shared handling is desired is `catch (IOException ex)`. If missing files require different handling, write two separate `catch` blocks with `FileNotFoundException` before `IOException`.

### 4.2. Multi-catch is still affected by preceding `catch` clauses

The following example is **valid** if the `try` block can throw the corresponding exceptions:

~~~java
try {
    work();
} catch (FileNotFoundException ex) {
    handleMissing(ex);
} catch (IOException | SQLException ex) {
    handleOther(ex);
}
~~~

`IOException` is a parent type of `FileNotFoundException`, but **the two types are not in the same union**: `FileNotFoundException` takes priority in the earlier clause; the later clause still handles other `IOException`s and `SQLException`.

Conversely, this snippet is **wrong**:

~~~java
try {
    work();
} catch (IOException ex) {
    handleIo(ex);
} catch (FileNotFoundException | SQLException ex) {
    handleOther(ex); // ERROR: FileNotFoundException alternative is already caught
}
~~~

The union `FileNotFoundException | SQLException` by itself has two types that are not subclasses of each other, **yet** one of its alternatives is completely shadowed by the preceding `catch (IOException)` clause. Java still reports an error; being able to receive `SQLException` does not “rescue” the shadowed alternative.

**Workflow when reviewing multi-catch:** check relationships between alternatives **within `|`**, and then check **each alternative** against all preceding `catch` clauses.

### 4.3. The multi-catch parameter is implicitly `final`

In `catch (IOException | SQLException ex)`, the variable `ex` **cannot be reassigned**. It has the closest usable common type for the alternatives, so only methods valid on the inferred type, such as `getMessage()` or `getClass()`, can be called. You cannot immediately call a `SQLException`-only method for all values of `ex`.

~~~java
catch (IOException | SQLException ex) {
    System.out.println(ex.getMessage());
    // ex = new IOException("replace"); // ERROR: multi-catch parameter is final
}
~~~

This is a **fragment inside a try-catch structure**, not a standalone program. If different policies are needed per exception type, using separate `catch` clauses is usually clearer. Do not use unchecked casts to bypass the compiler.

Current JLS: [§14.20 — The try statement](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.20). Original feature guide: [Oracle — Catching Multiple Exception Types](https://docs.oracle.com/javase/8/docs/technotes/guides/language/catch-multiple.html).

## 5. Java 17+ program: valid ordering and multi-catch coexisting

Create the file `CatchOrderDemo.java`:

~~~java
import java.io.*;
import java.sql.SQLException;

public class CatchOrderDemo {
    static void action(String mode) throws IOException, SQLException {
        switch (mode) {
            case "missing" -> throw new FileNotFoundException("missing.txt");
            case "io" -> throw new IOException("disk");
            case "sql" -> throw new SQLException("database");
            case "bad" -> throw new IllegalArgumentException("input");
            default -> System.out.println("ok");
        }
    }

    static void handle(String mode) {
        try {
            action(mode);
        } catch (FileNotFoundException ex) {
            System.out.println("missing-file");
        } catch (IOException | SQLException ex) {
            System.out.println("io-or-sql:" + ex.getClass().getSimpleName());
        } catch (IllegalArgumentException ex) {
            System.out.println("bad-input");
        }
    }

    public static void main(String[] args) {
        handle("missing");
        handle("io");
        handle("sql");
        handle("bad");
        handle("other");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 CatchOrderDemo.java
java CatchOrderDemo
~~~

Exact stdout:

~~~text
missing-file
io-or-sql:IOException
io-or-sql:SQLException
bad-input
ok
~~~

**Analysis:**

1. `FileNotFoundException` is an `IOException`, but the specific clause comes first, so `missing-file` is printed.
2. A plain `IOException` does not match the first clause; it reaches `catch (IOException | SQLException)` and prints the class name `IOException`.
3. `SQLException` matches the remaining alternative of the same multi-catch and prints `SQLException`.
4. `IllegalArgumentException` is an unchecked exception and goes to its dedicated `catch (IllegalArgumentException)` clause; the presence of preceding checked catches does not capture it.
5. For `"other"`, there is no exception; all `catch` clauses are skipped, and the `try` block prints `ok`.

The `switch ->` syntax was standardized in Java 14; this is a **Java 17+ program** illustrating `catch` ordering. **Multi-catch began in Java 7**, and using modern `switch` syntax is not a prerequisite for multi-catch to work.

## 6. Distinguishing compiler-rejected clauses from rarely executed clauses

The phrase “cannot run” easily leads to conflating two different claims:

| Scenario | Does it compile? | Reason |
| --- | --- | --- |
| `catch (IOException)` then `catch (FileNotFoundException)` | **No** | Later clause is shadowed by preceding parent type |
| `catch (Exception)` then `catch (SQLException)` | **No** | Every `SQLException` already enters the `Exception` clause |
| `catch (FileNotFoundException \| IOException)` | **No** | Two alternatives in the union have a child–parent relationship |
| `try` cannot throw checked `IOException` yet `catch (IOException)` | **No** | Checked exception check is not satisfied |
| Simple `try` with `catch (RuntimeException)` | **Yes** | Unchecked exceptions are not subject to the “must be throwable” check like checked ones |
| `try` throws no specific checked exception yet has `catch (Exception)` | **Yes**, if not shadowed by an earlier clause | JLS makes a special allowance for `Exception` or its supertypes |
| `try` throws exact `FileNotFoundException`, `catch (FileNotFoundException)` then `catch (IOException)` | **Can be valid**, compiler may warn | Static JLS checking does not reject every clause that appears unreachable in one specific scenario |

### 6.1. A subtle case: the compiler may accept a clause that receives no error in a concrete example

Consider:

~~~java
try {
    throw new FileNotFoundException();
} catch (FileNotFoundException ex) {
    System.out.println("specific");
} catch (IOException ex) {
    System.out.println("other IO");
}
~~~

This is an illustrative snippet where the exception classes are imported. In this exact example, the `throw` statement has the concrete static type `FileNotFoundException`, so it is caught by the first clause; the trailing `IOException` clause **receives no exception from that `throw` statement**. Nonetheless, the JLS specifies this pattern as **valid**, and compilers are encouraged to warn when all exception types the `try` is analyzed as throwing have already been caught.

This **does not contradict** ordering rules: `catch (IOException)` appearing **after** a subclass `FileNotFoundException` is not completely shadowed by a preceding parent-type clause. Simply having a `try` block with one current throw path does not mean every compiler must reject the general clause.

**Do not conflate three concepts:**

- **Error due to shadowing:** an earlier clause catches the same type or a superclass of a later clause's type → compile error.
- **Error due to unthrowable checked exception:** static exception analysis under JLS → compile error.
- **Rarely/never executed in the current state:** observation about a specific execution path; the compiler may still accept it. Use tests and logic review rather than relying on the compiler to reject every pointless clause.

Direct reference: [JLS §11.2.3, Example 11.2.3-1](https://docs.oracle.com/javase/specs/jls/se26/html/jls-11.html#jls-11.2.3).

### 6.2. When an API declares a general type, the compiler does not guess the exact subclass

A method declared `throws IOException` can throw `FileNotFoundException` or another `IOException` subtype at runtime. Even if the current implementation only throws one specific subtype, the caller must write logic conforming to the **`throws` contract**.

~~~java
static void read() throws IOException {
    throw new FileNotFoundException("file.txt");
}
~~~

In this illustrative example, the caller can write:

~~~java
try {
    read();
} catch (FileNotFoundException ex) {
    System.out.println("missing");
} catch (IOException ex) {
    System.out.println("other IO");
}
~~~

The compiler does not look inside the implementation for every call to assume `read()` always throws the same subclass. If the library code changes its implementation while keeping the `throws IOException` contract, the caller's catch ordering remains valid.

## 7. `try-with-resources`: exceptions can originate from `close()`

A `catch` clause for a checked exception **does not require statements inside the `try` body to throw the exception themselves**. When using `try-with-resources`, resource initialization and the automatic `close()` call also participate in exception analysis.

Create the file `CloseCatchDemo.java`:

~~~java
import java.io.IOException;

public class CloseCatchDemo {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() throws IOException {
            throw new IOException("close");
        }
    }

    public static void main(String[] args) {
        try (Resource r = new Resource()) {
            System.out.println("body");
        } catch (IOException ex) {
            System.out.println("caught:" + ex.getMessage());
        }
    }
}
~~~

~~~bash
javac --release 17 CloseCatchDemo.java
java CloseCatchDemo
~~~

Exact stdout:

~~~text
body
caught:close
~~~

The `try` body only prints `body`, yet upon exiting the resource scope, `close()` automatically throws `IOException`. Thus `catch (IOException)` **is valid and can execute**. This is why when evaluating a catch clause, you must inspect **resource initialization and closing**, not just lines inside the `try` body.

The example deliberately throws an error in `close()` to demonstrate the mechanism. In real applications, resources should close cleanly per contract and any error can be logged/propagated by policy; do not intentionally throw exceptions in `close()`.

## 8. An exception thrown from a `catch` does not go to the next `catch` of the same `try`

Sibling `catch` clauses **only handle exceptions from the corresponding `try` block**. When an executing `catch` throws a **new** exception, Java does not continue scanning the remaining `catch` clauses of that same `try`. The exception propagates up to an enclosing handler.

Create the file `CatchFromCatchDemo.java`:

~~~java
import java.io.IOException;

public class CatchFromCatchDemo {
    static void run() {
        try {
            throw new IOException("first");
        } catch (IOException ex) {
            throw new IllegalStateException("from-handler");
        } catch (IllegalStateException ex) {
            System.out.println("inner");
        }
    }

    public static void main(String[] args) {
        try {
            run();
        } catch (IllegalStateException ex) {
            System.out.println("outer:" + ex.getMessage());
        }
    }
}
~~~

~~~bash
javac --release 17 CatchFromCatchDemo.java
java CatchFromCatchDemo
~~~

Exact stdout:

~~~text
outer:from-handler
~~~

The `catch (IllegalStateException)` clause **inside `run()`** does not execute; the **outer** `catch` clause in `main()` receives the new error. Even though the inner clause cannot be triggered by the current code, it **still compiles** because it is an unchecked exception not shadowed by a preceding clause's type hierarchy. This example clearly distinguishes “compiles validly” from “is reachable in actual execution flow”.

If you need to translate a low-level error into a higher-level error, wrap the cause so information is not lost, e.g., `new IllegalStateException("Cannot load", ex)`. The caller layer or global handler is responsible for deciding whether to report or recover.

## 9. How to quickly audit a `catch` chain

When the IDE reports `exception ... has already been caught`, `alternatives ... cannot be related by subclassing`, or `exception ... is never thrown`, follow this sequence:

1. **Trace the inheritance tree** of each exception (based on the JDK API), distinguishing checked from unchecked.
2. **Read from top to bottom:** in a later clause, is any type already shadowed by an earlier `catch` or earlier alternative with the same type or a superclass? If so, place the specific clause first or remove the duplicate clause.
3. **Check each multi-catch:** all alternatives within the same `|` must have no ancestor–descendant relationship; each alternative must also be valid relative to preceding clauses.
4. **Analyze checked exceptions from `try`:** include `throw`, `throws` signatures of calls/constructors, resources, and `close()`, per static JLS rules. If the API cannot throw the caught checked exception, remove that clause or place the handling boundary at the right layer.
5. **Decide whether behavior should differ or be identical:** different → separate `catch` clauses ordered by specificity; identical → consider multi-catch with independent alternatives or catching a sufficiently narrow parent type.
6. **Check the no-exception case:** when `try` completes normally, all `catch` clauses are skipped.
7. **Check errors thrown inside a handler:** sibling `catch` clauses on the same `try` do not catch them; an enclosing handler or proper declaration/propagation is required.
8. **Compile at the target Java level** using `javac --release 17 ...` or whichever release the project actually supports. For compile errors, read the compiler diagnostics; for valid code, run tests for each intended exception type.

### Choosing handler breadth based on recoverability

- `catch (FileNotFoundException)` when a specific recovery exists, such as reporting a missing configuration file with a clear message.
- `catch (IOException | SQLException)` when **the handling policy is genuinely identical** and the caller has enough context to handle it at the same layer.
- `catch (Exception)` at a boundary responsible for error orchestration (such as a UI layer or global handler) if intended by design. Avoid mechanically catching broadly in a way that turns programming bugs into false successes or swallows errors.
- Do not use `catch (Throwable)` to sweep up routine application errors; it also includes `Error` and can mask critical failures from which the application cannot recover.

**Note:** Do not lump every checked exception into `|` merely because they all extend `Exception`. Beyond type relationships, the compiler also requires the `try` block to be capable of throwing those checked exception types under static analysis.

## 10. Self-check questions

**1.** Are `catch (IOException)` followed by `catch (FileNotFoundException)` valid?  
**Answer:** No. The preceding `IOException` clause catches the child type `FileNotFoundException`, shadowing the trailing clause.

**2.** Is reversing to `catch (FileNotFoundException)` followed by `catch (IOException)` always invalid if `try` currently only has `throw new FileNotFoundException()`?  
**Answer:** No. The JLS permits this case, and the compiler may emit a warning. The trailing `IOException` clause does not receive an exception from that exact `throw`, yet it is not shadowed by an earlier parent-type clause.

**3.** Is `catch (IOException | FileNotFoundException ex)` valid if placed in the right position?  
**Answer:** No. The two alternatives in the same union have a child–parent relationship; changing the order around `|` does not fix it.

**4.** Is `catch (IOException | SQLException ex)` valid if the `try` block can throw both?  
**Answer:** Yes. They are two checked exceptions with no inheritance relationship with each other; the same handler processes them.

**5.** If no call inside the body of a `try-with-resources` declares `throws IOException`, is `catch (IOException)` guaranteed to be invalid?  
**Answer:** No. Resource initialization and `close()` can throw checked exceptions; those must also be considered.

**6.** If `catch (IOException ex)` throws `IllegalStateException`, does a following `catch (IllegalStateException)` on the same `try` catch that new error?  
**Answer:** No. The new error propagates to an enclosing handler; sibling clauses do not catch exceptions thrown from one another.

**7.** Why can `catch (RuntimeException)` compile even when the `try` block has no `throw new RuntimeException()` line?  
**Answer:** Because it is an unchecked exception; the “checked exception throwable from try” check does not apply in the same way. However, the rule against an earlier clause shadowing a later clause still applies.

## Official documentation

- [Java Language Specification, Java SE 26 — §14.20 The try statement](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.20): definitions of uni-catch, multi-catch, subtype restrictions, and final parameters.
- [JLS Java SE 26 — §14.20.1 Execution of try-catch](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.20.1): selecting the first type-compatible handler at runtime.
- [JLS Java SE 26 — §11.2.3 Exception Checking](https://docs.oracle.com/javase/specs/jls/se26/html/jls-11.html#jls-11.2.3): compile-time checking for checked exceptions, shadowed clauses, and cases where the compiler may warn.
- [JLS Java SE 26 — §11.2.2 Exception Analysis of Statements](https://docs.oracle.com/javase/specs/jls/se26/html/jls-11.html#jls-11.2.2): computing throwable exceptions, including resource initialization and closing.
- [Oracle Dev.java — Catching and Handling Exceptions](https://dev.java/learn/catching-and-handling-exceptions/): guide to multi-catch, alternative restrictions, and implicitly final parameters.
- [Oracle — Catching Multiple Exception Types and Rethrowing Exceptions](https://docs.oracle.com/javase/8/docs/technotes/guides/language/catch-multiple.html): historical explanation of the feature from Java SE 7. Use to verify introduction milestone; use the current JLS for rules applying today.

**Remember:** `catch` clauses are chosen **in top-to-bottom order**. A clause can be invalid because it is **already shadowed by an earlier clause**, because **a union contains parent–child types**, or because **a checked exception does not match static analysis of `try`**. Do not confuse a compile-time error with a valid clause that simply is not triggered on the current run.
