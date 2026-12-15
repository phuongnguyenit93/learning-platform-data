# Using a Pattern Variable in the Matching `if` Branch — `instanceof` Pattern Variable Scope (Java 16+)

> Goal: properly use a pattern variable created from `instanceof` in the matching `if` branch, understand why the variable cannot be used in the non-matching branch, and master **flow scoping** rules when combining `&&`, `||`, `!`, `else if`, or early check-and-`return`. Pattern matching for `instanceof` became an **official feature in Java 16**; all syntax here is valid with JDK 17+ without `--enable-preview`. Do not use preview-era Java 14/15 syntax.

## 1. When Is a Pattern Variable Created?

Normally `instanceof` returns a `boolean` indicating whether a reference belongs to a given type. With a **type pattern**, we combine the type check with declaring a variable that receives the value converted to that type:

```java
Object value = "hello";
if (value instanceof String text) {
    System.out.println(text.toUpperCase()); // HELLO
}
```

In `value instanceof String text`:

- `value` is the expression being tested, with static type `Object`.
- `String` is the reference type being queried.
- `text` is a **pattern variable**, declared and initialized with the reference to the same object when the match succeeds; the static type of `text` is `String`.
- If `instanceof` yields `true`, Java allows using `text` in places guaranteed to have matched.
- If it does not match or `value == null`, `instanceof` yields `false` and no execution path is allowed to read an uninitialized variable.

The variable `text` is not a class field, not a record component, and does not automatically change the **static type** of `value`; to call `String` methods, use `text`, not `value.toUpperCase()` while `value` still has type `Object`.

### Comparison with Separate Check and Cast

```java
// Non-pattern approach: requires explicit cast.
if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length());
}

// Cleaner modern approach: check and name the variable in one place.
if (value instanceof String text) {
    System.out.println(text.length());
}
```

These two snippets are **alternatives**; do not place duplicate variable names in the same spot if the method structure causes them to conflict. The second approach avoids repeating the cast and prevents type mismatches between the `instanceof` check and the manual cast. There is no unsafe cast once the pattern has matched.

## 2. Which `if` Branch Is Allowed to Read the Pattern Variable?

Consider `if (object instanceof String text) { ... } else { ... }`. **Only the `then` branch (the matching branch)** definitely has `text`.

```java
Object object = "cat";
if (object instanceof String text) {
    System.out.println(text.length()); // Valid: matched String.
} else {
    System.out.println("Not a String");
    // Cannot use text here.
}
// Cannot assume text is usable here.
```

Do not think of a pattern variable like a variable declared at the top of a method: **control-flow-based pattern variable scope** (*flow scoping*) is determined by where the compiler proves the pattern has matched. An execution path entering `else` is a path where `instanceof String text` did not match; `text` is not allowed there.

| Location | Can use pattern variable `text` from `if (o instanceof String text)`? | Reason |
|---|---|---|
| Inside the `if` body when the unnegated condition is true | **Yes** | Pattern matched; `text` is initialized |
| Inside `else` of that condition | **No** | That is the case where the pattern did not match |
| Immediately after a normal `if/else` | **Not automatically** | A path can reach there without matching |
| RHS of `&&` after `o instanceof String text` | **Yes** | Short-circuit guarantees LHS is true before evaluating RHS |
| RHS of `||` after `o instanceof String text` | **No** | RHS runs only when LHS is false |
| After `if (!(o instanceof String text)) return ...;` | **Yes** | Remaining paths are guaranteed to match |

This is a static compiler rule: testing a few inputs showing the program enters one branch does not make a pattern variable name valid in other branches.

## 3. Using `&&` to Check a Secondary Condition on the Just-Matched Variable

The **conditional AND** operator `&&` evaluates left to right and skips the right-hand side if the left-hand side is `false`. Therefore, when the left-hand side is a pattern match, the right-hand side can use the pattern variable:

```java
Object input = "Java";
if (input instanceof String text && text.length() >= 3) {
    System.out.println("Long text: " + text);
}
```

