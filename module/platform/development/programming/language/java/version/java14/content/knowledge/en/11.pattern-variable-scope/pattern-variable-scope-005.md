# Restrictions on Using Pattern Variables with the `||` Operator in Java

> **Scope:** This lesson belongs to **Java 14 → Pattern Variable Scope** while applying **current Java rules**. Pattern matching for `instanceof` was introduced as a preview around Java 14 and became a standard feature in **Java 16** (JEP 394). Examples use Java **17+**, without needing `--enable-preview`. The lesson focuses specifically on the **short-circuit OR operator `||`**, how the compiler determines pattern variable **scope**, and how it differs from `&&`.

## 1. Objectives

After this lesson, you should be able to:

1. Explain why `value instanceof String s || s.isBlank()` **does not compile**, even though `s` is declared in the left operand.
2. Understand when `s` is considered **definitely matched** at the right operand of `||`.
3. Write the negated pattern properly: `!(value instanceof String s) || s.isBlank()`.
4. Determine whether a pattern variable can be used in **`if`/`else` branches** and in **statements after a guard clause**.
5. Distinguish `||` from `&&`, `!`, and `|` so you do not use a variable before the pattern match is proven.
6. Recognize errors when declaring the same pattern variable name in two OR branches, and choose the proper alternative.
7. Verify every conclusion with Java 17+ examples that have exact compile commands and deterministic stdout.

## 2. An `instanceof` Pattern Variable Exists Only When the Compiler Proves a Match

In current Java, the expression:

```java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.length());
}
```

does more than check a type. If the check succeeds, a **pattern variable** named `text` of type `String` is initialized from `value`. However, **a pattern variable's scope does not simply extend from its declaration to the end of the block** like many regular local variables.

JLS `6.3` uses flow analysis (**flow scoping**) to determine exactly where a variable is matched and allowed to be used. Key concepts are:

- **Introduced when true:** An expression guarantees a pattern variable is matched if the expression evaluates to `true`.
- **Introduced when false:** An expression guarantees a pattern variable is matched if the expression evaluates to `false`.
- **Definitely matched at point of use:** Every control-flow path that actually reaches that location has matched and initialized the pattern variable.

For `value instanceof String text`, `text` is **introduced when true**, because only when the result is `true` do we know `value` is a `String` and `text` has been assigned.

When `value` is not a `String` or is `null`, `instanceof` returns `false` and **there is no matched `text` value**. Java therefore forbids using `text` at locations reachable via the failed check branch.

**This is a compile-time type and scope check.** The compiler does not rely on you "knowing for sure" that test data is a string to ignore the remaining paths.

## 3. Nature of `||`: The Right-Hand Side Runs Only When the Left-Hand Side Is `false`

The conditional OR operator `a || b` is evaluated left-to-right and **short-circuits**:

| Value of `a` | Evaluate `b`? | Result of `a || b` |
| --- | --- | --- |
| `true` | **No** | `true` |
| `false` | **Yes** | Equal to result of `b` |

Therefore, when the compiler checks whether a pattern variable can be used in `b`, the right question is:

**If `a` is `false` and the program must evaluate `b`, has the pattern variable definitely matched?**

