# How `throw` Branches Interact with Result Type Inference in `switch` Expressions (Java 14+)

## 1. The problem to understand

When using `switch` as a **value-producing expression**, Java must determine the type of the entire expression in order to check an assignment, return value, or method argument. Some branches may not produce a value because they **throw an exception**:

~~~java
String label = switch (state) {
    case READY -> "Ready";
    case RUNNING -> "Running";
    case REJECTED -> throw new IllegalStateException("Rejected");
};
~~~

Even though `REJECTED` throws an `IllegalStateException` object, Java **does not try to unify `String` with `IllegalStateException` to infer the type of `switch`**. `throw new ...` is a **`throw` statement**, which causes execution to complete abruptly. It does not produce an `IllegalStateException` value as the result of the `switch expression`.

In the example, only `"Ready"` and `"Running"` are **result expressions**. The `throw` branch is still a valid control-flow branch, but it contributes no type to the set of result expressions.

Distinguish three independent questions:

1. **Coverage (`exhaustiveness`):** Do the `case`/`default` labels handle every possible selector value?
2. **Branch completion:** Does each path in a branch yield a value via an expression/`yield` or complete abruptly (such as via `throw`)?
3. **Result type:** Are the **expressions that actually produce values** compatible with the required type or capable of inferring a common type under language rules?

A `throw` satisfies question 2, but does not by itself satisfy questions 1 and 3.

## 2. Which expressions exactly are considered during type inference?

According to **Java Language Specification, §15.28.1**, the constructs counted as *result expressions* are:

- The expression on the right-hand side of a rule `case X -> expression;`, e.g., `case READY -> "OK";`.
- The expression inside `yield expression;` targeting the `switch expression` under consideration, e.g., `case RUNNING -> { yield "Running"; }`.

Conversely:

- `case REJECTED -> throw new IllegalStateException(...);` has **no** result expression.
- `case REJECTED -> { throw new IllegalStateException(...); }` also has **no** result expression.
- `case RUNNING -> { if (invalid) throw ...; yield "OK"; }` **has** one result expression, `"OK"`, because `yield` is the value-producing path.

Illustrative example inside a method with variable `state` of an appropriate enum type:

~~~java
String result = switch (state) {
    case READY -> "ready";
    case RUNNING -> {
        if (needsRetry) {
            throw new IllegalStateException("Please retry");
        }
        yield "running";
    }
    case REJECTED -> throw new IllegalArgumentException("Input rejected");
};
~~~

Here the set of result expressions is `"ready"` and `"running"`. The `needsRetry` condition and the exception-throwing paths only determine **whether a value is produced at runtime**; they do not introduce a new result type.

**Important note:** Java also requires a `switch expression` to have **at least one** result expression. If **every branch is a `throw`**, even if the `case` labels are exhaustive, the program still hits a **compile error** because there are no result expressions to type. This rule is analyzed in section 6.

## 3. Two typing mechanisms: target-typed and self-typed

### 3.1. Target-typed switch expression (poly expression)

When a `switch expression` appears in an **assignment context** or an **invocation context**, it is a *poly expression* if that context provides a target type `T`. Java checks whether **each result expression** is compatible with `T`. The type of the entire poly switch expression is `T`.

Example:

~~~java
String text = switch (state) {
    case READY -> "ready";
    case RUNNING -> "running";
    case REJECTED -> throw new IllegalStateException("rejected");
};
~~~

The target type here is `String`. Both string expressions are valid; the throwing branch has no value that needs conversion to `String`, so it causes no type error.

Similarly, `return switch (...) { ... };` in a method returning `String` uses the method's return type as the target type; when passing a switch expression to a method whose parameter is resolved as `String`, that parameter also supplies an appropriate target-type context.

Illustrative snippet:

~~~java
static String describe(State state) {
    return switch (state) {
        case READY -> "ready";
        case RUNNING -> "running";
        case REJECTED -> throw new IllegalStateException("rejected");
    };
}
~~~

The snippet assumes `State` is an enum declaring all three constants. The method type is `String`; there is no requirement for `IllegalStateException` to be compatible with `String`.

Target typing also supports checking **numeric types valid under assignment**, including certain constant narrowing conversions:

~~~java
byte small = switch (state) {
    case READY -> 10;
    case RUNNING -> 20;
    case REJECTED -> throw new IllegalStateException("rejected");
};
~~~

The numbers `10` and `20` are `int` constants within the `byte` range, so they are allowed in an assignment context to `byte`. The `throw` branch has no value needing conversion to `byte`. Changing `RUNNING` to `200` makes that branch incompatible with target type `byte`, even though the `throw` branch is still present.

### 3.2. Self-typed switch expression (standalone expression)

When there is no target-type context as above, the `switch expression` is a **standalone expression**. Java infers the type from the result expressions using the rules for same type, `boolean`/`Boolean`, numeric promotion, boxing, and least upper bound of reference types.

A typical example is variable initialization with `var`:

~~~java
var count = switch (state) {
    case READY -> 1;
    case RUNNING -> 2L;
    case REJECTED -> throw new IllegalStateException("rejected");
};
~~~

For `READY`, the result is an `int` expression (`1`); for `RUNNING`, the result is `long` (`2L`). Because all result expressions are numeric, numeric promotion determines the switch type to be **`long`**, and `var count` infers **`long`**. The `throw` branch does not give `count` an exception type.

Point to remember: `var` does not propagate a concrete target type into the initializer the way `String x = ...` does; the local type is inferred from **the initializer's type**. Having a `throw` branch does not let `var` bypass type inference rules on the value-producing branches.

### 3.3. Comparison table

| Form | Source determining the type | Role of the `throw` branch |
| --- | --- | --- |
| `String x = switch (...)` | Target type `String` | Not a result expression |
| `return switch (...)` in a method returning `String` | Return type `String` | Not a result expression |
| `acceptString(switch (...))` | Parameter type `String` in invocation context | Not a result expression |
| `var x = switch (...)` | Remaining result expressions of the switch | Contributes no type |
| `long x = switch (...)` | Target type `long` and valid conversions | Contributes no type |

Do not memorize that "Java simply picks the type of the first non-throw branch": Java **inspects all** result expressions according to the mechanism appropriate for the context.

## 4. Complete runnable program on Java 17+

This example separates type inference with `var`, target-type checking in `return`, and generic inference with `List<String>`.

Save as **`SwitchThrowTypingDemo.java`**, using UTF-8:

~~~java
import java.util.List;

public class SwitchThrowTypingDemo {
    enum Mode {
        TEXT, NUMBER, DENIED
    }

    static String label(Mode mode) {
        return switch (mode) {
            case TEXT -> "text";
            case NUMBER -> {
                String prefix = "num";
                yield prefix + "ber";
            }
            case DENIED -> throw new IllegalArgumentException("mode denied");
        };
    }

    static long units(Mode mode) {
        var value = switch (mode) {
            case TEXT -> 1;            // int
            case NUMBER -> 2L;         // long
            case DENIED -> throw new IllegalArgumentException("mode denied");
        };
        return value;                  // value is inferred as long
    }

    static List<String> tags(Mode mode) {
        return switch (mode) {
            case TEXT -> List.of("text");
            case NUMBER -> List.of("number");
            case DENIED -> throw new IllegalArgumentException("mode denied");
        };
    }

    public static void main(String[] args) {
        for (Mode mode : Mode.values()) {
            try {
                System.out.println(
                    mode + " | " + label(mode)
                         + " | units=" + units(mode)
                         + " | tags=" + tags(mode)
                );
            } catch (IllegalArgumentException ex) {
                System.out.println(
                    mode + " | ERROR: " + ex.getMessage()
                );
            }
        }
    }
}
~~~

Compile and run commands on JDK 17 or newer:

~~~bash
javac -encoding UTF-8 SwitchThrowTypingDemo.java
java SwitchThrowTypingDemo
~~~

Standard output:

~~~text
TEXT | text | units=1 | tags=[text]
NUMBER | number | units=2 | tags=[number]
DENIED | ERROR: mode denied
~~~

**Method-by-method breakdown:**