The secondary condition `text.length() >= 3` **is evaluated only after** `input` is confirmed to be a `String`; no cast is needed. When the entire condition is true, `text` remains in scope inside the `if` body.

In practice, keep check expressions short and readable, such as:

```java
if (input instanceof String text && !text.isBlank()) {
    String normalized = text.strip();
    System.out.println(normalized);
}
```

**Distinguish matching from the secondary condition:** if `input` is a whitespace-only string, the pattern `String text` still **matches**, but the secondary condition `!text.isBlank()` is `false`. The `if` block does not run; nor does `text` automatically extend its scope after the condition.

If multiple conditions or complex business logic are needed, you can check the type pattern first and place subsequent statements **inside the branch** rather than building an overly long `&&` chain.

## 4. Why Cannot `||` Be Used Like `&&`?

Conditional OR `||` **evaluates the right-hand side only when the left-hand side is false**. If the left-hand side is `input instanceof String text`, the execution path reaching the right-hand side is the **unmatched** path, so `text` has no guaranteed value.

**Intentionally invalid snippet, does not compile:**

```java
if (input instanceof String text || text.isEmpty()) {
    System.out.println("matched");
}
```

On the right-hand side, `text.isEmpty()` produces a variable scope error: the compiler does not allow using `text` when the match on the left may have failed. Even if the right-hand side only uses another boolean variable, the overall `||` condition can be true because the right-hand side is true **without** matching `String`; you cannot rely on `text` inside the `if` branch as though all paths matched.

Fix depending on intent:

```java
// To check for a non-empty String: use &&.
if (input instanceof String text && !text.isEmpty()) {
    System.out.println(text);
}
```

Or split into two independent cases so each case uses its own local variable. Do not replace `&&` with `&` when short-circuit behavior and guaranteed matching are required.

## 5. Negation `!` and the Guard Clause (Early Check) Pattern

Negation changes which side proves the pattern matched:

```java
if (!(input instanceof String text)) {
    System.out.println("Not a String");
    // text CANNOT be used in this branch.
} else {
    System.out.println(text.length()); // Valid: negation is false => matched.
}
```

This contrasts with the assumption "the variable is always only inside the `if` branch": the variable can be in the **`else` branch** if the condition is the negation of the pattern.

Using a guard clause is a clean design that remains valid in modern Java:

```java
static int lengthOrMinusOne(Object value) {
    if (!(value instanceof String text)) {
        return -1;
    }
    // This point is reached only if value matched String.
    return text.length();
}
```

The snippet above is an **illustrative method** that must be placed inside a class. The negated branch exits via `return`, so every remaining path after `if` must be the matched case; the compiler lets you read `text` afterward. If you replace `return -1;` with a print statement and let execution continue, this guarantee is lost, and using `text` immediately after `if` causes a compile error.

Writing `throw new IllegalArgumentException(...)` in the unmatched branch is also valid when an API wants to **reject wrong-type input** rather than returning a fallback value. What matters is not whether `{}` braces are present, but that **the unmatched path cannot continue to where the pattern variable is used**.

## 6. `else if`, Variable Names, and Independent Scopes

In a conditional chain, each branch is evaluated in order, and a successful branch's pattern variable is valid only on the path where that branch matched:

```java
static String describe(Object value) {
    if (value instanceof String text) {
        return "Text:" + text;
    } else if (value instanceof Integer number) {
        return "Integer:" + number;
    } else {
        return "Other";
    }
}
```

`text` belongs to the `String` branch, `number` belongs to the `Integer` branch; the `else` branch cannot read either. Because scopes may not overlap, Java allows **reusing the same pattern variable name** in independent `else if` branches when naming rules are satisfied, though in lessons choosing distinct names makes types clearer.

Do not intentionally declare a pattern variable with the same name as an existing local variable still in scope, for example:

```java
String text = "outside";
if (value instanceof String text) { // ERROR: text is redeclared.
    System.out.println(text);
}
```

