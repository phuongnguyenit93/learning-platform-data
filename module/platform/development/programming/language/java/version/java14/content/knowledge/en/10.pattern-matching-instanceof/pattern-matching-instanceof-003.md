# `instanceof` Syntax with Type and Pattern Variable in Modern Java

## 1. Objectives, versions, and meaning of a type pattern

**Pattern matching for `instanceof`** lets you check whether an object matches a type and, if it does, **immediately declare a variable of that type**. Typical syntax:

```java
if (value instanceof String text) {
    System.out.println(text.length());
}
```

This is an **illustrative code snippet** placed inside a method whose `value` variable has an appropriate reference type (such as `Object value`). `String` is the **pattern type** and `text` is the **pattern variable**. When `value` is a non-`null` `String`, the condition evaluates to `true`, and Java assigns the type-checked reference to `text`. Inside that branch, `text.length()` can be called without casting `(String) value`.

**Version milestone:** This feature appeared in **Java 14 as a preview** (JEP 305), continued in preview in Java 15 (JEP 375), and **became standard in Java 16** (JEP 394). It remains a standard modern Java technique. All runnable examples in this lesson use **Java 17+ standard syntax**, compiled with `javac --release 17`; `--enable-preview` is not needed. Extended patterns added later, such as record deconstruction patterns or experimental primitive features, are separate topics and are not required to understand `instanceof Type variable`.

After this lesson, you will know how to:

1. Read and write `expression instanceof Type variable` expressions accurately.
2. Distinguish a regular `instanceof` expression from the form that declares a pattern variable.
3. Understand runtime checking, `null` values, pattern variable binding, and the variable's static type.
4. Determine pattern variable scope via **flow scoping**, especially in `if`, `else if`, `&&`, `||`, and guard clauses.
5. Use type patterns with classes, interfaces, records, and reifiable generic types.
6. Diagnose common compilation errors and choose appropriate variable names in real code.

## 2. Syntax structure and execution

Stable, standard form on Java 17+:

```java
expression instanceof ReferenceType patternVariable
```

Examples:

```java
value instanceof String text
value instanceof Number number
value instanceof CharSequence chars
value instanceof java.util.List<?> items
```

The lines above are **illustrative expressions**, not full statements to place standalone at the Java file top level. Their parts mean:

- **`expression`**: the expression to test, usually of type `Object`, an interface, a supertype, or a reference type validly convertible to the pattern type.
- **`instanceof`**: the pattern-matching operator. The result of the whole expression is `boolean`.
- **`ReferenceType`**: a compatible reference type, such as `String`, the `CharSequence` interface, a `Product` record, or `List<?>`. On target Java 17, primitive types such as `int` are not used in type patterns.
- **`patternVariable`**: a new variable name declared right inside the pattern, whose **static type is the pattern's type**. The compiler allows using it only where the match is proven to have succeeded.

**Runtime sequence** with `Object value = "Java";`:

1. Evaluate `value` once to obtain the reference.
2. Check that the reference is non-`null` and the actual value is compatible with the pattern type `String`.
3. If incompatible, the `instanceof` expression yields `false`, and no pattern variable is usable on that path.
4. If compatible, the expression yields `true`, and `text` is initialized with the checked reference, carrying static type `String`.
5. Within valid scope, call `String` methods without casting manually.

A pattern variable is **not a new copy of the object**, nor does it make the object immutable. It is a variable with a concrete static type referencing the matched value. The `instanceof` operation only returns a boolean; it does not call processing methods or transform the object.

### 2.1. Comparison with the form without a pattern variable

The type-check-only form remains valid in modern Java:

```java
if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length());
}
```

The type pattern form combines both operations:

```java
if (value instanceof String text) {
    System.out.println(text.length());
}
```

Both can work properly, but the pattern variable form removes repetitive manual casting and lowers the risk of reading the wrong variable or casting to the wrong class. This is an improvement in syntax and type safety; it is **not** a call to a new runtime API that needs importing.

### 2.2. `null`, runtime object, and static type