1. `label`: `return switch` has target type `String`. `"text"` and the value from `yield prefix + "ber"` are both strings. The `DENIED` branch throws an exception without producing a value for typing.
2. `units`: `var value` takes its type from the standalone switch. `1` (`int`) and `2L` (`long`) yield `long`. Checking that `return value;` is compatible with return type `long` is an additional check; the throw branch does not alter `long`.
3. `tags`: the target type is `List<String>`. The generic calls `List.of("text")` and `List.of("number")` are both inferred compatibly with this target type. The throw branch contributes neither an element type nor another `List` type.
4. For `DENIED`, calling `label(mode)` throws an exception before the rest of the string concatenation in `println` finishes. No success line is printed; only the `catch` line prints.

This is a standalone program requiring no external libraries. It verifies **syntax**, **compile-time typing**, and **runtime exception flow** together.

## 5. A throw branch does not legitimize mistyped branches

Consider the following example that **intentionally fails to compile** (assuming enum `Mode` from section 4):

~~~java
String label = switch (mode) {
    case TEXT -> "text";
    case NUMBER -> 42;  // int is incompatible with target type String
    case DENIED -> throw new IllegalArgumentException("denied");
};
~~~

Even though `DENIED` is valid for control flow, `case NUMBER -> 42;` is still a result expression incompatible with `String`. The compiler reports a type error; **a throw branch does not erase or repair a type error in another branch**.

Fixes must follow the data contract:

- If all success cases need a string: write `case NUMBER -> "42";` or convert to a string deliberately.
- If the API wants to return multiple data shapes: design an appropriate common result type, such as a clear domain type; do not use `Object` solely to dodge the compiler if doing so sacrifices type safety.
- If `NUMBER` is genuinely an error condition: replace it with a `throw` branch, but **only when** business requirements define it as an error, not to "paper over" a type mismatch.

Another example is numeric types with `var`:

~~~java
var number = switch (mode) {
    case TEXT -> 1;      // int
    case NUMBER -> 2.5;  // double
    case DENIED -> throw new IllegalStateException("denied");
};
~~~

The inferred type is `double` because the two result expressions are numeric and undergo numeric promotion. It does **not** become `Throwable`, nor does it necessarily keep the type of the first branch.

If successful branches return different reference types, Java may compute the least upper bound after applicable conversions. The result is sometimes a shared supertype or a complex intersection type; avoid claiming `var` will always infer `Object` for any pair of distinct types. To keep APIs understandable, proactively unify on one result type.

## 6. When **every branch throws**: still a compile error

A common misconception is "if it can never complete normally, no result type is needed." The actual rule is stricter: a **switch expression must have at least one result expression**, even if branches can throw exceptions.

The example below **intentionally fails to compile**:

~~~java
String result = switch (mode) {
    case TEXT -> throw new IllegalStateException("text");
    case NUMBER -> throw new IllegalStateException("number");
    case DENIED -> throw new IllegalStateException("denied");
};
~~~

All enum constants are listed (exhaustive) and every branch completes abruptly, yet **there is not a single result expression**. JLS §15.28.1 specifies this as a compile error; exact error messages depend on the JDK.

If the goal is to **always throw**, a simple option is a **switch statement** (which does not require producing a value):

~~~java
switch (mode) {
    case TEXT -> throw new IllegalStateException("text");
    case NUMBER -> throw new IllegalStateException("number");
    case DENIED -> throw new IllegalStateException("denied");
}
~~~

The switch statement above is an illustrative snippet inside a method with `mode`; it is not an expression assigned to `String`. Pick the construct that reflects intent: if no valid result can ever be returned, do not force a switch expression.

An example **with at least one result expression** is valid:

~~~java
String result = switch (mode) {
    case TEXT -> "text";
    case NUMBER, DENIED -> throw new IllegalStateException("not text");
};
~~~

Now `"text"` is a result expression; the remaining values still have a throw path. Target type `String` is compatible with this single expression.

## 7. Distinguishing `throw` from *returning an exception object*

These two lines **differ in both type and behavior**:

~~~java
case DENIED -> throw new IllegalStateException("denied");
~~~

~~~java
case DENIED -> new IllegalStateException("denied");
~~~

The first line is a **throw statement**, contributing no result expression; the second line is an **object creation expression** of type `IllegalStateException`. If the second line appears in a switch assigned to `String`, the compiler reports a type error because `IllegalStateException` is incompatible with `String`. It also **does not automatically throw an exception** at runtime.

A similar misconception arises with calling a helper method that always throws:

~~~java
static String fail() {
    throw new IllegalStateException("denied");
}

