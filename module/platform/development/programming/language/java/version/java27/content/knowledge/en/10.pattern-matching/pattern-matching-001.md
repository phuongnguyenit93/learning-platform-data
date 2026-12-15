# Type Patterns with `instanceof` and Pattern Variable Scope in Java 27

When a variable is declared with a general type such as `Object`, `CharSequence`, or an interface, a program sometimes needs to handle it differently depending on the object's **actual runtime type**. A **type pattern** allows checking the type and declaring a narrowed-type variable within the same `instanceof` expression:

```java
static String describe(Object value) {
    if (value instanceof String text) {
        return "String with " + text.length() + " characters";
    }
    return "Not a String";
}
```

If `value` is actually a `String` and is non-`null`, the match succeeds; Java assigns that reference to the pattern variable `text` (of type `String`) and allows using `text` wherever the compiler knows for certain that the match has succeeded. No manual cast is needed.

This is stable syntax, fully supported in **Java 27**. The most important point is not merely writing `instanceof String text`, but understanding **flow-sensitive pattern variable scope** (*flow scoping*): there are places where `text` can be used, and places where using it causes a compilation error.

This lesson belongs to the **Pattern matching** chapter, focusing on Java SE 27 **type patterns** and the rules currently in effect.

## 1. What Is a Type Pattern?

A *type pattern* is a pattern that tests whether a value conforms to a specified type. When the pattern includes a variable name, a successful match declares and initializes a *pattern variable*.

Common syntax:

```java
expression instanceof TargetType variableName
```

The three components serve three roles:

| Component | Meaning | In `input instanceof String text` |
| --- | --- | --- |
| `expression` | The expression providing the value to test | `input` |
| `TargetType` | The type that the value must conform to | `String` |
| `variableName` | The pattern variable assigned the value on match | `text` |

Example:

```java
Object input = "Java 27";

if (input instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

Output:

```text
JAVA 27
```

Here:

1. `input` has a **declared type** of `Object`.
2. The actual value is a `String` object.
3. `instanceof String text` tests the type at runtime.
4. Because the check evaluates to true, `text` is initialized with the reference to that very object.
5. Inside the true branch, the compiler knows `text` has type `String` and can therefore call `toUpperCase()`.

The pattern variable does not create a copy of the object and does not change the runtime type of `input`. It simply gives us a reference with an appropriate static type after the check succeeds.

### 1.1. Distinguishing Type Testing from Type Patterns

`instanceof` still has its type-test-only form:

```java
boolean isString = input instanceof String;
```

The form above returns a `boolean` but **does not create a pattern variable**. The form below both tests the type and can bring a variable into scope when matched:

```java
if (input instanceof String text) {
    System.out.println(text.length());
}
```

Both forms remain valid. Use a type pattern when you need to work with the value after testing; use a plain type test when you only need a true/false answer.

### 1.2. `null` Does Not Match a Type Pattern on the Right-Hand Side of `instanceof`

```java
Object input = null;

