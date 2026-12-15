# Reassignable Pattern Variables: Official Rules of Modern Java

## 1. Key Conclusion and Version Milestone

In **pattern matching for `instanceof`** syntax, Java lets you simultaneously check a type and declare a **pattern variable**:

```java
if (input instanceof String text) {
    System.out.println(text.length());
}
```

This example is a **snippet inside a method** with an `input` variable of an appropriate type, such as `Object input`. When the check succeeds, `text` has **static type `String`** and references the tested object.

Key point to remember in modern Java: **a pattern variable is not `final` by default, so it can be reassigned a type-compatible value wherever it is in scope**. The following example is valid:

```java
if (input instanceof String text) {
    text = text.strip();             // Valid on Java 16+.
    System.out.println(text);
}
```

**History to distinguish:** `instanceof` type patterns were introduced as a **preview in Java 14** (JEP 305), went through Java 15 preview, and became an **official language feature in Java 16** (JEP 394). **JEP 394 removed the restriction making pattern variables implicitly `final`** from those preview versions. That old restriction **is no longer a rule to follow** when writing Java 17, 21, 25, or newer JDKs supporting the corresponding specification.

This lesson uses only **stable Java 17+ syntax**, compiled with `javac --release 17`. No `--enable-preview` is needed; outdated preview idioms or APIs are not used.

After this lesson, you will be able to distinguish:

- **Reassigning a pattern variable** vs. **mutating the referenced object**.
- Being **not implicitly `final`** vs. explicitly declaring `final`.
- **Control-flow-based scope (*flow scoping*)** vs. permission to assign a value when the variable is in scope.
- **Statically typed reference** vs. runtime object: reassignment is still type-checked by Java.
- **Effectively final** when capturing a pattern variable in a lambda or local class.
- Valid reassignment examples and common compile errors.

## 2. What Is a Pattern Variable and When Is It Initialized?

Basic form:

```java
expression instanceof ReferenceType variableName
```

With `Object value = "Java";`, the expression `value instanceof String text` does three things: checks whether the runtime object conforms to `String`; returns a `boolean` value; and when **the match succeeds**, initializes pattern variable `text` with a reference to the matched object.

**Component breakdown:**

| Component | Role |
| --- | --- |
| `value` | Input expression whose type is checked |
| `instanceof` | Runtime check and pattern-matching operator |
| `String` | Reference type being tested (*pattern type*) |
| `text` | New pattern variable, with static type `String` when matched |
| `if (...) { ... }` | Control structure ensuring the true branch runs only when the pattern matches |

`null` does not match an ordinary reference type pattern: when `value == null`, `value instanceof String text` returns `false`; `text` cannot be used on that path. The pattern variable is **initialized by pattern matching**, with no need to write `String text = ...`. Per the JLS, it is not an uninitialized variable arbitrarily readable anywhere.

**Before using patterns:**

```java
if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length());
}
```

**Using patterns in modern Java:**

```java
if (value instanceof String text) {
    System.out.println(text.length());
}
```

The second form eliminates the manual cast, avoids repeating variable names, and lets the compiler manage the proper type. Both examples in this section are **embedded snippets**, not standalone programs.

## 3. Valid Reassignment: Operating on the Variable, Not the Pattern

Consider:

```java
Object obj = "  Java  ";
if (obj instanceof String text) {
    String before = text;
    text = text.strip();
    System.out.println(before);
    System.out.println(text);
}
```

The two print statements output `"  Java  "` and `"Java"` respectively (preserving spaces in the output). When the pattern matches, the compiler determines `text` has type `String`. Then:

1. `String before = text;` saves the reference before reassignment.
2. `text.strip()` returns a `String` value with leading and trailing whitespace removed.
3. `text = ...` assigns **a new reference** to the local variable `text` itself, following normal variable assignment rules.
4. `before` and `obj` **are not reassigned** by `text = ...`.
5. Throughout the rest of its valid scope, `text` still **has static type `String`**; assignment does not turn a pattern variable into a dynamically typed variable.

Matching a pattern **does not lock the initial reference**. Nor should you think reassignment "re-runs" the `instanceof` condition or changes the boolean outcome already used to pick the branch. The condition is evaluated when execution passes through it; the assignment afterward simply changes the variable's value.

