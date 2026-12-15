# Name Conflicts and Pattern Declarations in Independent Branches

## 1. Problem to Solve

When using **pattern matching for `instanceof`**, Java lets you combine a type check and a pattern variable declaration in a single expression:

~~~java
if (input instanceof String value) {
    System.out.println(value.length());
}
~~~

Here `value` has type `String` and **can be used only where the compiler knows for certain the match succeeded**. This rule is called **flow scoping** — scope depends on control flow, not solely on curly braces.

Therefore, two pattern variable declarations with the same name can be:
- **Valid** if they reside in **non-overlapping** branches or scope regions.
- **Rejected at compile time** if the new name collides with a local variable already in scope or two declarations with the same name appear in one expression under conflicting rules.
- **Kept in scope after an `if` statement** when the other paths terminated via `return` or `throw`; this affects whether the name can be redeclared afterward.

The topic of this chapter is distinguishing **"same name"** from **"overlapping scope"**: in Java, you can reuse a name in independent branches, yet you cannot rely on an intuition that conditions are "mutually exclusive" to declare names arbitrarily.

**Versions and currency:** Pattern matching for `instanceof` appeared in Java 14 as a preview, became an **official feature in Java 16 (JEP 394)**, and continues in modern Java. Main examples use **Java 17+ without `--enable-preview`**. The separate extension for pattern matching in `switch` uses standardized **Java 21+** syntax; never confuse it with `switch` patterns in older preview releases.

## 2. Why Does a Pattern Variable Have Different Scope from a Regular Local Variable?

A regular local variable has scope tied to its enclosing declaration block:

~~~java
void example() {
    String name = "A"; // Valid within the method block.
    if (true) {
        System.out.println(name); // Can read the outer variable.
    }
}
~~~

A pattern variable exists only when **the match has succeeded**, for example:

~~~java
void inspect(Object input) {
    if (input instanceof String text) {
        System.out.println(text.toUpperCase());
    } else {
        // text is not in scope in the else branch.
    }
    // text is not automatically in scope after if either.
}
~~~

Both snippets above are **method illustrations**, not a standalone program with `main`.

The condition `input instanceof String text` gives `text` a value only when `input` is a `String`. For `input == null` or another type, the match fails, so access to `text` cannot be allowed on that path.

### 2.1. The "definitely matched" concept

The Java specification uses the concept **definitely matched** to determine where a pattern variable may be used. For `input instanceof String text`, `text` is definitely assigned when **the expression returns `true`**. In the negated expression `!(input instanceof String text)`, `text` is definitely matched when **the negated expression returns `false`**.

Because of this, the compiler knows which variables exist in each part of `if`, `else`, `&&`, `||`, and several other control-flow statements.

**Note:** Flow scoping is not Java automatically making a variable name accessible across all branches. The compiler permits using a pattern variable only at points where there is proof that **that exact declaration** matched and was initialized.

## 3. Two Independent Branches Using the Same Name: Valid

### 3.1. Inside an `if / else if` chain

~~~java
static String describe(Object input) {
    if (input instanceof String value) {
        return "Text: " + value.length();
    } else if (input instanceof Integer value) {
        return "Number: " + value;
    } else if (input instanceof java.util.List<?> value) {
        return "List: " + value.size();
    }
    return "Unknown";
}
~~~

This is a **syntactically standalone method**, which needs to be placed inside a Java class. All three patterns declare the name `value` with **no conflict**:

1. In the `String` branch, `value` is `String`, used to get its length.
2. In the `Integer` branch, `value` is `Integer`, used as a number.
3. In the `List<?>` branch, `value` is `List<?>`, used to count elements.
4. Each declaration belongs to the scope of its **corresponding matched branch**. At no point are all three `value` declarations in scope simultaneously and referenced ambiguously.

**Having the same name does not mean they are the same variable.** They are three distinct pattern variables, each with its own type and declaration point. You cannot take `value` from the `String` branch and use it in the `Integer` branch or after the entire `if` chain.