System.out.println(input instanceof String);      // false
System.out.println(input instanceof String text); // false
```

With `instanceof` using a type pattern, a `null` reference returns `false` and does not initialize the pattern variable. Therefore:

```java
static int safeLength(Object input) {
    return input instanceof String text ? text.length() : 0;
}
```

There is no need to write `input != null` before `instanceof String text`. However, the fact that a pattern variable matched does not guarantee that **fields or elements inside the object** are all non-`null`.

### 1.3. Type Patterns Work with Inheritance and Interfaces

The pattern type can be a class, an interface, or another applicable reference type.

```java
static int characterCount(Object input) {
    if (input instanceof CharSequence chars) {
        return chars.length();
    }
    return 0;
}
```

Both `String` and `StringBuilder` implement `CharSequence`. If `input` holds one of those types, the pattern above can match and `chars` has static type `CharSequence`. Therefore, only methods defined on `CharSequence` should be called on `chars`, unless another narrowing check is performed.

## 2. "Pattern Variable Scope" Is a Control-Flow-Based Rule

For an ordinary local variable declared inside a block of code, scope is primarily determined by the declaration position and block boundaries. For a **pattern variable**, Java uses control-flow analysis at **compile time** to find where the pattern has *definitely matched*.

Read these two snippets:

```java
if (value instanceof String text) {
    System.out.println(text.length()); // Valid
}
```

```java
if (value instanceof String text) {
    System.out.println(text.length());
}
System.out.println(text.length()); // COMPILATION ERROR
```

In the second snippet, when the program reaches the `println` statement outside the `if`, `value` might not be a `String`. The compiler does not allow using `text` at a point where the pattern is not guaranteed to have been initialized.

**Fundamental rule:** Only use a pattern variable at points where the compiler can prove that the corresponding match succeeded along every path reaching that point.

Note that this is a **variable name scope** rule, not merely about whether the variable could hold `null`. When a pattern variable is not in scope, the program fails to compile, even if the developer believes the actual data will always be valid.

## 3. `if` and `if/else`: Scope in the True Branch

### 3.1. The `if` Branch Receives the Pattern Variable When the Match Succeeds

```java
static String normalize(Object input) {
    if (input instanceof String text) {
        return text.strip().toLowerCase();
    }
    return "";
}
```

Inside the `if` block, `text` is guaranteed to hold a `String` value, so `strip()` and `toLowerCase()` can be called.

### 3.2. The `else` Branch of a Direct `instanceof` Does Not Have the Pattern Variable

```java
if (input instanceof String text) {
    System.out.println("Length: " + text.length());
} else {
    System.out.println("Not a string");
    // System.out.println(text); // COMPILATION ERROR
}
```

The `else` branch runs when `input instanceof String text` is `false`. Since the pattern did not match, there is no basis to reference `text` here.

### 3.3. Negation `!` Reverses Which Branch Can Use the Variable

```java
if (!(input instanceof String text)) {
    System.out.println("Input is not a String");
} else {
    System.out.println(text.length()); // Valid
}
```

When the expression `!(input instanceof String text)` is `false`, `input instanceof String text` itself must be `true`; therefore, the variable `text` is permitted in `else`.

Do not reason by thinking "the variable only exists in the block containing the `instanceof` keyword." Scope depends on the **logical outcome proven from the condition**, and can flip when negation is added.

## 4. `&&`: Using a Pattern Variable on the Right-Hand Side via Short-Circuit Evaluation

This is a very common idiom:

```java
static boolean hasText(Object input) {
    return input instanceof String text && !text.isBlank();
}
```

The `&&` operator evaluates from left to right:

- If `input instanceof String text` is `false`, the expression returns `false` and does not evaluate the right-hand side.
- If it is `true`, `text` has been initialized and the right-hand side can call `text.isBlank()`.

Thus, in `a && b`, when `a` introduces a pattern variable into scope **when true**, that variable can be used in `b`.

```java
if (input instanceof String text && text.length() >= 3) {
    System.out.println(text.substring(0, 3));
}
```

Inside the `if` body, both the type match and the length check have succeeded, so `text` is also in scope.

An example checking multiple requirements:

```java
static boolean validReference(Object input) {
    return input instanceof String reference
            && !reference.isBlank()
            && reference.length() <= 64
            && reference.chars().allMatch(Character::isLetterOrDigit);
}
```

Each subsequent expression only runs when the preceding expressions are true. As a result, there is no need for casting, no need to repeat the type check, and the conditions can be read in order.

### 4.1. Why Can Replacing `&&` with `&` Cause a Compilation Error?

```java
// INVALID example:
// if (input instanceof String text & text.length() > 0) {
//     System.out.println(text);
// }
```

Boolean `&` evaluates both sides when the left-hand side completes normally. If `input` is not a `String`, the right-hand side can still execute. Therefore, `text` is not proven to be initialized on the right-hand side.

Pattern variable scoping rules integrate with `&&` and `||` in the appropriate cases, and do not apply in the same way to `&` and `|`.

## 5. `||`: Why Can a Pattern Variable Usually Not Be Used on the Right-Hand Side?

Consider the intent "accept a value that is a `String` or satisfies another condition":

```java
// INVALID example:
// if (input instanceof String text || text.isBlank()) {
//     ...
// }
```

When `input instanceof String text` is `true`, the `||` operator has already determined the result and **does not evaluate the right-hand side**. When the right-hand side must be evaluated, the `instanceof` on the left-hand side has returned `false`, so `text` has not been initialized.

Therefore, `text` cannot be used on the right-hand side of `||` in this form. Nor does the variable automatically appear in the `if` body, because the `||` expression could be true due to the other side.

### 5.1. Negation Combined with `||`: A Valid Case

If the requirement is "return early when the input **is not a String or is a blank string**", write:

```java
static String requireNonBlankString(Object input) {
    if (!(input instanceof String text) || text.isBlank()) {
        throw new IllegalArgumentException("Non-blank string required");
    }
    return text; // Valid
}
```

The condition `!(input instanceof String text)` being `false` means the match succeeded, so if Java proceeds to evaluate `text.isBlank()` on the right-hand side of `||`, `text` already exists. After the `if` statement completes normally, the entire condition must have been `false`, and `text` remains in scope at the `return` statement.

This is an important example: **`||` does not by itself render a pattern variable "useless"**. What matters is that the variable is *definitely matched* on the path where it is used. Negation `!` can turn a "matches when true" condition into "matches when false".

## 6. Early Return and Guard Clauses: Using a Pattern Variable After `if`

A pattern variable's scope can extend **past an `if` statement** if every path reaching that point proves the pattern succeeded.

```java
static int requireStringLength(Object input) {
    if (!(input instanceof String text)) {
        return -1;
    }
    return text.length(); // Valid
}
```

Explanation:

1. If the input is not a `String` or is `null`, the `if` branch returns `-1` and the method terminates.
2. If execution continues to `return text.length()`, `instanceof String text` must have been true.
3. Therefore, the compiler allows using `text` in the rest of the block.

This style is very useful in input-handling functions: check preconditions first, exit early when they fail, and then process the narrowed-type data.

You can use `throw` instead of `return`:

```java
static String requiredCode(Object input) {
    if (!(input instanceof String code)) {
        throw new IllegalArgumentException("Code must be a String");
    }
    return code.strip();
}
```

The `if` branch is considered **unable to complete normally** (*cannot complete normally*) due to the `throw` statement. Java can therefore prove that `code` matched at the `return` statement.

### 6.1. An Exiting `else` Branch Can Also Open Scope Afterward

```java
static int readLength(Object input) {
    if (input instanceof String text) {
        System.out.println("String received");
    } else {
        return 0;
    }

    return text.length(); // Valid: else returned
}
```

If `else` could fall through to the final statement, the compiler could no longer guarantee that `text` was initialized and using it would be invalid.

The sufficient condition is not "having written braces or an `else` block", but that **no unmatched path can still reach the point where the variable is used**.

## 7. The Ternary Expression `?:` and Pattern Variables

The conditional operator can use a match result to choose a branch:

```java
static String format(Object value) {
    return value instanceof String text
            ? text.strip()
            : "<not a string>";
}
```

The variable `text` is in scope in the branch **after `?`** because that branch executes when the condition is true. The branch after `:` executes when the match is false, so `text` is not available there.

With a negated condition, the rule reverses:

```java
static int countChars(Object input) {
    return !(input instanceof String text)
            ? 0
            : text.length();
}
```

In the `:` branch, the negated condition was false, so `instanceof String text` must be true. Thus `text.length()` is valid.

Do not confuse this rule with a pattern variable automatically being in scope throughout the entire expression or after an assignment expression. The compiler only allows using the variable where the match is guaranteed to have succeeded.

## 8. `while` and `for`: Pattern Variables in Loop Bodies

A loop condition expression can bring a pattern variable into scope for the loop body when it evaluates to true.

Example with an iterator:

```java
import java.util.Iterator;
import java.util.List;