### 3.1. The new value must be compatible with the pattern's declared type

```java
Object obj = "hello";

if (obj instanceof CharSequence chars) {
    chars = new StringBuilder("updated");  // Valid: implements CharSequence.
    System.out.println(chars.length());
}
```

This form can assign a `StringBuilder` because `chars` has static type `CharSequence`. However, with:

```java
// DOES NOT COMPILE — String does not accept Integer.
if (obj instanceof String text) {
    text = Integer.valueOf(5);
}
```

The compiler reports a type compatibility error. **Being reassignable** does not mean any object can be placed into the pattern variable. Normal local-variable type-checking rules still apply.

### 3.2. `null` can be assigned, with no safety guarantee on subsequent use

```java
Object obj = "ok";

if (obj instanceof String text) {
    text = null;                 // Valid: String is a reference type.
    // System.out.println(text.length()); // NPE if uncommented.
}
```

At the start of the branch, matching `String` guarantees `text` is non-null. After `text = null`, **the variable now holds `null`**; calling `text.length()` throws `NullPointerException` if executed. The compiler **does not re-run pattern matching** to prevent this error. Therefore, avoid carelessly reassigning potentially null values if later code assumes non-null.

### 3.3. Reassigning a variable does not mean modifying data inside the object

With the same variable name, there are two completely different operations:

- **Mutating the object**: `buffer.append("-x")` modifies the state of the `StringBuilder` currently referenced.
- **Changing the reference**: `buffer = new StringBuilder("fresh")` makes `buffer` point to another object; the old object does not disappear or change due to this assignment.

For `String`, operations such as `strip()` return a new String value rather than modifying the existing String's contents. When learning pattern variable rules, always distinguish **the local variable** from **the object**.

## 4. Complete Program: Reassigning Pattern Variables Across Contexts

**File `PatternReassignmentDemo.java` — Java 17+:**

```java
import java.util.Locale;
import java.util.function.Supplier;

public class PatternReassignmentDemo {
    static String normalize(Object input) {
        if (input instanceof String text) {
            String before = text;
            text = text.strip();
            System.out.println("before=[" + before + "]");
            System.out.println("after=[" + text + "]");
            text = text.toUpperCase(Locale.ROOT);
            return "result=" + text + "; length=" + text.length();
        }
        return "not a String";
    }

    static int guardedLength(Object input) {
        if (!(input instanceof String text)) {
            return -1;
        }
        text = text.strip();
        return text.length();
    }

    static String validLabel(Object input) {
        if (input instanceof String text && !text.isBlank()) {
            text = text.strip();
            return "valid=" + text;
        }
        return "invalid";
    }

    static String withLambda(Object input) {
        if (input instanceof String text) {
            String normalized = text.strip();
            Supplier<String> task =
                    () -> normalized.toUpperCase(Locale.ROOT);
            return task.get();
        }
        return "skip";
    }

    static String finalPattern(Object input) {
        if (input instanceof final String text) {
            return "final=" + text.length();
        }
        return "none";
    }

    public static void main(String[] args) {
        Object input = "  Java  ";
        System.out.println(normalize(input));
        System.out.println("input=[" + input + "]");
        System.out.println(normalize(15));
        System.out.println("guard=" + guardedLength(" A "));
        System.out.println("guard=" + guardedLength(null));
        System.out.println(validLabel("  Core "));
        System.out.println(validLabel(" "));
        System.out.println("lambda=" + withLambda(" hi "));
        System.out.println(finalPattern("ok"));
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 PatternReassignmentDemo.java
java PatternReassignmentDemo
```

**Exact stdout:**

```text
before=[  Java  ]
after=[Java]
result=JAVA; length=4
input=[  Java  ]
not a String
guard=1
guard=-1
valid=Core
invalid
lambda=HI
final=2
```

**Analysis:**

