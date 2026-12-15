# Refactoring Repetitive Type Checks with Pattern Matching for `instanceof` (Java 16+)

## 1. The problem: checking a type and then casting

When a variable has a general type such as `Object`, an interface, or a superclass, Java code often needs to verify the object's actual type before calling subclass-specific methods. The traditional way:

```java
// Illustrative snippet placed in a method with parameter Object input.
if (input instanceof String) {
    String text = (String) input;
    System.out.println(text.strip());
}
```

The code above is **still valid in modern Java**, yet the type name `String` appears twice and the author has to write the `(String)` cast manually. Repeated across many cases (`String`, `List`, `Number`, domain classes), the code grows verbose, becomes prone to copy-pasting the wrong type name or variable, and obscures each branch's control flow.

**Pattern matching for `instanceof`** combines **type checking + typed variable declaration** into one expression:

```java
// Illustrative snippet placed in a method with parameter Object input.
if (input instanceof String text) {
    System.out.println(text.strip());
}
```

Here `String text` is a **type pattern**, and `text` is a **pattern variable**. When `input` is indeed a `String`, the condition is true and `text` can be used with type `String` wherever the compiler knows for sure the match succeeded. No separate cast is required.

**Version milestone to remember:** This feature appeared in preview in **Java 14** (JEP 305), had a second preview in **Java 15** (JEP 375), and became a **standard feature in Java 16** (JEP 394). From Java 16 onward, `instanceof String text` is supported **without `--enable-preview`**. This lesson follows current Java rules with examples compiled on Java 17, without teaching legacy preview flags.

## 2. Refactoring recipe for a single type check

Basic rule:

| Before refactor: check then cast | After refactor: type pattern |
| --- | --- |
| `if (obj instanceof T) { T value = (T) obj; ... }` | `if (obj instanceof T value) { ... }` |
| `if (!(obj instanceof T)) return; T value = (T) obj; ...` | `if (!(obj instanceof T value)) return; ...` |
| `obj instanceof T && ((T) obj).check()` | `obj instanceof T value && value.check()` |

`T` in the table stands for **any valid reference type** such as `String` or `SomeInterface`; `value` is a new variable name. During real refactoring, preserve **condition order, expression evaluation count, return values, side effects, and `null` handling**.

### Before and after: one data type

**Before:**

```java
static int trimmedLength(Object candidate) {
    if (candidate instanceof String) {
        String text = (String) candidate;
        return text.strip().length();
    }
    return 0;
}
```

**After:**

```java
static int trimmedLength(Object candidate) {
    if (candidate instanceof String text) {
        return text.strip().length();
    }
    return 0;
}
```

The two methods above are **two alternative versions** with the same name, not placed simultaneously in the same class. Both check `candidate` before calling `String` APIs. The latter removes the declaration and cast lines without altering behavior for valid strings, other object types, or `null`.

### When a value is used multiple times in the same branch

```java
if (input instanceof String text) {
    String normalized = text.strip();
    if (!normalized.isEmpty()) {
        System.out.println(normalized.toUpperCase(java.util.Locale.ROOT));
    }
}
```

This is an **illustrative snippet**, not a standalone program. Using `text` multiple times in the branch is valid because the branch executes when the pattern matches. If you want to factor out `strip()` once to avoid recomputation, you can still do so via a local variable `normalized`.

## 3. Complete Java 17 example: verifying before/after equivalence

