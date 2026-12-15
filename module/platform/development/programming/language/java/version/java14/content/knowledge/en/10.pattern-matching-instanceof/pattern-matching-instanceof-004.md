# Behavior of `instanceof` When the Tested Value Is `null`

## 1. Core takeaway

With `instanceof`, **a `null` reference value always causes the type check to return `false`**. This rule applies to both traditional type-check syntax and type-pattern matching syntax:

```java
Object value = null;

boolean oldStyle = value instanceof String;        // false
boolean withPattern = value instanceof String text; // false
boolean asObject = value instanceof Object;        // false
```

All three expressions above evaluate to `false`; **`instanceof` itself does not throw `NullPointerException` because the left operand is `null`**. When testing with the `String text` pattern, because the check does not match, **no `text` pattern variable is bound for the matching path**.

This behavior remains true in modern Java. Pattern matching for `instanceof` was introduced in Java 14 as a preview and **standardized in Java 16**. The standalone runnable examples in this lesson use Java 17+ and do not require enabling any legacy preview features.

**Objective:** understand accurately how `null` interacts with `instanceof`, recognize when a pattern variable is in scope, avoid `NullPointerException` misconceptions, and design explicit `null`-handling branches.

## 2. Why doesn't `null` match a type?

`instanceof` checks whether a **non-`null`** reference points to an object compatible with the type or pattern on the right-hand side.

With traditional syntax:

```java
Object candidate = null;
System.out.println(candidate instanceof CharSequence); // false
System.out.println(candidate instanceof Object);       // false
```

`null` does not represent an object with an actual runtime type. That `candidate` is **declared with type `Object`** only indicates the variable *may hold* a reference to an `Object`; it does not make `null` an `Object` instance.

With a type pattern:

```java
Object candidate = null;

if (candidate instanceof String text) {
    System.out.println(text.length());
} else {
    System.out.println("Not a non-null String");
}
```

The condition is false, so execution enters `else`, printing:

```text
Not a non-null String
```

The variable `text` is **introduced by the pattern**, but it is only assigned and permitted where the compiler proves pattern matching succeeded. In the `else` branch above, `text` is not available. No default `null` value is automatically assigned to it when matching fails.

### Java specification evaluation rules

According to JLS §15.20.2, for both forms:

- `expression instanceof ReferenceType` — type comparison check.
- `expression instanceof Pattern` — pattern match check.

If the **evaluated value** of `expression` is the `null` reference, the result of `instanceof` is `false`. If the value is non-`null`, Java proceeds to check type compatibility or match the pattern. Only a successful pattern match binds values to the corresponding pattern variables.

Distinguish the **static type** of the expression (checked at compile time) from a **runtime value** of `null`. An `instanceof` expression with an invalid static type is still rejected at compile time; intending to assign `null` at runtime does not make invalid code valid.

## 3. `false` does not mean “definitely the wrong type”

The condition `value instanceof String text` returns `false` in **at least two different situations**:

1. `value == null`.
2. `value` is non-`null`, but the object is not compatible with `String`.

Example:

```java
Object first = null;
Object second = Integer.valueOf(42);

System.out.println(first instanceof String);  // false
System.out.println(second instanceof String); // false
```

From a `false` result, you **cannot conclude** that the input is non-`null` or necessarily belongs to another object type. If a feature must distinguish *missing data* from *wrong type*, check `null` explicitly:

```java
static String describe(Object value) {
    if (value == null) {
        return "missing value";
    }
    if (value instanceof String text) {
        return "string: " + text;
    }
    return "other type";
}
```

The snippet above is an **illustrative method** that must be placed inside a class to compile. This order of priority is meaningful: the first branch handles `null` separately; the second handles an actual `String` object; the final branch handles non-string objects.

If business logic only needs to know “is this a valid `String`?”, `if (value instanceof String text)` is sufficient; writing `value != null && ...` is unnecessary because `instanceof` already excludes `null`.

## 4. The `&&` operator and pattern variable safety

The `instanceof` pattern is often combined with the short-circuit AND operator (`&&`):

```java
Object value = null;

if (value instanceof String text && !text.isBlank()) {
    System.out.println(text.toUpperCase());
}
```

This code is **valid and safe when `value == null`**, because:

1. Java evaluates `value instanceof String text` first.
2. For `null`, the left-hand condition is `false`.
3. `&&` **does not evaluate** the right-hand side when the left-hand side is `false`.
4. Hence `text.isBlank()` does not run, and no dereference occurs on `null`.
5. The compiler allows `text` on the right-hand side because reaching that point means the pattern match on the left succeeded.

Likewise, when `value` is a non-`null` `String`, the pattern variable `text` references that object and `isBlank()` can be called safely.

### Do not use `||` in the same way

The following **does not compile**; it only illustrates an error:

```java
Object value = null;

if (value instanceof String text || text.isBlank()) {
    // Error: text is not guaranteed to be in scope on the right-hand side.
}
```

With short-circuit OR (`||`), the right-hand side is evaluated **when the left-hand side is false**. At that point, the pattern may not have matched, so `text` is not definitely assigned and cannot be used on the right-hand side. This is a **compile-time scope and definite-assignment error**, not a runtime `NullPointerException`.

If you want to handle `null` or a blank string:

```java
if (value == null || (value instanceof String text && text.isBlank())) {
    System.out.println("Missing value or blank string");
}
```

Here, the `null` case is handled separately by `value == null`; when evaluating `text.isBlank()`, Java reaches it only if the `String text` pattern matched. Both conditions are within safe scope.

## 5. Pattern variable scope when the check fails

A pattern variable differs from a local variable declared before an `if` statement. Its scope depends on **control flow**: the compiler allows using the variable only when the pattern match is guaranteed to have succeeded.

### 5.1. In the true branch of `if`

```java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.length()); // valid
} else {
    // Cannot use text here.
}
```

For `null`, execution enters `else`; `text` cannot be treated as a variable with value `null` here.

### 5.2. Negating with `!` and returning early

```java
static String normalize(Object value) {
    if (!(value instanceof String text)) {
        return "not a String";
    }

    return text.strip();
}
```

This pattern is valid because after `if`, only paths that **matched `String`** remain. If `value == null`, the `instanceof` expression is false, `!` makes the condition true, and the method immediately returns `"not a String"`; `text.strip()` never runs in that case.

If you remove `return` from the failing branch, the compiler cannot assume `text` is assigned in the next statement. Pattern variable scope depends on both the match and whether the failing branch can continue to subsequent statements.

### 5.3. Do not use a pattern variable on a non-matching path

The following **does not compile**:

```java
Object value = null;
if (value instanceof String text) {
    System.out.println(text);
} else {
    System.out.println(text); // Error: pattern variable is not available.
}
```

To handle `null`, use the original variable `value` in the `else` branch or check `value == null`. Do not attempt to initialize or use `text` after a failed match.

## 6. `instanceof` is null-safe, but the left-hand expression can still throw

**Important:** The rule “`instanceof` returns `false` when the left operand evaluates to `null`” applies **after Java finishes evaluating the left-hand expression**. If evaluating that expression throws an exception, `instanceof` never gets a chance to handle `null`.

Valid:

```java
String input = null;

boolean result = input instanceof CharSequence; // false
boolean fromCall = getValue() instanceof String; // false, if getValue() returns null
```

`getValue()` above is a **hypothetical method** solely to illustrate evaluation order, not a standalone runnable program. If `getValue()` throws an exception before returning, the exception still propagates.

Fails when `input == null`:

```java
String input = null;

boolean result = input.trim() instanceof String;
```

Here `input.trim()` attempts to invoke a method through a `null` reference and throws `NullPointerException` **before** `instanceof` runs. Appending `instanceof` at the end does not guard a method call that already happened earlier.

### Is casting a `null` reference different?

```java
Object input = null;
String converted = (String) input; // valid: converted is still null
// converted.length();             // if executed, throws NullPointerException
```

Casting a `null` reference to a compatible reference type still produces `null`. The risk arises when the program **accesses a member** through the `null` reference. The `instanceof` pattern avoids manual casting after a successful type check.

### `Class.isInstance(null)`

`String.class.isInstance(null)` also returns `false`. This method is useful when the `Class<?>` object is passed dynamically as data, though it does not declare a pattern variable. It is a different API from the `instanceof` operator and **does not provide flow scoping**.

