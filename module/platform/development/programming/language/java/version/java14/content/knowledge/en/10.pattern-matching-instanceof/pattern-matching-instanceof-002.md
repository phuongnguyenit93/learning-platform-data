# From Java 14 Preview to Standard `instanceof` Type Patterns in Java 16

> **Module:** Java 14 — **`instanceof` Patterns**. Pattern matching for `instanceof` was introduced in Java 14 as a **preview** feature (JEP 305), previewed again in Java 15 (JEP 375), and became a **standard feature in Java 16 (JEP 394)**. This lesson teaches only the **standardized syntax and semantics that still apply to modern Java**. Use a currently maintained JDK such as JDK 21 or 25; the examples use `javac --release 17` and **do not require legacy JDK 14 or `--enable-preview`**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Understand why traditional `instanceof` typically requires a cast, whereas a **type pattern** both tests and declares a typed variable.
2. Accurately explain the history **Java 14 preview → Java 15 preview → standard in Java 16**, without continuing to rely on preview workflows or flags from older docs.
3. Use `if (value instanceof String text)` to handle the runtime type cleanly without manual casting.
4. Understand **flow scoping**: a pattern variable can only be used where the compiler determines the pattern has matched, including in logical expressions and after guard clauses.
5. Handle `null`, mismatched types, interfaces/superclasses, and generic data safely.
6. Identify compile-time errors caused by redundant type tests, out-of-scope variable usage, or uncheckable generic patterns.
7. Distinguish **`instanceof` type patterns** (Java 16) from **record patterns** and **pattern matching in `switch`** (standardized in Java 21).
8. Run standalone examples on a supported Java toolchain.

## 2. Standardization milestones: what knowledge is still used today?

| Milestone | Status | Significance for learning today |
| --- | --- | --- |
| Java 14 — JEP 305 | **First preview** for pattern matching with `instanceof` | Historical origin; not yet standardized in Java 14. |
| Java 15 — JEP 375 | **Second preview** | Still experimental; do not treat old preview guidelines as current usage rules. |
| Java 16 — JEP 394 | **Standard** | `instanceof Type variable` becomes stable Java syntax, requiring no preview flag. |
| Java 17/21/25 and newer releases supporting the language feature | Continued support for standard syntax | Learn and run on a maintained JDK matching your project's target version. |

In Java 16, two technical details were finalized:

- A pattern variable is **no longer implicitly `final`**. It behaves like a local variable with respect to reassignment, though clear code still often benefits from not mutating it.
- The compiler rejects a **redundant pattern check when the static type of the left-hand expression is already a subtype of the target type**: for example, a variable statically typed as `String` tested with `instanceof String s`. When you only need to call methods of an already-known type, use the existing variable directly.

Follow the final Java 16+ rules, and do not use `--enable-preview` for this feature. The module name **Java 14** only indicates where the feature was introduced; it **does not require installing or running end-of-support JDK 14**.

## 3. Standard type pattern syntax

General form:

~~~java
expression instanceof ReferenceType variable
~~~

This is a **syntax template**, not a standalone compilable program.

- `expression`: the value to type-test, such as a parameter of type `Object`.
- `ReferenceType`: a reference type permitted by Java rules, such as `String`, `Number`, the `CharSequence` interface, a `Point` record, or an array type.
- `variable`: the **pattern variable**, initialized only when the runtime value matches the type.
- The entire test returns a `boolean`. When `true`, Java has established that `variable` has the required type, eliminating manual casting.

Snippet inside a method:

~~~java
Object value = "Java";
if (value instanceof String text) {
    System.out.println(text.length());
}
~~~

When `value` holds `"Java"`, the true branch runs and `text.length()` returns 4. `text` is a `String`. No `String text = (String) value;` is needed.

If the value is `null` or not compatible with `String`, the pattern does not match; `text` cannot be used on the non-matching path. That is a **compiler safety constraint**, not a cast that always succeeds.

## 4. Comparing traditional type checking and type patterns

The traditional form is still valid Java:

~~~java
if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length());
}
~~~

The standard form with a type pattern, Java 16+:

~~~java
if (value instanceof String text) {
    System.out.println(text.length());
}
~~~

These are two **code snippets** with the same purpose. In the old form, the developer repeats `String` and keeps the cast synchronized with the test. The type pattern form directly expresses **check type + declare variable of that type on match**.