- `normalize("  Java  ")` shows pattern variable `text` **reassigned twice**: first `strip()`, then `toUpperCase(Locale.ROOT)`. Every assignment produces a `String`, so it is valid. `before` and outer `input` remain unchanged.
- `normalize(15)` does not match String and returns `"not a String"`; `text` from the true branch does not exist on this path.
- `guardedLength(...)` uses the negated branch `!(input instanceof String text)` to filter out non-String data. Continuing past `if`, the compiler knows the match occurred, so `text` is both in scope and reassignable.
- `validLabel(...)` illustrates `&&`: `text.isBlank()` is evaluated only after `instanceof` succeeds. Inside the true body, reassigning `text` to normalize it is valid.
- `withLambda(...)` uses **a separate variable `normalized`** as input to the lambda, keeping the captured variable *effectively final*. Section 7 explains why this is safer than reassigning a variable captured by a lambda.
- `finalPattern(...)` proves that `instanceof final String text` syntax can be used to **disallow reassignment** when desired.

## 5. Complete Example: Reassigning the Reference vs. Mutating the Object

**File `PatternReferenceDemo.java` — Java 17+:**

```java
public class PatternReferenceDemo {
    static void demonstrate(Object input) {
        if (input instanceof StringBuilder buffer) {
            buffer.append("-x");
            System.out.println("first=" + buffer);

            buffer = new StringBuilder("fresh");
            buffer.append("-y");
            System.out.println("rebound=" + buffer);
        }
        System.out.println("original=" + input);
    }

    public static void main(String[] args) {
        demonstrate(new StringBuilder("seed"));
    }
}
```

```bash
javac --release 17 -encoding UTF-8 PatternReferenceDemo.java
java PatternReferenceDemo
```

**Exact stdout:**

```text
first=seed-x
rebound=fresh-y
original=seed-x
```

- `buffer.append("-x")` mutates the **original StringBuilder**. `input` and `buffer` referenced the same object at that point, so `input` later sees `seed-x`.
- `buffer = new StringBuilder("fresh")` changes the **pattern variable's** value to a different object. It does not affect the reference held in `input`.
- `buffer.append("-y")` mutates only the new object. Thus `buffer` prints `fresh-y`, while `input` still prints `seed-x`.

This example shows that the rule "pattern variables can be reassigned" is about **the variable**, not directly about immutability of the matched object. Even if the variable is declared `final`, a mutable object's state can still change via methods; `final` only forbids reassigning that variable's **reference**.

## 6. Flow Scoping: Conditions for Reassignment Are Not Just Type Correctness

A pattern variable is meaningful only in regions where the compiler proves pattern matching **has succeeded**. This is **flow scoping**: scope depends on boolean conditions and control flow, not merely `{...}` braces.

### 6.1. Inside a successfully matched `if`

```java
if (obj instanceof String text) {
    text = text.strip();       // Valid.
    System.out.println(text);
} else {
    // Cannot assign or read text here: pattern may not have matched.
}
// Cannot read or assign text here if the if can follow the false branch.
```

This is a **snippet** requiring `obj` inside a method. `text` exists in the true branch, but not after the `if` if execution can pass through both true and false. Reassignment **does not extend scope**.

### 6.2. After a negated guard clause

```java
static String tidy(Object obj) {
    if (!(obj instanceof String text)) {
        return "not-text";
    }
    text = text.strip();       // Valid: this path must have matched.
    return text;
}
```

When reaching `text = ...`, the unmatched branch already returned. Thus the pattern variable is brought into scope afterward. This guard pattern often helps avoid multiple nested `if` levels.

If the negated branch only logs and continues, the match **is not guaranteed** afterward; the compiler forbids using `text` there.

### 6.3. The `&&` operator: variable is already matched on the RHS

```java
if (obj instanceof String text && text.length() > 0) {
    text = text.strip();       // Valid inside body.
    System.out.println(text);
}
```

The `&&` operator **short-circuits**: the RHS runs only when the LHS is `true`. Hence `text.length()` is valid. Syntactically, in Java 17+ you can even reassign right inside the RHS:

```java
// VALID, but hard to read due to side effect in condition.
if (obj instanceof String text &&
        (text = text.strip()).length() > 0) {
    System.out.println(text);
}
```

This style is valid in **Java 17**, yet **not recommended by default**. For maintainability, put normalization as a clear statement inside the `if` body or use a named helper. If the condition genuinely must check the string **after normalization**, place the check where it reflects the intent cleanly:

```java
if (obj instanceof String text) {
    String normalized = text.strip();
    if (!normalized.isEmpty()) {
        System.out.println(normalized);
    }
}
```

Avoid combining too many assignments and boolean operators in a way that forces reviewers to trace side effects.

