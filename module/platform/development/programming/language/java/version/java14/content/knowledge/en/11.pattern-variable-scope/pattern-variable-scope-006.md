# Definite Matching After `return` or `throw` — `instanceof` Pattern Variable Scope

## Learning Objectives

In Java, an `instanceof` type pattern can both check a runtime type and bind a variable of a specific type: `value instanceof String text`. However, **declaring a variable does not mean that variable can be used on every subsequent line**. Pattern variable scope follows **control flow** (*flow scoping*): only at points where the compiler is certain the pattern has matched (*definitely matched*) is the variable name allowed to appear.

This lesson focuses on a very useful case: after an `if` statement checking a **non-matching condition**, if that branch definitely executes `return` or `throw`, then statements after the `if` can run only when the pattern **has matched**. You will understand the mechanism, apply guard clauses, distinguish branches that truly cannot complete normally from branches that can continue, and recognize related compile errors.

This knowledge is based on **pattern matching for `instanceof` finalized in Java 16**, which still applies in modern Java. Hands-on code uses **JDK 17 or newer**, without needing `--enable-preview` or outdated Java 14 preview flags.

## 1. The `instanceof` Pattern Produces Proof of Type Match

Traditional style inside a method:

```java
Object value = "Java";
if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length());
}
```

Style using a type pattern:

```java
Object value = "Java";
if (value instanceof String text) {
    System.out.println(text.length()); // 4
}
```

The expression `value instanceof String text` does the following:

1. Checks whether the runtime reference matches type `String`.
2. When matched, binds the name `text` to the tested reference, with type `String`.
3. Allows using `text` at locations where flow analysis knows for certain the pattern matched, without adding `(String) value`.

If `value` is `null` or an object that is not a `String`, `instanceof String` returns `false`. There is no valid `text` variable on the false path. Matching the pattern **does not automatically trim strings, check for empty strings, copy objects, or parse Strings into numbers**; those steps are the responsibility of business code.

## 2. Why Isn't the Variable Automatically Usable After a Normal `if`?

Consider this **intentionally non-compiling snippet**:

```java
static int broken(Object input) {
    if (input instanceof String text) {
        System.out.println("matched");
    }
    return text.length(); // ERROR: text is not in scope here.
}
```

There are two paths reaching `return text.length();`:

- Input is a `String`: the pattern matches, the `if` branch runs, and then execution continues.
- Input is not a `String`: the `if` branch is skipped and execution **still continues**.

Because the second path exists, the compiler cannot conclude `text` has been bound. Having `text` "declared" in the condition is not enough; **the point of use must be guaranteed by every execution path that can reach it**.

Visualized as a flow:

```text
input instanceof String text ?
           |
        +--+--+
      true   false
        |      |
      if-body  |
        |      |
        +---+--+
            |
      return text.length()
      (UNSAFE)
```

The simple solution is to use `text` only in the true branch, or **eliminate the false branch** before using the variable in the rest of the method.

## 3. Guard Clause with `return`: The Unmatched Branch Cannot Continue

This syntax is **valid**, because `return` directly terminates the method call on the path where the pattern does not match:

```java
static String trimOrDash(Object input) {
    if (!(input instanceof String text)) {
        return "-";
    }

    // Reached only when input instanceof String text was true.
    return text.strip();
}
```

Step-by-step analysis:

1. `input instanceof String text` matches if input is a `String`.
2. The `!` operator flips the result: `!(...)` is **true** when the underlying pattern **does not match**.
3. If the non-matching branch is taken, `return "-"` exits the method immediately; there is no path from this branch to `text.strip()`.
4. If the negated condition is false, meaning the underlying pattern is true, the program skips the `if` branch and proceeds straight to the last line.
5. Because every path able to reach `return text.strip()` has matched, the compiler allows using `text` **after the `if` statement**, throughout the remainder of the enclosing block.

For example: `trimOrDash("  A  ")` returns `"A"`; `trimOrDash(7)` and `trimOrDash(null)` return `"-"`. For a whitespace-only string, `strip()` returns an empty string; there is no extra rule here turning an empty string into `"-"`.

### Core Condition According to the JLS

In the case of `if (e) S` **with no `else`**, a pattern variable can be brought into scope after the entire `if` statement when:

- The variable is introduced by condition expression `e` on the **false condition path** (e.g., negated `!(input instanceof String text)`); and
- The branch statement/body `S` **cannot complete normally**, for example containing only a valid `return` or direct `throw` along every path of the branch.

