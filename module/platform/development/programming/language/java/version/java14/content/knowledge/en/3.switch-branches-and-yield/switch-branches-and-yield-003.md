# Branches Throwing Exceptions Instead of Returning Values in Switch Expressions (Java 14+)

## 1. Core Rule: A Switch Expression Can Return a Value **or Throw an Exception**

A `switch expression` is used in a position that requires **a value**, such as the right-hand side of an assignment or after `return`:

~~~java
String message = switch (status) {
    case READY -> "Ready";
    case RUNNING -> "Processing";
    case REJECTED -> throw new IllegalStateException("Request rejected");
};
~~~

In the first two branches, the `switch` expression completes normally and produces a `String`. When `status == REJECTED`, the last branch executes `throw`: value computation **completes abruptly with an exception**; no `String` value is ever produced to assign to `message`.

This is completely valid in Java 14 and later (`switch expression` is a standard feature, with no preview flag needed). A branch of a switch expression must:

- Provide a value via an expression after `->`, such as `case READY -> "OK";`;
- Or, inside a block `{ ... }`, complete with `yield <value>;`;
- Or complete abruptly with an exception via `throw`.

This is a **control-flow rule**, not a claim that every exception is a good business choice. Throw an exception when the state genuinely precludes producing a result or when the operation fails; for normal states, prefer returning a meaningful result.

## 2. Valid Syntax: Direct Throw, Throw Inside a Block, and Yield

The `case ... ->` switch syntax supports three forms on the right-hand side: an expression, a `throw` statement, or a statement block. Thus the following two forms are equivalent for throwing an exception:

~~~java
case REJECTED -> throw new IllegalStateException("Cannot process");
~~~

~~~java
case REJECTED -> {
    throw new IllegalStateException("Cannot process");
}
~~~

A block is useful when you need to log, compute error details, or check a condition before `throw`. For example, when a branch **may** return a result or may fail, use `yield` on the success path and `throw` on the failure path:

~~~java
enum Status { OK, FAILED }

static int toCode(Status status, boolean failFast) {
    return switch (status) {
        case OK -> 200;
        case FAILED -> {
            if (failFast) {
                throw new IllegalStateException("Operation failed");
            }
            yield 500;
        }
    };
}
~~~

The snippet above assumes it is placed inside a class with `enum Status` as declared. With `FAILED` and `failFast == true`, the exception escapes; otherwise, `yield 500` terminates the branch with an integer value. No branch falls off the end of the block without a value.

**Key differences:**

| Construct | Effect on switch expression |
| --- | --- |
| `case OK -> 200;` | Supplies the value `200` as the expression result |
| `case OK -> { yield 200; }` | Supplies the value `200` out of the branch block |
| `case FAILED -> throw new RuntimeException(...);` | Completes abruptly, transferring control via the exception mechanism |
| `case FAILED -> { throw new RuntimeException(...); }` | Same, but inside a block |
| `case FAILED -> { /* log only */ }` | Invalid if the block can complete normally without `yield`/`throw` |

Do **not** write `yield throw new ...`: `throw` is a statement, not a value-bearing expression to `yield`. Also do not use `break` to return a result from a switch expression.

## 3. Complete Program Running on Java 17+

The example below combines all three branch types: returning a direct value, returning a value via `yield`, and throwing an exception. It also demonstrates both **unchecked** and **checked** exceptions.

Save with the exact file name `SwitchThrowBranchDemo.java`, using UTF-8 encoding:

~~~java
import java.io.IOException;

public class SwitchThrowBranchDemo {
    enum RequestState {
        READY, RUNNING, REJECTED
    }

    enum Source {
        CACHE, REMOTE
    }

    static String message(RequestState state) {
        return switch (state) {
            case READY -> "Ready";
            case RUNNING -> {
                String prefix = "In";
                yield prefix + " progress";
            }
            case REJECTED -> throw new IllegalStateException(
                "Request has been rejected"
            );
        };
    }

    static int loadCount(Source source) throws IOException {
        return switch (source) {
            case CACHE -> 3;
            case REMOTE -> throw new IOException(
                "Unable to read remote source"
            );
        };
    }