Type patterns reduce the risk of copy/paste type mismatches between `instanceof` and the cast, though they do not mean every cast in a program disappears. Only paths proven by the compiler to match may use the variable.

### Example 1: standalone program

Create the file **`InstanceofBasicsDemo.java`**:

~~~java
public class InstanceofBasicsDemo {
    static String describe(Object value) {
        if (value instanceof String text) {
            return "text(" + text.length() + "): " + text;
        }
        if (value instanceof Integer number) {
            return "integer x2: " + (number * 2);
        }
        if (value == null) {
            return "null";
        }
        return "other";
    }

    public static void main(String[] args) {
        System.out.println(describe("Java"));
        System.out.println(describe(21));
        System.out.println(describe(null));
        System.out.println(describe(3.5));
    }
}
~~~

Compile and run on JDK 21 or 25 supporting `--release 17`:

~~~bash
javac --release 17 InstanceofBasicsDemo.java
java InstanceofBasicsDemo
~~~

**Exact stdout:**

~~~text
text(4): Java
integer x2: 42
null
other
~~~

Explanation: `"Java"` is a `String`, so `text` is created; `21` is autoboxed to `Integer` when passed to the `Object` parameter; `null` does not match a reference type pattern; `3.5` is a `Double`, so it does not match `Integer`. Note the distinction between the **static type `Object` of the parameter** and the **runtime type of each value**.

## 5. Flow scoping: a pattern variable is only present when definitely matched

The *scope* of a pattern variable depends on **control flow**. Given:

~~~java
if (value instanceof String text) {
    System.out.println(text.length()); // Valid
} else {
    System.out.println("not a string");
    // text is not available in this branch
}
~~~

If the value is not a `String`, the `else` branch runs and `text` is uninitialized. Therefore, `text` cannot be used in the `else` branch or immediately after the `if` if both true and false paths can continue to that point.

Diagram:

~~~text
value instanceof String text
            |
       +----+----+
     true       false
       |          |
 text is      text is not
 initialized  initialized
       |          |
  use text    cannot use text
~~~

This is called **flow scoping**: the compiler brings the variable into scope wherever the pattern is **definitely matched**. Determining scope is not as simple as “the variable exists in every braced block after `instanceof`”.

### Example 2: multiple types, separate branches

Create the file **`PatternBranchDemo.java`**:

~~~java
public class PatternBranchDemo {
    static String classify(Object value) {
        if (value instanceof String text) {
            return "String with " + text.length() + " chars";
        } else if (value instanceof Number number) {
            return "Number: " + number.intValue();
        }
        return "Unsupported";
    }

    public static void main(String[] args) {
        System.out.println(classify("code"));
        System.out.println(classify(7.5));
        System.out.println(classify(false));
    }
}
~~~

Run:

~~~bash
javac --release 17 PatternBranchDemo.java
java PatternBranchDemo
~~~

**Exact stdout:**

~~~text
String with 4 chars
Number: 7
Unsupported
~~~

`7.5` is a `Double`, and `Double` extends `Number`, so `number.intValue()` returns 7. No manual casting is needed in either branch.

## 6. The `&&` operator: using the variable after the left-hand side matches

With **`&&`**, Java evaluates the right-hand side only if the left-hand side is true. Hence:

~~~java
if (value instanceof String text && text.length() >= 5) {
    System.out.println(text);
}
~~~

This snippet is valid: the right-hand side `text.length()` runs only when `instanceof String text` has matched and `text` is initialized.

Compare these cases:

| Expression | Valid? | Explanation |
| --- | --- | --- |
| `obj instanceof String s && s.length() > 0` | Yes | The right-hand side runs only when the left-hand side matches. |
| `s.length() > 0 && obj instanceof String s` | No | Uses `s` before the pattern declares it. |
| `obj instanceof String s \|\| s.isEmpty()` | No | `\|\|` evaluates the right-hand side when the left-hand side is false, when `s` is not initialized. |
| `obj instanceof String s && !s.isBlank() && s.length() >= 3` | Yes | Subsequent checks run only when the pattern and preceding conditions are true. |

Entries in the table represent **expressions**, not standalone Java files. Keep `&&` and `||` distinct because their *short-circuit* rules are opposite.

### Example 3: combined conditions

Create the file **`PatternAndDemo.java`**:

~~~java
public class PatternAndDemo {
    static String validate(Object candidate) {
        if (candidate instanceof String text
                && !text.isBlank()
                && text.length() >= 5) {
            return "accepted: " + text;
        }
        return "rejected";
    }

