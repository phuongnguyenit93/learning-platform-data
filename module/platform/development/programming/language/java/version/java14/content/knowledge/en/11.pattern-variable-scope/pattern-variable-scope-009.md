# Keeping Conditions Readable When Combining Multiple Checks with `instanceof` Pattern Variables

When handling data whose type is uncertain at compile time, Java lets you use **pattern matching for `instanceof`** to both check the type and bind a pattern variable: `if (value instanceof String text)`. When combining additional checks on length, content, state, or permissions, it is easy to write a long Boolean expression where it is hard to see **when `text` actually exists, which checks run, and which checks are skipped**.

The main learning point of this lesson belongs to **pattern variable scope (flow scoping)**: a *pattern variable*'s scope depends on whether the program has established that the pattern matched, not merely on curly braces. To keep conditions readable and safe, you need to understand the semantics of `&&`, `||`, `!`, left-to-right evaluation order, and how to split a complex condition into clearly named steps.

**Version:** Pattern matching for `instanceof` became an official feature in **Java 16** (JEP 394). Although placed in the Java 14 module, the examples use **stable Java 17+**, without relying on old preview syntax.

## 1. What Is a Pattern Variable and When Can It Be Used?

A classic example typically separates the check and the cast:

~~~java
if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length());
}
~~~

Modern Java style:

~~~java
if (value instanceof String text) {
    System.out.println(text.length());
}
~~~

Both snippets above are **illustrations inside a method with an `Object value` variable**. In the modern version:

- `value instanceof String text` is a **type pattern test**.
- If `value` is non-null and a `String`, the pattern **matches**, and `text` is initialized with that reference of type `String`.
- Inside the `if` branch where Java knows the pattern matched, `text.length()` is valid; no manual cast is needed.
- If it does not match, you cannot arbitrarily access `text` as if it were initialized.

A pattern variable can be used only at locations where the pattern match is guaranteed by **control flow**. Java analyzes this at compile time, helping prevent access to an uninitialized variable.

### Difference from a normally declared variable

A local variable such as `String text = "hi";` has scope from its declaration following block rules. The `instanceof` pattern variable `text`, by contrast, has scope depending on which condition is actually true or false. Thus, two lines with very similar braces can still differ in whether `text` is valid.

## 2. Combining Multiple Conditions with `&&`: Check Type First, Use Variable Second

The **conditional AND `&&`** operator evaluates the left-hand side first; it evaluates the right-hand side only if the left-hand side is `true`. This *short-circuit* mechanism is what makes the following expression valid:

~~~java
if (value instanceof String text
        && !text.isBlank()
        && text.length() >= 3) {
    System.out.println("Accepted: " + text);
}
~~~

This snippet sits inside a method with `Object value`.

The execution order is:

1. Check `value instanceof String text`.
2. If `false`, the entire `&&` chain returns `false`; `text.isBlank()` and `text.length()` are **not** evaluated.
3. If `true`, `text` is bound with type `String`, so `!text.isBlank()` is evaluated safely.
4. Only when the second condition is `true` does Java evaluate `text.length() >= 3`.
5. If all are true, execution enters the `if` branch and `text` remains available.

In Java, `value instanceof String text` also returns `false` for `value == null`; no `NullPointerException` occurs during this pattern test.

### Guidelines for readable writing

Order conditions in logical sequence:

- **Identify the type:** `value instanceof String text`.
- **Check preconditions for safe use:** e.g., `!text.isBlank()` before using string data.
- **Simple constraints:** `text.length() >= 3`.
- **Clearly named business rules:** `allowedPrefix(text)` or `isValidCode(text)`.

Example:

~~~java
if (value instanceof String text
        && !text.isBlank()
        && text.length() >= 3
        && allowedPrefix(text)) {
    use(text);
}
~~~

This is an illustrative snippet; `allowedPrefix(String)` and `use(String)` must be defined in the surrounding context. Extracting helpers lets readers understand the **intent** of the check rather than decoding a long Boolean expression.