### 6.4. The `||` operator: the variable is not always available

```java
// DOES NOT COMPILE.
if (obj instanceof String text || text.length() > 0) {
    System.out.println("test");
}
```

The RHS of `||` runs **when the LHS is false**, so the compiler cannot guarantee `text` matched. You cannot read **or assign** `text` along a path where it is out of scope.

The inverse example with negation can be valid:

```java
if (!(obj instanceof String text) || text.isBlank()) {
    System.out.println("invalid");
}
```

Here, when the RHS of `||` runs, the negated LHS must have been false; meaning `instanceof String text` matched successfully. Even so, writing an explicit guard is often easier to follow.

### 6.5. Scope is not "extended" by an assignment

```java
// DOES NOT COMPILE.
if (obj instanceof String text) {
    text = text.strip();
}
return text; // Variable is not in scope here.
```

Even though `text` was assigned in the true branch, the false path can still reach `return`. Pattern variable scoping **does not depend on** whether you assign to it once or many times; it depends on pattern matching being proven on **every path reaching the point of use**.

## 7. `final` and *Effectively Final*: Two Distinct Constraints

### 7.1. Pattern variables are not `final` by default, yet can be declared explicitly `final`

Valid modern syntax:

```java
if (obj instanceof final String text) {
    System.out.println(text.strip());
    // text = "new";  // Error: variable text was declared final.
}
```

If the `final` keyword is present, any reassignment to `text` after the pattern initializes it is a compile error, even assigning another `String`. This **does not contradict** JEP 394: JEP 394 removed **implicit** `final`, without forbidding programmers from **explicitly declaring** `final`.

| Syntax | Reassignable within valid scope? | Why |
| --- | --- | --- |
| `obj instanceof String text` | **Yes** | Pattern variable is not final by default |
| `obj instanceof final String text` | **No** | Explicitly declared `final` |
| `obj instanceof CharSequence text` | **Yes**, with `CharSequence`-compatible value | Variable's type is `CharSequence` |
| `obj instanceof String text` then `text = Integer.valueOf(1)` | **No** | Type incompatibility `Integer` → `String` |
| Reassigned pattern variable used outside scope | **No** | Referencing the pattern variable is no longer allowed |
| Reassigned pattern variable later captured by lambda | **No**, if not *effectively final* | Capture rule for local variables |

### 7.2. *Effectively final* when captured in a lambda

A local variable or pattern variable used by a lambda from an enclosing scope must be **`final` or *effectively final***. *Effectively final* means that even without writing `final`, the variable is never reassigned under language rules.

**Valid example**:

```java
if (obj instanceof String text) {
    java.util.function.Supplier<String> task =
            () -> text.toUpperCase(java.util.Locale.ROOT);
    System.out.println(task.get());
}
```

`text` is not reassigned, so it can be captured. **Invalid example**:

```java
// DOES NOT COMPILE.
if (obj instanceof String text) {
    text = text.strip();
    java.util.function.Supplier<String> task =
            () -> text.toUpperCase();
}
```

The compiler reports an error equivalent to `local variables referenced from a lambda expression must be final or effectively final`. Even though reassignment occurred **before creating the lambda**, `text` lost its effectively final status. There is no rule saying "the assignment already finished so the lambda may capture it."

**Clear fix:**

```java
if (obj instanceof String text) {
    String normalized = text.strip();
    java.util.function.Supplier<String> task =
            () -> normalized.toUpperCase(java.util.Locale.ROOT);
    System.out.println(task.get());
}
```

`normalized` is initialized once and never reassigned, so it is eligible for capture. Or declare `final String normalized = text.strip();` to express intent.

The same rule applies when a local or anonymous class references a local variable from an enclosing scope. **Reassigning a pattern variable is valid in itself**, yet it can render **another usage** of that variable invalid.

## 8. Pattern Variables Receive a Fixed Static Type; Do Not Confuse with the Runtime Object

Although a pattern variable can receive a new reference, its **declared type does not change**. For example:

```java
Object input = "abc";

if (input instanceof CharSequence chars) {
    chars = new StringBuilder("xyz");
    System.out.println(chars.length()); // Valid because CharSequence has length().
    // chars.strip(); // DOES NOT COMPILE: CharSequence does not have strip().
}
```

