# Restrictions on `var` in `catch` Parameters (Java 10 and Modern JDKs)

## 1. Rule to Remember

**You cannot declare a `catch` parameter using `var`.** The syntax `catch (var ex)` is a compile-time error in Java 10 and remains invalid in modern Java releases. This is a restriction of the **local-variable type inference** feature introduced in Java 10.

```java
// INVALID — error illustration only, do not place in a runnable program.
try {
    Integer.parseInt("abc");
} catch (var ex) {                // Compile-time error: var cannot be used as the catch type.
    System.out.println(ex.getMessage());
}
```

You must declare a **specific exception type** or **multiple explicit exception types** using multi-catch:

```java
// VALID — catching a single exception type.
try {
    Integer.parseInt("abc");
} catch (NumberFormatException ex) {
    System.out.println(ex.getClass().getSimpleName());
}
```

```java
// VALID — multi-catch, when the try block can throw both exception types.
try {
    readNumber();
} catch (java.io.IOException | NumberFormatException ex) {
    System.out.println(ex.getMessage());
}
```

In the multi-catch example above, `readNumber()` is an illustrative method name that could throw `IOException` or `NumberFormatException`; this snippet is **not a standalone program**. The lab section below provides a complete runnable file.

## 2. Why Is `catch (var ex)` Invalid?

`var` lets the compiler infer a **static type** from a local variable's initializer expression, such as `var count = 5;` being inferred as `int`. It does not turn Java into a dynamically typed language and does not mean "accept any type."

A `catch` parameter is an *exception parameter*, not a local variable declaration with an initializer. The language syntax requires:

```text
catch (ExceptionType ex) { ... }
catch (TypeA | TypeB ex) { ... }
```

`ExceptionType`, `TypeA`, and `TypeB` must be catchable class types (`Throwable` or a subclass). The compiler needs those explicit types to determine which exceptions are caught, check checked exceptions, and detect unreachable `catch` branches. There is no initializer expression at the `catch` parameter position for `var` to infer a type from.

According to the Java Language Specification, `CatchFormalParameter` uses a `CatchType` which is either a single class type or a union of class types. `var` is not part of that grammar. Therefore, no compiler option exists to automatically "guess" the type in `catch (var ex)` from statements inside `try`.

### Table Distinguishing Positions

| Position | Example | Valid? | Explanation |
| --- | --- | --- | --- |
| `catch` parameter | `catch (var ex)` | **No** | `catch` requires declaring exception type(s). |
| Single-type `catch` parameter | `catch (IOException ex)` | **Yes** | Exception type is explicitly declared. |
| Multi-catch parameter | `catch (IOException \| NumberFormatException ex)` | **Yes** | Declares a valid union of exception types, not `var` inference. |
| Variable inside a `catch` block | `var message = ex.getMessage();` | **Yes** | This is a local variable declaration **with an initializer**; inferred type is `String`, even though the runtime value may be `null`. |
| Resource variable in `try-with-resources` | `try (var reader = new BufferedReader(...))` | **Yes** | This is a resource variable with an initializer, where type inference is allowed. |
| Local variable inside `try` | `var number = Integer.parseInt("42");` | **Yes** | The initializer determines type `int`. |

The two easiest positions to confuse are the **`catch` parameter** and a **variable inside the `catch` body**:

```java
try {
    Integer.parseInt("not-a-number");
} catch (NumberFormatException ex) {     // Must write a specific type.
    var errorType = ex.getClass().getSimpleName(); // Allowed: local variable.
    System.out.println(errorType);
}
```

The code above prints `NumberFormatException`. Note that the short snippets in this section illustrate code **inside a method**; the complete program appears in the next section.

## 3. Runnable Lab: Single-Catch, Multi-Catch, and `var` in the Right Places

### 3.1. Preparation

Use a modern, vendor-supported JDK (such as a JDK 21 or 25 LTS distribution with security updates). All key syntax in the lab has been compatible since Java 10; reinstalling an outdated JDK 10 is unnecessary. Check your environment:

```bash
java -version
javac -version
```

Save the code below to **`CatchVarLimits.java`**. The filename must match the `public class` name.

### 3.2. Complete Program

