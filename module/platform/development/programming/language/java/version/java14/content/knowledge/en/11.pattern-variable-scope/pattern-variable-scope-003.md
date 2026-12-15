# Condition Negation and Early-Exit Branches in Java Pattern Variable Scope

## 1. Problem: Is a Pattern Variable Still Usable After an `if` Statement?

When using *pattern matching for `instanceof`*, Java both checks the runtime type and creates a **pattern variable** if the check succeeds:

~~~java
if (value instanceof String text) {
    System.out.println(text.length());
}
~~~

When `value instanceof String text` is `true`, Java knows `value` is a `String` and introduces the variable `text` of type `String`. No `(String) value` cast is needed. However, `text` **is not automatically in scope for the entire method**: Java allows using it only at points where the compiler proves the pattern **definitely matched**.

This is especially useful when organizing code with a **guard clause**: if data is invalid, exit immediately with `return`, `throw`, or `continue`, then write the main flow without an extra `else` nesting level.

~~~java
static void printText(Object value) {
    if (!(value instanceof String text)) {
        return;
    }

    // If execution reaches here, instanceof definitely succeeded.
    System.out.println(text.toUpperCase());
}
~~~

The snippet above is an **illustrative method placed inside a class**, not a standalone `main` program.

**Version:** Pattern matching for `instanceof` appeared as a preview in Java 14/15, but it has been an **official feature since Java 16** (JEP 394), and continues to work on Java 17+ without `--enable-preview`. In this lesson, all complete runnable programs are tested with **`javac --release 17`**; do not rely on old preview behavior.

## 2. Principle: Scope Depends on Control Flow, Not Just Braces

Pattern variable scope in Java is called **flow scoping**. The right mindset is to ask:

> At the location about to use `text`, is the compiler certain every execution path reaching that point has matched the pattern `String text`?

A quick reference table:

| Condition | When does `text` definitely exist? | Allowed locations |
| --- | --- | --- |
| `value instanceof String text` | When the condition is **true** | Corresponding `if` branch and operands requiring true |
| `!(value instanceof String text)` | When the condition is **false** | `else` branch; after `if` if the true branch cannot complete normally |
| `value instanceof String text && text.length() > 2` | LHS true before RHS runs | RHS of `&&` and the true branch |
| `!(value instanceof String text) || text.isBlank()` | LHS false before RHS runs, meaning pattern matched | RHS of `||`; after a rejecting branch that exits completely |
| `value instanceof String text || text.isBlank()` | When LHS is false, pattern **did not match** | **Invalid** on RHS |
| `!(value instanceof String text) && text.isBlank()` | When LHS is true, pattern **did not match** | **Invalid** on RHS |

`text` is not created in the sense of "declared and possibly `null`" in the unmatched branch. If `value` is not a `String`, the compiler **does not allow referencing** `text` where the pattern is not guaranteed to match. This is a **compile-time** check, not a condition to handle via `NullPointerException`.

With `value == null`, `value instanceof String text` is `false`, so the negated condition `!(...)` is `true`; the guard branch handles null just like any non-`String` value.

## 3. Negation `!` Swaps Which Branch Guarantees the Variable

Compare the two approaches:

**Direct approach — using the variable inside the true branch:**

~~~java
if (value instanceof String text) {
    System.out.println(text.strip());
} else {
    System.out.println("not-a-string");
}
~~~

In the `else` branch, `text` does not exist. Without an early-exit branch, `text` cannot be used unconditionally after the entire `if/else` either, because an execution path from the non-matching case still reaches there.

**Negated approach — the true branch is the non-matching case:**

~~~java
if (!(value instanceof String text)) {
    System.out.println("not-a-string");
    return;
}
System.out.println(text.strip());
~~~

The guard `if` branch runs when **there is no match**, so `text` cannot be used inside that branch. However, `return` guarantees every non-matching path exits the method. Consequently, code after the `if` can only execute on the path that **matched the pattern**, and `text` becomes a valid variable there.

Flow analysis:

~~~text
        value instanceof String text ?
                    |
          +---------+----------+
          |                    |
        false                 true
          |                    |
  !(...) = true        !(...) = false
          |                    |
   if branch (guard)    skip if branch
   print message               |
   return                 text matched
          |                    |
        end             use text.strip()