The file **`InstanceofRefactorDemo.java`** below contains two methods `before` and `after` with the same purpose. Both handle inputs of `String`, `List<?>`, `Number`, and fallback cases. `main` compares their outputs across multiple inputs to catch any behavior change introduced by refactoring.

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class InstanceofRefactorDemo {
    static String before(Object input) {
        if (input instanceof String) {
            String text = (String) input;
            if (text.isBlank()) {
                return "EMPTY_STRING";
            }
            return "TEXT:" + text.strip();
        }
        if (input instanceof List<?>) {
            List<?> entries = (List<?>) input;
            return "LIST:" + entries.size();
        }
        if (input instanceof Number) {
            Number number = (Number) input;
            return "NUMBER:" + number.intValue();
        }
        return "OTHER";
    }

    static String after(Object input) {
        if (input instanceof String text) {
            if (text.isBlank()) {
                return "EMPTY_STRING";
            }
            return "TEXT:" + text.strip();
        }
        if (input instanceof List<?> entries) {
            return "LIST:" + entries.size();
        }
        if (input instanceof Number number) {
            return "NUMBER:" + number.intValue();
        }
        return "OTHER";
    }

    static String normalize(Object input) {
        if (!(input instanceof String text)) {
            return "INVALID_TYPE";
        }
        if (text.isBlank()) {
            return "EMPTY";
        }
        return "OK:" + text.strip().toUpperCase(Locale.ROOT);
    }

    static boolean containsJava(Object input) {
        return input instanceof String text
                && text.toLowerCase(Locale.ROOT).contains("java");
    }

    public static void main(String[] args) {
        Object[] inputs = {
            " Java 17 ", List.of("A", "B"), Integer.valueOf(8), null, "   "
        };
        for (Object input : inputs) {
            String oldOutput = before(input);
            String newOutput = after(input);
            if (!Objects.equals(oldOutput, newOutput)) {
                throw new AssertionError(
                    "Refactor changed behavior for " + input);
            }
            System.out.println(newOutput);
        }
        System.out.println(normalize("  ready  "));
        System.out.println(normalize(42));
        System.out.println(containsJava("Pattern in JAVA"));
        Object missing = null;
        System.out.println(missing instanceof String);
    }
}
```

**Compile and run commands** on JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 InstanceofRefactorDemo.java
java InstanceofRefactorDemo
```

The code uses only **standard features of Java 17 or earlier**. No preview flag is required.

**Exact output:**

```text
TEXT:Java 17
LIST:2
NUMBER:8
OTHER
EMPTY_STRING
OK:READY
INVALID_TYPE
true
false
```

### Why is this test valuable?

1. The loop runs both `before(input)` and `after(input)` on **the same data**, comparing output strings with `Objects.equals`; if any discrepancy occurs, it throws `AssertionError` instead of silently printing results.
2. `" Java 17 "` matches `String text`, is non-blank, and becomes `Java 17` after `strip()`.
3. `List.of("A", "B")` matches `List<?> entries`, returning `LIST:2`. This is a runtime collection type check that **makes no assumption about element types**.
4. `Integer.valueOf(8)` is also a `Number`, so the `Number number` branch returns `NUMBER:8`.
5. `null` does not match an `instanceof` type pattern, so it returns `OTHER`; the last line `missing instanceof String` yields `false`.
6. A whitespace-only string is still a `String`, yet `text.isBlank()` is true, so it returns `EMPTY_STRING`.
7. `normalize` uses a **guard clause**: if not a `String`, it returns immediately; from the next line on, `text` has type `String` and can be used without casting.
8. `containsJava` demonstrates **`&&` short-circuiting**: `text.toLowerCase(...)` executes only when `instanceof String text` succeeds. The string containing `JAVA` is lowercased, so the method returns `true`.

**Testing limitations:** For an example consisting solely of side-effect-free checks, comparing outputs is a direct regression test. In production code, you must also check exceptions, logging calls, state mutations, network/database calls, and before/after evaluation order. Do not conclude every refactor is safe just because a handful of sample tests pass.

## 4. Scope (*flow scoping*) of a pattern variable

A pattern variable does **not** behave like a variable declared at the top of a method. The compiler allows using the name only where the control flow reaching that point proves the pattern has matched (*definitely matched*).

### 4.1. Inside the type-matching branch

```java
// Illustrative, in a method with Object input.
if (input instanceof String text) {
    System.out.println(text.length()); // Valid.
} else {
    // text is not in scope here.
}
// text is not automatically in scope here either.
```

In the `else` branch, the `instanceof` condition is false, so there is no basis to use `text`. Introducing a pattern variable in one branch does not mean that name exists in all other branches.

### 4.2. Combining with `&&` is safe when preserving order

```java
static boolean hasEnoughChars(Object value) {
    return value instanceof String text && text.strip().length() >= 5;
}
```

This is a syntactically standalone method to place inside a class. `&&` evaluates the right-hand side **only when** the left-hand side is `true`. Thus, on the right-hand side `text` has matched `String` and can be accessed.