    public static void main(String[] args) {
        System.out.println(validate("Java 17"));
        System.out.println(validate("Hi"));
        System.out.println(validate(null));
        System.out.println(validate(123));
    }
}
~~~

Run:

~~~bash
javac --release 17 PatternAndDemo.java
java PatternAndDemo
~~~

**Exact stdout:**

~~~text
accepted: Java 17
rejected
rejected
rejected
~~~

For `null` and the integer, the `String text` pattern returns false, and the calls `text.isBlank()` / `text.length()` do not execute. `String.isBlank()` is a Java 11 API, so it is available at target level Java 17.

## 7. Negation and guard clauses: using the variable after an `if` statement

When the **non-matching** path is blocked by `return` or `throw`, statements following the guard can use the pattern variable:

~~~java
static int lengthOrThrow(Object candidate) {
    if (!(candidate instanceof String text)) {
        throw new IllegalArgumentException("Expected a String");
    }
    return text.length();
}
~~~

This is a method snippet placed inside a class. If the argument is not a `String`, an exception is thrown and execution never reaches `return`. If execution reaches `return`, the compiler knows `text` has matched.

### Example 4: guard clause and updating a pattern variable

Create the file **`GuardClausePatternDemo.java`**:

~~~java
import java.util.Locale;

public class GuardClausePatternDemo {
    static String normalize(Object candidate) {
        if (!(candidate instanceof String text)) {
            return "not text";
        }

        text = text.strip();
        if (text.isEmpty()) {
            return "empty";
        }
        return text.toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(normalize("  Java  "));
        System.out.println(normalize("   "));
        System.out.println(normalize(99));
        System.out.println(normalize(null));
    }
}
~~~

Run:

~~~bash
javac --release 17 GuardClausePatternDemo.java
java GuardClausePatternDemo
~~~

**Exact stdout:**

~~~text
JAVA
empty
not text
not text
~~~

`text` is valid after `if` because the non-matching branch executes `return`. The assignment `text = text.strip();` is also valid: **pattern variables are no longer implicitly `final` as of Java 16**. This updates the local variable and **does not mutate the object passed by the caller**.

In real-world code, it is sometimes more readable to introduce `String normalized = text.strip();` instead of reassigning the pattern variable, especially across multiple chained transformations.

## 8. `null`: does not match a reference type pattern

In Java 16/17:

~~~java
Object input = null;
boolean matched = input instanceof String s; // false
~~~

This snippet is valid; the expression evaluates to `false` without throwing `NullPointerException`. The variable `s` does not become an initialized `String` usable on the non-matching path.

Do not confuse this with casting:

~~~java
String text = (String) input; // If input == null then text == null.
~~~

Casting `null` to a reference type can succeed, but calling `text.length()` afterward causes a `NullPointerException` if unchecked. A type pattern combines checking and binding, yet the application must still decide how to handle **missing data**.

If business logic requires distinguishing `null` from an invalid type:

~~~java
static String describeValue(Object input) {
    if (input == null) return "missing";
    if (input instanceof String text) return "text:" + text;
    return "unexpected type";
}
~~~

This is a method snippet; `null` is classified separately.

**Do not infer from newer `switch` patterns:** `case null` in `switch` has its own semantics in Java versions that support it. This lesson covers **type patterns in `instanceof`**, where `null` does not match.

## 9. Type patterns with interfaces, superclasses, and generics

Patterns are not limited to `String`. When you need an interface's API, you can match directly against the interface:

~~~java
static int charCount(Object input) {
    if (input instanceof CharSequence text) {
        return text.length();
    }
    return -1;
}
~~~

This is a method snippet. `CharSequence` can be implemented by `String`, `StringBuilder`, and other types. If you only need `length()`, this interface expresses the requirement better than forcing everything to `String`.

### Example 5: interfaces and multiple runtime types

Create the file **`InterfacePatternDemo.java`**:

~~~java
public class InterfacePatternDemo {
    static String describe(Object input) {
        if (input instanceof CharSequence text) {
            return "chars: " + text.length();
        }
        if (input instanceof Number number) {
            return "number: " + number.intValue();
        }
        return "unsupported";
    }

    public static void main(String[] args) {
        System.out.println(describe(new StringBuilder("hello")));
        System.out.println(describe("Java"));
        System.out.println(describe(2.9));
        System.out.println(describe(true));
    }
}
~~~

Run:

~~~bash
javac --release 17 InterfacePatternDemo.java
java InterfacePatternDemo
~~~

**Exact stdout:**

~~~text
chars: 5
chars: 4
number: 2
unsupported
~~~

Note that `CharSequence` is an interface and **does not guarantee immutability**; `StringBuilder` remains mutable. A type pattern grants access to the matched type's API, without guaranteeing business validity, data safety, or object immutability.

### Generics and type erasure

The following is **invalid when `candidate` has static type `Object`**:

~~~java
if (candidate instanceof java.util.List<String> strings) {
    // Cannot check List<String> from Object this way.
}
~~~

This is an **intentionally invalid code snippet** for studying compiler errors; do not put it into the demo files.

Reason: the collection's `String` type argument is not sufficiently preserved to verify `List<String>` at runtime. Match `List<?>` first, then test each element with a type pattern:

~~~java
if (candidate instanceof java.util.List<?> items) {
    for (Object item : items) {
        if (item instanceof String text) {
            System.out.println(text);
        }
    }
}
~~~

`List<?>` only proves the object is a `List`; it **does not** prove every item is a `String`.

### Example 6: inspecting a mixed collection

Create the file **`GenericPatternDemo.java`**:

~~~java
import java.util.List;

public class GenericPatternDemo {
    static int countNonBlankStrings(Object candidate) {
        if (!(candidate instanceof List<?> items)) {
            return -1;
        }

        int count = 0;
        for (Object item : items) {
            if (item instanceof String text && !text.isBlank()) {
                count++;
            }
        }
        return count;
    }

    public static void main(String[] args) {
        System.out.println(countNonBlankStrings(
                List.of("Java", 123, "   ", "API")));
        System.out.println(countNonBlankStrings(List.of(1, 2)));
        System.out.println(countNonBlankStrings("not a list"));
    }
}
~~~

Run:

~~~bash
javac --release 17 GenericPatternDemo.java
java GenericPatternDemo
~~~

**Exact stdout:**

~~~text
2
0
-1
~~~

`"Java"` and `"API"` are non-blank `String` instances, whereas `123` does not match `String` and `"   "` is filtered out by `isBlank()`. A non-list input returns `-1` per the example's contract.

## 10. Compile-time restrictions to remember

Java validates pattern legality **before running**. Some typical errors:

| Case | Valid? | Explanation |
| --- | --- | --- |
| `Object obj = "x"; obj instanceof String s` | Yes | `Object` can hold a `String` at runtime. |
| `String s = "x"; s instanceof String text` | No | The static type `String` already matches the target type; redundant pattern type test is rejected under JEP 394. |
| `String s = "x"; s instanceof CharSequence chars` | No | `String` is already a subtype of `CharSequence`. |
| `obj instanceof String s && s.length() > 1` | Yes, if `obj` has an appropriate type | The right-hand side is evaluated after matching. |
| `obj instanceof String s \|\| s.length() > 1` | No | The right-hand side runs when the pattern has not matched. |
| `if (!(obj instanceof String s)) return; use(s);` | Scope-valid inside a `void` method if `use` exists | The non-matching path cannot reach `use`. |
| `obj instanceof java.util.List<String> items` with `obj` of type `Object` | No | `List<String>` cannot be fully verified at runtime. |
| `obj instanceof java.util.List<?> items` with `obj` of type `Object` | Yes | Reference type check pattern `List<?>` is valid. |
| `obj instanceof int n` with `--release 17` | No | `instanceof` type patterns standardized in Java 16/17 only use reference types. |
| `obj instanceof var x` with `--release 17` | No | `var` is not a type usable in `instanceof` type patterns standardized in Java 16. |

Entries in the table are **expression snippets**, including some invalid ones for analysis. Do not copy invalid expressions directly into runnable files.

### Practical pitfalls

- Giving a pattern variable the **same name** as a local variable already in scope → duplicate name error or disallowed shadowing.
- Using the variable in an `else` branch or after an `if` when the non-matching path can reach there → variable not initialized under scoping rules.
- Using `||` instead of `&&` when checking a property of the pattern variable → unsafe right-hand side.
- Testing an expression whose **static type is already a subtype** of the pattern type → redundant check, rejected by the compiler.
- Assuming `List<?>` guarantees elements have type `String` → false; elements must be checked individually.
- Assuming a pattern guarantees valid string content → a type pattern checks **type**, whereas business validation is a separate step.

