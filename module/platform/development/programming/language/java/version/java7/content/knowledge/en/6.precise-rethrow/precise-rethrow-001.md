# Analyzing Exceptions That Actually Arise from a `try` Block in Java: Precise Rethrow

## 1. Purpose and Scope of This Lesson

When handling an error in `catch`, a program sometimes needs to log it, add context, and then **rethrow that exact exception** so an upper calling layer can decide how to recover:

```java
try {
    performOperation();
} catch (Exception ex) {
    logFailure(ex);
    throw ex;
}
```

This is an **illustrative snippet placed inside a method**; `performOperation` and `logFailure` only represent application methods, not built-in Java APIs.

An important question: if the `try` block can only throw *checked exceptions* of type `IOException` and `SQLException`, why can a variable declared as `Exception ex` in `catch` still be rethrown while the method only needs `throws IOException, SQLException` instead of `throws Exception`?

Starting from **Java 7**, the language supports **precise rethrow** (rethrowing exceptions with more accurate type analysis): the compiler examines the *checked* exceptions that the `try` block **can throw according to the source code and method signatures**, and also checks which exceptions can reach the `catch`, in order to decide which exception types must be declared when executing `throw ex;`.

This feature **still applies in modern Java**. It relates directly to exception handling and compile-time type checking; it is neither a removed API nor a legacy technique.

> Distinguishing the word "actually": here it refers to the exception types that the compiler determines **can arise from the `try` block via static analysis**, **not** the list of exceptions that happened to appear in a single run, or only the exceptions that occurred by chance during test execution.

## 2. Foundation: Checked and Unchecked Exceptions

Java distinguishes:

| Category | Examples | Declaration / Catch Rules |
| --- | --- | --- |
| Checked exception | `IOException`, `SQLException`, `ParseException` | Normally must be caught with `catch` or declared in `throws` |
| Unchecked exception | `IllegalArgumentException`, `NullPointerException`, `IllegalStateException` | Subclasses of `RuntimeException`; not required to be declared in `throws` |
| Serious JVM error | `OutOfMemoryError`, `StackOverflowError` | Subclasses of `Error`; also not subject to the mandatory checked declaration mechanism |

`Exception` is the superclass of many checked exceptions and is also the superclass of `RuntimeException`. Therefore, `catch (Exception ex)` can catch both of these groups, but **does not catch `Error`**.

When declaring:

```java
static void readFile() throws java.io.IOException {
    // File reading implementation body
}
```

the compiler must treat `readFile()` as capable of throwing `IOException` at the call site. Even if in a particular run the method does not throw an error, **the checked type in the signature remains part of the analysis**. Conversely, an unchecked exception can still arise from many statements even though it is not listed in `throws`.

To understand precise rethrow, trace **the path of checked exception types** through `try` and the `catch` blocks rather than guessing from runtime variable values.

## 3. How Does the Compiler Analyze Exceptions from `try`?

Consider the scenario:

```java
static void load(boolean fail) throws java.io.IOException {
    if (fail) {
        throw new java.io.IOException("file");
    }
}

static void query(boolean fail) throws java.sql.SQLException {
    if (fail) {
        throw new java.sql.SQLException("db");
    }
}
```

When calling both methods in the same `try`:

```java
try {
    load(failFile);
    query(failDb);
} catch (Exception ex) {
    throw ex;
}
```

the compiler identifies two checked types to account for:

- `load(...)` can throw `IOException`.
- `query(...)` can throw `SQLException`.

With `catch (Exception ex)` and the variable `ex` **not reassigned**, Java can infer that rethrowing `ex` does not require declaring every checked exception type in the `Exception` family. The method only needs:

```java
static void run(boolean failFile, boolean failDb)
        throws java.io.IOException, java.sql.SQLException {
    try {
        load(failFile);
        query(failDb);
    } catch (Exception ex) {
        throw ex; // Precise rethrow
    }
}
```

The three snippets above belong to **the same Java class**; the complete runnable version is given in Section 5.

The analysis can be modeled as:

```text
try block
  |
  +-- load(...)  --------> IOException (checked)
  |
  +-- query(...) --------> SQLException (checked)
  |
  +-- Possible unchecked errors
  |
  v
catch (Exception ex)
  |
  +-- logging / checking / adding context
  |
  +-- throw ex;   (ex is not reassigned)
       |
       +-- checked: IOException, SQLException
       +-- unchecked: not required to be declared in throws
```

