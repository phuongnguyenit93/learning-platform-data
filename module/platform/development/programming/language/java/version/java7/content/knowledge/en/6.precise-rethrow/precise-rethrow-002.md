# More Precise Inference When Rethrowing a `catch` Variable in Java

## 1. The Problem: Broad `catch`, Narrow `throws`

In Java, a method must handle or declare the **checked exceptions** that can escape from it. Suppose an operation can fail in two ways: an I/O error (`IOException`) and a data parsing error (`ParseException`). We want to record both in one branch, and then **rethrow the exact caught exception** without changing the object.

If the catch branch declares `catch (Exception ex)`, must the method always declare `throws Exception`? **No.** Since **Java 7**, Java supports *more precise rethrow* (*precise rethrow*): the compiler can compute more accurately **the set of exceptions thrown by `throw ex;`** based on the exceptions that the `try` body can throw, instead of looking only at the static type `Exception` of the variable `ex`.

Example of the desired structure:

~~~java
static void load() throws IOException, ParseException {
    try {
        // Only the checked exceptions IOException and ParseException are
        // thrown according to static analysis of the try body.
    } catch (Exception ex) {
        // Can log and then rethrow ex itself:
        throw ex;
    }
}
~~~

This is an **outline snippet**: the `try` body needs real operations and the enclosing class needs appropriate imports. A full runnable example is in Section 4.

**Learning objectives:** after this lesson, you can explain why `throws IOException, ParseException` is sufficient in the appropriate situation, distinguish `final` from `effectively final` on a `catch` parameter, identify when precise rethrow loses effect, and choose idioms that preserve the original error.

**Version:** Precise rethrow was introduced in Java 7 and **still applies in modern Java**. This lesson does not rely on legacy knowledge or an old JDK; the examples are tested with `javac --release 21`.

## 2. The Type of `ex` and the Set of Exceptions `throw ex` Can Throw Are Two Different Concepts

Suppose inside a `try` body there are two operations:

~~~java
if ("io".equals(key)) {
    throw new IOException("read failure");
}
if ("parse".equals(key)) {
    throw new ParseException("bad syntax", 0);
}
~~~

The two statements above are an **illustrative snippet**, not a standalone program. When using `catch (Exception ex)`:

| Distinction | In the Example |
| --- | --- |
| Declared type of parameter `ex` | `Exception` |
| Runtime type of the object | `IOException` or `ParseException` depending on the branch |
| **Checked exceptions** the `try` body can throw by static analysis | `IOException` and `ParseException` |
| Types required in `throws` when rethrowing a qualifying `ex` | Can be just `IOException, ParseException` |

The statement `throw ex;` **does not change the error object**. It continues throwing the reference held by `catch`, with the same runtime type, message, and stack trace. Nor does the compiler turn the static type `Exception` of `ex` into another type: `ex.getMessage()` and the available APIs are still determined by the variable's declared type.

What changes is only the result of **compile-time checked exception analysis**: under specific conditions, the compiler does not force you to declare an overly broad `Exception` type.

## 3. Conditions for Precise Rethrow According to the Java Language Specification

JLS §11.2.2 specifies: if the thrown expression is **an exception parameter of a `catch`**, and that parameter is `final` or `effectively final`, then the set of exception types that can be thrown is computed from:

1. **The types that the corresponding `try` body can throw according to static analysis.**
2. **The types that the current `catch` clause is capable of catching.**
3. **The types not already caught by preceding `catch` clauses on the same `try`.**

That applies to the `throw ex;` statement, not a mechanism where "the compiler test-runs the program to guess the value of `ex`". When the `try` body calls a method declaring `throws Exception`, the compiler may have to treat `Exception` as a checked type that can occur; precise rethrow **cannot automatically narrow an overly broad `throws` contract without static justification**.

### 3.1. `effectively final` in Single-Catch

~~~java
catch (Exception ex) {
    System.err.println(ex.getClass().getSimpleName());
    throw ex;
}
~~~

This is an **illustrative snippet that must be placed inside a valid `try/catch`**. There is no statement reassigning `ex`. Therefore, even without writing the `final` keyword, the single-catch parameter is considered **effectively final**.

These operations do not forfeit effectively final status: `ex.getMessage()`, `ex.getClass()`, passing `ex` to a logging function, creating an auxiliary variable like `String message = ex.getMessage()`, and `throw ex;`. They **use** the reference rather than assigning a new reference to `ex`.

You may also declare it explicitly:

~~~java
catch (final Exception ex) {
    throw ex;
}
~~~

In compliant code, both a parameter declared `final` and an *effectively final* parameter can benefit from precise rethrow.

### 3.2. `implicitly final` in Multi-Catch

~~~java
catch (IOException | ParseException ex) {
    throw ex;
}
~~~

This is an illustrative snippet. A multi-catch parameter is **implicitly final**, so `ex` cannot be reassigned. Multi-catch fits when you only want to catch the listed types and all share the same handling.

**Note:** single-catch `catch (Exception ex)` and multi-catch `catch (IOException | ParseException ex)` can both rethrow the exception itself, but they differ in **catch scope**. The `catch (Exception ex)` branch can also catch other `Exception` types, including unchecked exceptions, whereas the multi-catch above only catches subtypes corresponding to the two alternatives.

### 3.3. Must Rethrow the Exception Parameter Itself

~~~java
catch (Exception ex) {
    throw ex; // Form considered for precise rethrow
}
~~~

The following case is **not** inferred as rethrowing the catch parameter itself:

~~~java
catch (Exception ex) {
    Exception saved = ex;
    throw saved; // saved is a local variable with static type Exception
}
~~~

These are illustrative snippets rather than complete programs. In the second snippet, `saved` may hold the same runtime reference, but **the special precise-rethrow rule applies to a `catch` parameter thrown directly**, not automatically to a local variable of type `Exception`. Thus, throwing `saved` may require `throws Exception` or broader handling.

## 4. Complete, Compilable, and Runnable Java 21 Example

