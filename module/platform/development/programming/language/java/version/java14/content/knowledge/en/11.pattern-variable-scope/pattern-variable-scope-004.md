# Combining with `&&` via Short-Circuit Evaluation — Pattern Variable Scope in Java

> **Context:** Java 14 → *Pattern Variable Scope* → **Combining with && via Short-Circuit Evaluation**. Pattern matching for `instanceof` was introduced as a preview in Java 14, but **became an official feature in Java 16 (JEP 394)**. The content and examples below use rules **still applicable in modern Java**, compiling on Java 17+ without `--enable-preview`.

## 1. Objectives

After this lesson, you can:

1. Explain why `obj instanceof String text && text.length() > 3` is valid even though `text` is only declared inside the `instanceof` check.
2. Accurately describe evaluation order and **short-circuit evaluation** of `&&`.
3. Distinguish **pattern variable scope** from regular local variable scope.
4. Order conditions to avoid repeated type checks, manual casts, and accessing an object before its type is guaranteed.
5. Recognize errors from using `||`, `&`, reversing condition order, or using a pattern variable after a branch not guaranteed to have matched.
6. Write Java 17+ programs using pattern matching with predictable behavior, without relying on Java 14 preview syntax.

The core is **a relationship between two language rules**: `instanceof T t` binds `t` only when the pattern match succeeds, and the `&&` operator evaluates the right-hand side only when the left-hand side is true. Because of this, the compiler is certain `t` has the appropriate type and value when used on the right.

## 2. Reviewing the Two Parts of the Expression

### 2.1. `instanceof` with a pattern variable

The expression:

~~~java
value instanceof String text
~~~

is a **Java expression** inside a method, where `value` is a variable of a compatible reference type, such as `Object value`.

- It returns `true` when the runtime value is a `String` that matches the pattern.
- Simultaneously, the pattern variable `text` is bound to the tested reference, with static type `String`.
- It returns `false` if `value == null` or the object does not match `String`; it is **not** a cast operation that throws `ClassCastException`.
- When returning `false`, `text` cannot be treated as bound. Java applies *flow scoping* rules to prevent reading a pattern variable where a match is not guaranteed.

Compare the older separated style (still valid Java syntax, just verbose):

~~~java
if (value instanceof String) {
    String text = (String) value;
    if (text.length() > 3) {
        System.out.println(text);
    }
}
~~~

with the concise modern style:

~~~java
if (value instanceof String text && text.length() > 3) {
    System.out.println(text);
}
~~~

Both snippets are **illustrations placed inside a method**, not standalone Java files. In the second version, the compiler knows `text` is a `String` on the right-hand side of `&&` and inside the `if` body when the entire condition is true. No second cast is needed.

### 2.2. `&&` is conditional AND with short-circuit evaluation

Consider `A && B`:

1. Java **evaluates `A` first**.
2. If `A` returns `false`, **`B` is not evaluated**, and the overall result is `false`.
3. Only when `A` is `true` does Java evaluate `B`; then the overall result equals `B`'s result.

| `A` | Does `B` run? | Result of `A && B` |
| --- | --- | --- |
| `false` | No | `false` |
| `true` | Yes, returns `false` | `false` |
| `true` | Yes, returns `true` | `true` |

The `&&` operator associates left-to-right, and operands are evaluated **in left-to-right order**. For `A && B && C`, if `A` is false, both `B` and `C` are skipped; if `A` is true but `B` is false, `C` is skipped.

**Short-circuit evaluation is a runtime mechanism.** Meanwhile, where `text` is allowed to be used is a **compile-time** rule. The two rules work together, though they are not the same concept.

## 3. Why Is the Pattern Variable Valid on the Right-Hand Side of `&&`?

Consider:

~~~java
Object value = "Java";

if (value instanceof String text && text.length() > 3) {
    System.out.println(text.toUpperCase());
}
~~~

This snippet is inside a method. The compiler reasons as follows:

1. Check `value instanceof String text`. When this check is **true**, `text` is definitely assigned a `String`, not `null`.
2. By `&&`, the RHS `text.length() > 3` **executes only when the preceding check is true**. Thus using `text.length()` here is valid.
3. When the entire `if` condition returns `true`, both the match and the length check succeeded, so `text` is also usable in the **`if` body**.
4. If the pattern match fails, neither the RHS nor the `if` body runs, so there is no wrong-type or null access.