JLS **`6.3.1.2 — Conditional-Or Operator `||`** specifies:

> A pattern variable introduced by the left-hand operand **when false** is definitely matched at the right-hand operand.

At the same time, the overall `a || b` can introduce a pattern variable **when false**, if one of the two operands introduces that variable when false. There is no general rule introducing a variable **when true** for an OR expression, because a `true` result can come from two different evaluation paths.

This is a key difference from the `&&` operator, where the right operand runs only when the left operand is `true`.

## 4. Common INVALID Case: Positive `instanceof` on the Left of `||`

Consider this code inside a method:

```java
// INTENTIONALLY INVALID: does not compile.
if (value instanceof String text || text.isBlank()) {
    System.out.println("accepted");
}
```

Path-by-path analysis:

1. If `value instanceof String text` is `true`, Java **does not evaluate the RHS**, so `text.isBlank()` is not called.
2. If the `instanceof` expression is `false`, Java **must evaluate the RHS**.
3. Yet at that point `text` **has not been matched or initialized**, because `value` is not a string or is `null`.
4. Thus `text` is **not in valid scope** on the RHS; the compiler reports an error, typically cannot find symbol `text`.

It cannot be fixed with `(value instanceof String text) || text.isBlank()`: **parentheses do not change** the condition branch that enters the RHS. Switching to `|` (non-short-circuit OR) does not fix scope either and also loses short-circuiting benefits.

### 4.1. Why cannot `||` be saved by "check first, then use"?

Some developers read code left to right and assume placing `instanceof String text` first allows the right side to use `text`. That is wrong because pattern variable scope is not determined solely by source order.

You must ask **when the RHS runs**, not **where the LHS is written**. With `||`, the RHS runs when the LHS is **false**. For a positive `instanceof`, false is precisely the **pattern-mismatch** case.

### 4.2. If you only want to combine two independent checks

Suppose you only want to allow a string **or** an independent flag:

```java
static boolean allowed(Object value, boolean force) {
    return value instanceof String || force;
}
```

This is an illustrative method snippet without its own `main`. Plain `instanceof String` syntax returns a boolean without declaring a pattern variable. When you do not need to use the matched string value, there is no need to create `text`.

If you need to process the string value, place the logic using `text` in a branch where the compiler has proven a match, such as `if (value instanceof String text) { ... }` or `&&`.

## 5. VALID Case: Negating the Pattern Before `||`

A common validation pattern is:

```java
if (!(value instanceof String text) || text.isBlank()) {
    return "invalid";
}
return text.strip();
```

These are statements inside a **method returning `String`**. The construct is valid in Java 17+.

Explanation:

- `value instanceof String text` is `true` when `value` matches `String`.
- `!` negates the value, so `!(value instanceof String text)` is **false when the pattern matched**.
- The RHS `text.isBlank()` of OR runs only if the LHS is **false**.
- Therefore, on the RHS, the compiler **knows for certain** `text` matched and has type `String`.
- If `value` is not a string, the LHS is `true`, and OR short-circuits without calling `text.isBlank()`.

You can visualize it as:

```text
                  value instanceof String text
                         /          \
                  no match           match
                       |                |
            !(...) is true       !(...) is false
                       |                |
            OR short-circuits    run text.isBlank()
            do not use text      text is definitely a String