In longer business code, consider names describing the type or content like `text`, `count`, or `items` to avoid confusion. Using the same name is useful when all branches represent the same role of "the just-matched value", though it is **not required**.

### 3.2. Two consecutive `if` statements can also use the same name

~~~java
static void independent(Object left, Object right) {
    if (left instanceof String item) {
        System.out.println(item.toUpperCase());
    }
    if (right instanceof Integer item) {
        System.out.println(item + 1);
    }
}
~~~

This snippet is valid: both `if` statements are independent matches. The pattern variable `item` of the first `if` **is no longer in scope** upon reaching the second `if`, because after the first `if` there is still a normal path where matching `String` failed.

A common mistake is thinking "the name `item` already appeared in the same method so it cannot be reused." For pattern variables, you must examine **control-flow-based scope**, not simply scan from top to bottom of the file.

### 3.3. A name can also be reused in the `else` branch

~~~java
static void print(Object input) {
    if (input instanceof String label) {
        System.out.println("Text: " + label);
    } else {
        String label = "fallback"; // Valid: pattern name is not in scope here.
        System.out.println(label);
    }
}
~~~

`label` in the `then` branch exists only when `instanceof` is true, while `label` declared in `else` is a **different** local variable. Because the scopes do not overlap, the compiler allows it.

**Do not reason backward:** not every `else` branch is automatically independent; if the condition is complex or has negation, determine scope according to the exact expression. For instance, with `if (!(input instanceof String label)) ... else ...`, the pattern variable `label` can be in scope in the **`else` branch**, not the `then` branch.

## 4. When a Name Is Already in Scope: Real Conflicts

### 4.1. Colliding with a previously declared local variable

~~~java
// INVALID: example intentionally causing a compile error.
static void invalid(Object input) {
    String text = "outer";
    if (input instanceof String text) {
        System.out.println(text);
    }
}
~~~

The local variable `text` already exists at `instanceof String text`. Java does not allow a pattern variable to **shadow another local variable already in scope** in this way. The compiler reports an error because `text` is already defined.

**Fix 1 — rename the pattern variable:**

~~~java
static void valid(Object input) {
    String text = "outer";
    if (input instanceof String matchedText) {
        System.out.println(matchedText);
    }
    System.out.println(text);
}
~~~

**Fix 2 — narrow the old variable's scope**, by reorganizing into independent blocks with clear purposes. Avoid adding arbitrary braces if the two names would still overlap in scope.

### 4.2. Colliding with a variable declared inside the matched branch

~~~java
// INVALID: example intentionally causing an error.
static void invalidNested(Object input) {
    if (input instanceof String matched) {
        String matched = "another"; // Name is already in the branch's scope.
        System.out.println(matched);
    }
}
~~~

Inside the `then` branch, `matched` from the pattern has matched and is in scope. Declaring another local variable with the same name inside that very branch is invalid.

**Fix:** use `matched` directly or choose another name if a new variable is genuinely needed:

~~~java
static void validNested(Object input) {
    if (input instanceof String matched) {
        String normalized = matched.trim();
        System.out.println(normalized);
    }
}
~~~

### 4.3. An object field differs from a local variable

Not every same-name declaration causes an error. A pattern variable can **shadow a field** where it is in scope:

~~~java
class Holder {
    private final String label = "field";

    void show(Object input) {
        if (input instanceof String label) {
            System.out.println(label);      // Pattern variable.
            System.out.println(this.label); // Object field.
        }
    }
}
~~~

The snippet above is a valid class. `this.label` accesses the field, whereas bare `label` accesses the pattern variable when matched. Still, for readability, prefer a descriptive name like `matchedLabel`; do not intentionally overload one name with multiple meanings unnecessarily.

**Mini-conclusion:** You cannot merely see "two identical names" and conclude whether code is valid. You must know the **declaration kind** (local/pattern/field), **whether scopes overlap**, and **how it is referenced**.