**Important:** `&&` is not synonymous with `&`. With Boolean operands, `&` evaluates both sides without short-circuiting. Whenever the right-hand side is safe only after a type pattern test, use `&&`.

## 3. `||` and Variable Scope: Why Cannot an Unmatched Pattern Be Used?

The **conditional OR `||`** operator also evaluates left to right, yet **evaluates the right-hand side only when the left-hand side is `false`**. Therefore, the following **does not compile**:

~~~java
// INTENTIONALLY INVALID: text is not guaranteed to be bound.
if (value instanceof String text || text.isBlank()) {
    System.out.println("checked");
}
~~~

If the LHS is `false`, `value` did not match `String text`. Precisely then `||` evaluates `text.isBlank()`, yet `text` has not been bound. This is a **flow scoping** issue.

Nor can you use "either condition is accepted" logic and assume the pattern variable is always present in the body:

~~~java
// INTENTIONALLY INVALID: the if branch can be entered via allowFallback
// even when value is not a String, so text is not guaranteed bound.
if ((value instanceof String text && text.length() >= 3)
        || allowFallback) {
    System.out.println(text);
}
~~~

This snippet is an illustration with `Object value` and `boolean allowFallback`. Even though the `&&` portion is written properly, the body after `||` **is not guaranteed** `text` matched: `allowFallback` can make the entire condition `true` when the pattern did not match.

**Fix when both cases must be handled differently:** split the branches:

~~~java
if (value instanceof String text && text.length() >= 3) {
    System.out.println("text=" + text);
} else if (allowFallback) {
    System.out.println("fallback");
}
~~~

This way, `text` appears only in the branch where the pattern was successfully checked.

### `||` is still useful for checking data once the type is known

This example is **valid**:

~~~java
if (value instanceof String text
        && (text.startsWith("A") || text.startsWith("B"))) {
    System.out.println(text);
}
~~~

`text` is bound from the pattern on the left of `&&`, so it can be used on both sides inside the `(...)` group. Parentheses express intent: once the type is right, only **one** of the two prefixes needs to match.

Do not scatter unnecessary parentheses, yet **deliberately group `OR` logic** inside an `AND` condition so both readers and reviewers see the boundaries clearly.

## 4. Negation `!` and Guard Clauses Help Reduce Nesting

When validating input followed by several extra rules, a **guard clause** separates invalid cases early:

~~~java
static String describe(Object value) {
    if (!(value instanceof String text)) {
        return "not-text";
    }

    if (text.isBlank()) {
        return "blank";
    }

    return "length=" + text.length();
}
~~~

This is a standalone Java method that can be placed inside a class. The path after the first `if` executes only when `String text` **matched**, because the unmatched branch returned. Thus `text` has valid scope in the statements after the guard.

This pattern is especially clear when you have multiple steps:

1. **Reject wrong type.**
2. **Normalize data** if needed.
3. **Reject empty values.**
4. **Check other business constraints.**
5. **Perform main business logic.**

### An OR expression with a negated pattern can also be valid

~~~java
if (!(value instanceof String text) || text.isBlank()) {
    return "invalid";
}
return "valid:" + text;
~~~

This snippet illustrates code inside a method returning `String` with parameter `Object value`. Because the RHS of `||` **runs only when** `!(value instanceof String text)` is `false`, that case means `String text` matched. Thus `text.isBlank()` is valid. Past the guard, `text` is still known to be bound.

This combined style is handy for two simple checks. For more checks, splitting into separate guard clauses is usually easier to understand, especially for those learning how pattern variable scope works.

**Distinguishing the cases:**

| Expression | Valid? | Reason |
|---|---|---|
| `value instanceof String s && !s.isBlank()` | Yes | RHS runs when pattern matches |
| `value instanceof String s || s.isBlank()` | No | RHS runs when pattern does not match |
| `!(value instanceof String s) || s.isBlank()` | Yes | RHS runs when negation is false, i.e., pattern matched |
| `value instanceof String s && (s.startsWith("A") || s.startsWith("B"))` | Yes | `s` is already bound before evaluating the OR group |
| `(value instanceof String s && s.length() > 2) || fallback` with `s` used in body | No | Body can run solely due to `fallback` |

