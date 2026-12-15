# Pattern Variable Scope Depends on the Result of the Condition (`instanceof` Pattern Matching)

## 1. Concept: A Pattern Variable Only Exists on the Matched Path

In modern Java, `instanceof` can simultaneously **check a type** and **declare a pattern variable**, avoiding repetitive casts:

```java
Object value = "Java";
if (value instanceof String text) {
    System.out.println(text.length()); // 4
}
```

This snippet is placed inside a method, not a standalone program. The expression `value instanceof String text` has two roles:

1. Determine whether `value` is compatible with the `String` pattern.
2. When matched, bind the value to the variable `text` with static type `String`.

The most important point: **the variable `text` does not simply have a scope "from its declaration to the end of the block"**. Its scope is determined by Java using **flow scoping**: at the point of use, the compiler must know that the pattern has matched on every execution path leading to that point. Variable availability therefore **depends on the true/false outcome of the condition and the program's control flow**.

In programs with `if`, `&&`, `||`, `!`, `else` branches, or early `return`, this distinction is especially important.

**Version:** Pattern matching for `instanceof` was introduced as a preview in Java 14 and finalized in **Java 16** (JEP 394). This lesson uses standard syntax compatible with JDK **17+**, without preview or legacy features. Do not confuse the scope of `instanceof` patterns with pattern syntax in `switch` in newer versions; the focus here is **condition outcomes**.

## 2. Core Rule: "Definitely Matched"

Java analyzes whether a pattern variable is guaranteed to have matched (*definitely matched*) when a Boolean expression evaluates to **`true`** or **`false`**. If an execution path has not definitely matched a pattern, code cannot reference that pattern variable.

Consider a basic condition:

```java
Object obj = "hello";

if (obj instanceof String s) {
    System.out.println(s.toUpperCase()); // Valid
} else {
    // Cannot use s here.
}

// Cannot assume s is usable here.
```

This is an illustrative snippet placed inside a method. If the condition is **true**, `obj` is a `String`, so `s` exists in the `then` branch. If the condition is **false**, Java has no proof to treat `s` as a matched `String`. After the entire `if`, both the true path and the false path can reach that point, so `s` is not implicitly available.

In general terms:

- `obj instanceof String s` is **true** ⇒ `s` is matched and usable at locations along that flow.
- `obj instanceof String s` is **false** ⇒ `s` is not bound to a matched value.
- A point where multiple paths join can only use `s` if **every path that can reach it** guarantees the pattern has matched.

**Scope is not a runtime check where you "hope the variable exists."** It is a rule checked at **compile time**. Violating code will not compile, even if the developer knows test data is always a string.

## 3. The `&&` Operator: The Right-Hand Side Runs Only When the Left-Hand Side Is True

`&&` uses *short-circuit* evaluation: the right-hand side is evaluated only if the left-hand side returns `true`. Therefore, after `instanceof` matches on the left-hand side, the pattern variable can be used on the right-hand side:

```java
Object input = "Java";

if (input instanceof String s && s.length() >= 4) {
    System.out.println(s.toUpperCase()); // JAVA
}
```

Flow explanation:

1. `input instanceof String s` returns `true` ⇒ Java knows `s` is a `String` and can evaluate `s.length()`.
2. If the left condition returns `false`, the entire `&&` returns `false`, **without evaluating the right-hand side**. Thus no method is ever called on an unmatched `s`.
3. If the entire `&&` condition is `true`, `s` can be used inside the `then` branch.

Multiple conditions can be chained, as long as subsequent conditions are evaluated only when the pattern has matched:

```java
if (input instanceof String s
        && !s.isBlank()
        && s.startsWith("J")) {
    System.out.println(s); // Only enters here when all conditions are true.
}
```

**Do not confuse:** `s` is not automatically brought into scope in the `else` branch of the `&&` condition above. The whole expression can be false because `input` is not a `String`, or because the string fails a secondary condition. Between these two paths, only one has `s` matched, so in the `else` branch that cannot be guaranteed.

## 4. The `||` Operator: Why Using a Pattern Variable Directly Is Usually Wrong

`||` also short-circuits, but its right-hand side runs only when the left-hand side is **false**. If the left-hand side is `obj instanceof String s`, when the right-hand side is evaluated, `s` has **not** matched yet. Therefore, the following code is **intentionally invalid**:

```java
Object value = "Java";
boolean fallback = false;

// Invalid: when evaluating the RHS of ||, the String pattern has not matched.
if (value instanceof String s || s.isEmpty()) {
    System.out.println("OK");
}
```

The error is at `s.isEmpty()`: the right-hand side of `||` has no guarantee that `s` exists.

Even if `s` is not used on the right-hand side, the `then` branch of an `||` expression still **does not guarantee the pattern matched**:

```java
Object value = 123;
boolean fallback = true;

// The if statement itself is valid.
if (value instanceof String s || fallback) {
    // System.out.println(s.length()); // Invalid: s is not guaranteed to be matched.
    System.out.println("Overall condition is true");
}
```

Here `value` is not a `String`, but `fallback` is `true`, so the `if` block still runs. Therefore, `s` cannot be used inside that block.

**Practical rule:** if you need to use the pattern variable to check additional conditions, in most cases use `instanceof ... && predicate` instead of `instanceof ... || predicate`. For `||`, examine negated conditions carefully in the next section.

## 5. Negation `!` Reverses the True/False Path Where the Variable Is Guaranteed

The `!` operator flips a Boolean result. If `obj instanceof String s` matches when **true**, then `!(obj instanceof String s)` is **false** precisely when `s` has matched.

Consider a guard clause:

```java
static String upperIfString(Object obj) {
    if (!(obj instanceof String s)) {
        return "not a string";
    }
    return s.toUpperCase();
}
```

This is a **complete method** that can be placed inside a Java class. If the negated condition is **true**, the method terminates immediately with `return`. Thus every execution path that can still reach `return s.toUpperCase();` has passed the case where `obj instanceof String s` matched. The compiler allows using `s` **after `if`**.

However, this does **not** mean every `if (!(obj instanceof String s))` creates scope after the `if`. For example, if the `then` branch can continue normally instead of `return`/`throw`, there is still an unmatched path after the `if` and `s` is not guaranteed to be available.

Example where the false-match branch stops with an exception:

```java
static int lengthRequired(Object value) {
    if (!(value instanceof String s)) {
        throw new IllegalArgumentException("Expected a String");
    }
    return s.length(); // Valid.
}
```

`return` or `throw` are two examples of **abrupt completion**: the unmatched path does not continue to the point where the variable is used.

### When the `else` branch is the matched path

```java
if (!(obj instanceof String s)) {
    System.out.println("Not a String");
} else {
    System.out.println(s.length()); // Valid.
}
```

In the `else` branch, the condition `!(obj instanceof String s)` is `false`; equivalently, `obj instanceof String s` is `true`. The scope of `s` is tied to the **false-result path of the negated expression**, not rigidly tied to the position of the `if` keyword.

## 6. Combining `!` and `||`: Multi-Condition Guards

A common pattern is checking "not a string, **or** the string contains only whitespace" and returning early:

```java
static int nonBlankLength(Object input) {
    if (!(input instanceof String text) || text.isBlank()) {
        return 0;
    }
    return text.length();
}
```

This Java method is **valid on JDK 17+**. Explanation:

- If `input` is **not** a `String`: `!(input instanceof String text)` is `true`; `||` stops early without calling `text.isBlank()`. The `if` branch returns `0`.
- If `input` is a `String`: the negated expression is `false`; at this point `text` is definitely matched, so **the right-hand side of `||` is allowed to call `text.isBlank()`**.
- If the string is blank: the `||` condition is `true`, returning `0`.
- If the string is non-blank: the entire `||` is `false`, meaning the object matched `String` and is not blank. Since the `if` branch ends with `return`, `text` remains available afterward to get `length()`.

Execution trace table:

| `input` | `!(input instanceof String text)` | Does RHS `text.isBlank()` run? | Return |
| --- | --- | --- | --- |
| `123` | `true` | No | `0` |
| `"   "` | `false` | Yes, returns `true` | `0` |
| `"Java"` | `false` | Yes, returns `false` | `4` |
| `null` | `true` | No | `0` |

With `null`, `instanceof String text` returns `false`; `instanceof` here does not throw `NullPointerException`. However, once a valid `text` variable exists, a method such as `isBlank()` is only called on a flow guaranteed to match.

Comparing the two forms:

```java
// Valid: RHS of || only runs when !(...) is false => pattern matched.
if (!(input instanceof String s) || s.isBlank()) {
    return;
}

// Invalid: RHS of || only runs when instanceof is false => no s.
if (input instanceof String s || s.isBlank()) {
    return;
}
```

These are snippets for comparison **inside a `void` method** and should not have two declarations of `s` placed in the same scope as a real program; the second one is explicitly marked **intentionally invalid** to show a compile error.

## 7. `if`/`else` and Flow Join Points

The same `instanceof` can make a pattern variable available in different places depending on statement structure:

**Form A — used in the true branch:**

```java
static String describeA(Object value) {
    if (value instanceof String s) {
        return "String: " + s;
    }
    return "Other";
}
```

`s` is only used in the matched branch. After `if`, that variable is not needed.

**Form B — guard the unmatched branch and continue:**

```java
static String describeB(Object value) {
    if (!(value instanceof String s)) {
        return "Other";
    }
    return "String: " + s;
}
```