This combination is key: if the unmatched branch can continue, the compiler will not recognize `text` after `if`. If negation is omitted, `return` exits only on the **matching** path, and the **non-matching** path still continues — so the variable cannot be used afterward either.

## 4. Guard Clause with `throw`: Only Valid Values Proceed

A direct `throw` also prevents the failed-check branch from completing normally:

```java
static int requireTextLength(Object input) {
    if (!(input instanceof String text)) {
        throw new IllegalArgumentException("expected String");
    }
    return text.length();
}
```

When input is `"abc"`, the pattern matches and returns `3`. When input is `42` or `null`, the unmatched branch throws `IllegalArgumentException`; `return text.length()` does not execute.

Difference between the two policies:

| Guard | When unmatched | When matched |
| --- | --- | --- |
| `return defaultValue;` | Method returns a default value | Continues with a specifically typed pattern variable |
| `throw new IllegalArgumentException(...);` | Method fails with an exception | Continues with a specifically typed pattern variable |

Both guarantee **the unmatched path cannot continue**. Choose `return` when invalid input is treated as a normal case with a valid fallback; choose `throw` when invalid input violates the contract.

An uncaught runtime exception here terminates the method abruptly. If there is a `catch` at the call site, the exception may be handled **in the caller**; that does not cause lines after `throw` in this method to execute.

## 5. Comparison Diagram: Valid `return`/`throw` vs. Paths Without Sufficient Guarantee

### 5.1. Valid path: negation + terminating the unmatched branch

```text
 !(input instanceof String text)
                |
            +---+---+
           true   false
            |       |
          return    pattern matched
        or throw      |
            X         v
                   text.strip()
                   (VALID)
```

`X` marks a terminated path that does not reach statements after `if`.

### 5.2. Invalid: `return` placed on the matched path

```java
// INTENTIONALLY INVALID:
static int wrongDirection(Object input) {
    if (input instanceof String text) {
        return text.length();
    }
    return text.length(); // ERROR.
}
```

When input is **not a String**, `if` is false and the method still reaches the second line; `text` is unbound. Having the matched branch `return` does not help the unmatched path.

### 5.3. Invalid: negated branch can complete normally

```java
// INTENTIONALLY INVALID:
static int maybeContinue(Object input, boolean strict) {
    if (!(input instanceof String text)) {
        if (strict) {
            throw new IllegalArgumentException("expected String");
        }
        // strict=false: a path still continues.
    }
    return text.length(); // ERROR.
}
```

It is not enough for *part* of the unmatched branch to have `throw` or `return`. The compiler must have proof that **every path** the unmatched branch can take fails to complete normally.

A fixed version can be written:

```java
static int alwaysReject(Object input) {
    if (!(input instanceof String text)) {
        throw new IllegalArgumentException("expected String");
    }
    return text.length();
}
```

### 5.4. Invalid: calling a method that always throws, which the compiler cannot prove

```java
// INTENTIONALLY INVALID example:
static void fail() {
    throw new IllegalArgumentException("rejected");
}

static int unsafe(Object input) {
    if (!(input instanceof String text)) {
        fail(); // Just a method invocation statement with void return type.
    }
    return text.length(); // ERROR: the if branch can complete normally.
}
```

A human reading `fail()`'s body knows it always throws an exception. However, for the **cannot complete normally** rule here, a *method invocation statement* is not treated as unable to complete normally just because you know or expect the called method always throws. The compiler does not perform whole-program analysis like "this function always throws" to bring a pattern variable out of `if`.

Use `throw` directly, use an appropriate `return`, or restructure the condition so scope obeys language rules. For example, if you want to leverage a helper that constructs the exception object, you can use `throw reject(input);` when the helper **returns the exception**:

```java
static IllegalArgumentException reject(Object value) {
    return new IllegalArgumentException("expected String: " + value);
}

static int safe(Object input) {
    if (!(input instanceof String text)) {
        throw reject(input); // This statement itself is throw.
    }
    return text.length();
}
```

The two methods in the fixed snippet **are just code inside the same class**, without a standalone `main`. Note that if the `reject` helper throws before returning, the error path still terminates abruptly; even so, the scoping rule is established by the explicit `throw` statement, not by guessing the helper's internal behavior.