**No step requires running the program to collect the list of exceptions.** The compiler analyzes statements, code branches, and the specifications of methods/constructors that may be invoked. A broad exception declared in the `throws` clause of a called method also affects the analysis, even if the current implementation usually throws only a narrower subtype.

## 4. Conditions for Precise Rethrow to Take Effect

### 4.1. Must Rethrow the Caught Parameter Itself

For the syntax `catch (Exception ex)`, `throw ex;` is the operation of rethrowing the same exception object. The compiler can analyze more precisely when **the catch parameter is `final` or not reassigned** inside the `catch` body.

```java
try {
    load(failFile);
    query(failDb);
} catch (Exception ex) {
    System.err.println(ex.getMessage());
    throw ex; // ex is not reassigned
}
```

Operations such as reading `ex.getMessage()`, logging, or assigning the reference value of `ex` to another variable are **not** reassignments of `ex`. However, reassigning the variable `ex` itself invalidates the key condition for precise rethrow.

### 4.2. Do Not Reassign the `catch` Parameter

The following snippet **intentionally does not compile** with a signature declaring only the two specific exceptions:

```java
// Invalid example: placed in the same class as load/query above.
static void badRun(boolean failFile, boolean failDb)
        throws java.io.IOException, java.sql.SQLException {
    try {
        load(failFile);
        query(failDb);
    } catch (Exception ex) {
        ex = new Exception("replaced");
        throw ex; // Checked error: Exception is not handled/declared
    }
}
```

Here `ex` has been replaced with a different `Exception` object, so the narrow checked-exception inference rule cannot be applied to `throw ex;`. Based on the declared type of the variable, the compiler must consider `Exception` in general. **Do not fix this by adding `throws Exception` just to pass compilation** if the API contract only specifies `IOException` and `SQLException`; preserve the original exception or design error translation intentionally.

You can explicitly write `catch (final Exception ex)` to prevent reassignment at compile time; precise rethrow also works without declaring `final` as long as the parameter is not reassigned.

### 4.3. Do Not Confuse "Rethrowing" with "Throwing a New Error"

These two statements have different meanings:

```java
throw ex;                           // Rethrows the original exception object
// throw new Exception(ex);          // Creates a new exception, checked type Exception
// throw new IllegalStateException(ex); // Wraps the error in a new unchecked exception
```

The line `throw ex` preserves the original error object and cause. When creating `new Exception(ex)`, the thrown type is the new `Exception`; precise rethrow of the `catch` parameter **does not apply** to the new object. If you want to translate to an error at a higher abstraction layer, choose an exception type that reflects the API contract and preserve the `cause`, for example `new MyServiceException("...", ex)` when the system defines that type.

## 5. Complete Program: Observing Static Analysis and Runtime Behavior

Create the file **`PreciseRethrowDemo.java`**:

```java
import java.io.IOException;
import java.sql.SQLException;

public class PreciseRethrowDemo {

    static void load(boolean fail) throws IOException {
        if (fail) {
            throw new IOException("file");
        }
    }

    static void query(boolean fail) throws SQLException {
        if (fail) {
            throw new SQLException("db");
        }
    }

    // Declare only the two checked exceptions coming from the try block.
    static void run(boolean failFile, boolean failDb)
            throws IOException, SQLException {
        try {
            load(failFile);
            query(failDb);
        } catch (Exception ex) {
            System.out.println("log: "
                    + ex.getClass().getSimpleName());
            throw ex; // ex is not reassigned => precise rethrow
        }
    }

    public static void main(String[] args) {
        for (int i = 0; i < 3; i++) {
            try {
                run(i == 1, i == 2);
                System.out.println("OK");
            } catch (IOException ex) {
                System.out.println("caught IOException");
            } catch (SQLException ex) {
                System.out.println("caught SQLException");
            }
        }
    }
}
```

Compile and run on Java 17+:

```bash
javac -encoding UTF-8 PreciseRethrowDemo.java
java PreciseRethrowDemo
```

**Exact stdout:**