The patterns here are flow-scoped **pattern variables**, unlike a member field `this.text`. If code has conflicting names, rename the pattern variable or restructure blocks; do not rely on the `if` possibly being `false` to ignore a naming conflict.

## 7. Pattern Variables in the Conditional Operator `? :`

The ternary operator can directly use a type pattern in its condition; the pattern variable is in scope in the branch where the compiler knows the pattern is true:

```java
Object input = " ready ";
String label = input instanceof String text ? text.strip() : "unknown";
// label = "ready"; text does not automatically remain in scope outside the ternary expression.
```

The part before `:` corresponds to the true condition so `text` can be used; the part after `:` is the false condition so `text` from a positive pattern cannot be used. For multi-step cases or complex error messages, an `if/else` structure is usually more readable than a long ternary.

## 8. `null`, Static Types, and Limits to Remember

- `value == null` makes `value instanceof String text` evaluate to `false`; there is no case that matches and binds `text` to `null` in this `instanceof` type pattern. You can handle null in an `else` branch or before the `if`.
- A type pattern uses a reference type compatible with the operand. For generic types, you cannot use `instanceof List<String> names` to check the entire type argument at runtime because of **type erasure**. You can use `List<?> list` and check elements appropriately.
- A pattern variable has the static type specified in the pattern. For example, `Object value` still has static type `Object` inside the branch; `text` has type `String`. Do not mistakenly attribute type narrowing to the source variable.
- Pattern matching for `instanceof` does not change `equals()` or business logic; it only checks the runtime type and provides the bound variable.
- Since Java 16, an `instanceof` pattern variable is **not `final` by default**. Although syntax allows reassigning the pattern variable name within its scope, keeping the matched value stable and creating a new variable for normalized data is often more readable.
- Pattern variable scope is a **compile-time rule**. The runtime will not "grant access" to a variable when code is out of scope; errors are compile errors rather than a late `ClassCastException`.

## 9. Complete Java 17+ Program

Create file **`PatternIfScopeDemo.java`**. The program demonstrates a matching `if` branch, `else if`, `&&`, `null` handling, a negated guard clause, and integer handling:

```java
public class PatternIfScopeDemo {
    record Customer(String name, int points) {}

    static String describe(Object value) {
        if (value instanceof String text) {
            return "String(" + text.strip() + "):" + text.length();
        } else if (value instanceof Customer customer) {
            return "Customer:" + customer.name() + ":" + customer.points();
        } else {
            return "Other";
        }
    }

    static String classify(Object candidate) {
        if (candidate instanceof String text && !text.isBlank()) {
            return "nonblank:" + text.strip();
        }
        return "not-nonblank";
    }

    static int positiveLength(Object candidate) {
        if (!(candidate instanceof String text)) {
            return -1;
        }
        return text.length();
    }

    static String choose(Object candidate) {
        if (candidate instanceof String text && text.length() >= 3) {
            return "long:" + text;
        }
        return "short-or-other";
    }

    static String asType(Object candidate) {
        if (candidate instanceof Integer number) {
            return "int:" + (number + 1);
        }
        return "other";
    }

    public static void main(String[] args) {
        System.out.println(describe(" code "));
        System.out.println(describe(new Customer("Mai", 40)));
        System.out.println(describe(null));
        System.out.println(classify("  ok  "));
        System.out.println(classify("   "));
        System.out.println(positiveLength("abc"));
        System.out.println(positiveLength(42));
        System.out.println(choose("ABCD"));
        System.out.println(choose(9));
        System.out.println(asType(41));
    }
}
```

Compile and run from the directory containing the file (JDK 17+):

```bash
javac -encoding UTF-8 PatternIfScopeDemo.java
java PatternIfScopeDemo
```

**Exact stdout:**

```text
String(code):6
Customer:Mai:40
Other
nonblank:ok
not-nonblank
3
-1
long:ABCD
short-or-other
int:42
```