The formal concept in the Java Language Specification (JLS) is: **a pattern variable introduced when the left-hand operand of `&&` is true is definitely matched at the right-hand operand** (`definitely matched at the right-hand operand`). This is *flow scoping*, not a rule saying "a variable declared inside parentheses is always in scope across the entire parentheses."

### 3.1. Reading the condition by flow

~~~text
value instanceof String text
            |
          true  ───────────────► text.length() > 3
            |                            |
          false                         true
            |                            |
        skip RHS                    run if body
            |                            |
        skip if body           text is a valid String
~~~

If a short `String` such as `"Hi"` is tested, the type check succeeded so `text.length() > 3` **does run**, returning `false`; the `if` body does not run. If `value` is the number `42` or `null`, the type check fails so `length()` **is not called**.

### 3.2. Chaining multiple consecutive conditions

~~~java
if (value instanceof String text
        && !text.isBlank()
        && text.length() >= 4
        && text.startsWith("J")) {
    System.out.println("Accepted: " + text);
}
~~~

This snippet is also inside a method. Once `instanceof` succeeds, `text` is properly in scope for **all** subsequent conditions in the `&&` chain. If `isBlank()` is true, `!text.isBlank()` is false and the remaining two checks are skipped.

There is no need to write `value != null` before `value instanceof String text` solely to guard against null: `instanceof` already returns `false` for null. If there is a **separate** requirement for null (such as reporting a specific error), handle it explicitly per the API contract.

## 4. Runnable Example: Observing Short-Circuit Evaluation

Save all the following code in **`PatternAndDemo.java`**:

~~~java
public class PatternAndDemo {
    private static int checks = 0;

    private static boolean longEnough(String text) {
        checks++;
        return text.length() > 3;
    }

    private static String inspect(Object value) {
        if (value instanceof String text
                && longEnough(text)
                && text.startsWith("J")) {
            return "MATCH:" + text;
        }
        return "NO_MATCH";
    }