public class PatternLoop {
    public static void main(String[] args) {
        Iterator<Object> items = List.<Object>of(
                "Java", "27", 42, "after-number"
        ).iterator();

        Object current = items.hasNext() ? items.next() : null;

        while (current instanceof String text) {
            System.out.println(text.toUpperCase());
            current = items.hasNext() ? items.next() : null;
        }
    }
}
```

The program prints:

```text
JAVA
27
```

On each iteration, the condition tests `current`. When it encounters the integer `42`, `instanceof String text` evaluates to false and the loop body does not run again. The variable `text` can only be used inside the loop body when the pattern matches.

In a basic `for` loop, a pattern variable declared in the condition can be used in the body and the update section when the condition is true; you still need to design a proper termination condition:

```java
for (Object value : new Object[] {"abc", 12, "xyz"}) {
    if (value instanceof String text) {
        System.out.println(text.length());
    }
}
```

The second example uses an *enhanced for* loop to iterate over data and check the type pattern on each element, which is usually simpler than packing complex logic into a loop condition.

**Note:** With loops, a condition matching in a previous iteration does not prove it matches in the next iteration. The pattern variable is initialized per check that actually succeeds.

## 9. Variable Scope and Name Collisions

A pattern variable is a local variable declared by a pattern. Its name is subject to the same scope and *shadowing* rules as other local variables, with the addition of control-flow conditions.

Invalid example:

```java
void printValue(Object input) {
    String text = "default";

    // COMPILATION ERROR: pattern variable collides with local variable text
    // if (input instanceof String text) {
    //     System.out.println(text);
    // }
}
```

The pattern variable `text` would collide with a local variable already in scope. Rename the pattern variable or refactor the code:

```java
void printValue(Object input) {
    String fallback = "default";

    if (input instanceof String text) {
        System.out.println(text);
    } else {
        System.out.println(fallback);
    }
}
```

In separate control-flow regions, reusing a pattern variable name can be valid when their scopes do not overlap; however, using names that reflect the data—such as `name`, `sequence`, or `number`—is easier to read.

Do not misuse a pattern variable as a temporary variable to mutate its value after matching. In current Java, a pattern variable is not necessarily declared `final` and can be reassigned if assignment rules allow, but doing so obscures the meaning of "the type-checked value". If you need a mutable variable, declare a new one.

## 10. Limitations with Generics, `var`, and Primitive Types

### 10.1. Cannot Check Generic Type Arguments That Cannot Be Verified at Runtime

Due to **type erasure**, a type pattern cannot check the elements of a `List<String>` as follows:

```java
// COMPILATION ERROR:
// if (value instanceof java.util.List<String> names) {
//     ...
// }
```

The appropriate form when you only need to confirm the object is a list:

```java
if (value instanceof java.util.List<?> elements) {
    System.out.println("Element count: " + elements.size());
}
```

`List<?>` does not assert that every element is a `String`. If you need to inspect the contents, check each element with a type pattern:

```java
static boolean allStrings(Object input) {
    if (!(input instanceof java.util.List<?> values)) {
        return false;
    }

    for (Object element : values) {
        if (!(element instanceof String)) {
            return false;
        }
    }
    return true;
}
```

For business logic that requires a list of strings, only convert or build a properly typed structure after verifying the elements. Do not use an unchecked cast just because `instanceof List<?>` returned true.

### 10.2. `var` Is Not a Top-Level Type Pattern for `instanceof`

The following form is invalid:

```java
// COMPILATION ERROR:
// if (value instanceof var item) {
//     ...
// }
```

In a type pattern directly following `instanceof`, Java requires specifying the **reference type** to check; `var` cannot be used in place of that type. The `var` syntax can appear inside certain *record component patterns* under separate rules, which is a different topic.

### 10.3. Primitive Types in `instanceof` Have Separate Rules

The stable examples in this lesson use **reference type patterns** such as `String text`, `CharSequence chars`, and `Number number`. Do not treat `int n`, `long n`, etc. in `instanceof` as standard default syntax equivalent to reference type patterns.

Java 27 has separate documentation for **primitive patterns in `instanceof` and `switch` as a preview feature**; using those forms must follow the corresponding preview-enabling instructions and should not be conflated with the standard features in this lesson. In regular Java code when an `Object` holds a number, you can work with wrapper types or a supertype such as `Number`:

```java
Object value = 27;  // autoboxed to Integer

