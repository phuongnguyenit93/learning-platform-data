# `null` Values, Unboxing, and Error Timing in `switch` Expressions

## 1. Three Values to Distinguish

Since Java 14, `switch` can be an **expression that returns a value**. A `case ... ->` branch produces a result directly; a branch with a block uses `yield` to return a result. This syntax remains part of modern Java. When analyzing a `NullPointerException` (NPE), you need to distinguish:

- **Selector**: the expression inside `switch (selector)`, such as `Integer code`, `String status`, or a method call.
- **Data used in the selected branch**: this could be an `Integer`, `Boolean`, or another object currently holding `null`.
- **Result of `switch`**: this can be a `null` reference if the result type permits it; a subsequent unboxing or method access is what triggers the failure later.

`null` is a value of a **reference type**, not of `int`, `boolean`, or any other primitive type. `Integer` can be `null`, whereas `int` cannot. **Unboxing** is converting a wrapper such as `Integer` to `int` or `Boolean` to `boolean`. Unboxing a `null` reference throws `NullPointerException`.

**Version milestone to remember:** Java 14 has stable `switch` expressions, but does not yet have stable `case null`. On Java 14–20 without preview features enabled, a `null` selector must be checked before `switch`. From **Java 21** onward, pattern matching for `switch` is an official feature and allows `case null -> ...` for reference-type selectors. If `case null` is omitted, a `null` selector still throws an NPE. The rules on unboxing and evaluation timing below still apply in modern Java.

## 2. Evaluation Order Determines When an Error Occurs

1. Java evaluates the selector expression in `switch (...)` **once**. If a method call, cast, or unboxing inside the selector itself throws an exception, `switch` has not selected any branch yet.
2. For a reference-type selector, Java handles `null`. Java 21+ selects `case null` if present; otherwise, it throws an NPE **before running `default`**. For non-null wrappers and numeric constant labels, Java may unbox to match constants.
3. Java selects the matching label. The `case ... ->` form has no fall-through; expressions in other branches are **not executed**.
4. Java executes the body of the selected branch and evaluates the expression after `->` or `yield`. Operations such as `Integer + int` or testing a `Boolean` may unbox and throw an NPE at this step.
5. After `switch` returns a result, an assignment, return, or computation **outside** may also require unboxing. A `null` `Integer` result only causes an NPE when it is actually unboxed or dereferenced.

| Case | Timing / outcome |
| --- | --- |
| `Integer x = null; switch (x)`, without `case null` | NPE during selector handling, before any branch |
| `Integer x = null; switch ((int) x)` | NPE immediately while evaluating the selector due to unboxing |
| `String s = null; switch (s)`, without `case null` | NPE at the selector even though `String` involves no unboxing |
| Selected branch executes `Integer amount = null; amount + 5` | NPE while evaluating the addition inside the branch |
| Unselected branch contains `amount + 5` | Addition is not evaluated, so no NPE is raised from it |
| `Integer result = switch (...) { case 1 -> null; default -> 10; };` | Can return a `null` reference normally; inspect where `result` is used |
| Java 21+: `case null -> "Not set"` | A `null` selector is handled intentionally and produces a result |

**Technical detail:** when an `Integer` selector holds `null` in a `switch` without a null branch, the specification checks for `null` before matching numeric constants that might require unboxing. Therefore, do not assume this NPE necessarily originates from an `intValue()` call. In `switch ((int) x)`, by contrast, unboxing is explicitly requested inside the selector itself.

## 3. Java 17+ Program: Three Distinct NPE Locations

The following `SwitchNullTiming.java` file runs on Java 17+; `switch` expressions have been stable syntax since Java 14:

~~~java
public class SwitchNullTiming {
    static String describe(Integer code) {
        return switch (code) {
            case 1 -> "One";
            case 2 -> "Two";
            default -> "Other";
        };
    }

