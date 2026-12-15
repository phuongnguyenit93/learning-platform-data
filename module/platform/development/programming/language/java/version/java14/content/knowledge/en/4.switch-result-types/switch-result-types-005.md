# `null` Branches and Their Effect on Type Inference in `switch` Expressions

**Context:** *Java 14 → Switch result types*. This lesson analyzes the case where a branch of a **`switch` expression returns `null`**, how Java decides the result type at compile time, and how that differs from **`null` in the selector expression**. The `switch` expression rules have been stable since Java 14; the `case null` syntax specific to Java 21+ is a standard feature, not preview.

## 1. Distinguishing two positions of `null`

| Situation | Example | Meaning |
| --- | --- | --- |
| **Branch result is `null`** | `case 0 -> null;` | `switch` matches the branch and **returns a null reference**; valid if the target type allows it |
| **Selector value is `null`** | `switch (name)` when `name == null` | Java 14 does not support `case null`, so it throws `NullPointerException`; Java 21+ can handle it with `case null` |
| **`case null` label** | `case null -> "MISSING";` | Matches a null input, **completely different** from a branch returning null; only valid for reference selector types and available from Java 21+ |

These three situations belong to different stages. The compiler checks the **types of all result expressions** (`"text"`, `null`, numbers, etc.), whereas at runtime only the **selected branch** is evaluated. Therefore, a `null` branch can cause code to **fail compilation** even if you believe that branch will never be taken.

### First example: returning null is valid

~~~java
int state = 0;

String label = switch (state) {
    case 0 -> null;       // result is a null reference
    case 1 -> "READY";
    default -> "UNKNOWN";
};

System.out.println(label == null); // true
~~~

This is a **code snippet inside a method**, using Java 14+ `switch` expression syntax. The target type `String` accepts `null`, so the code compiles. There is no `case null` in this example: `state` is an `int`, which cannot hold `null`.

A `switch` **expression** must cover all values of the selector under exhaustiveness rules (typically using `default`, or listing all enum constants); branches that produce results must return a value via `-> expression` or `yield` in a block. This is an important difference from a `switch` statement that only executes statements.

## 2. Typing rules: poly expressions and standalone expressions

According to the *Java Language Specification* (JLS), a `switch` expression has two modes:

1. **Poly expression** when appearing in an **assignment context** or a **method invocation context**. The target type `T` is propagated to the result expressions; every branch must be compatible with `T`. The type of `switch` itself is `T`.
2. **Standalone expression** in all other contexts, notably variable initialization with **`var`**. The compiler determines the type from **all result branches**, without a pre-supplied target type from `var`.

This explains why replacing `String` or `Boolean` with `var` sometimes **does more than shorten code**—it can change **the expression's type and boxing/unboxing conversions**.

### 2.1. When a target type is declared

~~~java
int code = 0;

String text = switch (code) {
    case 0 -> null;
    default -> "OK";
};

Integer count = switch (code) {
    case 0 -> null;
    default -> 42;
};

Number amount = switch (code) {
    case 0 -> null;
    case 1 -> 42;       // int can be boxed to Integer
    default -> 2.5;     // double can be boxed to Double
};
~~~

All snippets above **compile** in Java 14+: `String`, `Integer`, and `Number` are all reference types and accept `null`. The numeric branches are converted to match the target type as needed. Specifically, `null` **does not carry a fixed class type like `String` or `Integer`**: the `null` literal has the *null type* and can convert to any suitable reference type.

Conversely, an example that **intentionally fails to compile**:

~~~java
int code = 0;
int count = switch (code) {
    case 0 -> null; // COMPILE ERROR: null cannot be assigned to int
    default -> 42;
};
~~~

`int` is a primitive and cannot represent absence with `null`. If a branch genuinely means "no count available," use a result type that represents absence (`Integer`, `OptionalInt`, or another domain result type); if it is an invalid state, throw a meaningful exception.

### 2.2. When using `var`: the compiler computes a type across all branches

~~~java
int code = 0;

var message = switch (code) {
    case 0 -> null;
    default -> "READY";
};
// message has type String and its current value is null

var count = switch (code) {
    case 0 -> null;
    default -> 42;
};
// count has type Integer (not int), and its current value is null
~~~

Because `var` supplies no target type, the compiler applies the *standalone switch* typing rules:

- If all results have the same type, use that type.
- If all result types are `boolean`/`Boolean`, use `boolean` (with possible **unboxing**).
- If all results are convertible to numeric types, apply **numeric promotion**.
- Otherwise: box primitives as needed, then compute the **least upper bound (LUB)** of the reference types. A `null` literal branch can participate in this group; `String` with `null` yields `String`, and `Integer` with `null` yields `Integer`.

In the two examples above, `message` is inferred as `String`; `count` is inferred as `Integer`. **Type inference does not remove the possibility of a null result.** No automatic runtime check or `Optional` wrapping is inserted.