```text
OK
log: IOException
caught IOException
log: SQLException
caught SQLException
```

What happens in each loop iteration:

1. `i = 0`: both failure flags are `false`, no exception occurs; prints `OK`.
2. `i = 1`: `load(true)` throws `IOException`; `query(...)` is not executed. The `catch (Exception ex)` block logs and rethrows; `main` catches `IOException`.
3. `i = 2`: `load(false)` succeeds, `query(true)` throws `SQLException`; the `catch` block logs and rethrows; `main` catches `SQLException`.

**Decisive point:** even though in each individual run at most one exception occurs, the signature of `run` must still cover **both checked possibilities** due to the compiler's static analysis. Therefore, `run` cannot declare only the error type observed in a single test run.

## 6. Relationship to `multi-catch` and `catch` Order

Java 7 also allows **multi-catch** to handle multiple exception types in the same branch:

```java
static void runMulti(boolean failFile, boolean failDb)
        throws java.io.IOException, java.sql.SQLException {
    try {
        load(failFile);
        query(failDb);
    } catch (java.io.IOException | java.sql.SQLException ex) {
        System.err.println("Operation failed: "
                + ex.getClass().getSimpleName());
        throw ex;
    }
}
```

The exception variable in a multi-catch **cannot be reassigned**. The compiler knows the explicitly listed error branches are `IOException` or `SQLException`. The body above is also only an illustration in the same class as `load/query`.

Comparison:

| Style | When Appropriate | Impact on Analysis |
| --- | --- | --- |
| `catch (Exception ex) { throw ex; }` | Need a broad catch to log and rethrow, while wanting an accurate checked signature | Precise rethrow can restrict checked exceptions based on `try`, if the parameter is not reassigned |
| `catch (IOException | SQLException ex) { throw ex; }` | Want to state explicitly the two types handled together | Types are listed explicitly; the multi-catch variable cannot be reassigned |
| `catch (IOException ex) { ... } catch (SQLException ex) { ... }` | Need different recovery or messages for each error | Each branch handles its corresponding type |

`catch` blocks are evaluated from top to bottom. **Placing a broad branch before a narrow branch makes the narrow branch unreachable**, for example:

```java
// Does not compile: the IOException branch is already caught by Exception first.
try {
    load(true);
} catch (Exception ex) {
    System.out.println("broad");
} catch (java.io.IOException ex) {
    System.out.println("narrow");
}
```

At the same time, in a multi-catch you cannot use two types where one is a subclass of the other, for instance `catch (IOException | Exception ex)`: the `IOException` alternative is subsumed by `Exception`. Declare types without overlapping inheritance relationships, and place specific `catch` blocks before broad `catch` blocks when there are multiple branches.

## 7. Where Is "Can Be Thrown" Computed?

To know which checked types are actually included in the analysis, list the exception sources according to **the exact `try` block**:

| Source Inside `try` | Example | Compiler Analysis |
| --- | --- | --- |
| Direct `throw` statement | `throw new IOException("x");` | Can produce `IOException` |
| Method invocation | `Files.readString(path)` | Checks checked exceptions in the called signature, e.g., `IOException` |
| Object instantiation | `new FileInputStream(path)` | Constructor can throw checked exceptions per its signature |
| Method inside a conditional branch | `if (flag) read();` | Compiler considers the execution path that can enter the branch; does not look only at `flag` in a single run |
| Resources of `try-with-resources` | Opening, reading, closing a resource | Checked exceptions from initialization, the `try` body, **and `close()`** can be involved |
| Calling a method via an API with a broad type | `operation() throws Exception` | If the signature permits `Exception`, the compiler generally cannot infer on its own that the current implementation only throws `IOException` |

An especially important point: **the called method's signature is the contract at the analysis boundary**. If a method is declared `throws IOException` but its current implementation only creates `FileNotFoundException`, the call site must still treat it as capable of throwing `IOException`. If the called method declares `throws Exception`, `catch(Exception ex) { throw ex; }` does not automatically narrow down to `IOException` just because test runs observed that error.

This analysis takes into account control-flow structure and how exceptions are caught by other `catch` clauses. It is **not** a complete analysis of every data value, every filesystem state, or every network connection at runtime.

### When a Checked Exception Has Already Been Handled Earlier

