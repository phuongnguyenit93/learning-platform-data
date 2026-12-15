# Relationship Between `catch` Types and the `throws` List in Modern Java

> **Java 7 Context – Exception Rethrowing.** When catching and rethrowing an exception, the type declared in `catch`, the contents of the `try` block, and the method's `throws` list relate to one another through **compile-time checked exception checking**. Since Java 7, the *precise rethrow* mechanism allows the compiler to infer specific checked exception types even when the `catch` parameter is declared broadly like `Exception`, subject to an important condition regarding `final` or *effectively final*. These principles continue to apply in Java 17+.

## 1. Distinguishing Four Concepts Before Writing Code

Read the following Java snippet:

```java
static void load() throws IOException {
    try {
        readFile();
    } catch (IOException error) {
        System.err.println("Read failed");
        throw error;
    }
}
```

This is an **illustrative snippet**, where `readFile()` is a hypothetical method that can throw `IOException` and `java.io.IOException` is imported. The four components each play a distinct role:

| Component | Role |
| --- | --- |
| `try` | Encloses expressions/statements that may raise an exception |
| `catch (IOException error)` | Matches exceptions compatible with `IOException` (or a subtype) and provides a variable referencing the thrown object |
| `throw error;` | **Throws** the caught exception object so it continues propagating to the calling layer |
| `throws IOException` on the method | Declares/permits the method to **let this checked exception escape**; the compiler uses that information to check callers |

The two most commonly confused keywords are **`throw`** (an executable statement) and **`throws`** (part of a method/constructor declaration). A method having `throws` does not mean it definitely raises an exception on every call; it announces the checked exception types that the caller must account for.

**There is no rule that "the `catch` type must match the `throws` list verbatim."** What matters is that **checked exceptions that can escape the method body**, according to the compiler's analysis, must be declared in `throws` with the same type or an appropriate supertype, unless they are handled by an enclosing catch.

## 2. Checked and Unchecked Exceptions Determine `throws` Obligations

Common exception categories:

- **Checked:** `IOException`, `SQLException`, `ParseException`, `ClassNotFoundException`, and application classes extending `Exception` without extending `RuntimeException`. If they can propagate out of a method, they must be handled or declared.
- **Unchecked:** `RuntimeException` and its subtypes (such as `NumberFormatException`, `IllegalArgumentException`, `NullPointerException`), along with `Error` and its subtypes. The compiler does not require putting them in the `throws` list.
- `Throwable` and certain subclasses outside the two unchecked branches remain checked exceptions under the Java Language Specification, even though ordinary application code rarely declares `throws Throwable` directly.

Example:

```java
static int parseCount(String text) {
    return Integer.parseInt(text);  // Can throw NumberFormatException.
}
```

This method **does not need `throws NumberFormatException`**, because that is an unchecked exception. You can declare it for API documentation, but do not assume adding `throws` makes the runtime or compiler catch that error in any new way.

By contrast:

```java
static String readText(Path path) throws IOException {
    return Files.readString(path);
}
```

The snippet above uses `Path`/`Files` with appropriate imports; `Files.readString(Path)` was added in Java 11, while the checked exception policy predates Java 7. `readString` can throw `IOException`, so `readText` must either catch and handle this error or declare `throws IOException`.

**Caller's role:** when calling a method with `throws IOException`, the caller can `catch (IOException e)` or further declare `throws IOException`; if neither is done, Java reports a compile error. The caller does not need to `catch` every unchecked exception that might occur.

## 3. Three Basic Paths from `try` to `throws`

Consider a lower-level method:

```java
static void mayFail() throws IOException {
    // Operation that may raise IOException.
}
```

### 3.1. Do Not Catch: Declare to Propagate

```java
static void propagate() throws IOException {
    mayFail();
}
```

`propagate` can let `IOException` escape, so it declares `throws IOException`. It needs no explicit `throw` statement: the exception from the called method propagates automatically when no matching handler exists.

### 3.2. Catch and Handle Completely: No `throws` Needed for Handled Errors

```java
static boolean recover() {
    try {
        mayFail();
        return true;
    } catch (IOException error) {
        return false; // Valid fallback per the method contract.
    }
}
```