## 7. Complete Java 17+ program and exact output

Save to the file **`NullInstanceofDemo.java`**:

```java
import java.util.Locale;

public class NullInstanceofDemo {

    static String describe(Object value) {
        if (value == null) {
            return "missing";
        }

        if (value instanceof String text) {
            if (text.isBlank()) {
                return "blank";
            }
            return "text:" + text.strip().toUpperCase(Locale.ROOT);
        }

        if (value instanceof Integer number) {
            return "integer:" + number;
        }

        return "other:" + value.getClass().getSimpleName();
    }

    static int lengthIfNonBlank(Object value) {
        if (value instanceof String text && !text.isBlank()) {
            return text.length();
        }
        return -1;
    }

    static String negativeGuard(Object value) {
        if (!(value instanceof String text)) {
            return "not String";
        }
        return text.toLowerCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        Object candidate = null;

        System.out.println("nullTraditional=" +
                (candidate instanceof String));

        boolean patternResult = candidate instanceof String text;
        System.out.println("nullPattern=" + patternResult);

        System.out.println("nullObject=" +
                (candidate instanceof Object));
        System.out.println("classIsInstance=" +
                String.class.isInstance(candidate));

        System.out.println("describeNull=" + describe(candidate));
        System.out.println("describeText=" + describe(" java "));
        System.out.println("describeBlank=" + describe("   "));
        System.out.println("describeInteger=" + describe(7));

        System.out.println("andNull=" + lengthIfNonBlank(null));
        System.out.println("andText=" + lengthIfNonBlank("abc"));

        System.out.println("guardNull=" + negativeGuard(null));
        System.out.println("guardText=" + negativeGuard("Hi"));

        String casted = (String) candidate;
        System.out.println("castedNull=" + (casted == null));

        try {
            candidate.toString();
        } catch (NullPointerException ignored) {
            System.out.println("dereference=NPE");
        }
    }
}
```

Using JDK 17 or later, compile and run:

```bash
javac NullInstanceofDemo.java
java NullInstanceofDemo
```

Output:

```text
nullTraditional=false
nullPattern=false
nullObject=false
classIsInstance=false
describeNull=missing
describeText=text:JAVA
describeBlank=blank
describeInteger=integer:7
andNull=-1
andText=3
guardNull=not String
guardText=hi
castedNull=true
dereference=NPE
```

**Output analysis:**

1. The first four lines show that `null` does not match `String`, `Object`, or a type pattern; `Class.isInstance` also returns `false`.
2. `describe(null)` uses an explicit `null` check to distinguish missing data from other object types.
3. For `" java "`, the `String text` pattern succeeds. `strip()` trims surrounding whitespace and `toUpperCase(Locale.ROOT)` produces `"JAVA"`.
4. `"   "` is a valid string by **type**, but `isBlank()` is true so it is classified as `blank`. **Matching a type does not mean the data satisfies business rules.**
5. `lengthIfNonBlank(null)` returns `-1` thanks to `&&` short-circuiting; no `text.isBlank()` call runs on `null`.
6. `negativeGuard(null)` returns early, so the subsequent `text.toLowerCase(...)` runs only with a real `String` object.
7. Casting a `null` reference is permitted, so `castedNull=true`; only calling `candidate.toString()` throws `NullPointerException`, which is caught to print `dereference=NPE`.

The example intentionally **uses no preview syntax** and requires no libraries outside the JDK.

## 8. `null` with other pattern forms in newer Java

The rule of the **`instanceof` operator** does not change just because Java releases add more pattern kinds. For example, Java 21 introduces *record patterns*:

```java
record Point(int x, int y) {}

Object value = null;
boolean matched = value instanceof Point(int x, int y); // false
```

This is a **Java 21 syntax illustration** (not Java 17 code), and `null` **does not match a record pattern**. Within the scope of this lesson, always remember: **`null` on the left-hand side of `instanceof` makes the check return `false`**.

Do not confuse that with **pattern matching for `switch`**, standardized in Java 21: a `switch` can include a `case null` label to handle `null` explicitly. Java 21 example:

```java
static String show(Object value) {
    return switch (value) {
        case null -> "missing";
        case String text -> "text:" + text;
        default -> "other";
    };
}
```