## 6. No Negation, Yet `else` Definitely Throws

An `if/else` structure can also make a variable usable after the conditional statement:

```java
static String lowercaseOrFail(Object input) {
    if (input instanceof String text) {
        // Matched path can complete normally.
    } else {
        throw new IllegalArgumentException("String required");
    }

    // Unmatched path threw, so text definitely matched.
    return text.toLowerCase(java.util.Locale.ROOT);
}
```

The `then` branch runs when the pattern matches and can continue; the `else` branch does not match and **cannot continue** due to `throw`. After `if/else`, all live paths are paths where `text` is bound.

This is a valid option, though if the `then` branch has nothing to do, the negated + guard clause form in sections 3–4 is usually shorter and clearer.

### What if `else` has `return` instead of `throw`?

```java
static String uppercaseOrDash(Object input) {
    if (input instanceof String text) {
        // Success path continues.
    } else {
        return "-";
    }
    return text.toUpperCase(java.util.Locale.ROOT);
}
```

Also valid: the unmatched branch executes `return` out of the method. **There is no mandatory restriction** that you must write `!` to get flow scoping after an `if` statement; what decides is the structure **success path continues, failure path terminates**.

Note that small example snippets are standalone only at the method level: place them inside a class before compiling. A complete example with `main` is in section 8.

## 7. Combining Type Checks with Validation After the Guard

Pattern matching verifies the **type**, not business rules such as non-blank strings or minimum length.

### 7.1. Using two guard clauses

```java
static String requireCode(Object input) {
    if (!(input instanceof String text)) {
        throw new IllegalArgumentException("not a String");
    }
    String code = text.strip();
    if (code.isBlank()) {
        throw new IllegalArgumentException("blank code");
    }
    return code;
}
```

- The first guard ensures `text` is definitely bound afterward.
- The second guard checks content *after* the type has been confirmed.
- This is easy to extend if each validation step needs its own error message.

### 7.2. Using `&&` in the type pattern, then negating the whole condition

```java
static int lengthAtLeastThree(Object input) {
    if (!(input instanceof String text && text.length() >= 3)) {
        throw new IllegalArgumentException("length must be >= 3");
    }
    return text.length();
}
```

`&&` calls `text.length()` only when `input instanceof String text` is true. If the pattern fails or length is less than 3, the negation is true and the guard throws an exception. When execution reaches the final line, `instanceof` has definitely matched and the length requirement is satisfied.

If input is `null` or another type, the RHS `text.length()` is not evaluated. This is a benefit of **short-circuit evaluation** and flow-based match proof.

### 7.3. An `||` construct can be valid when the variable is guaranteed on the RHS

```java
static String nonBlank(Object input) {
    if (!(input instanceof String text) || text.isBlank()) {
        throw new IllegalArgumentException("expected nonblank String");
    }
    return text.strip();
}
```

The first condition is `!(input instanceof String text)`. With `||`, Java evaluates `text.isBlank()` only when the LHS is **false**. That proves the underlying pattern was **true** before calling a method on `text`.

If the whole `||` expression is **false** and the throw branch is skipped, `text` matched and is non-blank, so `return text.strip()` is valid.

Compare with the **intentionally invalid** style:

```java
// INTENTIONALLY INVALID:
if (input instanceof String text || text.isBlank()) {
    System.out.println("ok");
}
```

In the invalid example, the RHS is evaluated **when the underlying pattern did not match**. There is no proof `text` exists, so the compiler rejects it.

## 8. Complete Java 17+ Program

Save the entire example below as **`PatternGuardFlowDemo.java`**. The program uses `return`, `throw`, `else`, and short-circuit conditions to make clear exactly when a pattern variable is in scope.

