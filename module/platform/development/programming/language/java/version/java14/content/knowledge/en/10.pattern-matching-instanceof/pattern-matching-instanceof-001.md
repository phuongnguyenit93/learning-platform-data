# Combining Type Check, Cast, and Variable Declaration with the instanceof Pattern

## Objectives

In modern Java, a **type pattern for the `instanceof` operator** lets you combine three operations that traditionally had to be written separately — checking the type, casting, and declaring a variable of that concrete type — into a single readable, compiler-checked expression.

After this lesson, you will be able to:

- Write the `expression instanceof Type variable` syntax correctly and use the pattern variable when the test matches.
- Understand why a pattern variable is only valid where the compiler **knows for sure that the type check succeeded**, known as *flow scoping / definite matching*.
- Combine it properly with `if/else`, `&&`, `||`, negation `!`, and guard clauses.
- Determine how `null`, generics, reference types, and type erasure affect `instanceof`.
- Compile and run Java 17+ programs and verify matching-type, wrong-type, empty-string, `null`, and short-circuit condition cases.

**Version compatibility:** Pattern matching for `instanceof` has been a **standard feature since Java 16** and continues to be supported in modern Java. The examples run on **JDK 17 or later**, without using `--enable-preview` or experimental Java 14 syntax. This knowledge remains actively applicable today.

## 1. The problem: type check, cast, variable declaration

When a value is declared as `Object`, at runtime it may be a `String`:

```java
Object value = "Hello";
if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length());
}
```

The code above is **still valid** in Java, but it repeats `String` and the expression `value`:

1. `value instanceof String` checks whether the object is compatible with `String`.
2. `(String) value` is a reference cast performed after the check is known to be true.
3. `String text` creates a local variable to call string methods.

With a **type pattern**, these three steps are combined:

```java
Object value = "Hello";
if (value instanceof String text) {
    System.out.println(text.length()); // 5
}
```

The syntax `value instanceof String text` consists of:

- `value`: the expression being tested.
- `String`: the target reference type.
- `text`: the **pattern variable** that receives the matched reference and has type `String` within valid scopes.

If the expression matches, the compiler allows calling `text.length()` without writing a `(String)` cast. Java **does not create a new string** because the pattern matched; it binds the same reference under the checked type. The original declared type of `value` remains `Object`.

A type pattern is not an arbitrary data conversion. For example, a `String` does not automatically turn into an `Integer`, and a numeric string is not automatically parsed into a number. Nor does it eliminate the need for business data validation after the type check succeeds.

## 2. Runtime semantics, safety, and null

Consider this illustrative method (which must be placed inside a class to compile):

```java
static String describeKind(Object input) {
    if (input instanceof String text) {
        return "TEXT:" + text.length();
    }
    if (input instanceof Integer number) {
        return "INTEGER:" + number.intValue();
    }
    return input == null ? "NULL" : "OTHER";
}
```

Each matching branch has a pattern variable with the corresponding **concrete type**. `Integer` here is the wrapper class for `int`; `instanceof Integer number` checks a reference type, not a primitive `int` pattern. If the input is a `Long`, it does not match `Integer` simply because both are numbers.

**Null does not match a type pattern**:

```java
Object value = null;
if (value instanceof String text) {
    System.out.println(text.length()); // Does not execute.
}
```

The test above returns `false` and does not throw a `NullPointerException` by itself. However, if you call `value.toString()` **before** the test, an NPE can still occur. When you need to distinguish `null` from an object of the wrong type, add an appropriate `value == null` branch.

An explicit cast `(String) value` can throw `ClassCastException` if the runtime type does not match. A type pattern carries the proof from the test, so code in the matching branch does not need a repeated cast. This reduces the risk of casting to the wrong type, especially when handling heterogeneous input data.

## 3. Flow scoping: pattern variables are scoped along execution paths

A pattern variable **does not automatically stay in scope from its declaration to the end of the method**. The compiler determines where the pattern is *definitely matched*: every execution path reaching that point must prove that the pattern matched.

### 3.1. The true branch of an if statement

```java
Object item = "Java";
if (item instanceof String text) {
    System.out.println(text.length()); // Valid: 4.
} else {
    System.out.println("not a String");
}
// Cannot use text here; the non-matching branch can also reach this point.
```

In the matching `if` branch, `text` is bound. In `else`, or after an `if` that does not rule out the failing path, the compiler cannot assume the variable exists.

### 3.2. Safe combination with &&

```java
if (item instanceof String text && text.length() >= 4) {
    System.out.println(text.toUpperCase(java.util.Locale.ROOT));
}
```

`&&` uses **short-circuit evaluation**: the right-hand side is only evaluated when the left-hand side is true. Therefore, when the right-hand side calls `text.length()`, the pattern has already matched and `text` is guaranteed to have type `String`.