## 5. Avoiding Long Conditions by Naming Checks

Not all logic belongs inside a single `if` expression. Consider a hard-to-review style:

~~~java
if (value instanceof String s
        && !s.isBlank()
        && s.strip().length() >= 3
        && s.strip().length() <= 8
        && (s.strip().startsWith("A")
            || s.strip().startsWith("B"))) {
    // Handle valid string.
}
~~~

This is an illustrative snippet inside a method with `Object value`. Calls to `strip()` are repeated multiple times; even though `String.strip()` does not mutate the original object, the expression becomes long and obscures the check's purpose.

**Clearer approach:** use guard clauses and variable names expressing policy:

~~~java
static String classify(Object value) {
    if (!(value instanceof String text)) {
        return "not-text";
    }

    String code = text.strip();
    if (code.isEmpty()) {
        return "blank";
    }

    if (!hasAllowedLength(code)) {
        return "bad-length";
    }

    if (!hasAllowedPrefix(code)) {
        return "bad-prefix";
    }

    return "ok:" + code;
}

static boolean hasAllowedLength(String code) {
    return code.length() >= 3 && code.length() <= 8;
}

static boolean hasAllowedPrefix(String code) {
    return code.startsWith("A") || code.startsWith("B");
}
~~~

The methods above **can be placed in the same class** and compiled on Java 17. Benefits:

- `text` is used only after the `String` pattern definitely matched.
- `strip()` is called once and the result is named `code`.
- `hasAllowedLength` and `hasAllowedPrefix` state **the rules** more clearly than a chain of operators.
- Each rejection reason yields a distinct result, making testing convenient.
- Check order reads top to bottom like a decision chain, without deep reasoning about parentheses and pattern variable scope.

You do not have to extract every tiny comparison into a helper. Extract when the helper name helps express business intent, when a condition is reused, or when extraction reduces misinterpretation risk.

## 6. Combining Multiple Type Patterns and Safe Conditions

### 6.1. Checking a collection and its first element

An application may need to verify an input is a `List`, the list is non-empty, and the first element is a string with content. Concise condition form:

~~~java
static String firstText(Object value) {
    if (value instanceof java.util.List<?> items
            && !items.isEmpty()
            && items.get(0) instanceof String first
            && !first.isBlank()) {
        return "first:" + first.strip();
    }

    return "first:missing";
}
~~~

This is a **standalone method**, using the fully qualified class name `java.util.List<?>` so no import is needed.

The order of conditions **matters for safety**:

1. `value instanceof List<?> items` confirms the type while creating `items`.
2. `!items.isEmpty()` ensures indexing `0` is valid for a normal list.
3. `items.get(0) instanceof String first` checks the first element's type and binds `first`.
4. `!first.isBlank()` runs only if `String first` matched.

Putting `items.get(0)` before `!items.isEmpty()` can cause `IndexOutOfBoundsException` on an empty list. Using `||` instead of the `&&` chain can make the pattern variables unguaranteed. This is a good example of **safe ordering mattering more than brevity**.

With a list modified concurrently by another thread, checking `isEmpty()` before `get(0)` does not by itself guarantee data does not change between the two calls. Synchronization, snapshotting, or an appropriate concurrent collection mechanism is needed if that is a real requirement.

### 6.2. Branching by different types

If business logic handles String and Integer in two independent ways, **`if / else if`** is usually more readable than a long OR:

~~~java
static String describeType(Object value) {
    if (value instanceof String text) {
        return "text:" + text;
    } else if (value instanceof Integer number) {
        return "number:" + number;
    }

    return "unsupported";
}
~~~

Each pattern variable only needs to appear in its own branch. There is no reason to cram every type and check into one Boolean clause and try to use `text` or `number` in an unguaranteed region.

### 6.3. Same type with multiple alternative conditions

If a `String` is accepted when starting with `"A"` **or** ending with `"Z"`, group OR inside AND:

~~~java
if (value instanceof String text
        && !text.isBlank()
        && (text.startsWith("A") || text.endsWith("Z"))) {
    use(text);
}
~~~