Create the file `src/main/java/demo/PreciseRethrowExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.text.ParseException;
import java.util.List;

public final class PreciseRethrowExample {
    private PreciseRethrowExample() {
    }

    static String load(String key) throws IOException, ParseException {
        try {
            if ("io".equals(key)) {
                throw new IOException("read failure");
            }
            if ("parse".equals(key)) {
                throw new ParseException("bad syntax", 0);
            }
            return "OK:" + key;
        } catch (Exception ex) {
            System.out.println("caught=" + ex.getClass().getSimpleName());
            throw ex;
        }
    }

    static String loadWithMultiCatch(String key)
            throws IOException, ParseException {
        try {
            if ("io".equals(key)) {
                throw new IOException("read failure");
            }
            if ("parse".equals(key)) {
                throw new ParseException("bad syntax", 0);
            }
            return "OK:" + key;
        } catch (IOException | ParseException ex) {
            throw ex;
        }
    }

    public static void main(String[] args) {
        for (String key : List.of("ready", "io", "parse")) {
            try {
                System.out.println(key + " -> " + load(key));
            } catch (IOException | ParseException ex) {
                System.out.println(key + " -> "
                        + ex.getClass().getSimpleName());
            }
        }
        try {
            System.out.println("multi -> "
                    + loadWithMultiCatch("io"));
        } catch (IOException | ParseException ex) {
            System.out.println("multi -> "
                    + ex.getClass().getSimpleName());
        }
    }
}
~~~

In the directory containing `src/`, compile with a JDK supporting `--release 21`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/PreciseRethrowExample.java
java -cp out demo.PreciseRethrowExample
~~~

Exact stdout output:

~~~text
ready -> OK:ready
caught=IOException
io -> IOException
caught=ParseException
parse -> ParseException
multi -> IOException
~~~

**Result analysis:**

- For `"ready"`, no exception occurs; `load` returns `"OK:ready"`.
- For `"io"`, `IOException` is thrown; `catch (Exception ex)` receives it, prints `caught=IOException`, and then `throw ex;` throws **that exact error object** up to `main`.
- For `"parse"`, the same cycle occurs with `ParseException`.
- Method `load` only has `throws IOException, ParseException`. This compiles because `ex` is effectively final and the compiler knows the two checked types that can arise from the `try` body.
- Method `loadWithMultiCatch` illustrates a narrower style in terms of catch scope; `throw ex;` is valid because `ex` is implicitly final in multi-catch.
- `List.of(...)` has existed since Java 9. The program intentionally runs on Java 21 to fit a modern JDK; that is not a requirement of the initial release version of the precise rethrow feature.

All errors in the example are constructed intentionally so the output is deterministic, independent of real files, network connections, locale, or clock.

## 5. When Does Inference Lose Precision? Reassigning the `catch` Variable

With single-catch, `catch (Exception ex)` **can** reassign the parameter if not declared `final`. But when doing so, `ex` is no longer *effectively final*, and the benefit of precise rethrow is lost.

The following file **intentionally fails to compile**, and should be kept separate at `src/main/java/demo/InvalidReassignedCatch.java`:

~~~java
package demo;

import java.io.IOException;
import java.text.ParseException;

public final class InvalidReassignedCatch {
    static void load(String key) throws IOException, ParseException {
        try {
            if ("io".equals(key)) {
                throw new IOException("read failure");
            }
            if ("parse".equals(key)) {
                throw new ParseException("bad syntax", 0);
            }
        } catch (Exception ex) {
            ex = new IOException("replacement");
            throw ex; // INTENTIONALLY INVALID: loses precise rethrow
        }
    }
}
~~~

Compile the invalid file separately (do not compile it together with the runnable example):

~~~sh
javac --release 21 -encoding UTF-8 -d out src/main/java/demo/InvalidReassignedCatch.java
~~~

Key error message on `javac`:

~~~text
error: unreported exception Exception; must be caught or declared to be thrown
~~~

This is a **diagnostic from compiler stderr**, not stdout of a runnable program. File path, line number, and caret marker may differ.

**Explanation:**

1. The assignment `ex = new IOException("replacement")` makes `ex` **no longer effectively final**.
2. When seeing `throw ex;`, the compiler must inspect the static type of `ex`, which is `Exception`, instead of applying the precise rethrow rule for a qualifying parameter.
3. The method only declares `throws IOException, ParseException`, which does not cover all checked `Exception` types, so an error is reported.
4. If changed to `throws Exception`, the code may compile, but the API contract is broadened. A better fix in this situation is **not to reassign `ex`** and to rethrow the original exception.

Even `ex = ex;` is still an assignment in source code and breaks the effectively final condition. When you genuinely want to change error semantics, **create a new exception object** and throw that object intentionally instead of mutating the `catch` parameter.

### 5.1. Adding Context Without Reassigning `ex`

~~~java
catch (Exception ex) {
    String detail = "Failed while loading request";
    System.err.println(detail + ": " + ex.getClass().getSimpleName());
    throw ex;
}
~~~

This is an illustrative snippet. `detail` is a separate variable. Using `ex` to log and rethrow does not lose *effectively final* status. In real systems, take care to avoid writing sensitive data into logs when `getMessage()` might contain user-supplied information.

### 5.2. When Changing the Error Type, Preserve `cause`

~~~java
catch (Exception ex) {
    throw new IllegalStateException("Loading failed", ex);
}
~~~

This is an illustrative snippet. `IllegalStateException` is an **unchecked** exception; the constructor accepts `ex` as `cause`, preserving the original root cause. However, do not turn every I/O, parse, or validation error into `IllegalStateException` just to avoid declaring checked exceptions. Choose a wrapper that matches the application contract and lets callers distinguish needed errors.

## 6. Important Boundaries When Applying Precise Rethrow

### 6.1. Analysis Is Static, Not Guessing From Runtime Values

~~~java
static void externalOperation() throws Exception {
    // An API with a broad error contract.
}
~~~

If `try` calls a method like this, the compiler must consider `Exception` per its `throws` declaration, even if at runtime you only ever observe `IOException`. Precise rethrow does not replace declaring accurate checked exceptions on called APIs.

### 6.2. Order of `catch` Branches Matters

~~~java
try {
    performOperation();
} catch (IOException ex) {
    handleIo(ex);
} catch (Exception ex) {
    throw ex;
}
~~~

This is an **illustrative snippet depending on the definitions of `performOperation` and `handleIo`**. Exceptions already caught by the preceding `catch (IOException ex)` are no longer among the exceptions rethrown by the subsequent `catch (Exception ex)` branch. The precise rethrow rule considers handlers already processed earlier, not just the type `Exception` on the parameter.

### 6.3. Not Every Variable Named `ex` Benefits from the Rule

The variable name does not matter. What matters is that the `throw` expression directly references a qualifying **`catch` parameter**. If you copy the reference to a local variable of type `Exception` and throw that variable, the compiler evaluates the new expression's type under normal rules.

### 6.4. Checked and Unchecked Remain Different

`IOException` and `ParseException` are checked exceptions. Meanwhile, `RuntimeException` subclasses, such as `IllegalArgumentException`, are not required to be declared in `throws`. `catch (Exception ex)` can also catch runtime exceptions, though it does not catch `Error` (since `Error` does not inherit from `Exception`).

Precise rethrow does not mean all runtime errors are accurately predicted or cannot escape the program. It is solely an exception-type analysis rule in Java.

### 6.5. `catch` Scope Should Match Actual Responsibility

If two specific error types need the same reaction, `catch (IOException | ParseException ex)` is usually clearer and more restricted in scope than `catch (Exception ex)`. Still, for a boundary layer tasked with logging and forwarding intentionally handled exceptions, an effectively final `catch (Exception ex)` can fit.

Do not widen every `catch` to `Exception` merely because precise rethrow lets the method keep a narrow `throws` declaration.

## 7. Short Decision Table

| Situation | Solution | Reason |
| --- | --- | --- |
| One checked error type, no change needed | `catch (IOException ex) { throw ex; }` | Easy to understand and accurate |
| Two types needing shared handling | `catch (IOException | ParseException ex) { throw ex; }` | Multi-catch is implicitly final and has clear catch scope |
| Logging multiple types then rethrowing as-is | Keep `ex` effectively final, `throw ex;` | Leverages precise rethrow |
| Need an extra message | Create a separate message/log variable | Avoids reassigning `ex` |
| Want to produce a business error type | Create a new exception with `cause=ex` | Preserves original error and intentionally changes contract |
| `try` calls an API declaring `throws Exception` | Review API contract or handle/declare accordingly | Compiler cannot guess a narrower set on its own |
| Single-catch has `ex = ...` | Avoid reassignment if precise rethrow is desired | `ex` is no longer effectively final |
| Copying `ex` to `Exception saved` then `throw saved` | Throw `ex` directly to keep precise analysis | The new variable is not a catch parameter |

## 8. Self-Check

**Question 1.** A `try` body by static analysis can only throw checked `IOException` and `ParseException`. Why can `catch (Exception ex) { throw ex; }` go with `throws IOException, ParseException`?

**Answer:** Because `ex` is effectively final and thrown directly. The compiler analyzes error types that can come from `try`, match the `catch`, and were not caught by earlier handlers, so `throws Exception` is not required.

**Question 2.** After adding `ex = new IOException("replacement");` in single-catch, why may `throw ex;` require `throws Exception`?

**Answer:** Because the parameter loses effectively final status. Then it is not inferred from the `try` body's error set; `throw ex;` is evaluated under the static type `Exception`.

**Question 3.** Can `ex` be reassigned inside `catch (IOException | ParseException ex)`?

**Answer:** No. A multi-catch parameter is implicitly `final`; an assignment is rejected at compile time.

**Question 4.** Does `catch (Exception ex) { Exception saved = ex; throw saved; }` get the same precise rule as `throw ex;`?

**Answer:** No. `saved` is just a local variable with static type `Exception`, not the exception parameter addressed by the JLS rule.

**Question 5.** Why should you not choose `catch (Exception ex)` in every case?

**Answer:** It has a broad catch scope. Choose `catch` according to responsibility and error-handling policy; precise rethrow only helps keep the checked exception contract accurate when rethrowing.

## 9. Checklist and Official Sources

- [ ] Distinguish the `catch` parameter's type from the checked exception set inferred for `throw ex;`.
- [ ] Keep single-catch parameters effectively final or explicitly declare `final` when aiming for precise rethrow.
- [ ] Remember that multi-catch parameters are implicitly final and cannot be reassigned.
- [ ] Do not assign `ex = ...`, not even `ex = ex`, just to change a message; create another variable or a wrapper exception if the contract requires it.
- [ ] Check checked exceptions that the `try` body can throw based on code and `throws` declarations of called methods.
- [ ] Account for preceding handlers; avoid overly broad `catch` when a specific scope is clearer.
- [ ] When wrapping an error, preserve `cause` when appropriate and avoid losing needed error information.
- [ ] Compile valid code and negative tests separately on a supported JDK.

**Official documentation (rules still apply):**

- [JLS SE 21 §11.2.2 — Exception Analysis of Statements](https://docs.oracle.com/javase/specs/jls/se21/html/jls-11.html#jls-11.2.2): precise rethrow for final/effectively final exception parameters.
- [JLS SE 21 §14.20 — The `try` Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20): single-catch, multi-catch, and implicitly final parameters.
- [JLS SE 21 §4.12.4 — final Variables](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.12.4): understanding `final` and `effectively final`.

This lesson uses only rules that still apply in modern Java; no old JDK 7 or legacy APIs are required.