If you want to check the **length after trimming whitespace**, you must explicitly call `text.strip().length()`, rather than assuming `text.length()` checks cleaned input.

### 3.3. Invalid usage with ||

```java
// INTENTIONALLY INVALID CODE (DOES NOT COMPILE):
if (item instanceof String text || text.isBlank()) {
    System.out.println("checked");
}
```

`||` only evaluates its right-hand side when the left-hand side is **false**; that is precisely when the type pattern **did not match**, so `text` is not in scope on the right-hand side.

However, **not every use of `||` with a pattern is invalid**. With a negated condition:

```java
if (!(item instanceof String text) || text.isBlank()) {
    System.out.println("not a usable string");
}
```

This is **valid code**: to reach `text.isBlank()`, the negated left-hand side must be `false`, meaning `item instanceof String text` was true. The actual rule is that **a variable can only be used on paths where the pattern matched**, not a blanket ban on any operator by name.

### 3.4. Guard clause with negation

```java
static String normalize(Object item) {
    if (!(item instanceof String text)) {
        return "-";
    }
    return text.strip();
}
```

With `normalize("  Java ")`, the result is `"Java"`; with `normalize(7)`, the result is `"-"`. Even though `text` appears **after** the `if` statement, the code is valid: the path where the pattern did not match exits the method with `return`. Any path that still reaches `text.strip()` carries proof that the pattern matched. This is a **guard clause** that helps avoid deep nesting.

Conversely:

```java
// INTENTIONALLY INVALID CODE:
if (item instanceof String text) {
    System.out.println(text.length());
}
System.out.println(text); // Reachable without the pattern having matched.
```

The last line is rejected by the compiler because it fails flow scoping rules. You cannot fix it merely by changing indentation or adding braces around a region that lacks a match guarantee.

## 4. Complete, runnable Java 17+ program

Save the following code verbatim as **`InstanceofPatternDemo.java`**:

```java
import java.util.Locale;

public final class InstanceofPatternDemo {
    private InstanceofPatternDemo() {
    }

    static String describe(Object value) {
        if (value instanceof String text) {
            String cleaned = text.strip();
            if (cleaned.isEmpty()) {
                return "BLANK";
            }
            return "TEXT:" + cleaned.toUpperCase(Locale.ROOT);
        }

        if (value instanceof Integer number) {
            return "INT:" + (number.intValue() * 2);
        }

        if (value == null) {
            return "NULL";
        }

        return "OTHER:" + value.getClass().getSimpleName();
    }

    static String longEnough(Object candidate) {
        if (candidate instanceof String text && text.length() >= 4) {
            return "LONG:" + text.length();
        }
        return "SHORT_OR_OTHER";
    }

    static String normalizedOrDash(Object candidate) {
        if (!(candidate instanceof String text)) {
            return "-";
        }
        String cleaned = text.strip();
        return cleaned.isEmpty() ? "-" : cleaned;
    }

    private static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        Object[] values = {
                "  Java  ",
                Integer.valueOf(42),
                "",
                null,
                new StringBuilder("builder"),
                "  "
        };

        String[] expected = {
                "TEXT:JAVA",
                "INT:84",
                "BLANK",
                "NULL",
                "OTHER:StringBuilder",
                "BLANK"
        };

        for (int i = 0; i < values.length; i++) {
            String actual = describe(values[i]);
            check(expected[i].equals(actual), "case " + i);
            System.out.println(actual);
        }

        check(longEnough("Java").equals("LONG:4"), "and true");
        check(longEnough("Hi").equals("SHORT_OR_OTHER"),
                "and false");
        check(normalizedOrDash("  Clean  ").equals("Clean"),
                "guard matched");
        check(normalizedOrDash(10).equals("-"),
                "guard unmatched");

        System.out.println("and Java = " + longEnough("Java"));
        System.out.println("and Hi = " + longEnough("Hi"));
        System.out.println("guard = " + normalizedOrDash("  Clean  "));
        System.out.println("guard number = " + normalizedOrDash(10));
    }
}
```

Run with JDK 17 or later in the directory containing the file:

```bash
javac --release 17 InstanceofPatternDemo.java
java InstanceofPatternDemo
```

**Expected exact stdout:**

```text
TEXT:JAVA
INT:84
BLANK
NULL
OTHER:StringBuilder
BLANK
and Java = LONG:4
and Hi = SHORT_OR_OTHER
guard = Clean
guard number = -
```

**Output explanation:**