Here `s` is usable afterward because the unmatched path already executed `return`.

**Form C — if not matched, the `else` branch terminates:**

```java
static String describeC(Object value) {
    if (value instanceof String s) {
        // Nothing to do; pattern matched.
    } else {
        return "Other";
    }
    return "String: " + s;
}
```

Form C is also **valid** because from the join point after `if`, only the true-condition path continues. The difference lies in the **ability of branches to complete normally**, not merely whether the `else` keyword is present.

**Invalid form — the unmatched branch continues:**

```java
static String invalid(Object value) {
    if (value instanceof String s) {
        System.out.println(s);
    }
    // return s; // Invalid: an unmatched path still reaches here.
    return "done";
}
```

In this snippet, the illustrative method **compiles because the invalid line is commented out**. If you uncomment `return s;`, Java reports a pattern variable scope error.

## 8. Ternary Expressions Also Depend on Boolean Outcomes

A pattern variable can be used in the corresponding branch of the conditional operator `?:`:

```java
static int safeLength(Object value) {
    return value instanceof String s ? s.length() : -1;
}
```

This is a valid method: the branch after `?` runs only when `instanceof` is **true**, so `s.length()` can be called. The branch after `:` runs when the pattern **does not match**, so `s` cannot be used there.

```java
// Intentionally invalid: the branch after : does not guarantee String matched.
// return value instanceof String s ? 0 : s.length();
```

Do not apply a rule like "anything after the `instanceof` token on the same line can use it" — the exact location is **the branch of the expression where control flow has proven the pattern matched**.

## 9. Complete Java 17+ Program and Execution Output

Save the following code to **`Main.java`**. The program includes multi-condition checks with `&&`, negated guards, `||` with a negated condition, the `?:` operator, and two `if/else` branches.

```java
import java.util.Locale;

public class Main {
    static String classify(Object input) {
        if (input instanceof String text && !text.isBlank()) {
            return "string(" + text.length() + "):" + text;
        }
        if (input instanceof Integer number && number > 0) {
            return "positive int:" + number;
        }
        return "other";
    }

    static String afterGuard(Object input) {
        if (!(input instanceof String text)) {
            return "not text";
        }
        return text.toUpperCase(Locale.ROOT);
    }

    static int nonBlankLength(Object input) {
        if (!(input instanceof String text) || text.isBlank()) {
            return 0;
        }
        return text.length();
    }

    static int ternaryLength(Object input) {
        return input instanceof String text ? text.length() : -1;
    }

    static String branch(Object input) {
        if (input instanceof String text) {
            return "text:" + text;
        } else {
            return "not-text";
        }
    }

    public static void main(String[] args) {
        System.out.println(classify("Java"));
        System.out.println(classify(""));
        System.out.println(classify(5));
        System.out.println(classify(-1));
        System.out.println(classify(null));
        System.out.println(afterGuard("java"));
        System.out.println(afterGuard(20));
        System.out.println(nonBlankLength("  ok  "));
        System.out.println(nonBlankLength(" "));
        System.out.println(nonBlankLength(20));
        System.out.println(ternaryLength("hi"));
        System.out.println(ternaryLength(10));
        System.out.println(branch("A"));
        System.out.println(branch(3));
    }
}
```

Compile using Java 17 syntax, without enabling preview:

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

**Verified actual stdout:**

```text
string(4):Java
other
positive int:5
other
other
JAVA
not text
6
0
0
2
-1
text:A
not-text
```

Explanation of result groups:

- `classify("Java")`: matches `String`, `!text.isBlank()` is true, returns `string(4):Java`.
- `classify("")`: matches the pattern, but the secondary condition with `&&` is false, resulting in `other`. The pattern variable is still valid when evaluating `isBlank()`, though the matched body does not run.
- `classify(5)`: fails `String`, then matches `Integer`, producing `positive int:5`.
- `classify(-1)` and `classify(null)`: do not satisfy the compound conditions, both yielding `other`. With `null`, neither `String` nor `Integer` matches.
- `afterGuard("java")`: the negated expression is false so `text` is available after the guard and uppercased to `JAVA`; `afterGuard(20)` returns `not text` early.
- `nonBlankLength("  ok  ")`: returns `6`, because the method takes the length of the **original string**, without calling `strip()`. The single-space string and integer both return `0`.
- `ternaryLength("hi")` is `2`; `ternaryLength(10)` is `-1`.
- `branch("A")` enters the matched branch, returning `text:A`; `branch(3)` enters `else`, returning `not-text`.

The examples above do not use a `(String) input` cast because the pattern variable provides a properly typed reference **along the path proven to have matched**.

## 10. Common Compile Errors