```

### 5.1. Example table with input data

| `value` | `value instanceof String text` | `!(...)` | Does `text.isBlank()` run? | OR condition |
| --- | --- | --- | --- | --- |
| `"Java"` | `true` | `false` | Yes, returns `false` | `false` |
| `"   "` | `true` | `false` | Yes, returns `true` | `true` |
| `42` | `false` | `true` | No | `true` |
| `null` | `false` | `true` | No | `true` |

`String.isBlank()` has been a stable API since Java 11, so Java 17+ examples can use it. This condition both checks the type and avoids using blank strings when data is invalid.

**Distinction to make:** The RHS is allowed to use `text` because **the LHS being false proves a match**, not because the pattern variable "already existed beforehand" or because Java converts `value` to `String` despite a failed check.

## 6. Why Does `&&` Allow the Opposite Style?

The conditional AND operator `a && b` evaluates `b` only when `a` is **true**:

```java
if (value instanceof String text && !text.isBlank()) {
    System.out.println(text.strip());
}
```

Here, the LHS `value instanceof String text` being **true** is proof the pattern matched, so `text` is safe in the right operand. If the LHS is false, `&&` short-circuits and never calls `text.isBlank()`.

Two common idioms share the goal of checking "must be a String and non-blank" but are used in different flows:

| Purpose | Expression | When is matched data processed? |
| --- | --- | --- |
| Proceed when valid | `value instanceof String text && !text.isBlank()` | `true` branch of `if`. |
| Return error immediately when invalid | `!(value instanceof String text) || text.isBlank()` | After a guard clause that terminates when the condition is `true`. |

By De Morgan's law, the negation of `A && B` is `!A || !B`. Setting `A = value instanceof String text` and `B = !text.isBlank()`, the negation `!A || !B` becomes `!(value instanceof String text) || text.isBlank()`.

**Note on pattern variable names:** Even though both conditions are boolean-equivalent, where `text` may be used in **`then`/`else`/code after `if`** still depends on flow scoping and whether branches can complete normally.

## 7. Variable Scope in `if` and `else` Branches

### 7.1. When OR returns `true`: pattern match is not guaranteed

```java
// INTENTIONALLY INVALID on the line using text.
if (value instanceof String text || allowFallback) {
    System.out.println(text.length()); // Compile ERROR
}
```

Suppose `allowFallback` is a boolean variable. The OR condition can be true because:

- `value` is a `String`: `text` matched; or
- `value` is not a `String` while `allowFallback` is `true`: `text` **did not match**.

Therefore you cannot use `text` inside the `then` branch as an always-present value. The condition `if (value instanceof String text || allowFallback)` itself can be valid if **`text` is not used out of scope**; the error happens when you try to use the variable in an unguaranteed branch.

**Fix when branching on data is needed:**

```java
if (value instanceof String text) {
    System.out.println("string=" + text);
} else if (allowFallback) {
    System.out.println("fallback");
}
```

In the first branch, `text` definitely has a value. The later branch does not use `text`.

### 7.2. When the OR in section 5 returns `false`: pattern definitely matched

Consider:

```java
if (!(value instanceof String text) || text.isBlank()) {
    System.out.println("invalid");
} else {
    System.out.println("valid=" + text.strip());
}
```

The `else` branch runs only when **the entire OR is false**. At that point:

1. `!(value instanceof String text)` must be false → `instanceof` succeeded.
2. `text.isBlank()` is also false → the string does not contain only whitespace.
3. `text` is therefore considered definitely matched by the compiler inside `else`.

**Do not assume the pattern variable is also available in the `then` branch.** The `then` branch can run when the pattern did not match; accessing `text` there causes a compile error.

### 7.3. Leaving a guard clause that ends with `return` or `throw`

A very practical pattern:

```java
static String normalize(Object value) {
    if (!(value instanceof String text) || text.isBlank()) {
        return "invalid";
    }

    return text.strip();
}
```

At `return text.strip()` below:

- To reach this statement, the program must **not** enter the `if` branch.
- The OR condition must be **false**, so `value instanceof String text` matched.
- The `if` branch ends with `return`, so execution cannot fall through from the error branch to the code below.
- Per JLS `6.3.2.2`, pattern variable `text` is brought into scope in subsequent statements in this case.

Similarly with `throw new IllegalArgumentException(...)` in the error branch. However, if you only log without `return`/`throw`, execution from the error branch still continues; the compiler cannot guarantee `text` matched afterward.

```java
// INTENTIONALLY INVALID: the if branch can complete normally.
if (!(value instanceof String text) || text.isBlank()) {
    System.out.println("invalid");
}
System.out.println(text.length()); // ERROR: text is not guaranteed to match
```

## 8. General "When True" and "When False" Rules

To understand more complex Boolean expressions, remember the exact rules in JLS `6.3.1`:

| Construct | Condition to use pattern variable on RHS | What can be guaranteed for the whole expression |
| --- | --- | --- |
| `obj instanceof String s` | This is a pattern declaration, not a binary operator | Introduces `s` **when true**. |
| `!(obj instanceof String s)` | `!` flips the check outcome | Introduces `s` **when false**. |
| `a && b` | Variables introduced by `a` **when true** are in scope in `b` | Can introduce variables **when true**; no general **when false** guarantee. |
| `a || b` | Variables introduced by `a` **when false** are in scope in `b` | Can introduce variables **when false**; no general **when true** guarantee. |
| `(a)` | Parentheses do not change value | Preserves `a`'s variable introduction when true/false. |

**Analysis tip:** For `||`, examine **LHS false**. For `&&`, examine **LHS true**. For `!`, **flip true/false**. Only then analyze `if`, `else`, or guard clauses.

The keyword **introduced** here is JLS scope-analysis terminology; it does not mean the program creates a new variable on every evaluation. A pattern variable is initialized only when the match actually succeeds.

### 8.1. The RHS of OR can perform further checks with the just-matched variable

Valid example:

```java
static boolean invalid(Object value) {
    return !(value instanceof String text) || text.length() < 3;
}
```

On the RHS, `text` is valid because the first condition being false proves `value` is a `String`. The function result means:

- `true` if the input **is not a string**; or
- `true` if the input is a string **of length under 3**; otherwise `false`.

**Important:** The method can return `true` via the LHS when unmatched, so you cannot infer `text` matched just because `invalid(value)` returned `true`. Pattern variable state belongs to **the expression context where it is declared**, and is not transferred across method call boundaries as a caller's local variable.

## 9. Complete Java Program and Exact Stdout

Save as **`PatternOrDemo.java`**:

```java
public class PatternOrDemo {
    static String normalize(Object value) {
        if (!(value instanceof String text) || text.isBlank()) {
            return "INVALID";
        }
        return "VALID:" + text.strip();
    }