```java
public class CatchVarLimits {
    public static void main(String[] args) {
        demoSingle();
        process("42", false);
        process("abc", false);
        process("99", true);
    }

    private static void demoSingle() {
        try {
            var age = Integer.parseInt("unknown");
            System.out.println(age);
        } catch (NumberFormatException ex) {
            var exceptionName = ex.getClass().getSimpleName();
            System.out.println("SINGLE: " + exceptionName);
        }
    }

    private static void process(String input, boolean failRead) {
        // var is valid here: reader is a resource variable with an initializer.
        try (var reader = new java.io.BufferedReader(newReader(input, failRead))) {
            var line = reader.readLine();
            var value = Integer.parseInt(line);
            System.out.println("OK: " + value);
        } catch (java.io.IOException | NumberFormatException ex) {
            // var is valid here: kind is a local variable inside the catch body.
            var kind = ex.getClass().getSimpleName();
            System.out.println("HANDLED: " + kind);
        }
    }

    private static java.io.Reader newReader(String input, boolean failRead) {
        if (!failRead) {
            return new java.io.StringReader(input);
        }

        // Only to simulate a read error without requiring an external file.
        return new java.io.Reader() {
            @Override
            public int read(char[] buf, int off, int len) throws java.io.IOException {
                throw new java.io.IOException("simulated read failure");
            }

            @Override
            public void close() {
            }
        };
    }
}
```

Compile and run from the directory containing the file:

```bash
javac CatchVarLimits.java
java CatchVarLimits
```

### 3.3. Standard Output (stdout)

```text
SINGLE: NumberFormatException
OK: 42
HANDLED: NumberFormatException
HANDLED: IOException
```

**Explanation of each call:**

1. `demoSingle()`: `Integer.parseInt("unknown")` throws `NumberFormatException`, and `catch (NumberFormatException ex)` catches that exact exception. `var exceptionName` is accepted because it has an initializer inside the `catch` **body**.
2. `process("42", false)`: `StringReader` reads `"42"`, parses successfully, and prints `OK: 42`. No `catch` branch runs.
3. `process("abc", false)`: reads `"abc"`, then `Integer.parseInt` throws `NumberFormatException`, handled by the multi-catch.
4. `process("99", true)`: a simulated `Reader` throws `IOException` on read, so the multi-catch catches it and prints `HANDLED: IOException`. No external file or OS-specific dependency is needed.

In `try (var reader = ...)`, the compiler infers `reader` as `BufferedReader` because the initializer returns a `BufferedReader` object. In `catch (IOException | NumberFormatException ex)`, the compiler knows **both caught exception types** from the union declaration; this is not `var` type inference. Meanwhile, `kind` is a normal local variable inferred as `String`.

## 4. Choosing an Appropriate `catch` Declaration

### 4.1. Catching a Specific Type

```java
try {
    var number = Integer.parseInt("oops");
    System.out.println(number);
} catch (NumberFormatException ex) {
    System.out.println("Input is not a valid integer");
}
```

This is usually the preferred option when you know clearly how an operation can fail. It preserves exact handling semantics and avoids masking unrelated errors. No cast on `ex` is needed when `NumberFormatException` is explicitly declared.

### 4.2. Multi-Catch When Multiple Exceptions Share Handling Logic

```java
try {
    runOperation();
} catch (java.io.IOException | java.sql.SQLException ex) {
    logFailure(ex);
}
```

`runOperation()` and `logFailure(ex)` are **illustrative method names**, not declared in the snippet above; only use this structure when operations inside `try` can throw the corresponding checked exception types.

Multi-catch avoids duplicating handling code when exception types with **no direct inheritance relationship between them** need identical handling. In the lab, `IOException` and `NumberFormatException` are a valid example. A multi-catch parameter has a static type equal to the common type determined by Java from the union alternatives, so methods called directly on `ex` must exist on that common type. `getMessage()` and `getClass()` are available for those exceptions.

A multi-catch parameter is treated as **`final`**: you cannot reassign `ex` inside the `catch` body. This is a multi-catch rule, unrelated to `var`:

```java
// INVALID — snippet below illustrates the error of reassigning a multi-catch variable.
try {
    operationThatMayThrow();
} catch (java.io.IOException | NumberFormatException ex) {
    ex = new java.io.IOException("replacement"); // Compile-time error: ex is implicitly final.
}
```

`operationThatMayThrow()` is only a placeholder for the error example, not a standalone method. With a normal single-catch, the variable is not automatically `final`, yet you should still avoid replacing the exception reference as it obscures the root cause.

### 4.3. `catch (Exception ex)` Is Valid but Requires Caution

```java
try {
    runTask();
} catch (Exception ex) {
    reportFailure(ex);
}
```

`runTask()` and `reportFailure(ex)` are illustrative. `Exception` is a valid explicit type, yet catching too broadly can lump unrelated failures into an inappropriate handler. In application code, prefer specific types or a multi-catch of exceptions that genuinely share the same handling policy; if catching broadly at an application layer boundary, have a proper logging, translation, or propagation strategy.

## 5. Common Compile-Time Errors