This is an illustrative snippet with `Object value` and method `use(String)`. The structure reflects the exact semantics: **right type** AND **non-empty** AND (**case A** OR **case B**).

## 7. Complete Java 17+ Program: Readable, Proper Pattern Variable Scope

Create file **`ReadablePatternConditionsDemo.java`**:

~~~java
import java.util.List;

public class ReadablePatternConditionsDemo {

    private static boolean hasAllowedLength(String code) {
        return code.length() >= 3 && code.length() <= 8;
    }

    private static boolean hasAllowedPrefix(String code) {
        return code.startsWith("A") || code.startsWith("B");
    }

    private static String classify(Object value) {
        if (!(value instanceof String text)) {
            return "not-text";
        }

        String code = text.strip();
        if (code.isEmpty()) {
            return "blank";
        }
        if (!hasAllowedLength(code)) {
            return "bad-length:" + code;
        }
        if (!hasAllowedPrefix(code)) {
            return "bad-prefix:" + code;
        }
        return "ok:" + code;
    }

    private static String firstText(Object value) {
        if (value instanceof List<?> items
                && !items.isEmpty()
                && items.get(0) instanceof String first
                && !first.isBlank()) {
            return "first:" + first.strip();
        }
        return "first:missing";
    }

    private static String smallInteger(Object value) {
        if (value instanceof Integer number
                && number >= 1
                && number <= 3) {
            return "small-int:" + number;
        }
        return "other";
    }