`show` is only an **illustrative method** that must be placed in a valid class. `case null` belongs to `switch` rules and does not mean `null instanceof String text` returns `true`. Since the topic is `instanceof`, simply note this difference to avoid drawing false conclusions across the two control structures.

## 9. Common mistakes

| Misconception / error | What actually happens | How to handle it |
| --- | --- | --- |
| “`null instanceof String` throws `NullPointerException`” | `instanceof` returns `false` when the left operand is `null` | Let `instanceof` test the reference directly |
| “Variable declared as `Object` means `null instanceof Object` must be true” | The declared type does not turn `null` into an object | Remember runtime checks require a non-`null` reference |
| “When `String text` fails, `text == null`” | The pattern variable is not bound on the failing path and is unavailable there | Use the original variable and check `value == null` |
| “No need to check `null` anywhere anymore” | When distinguishing missing data from wrong type, `false` is not enough | Handle `value == null` in a separate branch |
| Using `value instanceof String text \|\| text.isBlank()` | Right-hand side can run when the pattern hasn't matched; pattern scope error | Use `&&` where `text` needs to be accessed |
| Calling `value.toString() instanceof String` when `value == null` | Calling `toString()` throws before `instanceof` | Test `value` directly or check `null` first |
| Assuming `String.class.isInstance(null)` is `true` | This API also returns `false` | Check `value == null` if you want to detect `null` |
| Assuming `instanceof String text` catches `null` like `switch case null` | These are two constructs with different rules | Use a separate `null` check in `if` |
| Assuming matching `String` guarantees a non-empty string | Type checking does not check business rules | Check `isBlank()`, length, or other constraints after matching |

## 10. Self-check exercises

**Question 1.** When `Object x = null;`, is `x instanceof Object` `true` or `false`?  
**Answer:** `false`, because no runtime object is referenced.

**Question 2.** When `x == null`, does `if (x instanceof String s) { System.out.println(s.length()); }` cause a `NullPointerException`?  
**Answer:** No. The `if` branch is not executed because the check returns `false`.

**Question 3.** Is `if (x instanceof String s && s.length() > 2)` safe for `null`?  
**Answer:** Yes. The right-hand side of `&&` executes only after `instanceof` returns `true`.

**Question 4.** Can `s` be used in the `else` branch of `if (x instanceof String s)`?  
**Answer:** No. The `else` branch lies on a path where the pattern is not proven to have matched.

**Question 5.** Is `((String) x).length()` with `x == null` different from `x instanceof String s`?  
**Answer:** Yes. Casting a `null` reference does not throw by itself, but calling `length()` on the `null` result throws `NullPointerException`. Meanwhile, `instanceof` returns `false`.

**Question 6.** `x instanceof String s` returns `false`; can we deduce for sure that `x` is an `Integer`?  
**Answer:** No. `x` could be `null` or belong to any non-matching type.

**Question 7.** In Java 21, does `switch` having `case null` make `null instanceof Point(int x, int y)` evaluate to `true`?  
**Answer:** No. Both constructs have separate semantics; `instanceof` still returns `false` when the left operand is `null`.

## 11. Key takeaways and authoritative sources

For `instanceof`:

- **`null` does not match any type or pattern on the right-hand side**, so the result is `false`.
- **No pattern variable is bound** if the check fails; pattern variable scope depends on control flow.
- **`&&` can guard method calls on a pattern variable**, because the right-hand side runs only when the match succeeds.
- **Distinguish how `instanceof` handles `null` from exceptions thrown while evaluating the left-hand operand**.
- If you need to distinguish **missing value** from **wrong type**, write a separate `value == null` branch.
- These rules remain valid with standardized pattern matching for `instanceof` and modern Java.

Official documentation:

- [JLS Java SE 21 §15.20.2 — The `instanceof` Operator](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.20.2): describes both type comparison and pattern matching, including `null` values.
- [Oracle Java SE 17 — Pattern Matching for `instanceof`](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html): pattern variables, flow scoping, and `&&`/`||`.
- [OpenJDK JEP 394 — Pattern Matching for `instanceof`](https://openjdk.org/jeps/394): feature standardized in Java 16.
- [Oracle Java SE 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html): explicitly notes that `null` does not match a record pattern.