### 2.3. All branches return `null`

~~~java
int code = 0;

// VALID: target type String is provided
String text = switch (code) {
    case 0 -> null;
    default -> null;
};
~~~

In a `String` assignment context, every branch is compatible with the target type. Changing it to `var` as below is a **compile error**:

~~~java
int code = 0;

// DOES NOT COMPILE: infers only the null type, which var cannot take
var text = switch (code) {
    case 0 -> null;
    default -> null;
};
~~~

Specify the intended type explicitly or redesign the contract. Do not write `var` expecting the compiler to pick `Object` or `String` when no branch provides type information.

### 2.4. Differences between `var` and a target type can cause runtime errors

Consider a nullable `Boolean` value:

~~~java
Boolean maybeEnabled = null;
int code = 0;

// VALID, safe when storing null in a Boolean variable:
Boolean boxed = switch (code) {
    case 0 -> maybeEnabled;
    default -> true;
};
System.out.println(boxed == null); // true
~~~

Now replace `Boolean boxed` with `var enabled`:

~~~java
Boolean maybeEnabled = null;
int code = 0;

// COMPILES, but can throw NPE at runtime:
var enabled = switch (code) {
    case 0 -> maybeEnabled;
    default -> true;
};
~~~

Because this is a standalone switch and all results are `Boolean`/`boolean`, **the inferred type is primitive `boolean`**. Evaluating the `maybeEnabled == null` branch attempts to **unbox** and throws `NullPointerException`. This bug is easy to miss: the presence of an expression **of type `Boolean`** behaves differently from a branch that is a `null` literal.

**Clearer way to express intent:** declare `Boolean` if null is a valid result; or eliminate null before returning `boolean`, such as `Boolean.TRUE.equals(maybeEnabled)` if domain rules treat null as false.

## 3. Analysis table of common combinations

Assume selector `int code` and that `default` is always present. The examples illustrate only the **type of the result expression**, without requiring the whole table to run:

| Branch result expressions | How result is received | Conclusion |
| --- | --- | --- |
| `null` and `"OK"` | `String x = switch (...)` | Valid; null branch yields `x == null` |
| `null` and `"OK"` | `var x = switch (...)` | Infers `String`; can be null |
| `null` and `42` | `Integer x = switch (...)` | Valid; numeric branch boxed as needed |
| `null` and `42` | `var x = switch (...)` | Infers `Integer`, not `int` |
| `null` and `42` | `int x = switch (...)` | **Compile error:** null literal incompatible with `int` |
| `null` and `null` | `String x = switch (...)` | Valid because target type is provided |
| `null` and `null` | `var x = switch (...)` | **Compile error:** no valid type inferred for `var` |
| `10` and `20L` | `var x = switch (...)` | Infers `long` via numeric promotion |
| `Boolean` and `boolean` | `var x = switch (...)` | Infers `boolean`; risks null unboxing |
| `1` and `"one"` | `var x = switch (...)` | Infers a **broad common type** from the branches (via boxing/LUB); `Integer`/`String`-specific APIs are not guaranteed |

**Design intent:** if branches represent different kinds of results, do not rely blindly on an obscure inferred common type. Consider an explicit `Object` type only when genuinely handling heterogeneous values; usually it is better for branches to share a domain type or a dedicated result type.

## 4. `yield null`, branch blocks, and exceptions

When a branch needs multiple statements, use a block `{ ... yield result; }`. `yield` passes a value out to the **`switch` expression**, and `yield null;` is also a valid value if the switch type permits it.

~~~java
int code = 0;
String label = switch (code) {
    case 0 -> {
        System.out.println("No data yet");
        yield null;
    }
    case 1 -> "READY";
    default -> throw new IllegalArgumentException("Invalid state");
};
~~~

This is a **snippet placed inside a method**, returning `null` when `code == 0`. The `default -> throw ...` branch **does not produce a result expression for type inference** because it completes abruptly via an exception; it remains a valid way to handle a case that cannot return a value. Do not use `return` inside a `switch` expression block to yield a branch value; use `yield`.

If "no data" is a valid branch meaning, `yield null` may fit the contract; if it is an error, use `throw`. Avoid turning a data error into `null` that forces callers to guess the cause.

## 5. Selector `null`: differences between Java 14 and Java 21+

This section concerns the **input used to pick a branch**, which is completely independent of whether a branch can return null.

### 5.1. Approach compatible with Java 14–20

~~~java
String status = null;

String label = switch (status) {
    case "READY" -> "Ready";
    default -> "Other";
};
// If status == null, throws NullPointerException.
// default is NOT a null-handling branch.
~~~

In Java 14, **`case null` cannot be declared**. Therefore, if `status` may be null and you must compile for Java 14/17, handle it before the switch:

~~~java
static String label14(String status) {
    if (status == null) {
        return "No status";
    }
    return switch (status) {
        case "READY" -> "Ready";
        default -> "Other";
    };
}
~~~

The illustrative method above belongs inside a Java class. Use `Objects.requireNonNull(status, "status")` instead of an `if` check if **the contract forbids null** and requires a clear error; do not assign a default meaning to every null automatically.

### 5.2. Cleaner syntax in Java 21+ (standard)

Since Java 21, **pattern matching for switch** officially supports `case null`:

~~~java
static String label21(String status) {
    return switch (status) {
        case null -> "No status";
        case "READY" -> "Ready";
        default -> "Other";
    };
}
~~~

Notes:

- `case null` applies when **the selector has a reference type** (such as `String`, wrappers, enums, etc.), not primitive `int`.
- `default` **does not catch null automatically**; if no label matches a null selector, `NullPointerException` is still thrown.
- A combined label `case null, default -> "Other or null";` can be used in Java 21+ when both cases share the same handling. This combined label must appear **last** among the cases.
- Whether the selector handles null or not, the **result type** of the branches still follows the poly/standalone rules in section 2.

Do not use `case null` if the project still compiles with `--release 14` or `--release 17`. This is a **language version** difference, not a reason to keep legacy APIs.

## 6. Complete Java 14+ program: null branches and inferred types

Save as **`SwitchNullTypesDemo.java`** and run on JDK 14+; the command uses JDK 17+ to demonstrate setting Java 14 source compatibility:

~~~java
public class SwitchNullTypesDemo {
    static String label(int status) {
        return switch (status) {
            case 0 -> null;
            case 1 -> "READY";
            default -> {
                yield "UNKNOWN";
            }
        };
    }

    public static void main(String[] args) {
        String direct = switch (1) {
            case 0 -> null;
            default -> "READY";
        };

        var inferredText = switch (0) {
            case 0 -> null;
            default -> "READY";
        };

        Integer maybeCount = switch (0) {
            case 0 -> null;
            default -> 10;
        };

        var inferredCount = switch (0) {
            case 0 -> null;
            default -> 10;
        };

        System.out.println(direct);
        System.out.println(inferredText == null);
        System.out.println(maybeCount == null);
        System.out.println(inferredCount == null);
        System.out.println(label(1));
        System.out.println(label(2));

        // An Integer cast from null then auto-unboxed to int:
        try {
            int primitive = switch (0) {
                case 0 -> (Integer) null;
                default -> 5;
            };
            System.out.println(primitive);
        } catch (NullPointerException ex) {
            System.out.println("UNBOX_NPE");
        }
    }
}
~~~

~~~bash
javac --release 14 -encoding UTF-8 SwitchNullTypesDemo.java
java SwitchNullTypesDemo
~~~

**Stdout:**

~~~text
READY
true
true
true
READY
UNKNOWN
UNBOX_NPE
~~~

Explanation:

1. `direct` is a `String` with value `"READY"`.
2. `inferredText` is `String`, and the selected branch returns `null`; the comparison prints `true`.
3. `maybeCount` is `Integer`, which is allowed to receive `null`.
4. `inferredCount` is also `Integer`, because the numeric branch `10` is boxed while computing the common type with `null`.
5. `label(1)` returns `"READY"`; `label(2)` returns `"UNKNOWN"`.
6. The `(Integer) null` branch differs from a `null` literal: it **has type `Integer`**, so it is compatible with target `int` via unboxing. The code compiles but throws `NullPointerException` at runtime. The final `try/catch` **is only for observing the error in this lesson**, not a recommended null-handling pattern for production logic.

## 7. Java 21+ program: `case null` for the selector

Save as **`SwitchNullSelector21Demo.java`**, requiring JDK 21+ and compiling with `--release 21` (no preview needed):

~~~java
public class SwitchNullSelector21Demo {
    static String describe(String token) {
        return switch (token) {
            case null -> "MISSING";
            case "" -> "EMPTY";
            case "READY" -> "READY";
            default -> "OTHER";
        };
    }

    public static void main(String[] args) {
        System.out.println(describe(null));
        System.out.println(describe(""));
        System.out.println(describe("READY"));
        System.out.println(describe("anything"));
    }
}
~~~

~~~bash
javac --release 21 -encoding UTF-8 SwitchNullSelector21Demo.java
java SwitchNullSelector21Demo
~~~

~~~text
MISSING
EMPTY
READY
OTHER
~~~

This is **null in the selector**; every branch returns a non-null `String`. The example proves the two choices are independent: you can **catch a null input** while still **never returning a null output**, or vice versa.

## 8. Designing the result when a branch has "no value"

You can use `null` if the public API contract makes it explicit and callers handle it properly; however, it is better to express intent clearly instead of letting the compiler guess:

**Case A – null is a possible outcome:**

~~~java
String label = switch (code) {
    case 0 -> null;
    case 1 -> "READY";
    default -> "UNKNOWN";
};

if (label == null) {
    System.out.println("No label");
} else {
    System.out.println(label);
}
~~~

**Case B – make absence explicit in the type:**

~~~java
import java.util.Optional;

// The lines below go inside a method:
Optional<String> label = switch (code) {
    case 0 -> Optional.empty();
    case 1 -> Optional.of("READY");
    default -> Optional.of("UNKNOWN");
};

System.out.println(label.orElse("No label"));
~~~

`Optional<String>` is a clear reference result type, and all branches produce the same kind of result. `Optional` is useful at **API boundaries** when absence is a valid state; there is no need to turn **every local variable** into `Optional`. Avoid setting an `Optional` variable itself to null. For integers, `OptionalInt` can be an option when an API needs to express an absent `int`.

**Case C – null is forbidden by contract:** validate inputs at the boundary and use `throw new IllegalArgumentException(...)`, `Objects.requireNonNull(...)`, or an equivalent check with a clear message. Do not use `0`, an empty string, or `false` to "swallow" missing data if those values carry their own domain meaning.

## 9. Common errors and self-check checklist

| Symptom | Cause | Fix |
| --- | --- | --- |
| `case 0 -> null` cannot be assigned to `int` | Null literal does not convert to primitive | Use a reference type or redesign the branch |
| `var x = switch(...) { ... null ... null ... }` fails to compile | Standalone only has the null type | Declare an explicit target type or return a typed value |
| Nullable `Boolean` with `var` causes NPE | Standalone `Boolean`/`boolean` rule infers `boolean` and unboxes | Choose target type `Boolean` or handle null beforehand |
| Using `default` expecting to catch null selector | `default` does not match null | Check before switch in Java 14–20; use `case null` in Java 21+ |
| `case null` fails to compile under `--release 14` | Syntax only standard from Java 21 | Move the null-check outside the switch for Java 14 |
| Calling `result.length()` after switch throws NPE | A valid branch returned null; `String` does not guarantee non-null | Check or revise the result contract before accessing |
| Branches return overly disparate types; `var` is awkward | LUB infers a broad common type | Use a unified domain type or declare an explicit target type |
| Confusing `case null -> ...` with `case 0 -> null` | **Input matching** label vs. **output** expression | Read each side of `->` according to its role |

Checklist when reading code:

1. Can the selector be `null`? Which `--release` level does the project target?
2. Does `null` appear on the **left** or **right** of `->`?
3. Is the switch in an assignment/call with an **explicit target type**, or must `var` infer it?
4. What types do **all** branches return? Is there boxing/unboxing, promotion, LUB, or `yield null`?
5. Is the result assigned to a primitive, wrapper, or reference type? Is null valid under the **business rules**?
6. Does the caller check the result before dereferencing or unboxing?

## 10. Exercises and self-assessment questions

1. Predict the type and value of `var x = switch (0) { case 0 -> null; default -> "A"; };`. Why can `x` be null despite having an inferred type?
2. Predict the compilation result of `int x = switch (0) { case 0 -> null; default -> 5; };`. Try replacing `int` with `Integer`.
3. Given `Boolean b = null`, compare `Boolean x = switch(i) { case 0 -> b; default -> true; };` and `var x = switch(i) { case 0 -> b; default -> true; };` when `i == 0`. Distinguish compile-time errors from runtime errors.
4. Compare `String x = switch(i) { case 0 -> null; default -> null; };` with the `var` version. Explain using poly/standalone rules.
5. Write a block branch that validates data and executes `yield null`; use `throw` in the remaining branch. Which one contributes to the switch's result type?
6. Write a `switch` handling `String status == null` in two ways: Java 14 compatible (prior null-check) and Java 21+ (`case null`). Try removing `case null` and observe that `default` does not replace it.
7. Refactor an API returning a nullable `String` into `Optional<String>` at a suitable boundary; compare call-site clarity.

### Standard reference materials

- [Java SE 14 JLS §15.28 – Switch Expressions](https://docs.oracle.com/javase/specs/jls/se14/html/jls-15.html#jls-15.28): foundation for poly/standalone classification and typing.
- [Java SE 21 JLS §15.28 – Switch Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28): current typing rules after adding pattern matching support.
- [Java SE 21 JLS §14.11 – Switch Blocks](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11): `case null` conditions, exhaustiveness, and branch selection.

**Key takeaway:** `case 0 -> null` can be a valid branch of a `switch` expression; an explicit target type lets the compiler check compatibility, whereas `var` forces inference across all branches and can sometimes introduce unexpected unboxing. `case null` handles a null **input** only from Java 21+ onward; it does not determine the **output** type of the switch.