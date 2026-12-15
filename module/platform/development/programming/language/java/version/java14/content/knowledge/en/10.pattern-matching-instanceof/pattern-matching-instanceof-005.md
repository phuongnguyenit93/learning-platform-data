# Static Type of a Pattern Variable After Matching with instanceof

## 1. A pattern variable has a static type at compile time

Pattern matching for the `instanceof` operator lets you **check a type and declare a typed variable in the same expression**:

~~~java
Object input = "Java";

if (input instanceof String text) {
    System.out.println(text.toUpperCase()); // JAVA
}
~~~

There are **three distinct pieces of information** in this code that must be distinguished:

- **Static type of the source expression `input`:** `Object`, because of the declaration `Object input`. The fact that the variable currently references a string does not change that declaration.
- **Type named in the type pattern:** `String` in `instanceof String text`. The check verifies at runtime whether the object is compatible with `String`.
- **Static type of the pattern variable `text` after matching:** **`String`**, matching the exact type written in the pattern. The compiler allows valid `String` methods like `toUpperCase()` or `strip()` without casting.

**Core rule: in the type pattern `T name`, the pattern variable `name` has static type `T`.** This type is determined at compile time, **not inferred from the object's concrete runtime class**.

This feature has been standard since **Java 16 (JEP 394)** and is used directly on **Java 17+**. Even though the topic appears in the Java 14 track, you do not need to rely on old preview releases; all examples run on Java 17 or later without `--enable-preview`.

## 2. Why distinguish static type from runtime type?

Example:

~~~java
Object value = new StringBuilder("hello");

if (value instanceof CharSequence chars) {
    System.out.println(chars.length()); // 5
}
~~~

At runtime, the actual object has class `StringBuilder`. However, `chars` has **static type `CharSequence`**, because the pattern is written as `CharSequence chars`. The compiler knows `CharSequence` declares `length()`, `charAt()`, and `subSequence()`, so it permits calling those methods.

However:

~~~java
Object value = new StringBuilder("hello");

if (value instanceof CharSequence chars) {
    System.out.println(chars.length()); // Valid.
    // chars.append("!");               // Compile error.
}
~~~

`append()` is part of the `StringBuilder` API, not the `CharSequence` API. Java does not grant permission to call a subtype's methods merely because the current test data happens to be that subtype.

If business logic genuinely needs `StringBuilder`-specific operations, match a narrower type:

~~~java
if (value instanceof CharSequence chars) {
    if (chars instanceof StringBuilder builder) {
        builder.append("!");
        System.out.println(builder.toString());
    }
}
~~~

`chars` still has static type `CharSequence`; the new variable `builder` has static type `StringBuilder`. The check does not clone or convert the object: both variables can reference the exact same runtime object.

### Visual comparison

| Object/variable | Static type | Runtime type in example | API permitted by compiler |
| --- | --- | --- | --- |
| `value` | `Object` | `StringBuilder` | Valid members of `Object` |
| `chars` | `CharSequence` | `StringBuilder` | Valid members of `CharSequence` |
| `builder` | `StringBuilder` | `StringBuilder` | Valid members of `StringBuilder` |

A variable typed as an interface or superclass can still hold a subtype object; that **does not** cause the compiler to silently change the variable's declared type.

## 3. Even overloads are selected by static type

The difference goes beyond calling methods on the object itself. Java selects **overloaded** methods using compile-time expression types:

~~~java
static String choose(Object value) {
    return "Object";
}

static String choose(CharSequence value) {
    return "CharSequence";
}

static String choose(String value) {
    return "String";
}
~~~

Assuming these methods reside in a class, suppose we call:

~~~java
Object input = "java";

if (input instanceof CharSequence chars) {
    System.out.println(choose(chars)); // CharSequence
    System.out.println(choose(input)); // Object

    if (chars instanceof String text) {
        System.out.println(choose(text)); // String
    }
}
~~~

`input`, `chars`, and `text` can all point to **the same `String` object**. Yet the compiler sees the types **`Object`, `CharSequence`, and `String`** respectively, and therefore picks different overloads. This clearly demonstrates that “a pattern variable has the pattern's static type”, rather than a runtime type inferred line by line.

Do not confuse **overloading** (selecting a signature by static type) with **overriding** (invoking a polymorphic implementation based on the runtime object for overridden instance methods). Pattern matching does not alter these foundational rules.

## 4. Comparison with instanceof plus manual cast

Traditional approach:

~~~java
Object input = "Java";

if (input instanceof String) {
    String text = (String) input;
    System.out.println(text.length());
}
~~~

Type pattern approach:

~~~java
Object input = "Java";