```java
import java.util.Locale;

public final class PatternGuardFlowDemo {
    private PatternGuardFlowDemo() {
    }

    static String normalize(Object input) {
        if (!(input instanceof String text)) {
            return "NOT_TEXT";
        }

        String clean = text.strip();
        return clean.isEmpty()
                ? "BLANK"
                : "TEXT:" + clean.toUpperCase(Locale.ROOT);
    }

    static int requireLength(Object input) {
        if (!(input instanceof String text)) {
            throw new IllegalArgumentException("expected String");
        }
        return text.length();
    }

    static String requireNonBlank(Object input) {
        if (!(input instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException(
                    "expected nonblank String");
        }
        return text.strip();
    }

    static String lowercaseViaElse(Object input) {
        if (input instanceof String text) {
            // Success path can finish normally.
        } else {
            throw new IllegalArgumentException("String required");
        }
        return text.toLowerCase(Locale.ROOT);
    }

    static int requireMinLength(Object input) {
        if (!(input instanceof String text && text.length() >= 3)) {
            throw new IllegalArgumentException("min length 3");
        }
        return text.length();
    }

    private static void check(boolean passed, String label) {
        if (!passed) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        check(normalize("  Java  ").equals("TEXT:JAVA"),
                "normalize String");
        check(normalize(Integer.valueOf(7)).equals("NOT_TEXT"),
                "normalize other type");
        check(normalize(null).equals("NOT_TEXT"),
                "normalize null");
        check(normalize("  ").equals("BLANK"),
                "normalize blank");

        System.out.println("normalize text = " + normalize("  Java  "));
        System.out.println("normalize number = " + normalize(7));
        System.out.println("normalize null = " + normalize(null));
        System.out.println("normalize blank = " + normalize("  "));

        check(requireLength("abc") == 3, "length");
        System.out.println("length = " + requireLength("abc"));

        try {
            requireLength(7);
            throw new AssertionError("must reject non-String");
        } catch (IllegalArgumentException ex) {
            System.out.println("bad type = " + ex.getMessage());
        }

        check(requireNonBlank("  Hi  ").equals("Hi"),
                "nonblank String");
        System.out.println(
                "nonblank = " + requireNonBlank("  Hi  "));

        try {
            requireNonBlank("   ");
            throw new AssertionError("must reject blank String");
        } catch (IllegalArgumentException ex) {
            System.out.println("bad blank = " + ex.getMessage());
        }

        check(lowercaseViaElse("ALPHA").equals("alpha"),
                "else matching");
        System.out.println("else = " + lowercaseViaElse("ALPHA"));

        try {
            lowercaseViaElse(null);
            throw new AssertionError("must reject null");
        } catch (IllegalArgumentException ex) {
            System.out.println("bad else = " + ex.getMessage());
        }

        check(requireMinLength("Java") == 4, "min length");
        System.out.println("min length = " + requireMinLength("Java"));

        try {
            requireMinLength("Hi");
            throw new AssertionError("must reject short String");
        } catch (IllegalArgumentException ex) {
            System.out.println("bad length = " + ex.getMessage());
        }
    }
}
```

### Compile and Run Commands

In the directory containing `PatternGuardFlowDemo.java`, use JDK 17 or newer:

```bash
javac --release 17 PatternGuardFlowDemo.java
java PatternGuardFlowDemo
```

**Exact expected stdout in order:**

```text
normalize text = TEXT:JAVA
normalize number = NOT_TEXT
normalize null = NOT_TEXT
normalize blank = BLANK
length = 3
bad type = expected String
nonblank = Hi
bad blank = expected nonblank String
else = alpha
bad else = String required
min length = 4
bad length = min length 3
```

### Explanation of Key Execution Paths

1. `normalize` uses **negation + return**. After the guard, `text` is definitely a `String`. For `Integer` or `null`, the method already returned `NOT_TEXT` and cannot reach `strip()`.
2. `requireLength` uses **negation + throw**. For `"abc"`, it returns `3`; for `7`, it throws before any unmatched variable can be used.
3. `requireNonBlank` checks with `||` in the right direction: the RHS `text.isBlank()` runs only when input is a `String`. If either check fails, the `throw` branch ends the method.
4. `lowercaseViaElse` demonstrates `if/else`: the unmatched branch executes `throw`, while the matched branch can complete normally; after the `if`, `text` is allowed.
5. `requireMinLength` checks `instanceof` combined with `&&`, negates the whole expression, and throws if unmet. When reaching `return text.length()`, the compiler has proof the type matched and the length requirement holds.
6. The `check(...)` calls throw `AssertionError` if valid results are wrong. The `try/catch` blocks verify the actual failure is the expected `IllegalArgumentException`; if an invalid case unexpectedly fails to throw, the program throws `AssertionError` rather than silently passing.

**Version note:** `--release 17` enforces Java 17 syntax and APIs when compiling with a JDK that supports that flag. To verify runtime behavior in a project, run with `java` from the target runtime, not only by checking the compile command.

## 9. Reference Table: "Definitely Matched After `if`?"