// This is still A result expression of type String:
case DENIED -> fail();
~~~

From a type-checking standpoint, `fail()` is a **method invocation expression** carrying its declared return type `String`, even though executing the method always throws. Unlike `case DENIED -> throw ...;`, the branch `case DENIED -> fail();` **does contribute type `String`**. The compiler relies on syntax and declared types; it does not predict arbitrary runtime behavior to exclude a method call from the result expressions.

You can write a helper that builds an exception and then explicitly `throw` it:

~~~java
static IllegalStateException denied() {
    return new IllegalStateException("denied");
}

// This branch produces no result expression:
case DENIED -> throw denied();
~~~

The snippets in section 7 are for semantic comparison; place them inside a complete class and switch when running them.

## 8. Combining `throw` with `yield` in a block

A `case ... -> { ... }` branch can run multiple statements. If there is a success path, use `yield` for that path; if there is an error, `throw` terminates the error path:

~~~java
static String normalize(Mode mode, boolean available) {
    return switch (mode) {
        case TEXT -> {
            if (!available) {
                throw new IllegalStateException("text unavailable");
            }
            yield "text";
        }
        case NUMBER -> "number";
        case DENIED -> throw new SecurityException("access denied");
    };
}
~~~

This snippet sits inside the class that already declared enum `Mode` in section 4. The pair of result expressions is `"text"` and `"number"`, which are compatible with `String`.

Inside the block body:

- `throw` **does not** produce a result and does not need `yield` after it on the same path.
- `yield "text";` supplies the value to the switch expression.
- If any path can **reach the end of the block** without `yield` or abrupt completion, the compiler reports an error because a switch expression block cannot complete normally without a value.
- `yield throw new ...` is invalid syntax; `throw` is a statement, not a result expression that can follow `yield`.

In short, **guaranteeing branch completion** and **inferring types from result expressions** work together, but they are two separate compiler checks.

## 9. Checked exceptions affect callers, not the result type

A `throw` branch may throw an **unchecked exception** (`RuntimeException` and its subclasses) or a **checked exception** such as `IOException`. Exception checking rules operate independently of switch expression type inference.

The following example is a syntactically complete illustrative method (inside a class with `import java.io.IOException;`):

~~~java
enum Source { MEMORY, REMOTE }

static int loadCount(Source source) throws IOException {
    return switch (source) {
        case MEMORY -> 3;
        case REMOTE -> throw new IOException("Remote source unavailable");
    };
}
~~~

- The target type of `return switch` is `int`, because `loadCount` is declared to return `int`. `case MEMORY -> 3;` is compatible; `throw new IOException(...)` does not contribute `IOException` to the result type.
- Because `IOException` is a checked exception, the method must declare `throws IOException` or handle the exception at an appropriate scope. Removing `throws` without a `catch` fails compilation.
- Calling `loadCount(Source.REMOTE)` does not return an `int`; it throws an exception. Callers must obey Java's exception checking rules.

Do not infer from "a throw branch does not affect the result type" that "a throw branch does not affect program validity." **Exception checking obligations still apply in full.**

## 10. Edge cases: `null`, `var`, and enum changes

### 10.1. Only `null` as a result

`null` is a **result expression** when used directly in `-> null;`, completely different from a `throw` branch:

~~~java
String optional = switch (mode) {
    case TEXT -> null;
    case NUMBER, DENIED -> throw new IllegalStateException("not available");
};
~~~

The code has target type `String`, so it is valid: `null` is assignable to reference types, while the throw branches contribute no value.

However, changing it to:

~~~java
var optional = switch (mode) {
    case TEXT -> null;
    case NUMBER, DENIED -> throw new IllegalStateException("not available");
};
~~~

results in a **compile error** because `var` cannot infer a valid local variable type when the standalone switch type is the *null type*. `throw` provides no type to compensate. The fix is to declare an explicit target type if the data contract genuinely permits `null`, or design a more meaningful result.

### 10.2. A `null` selector is a separate matter

If variable `mode` is `null`, the labels `case TEXT`, `case NUMBER`, and `case DENIED` do not produce a result on their own. In a standard enum switch on Java 17, evaluation throws `NullPointerException`. This is **selector** behavior, unrelated to whether a `throw` branch contributes a type.