if (value instanceof Integer number) {
    System.out.println(number + 1);
}
```

### 10.4. Do Not Treat Type Patterns as a Check for All Invariants

`value instanceof String text` only tells you that the value is a `String`. It does not tell you whether the string is valid in format, length, security, or value domain. Business rules must still be validated separately.

Similarly, `value instanceof Customer customer` does not guarantee that every property inside `customer` is non-`null`, has been validated, or is safe to use concurrently from multiple threads.

## 11. How Do Type Patterns Differ from `switch` and Record Patterns?

In modern Java, pattern matching also appears in `switch` and in *record patterns*. It is important to distinguish the scope of this lesson.

| Concept | Example | Purpose |
| --- | --- | --- |
| Plain type check | `value instanceof String` | Only need a boolean value. |
| Type pattern with `instanceof` | `value instanceof String text` | Check the type and declare a variable on match. |
| Type pattern in `switch` | `case String text -> ...` | Select a branch by type in a suitable `switch`. |
| Record pattern | `value instanceof Point(int x, int y)` | Check a record and extract its components. |

The `case String text` form uses the same idea of pattern binding, but the variable's scoping rules in `switch` are tied to the corresponding `case` branch. With record patterns, variables can be created from the internal components of the record, not just from the whole object. These concepts are usable in Java 27; their details should be learned in a dedicated lesson on `switch`/record patterns to avoid confusing them with a type pattern directly after `instanceof`.

## 12. Complete Example Program

Create a file `TypePatternDemo.java`:

```java
public class TypePatternDemo {