`recover` is not required to declare `throws IOException`, because that checked exception has been caught and is not thrown outward. This holds true only if **the `catch`, `finally`, and other statements** do not themselves raise an unhandled checked exception.

### 3.3. Catch and Rethrow: The `throws` Obligation Returns

```java
static void observeAndPropagate() throws IOException {
    try {
        mayFail();
    } catch (IOException error) {
        System.err.println("I/O error occurred");
        throw error;
    }
}
```

`throw error` sends the same `IOException` object continuing out of the method. Therefore, `observeAndPropagate` must declare `throws IOException` or be handled by an enclosing handler if the method is in another context. Logging before rethrowing does not count as "fully handled."

These three snippets illustrate the structure using the previously defined `mayFail`. They show that **how the exception variable is used inside the `catch` body** determines whether an error escapes; the type name in the catch parameter does not automatically turn into the `throws` list.

## 4. Relationship Between the Static Type of `catch` and `throw error`

If you write:

```java
catch (IOException error) {
    throw error;
}
```

`error` has static type `IOException`. When rethrowing this variable, the method may need `throws IOException` (or declare a supertype like `Exception`, if the contract allows). However, to be more precise, there are two scenarios:

1. **Rethrowing an unreassigned catch parameter:** the compiler can use *precise rethrow* to examine the specific checked exceptions that `try` can actually throw and that reach the catch, rather than looking only at the broad declared type of the parameter.
2. **Throwing a different variable or a reassigned catch parameter:** the compiler relies on the static type of the thrown expression, so an `Exception` type may require a broader `throws Exception`.

The first capability is an improvement from **Java 7** that remains in use. Look at the runnable example and non-compiling counterexamples below.

## 5. Precise Rethrow: `catch (Exception e)` While `throws` Remains Specific

Suppose a low-level method declares:

```java
static void lowLevel(int mode) throws IOException, SQLException {
    // Can throw IOException or SQLException.
}
```

Before examining the conditions, naive intuition might suggest that:

```java
static void service(int mode) throws IOException, SQLException {
    try {
        lowLevel(mode);
    } catch (Exception error) {
        throw error;
    }
}
```

would be forced to declare `throws Exception`, because `error` has static type `Exception`. **With Java 7 and above, that assumption is wrong in this case.** The compiler sees that inside `try` only two specific checked exception types, `IOException` and `SQLException`, can arise from calling `lowLevel`, and the parameter `error` is not reassigned. The *precise rethrow* rule allows keeping the more accurate list `throws IOException, SQLException`.

This does not turn `Exception` into `IOException` at runtime. If an `IOException` is thrown, the original object remains `IOException`; if `SQLException` is thrown, it remains `SQLException`. The feature only improves **static analysis of thrown checked exceptions**.

### 5.1. Complete Example: Precise Rethrow Despite Broad Catch

Save as `PreciseRethrowDemo.java`:

```java
import java.io.IOException;
import java.sql.SQLException;

public class PreciseRethrowDemo {
    static void lowLevel(int mode) throws IOException, SQLException {
        if (mode == 1) {
            throw new IOException("disk");
        }
        if (mode == 2) {
            throw new SQLException("db");
        }
    }

    static void service(int mode) throws IOException, SQLException {
        try {
            lowLevel(mode);
        } catch (Exception error) {
            System.out.println("service=" + error.getClass().getSimpleName());
            throw error; // Java 7+: precise rethrow.
        }
    }

    public static void main(String[] args) {
        for (int mode = 0; mode < 3; mode++) {
            try {
                service(mode);
                System.out.println("caller=" + mode + ": OK");
            } catch (IOException | SQLException error) {
                System.out.println(
                    "caller=" + mode + ": "
                    + error.getClass().getSimpleName()
                );
            }
        }
    }
}
```

Compile/run with JDK 17+:

```bash
javac -encoding UTF-8 --release 17 PreciseRethrowDemo.java
java PreciseRethrowDemo
```

Stdout:

```text
caller=0: OK
service=IOException
caller=1: IOException
service=SQLException
caller=2: SQLException
```

**Why is this an important example?**