| Construct | Use variable after `if`? | Why |
| --- | --- | --- |
| `if (o instanceof String s) { ... }` | **Cannot assume** | The false branch can continue |
| `if (!(o instanceof String s)) return "-";` | **Yes** | The unmatched path terminates with `return` |
| `if (!(o instanceof String s)) throw new IllegalArgumentException();` | **Yes** | The unmatched path terminates with `throw` |
| `if (!(o instanceof String s)) { if (strict) throw ...; }` | **No** | The `strict == false` path continues |
| `if (!(o instanceof String s)) reject();` | **Not by default** | A `void` call can complete normally under compiler analysis |
| `if (o instanceof String s) return s;` | **No** | The unmatched path is the one that continues |
| `if (o instanceof String s) { } else { throw ...; }` | **Yes** | Matched path continues, unmatched branch terminates |
| `if (!(o instanceof String s) || s.isBlank()) throw ...;` | **Yes** | RHS is checked only when pattern matches; failure throws |
| `if (!(o instanceof String s && s.length() >= 3)) throw ...;` | **Yes** | If execution continues, the whole original condition is true |

In the table, `...` is an illustrative abbreviation. When analyzing a real program, inspect the entire branch body; an extra condition or continuation path can change the analysis result. For example, a `return` inside a nested `if` while other paths fall out of the end of the block **is insufficient**.

## 10. Subtle Notes on "Cannot Complete Normally"

### 10.1. The compiler proves it from syntax structure and JLS rules

A function call that you *know in practice* always throws an exception is still not equivalent to an explicit `throw` when checking pattern variable scope. The compiler does not analyze every implementation of called methods to deduce they never return.

Similarly, calling `System.exit(...)` is not a reliable substitute for `return`/`throw` to extend pattern variable scope. It is a method call; avoid using it in such validation logic anyway because it stops the JVM process and makes testing difficult.

### 10.2. A `catch` inside the branch can let the unmatched path continue

```java
// INTENTIONALLY INVALID CODE:
static int caughtInside(Object input) {
    if (!(input instanceof String text)) {
        try {
            throw new IllegalArgumentException("invalid");
        } catch (IllegalArgumentException ex) {
            System.out.println("ignored");
        }
    }
    return text.length(); // ERROR: unmatched branch can complete normally.
}
```

Although `throw` is present, the exception is caught **inside the same branch** and execution reaches the end of the block; thus the compiler has no proof the unmatched path terminated.

Conversely, a `try/catch` **at the method call site** does not make a `throw` branch inside `requireLength` resume at the statement after the guard. Calls and control-flow scope must be analyzed in their proper places.

### 10.3. Scope does not escape an enclosing block

```java
static void insideBlock(Object input) {
    {
        if (!(input instanceof String text)) {
            return;
        }
        System.out.println(text.length()); // Valid.
    }
    // text is no longer in scope here.
}
```

Even with `return` on the unmatched path, a pattern variable does not become a global variable. After the block containing the `if` statement ends, `text` cannot continue to be used outside the scope granted by rule `6.3`.

### 10.4. `return` or `throw` does not automatically make input valid

`input instanceof String text` only confirms the runtime object is a non-null `String`. `""` and `"   "` **still match** the pattern, so if the contract requires non-empty/non-blank, additional validation is needed. For generic containers, a matching `List<?>` does not prove its elements are all `String`.

Do not turn flow scoping into an excuse to skip validation, boundary checks, or proper API exception handling.

### 10.5. Difference from definite assignment of regular variables

`definitely matched` applies to **variables declared via a pattern**; it is conceptually related to, yet not identical with, **definite assignment** of regular local variables. For instance, the compiler can allow a pattern variable to appear *after* an `if` statement even though its textual declaration is inside the condition expression, because flow scoping rules provide proof along all paths reaching the point of use.

## 11. Common Mistakes and How to Fix Them

### Mistake: `return` on the matched path while still trying to use the variable on the unmatched path

```java
// INTENTIONALLY INVALID:
if (input instanceof String s) {
    return s;
}
System.out.println(s);
```

When `input` is not a `String`, the method continues without `s`. Use `if (!(input instanceof String s)) return ...;` if you want to process `s` in the remainder.

### Mistake: failing to terminate every path of the failure branch

```java
// INTENTIONALLY INVALID:
if (!(input instanceof String s)) {
    if (flag) {
        return "-";
    }
}
return s.strip();
```