    public static void main(String[] args) {
        Object[] samples = {null, 42, "Hi", "Java", "Kotlin"};

        for (Object sample : samples) {
            int before = checks;
            System.out.println(
                    inspect(sample)
                    + "|checked=" + (checks - before));
        }
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 PatternAndDemo.java
java PatternAndDemo
~~~

**Exact stdout:**

~~~text
NO_MATCH|checked=0
NO_MATCH|checked=0
NO_MATCH|checked=1
MATCH:Java|checked=1
NO_MATCH|checked=1
~~~

Item-by-item explanation:

| Input value | `instanceof String text` | Is `longEnough(text)` called? | Output |
| --- | --- | --- | --- |
| `null` | `false` | No, counter increases by 0 | `NO_MATCH|checked=0` |
| `42` (`Integer`) | `false` | No, counter increases by 0 | `NO_MATCH|checked=0` |
| `"Hi"` | `true` | Yes, returns `false` | `NO_MATCH|checked=1` |
| `"Java"` | `true` | Yes, returns `true`; `startsWith` is true | `MATCH:Java|checked=1` |
| `"Kotlin"` | `true` | Yes, returns `true`; `startsWith` is false | `NO_MATCH|checked=1` |

The static variable `checks` is used **only to observe** whether the right-hand side runs. In application code, prefer **side-effect-free** checks so conditional flows remain easy to read and test; do not rely on a side-effecting function being "guaranteed to be called" inside an `&&` chain.

### A note on errors from the right-hand expression

`&&` **does not swallow exceptions**. If the left-hand side is true and the right-hand side throws an exception, the exception propagates as normal. For example:

~~~java
if (value instanceof String text && text.charAt(5) == 'a') {
    // May throw StringIndexOutOfBoundsException
}
~~~

This illustrative snippet can throw `StringIndexOutOfBoundsException` if `text` is too short. Place index bounds checks first:

~~~java
if (value instanceof String text
        && text.length() > 5
        && text.charAt(5) == 'a') {
    // Only access charAt(5) when index 5 is valid.
}
~~~

Pattern matching guarantees only **the type and pattern match**, not other invariants such as string length, numeric ranges, data permissions, or I/O outcomes.

## 5. Where Is the Pattern Variable in Scope After Using `&&`?

### 5.1. Inside the `if` body when the condition is true

~~~java
Object input = "Java";

if (input instanceof String text && text.length() > 3) {
    System.out.println(text); // Valid
}
~~~

In the `then` branch, the entire condition is true ⇒ the pattern match definitely succeeded ⇒ `text` is validly usable. This variable is a **flow-scoped pattern variable**, not a field or global variable.

### 5.2. Do not assume the variable is usable when the condition is false

~~~java
Object input = "Hi";

if (input instanceof String text && text.length() > 3) {
    System.out.println(text);
} else {
    // System.out.println(text); // COMPILE ERROR
}
~~~

The `else` branch runs when **at least one** condition is false: either input is not a `String`, or input is a `String` of length ≤ 3. The compiler cannot assume `text` was assigned upon entering `else`.

Nor can you freely use the variable name after the `if` block:

~~~java
Object input = "Java";
boolean accepted =
        input instanceof String text && text.length() > 3;

// System.out.println(text); // COMPILE ERROR
~~~

The boolean expression was evaluated, yet at the next statement there is no guarantee that `accepted` is true. If you want to use the tested value, use it inside a branch guaranteed to match or **extract a guard clause**.

### 5.3. Guard clause and scope after an early-exit branch

You can invert the check to exit the method when unmatched:

~~~java
static String describe(Object value) {
    if (!(value instanceof String text)) {
        return "NOT_STRING";
    }

    // Reaching here means instanceof was definitely true.
    if (text.isBlank()) {
        return "BLANK";
    }
    return "TEXT:" + text.strip();
}
~~~

This is **a method inside a class**. Because the failure branch executed `return`, the compiler knows every path reaching subsequent lines had `value instanceof String text` succeed. Thus `text` is valid **after** the guard. This clearly shows why Java uses flow analysis rather than mechanically boxing scope to curly braces.

## 6. Distinguishing `&&` from `||` and `&`

### 6.1. `||` does not guarantee the pattern match on the right-hand side

The following snippet **intentionally does not compile**:

~~~java
Object value = "Java";

boolean accepted =
        value instanceof String text || text.length() > 3;
~~~

For `A || B`, the right-hand side `B` runs only when `A` is **false**. If `A` is `value instanceof String text`, then at the moment `B` runs, the pattern match **has not succeeded**; `text` cannot be used there. The compiler reports that the variable cannot be found / is not in scope. Do not use `||` merely wanting to "attach another condition for the string" when the later condition depends on the pattern variable bound on a match.

However, the following **negated** case is valid:

~~~java
static boolean absentOrBlank(Object value) {
    return !(value instanceof String text) || text.isBlank();
}
~~~

This is an illustrative method. If the left-hand side `!(value instanceof String text)` is `false`, that means the match **succeeded**, so the right-hand side `text.isBlank()` can use `text`. If `value` is null or not a `String`, the left-hand side is true and the right-hand side is skipped. This is also explained by flow scoping and short-circuiting, applied to a **negated** condition.

### 6.2. `&` on booleans does not short-circuit

The following snippet **intentionally does not compile**:

~~~java
Object value = "Java";

boolean accepted =
        value instanceof String text & text.length() > 3;
~~~

The `&` operator applied to booleans **evaluates both sides**, even when the left-hand side is false. Because there is no guarantee the left-hand side matched before executing the right-hand side, `text` is **not in valid scope** on the right-hand side as it is with `&&`. For this example, the right approach is `&&`.

Comparison table:

| Operator | When LHS is false | When LHS is true | Can use pattern variable from `instanceof T t` on RHS? |
| --- | --- | --- | --- |
| `&&` | Skips RHS | Evaluates RHS | **Yes**, because RHS runs only when the pattern matches |
| `||` | Evaluates RHS | Skips RHS | **No** for a **positive** pattern match on the LHS |
| `&` (boolean) | Still evaluates RHS | Still evaluates RHS | **No** under this definitely-matched rule |
| `|` (boolean) | Still evaluates RHS | Still evaluates RHS | **No** under this definitely-matched rule |

`&` and `|` still have valid roles in bitwise operations or cases requiring both boolean operands to be evaluated. They simply **do not replace `&&`/`||`** when the intent is to skip subsequent conditions and safely use a pattern variable.

### 6.3. Condition order cannot be arbitrarily reversed

~~~java
// ERROR: text is not in scope on the left-hand side.
if (text.length() > 3 && value instanceof String text) {
    // ...
}
~~~

`&&` syntax reads left to right: you must **check the pattern first**, then use the matched variable.

~~~java
// CORRECT:
if (value instanceof String text && text.length() > 3) {
    System.out.println(text);
}
~~~

This is a **data-flow requirement**, not an optional style convention. Independent operands can sometimes be reordered, whereas operands depending on a pattern variable require an order satisfying definite matching.

### 6.4. Parentheses and operator precedence

`&&` has **higher precedence** than `||`. If you want to use `text` across alternative checks, place those checks **inside the right-hand side of `&&`**:

~~~java
if (value instanceof String text
        && (text.startsWith("J") || text.startsWith("K"))) {
    System.out.println(text);
}
~~~

Both `startsWith` calls reside inside the portion that runs only when the pattern match is true, so the scope is valid. Do not omit parentheses and assume an arbitrary `||` branch is also protected by `instanceof`.

## 7. Second Complete Program: Guard Clause and Logic Variants

Save code in **`PatternScopeDemo.java`**:

~~~java
public class PatternScopeDemo {
    static String decide(Object value) {
        if (!(value instanceof String text)) {
            return "NOT_STRING";
        }

        if (text.isBlank()) {
            return "BLANK";
        }
        return "TEXT:" + text.strip();
    }

    static boolean nonBlank(Object value) {
        return value instanceof String text && !text.isBlank();
    }

    static boolean negativeForm(Object value) {
        return !(value instanceof String text) || text.isBlank();
    }

    public static void main(String[] args) {
        System.out.println(decide(42));
        System.out.println(decide("   "));
        System.out.println(decide(" Java "));
        System.out.println(nonBlank("Java"));
        System.out.println(nonBlank(null));
        System.out.println(negativeForm(null));
        System.out.println(negativeForm("ok"));
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 PatternScopeDemo.java
java PatternScopeDemo
~~~

**Exact stdout:**

~~~text
NOT_STRING
BLANK
TEXT:Java
true
false
true
false
~~~

Explanation:

- `decide(42)` immediately returns `NOT_STRING`, without touching `text`.
- `decide("   ")` matched `String`; `text.isBlank()` is true so it returns `BLANK`.
- `decide(" Java ")` uses `text.strip()` after the guard; returns `TEXT:Java`.
- `nonBlank("Java")` is true; `nonBlank(null)` is false and **does not call `isBlank()`**.
- `negativeForm(null)` is true because the match failed and negation turns true; `negativeForm("ok")` is false because the match succeeded and `isBlank()` is false.

Here, `nonBlank` and `negativeForm` do not carry the same meaning when the input is not a String: the first requires a String that is non-blank, while the second asks "not a String **or** a blank String". Choose the expression matching **business intent**, not merely any expression that compiles.

## 8. Using `&&` with Other Type Patterns

Pattern matching for `instanceof` is not only for `String`. You can check interfaces, classes, or other suitable reference types. Example **snippet inside a method**:

~~~java
if (value instanceof java.util.List<?> items
        && !items.isEmpty()) {
    System.out.println(items.size());
}
~~~

`items` has type `List<?>`, and `items.isEmpty()` runs only when `value` is a List. Use `List<?>` in `instanceof` because a parameterized generic type such as `List<String>` **is not a reifiable type usable directly for this check** in the general case. A non-empty List **does not prove** what types or contents its elements have; validate further if required by business logic.

An interface example:

~~~java
if (value instanceof CharSequence sequence
        && sequence.length() > 0) {
    System.out.println(sequence.charAt(0));
}
~~~

Here `sequence` has the `CharSequence` API (it does not implicitly have every `String`-specific method). If you need `strip()`, match `String`, convert the data, or use an approach suited to the interface. Always call methods belonging to the **pattern variable's static type**.

## 9. Common Mistakes

| Mistake | What happens | Correct approach |
| --- | --- | --- |
| Using `text.length()` before `value instanceof String text` | Not in scope / not guaranteed bound | Check `instanceof` first in `&&` |
| Using `value instanceof String text || text.isBlank()` | RHS runs only when pattern did **not** match | Use `&&` to add checks after matching |
| Replacing `&&` with `&` | RHS is no longer skipped when LHS is false; pattern variable lacks scope | Use `&&` |
| Accessing `text` in `else` of `instanceof && extra_guard` | False branch can come from mismatch or false guard | Restructure branches or use a guard clause |
| Using `text` after a boolean assignment `ok = instanceof && ...` | Scope after the statement does not prove the pattern matched | Place operations inside the `if` body or a guard clause |
| Checking `charAt(5)` right after `instanceof` | String has the right type but might be short | Put `length() > 5` before `charAt(5)` |
| Assuming `&&` catches/swallows exceptions | RHS can still throw if LHS is true | Handle errors per API, tighten guard checks |
| Assuming `instanceof` throws NPE on null | `instanceof` on null returns `false` | No separate null check needed to protect `instanceof` |
| Using pattern `List<String>` on an arbitrary `Object` | Generic type argument cannot be checked with `instanceof` that way | Use `List<?>` and validate elements separately |
| Confusing Java 14 preview with modern Java requirements | Leads to outdated preview compiler flags | Use JDK 17+, `--release 17`, no `--enable-preview` |

### Reading compiler errors

When compiling invalid code such as:

~~~java
Object value = 42;
boolean result = value instanceof String text || text.length() > 3;
~~~

the compiler complains that the name `text` cannot be resolved on the right-hand side because there is no valid scope there. Fix the **logical condition and match-guaranteeing path**, rather than trying to assign null or cast to hide compiler errors. Letting the compiler verify flow scoping is a strength of modern Java.

## 10. Checklist for Writing Clear, Safe Conditions

- [ ] The pattern is checked **before the first use** of the pattern variable in an `&&` chain.
- [ ] Do subsequent conditions genuinely **depend** on the earlier match result?
- [ ] If input is `null` or another type, is the right-hand side skipped as intended?
- [ ] Every operation on the pattern variable uses an API matching its static type (`String`, `List<?>`, `CharSequence`...).
- [ ] Necessary bounds, index, or invariant checks are placed before potentially failing accesses.
- [ ] The `if` body and code after guard clauses use the variable only where **definitely matched**.
- [ ] No accidental use of `||`, `&`, `|`, or reversed order breaking short-circuiting.
- [ ] Avoid overusing side effects in conditions; prefer concise, readable, clearly named tests.
- [ ] The logic can still be reasoned about even when branches are skipped and some functions are not called.
- [ ] Code compiles on stable Java 17+, without relying on Java 14 preview.

## 11. Practice Exercises

1. For the three values `null`, `"A"`, and `"Java"`, state when `text.length() > 3` executes in `value instanceof String text && text.length() > 3`; explain each path.
2. Write `isNonEmptyString(Object)` returning true only for a non-blank `String`, using one line `instanceof ... && ...`. Test empty `String`, whitespace, `Integer`, and `null`.
3. Write an `&&` chain checking that a `String` is at least 6 characters long before calling `charAt(5)`. Test short inputs to see the program does not throw `StringIndexOutOfBoundsException`.
4. Try replacing `&&` with `&` and observe the compile error when using the pattern variable on the RHS. Then write two independent boolean methods to observe `&` calling the RHS even when the LHS is false.
5. Write an **intentionally invalid** condition using `instanceof String text || text.isBlank()`. Explain why the compiler rejects it; fix it with `&&` if the goal is a non-blank String.
6. Put `if (!(input instanceof String text)) return;` in a method, then use `text.strip()`. State why `text` is allowed after the guard, whereas the `else` of `instanceof && guard` is insufficient.
7. Write an expression combining two prefixes `"J"` and `"K"`: `value instanceof String text && (text.startsWith("J") || text.startsWith("K"))`. Try removing the parentheses and explain the precedence/logic risk.
8. Write a function taking `Object`, checking `List<?> items && !items.isEmpty()`, and returning its size. Explain why you cannot conclude all elements have type `String`.
9. Predict the stdout of `PatternAndDemo` without running it. Compare the number of `longEnough` calls; add another condition at the end of the `&&` chain and see when it is skipped.

## 12. Standard References

- [JLS `6.3.1.1 — Conditional-And Operator && (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3.1.1): when the left operand introduces a pattern variable **when true**, the variable is definitely matched at the right operand.
- [JLS `15.23 — Conditional-And Operator && (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.23): ordered operand evaluation and short-circuiting.
- [JLS `6.3.2.2 — if Statements (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3.2.2): pattern variable scope across statement branches.
- [Oracle: Java Language Changes, Java SE 16](https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html): pattern matching for `instanceof` became an official feature in Java 16 (JEP 394).
- [OpenJDK JEP 394](https://openjdk.org/jeps/394): design background of `instanceof` pattern matching and flow scoping.

**Takeaway:** `value instanceof String text && text.length() > 3` works because Java ensures **type match first, variable use second**. When the match is false, `&&` skips the RHS; when the whole condition is true, `text` is in scope in the `if` body. That is why this syntax is concise, eliminates repetitive casts, and is safety-checked by the compiler in modern Java.