- `null instanceof String text` evaluates to `false`; `text` cannot be used in the false branch. `instanceof` does not throw `NullPointerException` solely because the operand is `null`.
- `Object value = 42; if (value instanceof Integer number)` can match because the runtime object is an `Integer`.
- `Object value = "hi"; if (value instanceof CharSequence chars)` can match because `String` implements `CharSequence`.
- `Object value = "hi"; if (value instanceof Integer number)` returns `false`; it does not automatically convert the string `"hi"` into a number.
- A pattern variable retains the **static type of the pattern**: `CharSequence chars` exposes `CharSequence` methods. It does not automatically take on type `String` just because the runtime object happens to be a String.
- In Java 17, the target is a **reference type**. For instance, `value instanceof int n` is not part of stable Java 17 type pattern syntax; when you need to check the wrapper, use `Integer number`. Some newer JDK versions have previews for primitive patterns; do not mix them into standard Java 17 examples.

## 3. Complete program: type patterns, `null`, guards, and variable scope

**File `InstanceofPatternDemo.java` — Java 17+:**

```java
import java.util.List;
import java.util.Locale;

public class InstanceofPatternDemo {
    static String describe(Object value) {
        if (value instanceof String text && !text.isBlank()) {
            text = text.strip();
            return "text=" + text + "; length=" + text.length();
        } else if (value instanceof Number number) {
            return "number=" + number.intValue();
        } else if (value == null) {
            return "null";
        }
        return "other";
    }

    static String guarded(Object value) {
        if (!(value instanceof String text)) {
            return "not text";
        }
        return "guard=" + text.toUpperCase(Locale.ROOT);
    }

    static String label(Object value) {
        if (value instanceof String item) {
            return "S:" + item;
        } else if (value instanceof Integer item) {
            return "I:" + item;
        }
        return "unknown";
    }

    static int length(Object value) {
        return value instanceof String s ? s.length() : 0;
    }

    public static void main(String[] args) {
        Object[] inputs = {
            "  Java  ", Integer.valueOf(42), null, List.of("x"), ""
        };

        for (Object input : inputs) {
            System.out.println(describe(input));
        }

        System.out.println(guarded("hello"));
        System.out.println(guarded(10));
        System.out.println(label("Hi"));
        System.out.println(label(21));
        System.out.println(length("abcd"));
        System.out.println(length(null));
    }
}
```