Consider the illustrative method with the same two exceptions as above:

```java
static void handleDbLocally(boolean failFile, boolean failDb)
        throws java.io.IOException {
    try {
        load(failFile);
        query(failDb);
    } catch (java.sql.SQLException ex) {
        System.out.println("handled database error");
    } catch (Exception ex) {
        throw ex;
    }
}
```

The `catch (SQLException ex)` branch has already handled `SQLException` coming from `try`. In the subsequent `catch (Exception ex)` branch, the checked type remaining relevant to rethrowing is `IOException`; the method only needs to declare `throws IOException`. If the preceding `catch` **rethrew** `SQLException` instead of handling it, the method's `throws` contract would have to account for that case as well.

### `try-with-resources`: Don't Forget `close()`

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void readOneLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        reader.readLine();
    } catch (Exception ex) {
        throw ex;
    }
}
```

This snippet is placed inside a class with the `import` statements at the top of the file. Opening, reading, and **closing** `BufferedReader` can all involve `IOException`. When the `try` body throws an exception and `close()` also fails, try-with-resources preserves the primary exception and normally adds the close error to the list of **suppressed exceptions**. Precise rethrow does not lose this mechanism; you can inspect `ex.getSuppressed()` if needed for diagnostics.

Check the concrete resource type: `AutoCloseable.close()` declares `throws Exception`, whereas many concrete types such as `BufferedReader.close()` declare a narrower type. If a resource variable is declared with too broad a type, checked exception analysis may have to accept the broader `Exception` type.

## 8. Limitation: Static Analysis Is Not Equal to Test-Run Results

There are three concepts to keep separate:

1. **Declared exception:** the checked type in `throws` or a `throw` statement that the compiler sees.
2. **Potential exception (possible according to analysis):** the checked type that the compiler determines can exit a corresponding execution path.
3. **Observed exception (observed at runtime):** the concrete exception object thrown in a specific run with given data, environment, and path.

For example, a method declares:

```java
static void fetch() throws java.io.IOException {
    throw new java.io.FileNotFoundException("missing");
}
```

`FileNotFoundException` is a subclass of `IOException`. If `fetch()` is called from a `try`, the call site sees the checked contract `IOException`; you cannot rely solely on the current implementation to narrow every call site to `FileNotFoundException`.

Furthermore, unchecked exceptions like `NullPointerException` or `IllegalArgumentException` can arise without being declared. `catch (Exception ex)` will catch `RuntimeException` (because it inherits from `Exception`), and `throw ex` can rethrow it **without listing it in `throws`**. Not seeing an unchecked type in the signature does not mean it cannot occur at runtime.

Conversely, some checked exceptions can be recognized by the compiler as **impossible to throw from `try`**. The following snippet **intentionally does not compile**:

```java
try {
    System.out.println("hello");
} catch (java.io.IOException ex) {
    System.out.println(ex.getMessage());
}
```

There is no matching checked `IOException` source in the `try` body, so a `catch(IOException)` here is invalid. Do not add a `catch` for an arbitrary checked exception just because you want to handle "all cases". Choose branches based on the APIs actually called.

## 9. Should You Log, Rethrow, or Translate the Exception?

In a multi-layered system, `catch` does not necessarily have to handle the entire error. A simple pattern is to preserve the semantics and pass responsibility to an upper layer:

```java
try {
    load(failFile);
    query(failDb);
} catch (Exception ex) {
    System.err.println("Operation failed: "
            + ex.getClass().getSimpleName());
    throw ex;
}
```

This is an illustrative snippet belonging to the class containing `load/query`. When rethrowing the original exception, the exception's stack trace remains attached to the original object; this is useful when locating the origin. However, **not every layer needs to log the error**: logging repeatedly across multiple layers creates noise. Log only at a layer that can add useful context, and be careful with sensitive data.

When you genuinely need to translate an error to the API's level of abstraction, create a new exception with a cause:

```java
try {
    load(true);
} catch (java.io.IOException ex) {
    throw new IllegalStateException("Unable to load content", ex);
}
```

In this example, `IllegalStateException` is unchecked so `throws` is not mandatory, but it has **changed the error-handling contract**. Use this approach when the API/design genuinely calls for it, not to hide checked exceptions for convenience. If a recoverable business error is needed, a dedicated checked exception can also be appropriate.

For connections, files, and resources that require closing, prefer `try-with-resources` to avoid resource leaks. Do not swallow exceptions with an empty `catch (Exception ex) {}`; doing so hides failures and may allow the program to continue with invalid data.

## 10. Common Mistakes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Interpreting "actually thrown exception" as only errors seen in a test run | Missing other execution paths or errors in the `throws` contract | Statically analyze all possible checked sources |
| Assuming `catch (Exception ex)` always forces `throws Exception` | Overly broad API declaration even though `ex` is not reassigned | Apply precise rethrow, keeping a specific checked signature |
| Reassigning `ex` and then `throw ex` | Loses the narrow type inference condition | Do not reassign the parameter; only add context when logging |
| Changing `throw ex` to `throw new Exception(ex)` arbitrarily | Creates a broader checked type and alters the API contract | Keep the original exception or wrap intentionally |
| Checking only exceptions in the `try` body, forgetting `close()` | Missing exceptions from resources | Check try-with-resources and `close` declarations |
| Thinking `RuntimeException` types must be listed in `throws` | Misunderstanding checked vs. unchecked | Only checked exceptions are required to be handled/declared |
| Catching `Exception` before `IOException` | Narrow branch becomes unreachable | Catch specific first, broad later |
| Putting `IOException` in `catch` when `try` cannot throw it | Compile error because the checked exception cannot occur | Catch only types permitted by the compiler |
| Relying on an implementation currently throwing a subclass to declare a narrower type at the call site | Mismatch with the public `throws` of the called method | Rely on the API signature and control flow |
| Catching and ignoring errors or logging repeatedly at every layer | Loss of information or log noise | Handle at the right layer; if unhandled, rethrow or translate with cause |

**Design note:** Precise rethrow is a **type-analysis improvement**; it does not automatically roll back transactions, reopen connections, or make `catch (Exception)` the optimal choice for all code. When different errors require different handling, specific `catch` blocks remain the clear choice.

## 11. Self-Check Exercises

**Exercise 1.** `read()` declares `throws IOException`; `save()` declares `throws SQLException`. A `try` block calls both; `catch (Exception ex)` only logs and executes `throw ex`. Which checked exceptions must the enclosing method declare?

**Exercise 2.** Same scenario as above, but inside `catch` there is `ex = new Exception("changed")` before `throw ex;`. Why is the signature `throws IOException, SQLException` no longer sufficient?

**Exercise 3.** A method `load()` declares `throws IOException`, but in the test run under consideration it always returns successfully. Can `IOException` be omitted from the calling method's signature based solely on the test run result?

**Exercise 4.** A `try-with-resources` uses a resource whose `close() throws Exception`, even though the `try` body declares no checked exceptions. When rethrowing inside `catch (Exception ex)`, can the compiler still require declaring `Exception`?

**Exercise 5.** Why can `catch (IOException ex)` be a compile error when `try` only calls `System.out.println(...)`, whereas `catch (RuntimeException ex)` can be valid in similar contexts?

### Answers

1. `throws IOException, SQLException`. Java 7+ can analyze more precisely which checked exceptions escape `try` if the `catch` parameter is not reassigned.
2. Because parameter `ex` was reassigned: `throw ex` no longer qualifies for precise rethrow. Its declared type is `Exception`, so that type must be handled/declared or the error flow redesigned.
3. No. The compiler bases its analysis on checked exception signatures and possible execution paths via static analysis, not on a single runtime result.
4. Yes. When `close()` of the resource type is declared to throw `Exception`, that possibility is part of try-with-resources. Analysis cannot eliminate it just because the block body has no checked operations.
5. `IOException` is checked, and Java checks its throwability against `try`. `RuntimeException` is unchecked and can arise without a `throws` signature, so the mandatory checking rules are not the same.

**Summary:** To properly analyze which exceptions can truly arise from a `try` block, inspect `throw` statements, the signatures of invoked methods/constructors, paths through `catch`, and resource closing. With `catch (Exception ex)` where `ex` is not reassigned, **precise rethrow** since Java 7 lets you keep the `throws` signature at the specific checked types that can escape, rather than forcing an overly broad `Exception` declaration.