`chars` always has static type `CharSequence`, even though the initial object was `String` and the new object is `StringBuilder`. Java checks methods based on the static type; calling implementation-specific methods requires an appropriate typed construct.

**`input` and `chars` are two different variables.** Changing `chars` does not change `input`, unless you explicitly assign to `input` or use a mutable object through a shared reference as in the `StringBuilder` example.

Reassignment does not automatically create an instance of a new runtime type; it only **stores a reference to an existing object or one you just created**. In applications, avoid overusing one name for too many intermediate states; doing so erodes the readability benefits of pattern matching.

## 9. When to Reassign vs. When to Use a New Variable?

**Consider reassigning** when there is a single concept throughout (e.g., stripping whitespace from `text`), the original value is not needed in the rest of the branch, and no lambda or inner class captures the pattern variable:

```java
if (obj instanceof String text) {
    text = text.strip();
    return text.isEmpty() ? "(empty)" : text;
}
```

This is an **illustrative snippet inside a method returning `String`**; `obj` is suitably declared.

**Create a new variable** when you need to compare before/after, multiple transformation steps could be hard to trace, you need to preserve the source value, or you must guarantee *effectively final* for a lambda:

```java
if (obj instanceof String text) {
    String normalized = text.strip();
    String upper = normalized.toUpperCase(java.util.Locale.ROOT);
    System.out.println("before=" + text);
    System.out.println("after=" + upper);
}
```

**Declare `final` explicitly** if project conventions emphasize non-reassignment of references or the logic block is long and you want the compiler to catch any reference change:

```java
if (obj instanceof final String text) {
    System.out.println(text.strip());
}
```

Whichever option you pick, remember that **the variable type alone does not dictate full business immutability**. With `StringBuilder`, `List`, or mutable objects, `final` protects only **the variable's reference**, not the object's state.

## 10. Common Mistakes and Fixes

### 10.1. Confusing rules from the Java 14 preview era

Some old preview articles stated that pattern variables are **implicitly `final`** and cannot be reassigned. This is no longer true under **JEP 394 / Java 16+**. When a project uses Java 17+, writing `text = text.strip()` is valid within scope. Present only the **finalized** behavior, without carrying over obsolete preview restrictions.

### 10.2. Assigning an incompatible type

```java
// INVALID, does not compile.
if (obj instanceof String text) {
    text = 123;
}
```

The pattern variable has static type `String`. An `int` literal cannot be assigned as a `String`. Fix with an expression returning String such as `Integer.toString(123)` if that is the business goal.

### 10.3. Assigning outside the match scope

```java
// INVALID, does not compile.
if (obj instanceof String text) {
    System.out.println(text);
}
text = "after";
```

When the condition is false, the variable does not exist on the path after `if`. Fix by keeping the assignment inside the true match branch or declaring a new outer variable and assigning in appropriate branches.

### 10.4. Confusing `&&` with `||`

```java
// INVALID, does not compile.
if (obj instanceof String text || text.isEmpty()) {
    System.out.println("invalid");
}
```

`||` does not guarantee the pattern matched before using the variable on the RHS. Fix with clear logic:

```java
if (obj instanceof String text && text.isEmpty()) {
    System.out.println("empty string");
}
```

Or if you want to handle both "not a String" and "empty String", use a proper negated guard.

### 10.5. Reassigning a variable declared `final`

```java
// INVALID, does not compile.
if (obj instanceof final String text) {
    text = text.strip();
}
```

Fix with another name like `String normalized = text.strip();` or remove `final` if reassignment is genuinely needed.

### 10.6. Reassigning and then capturing in a lambda

```java
// INVALID, does not compile.
if (obj instanceof String text) {
    text = text.strip();
    Runnable task = () -> System.out.println(text);
}
```

For a lambda to use the normalized value, assign it to a separate variable **that is not reassigned** and capture that variable.

### 10.7. Assigning `null` and assuming the pattern protects all subsequent calls

The pattern guarantees that when matching succeeds, the value has the right type and is non-null. Afterward you can still assign `null` (if not `final`); subsequent method calls need to re-verify non-null assumptions. Do not treat type patterns as tracking all future reference state.

### 10.8. Same name as another local variable already in scope

```java
// INVALID, does not compile.
String text = "outer";
if (obj instanceof String text) {
    System.out.println(text);
}
```