Compare:

```java
// DOES NOT COMPILE: text is not guaranteed initialized on the right-hand side.
// if (value instanceof String text || text.isBlank()) { ... }
```

With `||`, the right-hand side can run **when the left-hand side is false**: at that point `value` may not be a `String`, so `text` is out of scope. Do not mechanically swap `&&` to `||` when the pattern variable appears on the right-hand side.

**Negation case to distinguish:** the expression `!(value instanceof String text) || text.isBlank()` is valid in an appropriate condition, because the right-hand side of `||` runs only when the negation is false, meaning `instanceof` matched. However, that form is often harder to read; a guard clause expresses intent more clearly.

### 4.3. Guard clauses and negation

```java
static String requireText(Object value) {
    if (!(value instanceof String text)) {
        return "Not a string";
    }
    return text.strip(); // Valid after the return branch.
}
```

Because the `if` branch executes `return` in the non-matching case, every path reaching `return text.strip()` guarantees the value is a `String`. The pattern variable is used **after** the `if` statement, even though it is outside the `if` block.

If the non-matching branch could still **fall through normally** (no `return`/`throw`), you cannot assume the pattern variable remains in scope after `if`.

### 4.4. Pattern variable names in mutually exclusive branches

```java
// Illustrative snippet in a method accepting Object value.
if (value instanceof String item) {
    System.out.println(item.length());
} else if (value instanceof Number item) {
    System.out.println(item.intValue());
}
```

The name `item` can be reused because the pattern variables live in separate, non-conflicting flow scopes. Even though permitted, in business code prefer descriptive names like `text` and `number` whenever that helps readers avoid confusing types.

## 5. Refactoring `if / else if` chains across multiple data types

A common repetitive pattern is:

```java
// Illustrative before refactor.
if (event instanceof Payment) {
    Payment payment = (Payment) event;
    handlePayment(payment);
} else if (event instanceof Refund) {
    Refund refund = (Refund) event;
    handleRefund(refund);
} else {
    handleUnknown(event);
}
```

Corresponding pattern form:

```java
// Illustrative after refactor, preserving branch order.
if (event instanceof Payment payment) {
    handlePayment(payment);
} else if (event instanceof Refund refund) {
    handleRefund(refund);
} else {
    handleUnknown(event);
}
```

`Payment`, `Refund`, and the `handle...` methods here represent application types/functions, **not a standalone Java file**. The idea is to replace **exact check + cast pairs** with a type pattern without arbitrarily altering business logic.

### Branch order can change behavior

When types have an inheritance relationship, one object can match multiple checks. For example, `Integer` is also a `Number`:

```java
// Object input holds Integer(8).
if (input instanceof Number number) {
    System.out.println("number");
} else if (input instanceof Integer integer) {
    System.out.println("integer");
}
```

The first branch already matches `Integer`, so the second branch never runs. If you **reorder** them so `Integer` comes before `Number`, behavior changes: that input will enter the specialized branch. Refactoring to remove casts **does not decide branch ordering for you**; only change order when backed by business requirements and corresponding tests.

With many related types, if the domain model permits, consider **polymorphism** (invoking an interface method instead of repeatedly querying types). Still, moving to polymorphism is a larger design change, distinct from syntactically simplifying `instanceof`.

## 6. Risk of refactoring expressions evaluated multiple times

Do not only look at whether `instanceof` checks the right type — also inspect **where the tested object comes from**.

Example:

```java
// Illustrative: avoid arbitrarily calling a data-producing method multiple times.
if (readNext() instanceof String) {
    String result = (String) readNext();
    consume(result);
}
```

If `readNext()` pops an item from a queue, calling it twice can return **two different objects** or cause side effects. This code already had a latent bug by testing one value and casting **another**. It can be rewritten as:

```java
// Illustrative: readNext() is called exactly once.
Object candidate = readNext();
if (candidate instanceof String result) {
    consume(result);
}
```

This is an **intentional change in invocation count**. Never claim the two snippets are always equivalent if `readNext()` has side effects; verify expected before/after behavior, especially when working with streams, I/O, generators, or queues.