- `lowLevel` declares only two specific checked exceptions; `service` calls it inside `try`.
- `catch (Exception error)` catches both, and can also catch many unchecked exceptions at runtime.
- The variable `error` **is not reassigned**, so the compiler applies precise rethrow for the qualifying checked exceptions from the try block.
- `service` declares `throws IOException, SQLException`; it does not have to declare `throws Exception` just because it wrote `catch (Exception error)`.
- `main` handles both with multi-catch, so it does not need to declare them in `throws`.
- The same exception is passed through `service` to the caller. Printing `getClass().getSimpleName()` shows the runtime class remains intact.

**Inference limit:** the compiler relies on **exception types that the `try` block can throw according to declarations and static analysis**, not mind-reading the author or guessing exclusively from runtime data. If the called method declares a broad `throws Exception`, the caller cannot assume the compiler will magically know it "actually only throws IOException."

## 6. The `final` / *Effectively Final* Condition and Cases That Lose Precise Rethrow

The precise rethrow rule in Java 7+ applies when the `throw` expression is a `catch` parameter variable declared `final` or *effectively final* under the language rules. In a single catch like `catch (Exception e)`, the variable is *effectively final* when it is not reassigned.

### 6.1. Not Reassigning the Catch Parameter: Precise Rethrow Applies

```java
static void valid() throws IOException, SQLException {
    try {
        lowLevel(1);
    } catch (Exception error) {
        System.err.println(error.getMessage());
        throw error;
    }
}
```

With `lowLevel` as declared, Java 17 compiles this. Adding an explicit `final` modifier to the parameter is also valid:

```java
catch (final Exception error) {
    throw error;
}
```

Both are snippets placed in a context with the corresponding `try` and method.

### 6.2. Reassigning the Catch Parameter: Precise Rethrow Is Lost

An example that **intentionally does not compile** if the method only declares `throws IOException, SQLException`:

```java
static void invalid() throws IOException, SQLException {
    try {
        lowLevel(1);
    } catch (Exception error) {
        error = new Exception("replaced", error);
        throw error;  // ERROR: needs broader Exception handling/declaration.
    }
}
```

Because parameter `error` is reassigned, it is no longer *effectively final*. Then `throw error` is analyzed under static type `Exception`; a list containing only `IOException, SQLException` does not satisfy the requirement. If replaced with `throws Exception`, the example may compile, but the API contract becomes broader and the thrown error type has indeed been replaced with a new object.

### 6.3. Throwing an Alias Variable Is Not the Same as Rethrowing the Catch Parameter

This example also **does not compile** with the narrow `throws` list:

```java
static void invalidAlias() throws IOException, SQLException {
    try {
        lowLevel(1);
    } catch (Exception error) {
        Exception alias = error;
        throw alias; // ERROR: alias is not a catch parameter.
    }
}
```

Even though `alias` is not reassigned, it is **another local variable**, not the `catch` parameter directly. The special precise rethrow rule does not automatically extend to any alias. The compiler examines the static type `Exception` of `alias`.

**Practical application:** if you only want to log or add context before rethrowing, keep `throw error;` directly and do not reassign the exception variable. If you genuinely want to replace the exception, perform intentional *exception translation* and redesign `throws`/exception types according to the upper layer's contract.

## 7. Multi-Catch and the `throws` List

Java 7 also allows:

```java
catch (IOException | SQLException error) {
    throw error;
}
```

Here, the **multi-catch** variable is *implicitly final* (cannot be reassigned) and its static type is inferred from the alternatives. When rethrowing, Java still analyzes the checked exception types corresponding to the try block. The method normally declares the specific types that can still escape, for example:

```java
static void service(int mode) throws IOException, SQLException {
    try {
        lowLevel(mode);
    } catch (IOException | SQLException error) {
        throw error;
    }
}
```

This is a snippet reusing `lowLevel` from earlier. The two exceptions in `catch` have no parent–child relationship, so multi-catch is valid. If there are multiple alternatives where each needs a different policy, write separate catch blocks rather than merging them just to shorten code.

**Differences compared to a broad catch:**

| Syntax | Caught Types | Ability to Keep Specific `throws` |
| --- | --- | --- |
| `catch (IOException e) { throw e; }` | `IOException` and subtypes | Normally `throws IOException` suffices |
| `catch (IOException \| SQLException e) { throw e; }` | The two specified exception groups | Can use `throws IOException, SQLException` |
| `catch (Exception e) { throw e; }`, `e` not reassigned | More exceptions | Java 7+ can infer the specific checked set from try via precise rethrow |
| `catch (Exception e) { e = ...; throw e; }` | More exceptions | When rethrowing an assigned variable, usually must permit broader `Exception` |
| `catch (Exception e) { throw new IOException("...", e); }` | More exceptions | Throws a new object of type `IOException`; `throws IOException` fits, but this is translation |