This is a **duplicate name declaration in scope** error, distinct from reassigning an existing variable. Fix with a different pattern variable name (`matchedText`) or reorganize scopes.

### 10.9. Confusing reassignment with mutating data

`buffer.append(...)` modifies the referenced object; `buffer = otherBuffer` changes which object the pattern variable points to. If multiple references point to a mutable object, a method call affects all observers. When code needs an independent snapshot, copy the data appropriately; do not rely solely on `final` or patterns.

## 11. Practice Exercises

1. **Valid reassignment:** write `Object value = "  Hello  ";`, use `if (value instanceof String text)` then `text = text.strip();`. Print both `text` and `value`. Explain why the two variables show different values.
2. **Trying with `final`:** change the pattern to `instanceof final String text`, keep the reassignment line; predict the compiler error message. Fix with `String normalized = text.strip();`.
3. **Wrong type:** in a `String text` pattern, try assigning `Integer.valueOf(12)`. Pick a valid conversion API if a string is actually needed.
4. **Flow scoping:** write an `if (obj instanceof String text)` branch, reassign inside; try using `text` after `if`. Explain why reassignment does not extend scope.
5. **Guard clause:** write a method returning the trimmed String's length, or `-1` for other types, using `if (!(obj instanceof String text)) return -1;` followed by `text = text.strip();`.
6. **Short-circuit:** try `obj instanceof String text && text.length() > 2` and `obj instanceof String text || text.length() > 2`. Explain why only one expression is valid.
7. **Lambda:** create a `Supplier<String>` from an unreassigned pattern variable, then add `text = ...` and observe the *effectively final* error. Fix using `normalized`.
8. **Reference vs. object:** use pattern `StringBuilder buffer`, call `append()`, then assign `buffer = new StringBuilder("new")`. Predict the output of the original `Object input` variable.
9. **Static type:** match `CharSequence chars` from a `String`, then assign `new StringBuilder("x")` to it. Explain why `chars.length()` is valid but `chars.strip()` is not.
10. **Updating legacy code:** find a snippet assuming all pattern variables are `final`. Present the current Java 16+ rule and criteria for choosing reassignment, a new variable, or explicit `final`.

**Suggested answers:** (1) `text` is reassigned while `value` is not; (2) `final` forbids reassignment; (3) must be compatible with `String`; (4) flow-based match scope does not change due to assignment; (5) early-exit negation proves the match for the remainder; (6) `&&` uses the variable when match is true; (7) lambdas require `final` or *effectively final* variables; (8) changing a reference differs from mutating an object; (9) static type `CharSequence` determines callable APIs; (10) JEP 394 removed implicit-final without removing type, scope, or capture checks.

## 12. Official Documentation

- **OpenJDK JEP 394 — Pattern Matching for `instanceof` (Java 16):** finalized rules, removing *implicitly final* for pattern variables: https://openjdk.org/jeps/394
- **Oracle Java 16 Language Changes:** confirms pattern matching for `instanceof` became permanent in Java 16 and pattern variables are no longer implicitly final: https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html
- **Oracle Java 17 — Pattern Matching for `instanceof`:** guide to type patterns, pattern variable scope in `if`, `&&`, `||`, and guards: https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html
- **JLS Java SE 25, `14.30 — Patterns:** pattern variables are local variables initialized when matching succeeds: https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.30
- **JLS Java SE 25, `6.3 — Scope of Pattern Variable Declarations:** control-flow-dependent scoping rules: https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3
- **JLS Java SE 25, `4.12.4 — `final` Variables:** difference between final and effectively final, meaning of reassigning references: https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.4
- **JLS Java SE 25, `15.27.2 — Lambda Body:** requirements for local variables captured by a lambda: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.2
- **OpenJDK JEP 305:** context that the feature was a preview in Java 14; use only for historical distinction, do not apply preview limits to modern code: https://openjdk.org/jeps/305

**Remember:** pattern matching **initializes** a pattern variable when the condition matches. Afterward, on Java 16+, that variable **can be reassigned** like a normal local variable, **provided** it remains in scope, the assignment is type-compatible, it is not declared `final`, and it does not violate *effectively final* requirements when captured. This rule makes code flexible, though using a separate variable name for a normalized value is often easier to read as logic grows.