If `flag` is false, the unmatched path still reaches the last line. You must ensure **all branches** of the failure condition terminate or handle the unmatched input type.

### Mistake: using `return` inside a lambda and thinking it exited the outer method

```java
// INTENTIONALLY INVALID:
if (!(input instanceof String s)) {
    Runnable task = () -> {
        return; // Only returns from the lambda's Runnable.run().
    };
    task.run(); // Outer method can still continue.
}
return s.strip();
```

A `return` statement inside a lambda only terminates **the lambda**, not the enclosing method. Code in the unmatched branch can still complete normally, so `s` cannot be used after `if`.

### Mistake: calling a throwing helper without a `throw` statement here

```java
// INTENTIONALLY INVALID under flow scoping:
if (!(input instanceof String s)) {
    alwaysThrows(); // Compiler does not infer this call never returns.
}
return s.strip();
```

Use an explicit `throw` statement in the branch, or turn the helper result into a value and `return` it. Do not rely on assumptions about a helper's implementation to alter variable scope rules.

### Mistake: mixing up guards and negation

```java
if (!(input instanceof String s)) {
    return "INVALID";
}
return s.strip(); // Valid.
```

This pattern is completely different from:

```java
// INTENTIONALLY INVALID:
if (input instanceof String s) {
    return "VALID";
}
return s.strip();
```

Flipping negation while keeping the `return` location flips which path continues; this is an easy mistake to make when refactoring code.

## 12. Self-Verifiable Practice Exercise

Write `static String normalizeCode(Object input)` yourself according to these requirements:

1. If not a `String` (including `null`), return `"INVALID_TYPE"` using a **guard clause with `return`**.
2. If the type matches, use the pattern variable **after** the guard, call `strip()`; if empty, throw `IllegalArgumentException("blank code")`.
3. If the string after `strip()` is shorter than 3 characters, throw `IllegalArgumentException("code too short")`.
4. If valid, return uppercase using `toUpperCase(Locale.ROOT)`.
5. Do not use a `(String)` cast; let the compiler verify pattern variable scope.

| Input | Expected result |
| --- | --- |
| `"  java  "` | `"JAVA"` |
| `"ab"` | `IllegalArgumentException("code too short")` |
| `""`, `"  "` | `IllegalArgumentException("blank code")` |
| `Integer.valueOf(7)`, `new Object()` | `"INVALID_TYPE"` |
| `null` | `"INVALID_TYPE"` |

Next, write `static int lengthRequired(Object input)` using a **guard clause with `throw`**, with `if (!(input instanceof String s)) throw new IllegalArgumentException("expected String");` followed by `return s.length();`.

Finally, try deliberate variations:

- Remove `!` while still doing `throw`/`return` in the matching branch and using `s` after `if`: predict the scope error.
- Put `throw` inside a nested `if (flag)`, leaving the other path to fall out of the block: can the compiler still prove the pattern definitely matched?
- Replace `throw new IllegalArgumentException(...)` with calling `fail()` whose body always throws: explain why this does not satisfy the statement's *cannot complete normally* rule.
- Use `if (!(input instanceof String s) || s.isBlank()) throw ...;`: explain why both the RHS of `||` and the line after `if` can use `s`.
- Wrap the guard in `{ ... }`, then try using `s` outside that block: check block-level scope limits.

A satisfactory solution must prove **which execution paths reach the point of use, how the unmatched path terminated, and whether any branch can still complete normally**, rather than merely memorizing `return`/`throw` syntax.

## References

- [Java Language Specification (Java SE 26), `6.3 and `6.3.2.2 — Scope of a Declaration, if Statements](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-6.html#jls-6.3.2.2): flow scoping conditions, especially the rule for branches that cannot complete normally.
- [Java Language Specification (Java SE 26), `14.1 and `14.22 — Normal/Abrupt Completion, Unreachable Statements](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html): mechanics of return/throw and normal completion.
- [Oracle Java SE 17 — Pattern Matching for the instanceof Operator](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof-operator.html): type pattern and guard clause examples stable on Java 17.

**Remember:** Just writing `return` or `throw` somewhere in code does not automatically expand a pattern variable's scope. Only when **no unmatched path can reach the point of use** does the compiler know the variable is bound. Negating `instanceof` + a `return`/`throw` guard is simple, clear, and remains valid in modern Java.