Similarly, when a complex expression contains a `getter()`, expensive computation, or mutable state access, decide explicitly whether to evaluate it once into a variable. **Pattern matching does not guarantee stability across separate calls to another method.**

## 7. Important syntax constraints

### 7.1. `instanceof` patterns require a valid checkable reference type

`instanceof String text` performs a reference type check; there is no `instanceof int n` syntax to check primitive `int`. If a value is boxed as `Object`, you can match a wrapper such as `Integer`:

```java
Object candidate = Integer.valueOf(10);
if (candidate instanceof Integer number) {
    System.out.println(number.intValue()); // 10
}
```

### 7.2. Do not use a type pattern that is already guaranteed true by the declared type

Java 16+ rejects an `instanceof` type pattern test when the expression's static type is already a subtype of the pattern type, for example:

```java
String message = "hello";
// DOES NOT COMPILE on Java 16+:
// if (message instanceof String text) { ... }
```

`message` already has type `String`, so no check is needed to narrow it. Use `message` directly, or keep a broader static type (`Object`/interface) when runtime type branching is genuinely needed. Do not add `instanceof` just to create an alias variable name.

### 7.3. Generic types must be verifiable at runtime

```java
// Valid with Object candidate:
if (candidate instanceof java.util.List<?> elements) {
    System.out.println(elements.size());
}
```

`List<?>` is a form usable for runtime checking here. By contrast, `candidate instanceof List<String> elements` is **invalid** because the JVM cannot distinguish generic type arguments like `String` after type erasure for an `Object` expression.

If you need to confirm every element is a `String`, run a separate check once you have `List<?>`:

```java
// Illustrative snippet inside a branch that has List<?> elements.
boolean allStrings = elements.stream()
        .allMatch(value -> value instanceof String);
```

This returns `true` for an empty list because there is no counterexample element, and `false` if any element is `null`. It only verifies the elements at the moment of the check; it does not change the list's static type to `List<String>` or prevent a mutable collection from changing afterward.

### 7.4. Difference from unconditional casting

`(String) candidate` can throw `ClassCastException` if `candidate` is not a `String` (and allows casting `null`). Conversely, `candidate instanceof String text` **returns `false` if `candidate` does not match or is `null`**, skipping the `String`-only block.

Therefore, **do not replace every cast with a pattern just to eliminate casts**. If the old code *intentionally* threw an exception on a type mismatch, add a fallback branch to preserve the contract:

```java
static String requireString(Object value) {
    if (value instanceof String text) {
        return text;
    }
    throw new IllegalArgumentException("Expected String");
}
```

This snippet intentionally throws `IllegalArgumentException`, a **different exception type** from a failed cast's `ClassCastException`. If an existing API contract requires the exact exception type or message, evaluate and test it carefully rather than assuming equivalence.

### 7.5. `instanceof` patterns are not `switch` patterns

This lesson uses `instanceof T variable` with `if` or Boolean expressions. Pattern matching for `switch` is a separate feature standardized in **Java 21**; it has its own syntax, dominance/exhaustiveness rules, and `null` handling, and does not automatically replace every `if` chain. When you simply want to remove a repeated cast, `instanceof` remains straightforward and idiomatic.

## 8. Step-by-step refactoring checklist

1. **Find duplicate pairs:** `if (expr instanceof T)` followed by `T value = (T) expr`, or multiple `(T) expr` casts in the same branch.
2. **Check stability of `expr`:** ideally it is a variable holding an object; if it contains method calls/side effects, consider storing `Object candidate = expr` once before refactoring.
3. **Choose the type pattern:** change to `if (candidate instanceof T value)`, keeping a meaningful variable name that does not collide with locals in scope.
4. **Remove redundant casts:** replace `(T) candidate` usages with `value` inside the valid flow scope.
5. **Preserve branch order:** especially when classes share a subtype/supertype hierarchy like `Integer` and `Number`.
6. **Verify Booleans and returns:** with `&&`, the pattern variable is usable on the right-hand side; with `||`, `x instanceof T t || t...` is normally invalid. With a negated guard, the failing branch must exit the path if you want to use the variable after `if`.
7. **Check generics:** use valid runtime checks like `List<?>`, without placing uncheckable type arguments like `List<String>` in the pattern.
8. **Preserve error contracts:** `null` inputs, wrong types, exceptions, error messages, side effects, and method call order.
9. **Test before and after:** unit test matching types, subtypes, other types, `null`, empty values, multi-matching branches, and secondary conditions; compare results and side effects.
10. **Evaluate readability:** if condensing makes branch logic harder to read, extract a method or choose an appropriate polymorphic model instead of forcing one overly long conditional.

