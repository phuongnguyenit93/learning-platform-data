# Rule Against Reassigning the Multi-catch Parameter in Java

## 1. Goal and context

In exception handling, errors of different types may require **the exact same response**: logging the error, translating it into a failure result, adding context, and rethrowing. Since **Java 7**, the *multi-catch* syntax lets you write multiple exception types in a single `catch` clause, separated by `|`:

~~~java
try {
    // Task that may throw IOException or IllegalArgumentException
} catch (IOException | IllegalArgumentException ex) {
    // Shared handling for both error types
}
~~~

This is a syntax illustration, not a standalone program. The central rule: **the `ex` parameter in a multi-catch is implicitly `final`**. Therefore, you must not write a new assignment to `ex` inside the `catch` body, including assigning an exception of the same type or reassigning it to itself. This rule remains part of the modern Java language; this lesson uses **Java 21** for hands-on practice and does not require running an outdated JDK.

After this lesson, you will understand why `ex` cannot be reassigned, distinguish implicitly `final` from `effectively final`, know how to handle or wrap exceptions without destroying the original reference, and recognize common compile errors.

## 2. Reading a multi-catch declaration accurately

~~~java
catch (IOException | IllegalArgumentException ex) {
    System.out.println(ex.getMessage());
}
~~~

- `IOException` is a **checked** exception, typically occurring when an I/O operation fails.
- `IllegalArgumentException` is an **unchecked** exception, indicating an unacceptable argument/value. `NumberFormatException` is a subclass of `IllegalArgumentException`, so it is also caught by this clause.
- `|` in a `catch` declaration separates **alternative exception types**; it is **not** a boolean OR operator evaluating two boolean values.
- `ex` is **a single parameter** in the `catch` block. When a matching exception is thrown, `ex` references the actual exception object just caught.
- Only **one** `catch` body is executed for that exception; Java does not loop through the type alternatives.

Multi-catch shines when **the handling policy is identical** for every listed type. If an I/O error requires a retry while invalid data requires returning a validation error, two separate `catch` blocks are usually clearer in intent.

## 3. Why can't `ex` be reassigned?

Look at this **intentionally invalid snippet that does not compile**:

~~~java
try {
    throw new IOException("original");
} catch (IOException | IllegalArgumentException ex) {
    ex = new IOException("replacement"); // COMPILE ERROR
}
~~~

The Java 21 compiler reports:

~~~text
error: multi-catch parameter ex may not be assigned
~~~

Regardless of whether the new value's type is compatible, **assigning to a multi-catch parameter is itself prohibited**. The following statements are also invalid in the same context:

~~~java
// Inside catch (IOException | IllegalArgumentException ex):
// ex = null;           // Wrong: reassigning ex
// ex = ex;             // Wrong: even though the reference value does not change
// ex = otherException; // Wrong: cannot replace ex with another reference
~~~

The lines above are commented examples, not statements to run.

### 3.1. How does `implicitly final` differ from `effectively final`?

| Case | Can the parameter be reassigned? | Why? |
| --- | --- | --- |
| `catch (IOException \| IllegalArgumentException ex)` | **No** | `ex` is **implicitly** `final` under the multi-catch rule |
| `catch (final IOException ex)` | **No** | `final` is explicitly declared |
| `catch (IOException ex)` without `final` | **Yes**, if the assignment is type-compatible | Single-catch is not automatically `final` |
| `catch (IOException ex)` not reassigned in body | No actual reassignment; the parameter can be **effectively final** | This state depends on variable usage, not a `final` declaration |

For a **single-catch** (one exception type), the following code can compile, though you generally **should not** write it that way:

~~~java
catch (IOException ex) {
    ex = new IOException("replacement");
}
~~~

This is an illustrative snippet placed inside a suitable `try/catch`. Adding `final` to a single-catch parameter prohibits the assignment.

**Key distinction:** the JLS describes a multi-catch parameter as **implicitly final**, not merely “effectively final”. In a single-catch without `final`, the parameter can be *effectively final* if you never reassign it. Both states look alike in read-only code, yet the assignment-checking rules differ.

### 3.2. `final` locks the *reference*, not freezing the *object*