Run in the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 InstanceofPatternDemo.java
java InstanceofPatternDemo
```

**Exact stdout:**

```text
text=Java; length=4
number=42
null
other
other
guard=HELLO
not text
S:Hi
I:21
4
0
```

**Path-by-path explanation:**

- `"  Java  "` matches `String text`, passes `!text.isBlank()`, gets stripped to `"Java"`, and has length 4.
- `Integer.valueOf(42)` does not match `String`, but matches `Number number`. Calling `number.intValue()` returns 42 without casting to `Integer`.
- `null` matches none of the reference type patterns in this example; the `value == null` branch returns `"null"`.
- `List.of("x")` matches neither `String` nor `Number`, so it is classified as `"other"`. The empty string `""` matches `String` but fails `!text.isBlank()`, so it also falls into `"other"`.
- `guarded("hello")` uses a **negated guard clause**. When execution does not enter `return "not text"`, the compiler knows `text` matched and permits its use afterward.
- `label(...)` uses the same name `item` in two `if`/`else if` branches with **disjoint scopes**; the compiler keeps each branch's pattern variable distinct.
- The conditional operator `?:` in `length(...)` uses `s` only in the result branch when the condition matches; `null` returns 0.

**Why does `text = text.strip();` compile?** Since the syntax became standard in Java 16, pattern variables are **not implicitly `final`**. A pattern variable can be reassigned within its valid scope like any other local variable. Still, in code that prioritizes readability, it is often better to introduce a new name (`String normalized = text.strip();`) so you don't obscure the original reference's meaning. If you want the pattern variable to be final, you can write `instanceof final String text`.

## 4. Flow scoping: pattern variable names are only in effect when a match is guaranteed

A pattern variable has **flow-sensitive scope**: Java does not just look at curly braces `{ ... }` to decide usability; the compiler analyzes *control flow* and logical operators. A variable is only in scope where **every possible execution path reaching that point proves the match succeeded**. This is a key mechanism ensuring the variable has a value and the right type.

### 4.1. Inside an `if` branch

```java
if (obj instanceof String text) {
    System.out.println(text.length()); // VALID.
} else {
    // text is not in scope here.
}
// Here too, text cannot be used: the if may not have matched.
```

This is a **snippet inside a method with `Object obj`**. The `instanceof` check must succeed for the `if` body to run, so `text` definitely exists in the true branch. Neither the `else` branch nor the code after `if` has that guarantee.

### 4.2. In `&&`: accessing the pattern variable on the right-hand side is safe

```java
if (obj instanceof String text && text.length() >= 3) {
    System.out.println(text.toUpperCase());
}
```

The `&&` operator **short-circuits**: Java evaluates the right-hand side only if the left-hand side is `true`. Therefore, when evaluating `text.length()`, the pattern variable is definitely initialized, and the compiler allows access. Chaining additional conditions after `&&` remains valid as long as the logical flow guarantees success.

Another issue distinct from flow scoping is **domain values**: `text.length() >= 3` checks length in UTF-16 code units of `String`. If business rules require Unicode code points, you must use the appropriate code point API; pattern matching does not change `String.length()` semantics.

### 4.3. In `||`: do not use the variable directly on the right-hand side

```java
// INVALID — DOES NOT COMPILE.
if (obj instanceof String text || text.length() >= 3) {
    System.out.println("...");
}
```

The right-hand side of `||` runs when the left-hand side is **false**. At that point, there is no guarantee `obj` is a String, so `text` is unavailable. For the goal “is a String and long enough”, change it to `&&`:

```java
if (obj instanceof String text && text.length() >= 3) {
    System.out.println(text);
}
```

If you need a condition for “**not a String or a blank String**”, you can write:

```java
if (!(obj instanceof String text) || text.isBlank()) {
    System.out.println("not a nonblank String");
}
```

In the latter example, the right-hand side executes only when the negated left-hand side is false, meaning the **pattern match succeeded**. This illustrates control-flow-based scoping rather than a rule that “any `||` is wrong”. Analyze which conditions guarantee the variable matched.

### 4.4. Negation `!` and guard clauses

```java
static int safeLength(Object obj) {
    if (!(obj instanceof String text)) {
        return -1;
    }
    return text.length();
}
```

This is a **syntactically standalone illustrative method** placed inside a class. When execution reaches `return text.length();`, the `if` branch did not run (or terminated with `return -1`). Thus the compiler can prove `obj instanceof String text` is true and allows using `text` after `if`.

If the negated body **does not definitely terminate** (for instance, it only logs and continues), the compiler cannot bring `text` into scope afterward. The same idea applies when negation is paired with another valid exit path like `throw` or control-flow constructs defined by the JLS.

### 4.5. In the conditional operator `?:`

```java
int count = obj instanceof String s ? s.length() : 0;
```

The branch after `?` runs only if the condition is true, so `s` is available in that branch. Moving `s.length()` to the part after `:` is invalid because that is the branch when the match is false.

**Remember:** a pattern variable is in scope **where a match is proven**, not on “every line after a statement containing `instanceof`”. When refactoring `if` statements and Boolean logic, always recheck the paths guaranteeing the match.

## 5. Pattern matching with classes, interfaces, and records

`instanceof Type variable` checks **runtime type compatibility**, not just an exact class name. The pattern type can be a class, an interface, or a record (since records are classes).

**File `ShapePatternDemo.java` — Java 17+:**

```java
interface Shape {}

record Rectangle(double width, double height) implements Shape {}
record Circle(double radius) implements Shape {}

public class ShapePatternDemo {
    static String describe(Shape shape) {
        if (shape instanceof Rectangle rectangle) {
            return "rectangle area=" +
                   rectangle.width() * rectangle.height();
        }
        if (shape instanceof Circle circle) {
            return "circle radius=" + circle.radius();
        }
        return "unknown";
    }