### Common mistakes table

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing `instanceof String text` yet still casting `(String) input` in the same branch | Redundant, misses the point of refactoring | Use `text` |
| Using the pattern variable in `else` where the type did not match | Scope/compile error | Use only where guaranteed matched |
| Writing `obj instanceof String text \|\| text.isBlank()` | Compile error | Use `&&` when the right side runs only after matching, or invert logic with a guard |
| Switching `if` to patterns and changing subtype/supertype branch order | Processing outcome can change | Preserve order or change deliberately with tests |
| Testing `List<String>` from `Object` in a pattern | Generic type cannot be verified at runtime | Use `List<?>` and validate elements separately |
| Adding a pattern on a variable already typed as `String` | Unconditionally true pattern test, compile error since Java 16 | Use the variable directly |
| Assuming `null` enters the pattern branch | `null instanceof T` is false | Add a dedicated `null` branch if needed |
| Assuming a pattern check always equals a plain cast | Wrong-type cast throws; pattern does not match | Preserve error contracts and test |
| Testing one method call and casting the result of another call | Different instances/side effects | Store the result once and handle the change deliberately |
| Testing only the happy path | Broken behavior on strange types/null/blank | Add branch and regression tests |

## 9. Self-check exercises

**Exercise 1.** Condense these lines:

```java
if (source instanceof java.util.Map<?, ?>) {
    java.util.Map<?, ?> map = (java.util.Map<?, ?>) source;
    System.out.println(map.size());
}
```

**Answer:**

```java
if (source instanceof java.util.Map<?, ?> map) {
    System.out.println(map.size());
}
```

**Exercise 2.** Why is `input instanceof String s && s.length() > 4` valid, while `input instanceof String s || s.length() > 4` is invalid?

Answer: `&&` allows the right-hand side to run only when the pattern matched; `||` can allow the right-hand side to run after the pattern failed, so `s` is not guaranteed to exist in flow scope.

**Exercise 3.** Rewrite the following as a guard clause to avoid casting:

```java
static int lengthOrZero(Object input) {
    if (!(input instanceof String)) {
        return 0;
    }
    String value = (String) input;
    return value.length();
}
```

**Answer:**

```java
static int lengthOrZero(Object input) {
    if (!(input instanceof String value)) {
        return 0;
    }
    return value.length();
}
```

**Exercise 4.** Legacy code called `fetch()` twice (once for `instanceof`, once for the cast); the new code calls it once. Is the refactor guaranteed not to change behavior?

Answer: **No.** If `fetch()` reads from a queue, generates a different value each time, or has side effects, changing the call count changes behavior. Clarify requirements, test thoroughly, and document it as an intentional fix.

**Exercise 5.** Does a pattern “cast” `null` into a `String`?

Answer: **No.** `null` does not match `instanceof String s`; that branch does not run. If `null` needs separate handling, check it first or provide a suitable fallback branch.

## 10. Official documentation

- [OpenJDK — JEP 394: Pattern Matching for instanceof](https://openjdk.org/jeps/394): type pattern mechanism, flow scoping, standardized in Java 16.
- [Oracle Java 17 — Pattern Matching for instanceof](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html): before/after examples, `&&`, `||`, negation, and pattern variable scope.
- [Oracle — Java Language Changes (Java 16)](https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html): confirms `instanceof` patterns are standard since Java 16.
- [Java Language Specification — `instanceof`, §15.20.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.20.2): current language definition of the `instanceof` operator.

**Key takeaway:** Whenever code *checks a type and repeats a cast on the same value*, `instanceof T variable` expresses intent directly and reduces copy-paste mistakes. Good refactoring preserves control flow, variable scope, check ordering, `null` behavior, exceptions, and side effects — not just deleting a few lines of code.