**Compile-time errors do not mean type patterns are unstandardized.** They are language safeguards that prevent using potentially uninitialized variables or meaningless type checks.

## 11. Distinguishing Java 16 type patterns from Java 21 pattern features

Pattern matching has been extended since Java 16; these features did not become standard in the same release.

| Syntax | Standard since | Meaning |
| --- | --- | --- |
| `if (obj instanceof String text)` | **Java 16** — JEP 394 | **Type pattern**: checks runtime type and binds `text`. |
| `if (obj instanceof Point point)` | **Java 16** if type `Point` exists and is compatible | Type pattern used with a record just like a class. |
| `if (obj instanceof Point(int x, int y))` | **Java 21** — JEP 440 | **Record pattern**: matches a record and deconstructs components into variables. |
| `switch (obj) { case String s -> ... }` | **Java 21** — JEP 441 | Pattern matching in `switch`, with different context and rules from `instanceof`. |

The last two rows are **syntax snippets illustrating Java 21 features**, not code to place in a `--release 17` compilation unit. Both are standard features in Java 21+, but **not part of the syntax standardized in Java 16** covered here.

### Example 7: matching a record as a type

Create the file **`RecordTypePatternDemo.java`**:

~~~java
record Point(int x, int y) {}

public class RecordTypePatternDemo {
    static String describe(Object candidate) {
        if (candidate instanceof Point point) {
            return "point: " + point.x() + "," + point.y();
        }
        return "not a point";
    }

    public static void main(String[] args) {
        System.out.println(describe(new Point(3, 5)));
        System.out.println(describe("3,5"));
        System.out.println(describe(null));
    }
}
~~~

Run:

~~~bash
javac --release 17 RecordTypePatternDemo.java
java RecordTypePatternDemo
~~~

**Exact stdout:**

~~~text
point: 3,5
not a point
not a point
~~~

`record` also became a standard feature in Java 16 (JEP 395). However, `candidate instanceof Point point` only performs a **type test and binds a single `point` variable**, then accesses components via `point.x()`/`point.y()`. **There is no destructuring** as in Java 21 record patterns.

## 12. When should you use type patterns?

**Use them** when a value may have multiple runtime types and needs handling based on the concrete type: results from generic/general APIs, collections with mixed element types, interface checks, or guard clauses before specialized logic. For legacy code that checks `instanceof` and casts to the same type inside the success branch, switching to a pattern usually makes intent clearer.

**Consider another design** when:

- You have dozens of `if (obj instanceof A) ...` branches invoking behaviors of a common interface. In that case, **polymorphism** is often easier to extend.
- An API accepts overly broad `Object` even though the data really has a single type. Improve the parameter type or use generics instead of repeatedly checking runtime types.
- The logic needs value checks such as length, code format, access permissions, or valid state. `instanceof String s` **does not verify** those business constraints.
- You must maintain compatibility with a Java target **below 16**. In that case, use syntax compatible with the project's target and plan an upgrade; do not introduce Java 16 syntax on an older target.

Choose patterns to **express checking and binding**, not to replace proper data-type contract design.

## 13. Process for refactoring check-and-cast code to patterns

1. **Determine the project's target Java level**. `instanceof` type patterns are standard since Java 16; on Java 17/21/25 use the stable syntax.
2. **Find check-and-cast pairs of the same type**: `obj instanceof Type` and `(Type) obj` in the matching branch.
3. **Introduce a pattern variable** in the `instanceof` expression: `obj instanceof Type item`; remove the manual cast and update usages.
4. **Preserve failure/`null` paths**: `else`, `return`, exceptions, or default values must keep the same business semantics.
5. **Verify flow scoping**: the variable is only used where definitely matched; use `&&` on the right side or a guard clause when needed after `if`.
6. **Check generics and static type relationships**: do not put uncheckable `List<String>` in a pattern, and do not write redundant patterns.
7. **Compile with an up-to-date JDK using the appropriate `--release`**; check `javac --help` if unsure which target levels your compiler supports.
8. **Test matching, non-matching, `null`, subtype**, and computed-result cases. Only finish the refactor when expected behavior is preserved.

### Quick pre-commit check