1. `"  Java  "` matches `String text`, is stripped with `strip()` to `"Java"`, and uppercased with `toUpperCase(Locale.ROOT)` to `"JAVA"`. `value` still has declared type `Object`; `text` has concrete type `String` in the matching branch.
2. `Integer.valueOf(42)` does not match `String` but matches `Integer number`, yielding `42 * 2 = 84`. This example does not imply `int` multiplication is always safe for large inputs; it is simply a controlled test case.
3. Both `""` and `"  "` **match the `String` type**, but after normalization they are empty strings, so they return `BLANK`. Type checking is distinct from business validity checking.
4. `null` matches no pattern and is handled explicitly before `getClass()` to avoid an NPE.
5. `StringBuilder("builder")` matches neither `String` nor `Integer`, returning `OTHER:StringBuilder`. `getSimpleName()` is used solely for sample scenario display.
6. `longEnough` demonstrates using a pattern variable validly on the right-hand side of `&&`, testing both meeting and failing the length check.
7. `normalizedOrDash` demonstrates a negated guard clause: the non-matching path returns early, while the continuing path uses `text` safely.
8. `check` throws `AssertionError` if the result differs from expectations. Thus the program includes internal assertions rather than merely printing unverified lines.

`--release 17` requests language and API compatibility with Java 17 when using a compiler that supports this flag. To guarantee deployment behavior, you must run the program on the corresponding target runtime itself.

## 5. Table for determining variable scope from conditions

| Usage location | Valid? | Why |
| --- | --- | --- |
| True branch of `if (obj instanceof String s)` | **Yes** | The pattern has matched upon entering the branch |
| Right-hand side of `obj instanceof String s && s.length() > 0` | **Yes** | `&&` evaluates only when the left-hand side is true |
| Right-hand side of `obj instanceof String s \|\| s.isEmpty()` | **No** | `\|\|` can evaluate when the pattern is false |
| Right-hand side of `!(obj instanceof String s) \|\| s.isEmpty()` | **Yes** | Reaching the right-hand side proves the original pattern is true |
| After `if (!(obj instanceof String s)) return;` | **Yes** | The non-matching path does not continue |
| After a regular `if (obj instanceof String s) { ... }` | **Cannot be assumed** | The non-matching branch can still fall through |
| Inside `else` of `if (obj instanceof String s)` | **No** | That is the path where the pattern did not match |
| Inside a branch with complex short-circuit conditions | **Depends on flow** | Must prove the pattern definitely matched |

**Code-reading tip:** Don't ask “is this variable inside the same pair of curly braces?”; ask “is there any execution path reaching this line where the pattern has not matched?”. If so, you cannot use the pattern variable there.

## 6. Generic types, reference types, and compiler constraints

### 6.1. Parameterized generic types are not proven by instanceof

A **valid example inside a method**:

```java
Object candidate = java.util.List.of("a", "b");
if (candidate instanceof java.util.List<?> items) {
    System.out.println(items.size()); // 2
}
```

A type pattern with `List<?>` only tells you the object is a `List` with an **unknown element type**. It does not prove every element is a `String`. If you want to process elements safely:

```java
if (candidate instanceof java.util.List<?> items) {
    for (Object element : items) {
        if (element instanceof String word) {
            System.out.println(word.toUpperCase(
                    java.util.Locale.ROOT));
        }
    }
}
```

Conversely, the following code **intentionally fails to compile** for an arbitrary `Object`:

```java
// INTENTIONALLY INVALID:
if (candidate instanceof java.util.List<String> words) {
    System.out.println(words.size());
}
```

The type argument `String` is erased at runtime due to *type erasure*; `instanceof` cannot verify `List<String>` on its own this way. Use `List<?>` and then check elements if the contract requires a concrete type.

### 6.2. Not every pair of types is valid

```java
Integer number = 42;
// if (number instanceof String text) { ... } // INTENTIONALLY INVALID.
```

The two types do not have a compatible relationship allowing a pattern check of this kind. The compiler can detect an impossible test from the **static type** of the expression and reject it before runtime. When a value is declared as `Object` or a common interface, many compatible runtime subtype checks can be written.

### 6.3. Not a tool for primitive conversion or data parsing

`Object value = 42;` holds a boxed `Integer`; testing `value instanceof Integer number` is appropriate. In programs compiled with `--release 17`, `value instanceof int n` is **not** a valid reference type pattern. To convert `"42"` into a number, you need `Integer.parseInt` with its own contract and `NumberFormatException` handling; you cannot use `instanceof` to convert text into numbers.

## 7. Common mistakes

### Mistake 1 — Using a pattern variable outside its bound scope

```java
// INTENTIONALLY INVALID:
if (value instanceof String s) {
    System.out.println(s.length());
}
System.out.println(s);
```

After `if`, a non-matching path still reaches the last line. Move the logic needing the variable into the matching branch or use an appropriate guard clause.

### Mistake 2 — Using || in the wrong direction

```java
// INTENTIONALLY INVALID:
if (value instanceof String s || s.length() == 0) {
    // ...
}
```