## 5. `&&`: Pattern Variable Valid on the RHS, Cannot Redeclare Same Name

`&&` evaluates the RHS only when the LHS is `true`. Thus a pattern variable on the LHS can be used on the RHS:

~~~java
static boolean nonBlank(Object input) {
    return input instanceof String text && !text.isBlank();
}
~~~

`text` is allowed in `!text.isBlank()` because when the RHS is evaluated, `input instanceof String text` has definitely matched.

However, two patterns with the **same name** in one `&&` are an error:

~~~java
// INVALID: two pattern declarations with the same name in one &&.
static boolean invalidAnd(Object left, Object right) {
    return left instanceof String item && right instanceof String item;
}
~~~

The right side of `&&` lies on the path where `item` from the left side has matched; declaring `item` again clashes with the variable already in scope, so compilation fails.

**Fix using different names:**

~~~java
static boolean validAnd(Object left, Object right) {
    return left instanceof String leftText
            && right instanceof String rightText
            && leftText.equals(rightText);
}
~~~

With `&&`, both `leftText` and `rightText` are validly usable after each preceding condition matches.

## 6. `||`: Two Different Conditions Do Not Mean Two Independent Pattern Variables

A subtle mistake:

~~~java
// INVALID: cannot declare the same name on both sides of ||.
static boolean invalidOr(Object a, Object b) {
    return a instanceof String value || b instanceof String value;
}
~~~

Even though `a` and `b` are two objects and `||` only needs one side true, Java **forbids two pattern declarations with the same name in the two operands of the same `||` expression**. This is an explicit conflict rule in the specification; even without using `value` in a subsequent body, the declaration itself is invalid.

Unlike two independent `if` statements, both sides of `||` sit **inside one unified expression**. When the result is `true`, there is no way to guarantee which of those patterns initialized the variable. Thus there is no single shared `value` for the whole branch.

**Simplest fix when only a check is needed:**

~~~java
static boolean eitherString(Object a, Object b) {
    return a instanceof String || b instanceof String;
}
~~~

**If both values need to be used according to their own roles**, split into two `if` branches:

~~~java
static String firstString(Object a, Object b) {
    if (a instanceof String text) {
        return text;
    }
    if (b instanceof String text) {
        return text;
    }
    return "";
}
~~~

Both `text` patterns here are independent, and each branch's `return` uses only the variable that matched. This is valid and easier to reason about than trying to merge two same-named declarations into `||`.

### 6.1. Do not use the LHS pattern variable on the RHS of `||`

~~~java
// INVALID:
static boolean invalidOrAccess(Object input) {
    return input instanceof String text || text.isBlank();
}
~~~

The RHS of `||` runs only when the LHS condition is **`false`** — precisely when the `String text` pattern **did not match**. Therefore `text` is not in scope to be read there.

When you want to check an additional condition on a matched string, use `&&`:

~~~java
static boolean isShortText(Object input) {
    return input instanceof String text && text.length() < 5;
}
~~~

And if you simply need to express two alternative conditions, separate the conditions and use each value inside a branch guaranteed to have matched.

## 7. Negation `!`, Guard Clauses, and Extended Scope

Pattern variable scope does not necessarily end immediately at the closing `}` of an `if`. For example:

~~~java
static String upper(Object input) {
    if (!(input instanceof String text)) {
        return "not-text";
    }
    return text.toUpperCase(java.util.Locale.ROOT);
}
~~~

If `!(input instanceof String text)` is true, the method executes `return` immediately. Thus **every execution path reaching the statement after `if`** is a path where matching `String text` succeeded. Java allows using `text` for the remainder of the appropriate scope.

### 7.1. Conflict caused by thinking the variable went out of scope

~~~java
// INVALID: text is still in scope after the guard.
static String invalidGuard(Object input) {
    if (!(input instanceof String text)) {
        throw new IllegalArgumentException("Must be text");
    }
    String text = "new"; // Duplicate redeclaration.
    return text;
}
~~~