| Question | Criterion |
| --- | --- |
| Is a runtime type check truly needed? | If yes, a type pattern can make sense. |
| Is the pattern standard syntax for the target? | Target Java 16+; lesson examples choose `--release 17`. |
| Is the variable used only when definitely matched? | True branch, after appropriate `&&`, after a guard exiting the non-matching path. |
| Was `&&` confused with `\|\|`? | The right-hand side of `\|\|` cannot automatically use a pattern variable from the left-hand side. |
| How is `null` handled? | `null` does not match a reference type pattern. |
| Is the generic type checkable? | `List<?>` and per-element checks when needed. |
| Were Java 21 record/switch patterns accidentally used? | Keep separate from Java 16 `instanceof` type patterns. |
| Are preview flags or legacy JDK dependencies present? | Not needed for standardized type patterns. |

## 14. Exercises and guided answers

### Exercise 1 — Why doesn't the compiler see `s` after `if`?

~~~java
if (value instanceof String s) {
    System.out.println(s.length());
}
System.out.println(s.length()); // Invalid if the non-matching branch can continue.
~~~

This is a **code snippet with one invalid line**. Move the line using `s` into the true branch, or use a guard clause `if (!(value instanceof String s)) return;` and use `s` on the remaining path. Reason: the compiler cannot guarantee a match on all paths reaching the last line.

### Exercise 2 — Comparing `&&` and `||`

~~~java
if (obj instanceof String s && s.length() > 2) {
    System.out.println(s);
}
~~~

This snippet is **valid** when `obj` has a suitable type. Changing `&&` to `||` would allow `s.length()` to run on the path where the pattern is **false**, making it **invalid**.

### Exercise 3 — Handling generics properly

Given `List.of("Java", 2, " ", "API")`. Use `instanceof List<?> values`, then use `item instanceof String text && !text.isBlank()` to count non-blank strings. Result: **2**. Explain why `List<String>` is not a valid check on an `Object` source.

### Exercise 4 — Null data

Write a method taking `Object` and returning `"missing"` when null, `"text"` when `String`, and `"other"` for any other type. Why does `null instanceof String s` evaluate to false without invoking any accessor?

### Exercise 5 — Choosing the feature for the right milestone

With `record Point(int x, int y) {}`, use `if (obj instanceof Point point)` and read `point.x()`. Explain why this is a Java 16 **type pattern**, while `Point(int x, int y)` is a Java 21 **record pattern**. Do not use Java 21 syntax in a program run with `--release 17`.

### Exercise 6 — Compiling and verifying stdout

The standalone examples can be run one by one:

~~~bash
javac --release 17 InstanceofBasicsDemo.java
java InstanceofBasicsDemo

javac --release 17 PatternBranchDemo.java
java PatternBranchDemo

javac --release 17 PatternAndDemo.java
java PatternAndDemo

javac --release 17 GuardClausePatternDemo.java
java GuardClausePatternDemo

javac --release 17 InterfacePatternDemo.java
java InterfacePatternDemo

javac --release 17 GenericPatternDemo.java
java GenericPatternDemo

javac --release 17 RecordTypePatternDemo.java
java RecordTypePatternDemo
~~~

Each filename matches its `public class`. Snippets marked **invalid** in tables or exercises are meant for recognizing compile errors, not standalone compilation. For real testing, create each example file with the full code from the corresponding section.

**Passing criteria:** You can explain: `instanceof Type variable` is **standard in Java 16**; pattern tests + binds; flow scoping; the difference between `&&` and `||`; guard clauses; `null` does not match; generics are constrained; type patterns are not record patterns or switch patterns.

## 15. Official documentation still applicable

1. [OpenJDK JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394): standard in Java 16; pattern variables are no longer implicitly `final` and redundant test rules.
2. [Oracle Java 25 — Pattern Matching with instanceof](https://docs.oracle.com/en/java/javase/25/language/pattern-matching-instanceof.html): type patterns, scope restrictions, and examples.
3. [JLS 25 — `instanceof` Operator, §15.20.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.20.2): type rules, null values, and runtime tests.
4. [JLS 25 — Scope for Pattern Variables, §6.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3): flow scoping mechanism, `&&`/`||` logic, and negation.
5. [Oracle — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms preview in Java 14/15 and standard since Java 16.
6. [OpenJDK JEP 440 — Record Patterns](https://openjdk.org/jeps/440) and [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): distinguish pattern syntaxes standardized in Java 21.

**Key takeaway:** Java 14 introduced the idea of pattern matching for `instanceof` experimentally; **Java 16 is the standard milestone**. The syntax `obj instanceof Type variable` pairs **type checking with a safely initialized variable**, and the compiler only lets you use that variable on paths where the match is guaranteed. Use a maintained JDK and the right target release rather than relying on old preview guides.