When the right-hand side executes, the left-hand `instanceof` is false; `s` has not been bound. Use `&&` if the right-hand side only makes sense for a `String`, or an appropriate negated condition if you want to handle non-matching data.

### Mistake 3 — Naming a variable the same as an existing one

```java
// INTENTIONALLY INVALID:
String text = "old";
Object input = "new";
if (input instanceof String text) {
    System.out.println(text);
}
```

The pattern variable name collides with the local variable `text` already in the enclosing scope. Rename it to `matchedText` or restructure the scope; flow scoping does not override Java's duplicate-name rules.

### Mistake 4 — Assuming null will match a String pattern

```java
Object value = null;
if (value instanceof String s) {
    System.out.println(s);
}
```

This code is **valid but prints nothing**. `null` does not match. Handle the `null` case with an explicit branch if needed.

### Mistake 5 — Repeating the cast after already declaring a pattern variable

```java
if (value instanceof String s) {
    System.out.println(((String) value).length());
}
```

This code can run, but it performs a redundant cast. `s.length()` expresses intent more clearly and avoids repeating the source expression if it is complex.

### Mistake 6 — Confusing type checking with data validation

`input instanceof String s` does not prove the string is normalized, non-empty, matches a product code format, or has a valid length. After matching, you must still perform proper validation, such as `!s.isBlank()` or range checks.

### Mistake 7 — Overusing instanceof instead of polymorphism

If a common type has an interface describing the needed behavior, calling a polymorphic method is usually easier to extend than a chain of multiple `if (x instanceof A a)` checks. Patterns are useful when data boundaries genuinely contain different reference types or when type-specific handling is intentional.

## 8. Practical application and testing

**When working with `Object` or heterogeneous APIs:** Type patterns safely classify values and access methods of the known type without overusing casts.

**When conditions depend on type:** `if (input instanceof String s && !s.isBlank())` combines the type check and business constraint in one clear short-circuit condition. For long logic, extract a guard clause or separate method to avoid scope confusion.

**When rejecting invalid input early:** `if (!(input instanceof String s)) return "INVALID";` lets subsequent code process correctly typed data, reducing `if` nesting depth.

**When naming:** Use role-descriptive names (`text`, `number`, `items`) and avoid colliding with local variables. Modern Java allows reassigning a pattern variable in certain cases, but code is usually easier to follow if you pick a clear name and introduce a new variable when you need a normalized value.

**When testing:** Include matching-type, wrong-type, `null`, empty/blank string, and boundary-length cases for the right-hand side of `&&`. Make sure to test paths where the right-hand side is **not evaluated**, not just fully matching paths.

## 9. Hands-on practice

Write `static String normalizeIdentifier(Object input)` with the following contract:

1. If the input is **not a `String`**, return `"INVALID_TYPE"`; `null` should also return `"INVALID_TYPE"`.
2. If it is a `String`, use `strip()` to remove leading and trailing whitespace. If the result is empty, return `"EMPTY"`.
3. If the normalized string has **fewer than 3** characters, return `"TOO_SHORT"`.
4. Otherwise, return the uppercase string using `toUpperCase(Locale.ROOT)`.
5. Do not write a `(String)` cast; use only one type pattern and guard clauses.

| Input | Expected result |
| --- | --- |
| `"  java  "` | `"JAVA"` |
| `"ab"` | `"TOO_SHORT"` |
| `""` and `"  "` | `"EMPTY"` |
| `42`, `new Object()` | `"INVALID_TYPE"` |
| `null` | `"INVALID_TYPE"` |

Next, try replacing `if (input instanceof String text && text.length() >= 3)` with `if (input instanceof String text || text.length() >= 3)`. Predict the compilation error and explain the execution path where `text` does not yet have a valid value. Then write a version with `if (!(input instanceof String text)) return "INVALID_TYPE";` and use `text` in the rest of the method. Explain to yourself why the second version is valid.

**Completion criteria:** You can clearly point out the three roles — **type check – safe cast – bound variable declaration** — and accurately determine **flow scoping** in both valid code and intentionally invalid code.

## Reference documentation

- [Oracle Java SE 17 — Pattern Matching for the instanceof Operator](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof-operator.html): syntax, flow scoping, `&&`, `||`.
- [Java Language Specification, Java SE 25 — §15.20.2 Type Comparison Operator instanceof](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.20.2): type checking of `instanceof`.
- [Java Language Specification, Java SE 25 — Scope of a Pattern Variable](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3): scope rules for pattern variables.

**Conclusion:** `obj instanceof Type variable` combines a type test and binding the checked reference to a concretely typed variable. Manual casting becomes unnecessary on the matching path, while **flow scoping** decides where the variable may be used. Always analyze execution paths, not just indentation or operator symbols.