This error differs from two independent `if` statements. Because the failure branch **cannot complete normally** (`throw`), `text` is considered matched at the statement immediately after `if`. Its name remains active, so you cannot declare another local `text` here.

**Fix:** reuse `text`; if an intermediate processing variable is needed, use a different name:

~~~java
static String validGuard(Object input) {
    if (!(input instanceof String text)) {
        throw new IllegalArgumentException("Must be text");
    }
    String normalized = text.strip();
    return normalized;
}
~~~

### 7.2. Contrast with an `if` that has two normal paths

~~~java
static String reuseAfterIf(Object input) {
    if (input instanceof String name) {
        System.out.println("Matched: " + name);
    }
    String name = "after-if"; // Valid.
    return name;
}
~~~

The line `String name = "after-if"` is valid because the path when `input` **is not a `String`** still reaches the end of the `if`. The compiler cannot conclude pattern variable `name` matched on all paths after `if`, so this pattern variable is not brought into scope after `if`.

**Lesson:** Between `invalidGuard` and `reuseAfterIf`, the key difference is **control flow**, not the number of curly braces.

## 8. Runnable Program: Same Name in Independent Branches

Save the following code verbatim into **`PatternNameBranchesDemo.java`**. The example uses only official syntax from Java 16 and compiles with `--release 17`.

~~~java
import java.util.List;
import java.util.Locale;

public final class PatternNameBranchesDemo {
    static String classify(Object input) {
        if (input instanceof String value) {
            return "String:" + value.length();
        } else if (input instanceof Integer value) {
            return "Integer:" + (value * 2);
        } else if (input instanceof List<?> value) {
            return "List:" + value.size();
        }
        return "Other";
    }

    static String independent(Object first, Object second) {
        String result = "";
        if (first instanceof String item) {
            result += "left=" + item.toUpperCase(Locale.ROOT);
        }
        if (second instanceof Integer item) {
            result += " right=" + (item + 1);
        }
        return result.trim();
    }

    static String earlyExit(Object input) {
        if (!(input instanceof String text)) {
            return "not-text";
        }
        return "text=" + text.toUpperCase(Locale.ROOT);
    }

    static String chained(Object input) {
        if (input instanceof String text && !text.isBlank()) {
            return "nonempty=" + text;
        }
        return "blank-or-not-string";
    }

    static String scopeEnds(Object input) {
        if (input instanceof String name) {
            System.out.println("Matched: " + name);
        }
        String name = "after-if";
        return name;
    }