Quick explanation: `describe(" code ")` matches `String`, `strip()` removes whitespace, while the original length of `" code "` is 6. `Customer` matches in the `else if` branch. `null` does not match. `classify` uses `&&` to check `isBlank` only after confirming `String`. `positiveLength` uses `text` only after the guard clause filters out other types. `choose` combines a type check and a length check; `asType` introduces `Integer number` in the matching branch.

## 10. Common Compile Errors and Fixes

The snippets below are **intentionally invalid** to illustrate scoping; do not paste them directly into the program in section 9.

### Mistake 1 — Using the pattern variable in `else` when the condition is not negated

```java
if (object instanceof String text) {
    System.out.println(text.length());
} else {
    System.out.println(text); // Invalid: this branch does not guarantee a match.
}
```

**Fix:** treat `object` as an unmatched value in the `else` branch, or test another pattern. Do not move `text` outside the `if` just to bypass the compiler if data might not be a String.

### Mistake 2 — Using the pattern variable after `if` even though the unmatched path continues

```java
if (object instanceof String text) {
    System.out.println("String value");
}
System.out.println(text.length()); // Invalid: object might not be a String.
```

**Fix:** place the code reading `text` inside the true branch; or use `if (!(object instanceof String text)) return;` in a `void` method, then read `text` after the guard.

### Mistake 3 — Using the pattern variable on the right-hand side of `||`

```java
if (object instanceof String text || text.isBlank()) {
    System.out.println("check");
}
```

**Fix:** replace with `&&` if you need an extra condition for a matched String; or split unrelated logic into independent branches.

### Mistake 4 — Using a name that is already declared

```java
String text = "existing";
if (object instanceof String text) {
    System.out.println(text);
}
```

**Fix:** choose a new name such as `matchedText`; a pattern variable cannot shadow a local variable of the same name that is already in scope.

### Mistake 5 — Assuming the source variable automatically became type String

```java
Object object = "hello";
if (object instanceof String text) {
    System.out.println(object.toUpperCase()); // Invalid: Object does not have this method.
}
```

**Fix:** call `text.toUpperCase()`; the name `text` has static type `String` guaranteed by the pattern.

### Mistake 6 — Using a generic pattern that cannot be checked at runtime

```java
if (object instanceof java.util.List<String> strings) {
    System.out.println(strings.size());
}
```

**Fix:** use `object instanceof java.util.List<?> list` and handle elements or apply explicit data validation. Type erasure prevents verifying an entire list is `List<String>` via a runtime type pattern.

## 11. Checklist Before Using in Production Code

1. Does `instanceof` check the right reference type for the data domain? Is there a handling policy for `null` input?
2. Is the pattern variable **read** only where the compiler guarantees the match succeeded (`then` of a positive condition, `else` of a negated condition, valid RHS of `&&`)?
3. If the pattern variable is used **after** `if`, does the unmatched path genuinely terminate with `return` or `throw`?
4. Have you avoided using the pattern variable on the RHS of `||` or in a branch reachable without matching?
5. Does the pattern variable name conflict with a local variable or parameter already in scope?
6. In `else if`, are each branch's variables kept independent without mixing up types?
7. Are you using the properly typed pattern variable rather than calling specialized methods on an `Object` source variable?
8. Are you avoiding generic type patterns that cannot be checked due to erasure?
9. Have you tested at least: matching type, wrong type, `null`, empty/whitespace strings, true/false secondary conditions, and guard clauses?
10. Have you compiled with Java 17+ without preview flags and verified the example stdout?

## Official Documentation

- Oracle, *Pattern Matching with instanceof* (Java SE 25): https://docs.oracle.com/en/java/javase/25/language/pattern-matching-instanceof.html
- Oracle, *Pattern Matching for instanceof* (Java SE 17): https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html
- Java Language Specification, §6.3 *Scope of a Declaration* (flow-scoping pattern variables): https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-6.html#jls-6.3
- Java Language Specification, §15.20.2 *Type Comparison Operator instanceof*: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.20.2
- OpenJDK JEP 394, *Pattern Matching for instanceof* (finalized in Java 16): https://openjdk.org/jeps/394