~~~

It is specifically **whether the guard branch can complete normally** that determines whether the variable is introduced after `if`. The Java specification states that an `if (e) S` statement can introduce a pattern variable matched when `e` is false into subsequent code **if `S` cannot complete normally**.

For example, having `System.out.println(...)` and **no `return`** is completely different:

~~~java
// Invalid: the non-matching branch still continues.
if (!(value instanceof String text)) {
    System.out.println("not-a-string");
}
System.out.println(text); // compile error: text is not guaranteed to be matched
~~~

The error is that the non-matching flow can still reach the last line, not that `text` has value `null`.

## 4. Early-Exit Branches: `return` and `throw`

### 4.1. `return` in a `void` method

~~~java
static void check(Object value) {
    if (!(value instanceof String text)) {
        return;
    }
    System.out.println(text.length());
}
~~~

This is an illustrative method. `return` blocks the non-matching path and lets the subsequent body be read as a flow processing a valid `String`.

### 4.2. Returning a value when the method has a return type

~~~java
static int lengthOrDefault(Object value) {
    if (!(value instanceof String text)) {
        return -1;
    }
    return text.length();
}
~~~

The syntax `return -1;` matches the `int` return type; a bare `return;` cannot be used in a method that must return `int`. The pattern variable scoping logic remains the same.

### 4.3. `throw` also prevents the branch from completing normally

~~~java
static int requireTextLength(Object value) {
    if (!(value instanceof String text)) {
        throw new IllegalArgumentException("Expected String");
    }
    return text.length();
}
~~~

Not only `return`, an unconditional `throw` on the non-matching path also ensures what follows runs only if the pattern matched. This is the right approach when **wrong-type input must be reported as an error** rather than ignored.

Note: if you write `if (!matched) { log(); if (flag) return; }`, the guard branch **can** complete normally when `flag == false`. Therefore the compiler cannot allow using the pattern variable afterward. The "branch cannot complete normally" condition applies to the **entire branch**, not merely having a `return` statement somewhere inside it.

## 5. Java 17+ Program: Verifying `return`, `throw`, and `else`

Create file **`PatternGuardDemo.java`**:

~~~java
public class PatternGuardDemo {
    static void printText(Object value) {
        if (!(value instanceof String text)) {
            System.out.println("not-a-string");
            return;
        }
        System.out.println("text=" + text.strip());
    }

    static void printNonBlank(Object value) {
        if (!(value instanceof String text) || text.isBlank()) {
            System.out.println("invalid");
            return;
        }
        System.out.println("accepted=" + text.strip());
        System.out.println("length=" + text.length());
    }