| Case | Status | Reason |
| --- | --- | --- |
| `if (o instanceof String s) { s.length(); }` | Valid | The true branch guarantees `s` matched |
| `if (o instanceof String s && s.length() > 3)` | Valid | The RHS of `&&` runs only when the pattern matches |
| `if (o instanceof String s || s.isEmpty())` | Invalid | The RHS of `||` runs only when the pattern does not match |
| `if (o instanceof String s || fallback) { use s; }` | Invalid when using `s` | The overall condition may be true because of `fallback` |
| `if (!(o instanceof String s)) return; use s;` | Valid in appropriate context | The unmatched path has terminated |
| `if (!(o instanceof String s) || s.isBlank()) return; use s;` | Valid in appropriate context | Reaching what follows means the pattern matched and is not blank |
| `if (o instanceof String s) {...} else { use s; }` | Invalid when using `s` in `else` | The false branch does not guarantee a match |
| `o instanceof String s ? s.length() : 0` | Valid | The `?` branch runs when matched |
| `o instanceof String s ? 0 : s.length()` | Invalid | The `:` branch runs when unmatched |

The snippets quoted in the table are **abbreviated syntax patterns**, not standalone programs; symbols like `o`, `fallback`, and `use s` only express context.

### Duplicate Variable Names in Scope

Because a pattern variable is a local variable with scoping rules, you must also avoid declaring another variable with the same name in an overlapping scope:

```java
Object value = "Java";
if (value instanceof String s) {
    // String s = "Other"; // Invalid: same variable name in scope where s already exists.
    System.out.println(s);
}
```

The name `s` can be reused in non-overlapping regions if Java naming rules permit, though overusing it hurts readability.

### Type Checking and Scope Are Two Different Things

The condition `o instanceof String s` is not merely a syntax check: code after `&&` uses `String` APIs, while code after an unmatched branch does not have that variable. That is why pattern matching eliminates repetitive casts **while preserving static type safety**, instead of turning `s` into a dynamic type.

## 11. Writing Readable Code and Avoiding Scope Errors

**Prefer positive conditions with `&&`** when you need to verify a type and then check further properties of the data:

```java
if (value instanceof String s && s.length() >= 3) {
    System.out.println("Length: " + s.length());
}
```

**Prefer negated guards + `return`/`throw`** if the rest of the method only makes sense for that type:

```java
static String requiredString(Object value) {
    if (!(value instanceof String s)) {
        throw new IllegalArgumentException("A String is required");
    }
    return s.strip();
}
```

**Place the negated condition on the left of `||`** if you want to exit early when the type is wrong or data is invalid:

```java
static boolean validNonBlankText(Object value) {
    if (!(value instanceof String s) || s.isBlank()) {
        return false;
    }
    return true;
}
```

This can be written more concisely in simple cases:

```java
static boolean validNonBlankText(Object value) {
    return value instanceof String s && !s.isBlank();
}
```

These are two **alternative approaches** for the same method signature, not to be placed together in one class. Both return true when the value is a non-blank `String` and obey short-circuit rules.

When conditions become too long or have many branches, prefer **extracting small methods and using clear guard clauses**. Do not try to cram every check into a tangled Boolean expression just to keep a pattern variable in scope.

## 12. Self-Check Questions

Consider the four questions below, where `obj` is an `Object` and `s` is a pattern variable:

**Question 1.** Is `if (obj instanceof String s && s.isEmpty()) { ... }` valid?

Yes. The RHS of `&&` runs only when the pattern matches, so `s.isEmpty()` can be called.

**Question 2.** Can `if (obj instanceof String s || isEnabled) { System.out.println(s); }` use `s` in the true branch?

No. `isEnabled` can make the entire expression true even when `obj` is not a `String`.

**Question 3.** Why can `if (!(obj instanceof String s)) throw ...; System.out.println(s);` be valid?

Because the unmatched path terminated with `throw`; at the next statement, all remaining execution paths guarantee the `String` pattern matched.

**Question 4.** Can `if (!(obj instanceof String s) || s.isBlank()) return;` allow using `s` afterward?

Yes, inside a method where the `return` branch terminates that flow. If execution reaches what follows, the compound condition was `false`, meaning `obj` matched `String` and is not blank.

**Remember:** The scope of a pattern variable depends on **condition outcomes and the execution paths that continue**. `&&` allows using the variable on the RHS when `instanceof` is true; direct `||` does not guarantee a match; `!` flips the condition and supports early guards. The compiler checks that the variable is **definitely bound to a value of the right type** at every point of use.

### Official References

- [JEP 394 — Pattern Matching for instanceof (standard since Java 16)](https://openjdk.org/jeps/394).
- [Java Language Specification — Scope of Pattern Variables (`6.3)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-6.html#jls-6.3).
- [Java Language Specification — instanceof (`15.20.2)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.20.2).