**Note on runtime type:** the `throws` list and the static type of the `catch` parameter do not transform the object that was thrown. They serve primarily for compile-time checking and API documentation. Changing to `new IOException(...)` creates **a different exception**, and the original error should be passed as `cause`.

## 8. Handling All Checked Exceptions: The Method Needs Not Declare Them

If all checked exceptions from `try` are caught and **not rethrown**, the method does not need `throws` for the handled errors.

Save as `HandledExceptionDemo.java`:

```java
import java.io.IOException;

public class HandledExceptionDemo {
    static void read(boolean fail) throws IOException {
        if (fail) {
            throw new IOException("disk");
        }
    }

    static String safeRead(boolean fail) {
        try {
            read(fail);
            return "OK";
        } catch (IOException error) {
            return "FALLBACK";
        }
    }

    public static void main(String[] args) {
        System.out.println(safeRead(false));
        System.out.println(safeRead(true));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 HandledExceptionDemo.java
java HandledExceptionDemo
```

```text
OK
FALLBACK
```

`safeRead` does not need `throws IOException` because the `catch` branch turned the error into a fallback value per the contract. In real systems, **a fallback is safe only when it makes business sense**: never silently return success for critical data or infrastructure failures just to get rid of `throws`.

If the `catch` branch calls a helper that can throw another checked exception, such as `auditFailure(...) throws SQLException`, the method must still handle or declare that `SQLException`. The rule applies to **the entire method body**, not just the contents of `try`.

## 9. Exception Translation: The `throws` Type Changes When You Throw a New Object

When a layer needs to translate an infrastructure error into a domain error, it can use a different exception. The exception type **actually thrown** after translation, not the type name in `catch`, governs the `throws` declaration.

### 9.1. Translating to a Checked Exception

```java
static void importData() throws ImportException {
    try {
        lowLevel(1);
    } catch (IOException | SQLException error) {
        throw new ImportException("Unable to import data", error);
    }
}
```

This is a snippet using a hypothetical class `ImportException extends Exception` with constructor `(String, Throwable)`. If `ImportException` is checked, the method declares `throws ImportException` (or a permitted supertype); `throws IOException, SQLException` is not needed once both original errors are caught and wrapped into the new checked exception. **Keeping `error` as cause** aids tracing.

### 9.2. Translating to an Unchecked Exception

If the domain exception extends `RuntimeException`, the method is not required to declare `throws` for that exception. This is an API design choice that affects caller responsibilities, not a "trick" to dodge checked exceptions.

Save as `ExceptionTranslationDemo.java`:

```java
import java.io.IOException;
import java.sql.SQLException;

public class ExceptionTranslationDemo {
    static final class ImportFailure extends RuntimeException {
        ImportFailure(Throwable cause) {
            super("import failed", cause);
        }
    }

    static void lowLevel(int mode) throws IOException, SQLException {
        if (mode == 1) {
            throw new IOException("disk");
        }
        if (mode == 2) {
            throw new SQLException("db");
        }
    }

    static void service(int mode) {
        try {
            lowLevel(mode);
        } catch (IOException | SQLException error) {
            throw new ImportFailure(error);
        }
    }

    public static void main(String[] args) {
        for (int mode = 0; mode < 3; mode++) {
            try {
                service(mode);
                System.out.println("import=" + mode + ": OK");
            } catch (ImportFailure error) {
                System.out.println(
                    "import=" + mode + ": "
                    + error.getCause().getClass().getSimpleName()
                );
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ExceptionTranslationDemo.java
java ExceptionTranslationDemo
```

```text
import=0: OK
import=1: IOException
import=2: SQLException
```

**What changes:** `service` declares no checked `throws`, because it caught both checked exceptions and threw an unchecked `ImportFailure`. **What is preserved:** the real cause can still be found via `getCause()`. In large applications, define consistent error mapping and logging strategies at API boundaries.