    public static void main(String[] args) {
        Object[] samples = {
                " A12 ", "B2", "ZZZ", "  ", 42, "ALPHABET9"
        };

        for (Object value : samples) {
            System.out.println(classify(value));
        }

        System.out.println(firstText(List.of(" java ", 1)));
        System.out.println(firstText(List.of(1, "java")));
        System.out.println(firstText(List.of("   ", 1)));
        System.out.println(smallInteger(2));
        System.out.println(smallInteger(5));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 ReadablePatternConditionsDemo.java
java ReadablePatternConditionsDemo
~~~

**Exact standard output:**

~~~text
ok:A12
bad-length:B2
bad-prefix:ZZZ
blank
not-text
bad-length:ALPHABET9
first:java
first:missing
first:missing
small-int:2
other
~~~

### Output Explanation

- `" A12 "` is stripped to `"A12"`; length `3` is within `3..8` and prefix `A` is accepted.
- `"B2"` has length `2`, does not proceed to the prefix check, and is rejected with `bad-length`.
- `"ZZZ"` passes the length check but does not start with `A` or `B`.
- `"  "` becomes empty after `strip()`, rejected as `blank`.
- `42` is not a `String`, so the guard clause returns `not-text`; the `String` checks do not run.
- `"ALPHABET9"` has `9` characters, so it is rejected before checking prefix.
- The first list has `" java "` as its first element, matches `String first`, is non-blank, and is stripped to print `first:java`.
- The second list has an `Integer` as its first element, failing to match `String first`.
- The third list has a whitespace-only string first; the type pattern matches, yet `first.isBlank()` returns `true`, so it is rejected.
- `smallInteger(2)` matches `Integer number` and range `1..3`; `smallInteger(5)` matches the type but is out of range, returning `other`.

In this example, conditions are arranged in the proper **safe order** and each pattern variable appears only where the compiler knows it has matched.

## 8. Evaluation Order, Short-Circuiting, and Side Effects

**Do not look only at Boolean results.** With methods that have side effects, reordering conditions can change logs, call counts, or when errors occur.

The example below is an illustrative snippet in a class defining `audit(String)`:

~~~java
if (value instanceof String text
        && audit(text)
        && text.length() >= 3) {
    // ...
}
~~~

Here `audit(String)` is assumed to be a method returning `boolean`. It runs only when `value` matches `String`. If changed to calling `audit(String.valueOf(value))` before `instanceof`, the method could run even on wrong-type data; if moved after the length check, log ordering changes. For pure checks, reordering may not affect results; for I/O, state updates, or exceptions, never assume that.

**Principles:**

- Put precondition checks before operations that depend on them.
- Prefer **side-effect-free** predicates for pure checks.
- Do not compute an expensive call multiple times when the result can be stored in an appropriate variable.
- When refactoring `&&` or `||`, preserve short-circuit behavior if operands can throw exceptions or cause side effects.
- If a call both checks and mutates state, split the logic so names and execution order are transparent.

### Distinguishing `&&` and `&`, `||` and `|`

For `boolean` operands:

| Operator | Evaluates RHS | Use when |
|---|---|---|
| `&&` | Only when LHS is `true` | Chained checks where later ones depend on earlier ones |
| `||` | Only when LHS is `false` | Accepting any of multiple conditions, skipping later ones |
| `&` | Always evaluates both sides | Only when both truly must be evaluated; not default for pattern conditions |
| `\|` | Always evaluates both sides | Only when both truly must be evaluated; lacks short-circuiting like `||` |

Pattern variables in long conditions rely on **flow that has verified the match**; you cannot simply swap `&&` for `&` or `||` for `|` and expect scope and behavior to remain unchanged.

## 9. Operator Precedence and Parenthesizing

In Java Boolean expressions, `!` has higher precedence than `&&`, and `&&` has higher precedence than `||`. Instead of forcing readers to memorize precedence everywhere, highlight logical groupings explicitly.

Error-prone example:

~~~java
if (isAdmin || isOwner && isActive) {
    // ...
}
~~~

This is equivalent to `isAdmin || (isOwner && isActive)`, **not** `(isAdmin || isOwner) && isActive`. If policy requires everyone to be active, write it explicitly:

~~~java
if ((isAdmin || isOwner) && isActive) {
    // ...
}
~~~

These snippets illustrate code inside a method with three boolean variables `isAdmin`, `isOwner`, and `isActive`. Differences in parentheses can be **business bugs**, not just style issues.

With pattern variables, the sequence must always establish the variable before using it:

~~~java
if (value instanceof String text
        && (text.startsWith("A") || text.startsWith("B"))
        && text.length() >= 3) {
    System.out.println(text);
}
~~~

If the OR becomes too long, move that logic into a helper `hasAllowedPrefix(text)` and keep the `&&` chain easy to read.

## 10. Common Mistakes and Fixes

| Mistake | Impact | Fix |
|---|---|---|
| `value instanceof String s \|\| s.isBlank()` | RHS runs when pattern has not matched; fails to compile | Use `&&` if RHS depends on pattern, or `!(pattern) \|\| ...` for rejection condition |
| Using pattern variable after an OR with a fallback branch | Fallback branch can be true even if pattern did not match | Split `if/else if`, use pattern variable only in the confirmed branch |
| Checking `list.get(0)` before `!list.isEmpty()` | Risks `IndexOutOfBoundsException` | Check structure and size before accessing |
| Swapping `&&` to `&` to "write shorter code" | Loses short-circuiting; can alter errors/side effects | Keep `&&` when checks have precondition relationships |
| Omitting parentheses when mixing `&&` and `||` | Business condition is misinterpreted | Group OR clauses with `(...)` and state order clearly |
| Repeating `strip()`, `parse()`, or expensive calls | Hard to read, may compute multiple times or change side effects | Store intermediate results in a named variable |
| Using side-effecting helpers without making it clear | Refactoring conditions can change call order or count | Prefer pure helpers; preserve order for stateful operations |
| One long `if` with too many conditions | Hard to see failure reason, hard to test | Use guard clauses, name predicates after business rules |
| Using an uncheckable generic type pattern on `Object` | Cannot directly verify type argument at runtime | Use `List<?>` then inspect elements if needed |
| Using Java 14-era preview syntax | Version-dependent and unnecessary in Java 17+ | Use `instanceof` pattern matching finalized in Java 16 |

### Note on generics

When `value` has static type `Object` and you need to check whether it is a list, write:

~~~java
if (value instanceof java.util.List<?> items
        && !items.isEmpty()) {
    System.out.println(items.size());
}
~~~

Do not use `value instanceof List<String> items` on an `Object` as if the JVM could verify the `String` type argument. `List<?>` only checks that it is a list; to ensure each element is a `String`, inspect elements individually. This is a limitation of type erasure, not a parenthesizing issue.

## 11. Checklist for Writing and Reviewing Conditions

Before concluding a Boolean clause with pattern variables is readable and correct, check:

1. **Purpose:** Is this condition validating types, rejecting bad data, or making a business decision?
2. **Which pattern binds the variable?** Is the pattern variable used only on paths where the match is guaranteed?
3. **Type and null:** Is a null guard needed before method calls? `instanceof` on `null` already returns false.
4. **Short-circuiting:** When does the RHS of `&&` or `||` run? Does it depend on a pattern variable bound on the LHS?
5. **Condition order:** Do all element lookups, casts, or state accesses have safe preconditions first?
6. **Parentheses:** Are alternative condition groups clearly shown with `(...)`?
7. **Length:** Can a reader explain each check without rereading from the start multiple times?
8. **Helpers:** Are there business rules needing clear names, or repeated computations?
9. **Side effects:** Does splitting or combining conditions change calls, logs, exceptions, or execution counts?
10. **Testing:** Are there tests for wrong type, null, empty, boundaries, OR conditions, and rejection branches?

## 12. Self-Check

**Question 1.** With `Object value = "Java";`, is the following valid, and what does it print?

~~~java
if (value instanceof String text && text.length() > 3) {
    System.out.println(text.toUpperCase());
}
~~~

**Answer:** Valid; prints `JAVA`. Pattern `String text` matches, `text.length()` is `4`, so the RHS is also true.

**Question 2.** Why does `value instanceof String text || text.isEmpty()` fail to compile?

**Answer:** `||` evaluates the RHS only when `String text` did not match. At that point `text` is unbound, so `isEmpty()` cannot be called.

**Question 3.** Why does `if (!(value instanceof String text)) return;` allow using `text` after `if`?

**Answer:** The remaining path can be reached only when `value` matched `String`; the unmatched path terminated with `return`.

**Question 4.** In `value instanceof List<?> list && !list.isEmpty() && list.get(0) instanceof String first`, if the list is empty, is `get(0)` called?

**Answer:** No. `!list.isEmpty()` is `false`, so `&&` short-circuits, skipping the element lookup.

**Question 5.** Does `isAdmin || isOwner && isActive` require an admin to be active?

**Answer:** No. It parses as `isAdmin || (isOwner && isActive)`. To require all to be active, write `(isAdmin || isOwner) && isActive`.

**Question 6.** When refactoring `if (input instanceof String s && check(s) && save(s))` into multiple statements, can `save(s)` be moved to run before `check(s)`?

**Answer:** Not if behavior must be preserved. `save(s)` may have side effects and originally ran only after `check(s)` returned true. Refactoring must preserve condition semantics and execution order unless new business requirements dictate otherwise.

**Question 7.** When an `if` has eight checks and multiple OR groups, should you prioritize adding parentheses or splitting it up?

**Answer:** Parentheses can clarify syntax, yet if intent remains hard to follow, split into guard clauses or clearly named helpers reflecting business rules. Do not reorder checks with side effects or state dependencies without verifying equivalence.

## References

- [OpenJDK JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394): official feature in Java 16 and flow scoping rules.
- [Java Language Specification 17, `6.3 — Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.3): pattern variable scope and condition analysis.
- [Java Language Specification 17, `15.23 — Conditional-And Operator &&](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.23): short-circuiting and evaluation order.
- [Java Language Specification 17, `15.24 — Conditional-Or Operator ||](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.24): conditions for evaluating the RHS.
- [Oracle Java 17 — Pattern Matching for instanceof](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html): examples of pattern variables with `&&`, negation, and flow scoping.

**Remember:** **Check to bind the pattern variable first; use the variable only when control flow guarantees a match.** `&&` chains dependent checks, `||` handles alternatives, `!` helps write guard clauses, and well-named helpers make a long chain of checks meaningful and maintainable.