    public static void main(String[] args) {
        System.out.println(describe(new Rectangle(3, 4)));
        System.out.println(describe(new Circle(2)));
        System.out.println(describe(null));
    }
}
```

```bash
javac --release 17 -encoding UTF-8 ShapePatternDemo.java
java ShapePatternDemo
```

**Exact stdout:**

```text
rectangle area=12.0
circle radius=2.0
unknown
```

`rectangle` has static type `Rectangle`, so the `width()` and `height()` accessors can be used without casting. Likewise, `circle` has type `Circle`. Both records implement `Shape`, letting the method accept a general `Shape` input and handle it according to its runtime type.

**Distinction from record patterns:** `shape instanceof Rectangle rectangle` only **tests the type and binds the whole object**. It **does not** directly extract components using `Rectangle(var w, var h)`. Record deconstruction patterns belong to pattern matching capabilities standardized in a later release (Java 21) and are a different topic. This lesson only requires type patterns, which have been stable since Java 16.

### 5.1. Interface types as patterns

```java
if (obj instanceof CharSequence chars) {
    System.out.println(chars.length());
}
```

When `obj` is a `String` or `StringBuilder`, the expression can match because both implement `CharSequence`. The variable `chars` has static type **`CharSequence`**. Consequently, only `CharSequence` operations (or general `Object` methods) are directly allowed; you cannot call `chars.strip()` because `strip()` is not part of that interface.

Interface-based patterns help avoid unnecessary coupling to a specific implementation. Choose `String` only if you genuinely need the `String` API.

## 6. Generic types: distinguishing `List<?>` and `List<String>`

Java generics use **type erasure** at runtime. Therefore, an `instanceof` check cannot assume that simply seeing the object is a `List` proves every element inside it is a `String`.

**File `ListPatternDemo.java` — Java 17+:**

```java
import java.util.List;