    static String describe(Object value) {
        if (value instanceof String text && !text.isBlank()) {
            return "Text (" + text.length() + "): " + text.strip();
        }

        if (value instanceof Number number) {
            return "Number: " + number.doubleValue();
        }

        return value == null
                ? "<null>"
                : "Other: " + value.getClass().getSimpleName();
    }

    static int lengthOrMinusOne(Object value) {
        if (!(value instanceof String text)) {
            return -1;
        }
        return text.length();
    }

    static String requireText(Object value) {
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException("Non-blank string required");
        }
        return text.strip();
    }

    public static void main(String[] args) {
        Object[] values = {" Java 27 ", 42, null, ""};

        for (Object value : values) {
            System.out.println(describe(value));
        }

        System.out.println(lengthOrMinusOne("hello"));
        System.out.println(lengthOrMinusOne(42));
        System.out.println(requireText("  pattern  "));
    }
}
```

Compile and run with JDK 27:

```bash
javac TypePatternDemo.java
java TypePatternDemo
```

Output:

```text
Text (9): Java 27
Number: 42.0
<null>
Other: String
5
-1
pattern
```

Explanation:

- The first string matches the type pattern `String text`; the condition `!text.isBlank()` is evaluated; `length()` counts the whitespace as well before `strip()` displays the content.
- The integer value `42` is autoboxed to `Integer`, which is also a `Number`; the `Number number` pattern matches and `doubleValue()` returns `42.0`.
- `null` does not match any type pattern and reaches the branch returning `"<null>"`.
- The empty string matches `String` but does not satisfy `!text.isBlank()`; then it does not match `Number`, so it returns `Other: String`.
- `lengthOrMinusOne` illustrates an early `return` branch so `text` can be used after the `if`.
- `requireText` illustrates combining `!` with `||` while still being able to use the pattern variable on the right-hand side and after the guard clause.

## 13. Common Compilation Errors and Misconceptions

| Situation | Problem | How to Handle |
| --- | --- | --- |
| Using `text` in the `else` of `if (value instanceof String text)` | The pattern is not guaranteed to match in `else` | Only use `text` in the true branch or negate the condition appropriately. |
| Using `text` outside an `if` where both branches can complete normally | No guarantee that the pattern matched | Use a `return`/`throw` guard or restrict usage to the branch scope. |
| `value instanceof String text \|\| text.isBlank()` | The right-hand side runs when the type check is false | Use `&&` or write a `!(...) \|\| ...` guard according to the intended logic. |
| Using `&` instead of `&&` | No short-circuiting; the variable is not guaranteed to be initialized on the right | Use `&&`. |
| `value instanceof List<String> names` | Type erasure: cannot verify this generic type argument at runtime | Check `List<?>` and check each element. |
| `value instanceof var item` | Top-level type patterns in `instanceof` cannot use `var` | Specify the reference type explicitly. |
| Pattern variable name collides with a local variable in scope | Declaration error due to shadowing | Rename the variable or separate the scopes. |
| Believing a type pattern validates the entire object graph | It only tests the type and binds a variable | Handle validation, nullable fields, and other invariants explicitly. |
| Assuming a pattern always creates a copy or new object | It only binds a compatible reference | Treat the pattern variable as a reference with a narrowed static type. |

When a program fails with "cannot find symbol" on a pattern variable name, inspect where the variable is used and **all control-flow paths** leading to that location. When the compiler reports that it cannot check a type, inspect the pattern's applicability to the expression's static type and any generic or preview limitations.

## 14. How to Reason About Flow Scoping

A short checklist when reading complex conditions:

1. Identify the expression that introduces the type pattern, such as `input instanceof String text`.
2. Determine which condition guarantees the pattern is **true** or **false**.
3. For `&&`, the right-hand side only runs when the left-hand side is true; for `||`, the right-hand side only runs when the left-hand side is false.
4. For `!`, swap the true/false meaning of the condition.
5. For `if/else`, check which branch can execute when the pattern matches.
6. For `return`/`throw`, eliminate paths that have terminated and inspect the remaining paths that can reach the next statement.
7. If any path reaching the location under consideration does **not guarantee the pattern succeeded**, do not use the pattern variable there.

Practical example:

```java
static String normalizeCode(Object input) {
    if (!(input instanceof String code) || code.isBlank()) {
        return "INVALID";
    }

    // Every path reaching here has code as a non-blank String.
    String normalized = code.strip().toUpperCase();

    return normalized.length() <= 32 ? normalized : "TOO_LONG";
}
```

After the `if` statement, the compiler guarantees `code` matched; meanwhile, the "non-blank" business requirement comes from the `isBlank()` check and must be maintained by the developer. **The compiler tracks variable scope according to logical structure; the compiler does not automatically understand all business rules of the application.**

## 15. Official References

- [Java Language Specification 27 — §15.20.2: The `instanceof` Operator](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.20.2): distinguishing type comparison from pattern matching, `null` handling, and match results.
- [Java Language Specification 27 — §14.30: Patterns](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.30): type patterns, record patterns, and the matching process.
- [Java Language Specification 27 — §6.3: Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se27/html/jls-6.html#jls-6.3): the `definitely matched` principle and pattern variable scope.
- [Java Language Specification 27 — §6.3.1: Scope for Pattern Variables in Expressions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-6.html#jls-6.3.1): detailed rules for `&&`, `||`, `!`, and `?:`.
- [Java Language Specification 27 — §6.3.2: Scope for Pattern Variables in Statements](https://docs.oracle.com/javase/specs/jls/se27/html/jls-6.html#jls-6.3.2): scope in `if`, `while`, and `for`.
- [Java Language Specification 27 — §6.4: Shadowing and Obscuring](https://docs.oracle.com/javase/specs/jls/se27/html/jls-6.html#jls-6.4): naming collision restrictions.
- [Java SE 27 Preview — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): the preview extension for primitive patterns, separate from the stable reference type patterns covered here.