`final` prevents changing the reference value held in the `ex` variable. It does not make the `Throwable` object itself immutable and does not forbid:

~~~java
String message = ex.getMessage();
String typeName = ex.getClass().getSimpleName();
Throwable cause = ex.getCause();
~~~

These statements only read properties of the exception inside a `catch` body; they do not reassign `ex`. Some `Throwable` APIs can mutate object state (for example, adding a *suppressed exception*), which is separate from variable assignment rules. In normal error handling, **preserve the original exception**, preferring to read information or link it as `cause` rather than mutating it arbitrarily.

## 4. How to handle adding information without reassigning the parameter

### 4.1. Create separate result or message variables

~~~java
catch (IOException | IllegalArgumentException ex) {
    String kind = ex instanceof IOException ? "IO" : "INPUT";
    String description = kind + ": " + ex.getMessage();
    System.err.println(description);
}
~~~

This is an **illustrative snippet inside a `try/catch`**, not a standalone program. `kind` and `description` are new local variables. Assigning them does not affect the `ex` reference. An `instanceof` check distinguishes the error type when supplemental information is needed, while shared handling steps stay in one block.

If the logic for each type begins to diverge significantly, split into two separate `catch` clauses to avoid one block with too many branches.

### 4.2. Wrap the exception while preserving the original cause

If the current layer wants to report the error as an exception with application-level semantics:

~~~java
catch (IOException | IllegalArgumentException ex) {
    throw new IllegalStateException("Cannot process request", ex);
}
~~~

This is an illustrative snippet. The new `IllegalStateException` receives `ex` as its **cause**, preserving the causal chain so the caller can investigate the original error. You do not need (and are not allowed) to do this:

~~~java
// Wrong in multi-catch:
// ex = new IllegalStateException("Cannot process request", ex);
~~~

**Design note:** Not every exception should be turned into `IllegalStateException`. Choose a new exception type that is meaningful to the calling layer; avoid “wrapping” errors just to lose classification details. If you want to keep propagating the original exception upward, consider `throw ex;` and declare an appropriate `throws` clause.

### 4.3. Rethrow `ex` without reassigning it

~~~java
static int parseOrThrow(String text) throws IOException {
    try {
        if ("io".equals(text)) {
            throw new IOException("read failure");
        }
        return Integer.parseInt(text);
    } catch (IOException | IllegalArgumentException ex) {
        throw ex;
    }
}
~~~

This is an **illustrative method**, not a standalone file. `throw ex;` reuses the existing exception reference; it does **not** reassign the parameter. With the compiler's *precise rethrow* analysis, declaring `throws IOException` suffices for the checked exception in this example; `IllegalArgumentException` is unchecked so it does not have to be listed in `throws`. This does not alter the `final` rule.

If the calling method needs to handle specific exceptions, consider declaring and propagating the checked exception rather than turning every error into a generic runtime exception.

## 5. Complete and runnable Java example

The example generates two error groups **deterministically** for testing. The `IOException` branch is deliberately thrown upon receiving the keyword `"io"` to simulate an I/O error; this is a simulated scenario, not a real file read. `Integer.parseInt` can throw `NumberFormatException` (an `IllegalArgumentException`). If the number is negative, the program throws `IllegalArgumentException` directly.