## 10. Other Checked Exception Sources Also Affect `throws`

The `throw e` statement is not the only thing analyzed by the compiler. The following sources can also force a method to declare or handle checked exceptions:

| Source | Example | What to Consider |
| --- | --- | --- |
| Method call | `Files.readString(path)` | Refers to the `throws` announced by that API |
| Constructor | `new FileInputStream(path.toFile())` | Constructor can throw `FileNotFoundException` |
| `throw` statement | `throw new IOException("disk");` | New exception is checked |
| `catch` body | `audit(error)` with `throws SQLException` | New error arising in the handler can escape |
| `finally` body | `cleanup()` with `throws IOException` | Cleanup error must be handled/declared; can affect the original error |
| Closing resource in try-with-resources | `reader.close()` | `close()` can throw checked exception even if the try body succeeds |
| Rethrowing catch parameter | `throw error;` | Precise rethrow analysis or static type, depending on conditions |

### 10.1. Try-with-resources and the Type of `close()`

When using:

```java
static String loadFirstLine(Path file) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        return reader.readLine();
    }
}
```

This is a snippet importing `java.io.BufferedReader`, `java.io.IOException`, `java.nio.file.Files`, `java.nio.file.Path`, and `java.nio.charset.StandardCharsets`. `Files.newBufferedReader` and `readLine` can throw `IOException`, as can the `close` operation of `BufferedReader`. Thus the method declares `throws IOException`.

An important detail: if a resource is declared with the broad `AutoCloseable` type, that interface's `close()` method declares `throws Exception`; the resource's declared type can cause the compiler to require handling a broader exception than a resource declared as `Closeable`/`BufferedReader` (with `close() throws IOException`). **Both the static type of the resource and that of the called method affect exception analysis**.

With try-with-resources, if the try body throws an error and `close()` also throws, the close error is normally placed in `getSuppressed()` on the primary error. When rethrowing or wrapping, do not inadvertently lose cause/suppressed information. This mechanism has existed since Java 7 and still applies today.

### 10.2. `finally` Does Not Guarantee "Closing Everything Safely"

`finally` can throw a checked exception itself; the method must account for it. If `finally` throws an exception while another exception is propagating, the exception from `finally` can replace the earlier failure path. For `AutoCloseable` resources, prefer an appropriate try-with-resources to manage closing safely, rather than writing complex `finally` blocks just to close streams.

## 11. `throws` Declaration Rules When Overriding a Method

A class/interface API can publish checked error types for a method. When a subclass overrides it, **the declared list of checked exceptions must not expand beyond the parent method's contract**. You can keep the same types, use narrower subtypes, or remove checked exceptions when the implementation handles them internally.

Runnable example on JDK 17+; save as `OverrideThrowsDemo.java`:

```java
import java.io.FileNotFoundException;
import java.io.IOException;

public class OverrideThrowsDemo {
    interface Loader {
        void load() throws IOException;
    }

    static final class SpecificLoader implements Loader {
        @Override
        public void load() throws FileNotFoundException {
            throw new FileNotFoundException("config");
        }
    }

    public static void main(String[] args) {
        Loader loader = new SpecificLoader();
        try {
            loader.load();
        } catch (IOException error) {
            System.out.println("loader=" + error.getClass().getSimpleName());
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 OverrideThrowsDemo.java
java OverrideThrowsDemo
```

```text
loader=FileNotFoundException
```

Explanation:

- Interface `Loader.load` declares `throws IOException`.
- The implementation is allowed to declare `throws FileNotFoundException`, which is a subtype of `IOException`.
- Variable `loader` has static type `Loader`, so callers rely on the interface's `throws IOException` contract even though the runtime class is `SpecificLoader`.
- If the override declared `throws SQLException`, which has no compatible relationship with `IOException`, that would be a compile error.
- Unchecked exceptions are not restricted in the `throws` list the way checked exceptions are, yet API behavior still needs clear design.

**Connection to catch/rethrow:** if an overriding method is constrained by `throws IOException`, catching and rethrowing another checked exception such as `SQLException` is invalid if it escapes, unless you handle or translate the error to match the parent method's contract.

## 12. Misconceptions About the `throws` List

### 12.1. `throws` Does Not Mean the Method Definitely Throws an Exception