    public static void main(String[] args) {
        for (RequestState state : RequestState.values()) {
            try {
                System.out.println(state + ": " + message(state));
            } catch (IllegalStateException ex) {
                System.out.println(
                    state + ": ERROR - " + ex.getMessage()
                );
            }
        }

        try {
            System.out.println("CACHE: " + loadCount(Source.CACHE));
            System.out.println("REMOTE: " + loadCount(Source.REMOTE));
        } catch (IOException ex) {
            System.out.println(
                "REMOTE: ERROR - " + ex.getMessage()
            );
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 SwitchThrowBranchDemo.java
java SwitchThrowBranchDemo
~~~

Standard output:

~~~text
READY: Ready
RUNNING: In progress
REJECTED: ERROR - Request has been rejected
CACHE: 3
REMOTE: ERROR - Unable to read remote source
~~~

**Execution flow explanation:**

1. For `READY`, the branch returns `"Ready"`; `System.out.println` receives the string and prints the result.
2. For `RUNNING`, execution enters the block, creates `prefix`, and `yield`s the string `"In progress"`.
3. For `REJECTED`, `IllegalStateException` is thrown **before** `println` finishes evaluating its argument. The `catch` block handles the exception and prints the error message; no fake success line is printed.
4. For `CACHE`, `loadCount` returns `3`. For `REMOTE`, `IOException` occurs; the string concatenation `"REMOTE: " + loadCount(...)` does not complete, so only the line printed by `catch` appears.

The statement `return switch (...) { ... };` returns a value **only when** the selected branch produces a value; it does not require every call to the method to return normally. If the exception is not caught at the call site, it continues propagating up the call stack under normal Java rules.

## 4. Checked and Unchecked Exceptions: Throw Does Not Remove Handling Obligations

A `throw` branch may throw both unchecked exceptions (such as `IllegalStateException`, `IllegalArgumentException`) and checked exceptions (such as `IOException`). **A switch expression creates no special exception to Java's checked exception rules.**

- `IllegalStateException` is unchecked; the `message` method does not have to declare `throws IllegalStateException`, though callers can still `catch` it.
- `IOException` is checked; `loadCount` in the program above declares `throws IOException`, and the calling code has `catch (IOException ex)`. Removing both the declaration and handling prevents compilation.
- The exception type should convey the failure cause. `IllegalArgumentException` fits invalid arguments; `IllegalStateException` fits a state that forbids the operation; `IOException` fits I/O errors. Do not throw one generic exception for every situation if doing so loses information needed for handling.

Principle example:

~~~java
// Valid if the method declares throws IOException,
// or handles IOException directly inside the method:
case REMOTE -> throw new IOException("Connection failed");
~~~

Using `throw` **does not change the branch's result type** to `IOException`. This branch produces no value; the branches that actually return values determine the type with which the switch expression must be compatible at its usage site.

## 5. Exhaustiveness Remains Mandatory

For a switch expression, the compiler requires that **every possible selector value be covered**. A `throw` branch counts as valid handling for a specific case; it does not automatically make enum constants **missing a case** count as handled.

In the program in section 3, `RequestState` has only `READY`, `RUNNING`, and `REJECTED`, so three cases suffice. If `CANCELED` is added to the enum without updating `message` and without `default`, recompiling fails because the switch expression is not exhaustive. Having `throw` in `REJECTED` does not resolve this omission.

You can write `default -> throw new IllegalArgumentException("Unknown state");` when you want to reject all unrecognized values. However, for an enum representing a fixed set of business states, **listing every case and omitting default when unnecessary** often helps the compiler report when a new constant needs a handling decision. If `default` is present, new constants may silently fall into the throwing branch without a compile error, even when business logic wants to handle them explicitly.

Intentional choice example:

~~~java
enum PaymentResult { SUCCESS, DECLINED, ERROR }

static String receipt(PaymentResult result) {
    return switch (result) {
        case SUCCESS -> "Paid";
        case DECLINED -> "Declined";
        case ERROR -> throw new IllegalStateException(
            "Cannot generate receipt when handling error"
        );
    };
}
~~~

This example is an illustrative method snippet placed in a class with enum `PaymentResult` as declared. Throwing an exception for `ERROR` is appropriate only if the business contract truly forbids generating a receipt in that state. If `ERROR` must display a label to the user, return an appropriate string instead of throwing.

## 6. Common Compile Errors

The following error examples **intentionally do not run** and serve to distinguish valid from invalid syntax. Assume `enum State { OK, FAIL }` and a variable `state` of type `State`.

**Error 1 — A block can finish without producing a value:**

~~~java
String label = switch (state) {
    case OK -> "OK";
    case FAIL -> {
        System.out.println("No result");
        // Missing yield or throw: compile error.
    }
};
~~~

Even though a message is printed, the `FAIL` branch neither returns a result nor terminates with an exception. To treat this as a real error, add `throw new IllegalStateException("No result");`; if it is a valid scenario, use `yield "Failed";`.

**Error 2 — Creating an exception without throwing it:**

~~~java
String label = switch (state) {
    case OK -> "OK";
    case FAIL -> new IllegalStateException("Failed");
};
~~~

This is an **object creation expression**, not a `throw`. One branch returns `String` while the other returns `IllegalStateException`; the result is incompatible with assigning to `String`. Fix it to `case FAIL -> throw new IllegalStateException("Failed");`.

**Error 3 — Unreachable statement after throw:**

~~~java
String label = switch (state) {
    case OK -> "OK";
    case FAIL -> {
        throw new IllegalStateException("Failed");
        // yield "Recover"; // Uncommenting makes this unreachable code.
    }
};
~~~

Because an unconditional `throw` already terminates the branch, any executable statement after it on the same path is unreachable; `javac` reports `unreachable statement`. To allow two paths, put `throw` inside a condition and leave `yield` on the remaining path, as in section 2.

**Error 4 — Using return/break instead of yield:**

Inside the branch body of a switch **expression**, `return` is not a way to provide the expression's value and cannot jump across the expression to exit the method; `break` likewise cannot exit a switch expression. When a block branch needs to produce a result, write `yield value;`. When reporting an error, write `throw ...;`.

**Error 5 — Forgetting to terminate an expression after return or assignment:**

~~~java
static String result(State state) {
    return switch (state) {
        case OK -> "OK";
        case FAIL -> throw new IllegalStateException("Failed");
    }; // Semicolon terminates the return statement.
}
~~~

The `;` after `}` is required because the entire `return switch (...) { ... };` is a `return` statement. The semicolons after individual `->` branches are also part of the syntax in these examples.

## 7. Exception Catching Site and Expression Atomicity

When a branch throws an exception, the expression surrounding it does not complete either. For example:

~~~java
String text = "Result: " + switch (state) {
    case OK -> "success";
    case FAIL -> throw new IllegalStateException("Broken");
};
System.out.println(text);
~~~

If `state == FAIL`, string concatenation does not complete, the assignment to `text` does not occur, and the `println` line afterward does not execute along the normal flow. The exception continues propagating to an appropriate outer `catch` (if one exists).

For APIs, choose a sensible **exception-catching boundary**: internal layers can `throw` to preserve error details; orchestration layers, controllers, or UI-facing layers can catch errors and translate them into appropriate results or API responses. Avoid catching immediately inside the branch just to hide a failure, or returning `null` so callers struggle to identify the cause.

If a method mutates data or triggers side effects before throwing (logging, sending network requests, updating a database), throwing an exception **does not automatically undo** those effects. Transactions or compensation must be designed separately according to the application context.

## 8. `null` Values and Valid-but-Undesired States

Covering all enum constants does not mean `null` is handled. On Java 17, passing `null` into a normal enum `switch` throws `NullPointerException` before matching any value branch. To report a clear error, validate the input first:

~~~java
static String requireMessage(RequestState state) {
    if (state == null) {
        throw new IllegalArgumentException("state must not be null");
    }
    return message(state);
}
~~~

This snippet uses the enum and `message` method defined in the program in section 3; it is a supplementary example in the same class.

Starting in Java 21, `case null -> ...` syntax is a standard feature and can be used inside a switch expression to handle null directly in the switch. This is an option for Java 21+ projects and **should not be used directly in examples meant to run on Java 17**. A plain `default` branch should not be treated as a null-catching mechanism in a standard switch.

Distinguish two cases:

- **Valid state representing a failure outcome:** for example, `DECLINED` may be a normal business outcome. In that case, return a value representing the rejection.
- **Invalid state for the current computation:** for example, calling a receipt-generation function when the system lacks required data. Here an intentional `throw` makes the method contract clear.

Overusing `throw` for every unhappy state makes business flows harder to follow and forces callers to handle exceptions for cases better modeled as values.

## 9. Checklist When Writing or Reviewing

1. Are all selector values covered by `case`/`default` according to the switch expression exhaustiveness rules?
2. On **every path** inside a branch block, does execution either `yield` a valid value or `throw`?
3. Does `throw` represent a genuine failure per the method contract, rather than arbitrarily replacing a normal business outcome?
4. Are the exception type and message accurate enough for callers to handle? For checked exceptions, is it caught or declared with `throws`?
5. Does calling code understand that surrounding expressions and computations will not complete if a branch throws?
6. Have you decided how `null` is handled, how updates work when new enum constants are added, and tested both value-returning and throwing branches?
7. If a branch performs side effects before throwing an exception, have you considered whether rollback/compensation is needed?

## 10. Practice Exercises

**Exercise 1 — Choosing yield or throw.** Extend `RequestState` in section 3 with `PAUSED`. Depending on the business contract, return `"Paused"` or throw an exception with a clear message. Recompile to see the compiler require updating the switch expression when there is no default.

**Exercise 2 — Conditional branch.** Write `toCode(Status status, boolean failFast)` per section 2. Call it twice with `FAILED, true` and `FAILED, false`; observe one transferring control to `catch` and the other returning `500`.

**Exercise 3 — Checked exception.** Remove `throws IOException` from `loadCount` and observe the compile error. Then restore it and explain why `case CACHE -> 3` remains usable even though another branch can throw `IOException`.

## Official Resources

- [Oracle — Switch Expressions (Java 21)](https://docs.oracle.com/en/java/javase/21/language/switch-expressions-and-statements.html): `->` branch forms, `yield`, `throw`, and completion rules.
- [Oracle — Switch Expressions and Statements (Java 26)](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html): updated guidance on switch and exhaustiveness.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): design and standardization of the feature in Java 14.
- [Java Language Specification — Switch Expressions (Java 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28): expression semantics, `yield` branches, and abrupt completion.