| Code | Problem | Fix |
| --- | --- | --- |
| `catch (var ex)` | `var` is not permitted in the catch formal parameter position. | `catch (NumberFormatException ex)` or an appropriate type. |
| `catch (IOException \| Exception ex)` | `IOException` is a subclass of `Exception`; the union contains overlapping alternatives. | Use `Exception` alone if you truly need broad catching, or list unrelated types. |
| `catch (IllegalArgumentException \| NumberFormatException ex)` | `NumberFormatException` extends `IllegalArgumentException`; invalid union. | Catch only `IllegalArgumentException`, or separate handlers with the specific one first. |
| `catch (String ex)` | `String` is not `Throwable` or a subclass. | Choose a valid exception type. |
| `catch (Exception ex) ... catch (IOException ex)` | The `IOException` branch after `Exception` is unreachable because `Exception` already catches all `IOException`s. | Place specific branches before general ones. |
| Reassigning `ex` in multi-catch | Multi-catch parameters are implicitly `final`. | Use another variable for new data; keep `ex` for error details. |

**Distinguishing checked and unchecked:** `IOException` is a checked exception; a `catch (IOException ex)` branch must correspond to the possibility of throwing that checked exception from `try` under Java's compilation rules. `NumberFormatException` is an unchecked exception (extending `RuntimeException`). These rules explain why declaring types in `catch` serves compile-time checking, not merely naming the exception object.

**Do not confuse with lambdas:** starting in Java 11, `var` is permitted in implicitly typed lambda parameters, such as `(var x) -> x + 1` when a target type exists. That rule **does not extend** to `catch` parameters. The Java 10 focus here is the restriction on local-variable type inference, which remains in force on modern JDKs.

## 6. Practice Exercises

**Exercise 1 — Fix invalid code.** Given:

```java
try {
    Integer.parseInt("12x");
} catch (var err) {
    System.out.println("Invalid number");
}
```

Fix **only the parameter declaration** so it compiles; predict the output and explain why `var` in `catch` is rejected. The answer for the declaration is `catch (NumberFormatException err)`; the output is `Invalid number`.

**Exercise 2 — Keep `var` in the right place.** Rewrite the body of `catch (NumberFormatException err)` to declare `var message = err.getMessage();` and print the error message. Verify that the compiler accepts `var` because it has an initializer and sits **inside** the `catch` block.

**Exercise 3 — Multi-catch and inheritance.** Consider these two declarations:

```java
catch (java.io.IOException | NumberFormatException ex)
catch (IllegalArgumentException | NumberFormatException ex)
```

These are **isolated syntax lines for analysis**, not standalone programs. Identify which is valid and explain: the first has two types on separate branches; the second includes `NumberFormatException`, a subclass of `IllegalArgumentException`, making it invalid.

**Exercise 4 — Test all branches.** Re-run `CatchVarLimits` after replacing `process("abc", false)` with `process("8", false)`. Predict that the third line becomes `OK: 8`. Keep the `process("99", true)` call to confirm the `IOException` branch still executes.

**Exercise 5 — Fix handler ordering.** If handling `NumberFormatException` separately and catching `Exception` for other errors, place `catch (NumberFormatException ex)` **before** `catch (Exception ex)`. Explain why reversing the order makes the specific branch unreachable.

### Post-Lesson Self-Assessment

- [ ] Can explain why `var` does not apply to `catch` parameters from Java 10 through modern JDKs.
- [ ] Can replace `catch (var ex)` with a `catch` declaring an appropriate explicit type.
- [ ] Can use `var` for local variables inside `try`/`catch` and resource variables with initializers.
- [ ] Can distinguish single-catch from multi-catch and avoid combining types with a parent–child relationship in a union.
- [ ] Know that multi-catch parameters are implicitly `final` and know how to order `catch` branches.
- [ ] Compiled/ran the lab, matched all four output lines, and understood the checked/unchecked branches.

## 7. Summary for Applying in Real Code

When reviewing compile-time errors involving `catch (var ex)`, identify the exception type that the handling logic actually needs to catch, and declare that type directly in the `catch` parameter. If multiple exception types share the same handling, use a valid multi-catch. You can continue using `var` inside the `catch` body for values computed from `ex`, as long as each variable has a clearly typed initializer. This rule remains applicable in modern JDKs; there is no need to use end-of-life Java 10 to test it.

### Standard References

- [OpenJDK JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286): scope of `var` when introduced in Java 10; exclusion of `catch` parameters.
- [Oracle – Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): describes local variable type inference and allowed locations.
- [Java Language Specification, §14.20 – The try Statement](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20): grammar of `CatchFormalParameter` and `CatchType`, multi-catch, and implicit `final`.