`void run() throws IOException` is a **declaration of possibility/permission** for a checked exception. The method can complete normally without throwing anything on a specific call. The compiler does not simulate all runtime paths to conclude an exception definitely occurs.

### 12.2. `throws Exception` Is Valid but Usually Too Broad

A non-overriding method can declare `throws Exception`, which is broad enough to let `IOException` and `SQLException` escape. However, callers then have to handle a broader type and cannot easily determine specific recovery strategies. Thanks to Java 7's precise rethrow, many methods can keep their `throws` list small and clear even when using a broad catch for logging.

### 12.3. `catch (Exception e)` Does Not Catch `Error`

`Exception` and `Error` are two separate branches under `Throwable`. Catching `Exception` does not automatically catch `Error` types such as `OutOfMemoryError`. Applications generally should not use `catch (Throwable)` as a default catch-all just to "ensure nothing escapes."

### 12.4. The Static Type of `catch` Does Not Fully Determine the Runtime Exception

`catch (IOException e)` can receive `FileNotFoundException` because it is a compatible subclass, and upon `throw e` the runtime object remains `FileNotFoundException`. The compiler cares about which exception types are allowed in the program; the JVM uses the actual object to propagate the error.

### 12.5. `throw new Exception(...)` Differs from `throw e`

`throw e` can rethrow the exact caught object, keeping its original stack trace/cause. `throw new Exception("...", e)` creates a different object with a cause. Creating a new exception can **change** the required `throws` list: the new `Exception` type generally must be declared/handled more broadly, unless it is unchecked or handled by an enclosing catch.

### 12.6. `throws` Is Not Part of the Method Signature for Overloading

You cannot define two methods with the same name and parameters differing only in their `throws` list and call them as separate overloads. `throws` belongs to the declaration's exception contract, but **is not a component that distinguishes overloads**. Example:

```java
void process() throws IOException { }
void process() throws SQLException { } // ERROR: duplicate method signature.
```

This is an example that **intentionally does not compile**.

## 13. Quick Decision Table When Reviewing `catch` and `throws`

| Code Inside `catch` or Method | Can Checked Exception Escape? | Contract to Review |
| --- | --- | --- |
| Calling `load() throws IOException` without catching | Yes: `IOException` | `throws IOException` or supertype |
| `catch (IOException e) { return fallback; }` | No `IOException` from this branch | Method may not need `throws IOException` |
| `catch (IOException e) { throw e; }` | Yes: `IOException` | `throws IOException` fits |
| `catch (IOException \| SQLException e) { throw e; }` | Both possible | `throws IOException, SQLException` |
| `catch (Exception e) { throw e; }`, `e` *effectively final*, try has only the two checked types above | Compiler uses precise rethrow | `throws IOException, SQLException` remains valid |
| `catch (Exception e) { e = new Exception(...); throw e; }` | May throw new `Exception` type | Handle or declare `throws Exception` |
| `catch (Exception e) { Exception x = e; throw x; }` | Throw expression has static type `Exception` | Must handle/declare `Exception` |
| `catch (IOException e) { throw new IllegalStateException(e); }` | Throws unchecked `IllegalStateException` | No checked `throws` required for that error |
| `catch` handles IO but `finally` can throw SQL | Yes: `SQLException` from finally | Handle/declare `SQLException` |
| Try-with-resources with `close() throws IOException` | Possible IO on close | `throws IOException` or handle it |

The table describes individual cases assuming no other checked exceptions come from auxiliary statements. In real code, **all** paths of the method must be analyzed.

## 14. Workflow for Fixing Compile Errors Related to `catch` and `throws`

When encountering a message like *unreported exception ... must be caught or declared to be thrown*, follow these steps:

1. **Identify the expression causing the checked exception:** API call, constructor, `throw`, `close()`, or `finally`.
2. **Check what the API actually declares:** do not rely on a single exception observed in a prior run to infer all possibilities.
3. **Check whether `catch` catches everything:** is a `catch` broad or narrow? Does any branch rethrow, call a helper with `throws`, or throw a new exception?
4. **For `throw e`:** check whether `e` is actually a catch parameter and is `final`/*effectively final*; does precise rethrow apply?
5. **Design the upper-layer contract:** propagate specific checked exceptions via `throws`, handle locally when proper recovery exists, or translate into a domain error with an appropriate cause.
6. **Check overrides/interfaces:** do not widen the checked exception list beyond the parent method.
7. **Run the compiler and test error paths:** cover normal cases, each exception type, cause, and cleanup.

**Avoid two "quick fixes" that cause design flaws:** automatically widening every method to `throws Exception` without examining the API; or wrapping all checked exceptions into `RuntimeException` just so the compiler stops asking for handling. Choose based on the application layer's responsibility.

## 15. Practice Questions with Answers

**Question 1.** A method calls `read() throws IOException`, catches `IOException`, and just returns `false`. Does it need `throws IOException`?  
**Answer:** Not needed, because the error from `read` has been handled, assuming no other `IOException` source can escape.

**Question 2.** A method uses `catch (IOException e) { throw e; }`. Can it declare `throws IOException`?  
**Answer:** Yes. Callers will have to catch or further declare that checked exception.

**Question 3.** Since Java 7, why can `catch (Exception e) { throw e; }` pair with `throws IOException, SQLException`?  
**Answer:** If `e` is a final/effectively final catch parameter and the try block can only produce the two corresponding checked exception types, precise rethrow lets the compiler infer the specific set.

**Question 4.** If `e = new Exception("new");` is added before `throw e`, what changes?  
**Answer:** The catch parameter is no longer effectively final; the compiler analyzes the throw under static type `Exception`, making `throws IOException, SQLException` insufficient.

**Question 5.** Does changing to `Exception alias = e; throw alias;` preserve precise rethrow?  
**Answer:** No. `alias` is not a catch parameter, so `throw alias` uses static type `Exception`.

**Question 6.** Using `catch (IOException | SQLException e) { throw e; }`, is the method forced to declare `throws Exception`?  
**Answer:** No. If these are the two checked exceptions that can escape and there are no other checked types, `throws IOException, SQLException` is appropriate.

**Question 7.** A `finally` block can throw `SQLException` even though `catch` handled `IOException`. Does the method need to declare SQL?  
**Answer:** Yes, if the SQL exception from `finally` is not handled by another handler.

**Question 8.** An interface declares `void load() throws IOException`. Can an implementation declare `throws FileNotFoundException` and `throws SQLException`?  
**Answer:** It can use `FileNotFoundException` because it is a subtype of `IOException`; it cannot unilaterally expand to checked `SQLException`, which is not permitted by the interface.

**Question 9.** Can two methods be overloaded differing only in `throws`?  
**Answer:** No. The `throws` list is not used to distinguish method signatures when overloading.

**Practice Task A:** Run `PreciseRethrowDemo`, remove `throws SQLException` from `service`, and observe the compiler error. Next, replace `catch (Exception e)` with `catch (IOException | SQLException e)` and verify that the specific `throws` list still works.

**Practice Task B:** Create two versions of a method: one throws `error` directly, one reassigns `error` and then throws. Compile with `javac --release 17` to observe the difference in `throws` requirements.

**Practice Task C:** Use try-with-resources to read a file, once with the resource declared as `BufferedReader` and then try with a variable of type `AutoCloseable`. Look up `close()` on each type and explain why the checked exceptions required by the compiler can differ.

## 16. Authoritative Documentation

- [Java Language Specification 17, §11.2 — Compile-Time Checking of Exceptions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html#jls-11.2): how the compiler determines which checked exceptions can escape.
- [JLS 17, §11.2.2 — Exception Analysis of Statements](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html#jls-11.2.2): the precise rethrow rule for `final` or effectively final catch parameters.
- [JLS 17, §14.20 — The try Statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20): catch mechanisms, alternatives, ordering, and finality of catch variables.
- [JLS 17, §8.4.6 — Method Throws](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.4.6): the meaning of `throws` in method declarations.
- [JLS 17, §8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.4.8.3): restrictions on checked exceptions when overriding.

**Key takeaway:** `catch` tells which error types are intercepted; `throw e` tells whether the error is forwarded; `throws` defines the contract of checked exceptions permitted to exit the method. **Java 7 precise rethrow** allows a broad catch to still preserve specific `throws` when rethrowing the exact unreassigned catch parameter. For clear and safe modern code, always consider static types, checked exception sources, catch/finally behavior, and caller API constraints.