if (input instanceof String text) {
    System.out.println(text.length());
}
~~~

Both approaches give `text` static type `String` in the corresponding branch. The modern approach is more concise and avoids repeating type information between the check and the cast. It also prevents accidentally checking one type and casting to another.

**Not a smart-cast of the source variable:** in the example above, `input` continues to have type `Object`. Only `text` has static type `String`:

~~~java
if (input instanceof String text) {
    System.out.println(text.length());  // Valid.
    // System.out.println(input.length()); // Invalid.
}
~~~

Good practice is to **use the matched pattern variable directly** instead of casting the source variable again.

## 5. Control-flow scope of a pattern variable (flow scoping)

A pattern variable can only be used where the compiler knows the pattern **matched and the variable has a value**. Thus its scope depends not just on curly braces, but also on boolean flow and reachable branches.

### 5.1. Successful if branch

~~~java
static void showLength(Object input) {
    if (input instanceof String text) {
        System.out.println(text.length()); // Valid.
    } else {
        // Cannot use text in the else branch.
    }

    // Cannot use text here when both branches continue.
}
~~~

`text` has static type `String` **wherever it is in scope**. Type correctness and whether usage is allowed at a given position are **two independent questions**.

### 5.2. The && operator

~~~java
static boolean isLongEnough(Object input) {
    return input instanceof String text && text.length() >= 4;
}
~~~

`&&` short-circuits: the right-hand side is evaluated only when the left-hand side is true. Therefore, `text` is initialized, has type `String`, and is validly used on the right-hand side.

### 5.3. The || operator — intentionally invalid example

~~~java
static boolean incorrect(Object input) {
    return input instanceof String text || text.isBlank();
    // Compile error: right-hand side may run when instanceof is false.
}
~~~

The right-hand side of `||` can run when the left-hand side is **false** — precisely when `text` has not matched. The variable cannot be used here. If you mean “is a non-blank string”, use `input instanceof String text && !text.isBlank()`.

### 5.4. Negation and early return

~~~java
static String upperOrNA(Object input) {
    if (!(input instanceof String text)) {
        return "N/A";
    }
    return text.strip().toUpperCase();
}
~~~

If execution reaches the final `return`, the non-matching path has already exited the method. Java knows `text` matched, so it permits using it **after** the `if` statement. The variable keeps static type `String` as declared.

If the negated branch merely prints a message and falls through, that conclusion no longer holds; the compiler will forbid using the pattern variable at any point reachable when the test fails.

### 5.5. Inside the ternary operator

~~~java
static int lengthOrMinusOne(Object input) {
    return input instanceof String text ? text.length() : -1;
}
~~~

`text` is used in the `?` branch when the match is true; it is not available in the `:` branch when the match is false.

## 6. Standalone runnable program on Java 17+

File: **`PatternStaticTypeDemo.java`**. This example illustrates static type, runtime class, overloading, and flow scoping together.

~~~java
import java.util.Locale;

public class PatternStaticTypeDemo {

    static String choose(Object value) {
        return "Object";
    }

    static String choose(CharSequence value) {
        return "CharSequence";
    }

    static String choose(String value) {
        return "String";
    }

    static void inspect(Object value) {
        if (value instanceof CharSequence text) {
            System.out.println(
                    "runtime=" + text.getClass().getSimpleName()
            );
            System.out.println("length=" + text.length());
            System.out.println("overload=" + choose(text));
            System.out.println("original=" + choose(value));

            if (text instanceof String string) {
                System.out.println(
                        "upper=" + string.toUpperCase(Locale.ROOT)
                );
                System.out.println("narrow=" + choose(string));
            }
            return;
        }

        if (value instanceof Number number) {
            System.out.println("number=" + number.doubleValue());
            return;
        }

        System.out.println("unmatched");
    }