    static int calculate(int action, Integer amount) {
        return switch (action) {
            case 1 -> {
                int total = amount + 5;
                yield total;
            }
            default -> 0;
        };
    }

    static Integer choose(int action) {
        return switch (action) {
            case 1 -> null;
            default -> 10;
        };
    }

    public static void main(String[] args) {
        Integer code = null;
        System.out.println("Before switch");
        try {
            System.out.println(describe(code));
        } catch (NullPointerException ex) {
            System.out.println("NPE: null selector");
        }

        System.out.println("Unexecuted branch: " + calculate(0, null));
        try {
            calculate(1, null);
        } catch (NullPointerException ex) {
            System.out.println("NPE: unboxing inside branch");
        }

        Integer result = choose(1);
        System.out.println("Null reference result: " + result);
        try {
            int primitive = result;
            System.out.println(primitive);
        } catch (NullPointerException ex) {
            System.out.println("NPE: unboxing after switch");
        }
    }
}
~~~

Compile with JDK 17 or newer; the `--release 17` flag indicates the code does not rely on syntax newer than Java 17:

~~~bash
javac --release 17 -encoding UTF-8 SwitchNullTiming.java
java SwitchNullTiming
~~~

Exact stdout:

~~~text
Before switch
NPE: null selector
Unexecuted branch: 0
NPE: unboxing inside branch
Null reference result: null
NPE: unboxing after switch
~~~

Explanation:

- `describe(null)` throws an NPE **before** `case 1`, `case 2`, and `default`. `default` does not mean "catch every value including null."
- `calculate(0, null)` chooses `default -> 0` and never reads `amount`; the result is `0`, with no NPE.
- `calculate(1, null)` chooses `case 1`, and then `amount + 5` requires unboxing `Integer amount`; the NPE occurs **inside the branch, before `yield total`**.
- `choose(1)` returns `null` as a valid `Integer` value. `System.out.println` prints `null` without unboxing.
- `int primitive = result` requires an `int`, so it throws an NPE **after `switch` has completed**.

`try/catch` in this program is solely for observing multiple scenarios in a single run; in real applications, defining an explicit `null` contract is usually better than catching every NPE.

## 4. Java 21+: Using `case null` for Reference-Type Selectors

Java 21 standardized pattern matching for `switch`, so the following compiles normally **without `--enable-preview`**. Create `SwitchNullJava21.java`:

~~~java
public class SwitchNullJava21 {
    static String label(Integer number) {
        return switch (number) {
            case null -> "No code yet";
            case 0 -> "Zero";
            default -> "Code " + number;
        };
    }

    public static void main(String[] args) {
        System.out.println(label(null));
        System.out.println(label(0));
        System.out.println(label(7));
    }
}
~~~

~~~bash
javac --release 21 -encoding UTF-8 SwitchNullJava21.java
java SwitchNullJava21
~~~

Stdout:

~~~text
No code yet
Zero
Code 7
~~~

`case null` cleanly handles a `null` selector. `default` handles **non-null** values that did not match earlier labels; if you delete `case null`, `label(null)` throws an NPE again. Java 21 also allows `case null, default -> ...` when you genuinely want to combine both cases. Do not use `case null` on a primitive `int` selector, because `int` cannot be null.

**Java 14/17 compatibility:** do not paste examples containing `case null` into code compiled with `--release 17`. If a project must support Java 17, check before entering `switch`:

~~~java
static String labelCompatible(Integer number) {
    if (number == null) {
        return "No code yet";
    }
    return switch (number) {
        case 0 -> "Zero";
        default -> "Code " + number;
    };
}
~~~

This is an **illustrative method inside a Java class**, not a standalone file with `main`. It expresses the same contract as the Java 21 version.

## 5. `case null` Does Not Prevent Unboxing Elsewhere

Even when the selector itself is handled, an NPE can still occur in:

- **Branch body**: `Integer amount = null; int total = amount + 5;` throws an NPE during addition.
- **Condition**: `Boolean enabled = null; if (enabled) { ... }` throws an NPE because the condition requires a `boolean`.
- **After `switch`**: a `null` `Integer result` is valid, yet `int total = result;` throws an NPE.
- **Object access**: `result.toString()` when `result == null` also throws an NPE, though this is a null dereference, **not unboxing**.

When using `when` in pattern matching for `switch` (Java 21+), the guard condition can also unbox. Illustrative method:

~~~java
static String classify(Object value, Boolean enabled) {
    return switch (value) {
        case String s when enabled -> "Enabled";
        case String s -> "Disabled or unmatched";
        default -> "Other";
    };
}
~~~

- `classify(123, null)` returns `"Other"`: the value does not match `String`, so the guard does not run.
- `classify("ok", null)` throws an NPE: `String` matches, Java evaluates `when enabled`, must unbox the null `Boolean enabled`, and the error occurs **during label selection, before the branch body**.
- If `enabled == null` means "not enabled," use `when Boolean.TRUE.equals(enabled)` to compare safely without unboxing null. If `null` is forbidden, validate inputs to catch contract violations early.

## 6. Choosing a Business-Appropriate `null` Policy

**`null` is a valid state:** for example, "no code entered yet." Model it as a business case: `case null` on Java 21+ or `if (value == null)` before `switch` on Java 14/17. If a method returns a nullable `Integer`, callers must also handle the missing value before unboxing.

**`null` is invalid input:** you can use `Objects.requireNonNull` to fail fast with a clear message:

~~~java
import java.util.Objects;

static String describeRequired(Integer code) {
    Objects.requireNonNull(code, "code must not be null");
    return switch (code) {
        case 1 -> "One";
        case 2 -> "Two";
        default -> "Other";
    };
}
~~~

This is an illustrative method snippet inside a Java class. `Objects.requireNonNull` is only suitable when the contract **truly forbids null**. Do not turn a valid business state into an unnecessary exception.

**Only a specific branch uses a nullable wrapper:** check at the point of use inside the branch, or check at the start of the method if you want to validate the input contract early. Unselected branches do not run, but relying on that to ignore contract-violating data can cause failures to surface late on another call.

**Primitive output needed:** design the branches to return valid `int` values, or decide on an explicit `null` replacement rule before assigning to `int`. Do not arbitrarily default to `0` unless `0` has a valid business meaning; doing so can mask data errors.

## 7. Common Misconceptions

1. **"Having `default` eliminates NPEs from a null selector."** False; you need `case null` on Java 21+ or an external check.
2. **"An NPE in a `switch` is always caused by unboxing."** False for a null `String` selector. Pinpoint the exact evaluation, branch selection, and type conversion step.
3. **"An unexecuted branch can still cause an NPE through expressions inside it."** False for `case ->`: expressions in unselected branches are not evaluated.
4. **"A `switch` expression can never return null."** False when the result type permits null references; the NPE may occur at a later call site.
5. **"`case null` works as a stable feature on Java 17."** False; the standard, non-preview feature requires Java 21+.
6. **"Catching every NPE and returning a default fixes the bug."** Unreliable: it can hide selector errors, in-branch bugs, or unboxing failures elsewhere. Verify the null contract first.

When debugging, ask in order: **Which expression computes the selector? Is the selector value null? Which Java version is running, and is `case null` present? Which branch is selected? Which expression inside the branch requires unboxing? Where is the `switch` result consumed?** Answering in this exact order pinpoints the fault instead of misapplying `default`.

## Official Technical Sources

- Oracle Java 21, *Switch Expressions and Statements*: https://docs.oracle.com/en/java/javase/21/language/switch-expressions-statements.html
- Oracle Java 21, *Pattern Matching for switch Expressions and Statements* (including `case null` and `when`): https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html
- Java Language Specification 21, §14.11 (branch selection) and §15.28 (`switch` expression evaluation): https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html and https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html
- Java Language Specification 21, §5.1.8 (unboxing conversion): https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html