If null is disallowed, validate beforehand with `Objects.requireNonNull(mode)` or an explicit check. Starting in Java 21, `case null -> ...` is standard syntax if you want to handle null inside the switch. Use syntax compatible with your target JDK version.

### 10.3. Adding a new constant to the enum

If enum `Mode` gains a new constant `ARCHIVED`, any switch expression without `default` that does not handle `ARCHIVED` will **no longer be exhaustive upon recompilation**. Already having `case DENIED -> throw ...` does not cover `ARCHIVED`.

A `default -> throw ...;` can be an intentional policy to reject any other value, though it also means the compiler will not force you to handle new constants individually. When an enum represents a closed business state machine, listing explicit cases and recompiling dependent modules when extending the enum is often preferable.

## 11. Misconceptions to avoid

| Misconception | Actual rule |
| --- | --- |
| "A throw branch gives the switch type `Exception`." | A throw statement is not a result expression; the switch type comes from the target type or other result expressions. |
| "As long as every branch throws, a switch expression is valid." | It must be exhaustive **and have at least one result expression**. |
| "With throw present, other cases don't need type checks." | Every result expression must still be valid under the typing context. |
| "With `var`, the compiler takes the first branch's type." | A standalone switch applies its type inference rules across all result expressions. |
| "`case X -> new Exception(...)` is equivalent to throw." | That is an exception object creation expression; it does not throw. |
| "Calling a method guaranteed to throw doesn't count as a result expression." | If written `case X -> fail();`, the call is a result expression with its declared return type. |
| "Throwing a checked exception doesn't affect compilation." | Java still requires catching or declaring checked exceptions. |
| "A throw branch covers new enum values and null selectors." | Exhaustiveness and null handling are independent checks. |

A short review workflow: identify whether `switch` is in a **poly or standalone context**, underline all **result expressions**, check typing rules on those expressions, and finally verify exhaustiveness, `yield`/`throw` paths, and checked exceptions.

## 12. Practice exercises

**Exercise 1 — Predict the `var` type.** Using enum `Mode` from section 4, deduce the variable's type before compiling:

~~~java
var value = switch (mode) {
    case TEXT -> 4;
    case NUMBER -> 5.0;
    case DENIED -> throw new IllegalStateException("denied");
};
~~~

Answer: `double` due to numeric promotion from `int` and `double`. If execution enters `DENIED`, the exception is thrown and initialization does not complete.

**Exercise 2 — Why is there a compile error?** Predict why the code below fails to compile despite having an explicit target type:

~~~java
Object value = switch (mode) {
    case TEXT -> throw new IllegalArgumentException("text");
    case NUMBER -> throw new IllegalArgumentException("number");
    case DENIED -> throw new IllegalArgumentException("denied");
};
~~~

Answer: the switch expression has no result expressions at all. **Adding target type `Object` does not replace** the requirement to have at least one result expression.

**Exercise 3 — Fix two independent issues.** Starting code:

~~~java
String result = switch (mode) {
    case TEXT -> "text";
    case NUMBER -> 10;
    case DENIED -> throw new IllegalStateException("denied");
};
~~~

Tasks: (a) explain the type error in the `NUMBER` branch; (b) fix `NUMBER` to be a string; (c) add constant `ARCHIVED` to `Mode` and resolve the exhaustiveness error separately, choosing to return a value or throw according to business requirements.

**Exercise 4 — Declared type of a helper.** Write `static String fail() { throw new IllegalStateException("fail"); }`, then compare `case DENIED -> fail();` and `case DENIED -> throw new IllegalStateException("fail");`. Question: which syntax contributes a result expression? Why can both still throw the same exception at runtime?

## Official documentation

- [Java Language Specification, §15.28.1 — The Switch Block of a switch Expression (Java 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28.1): result expression rules, the requirement of at least one result expression, and differences between poly and standalone switches.
- [Java Language Specification, §15.28.2 — Run-Time Evaluation of switch Expressions (Java 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28.2): normal completion, `yield`, and abrupt completion via `throw`.
- [Oracle Java Language Updates — Switch Expressions](https://docs.oracle.com/en/java/javase/21/language/switch-expressions-and-statements.html): how to write `case ->`, blocks, `yield`, and `throw`.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): switch expression design standardized in Java 14.