    static boolean notStringOrLong(Object value) {
        return !(value instanceof String text) || text.length() > 4;
    }

    static String positiveCheck(Object value) {
        if (value instanceof String text && !text.isBlank()) {
            return "TEXT:" + text.strip();
        }
        return "OTHER";
    }

    static String withFallback(Object value, boolean fallback) {
        if (value instanceof String text || fallback) {
            // Do not use text: fallback can also make the condition true.
            return "ACCEPT";
        }
        return "REJECT";
    }

    static String withElse(Object value) {
        if (!(value instanceof String text) || text.length() < 3) {
            return "SHORT_OR_NOT_STRING";
        } else {
            return "LONG:" + text;
        }
    }

    public static void main(String[] args) {
        System.out.println("normalize-1=" + normalize(" Java "));
        System.out.println("normalize-2=" + normalize("   "));
        System.out.println("normalize-3=" + normalize(42));
        System.out.println("normalize-4=" + normalize(null));

        System.out.println("or-long-1=" + notStringOrLong("hello"));
        System.out.println("or-long-2=" + notStringOrLong("hi"));
        System.out.println("or-long-3=" + notStringOrLong(99));

        System.out.println("and-1=" + positiveCheck(" Java "));
        System.out.println("and-2=" + positiveCheck("   "));

        System.out.println("fallback-1=" + withFallback(42, true));
        System.out.println("fallback-2=" + withFallback(42, false));

        System.out.println("else-1=" + withElse("abcd"));
        System.out.println("else-2=" + withElse("ab"));
        System.out.println("else-3=" + withElse(42));
    }
}
```

With JDK 17+ supporting `--release 17`, compile and run:

```bash
javac --release 17 PatternOrDemo.java
java PatternOrDemo
```

**Exact stdout:**

```text
normalize-1=VALID:Java
normalize-2=INVALID
normalize-3=INVALID
normalize-4=INVALID
or-long-1=true
or-long-2=false
or-long-3=true
and-1=TEXT:Java
and-2=OTHER
fallback-1=ACCEPT
fallback-2=REJECT
else-1=LONG:abcd
else-2=SHORT_OR_NOT_STRING
else-3=SHORT_OR_NOT_STRING
```

**Explanation of each result group:**

1. **`normalize`:** For `" Java "`, `instanceof` succeeds, so the RHS of OR can call `text.isBlank()`; since it is not blank, the error branch does not run, and `text.strip()` is valid after the guard clause. For `"   "`, the RHS returns `true`, giving `INVALID`. For an integer or `null`, the negated LHS is `true`, so the RHS is not called, avoiding access to an unmatched variable.
2. **`notStringOrLong`:** `"hello"` has length 5 so it returns true; `"hi"` has length 2 so false. `99` is not a string so it returns true via the LHS, with no operation on `text`.
3. **`positiveCheck`:** `&&` evaluates `text.isBlank()` only when `instanceof` is true. Whitespace strings do not enter the valid branch.
4. **`withFallback`:** OR can be triggered by boolean `fallback`, so the method avoids using `text` in the `if` body.
5. **`withElse`:** The `else` branch can run only if OR is false; that proves the object matched `String` and has length at least 3.

**Version check:** `instanceof String text` syntax is standard from Java 16; `String.isBlank()` and `String.strip()` are Java 11+ APIs. Java 17 can compile the program above without enabling preview. Do not use a Java 14 preview compiler as a current production baseline.

## 10. Placing Two Pattern Variables on Both Sides of OR: Why Can't They Act as One Shared Variable?

### 10.1. Both sides declare the **same** pattern variable name

```java
// INTENTIONALLY INVALID (illustrative snippet inside a method):
if ((first instanceof String text) ||
    (second instanceof String text)) {
    System.out.println("text");
}
```

Suppose `first` and `second` have type `Object`. JLS `6.3.1.2` has a rule against **two pattern variable declarations with the same name** introduced by OR operands in cases that would cause ambiguity. When the overall OR is true, either side could have matched the pattern; the compiler does not allow two declarations named `text` to create a variable with ambiguous identity.

**Do not try to fix by just adding parentheses:** Both declarations still belong to two OR branches. When selecting data from multiple sources, write separate branches, return early, or convert the result to a common data type.

### 10.2. Do two sides declaring different names allow using them in the `if` body?

```java
// Pattern declarations with different names; the condition itself may be valid.
if (value instanceof String s || value instanceof Integer n) {
    System.out.println("Supported type");
    // Cannot assume s or n is usable here:
    // the other branch could have made OR true.
}
```

Even when the condition is true, the compiler **does not guarantee both `s` and `n` matched**. If you need to use the value after checking, move to independent branches:

```java
static String format(Object value) {
    if (value instanceof String s) {
        return "text:" + s;
    }
    if (value instanceof Integer n) {
        return "number:" + n;
    }
    return "other";
}
```

This is a valid Java 17+ method snippet that can be placed inside a class. Each pattern variable has clear scope in its matched branch.

### 10.3. What about a name declared elsewhere?

A pattern variable cannot freely shadow a local variable that is already in its scope. For example:

```java
// INTENTIONALLY INVALID:
String text = "old";
if (value instanceof String text) {
    System.out.println(text);
}
```

Both `text` declarations conflict in scope. Rename the pattern variable or use the already-declared name differently, instead of relying on `||`/`&&` to "reuse" the name.

## 11. Related Limits Easily Confused with `||` Rules

### 11.1. Do not replace `||` with `|` to bypass the compiler

Java has both `||` and `|` for boolean operands:

- `||` **short-circuits**: the RHS runs only when the LHS is false.
- Boolean `|` **evaluates both sides**.

`|` does not provide conditional-OR flow scoping to guarantee a pattern variable matched on the RHS. Code like `!(value instanceof String s) | s.isBlank()` is neither safe nor valid under pattern variable scoping.

If the RHS can throw an exception or consume resources, short-circuiting also directly affects runtime behavior; it is not merely a style difference.

### 11.2. Parentheses change grouping only, not matching rules

The two forms:

```java
!(value instanceof String s) || s.isBlank()
(!(value instanceof String s)) || s.isBlank()
```

are illustrative expressions **in a valid Java context**. They have the same meaning. Wrapping an expression in extra parentheses does not change the **introduced when false** or **introduced when true** properties of a pattern variable per JLS `6.3.1.7`.

However, **regrouping different operators** can alter evaluation order and paths. Always prefer clear parentheses when combining `!` with `instanceof` and boolean operators, especially in validation conditions.

### 11.3. `null` does not match an `instanceof String s` type pattern

When `value == null`, `value instanceof String s` is false. Thus:

```java
if (!(value instanceof String s) || s.isBlank()) {
    return "invalid";
}
```

in a method returning `String`, enters the error branch **without evaluating `s.isBlank()`**. This case is safe for null input thanks to `instanceof` and short-circuiting; not because the pattern variable has a `null` value.

Once `instanceof String s` succeeds, `s` refers to a `String` object, not `null`. However, methods called on it afterward can still throw other exceptions, so the safety guarantee applies only within this check condition.

### 11.4. Assigning a boolean expression to a variable does not "leak" the pattern variable outside

```java
// INTENTIONALLY INVALID on the last line:
boolean invalid = !(value instanceof String s) || s.isBlank();
System.out.println(s.length());
```

The RHS of the OR on the first line can validly use `s`, yet storing the boolean result in `invalid` does not guarantee `s` matched at the next statement. To use the matched data, leverage flow scope directly in `if`, `else`, or guard clauses as shown earlier.

### 11.5. Distinguishing scope from runtime values

The statement "variable `s` is not in scope" is a **compile-time** conclusion. It differs from runtime situations such as:

- Whether a string is empty or blank (`isBlank()`).
- Whether a function throws an exception.
- Whether the right operand of OR actually executed on a specific run.

Do not try to fix scope errors with `try/catch` or extra null checks afterward; the compiler must prove the variable exists in proper scope **before** the program runs.

## 12. Step-by-Step Guide to Reading and Fixing Compiler Errors

When encountering an error on a pattern variable name inside a condition containing `||`, check in order:

1. **Locate the pattern variable declaration**, e.g., `obj instanceof String s`. Are the name and type right?
2. **Identify negation `!`** and parentheses: does the left expression introduce `s` **when true** or **when false**?
3. **Identify the short-circuit operator**: With `||`, the RHS runs when the LHS is **false**. With `&&`, the RHS runs when the LHS is **true**.
4. **Trace paths to the variable's point of use**: Is there any path reaching there where `instanceof` did not match? If so, the variable is invalid there.
5. **Check the result of the full expression**: After `a || b`, the true branch usually gives no pattern variable guarantee; the false branch may provide a guarantee per the JLS.
6. **Check `if` control flow**: Does the guard clause have `return`/`throw` so the error branch does not continue, or does it just log and fall through?
7. **Check for duplicate declaration names**: Two same-named patterns on OR branches do not create a shared variable.
8. **Compile with a current standard release**, such as `javac --release 17`, then test with valid String, blank String, other types, and `null`.

### 12.1. Error and Fix Table

| Code or intent | Problem | Fix |
| --- | --- | --- |
| `obj instanceof String s || s.isBlank()` | When LHS is false, `s` has not matched; RHS cannot use it. | `!(obj instanceof String s) || s.isBlank()` for reject flow, or use `&&` for accept flow. |
| `if (obj instanceof String s || allow) use(s);` | OR can be true via `allow` without matching. | Split `if (obj instanceof String s)` and the fallback branch. |
| `if (!(obj instanceof String s) || s.isBlank()) log(); use(s);` | Error branch still continues; `s` is not guaranteed after `if`. | Error branch must `return`/`throw`, or use `else` to access `s`. |
| `(x instanceof String s) || (y instanceof String s)` | Declaring the same name in two OR branches causes ambiguity. | Split branches, use distinct names, and handle each match. |
| `!(obj instanceof String s) | s.isBlank()` | `|` does not short-circuit and does not create proper RHS scope. | Use `||` when short-circuiting and flow typing are needed. |
| `boolean bad = !(obj instanceof String s) || s.isBlank(); use(s);` | Cannot infer match outcome after boolean assignment. | Use `s` where the compiler proves it matched. |
| Java 14 preview examples in new production code | Old preview mode is not a stable baseline. | Use standard Java 16+ syntax and supported compiler/runtime. |

## 13. Self-Check Exercises

### Exercise 1 — Which line does not compile?

```java
// Independent expressions inside a method with variable Object obj.
boolean a = obj instanceof String s && s.length() > 2;
boolean b = !(obj instanceof String t) || t.length() < 3;
boolean c = obj instanceof String u || u.length() > 2;
```

**Answer:** `a` and `b` are valid; `c` is invalid because `u` on the RHS of `||` is evaluated only if `instanceof` is false, meaning unmatched. In `a`, the RHS runs on match; in `b`, the RHS runs when the negation is false, meaning a match.

### Exercise 2 — What does negation change?

```java
if (!(obj instanceof String s) || s.isBlank()) {
    return;
}
System.out.println(s.strip());
```

This snippet is inside a method with `void` return type. **Answer:** Valid. By the time execution reaches `println`, the error branch has exited; the OR condition being false proves `obj` matched String and `s` is not blank. The compiler keeps `s` in scope after `if`.

### Exercise 3 — Tracing the `null` path

```java
boolean invalid = !(obj instanceof String s) || s.length() == 0;
```

**Answer:** If `obj` is `null`, `instanceof` is false, so the negated side is true; `||` does not run `s.length()` and `invalid == true`. There is no dereference error on that path.

### Exercise 4 — Can the pattern variable be used in the `then` branch?

```java
boolean override = true;
if (obj instanceof String s || override) {
    System.out.println(s);
}
```

**Answer:** No. The condition can be true because of `override` without `obj` matching String. The compiler does not consider `s` definitely matched in the `then` branch. Fix with two separate branches.

### Exercise 5 — Placing the pattern variable on the RHS of OR

```java
boolean forced = false;
if (forced || obj instanceof String s) {
    // Can s be used inside this branch?
}
```

**Answer:** `s` cannot be assumed usable in the `then` branch. If `forced` is true, the right operand is not evaluated and the pattern did not match. The OR condition itself is still valid if the `then` branch does not require `s`.

### Exercise 6 — Why shouldn't the same name be used in both branches?

```java
// INTENTIONALLY INVALID:
if (a instanceof String s || b instanceof String s) {
    System.out.println("match");
}
```

**Answer:** Two pattern declarations with the same name in OR branches create a case where it is indistinguishable which declaration produced `s` when the condition is true. JLS `6.3.1.2` forbids it; use two separate `if` branches if data processing is needed.

### Exercise 7 — Predict the stdout of a guard clause

```java
static String check(Object value) {
    if (!(value instanceof String s) || s.length() < 3) {
        return "NO";
    }
    return "YES:" + s.length();
}
```

**Answer:** `check("hi")` returns `NO`; `check("Java")` returns `YES:4`; `check(10)` returns `NO`. Execution after the guard clause can only be reached when the pattern matched.

## 14. Authoritative Official Sources

1. [JLS Java SE 25 — `6.3 Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3): defines flow scoping, introduced when true/false.
2. [JLS `6.3.1.2 Conditional-Or Operator `||`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3.1.2): pattern variable rules on the RHS of OR, when the whole expression is false, and duplicate-name declaration cases.
3. [JLS `6.3.1.1 Conditional-And Operator `&&`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3.1.1): comparing match flow on the RHS of AND.
4. [JLS `6.3.1.3 Logical Complement `!`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3.1.3): flips introduced when true/false.
5. [JLS `6.3.1.5 Pattern Match Operator `instanceof`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3.1.5): `instanceof` introduces a pattern variable when true.
6. [JLS `6.3.2.2 `if` Statements](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3.2.2): scope in then/else and after guard clauses.
7. [JLS `15.24 Conditional-Or Operator](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.24): short-circuit semantics of `||`.
8. [JEP 394 — Pattern Matching for `instanceof`](https://openjdk.org/jeps/394): milestone when the feature became standard in Java 16.
9. [Java SE 25 Javadoc — `String.isBlank`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#isBlank()): API used in examples and its stable status.

**Remember:** With `a || b`, **only when `a` is false does `b` run**. Therefore, a pattern variable used in `b` must be proven matched when `a` is false. `obj instanceof String s` introduces `s` **when true** so `|| s...` is invalid; `!(obj instanceof String s)` introduces `s` **when false** so `|| s...` is valid. When using a variable after the whole `if`, you must still check **control flow** to see whether all unmatched cases have been eliminated.