public class ListPatternDemo {
    public static void main(String[] args) {
        Object input = List.of("alpha", "beta");

        if (input instanceof List<?> items) {
            System.out.println("size=" + items.size());

            Object first = items.get(0);
            if (first instanceof String text) {
                System.out.println("first=" + text);
            }
        }
    }
}
```

```bash
javac --release 17 -encoding UTF-8 ListPatternDemo.java
java ListPatternDemo
```

**Exact stdout:**

```text
size=2
first=alpha
```

Here, `List<?>` is a **reifiable** parameterized type using an unbounded wildcard, so runtime can verify whether the object is a `List`. `items` has type `List<?>`; each extracted element has type `Object`, so we check further with `instanceof String text` when `String` processing is needed.

**Intentionally invalid example:**

```java
// DOES NOT COMPILE with Object input on Java 17.
if (input instanceof List<String> strings) {
    System.out.println(strings.size());
}
```

Because of erasure, the `String` type argument cannot be safely checked as required by the cast here; the compiler rejects it. Do not replace it with an unchecked cast to make the code look verified. If you need a `List<String>`, validate each element or design the API to accept the parameterized type from the start.

Some other patterns can use parameterized types when the conversion is **safe and checkable** under the corresponding JLS rules; the key point is that **not every generic combination is valid in `instanceof`**.

## 7. Pattern types, pattern variables, and naming rules

### 7.1. Pattern variable names can be reused in disjoint scopes

In `InstanceofPatternDemo.label(...)`:

```java
if (value instanceof String item) {
    return "S:" + item;
} else if (value instanceof Integer item) {
    return "I:" + item;
}
```

The two `item` variables exist only in their respective branches. Java permits reusing the same name here because their scopes do not overlap. However, if the branches are long or have easily confused types, descriptive names like `text` and `number` are easier to review.

### 7.2. Do not reuse a name already in scope

```java
// DOES NOT COMPILE.
String text = "outer";
if (obj instanceof String text) {
    System.out.println(text);
}
```

The second pattern variable collides with the local variable `text` already in scope, and the compiler reports a duplicate variable definition. This has nothing to do with the runtime object; the error occurs at compile time.

**Fix:** rename the pattern variable (for example, `matchedText`) or adjust the scopes so the two declarations do not conflict. Avoid vague names like `s` when multiple patterns appear close together.

### 7.3. Pattern variables are not implicitly `final`

```java
if (obj instanceof String text) {
    text = text.strip(); // Valid in Java 16+.
    System.out.println(text);
}
```

Conversely, you can mark it explicitly:

```java
if (obj instanceof final String text) {
    // text = text.strip(); // Error: declared final.
    System.out.println(text.strip());
}
```

Both examples are **snippets inside a method with `obj`**. Allowing reassignment of pattern variables is the **current standard behavior** (JEP 394), differing from early preview documentation. Whether to use `final` depends on your codebase conventions and whether you want to preserve the variable binding; do not mistake `final` for meaning the referenced object itself is deeply immutable.

### 7.4. A type pattern requires a compatible type to check

The compiler must prove that checking/casting from the operand's static type to the pattern type is valid. For example, testing a `String` against an unrelated class produces a compile-time error. Do not assume `instanceof` can attempt arbitrary conversions between any two Java types, such as parsing a `String` into a `Number`.

**Version compatibility note:** some rules around *unconditional patterns* (patterns where the operand's static type is already completely compatible with the target type) changed after Java 17; for example, `String s = ...; s instanceof String t` does not compile under `--release 17`, but is valid in some newer JDKs such as JDK 24. To keep the examples in this lesson stably compatible with Java 17+, they use `Object`, `Shape`, or a supertype/interface when testing type patterns. Do not treat a compiler error in an older release as an unchanging rule across all modern Java versions.

## 8. When should type patterns be used in real code?

### 8.1. Handling inputs with general types

When an API legitimately takes `Object` or values from a polymorphic source, type patterns cleanly and safely classify them:

```java
static String summarize(Object input) {
    if (input instanceof String text) {
        return text.strip();
    }
    if (input instanceof Number number) {
        return "number=" + number;
    }
    return "unsupported";
}
```

The snippet above is an **illustrative method that must be placed inside a class**. For nullable data, non-matching cases fall through to the last branch. If you need to distinguish `null` from unsupported types, explicitly check `input == null` before or after the patterns.

### 8.2. Dispatching via interfaces or polymorphism

If you have a stable class hierarchy, it is usually better to prefer polymorphic methods or a common API over an ever-growing chain of `if (obj instanceof A a) ... else if (...)`. Use type patterns when you genuinely need to branch on runtime structure, at integration boundaries, or when the classification logic is short and clear.

### 8.3. Combined conditions with validation

```java
if (input instanceof String email && email.contains("@")) {
    process(email);
}
```

This is an illustrative snippet in a scope containing `process(String)`. `instanceof` only proves `input` is a `String`; `contains("@")` is a minimal check and **is not sufficient to validate an email address**. Separating type checking from business validation avoids overloading pattern matching with responsibilities it does not have.

### 8.4. Guard clauses for short methods

```java
static int lengthOrMinusOne(Object value) {
    if (!(value instanceof String text)) {
        return -1;
    }
    return text.length();
}
```

This style rejects invalid inputs early and keeps the main path flat. That `text` is in scope after `if` is the result of compiler control-flow analysis; no second cast is required.

## 9. Common errors and fixes table

| Symptom | Cause | Fix |
| --- | --- | --- |
| `cannot find symbol: text` in `else` | Pattern is not guaranteed to match in that branch | Use the variable only on paths where the match is true |
| `cannot find symbol` after a regular `if` | Flow after `if` can come from both true and false paths | Keep logic inside the true branch or use a `return`/`throw` guard |
| Pattern variable error on right side of `\|\|` | Right-hand side executes when the preceding match is false | Use `&&`, or structure negation to guarantee a match |
| `Object cannot be safely cast to List<String>` | Generic type argument cannot be safely checked after erasure | Use `List<?>`, then check each element |
| `variable ... is already defined` | Pattern variable name collides with a local variable in scope | Rename or isolate into a valid scope |
| `incompatible types` with pattern type | Compiler knows the source type cannot validly convert to the target type | Pick a pattern matching the actual type relationship |
| Gets `false` even though runtime object is non-null | Runtime type does not match the pattern | Check the right type or use a common interface |
| Confusing `null` with a wrong-type object | `null` does not match normal type patterns | Handle `null` separately if business logic needs it |
| Still writing a cast after the pattern | Redundant operation, harder to read | Use the pattern variable directly with its compiler-verified type |
| Using Java 14 preview flags in a JDK 17+ project | Confusing the preview milestone with standardization | Use standard Java 16+ syntax and remove preview flags |

For snippets marked **DOES NOT COMPILE** above, the goal is to observe compiler diagnostics; do not add them at the same time to the main programs that have fixed stdout expectations.

## 10. Practice exercises and guided answers

1. **Basics:** write a method accepting `Object`; if it is a `String`, return its length; otherwise, return `-1`. Use `instanceof String text` without manual casting.
2. **Null:** given `Object value = null`, explain the value of `value instanceof String s` and why no `NullPointerException` occurs.
3. **Combined conditions:** write `if (obj instanceof String s && s.length() > 5)`. Explain why `s` is valid on both the right-hand side and inside the true branch.
4. **Fix the bug:** find the error in `obj instanceof String s || s.length() > 5`. Propose at least one valid expression matching “is a String and long”.
5. **Guard clause:** use `if (!(obj instanceof String s)) return;` and then use `s` in subsequent statements. Explain the control-flow guarantee.
6. **Independent branches:** write `if (obj instanceof String x) ... else if (obj instanceof Integer x) ...`, and analyze why the same name can be reused when scopes do not overlap.
7. **Generics:** write a check `obj instanceof List<?> items`, read elements, and use the `String text` pattern to test each element before calling `String` APIs.
8. **Record:** declare `record Person(String name)` and a method accepting `Object`; use `obj instanceof Person person` and call `person.name()`.
9. **Avoid name collision:** declare a local variable `String s` and try declaring `instanceof String s`; use the compiler error to locate the scope conflict and fix it.
10. **Versions:** explain why a project compiled with `--release 17` does not need `--enable-preview`, even though the feature was introduced in Java 14.

**Answer hints:** (1) true branch returns `text.length()`; (2) reference type patterns do not match `null`; (3) `&&` short-circuits, so the right-hand side runs only on match; (4) replace `||` with `&&`; (5) when the negated branch exits early, subsequent lines are reachable only from a successful match; (6) flow scopes are disjoint; (7) check elements individually due to erasure; (8) a record is a class so type patterns apply; (9) a pattern variable cannot shadow a local in the same scope; (10) standardized in Java 16.

## 11. Official sources and takeaways

- **OpenJDK JEP 305 — Pattern Matching for `instanceof` (Preview):** first preview in Java 14: https://openjdk.org/jeps/305
- **OpenJDK JEP 394 — Pattern Matching for `instanceof`:** standard syntax and semantics since Java 16, including changes to pattern variables: https://openjdk.org/jeps/394
- **Oracle Java 17, Pattern Matching for `instanceof`:** explanation of examples, `&&`, `||`, guards, and flow scoping: https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html
- **Oracle Java 16, Language Changes:** confirms standard milestone in Java 16 after the Java 14 preview: https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html
- **Java Language Specification SE 25, §15.20.2:** syntax and `instanceof` testing rules: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.20.2
- **JLS SE 25, §6.3.1 and §6.3.2:** pattern variable scope depending on conditions and control flow: https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3.1
- **JLS SE 25, §14.30:** definitions of type patterns and pattern variables: https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.30

**Takeaway:** `value instanceof Type variable` both tests the runtime type and **binds a variable with static type `Type`** when the match succeeds. The pattern variable can only be used where the compiler proves the match succeeded. In Java 17+, use standard type patterns to eliminate repetitive casts, while still checking `null` values, generic type safety, and business conditions separately.