Create `src/main/java/demo/MultiCatchParameterExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.util.List;

public final class MultiCatchParameterExample {
    private MultiCatchParameterExample() {
    }

    static String parse(String input) {
        try {
            if ("io".equals(input)) {
                throw new IOException("simulated I/O failure");
            }
            int value = Integer.parseInt(input);
            if (value < 0) {
                throw new IllegalArgumentException("negative number");
            }
            return "OK:" + value;
        } catch (IOException | IllegalArgumentException ex) {
            String category = ex instanceof IOException ? "IO" : "INPUT";
            return "ERROR:" + category + ":" + ex.getClass().getSimpleName();
        }
    }

    public static void main(String[] args) {
        for (String input : List.of("21", "oops", "-2", "io")) {
            System.out.println(input + " -> " + parse(input));
        }
    }
}
~~~

Use a JDK whose compiler supports `--release 21`. From the directory containing `src/`, run:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/MultiCatchParameterExample.java
java -cp out demo.MultiCatchParameterExample
~~~

Exact stdout:

~~~text
21 -> OK:21
oops -> ERROR:INPUT:NumberFormatException
-2 -> ERROR:INPUT:IllegalArgumentException
io -> ERROR:IO:IOException
~~~

**Explanation:**

1. `"21"` parses to the integer 21 with no exception, producing `OK:21`.
2. `"oops"` is not a valid decimal integer literal for `Integer.parseInt`, so it throws `NumberFormatException`; the multi-catch catches it because it is a subtype of `IllegalArgumentException`.
3. `"-2"` parses into a negative number, causing the validation branch to throw `IllegalArgumentException`.
4. `"io"` triggers the simulated `IOException`.
5. All three error cases pass through **a single `catch`**. The program checks the exception type with `instanceof` to build a label and only **reads** `ex.getClass().getSimpleName()` without reassigning the parameter.
6. `List.of(...)` is a modern API (from Java 9); this lesson deliberately tests the entire program at the Java 21 level. The multi-catch syntax itself has existed since Java 7 and remains useful today.

## 6. Mandatory compile-failure experiment

To verify that this is a **compiler error** rather than a runtime exception, create a **separate** file `src/main/java/demo/InvalidReassignment.java`:

~~~java
package demo;

import java.io.IOException;

public class InvalidReassignment {
    void run() {
        try {
            throw new IOException("original");
        } catch (IOException | IllegalArgumentException ex) {
            ex = new IOException("replacement"); // INTENTIONALLY INVALID
        }
    }
}
~~~

Compile the error-demonstration file separately; **do not include it in the compile command for the valid program above**:

~~~sh
javac --release 21 -encoding UTF-8 -d out src/main/java/demo/InvalidReassignment.java
~~~

The expected result is that `javac` exits **non-zero** with the core error message:

~~~text
error: multi-catch parameter ex may not be assigned
~~~

Line numbers, file paths, and caret `^` formatting in the full message may vary with code position or compiler version. This is **not** stdout of a Java program, but a compiler diagnostic printed to stderr; there is no valid program to run from this file. To fix it, remove the assignment, declare a new variable, or wrap the exception as `new IllegalStateException("...", ex)`.

## 7. Related rules that are easily confused

### 7.1. Exception types in a multi-catch cannot have a parent–child relationship

The following snippet is **invalid**:

~~~java
// Intentionally wrong: FileNotFoundException is a subtype of IOException
catch (IOException | java.io.FileNotFoundException ex) {
    // ...
}
~~~

Because `IOException` already covers `FileNotFoundException`, you cannot place both in one multi-catch. Choose `catch (IOException ex)` for unified handling, or use two `catch` clauses ordered from specific to general when policies differ.

The form used in the complete example, `catch (IOException | IllegalArgumentException ex)`, is valid because the two alternatives do not inherit from one another.

### 7.2. `ex` does not automatically expose every specialized method of the type alternatives

The declared type of a multi-catch parameter is computed from the **least upper bound** of the exception types (per the JLS), not “you can call any method from any individual type”. Methods like `getMessage()`, `getCause()`, and `getClass()` are safe because they exist on the common type. If behavior available only on a specific subtype is needed, use an explicit type check or split the `catch` blocks.

Illustrative example using pattern matching `instanceof` in modern Java:

~~~java
catch (IOException | IllegalArgumentException ex) {
    if (ex instanceof IOException ioError) {
        System.err.println("I/O: " + ioError.getMessage());
    } else {
        System.err.println("Input: " + ex.getMessage());
    }
}
~~~

This is an illustrative snippet, not a standalone runnable file. `ioError` is a new pattern variable in the true branch, not an assignment to `ex`. Pattern matching is not required if you only want to branch with `instanceof IOException` as in the runnable example.

### 7.3. `final` does not force you to catch every exception

Multi-catch must match the exceptions throwable from `try` under Java's exception-checking rules. Checked exceptions must be thrown or properly declared/handled. Do not broadly catch `Exception` just to avoid a `throws` declaration when the business logic needs error differentiation. Do not catch `Error` to “swallow” serious system failures as if they were ordinary input errors.

### 7.4. Avoid altering error meaning by losing `cause`

If you want to create a new error, do not just write a message without attaching the cause and discard the `ex` reference:

~~~java
// Less informative in many situations:
throw new IllegalStateException("Cannot process request");

// Contextual and preserves cause:
throw new IllegalStateException("Cannot process request", ex);
~~~

These two lines are illustrative options **inside `catch`**, not two sequential statements to run together. Preserving `cause` aids root-cause analysis, stack traces, and error chains, while avoiding exposing sensitive exception data directly to users.

## 8. When to choose multi-catch, when to split clauses?

| Situation | Appropriate choice | Reason |
| --- | --- | --- |
| Two error types require the same response | `catch (A \| B ex)` | Avoids duplicate code and keeps a unified policy |
| Error A is retryable, error B must report bad input | Two separate `catch` clauses | Inherently different handling |
| Light classification needed for logging/result | One multi-catch and `instanceof` if clear | Still works with the `final` reference |
| Need an exception with a contextual message | Create a new wrapper with `cause=ex` | Does not reassign `ex` |
| Want to propagate the original error to caller | `throw ex;` and declare appropriately | Preserves the original error object |
| Listed types have a subtype relationship | Remove redundant type or split `catch` appropriately | Avoids compile error |
| Tempted to assign `ex = ...` | Do not; use a new local variable | Multi-catch parameter is implicitly final |

Put clarity ahead of reducing line count. Multi-catch is valuable when **the shared action is genuinely identical**; do not force differently handled errors into one branch just to write fewer `catch`es.

## 9. Self-check

**Question 1.** Does `catch (IOException | IllegalArgumentException ex) { ex = null; }` compile?

**Answer:** No. The reason is **reassigning a multi-catch parameter**, not because `null` specifically has the wrong type.

**Question 2.** Can you write `ex.getMessage()` or pass `ex` to an error-handling function?

**Answer:** Yes, if the function accepts a compatible parameter type. Reading or passing the reference is not reassignment. `final` applies to the parameter variable, not forbidding use of that object.

**Question 3.** Can you write `catch (IOException | FileNotFoundException ex)`?

**Answer:** No. `FileNotFoundException` extends `IOException`; multi-catch alternatives cannot have a subtype relationship. Catch only `IOException` or split into appropriate blocks.

**Question 4.** What is the difference between `catch (IOException ex)` and `catch (IOException | IllegalArgumentException ex)`?

**Answer:** Single-catch is not automatically `final`; multi-catch has an implicitly `final` parameter. In a single-catch, the parameter can be *effectively final* if not reassigned. Being allowed to reassign in a single-catch **does not mean you should do so**.

**Question 5.** You want to throw a new business exception while keeping the original information. What is the right way?

**Answer:** Create a new exception and pass `ex` to the constructor accepting `cause`, e.g., `throw new IllegalStateException("Cannot process request", ex);`. Do not assign the new exception to `ex`.

## 10. Checklist and reference documentation

- [ ] Combine only exception types that do not inherit from one another and share a handling policy.
- [ ] Recognize that `ex` in multi-catch is `implicitly final`; **do not** reassign it, whether to `null`, itself, or a new exception.
- [ ] When a different result or message is needed, declare a new variable without losing the original reference.
- [ ] When wrapping errors, preserve `cause` when that is the proper way to carry details; when propagating, use `throw ex;`.
- [ ] Do not confuse multi-catch with single-catch and *effectively final*.
- [ ] Call only methods valid on the common type or explicitly branch by type.
- [ ] Compile the runnable example with `javac --release 21`; treat the reassignment example as a **negative compile test**, not production code.

Official documentation:

- [Java Language Specification SE 21 — §14.20 The `try` Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20): rule for implicitly final multi-catch parameters, reassignment, and validation of alternative exception types.
- [Dev.java — Catching and Handling Exceptions](https://dev.java/learn/catching-and-handling-exceptions/): multi-catch syntax and notes on the `final` parameter.
- [JLS SE 21 — §4.12.4 final Variables](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.12.4): contrasting `final` with `effectively final`.

The syntax in this lesson is Java knowledge that still applies; practice on a modern JDK rather than relying on an outdated Java 7 installation.