    static String normalize(Object value) {
        if (!(value instanceof String text)) {
            return "N/A";
        }
        return text.strip().toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        inspect("java");
        inspect(new StringBuilder("abc"));
        inspect(Integer.valueOf(42));
        inspect(null);

        System.out.println("normalized=" + normalize("  sdk  "));
        System.out.println("normalized-null=" + normalize(null));
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac -encoding UTF-8 PatternStaticTypeDemo.java
java PatternStaticTypeDemo
~~~

Expected output:

~~~text
runtime=String
length=4
overload=CharSequence
original=Object
upper=JAVA
narrow=String
runtime=StringBuilder
length=3
overload=CharSequence
original=Object
number=42.0
unmatched
normalized=SDK
normalized-null=N/A
~~~

**Explanation:**

1. `inspect("java")`: `value` has type `Object`, `text` has type `CharSequence`; the runtime object is `String`. `choose(text)` picks the `CharSequence` overload, whereas `choose(value)` picks the `Object` overload. After matching the subtype, `string` has type `String` and `choose(string)` picks the `String` overload.
2. `inspect(new StringBuilder("abc"))`: the pattern variable's static type is still `CharSequence`, while the printed runtime class is `StringBuilder`. `StringBuilder` is not a `String`, so `upper` and `narrow` are not printed.
3. `inspect(Integer.valueOf(42))`: does not match `CharSequence` but matches `Number`. `number` has static type `Number` and supports calling `doubleValue()`, printing `42.0`.
4. `inspect(null)`: `null` does not match any type pattern, so it prints `unmatched`.
5. `normalize` uses negation and early `return`. When execution reaches the final line, `text` is definitely a `String` and can call `strip()` and `toUpperCase(Locale.ROOT)`.

This program **compiles standalone** when saved to the matching filename on JDK 17 or later; it uses no external libraries.

## 7. Errors when the expression's static type is already too specific

Pattern matching `instanceof` was standardized with a compile-time check: if the tested expression's static type is already a subtype of type `T` in the type pattern, the pattern test is considered redundant and **invalid**.

~~~java
String name = "Java";

// Intentionally invalid code:
// if (name instanceof String text) {
//     System.out.println(text.length());
// }
~~~

`name` already has static type `String`; there is no need for a second `String` pattern variable. If you need null protection, check `name != null` and then call `name.length()`.

Pay special attention to `var`:

~~~java
var first = "java";     // Compiler infers static type String.
Object second = first;  // Static type Object.

// if (first instanceof String s) { } // Error: redundant test.
if (second instanceof String s) {     // Valid.
    System.out.println(s.length());
}
~~~

`var` does not mean a variable's type changes depending on the runtime object. It only instructs the compiler to **infer a static type** from the initializer.

Similarly, the compiler can reject a type pattern that can never succeed because the expression's static type and the pattern type are incompatible classes:

~~~java
Integer number = 42;
// if (number instanceof String text) {} // Compile error.
~~~

If the program genuinely receives multiple data types, accept an appropriate supertype/interface at the entry point and check concretely where needed, rather than forcing an impossible test.

## 8. Generic type patterns: distinguishing static type and type erasure

When the source is `Object`, you cannot directly verify that a value is a `List<String>` using a normal type pattern because generic type arguments are not sufficiently retained at runtime:

~~~java
Object input = java.util.List.of("a", "b");

if (input instanceof java.util.List<?> items) {
    Object first = items.get(0);
    System.out.println(first); // a
}

// Intentionally does not compile with Object input:
// if (input instanceof java.util.List<String> names) {}
~~~

In the matched branch, `items` has static type **`List<?>`**. The type of value safely readable from `get(0)` is `Object`; the compiler does not infer that all elements are Strings just because the sample data contains strings.

If you need `String` APIs, check each element further:

~~~java
Object first = items.get(0);

if (first instanceof String text) {
    System.out.println(text.toUpperCase());
}
~~~

This snippet uses `items` declared in the preceding branch, so it is a **continuation illustration in the same scope**, not a standalone program.

Key point to remember: a pattern variable having static type `List<?>` **does not prove at all that element types** are `String`. In production code, validate the data structure, schema, or element contents as required. Certain generic contexts have other specific conversion rules; do not claim every parameterized type pattern is invalid, though testing `Object instanceof List<String>` as above is invalid.

## 9. Are pattern variables final?

In Java 16+ and Java 17+, pattern variables are **not `final` by default**. Within valid scope, you can reassign them a value compatible with their **declared static type**:

~~~java
Object input = " Java ";

if (input instanceof String text) {
    text = text.strip();
    System.out.println(text); // Java
}
~~~

`text`'s static type remains `String`; you cannot assign a `StringBuilder` to `text`. Reassignment does not turn the source variable `input` into a `String`, nor does it mutate the old `String` object.

For maintainable code, it is often better to treat the pattern variable as the **checked value**, and introduce a `normalized` variable when expressing a new transformation step:

~~~java
if (input instanceof String text) {
    String normalized = text.strip();
    System.out.println(normalized);
}
~~~

Do not rely on restrictions from old preview builds; non-final-by-default behavior is part of the standard design.

## 10. Null, name scope, and common mistakes

- **Null does not match a type pattern:** `input instanceof String text` is `false` when `input == null`. No `text` variable is initialized when the test fails.
- **Do not assume a runtime subtype:** if the pattern is `Number n`, `n` has static type `Number`, even if the object is `Integer`, `Long`, or `Double`. Call only `Number` APIs, or match a subtype further if needed.
- **Do not use the pattern variable on the failing branch:** the `else` of a positive test does not have the pattern variable; the right-hand side of `||` does not automatically have it either.
- **Do not overuse casts:** `if (input instanceof String text) { ((String) input).length(); }` compiles and runs, but repeats an unnecessary cast and hurts consistency.
- **Do not reuse a name already in the same scope:** a new pattern variable can collide with a local variable already in scope. Choose short, meaningful names.
- **Do not treat scope as merely curly braces:** after a guard clause ending the failing path with `return`, the variable can be used outside the `if` block.
- **Do not view `instanceof` as an object-creation mechanism:** on match, the pattern variable receives a reference to the tested object without creating a copy.

Review table:

| Syntax | Pattern variable static type | Usable at the stated location? |
| --- | --- | --- |
| `input instanceof String s`, inside true branch | `String` | Yes |
| `input instanceof CharSequence cs`, inside true branch | `CharSequence` | Yes |
| `input instanceof String s && s.length() > 1` | `String` | Yes, on the right-hand side of `&&` |
| `input instanceof String s \|\| s.isBlank()` | `String` by declaration, but not guaranteed matched | No, compile error |
| `if (!(input instanceof String s)) return;` then use `s` | `String` | Yes, on the path continuing after the guard |
| `input instanceof List<?> list` | `List<?>` | Yes on match; retrieved elements do not become `String` automatically |

## 11. Review checklist

1. Identify the **static type of the source expression**: `Object`, superclass, interface, or a type inferred from `var`?
2. Look at **type `T` in the type pattern**: that is the pattern variable's static type, not necessarily the runtime class always present.
3. Are the methods you want to call actually declared on `T` or its supertypes? If not, change the design or match a suitable subtype pattern.
4. Is the pattern variable used only where **definitely matched**? Check `if`, `&&`, `||`, negation, and early return.
5. Is the pattern redundant because the source expression already has a static type that is a subtype of `T`?
6. Are there `null` or type-erasure constraints that need handling?
7. Can the pattern variable replace re-casting the source variable?
8. If overloading is involved, do you understand that Java chooses the signature by the **static type** of the passed variable?

## 12. Practice exercises

**Exercise 1 — Static type differs from runtime type.** Given `Object x = new StringBuilder("abc");` and `if (x instanceof CharSequence s)`. Write down the static type of `x`, `s`, the runtime class, and why `s.append("!")` does not compile. Answer: `Object`, `CharSequence`, `StringBuilder`; `append` is not part of the `CharSequence` API.

**Exercise 2 — Overload resolution.** Using the three methods `choose(Object)`, `choose(CharSequence)`, `choose(String)` from section 6, predict the output of `choose(x)`, `choose(s)`, and `choose(text)` when `x` has type `Object`, `s` is a `CharSequence` pattern variable, and `text` is a `String` pattern variable. Answers in order: `Object`, `CharSequence`, `String`.

**Exercise 3 — Boolean scoping.** Find the error in `x instanceof String s || s.length() == 0`. Rewrite it to check “x is a non-empty string” using `&&`. Suggested answer: `x instanceof String s && !s.isEmpty()`.

**Exercise 4 — Guard clause.** Write `static String sanitize(Object x)` returning `"unknown"` if not a `String`; if a `String`, call `strip()` and uppercase it. Use `if (!(x instanceof String s)) return "unknown";` and then use `s` afterward.

**Exercise 5 — var and type tests.** Compare `var a = "hello";` with `Object b = "hello";`: why is `a instanceof String s` rejected while `b instanceof String s` is valid? Answer: the inferred static type of `a` is `String`; that of `b` is `Object`.

**Exercise 6 — List<?>.** Given `Object value = List.of("x");`, use `instanceof List<?> list` and check `list.get(0) instanceof String s` to call `s.toUpperCase()`. Explain why `List<?>` does not verify element types on its own.

## 13. Official documentation

- [Oracle: Pattern Matching for instanceof (Java 17)](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html) — type patterns and flow scoping.
- [OpenJDK JEP 394: Pattern Matching for instanceof](https://openjdk.org/jeps/394) — standardized in Java 16, type-pattern and pattern-variable checking rules.
- [Java Language Specification §14.30: Patterns (Java 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.30) — specification of type patterns and pattern variable types.
- [Java Language Specification §6.3: Scope of a Declaration (Java 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3) — flow scoping of pattern variables.
- [Java Language Specification §15.20.2: Type Comparison Operator instanceof (Java 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.20.2) — type checking and validity of `instanceof`.