    public static void main(String[] args) {
        System.out.println(classify("hello"));
        System.out.println(classify(7));
        System.out.println(classify(List.of("a", "b")));
        System.out.println(classify(2.5));
        System.out.println(independent("java", 4));
        System.out.println(earlyExit("ok"));
        System.out.println(earlyExit(10));
        System.out.println(chained("yes"));
        System.out.println(chained(""));
        System.out.println(scopeEnds("first"));
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 --release 17 PatternNameBranchesDemo.java
java PatternNameBranchesDemo
~~~

**Verified exact stdout:**

~~~text
String:5
Integer:14
List:2
Other
left=JAVA right=5
text=OK
not-text
nonempty=yes
blank-or-not-string
Matched: first
after-if
~~~

### 8.1. Explanation of Key Points

- `classify("hello")`: `String value` branch, computes `value.length() == 5`.
- `classify(7)`: `Integer value` branch, multiplies `7 * 2 == 14`.
- `classify(List.of("a", "b"))`: `List<?> value` branch, element count is `2`.
- `classify(2.5)`: matches none of the three, returns `Other`.
- `independent("java", 4)`: two different `if` checks both match, each having its **own** `item` variable, producing `left=JAVA right=5`. This proves a pattern variable name can be redeclared once **the previous scope has ended**.
- `earlyExit("ok")`: the non-string path was eliminated by `return`, so `text` can be used afterward. For `10`, returns `not-text`.
- `chained("yes")`: `&&` lets you use `text` on the RHS; non-empty string yields `nonempty=yes`.
- `chained("")`: pattern `String text` matches, yet `!text.isBlank()` is false, yielding `blank-or-not-string`.
- `scopeEnds("first")`: pattern `name` is only in the first branch; the new local variable `String name` after `if` does not conflict, returning `after-if`.

**Verified:** this entire file compiles with `javac --release 17` and prints the exact 11 lines above.

## 9. Java 21+: Same-Named Pattern Variables in `switch` Branches

This section is a **modern extension, not required for Java 17**. Pattern matching for `switch` became an official feature in **Java 21 (JEP 441)**; the `case String item` and `when` syntax below runs with `--release 21`, without needing `--enable-preview`.

Separate **switch rules** can declare pattern variables with the same name, because each variable is scoped to the guard and branch of **that case alone**:

~~~java
public final class PatternSwitchBranchesDemo {
    static String label(Object input) {
        return switch (input) {
            case String item when !item.isBlank() -> "Text:" + item.length();
            case String item -> "Blank";
            case Integer item -> "Integer:" + item;
            case null -> "Null";
            default -> "Other";
        };
    }

    public static void main(String[] args) {
        System.out.println(label("Java"));
        System.out.println(label(""));
        System.out.println(label(8));
        System.out.println(label(null));
        System.out.println(label(1.5));
    }
}
~~~

Compile and run on **JDK 21 or newer**:

~~~bash
javac -encoding UTF-8 --release 21 PatternSwitchBranchesDemo.java
java PatternSwitchBranchesDemo
~~~

**Verified stdout:**

~~~text
Text:4
Blank
Integer:8
Null
Other
~~~

Explanation:

- `case String item when !item.isBlank()`: `item` is valid inside **`when`** and the expression after `->`. For `"Java"`, prints `Text:4`.
- `case String item ->`: declares a **different variable**, even though also named `item`. The empty-string case is handled here.
- `case Integer item ->`: declares variable `item` of type `Integer` for a separate case.
- `case null` and `default` cannot use `item` from earlier cases.

**Do not confuse with Java 17:** `case String item` is not yet standardized `switch` syntax in Java 17. If your project uses Java 17, use an `if/else if` chain with `instanceof` as in section 8.

**Do not misuse same-name cases:** If a case label is **dominated** by an earlier general pattern, it is still an error even with a different name. For instance, `case CharSequence text` before `case String text` is invalid, because every `String` is already caught by `CharSequence`. For statement-group `case ...:` syntax, there are also rules preventing fall-through into a pattern branch whose variable is uninitialized; to keep things clear, the example here uses **arrow rules `->`**.

## 10. Quick Distinction Table Across Scenarios

| Scenario | Can use the same name? | Why? |
| --- | --- | --- |
| `if (o instanceof String s) ... else if (o instanceof Integer s) ...` | **Yes** | The two matched branches have non-overlapping pattern variable scopes |
| Two consecutive `if`s, each with `instanceof ... s` and both able to complete normally | **Yes** | The first `s` is not in scope at the second `if` |
| Declaring local `String s` in the `else` branch of `if (o instanceof String s)` | **Yes** | Pattern `s` is not active in that `else` branch |
| After `if (o instanceof String s) { ... }`, declaring local `String s` | **Yes**, when no other rule extends scope | The match is not guaranteed true afterward |
| Outer local `String s` already exists, then `if (o instanceof String s)` | **No** | Pattern conflicts with local already in scope |
| Inside `if (o instanceof String s)` declaring another local `String s` | **No** | Pattern's scope covers the branch |
| `a instanceof String s && b instanceof String s` | **No** | Pattern `s` on LHS is in scope on RHS |
| `a instanceof String s || b instanceof String s` | **No** | `||` forbids both operands from introducing same-named patterns |
| `a instanceof String s && !s.isEmpty()` | **Yes** | RHS runs only after `s` has matched |
| After `if (!(o instanceof String s)) return;`, declaring local `String s` | **No** | `s` definitely matched and remains in scope |
| Java 21+: `case String s -> ...` and `case Integer s -> ...` | **Yes** | Two independent switch rules |
| Pattern `s` shadowing field `this.s` | **Possible** | A pattern variable can shadow a field, not a local in scope |

This table describes **scenarios assuming valid structure as shown in each row**; every program must still satisfy type checking and other Java validity rules.

## 11. Step-by-Step Process for Identifying Name Conflicts When Reading Code

When code writes `instanceof Type name` or `case Type name` twice, check in order:

1. **Identify the Java version.** Use official `instanceof` patterns from Java 16+; official `switch` patterns from Java 21+. Do not treat historical preview syntax as current API.
2. **Identify the pattern-declaring expression** and the control-flow path where it definitely matched. For direct `instanceof`, that is the `true` path; with `!`, it is reversed.
3. **Check whether the point in question lies inside the earlier declaration's scope**: `then` branch, RHS of `&&`, after a `return/throw` guard, or the corresponding case rule.
4. **Check whether a local variable/parameter with the same name already exists.** If one is in scope, do not declare a pattern with the same name.
5. **Check for intrinsic conflicts inside a single `&&`, `||`, or `?:` expression.** Do not assume "both sides are mutually exclusive" is enough; the spec explicitly forbids same-named patterns introduced by both operands.
6. **If two branches are truly independent**, the same name can be used, though consider descriptive names to reduce confusion during maintenance.
7. **Do not try to use a pattern variable out of scope**; if data must travel farther, create a result variable with a clear type and definite assignment across all paths.

In particular, **a closing brace does not always mark the end of a pattern's scope**. Guard clauses with `return`/`throw` can extend that scope into subsequent statements.

## 12. Common Mistakes and How to Fix Them

### Mistake A — Using a pattern variable in the wrong `else` branch

~~~java
// INVALID:
if (input instanceof String text) {
    System.out.println(text.length());
} else {
    System.out.println(text); // No text from the pattern here.
}
~~~

**Fix:** use `text` only in the branch guaranteed to match; in `else`, process the original `input` or create another variable.

### Mistake B — Treating an `if` pattern like a local variable lasting to the end of the method

~~~java
// INVALID:
if (input instanceof String text) {
    System.out.println(text.length());
}
System.out.println(text); // Reachable when unmatched.
~~~

**Fix:** place logic needing `text` inside the matched branch or use a guard clause to eliminate the unmatched path before using `text` afterward.

### Mistake C — Declaring duplicate variable names inside one `&&`

~~~java
// INVALID:
if (a instanceof String s && b instanceof String s) {
    System.out.println(s);
}
~~~

**Fix:** use two names `leftString`, `rightString` and access each variable on its valid path.

### Mistake D — Repeating a name in `||` expecting Java to pick one variable

~~~java
// INVALID:
if (a instanceof String s || b instanceof String s) {
    System.out.println("At least one String");
}
~~~

Both same-named patterns in the expression are rejected even if `s` is never referenced in the body. **Fix:** check only the types if no variable is needed, or split into two independent `if` statements.

### Mistake E — Placing a same-named local variable right after a `throw` guard

~~~java
// INVALID:
if (!(input instanceof String text)) {
    throw new IllegalArgumentException();
}
String text = "fallback"; // Collides with pattern still in scope.
~~~

**Fix:** use the matched `text` or rename to `fallback` / `normalized`.

### Mistake F — Confusing local conflicts with field shadowing

~~~java
class Example {
    String code = "field";

    void run(Object input) {
        if (input instanceof String code) {
            System.out.println(code);      // Pattern variable.
            System.out.println(this.code); // Field.
        }
    }
}
~~~

This snippet is **valid**; if `code` were a **local** in the method instead of a field, the outcome would differ. **Design fix:** name the pattern `matchedCode` if reusing the name makes the code harder for readers to follow.

### Mistake G — Using Java 21 `switch` patterns on a Java 17 configuration

~~~java
// Java 21+ only, NOT Java 17:
return switch (input) {
    case String s -> s.length();
    default -> 0;
};
~~~

**Fix:** use `if (input instanceof String s)` on Java 17, or compile targeting Java 21+ once the entire stack supports it. Do not rely on old preview flags.

## 13. Exercises and Solutions

### Exercise 1 — Determine scope

Given an illustrative snippet inside a method:

~~~java
if (left instanceof String v) {
    System.out.println(v.length());
}
if (right instanceof Integer v) {
    System.out.println(v + 1);
}
~~~

**Question:** Is there an error declaring `v` twice? Why?

**Answer:** **No**, in this structure the two `if` statements are independent and the first statement's pattern variable `v` is not in scope at the second statement. Each branch accesses only the variable from its own match.

### Exercise 2 — Fix a name conflict in `&&`

The following does not compile:

~~~java
if (left instanceof String value && right instanceof String value) {
    System.out.println(value);
}
~~~

Fix it to print the sum of the two string lengths when both are `String`.

**Answer:**

~~~java
if (left instanceof String leftText
        && right instanceof String rightText) {
    System.out.println(leftText.length() + rightText.length());
}
~~~

The two patterns have different names; the RHS and `if` body run only when the preceding match succeeded.

### Exercise 3 — Choose the right scope with a guard clause

~~~java
static int count(Object input) {
    if (!(input instanceof String text)) {
        return -1;
    }
    return text.length();
}
~~~

**Question:** Is the last line valid? Can `String text = "new";` be added right before the last line?

**Answer:** The last line is **valid**. You cannot declare a duplicate `String text` there: every path reaching the end of the method has passed the successful match, and pattern `text` is still in scope.

### Exercise 4 — Reasoning about `||`

You want to return the first `String` out of two `Object`s if one is a `String`, or return `"<none>"` if neither is. Avoid using two same-named patterns in a single `||`.

**Answer:**

~~~java
static String firstText(Object a, Object b) {
    if (a instanceof String text) {
        return text;
    }
    if (b instanceof String text) {
        return text;
    }
    return "<none>";
}
~~~

Each `text` belongs only to the scope of its separate branch. When `a` is not a `String`, matching `b` happens independently. No variable is used before matching.

## 14. Summary of Key Takeaways

- **Flow scoping** determines a pattern variable's scope based on whether the match **definitely succeeded** along the current path.
- In **`if / else if`** and **consecutive independent `if` statements**, the same pattern variable name can be declared when scopes do not overlap.
- Do not declare a pattern variable with the same name as a **local variable or parameter already in scope**, nor declare a local matching the pattern inside a branch where the pattern is active.
- `&&` lets you **use** the LHS variable on the RHS after matching, but does not allow two conflicting same-named patterns.
- `||` **forbids** both operands from introducing same-named patterns; nor does a true condition guarantee which side initialized a variable for use in the body.
- Negation `!` and **early return/throw** can keep a pattern variable **in scope after `if`**.
- With Java **21+**, pattern variables in **independent case rules** of `switch` can use the same name; watch out for `when`, case scope, and dominance rules.
- Always prefer clear names and simple code; reuse the same name only when it genuinely makes the logic clearer.

**Official specification sources:**
- [Java Language Specification SE 17 — `6.3, Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.3): "definitely matched" rules, `&&`, `||`, `if`, and pattern variable scope.
- [Java Language Specification SE 17 — `6.4, Shadowing](https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.4): distinguishing local name conflicts from field shadowing.
- [OpenJDK JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394): official `instanceof` pattern feature since Java 16.
- [Oracle Java SE 21 — Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): pattern scope in `case` branches, `when`, and Java 21 rules.
- [OpenJDK JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): official release of pattern `switch` in Java 21.