    static int lengthOrThrow(Object value) {
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException("Expected String");
        }
        return text.length();
    }

    static void printElse(Object value) {
        if (value instanceof String text) {
            System.out.println("matched=" + text);
        } else {
            System.out.println("no-match");
            return;
        }
        System.out.println("after-else=" + text.length());
    }

    public static void main(String[] args) {
        printText("  Java  ");
        printText(42);
        printNonBlank("  ");
        printNonBlank("Text");
        printNonBlank(null);
        System.out.println("checked-length=" + lengthOrThrow("Hello"));
        printElse("ABC");
        printElse(100);
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 -encoding UTF-8 PatternGuardDemo.java
java PatternGuardDemo
~~~

Verified stdout:

~~~text
text=Java
not-a-string
invalid
accepted=Text
length=4
invalid
checked-length=5
matched=ABC
after-else=3
no-match
~~~

Explanation of key points:

1. `printText("  Java  ")` matches `String text`, skips the guard branch, then `strip()` removes leading/trailing whitespace and prints `text=Java`.
2. `printText(42)` does not match `String`, enters the negated branch, and executes `return`. The statement using `text` afterward does not run.
3. `printNonBlank("  ")` is a `String`, but `text.isBlank()` is true, so the guard rejects it; `printNonBlank("Text")` passes the guard and uses `text` outside the `if`.
4. `printNonBlank(null)` is also rejected. Because `instanceof` is false for `null` and `||` short-circuits, Java **does not call** `text.isBlank()` on the unmatched path.
5. `lengthOrThrow("Hello")` shows that `throw` placed in the wrong-type branch also allows using `text` afterward.
6. `printElse("ABC")` illustrates that `text` can be used **after the entire `if/else`**: the `if` branch is true and completes normally, while the wrong-type `else` branch executes `return`. For `100`, the `else` branch prints `no-match` and exits.

Even though `printElse` uses an **unnegated** condition, it relies on the exact same flow scoping rule: only matched paths can reach the point where the variable is used.

## 6. `&&` and `||` Operators When the Condition Has Negation

Java uses **short-circuit evaluation**: for `a && b`, `b` is evaluated only if `a` is true; for `a || b`, `b` is evaluated only if `a` is false. Flow scoping works together with this rule to ensure a pattern variable is always used on a matched path.

### 6.1. Positive pattern combined with `&&`

~~~java
if (value instanceof String text && text.length() >= 4) {
    System.out.println("long-text=" + text);
}
~~~

`text.length()` is valid because the right-hand side runs only when `value instanceof String text` is **true**. If the left-hand side is false, the right-hand side is not evaluated.

### 6.2. Negated pattern combined with `||`

~~~java
if (!(value instanceof String text) || text.isBlank()) {
    return;
}
System.out.println(text.strip());
~~~

This is one of the most useful guard structures:

- When **not a String**, `!(...)` is true → `||` short-circuits → `text.isBlank()` is not evaluated → exits.
- When **a String**, `!(...)` is false → the right side of `||` runs and `text` is definitely matched.
- If the String is empty/blank, `isBlank()` is true → exits.
- If the String is non-blank, the entire condition is false → does not enter the `if` branch → subsequent lines can use `text`.

Here, using `text` inside the right-hand side **and** after the `if` are both valid, for **two related flow scoping reasons**: the right-hand side runs on the matched path; what follows runs only when the guard branch was skipped.

### 6.3. Two error-prone combinations

~~~java
// Invalid: when LHS is false, pattern did NOT match, yet RHS runs.
if (value instanceof String text || text.isBlank()) {
    System.out.println("invalid");
}

// Invalid: when negated LHS is true, pattern did NOT match, yet RHS runs.
if (!(value instanceof String text) && text.isBlank()) {
    System.out.println("invalid");
}
~~~

Both are **intentional compile-error code**, not included in runnable programs. The compiler reports that variable `text` cannot be found in the right operand.

Remember the concise rule:

| Initial pattern | Right operator to use the variable on the RHS |
| --- | --- |
| `value instanceof String text` | `&&` because RHS runs only when the pattern matches |
| `!(value instanceof String text)` | `||` because RHS runs only when the negation is false, i.e., pattern matches |

Changing `&&` to `||` or removing `!` without re-evaluating control flow can make code fail to compile.

## 7. Guards in Loops: Skipping Invalid Elements with `continue`

When filtering elements in a loop, you often do not want to exit the entire method because of one invalid element. You can use `continue` to skip the current iteration:

~~~java
for (Object value : values) {
    if (!(value instanceof String text) || text.isBlank()) {
        continue;
    }
    System.out.println(text.strip());
}
~~~

When the guard branch triggers, `continue` moves to the next iteration without reaching the line using `text`. Therefore, the remaining code in the **current iteration** knows `text` is a valid `String`.

Do not infer that `text` continues to exist after the loop ends: it is a variable tied to the check condition inside the loop, not a variable declared in the enclosing scope.

### Second program: `continue` and `&&` checks

Create file **`PatternContinueDemo.java`**:

~~~java
import java.util.List;

public class PatternContinueDemo {
    static void printNonBlankStrings(List<Object> values) {
        for (Object value : values) {
            if (!(value instanceof String text) || text.isBlank()) {
                continue;
            }
            System.out.println("keep=" + text.strip());
        }
    }

    static String categorize(Object value) {
        if (value instanceof String text && text.length() >= 4) {
            return "long:" + text.length();
        }
        if (value instanceof String text) {
            return "short:" + text.length();
        }
        return "not-string";
    }

    public static void main(String[] args) {
        printNonBlankStrings(
                java.util.Arrays.asList("  Java  ", 17, " ", null, "OK"));
        System.out.println(categorize("Java"));
        System.out.println(categorize("Hi"));
        System.out.println(categorize(null));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 PatternContinueDemo.java
java PatternContinueDemo
~~~

Verified stdout:

~~~text
keep=Java
keep=OK
long:4
short:2
not-string
~~~

In `printNonBlankStrings`, `17` and `null` are not `String`, so they are skipped without calling `isBlank()`, while `" "` matches `String` but is skipped because it is blank. Only `"  Java  "` and `"OK"` are processed with `text.strip()`.

In `categorize`, `text.length() >= 4` executes only when `instanceof` is true. You can reuse the name `text` in a later `if` when the pattern variable from the earlier `if` is no longer in scope along that path; the compiler relies on actual scope rather than forbidding all duplicate pattern names inside one method.

## 8. Compile Errors: Where Pattern Variables Cannot Be Used

To observe real compiler errors, create **`PatternInvalidScope.java`** below. This is an **intentionally non-compiling test** and must be kept separate from the two runnable files:

~~~java
class PatternInvalidScope {
    void incorrectNegatedBranch(Object input) {
        if (!(input instanceof String text)) {
            System.out.println(text); // ERROR: pattern did not match
        }
    }

    void incorrectFallthrough(Object input) {
        if (!(input instanceof String text)) {
            System.out.println("reject"); // does not exit
        }
        System.out.println(text); // ERROR: an unmatched path exists
    }

    void incorrectOr(Object input) {
        if (input instanceof String text || text.isBlank()) {
            System.out.println("invalid");
        }
    }

    void incorrectAnd(Object input) {
        if (!(input instanceof String text) && text.isBlank()) {
            System.out.println("invalid");
        }
    }
}
~~~

Run compiler check (expected non-zero exit code):

~~~bash
javac --release 17 -encoding UTF-8 PatternInvalidScope.java
~~~

Test result: `javac` rejects **four uses** of `text`, all with primary diagnostics `cannot find symbol` / `variable text`, at:

1. `incorrectNegatedBranch` — using `text` inside the `!(instanceof)` branch when true.
2. `incorrectFallthrough` — the guard branch has no `return`/`throw` and can fall through to `println(text)`.
3. `incorrectOr` — right operand of `||` runs when the positive pattern is false.
4. `incorrectAnd` — right operand of `&&` runs when the negated pattern is true.

Exact messages may vary slightly across `javac` versions, but scope errors are **compile-time errors** and do not depend on values passed at runtime.

### How to fix the four errors

- **Error 1:** inside the negated branch, use `input` to log input details, not `text`; or move logic using `text` into an `else` branch.
- **Error 2:** if code after the guard should always process a `String`, add an **unconditional** exit in the wrong-type branch; if you do not want to exit, place logic using `text` in the corresponding `else` branch.
- **Error 3:** to inspect `text` when the pattern matches, replace `||` with `&&`; to reject wrong type or blank string, negate the pattern and use `||`.
- **Error 4:** with a negated pattern and secondary check `text.isBlank()`, replace `&&` with `||`.

Do not try to "fix" errors by casting `(String) input` everywhere: if input has the wrong type, the cast can throw `ClassCastException`. Flow scoping is designed specifically to guarantee type safety along valid paths.

## 9. Using `!` Does Not Mean `text` Is Negated into `null`

A few important distinctions:

**A pattern variable differs from a regular local variable.** The name `text` is declared in the pattern `String text`, but it is only allowed where the compiler proves the pattern matched. This variable is **not** initialized to `null` in the failing branch.

**`null` does not match an `instanceof` type pattern.** When `value == null`, `value instanceof String text` returns false; thus a negated guard naturally filters out null. If code still needs to accept null as a distinct business value, handle it with an explicit branch.

**`!` flips the boolean result, not how the pattern is defined.** Writing `!(value instanceof String text)` means "not a String", yet `text` is valid only when **the underlying `instanceof` expression matched**. Therefore `text` appears in the false branch of the negated expression, or after an early-exiting true branch.

**A branch is considered "unable to complete normally" according to language rules.** An unconditional `return` or `throw` statement is the clearest case. A method call that may throw an exception at runtime is **not** equivalent to an explicit `throw` at compile time; do not rely on "that method always throws" to introduce a pattern variable afterward.

**Pattern variables are not implicitly `final`.** Since the feature stabilized in Java 16, pattern variables are no longer forced to be implicitly `final`. However, reassigning a pattern variable after matching is usually unnecessary for explaining guard clauses; using a new variable with a clear name for transformed data is often more readable. Do not apply the old preview rule claiming all pattern variables must be `final`.

## 10. Designing Readable and Maintainable Guard Clauses

When a method requires input of a specific type for its main processing, there are two options:

**Nesting code inside the true branch:**

~~~java
static void printLabel(Object value) {
    if (value instanceof String label) {
        if (!label.isBlank()) {
            System.out.println(label.strip());
        }
    }
}
~~~

**Negation + early exit:**

~~~java
static void printLabel(Object value) {
    if (!(value instanceof String label) || label.isBlank()) {
        return;
    }
    System.out.println(label.strip());
}
~~~

The two snippets above are **alternative method definitions**, not to be placed with the same signature in one class. For flows primarily processing a valid `String`, the second version avoids extra nesting and keeps `label` in the main body.

Choosing `return`, `throw`, or `continue` depends on **business intent**: invalid data may need to be silently skipped, return a default result, report an explicit error, or skip one item in a collection. Flow scoping supports all of these; the syntax itself does not dictate error-handling policy.

When there are multiple conditions, place the type check first and add secondary checks afterward with `||` in a negated guard, such as `!(input instanceof String s) || s.isBlank()`. Avoid stuffing too many secondary checks into one expression if it becomes hard to read or has side effects.

## 11. Checklist and Self-Check Quiz

Before using a pattern variable outside `if`:

1. Identify whether the **underlying pattern** `value instanceof Type name` matches on the true or false branch of the current condition.
2. If `!` is present, remember that **the negated condition being false** is what proves the underlying pattern matched.
3. When using `&&` or `||`, ask whether the RHS runs when the LHS is true or false.
4. If using `text` after `if`, prove **all non-matching paths have left that location** via `return`/`throw` (or an equivalent valid control-flow construct).
5. Check `null`: for an `instanceof` type pattern, null does not match; short-circuiting must prevent using the variable when unmatched.
6. Run `javac --release 17` when testing Java 17+ code: scope errors are caught immediately at compile time.

Short questions:

| Question | Answer |
| --- | --- |
| After `if (!(x instanceof String s)) return;` can `s` be used? | **Yes**, if the statements are in the block into which `if` introduces `s` after the branch that cannot complete normally |
| Inside `if (!(x instanceof String s)) { ... }` can `s.length()` be called? | **No**, because the true branch is the unmatched path |
| After `if (!(x instanceof String s)) log();` can `s` be used? | **No**, the unmatched path can continue |
| In `x instanceof String s && s.isBlank()` can `s` be used on the RHS? | **Yes**, because the RHS runs only when the pattern matches |
| In `!(x instanceof String s) || s.isBlank()` can `s` be used on the RHS? | **Yes**, because the RHS runs only when the negation is false |
| In `x instanceof String s || s.isBlank()` can `s` be used on the RHS? | **No**, because the RHS runs when the pattern did not match |
| Does `throw` in the negated branch bring `s` into scope after `if`? | **Yes**, if the branch cannot complete normally |

## Official Documentation (Rules Still Applicable)

- **Java Language Specification 26, §6.3.1** — scope of pattern variables in `!`, `&&`, `||`, and expressions: https://docs.oracle.com/javase/specs/jls/se26/html/jls-6.html#jls-6.3.1
- **Java Language Specification 26, §6.3.2** — flow scoping of pattern variables across `if` statements and branches that cannot complete normally: https://docs.oracle.com/javase/specs/jls/se26/html/jls-6.html#jls-6.3.2
- **Java Language Specification 17, §6.3.2.2** — `if` statement rules for Java 17: https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.3.2.2
- **OpenJDK JEP 394 — Pattern Matching for instanceof**, finalized in Java 16: https://openjdk.org/jeps/394
- **Oracle Java SE 16 Language Changes**, confirming the feature requires no preview and pattern variables are no longer implicitly `final`: https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html
