# `String` Values, Immutability, and the `intern` Mechanism (Java 15+)

> **Context:** This lesson belongs to the **Text block syntax** topic. Text blocks make multi-line strings easier to read, yet the value produced is still an ordinary `java.lang.String`. The content below focuses on value semantics, immutability, and the string pool; these rules continue to apply in modern Java.

## Learning Objectives

After this lesson, you will be able to:
1. Explain the value of a `String`, including whitespace and newline characters in a text block.
2. Distinguish **content** comparison using `equals()` from **reference** comparison using `==`.
3. Understand why a `String` is immutable even though a variable holding it can receive a new value.
4. Explain the string pool, compile-time constant strings, and the result of `intern()`.
5. Avoid common mistakes when working with text blocks, comparing strings, or trying to optimize with `intern()`.

## 1. What Is a `String` Value?

`String` represents an **immutable sequence of characters**. At the API level, length and methods such as `charAt()` are defined in terms of *UTF-16 code units*. This describes how the API models strings and does not force a JVM to store objects in memory using one fixed internal representation.

A string value includes **every exact character**: letters, spaces, tabs, Vietnamese diacritics, and newline characters. Thus, two strings that look identical in a UI can still differ in value if one has extra whitespace or newlines.

In Java 15 and later, both syntaxes below have type `String`:

~~~java
String oneLine = "Xin chào";
String manyLines = """
    Xin chào
    Java
    """;
~~~

A text block is **not** a special data type or object. It is a form of `String` literal, convenient for SQL, JSON, HTML, multi-line messages, and other multi-line text. Methods such as `equals()`, `length()`, `replace()`, and `intern()` operate on text blocks just as they do on strings written with regular double quotes.

### 1.1. Text Blocks and Exact Character Values

The following standalone example runs on **Java 17+** and remains valid in modern Java.

**File `TextBlockValueDemo.java`**

~~~java
public class TextBlockValueDemo {
    public static void main(String[] args) {
        String block = """
            user=Lan
            level=15
            """;

        String escaped = "user=Lan\nlevel=15\n";

        String withoutFinalNewline = """
            user=Lan
            level=15""";

        System.out.println(block.equals(escaped));
        System.out.println(block == escaped);
        System.out.println(block.endsWith("\n"));
        System.out.println(
            withoutFinalNewline.equals("user=Lan\nlevel=15")
        );
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 TextBlockValueDemo.java
java TextBlockValueDemo
~~~

**Exact output:**

~~~text
true
true
true
true
~~~

Explanation:
- The opening delimiter `"""` must be followed by a line terminator in source code. The newline immediately after the opening delimiter **does not become the first character** of the value.
- With the closing delimiter on its own line as in `block`, the value contains a trailing newline, equivalent to `"user=Lan\nlevel=15\n"`.
- With the closing delimiter immediately after `level=15`, the value has no trailing newline.
- `block == escaped` evaluates to `true` because **both are `String` literals** with identical content and are interned. This is a rule for literals, **not** a reason to use `==` for string comparison in general.

When determining a text block's value, Java processes it in order: **normalize CR/CRLF to LF (`\n`)**, **strip incidental indentation and unnecessary trailing whitespace**, and then **interpret escape sequences**. Therefore, do not deduce the value simply by looking at spaces in your editor while ignoring text block rules.

If you need to preserve a **trailing space** in a text block, you can use `\s` (an escape representing a single space). The snippet below is a code fragment inside a Java method:

~~~java
String withTrailingSpace = """
    A\s
    B
    """;

System.out.println(withTrailingSpace.equals("A \nB\n")); // true
~~~

`\s` is interpreted after the trailing-whitespace stripping step, so that space is preserved. When exact whitespace or line breaks must be preserved for protocol requirements, verify the value with `equals()` or tests rather than just reading the source code.

## 2. `String` Immutability

Once a `String` object is created, **the object's content cannot be modified in place** through the public API. Operations that alter content—such as `concat()`, `replace()`, `substring()`, `strip()`, or `toUpperCase()`—return a `String` value; the original object remains unchanged. Depending on the input, a method may return the existing object itself if the value does not change; thus, you should not claim every call allocates a new object.

**File `ImmutableStringDemo.java`**

~~~java
import java.util.Locale;

public class ImmutableStringDemo {
    public static void main(String[] args) {
        String original = "Java";
        String updated = original.concat(" 15").replace("15", "17");
        String upper = original.toUpperCase(Locale.ROOT);

        System.out.println(original);
        System.out.println(updated);
        System.out.println(upper);

        String template = """
            Chào %s!
            """;
        String message = template.formatted("Java");

        System.out.println(template.contains("%s"));
        System.out.println(message.equals("Chào Java!\n"));
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 ImmutableStringDemo.java
java ImmutableStringDemo
~~~

**Exact output:**

~~~text
Java
Java 17
JAVA
true
true
~~~

`formatted()` substitutes arguments in the **resulting string**, without modifying the `template` text block. This is why a single template can be safely reused across different data.

**Distinguishing objects from reference variables:**

~~~java
String name = "Lan";
name = name + " Anh"; // variable name now points to a new value
~~~

The variable `name` is reassigned, but the `String` object containing `"Lan"` is not modified. The `final` keyword (if used) only restricts **reassigning the variable**; immutability is a property of the **`String` object**, even when the variable is not `final`.

Immutability makes strings easy to share across many places, suitable as keys in `HashMap` or `HashSet` (with stable `equals()`/`hashCode()`), and makes sharing literals in the string pool safe.

When building a string from many pieces in a loop, `StringBuilder` is the right choice for accumulating mutable content, then calling `toString()` to obtain the final `String`. There is no need to replace every simple `+` concatenation with `StringBuilder`; modern compilers and JVMs optimize ordinary string concatenation.

## 3. Comparing **Values** vs. Comparing **References**

| Comparison | Question Answered | When to Use |
| --- | --- | --- |
| `a.equals(b)` | Do the two strings have the **same content**? | Default when checking string data; `a` must not be `null`. |
| `java.util.Objects.equals(a, b)` | Is the content equal, while handling `null`? | When one or both variables might be `null`. |
| `a == b` | Do the two references point to the **exact same object**? | When you genuinely need object identity, or when demonstrating interning. |

For example, `new String("Java")` creates a new `String` object with the **same content** as the literal `"Java"`. Therefore, `equals()` can be `true` while `==` is `false`.

**Practical rule:** Compare names, codes, SQL statements, JSON content, or text block results using `equals()` (or `Objects.equals()` when `null` is possible). The fact that `==` happens to give the expected result on two literals does not make it a content-comparison operator.

### Note on Unicode

`length()` returns the number of *UTF-16 code units*, which is not necessarily the number of user-perceived characters. For instance, `"🙂".length()` is `2`, whereas `"🙂".codePointCount(0, "🙂".length())` is `1`. Furthermore, precomposed characters and combining mark sequences can look identical while having different sequences of code units; `equals()` does not perform Unicode normalization automatically. If an application needs to compare canonically equivalent Unicode forms, define an appropriate normalization step before comparing.

## 4. The String Pool and `intern()`

Java maintains a **pool of strings canonicalized by content** (canonical strings). String literals and compile-time constant string expressions are interned automatically. Calling `s.intern()` returns a reference to the object representing the **value** `s` in the pool:
- If the pool already contains a string equal to `s` according to `equals()`, the reference from the pool is returned.
- Otherwise, a string with that value is added to the pool according to the `intern()` API contract, and that canonical reference is returned.
- For any two non-`null` strings, `s.intern() == t.intern()` is true if and only if `s.equals(t)` is true.
- Calling `intern()` **does not alter the content** of the string and does not automatically reassign the variable; to use the canonical reference, store the return value where needed.

Distinctions:
- **Literals:** `"Java"` or a text block `"""..."""`; interned per language rules.
- **Compile-time constant expressions:** `"Ja" + "va"` is folded into the constant value `"Java"` and interned.
- **Runtime-created values:** Concatenating a non-constant variable, calling `formatted()`, `substring()`, or reading input; there is **no guarantee** they share a reference with a literal of the same content.
- **`new String("Java")`:** explicitly requests a separate object, even when its content matches a literal in the pool.

### 4.1. Example Checking Identity and `intern()`

**File `StringInternDemo.java`**

~~~java
public class StringInternDemo {
    public static void main(String[] args) {
        String literal = "Java";
        String sameLiteral = "Java";
        String compileTime = "Ja" + "va";

        String suffix = "va"; // not a final constant variable
        String runtime = "Ja" + suffix;
        String created = new String("Java");

        System.out.println(literal == sameLiteral);
        System.out.println(literal == compileTime);
        System.out.println(literal == runtime);
        System.out.println(literal.equals(runtime));
        System.out.println(literal == created);
        System.out.println(literal == created.intern());
        System.out.println(runtime.intern() == created.intern());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 StringInternDemo.java
java StringInternDemo
~~~

**Exact output:**

~~~text
true
true
false
true
false
true
true
~~~

Group-by-group explanation:
1. `literal` and `sameLiteral` share the same reference because both are the interned literal `"Java"`.
2. `compileTime` also uses the canonical reference because `"Ja" + "va"` is a compile-time constant expression.
3. `runtime` is created by runtime concatenation because `suffix` is a regular variable: same value, different reference from `literal`. `created` is also a separate object due to `new String(...)`.
4. `created.intern()` and `runtime.intern()` return the canonical string for `"Java"`; hence `==` between **interned results** can be true. In business logic, however, `literal.equals(runtime)` is all you need.

**Subtle detail:** If you write `final String suffix = "va";` and use `"Ja" + suffix`, `suffix` can qualify as a *constant variable* under Java rules, causing the whole expression to be evaluated at compile time. The `final` keyword alone is not sufficient for every value; the requirement is a primitive type or `String`, initialized with a constant expression, satisfying the definition of a constant variable.

### 4.2. Are Text Blocks Interned?

**Yes.** A text block is a `String` literal, so it follows the same interning rules as double-quoted literals. After Java normalizes line endings, strips incidental whitespace, and interprets escapes, the **actual resulting value** determines whether two literals have identical content.

In `TextBlockValueDemo`, `block == escaped` is `true` because the exact values of both literals are identical. If the text block adds or omits even one `\n`, one space, or a Unicode character, the values are no longer equal. Conversely, calling `formatted()` on a text block is a **runtime operation**; the result may equal a literal in content, but there is **no guarantee** of sharing the same reference without calling `intern()`.

Further distinction: the **constant pool in a `.class` file** is the structure describing a class's constants and symbolic references; the **string pool/interning** is the mechanism providing canonical `String` references at runtime. They are related, but they are not the same concept, and internal JVM storage details may vary across implementations.

## 5. Should You Manually Call `intern()` to Save Memory?

Do not call `intern()` habitually for every string:
- Interning incurs pool lookup/management overhead and can affect runtime performance or memory usage.
- It is only worth considering if a program processes a large volume of **repeated values** and real profiling proves overall cost improves.
- The pool is not a substitute for dedicated data structures, bounded caches, or lifecycle management strategies.
- Do not rely on memory addresses, heap regions, or how a specific JVM garbage-collects strings to prove application correctness.

In most application code, prefer `equals()` and collections with value-based equality contracts. `intern()` is mainly useful when understanding or investigating literal identity, or in a measured optimization.

## 6. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Using `input == "yes"` to check a value | `input` may be created at runtime, a different object from the literal | `"yes".equals(input)` |
| Thinking `text.replace("a", "b")` mutates `text` | `String` is immutable; the returned result is ignored | `text = text.replace("a", "b");` |
| Using a text block and forgetting the trailing newline | A closing delimiter on its own line usually produces a trailing `\n` | Predict and verify accurately with `equals()` |
| Assuming source indentation is preserved | Text blocks strip incidental indentation | Write tests or adjust the text block to match the desired value |
| Thinking `intern()` makes the original variable point into the pool | It returns a reference; it does not reassign the variable | `String canonical = value.intern();` when there is a clear reason |
| Calling `intern()` instead of `equals()` | The pool has overhead and is unnecessary for content checks | Use `equals()` for application logic |
| Assuming `length()` is the number of visible characters | `length()` counts UTF-16 code units | Use code point APIs when needed, noting grapheme clusters are more complex |

## 7. Self-Check

**Question 1.** Are the two values below equal?

~~~java
String a = """
    A
    B
    """;
String b = "A\nB";
~~~

**Answer:** No. `a` is `"A\nB\n"`; `b` is `"A\nB"`. `a.equals(b)` returns `false`.

**Question 2.** Why is `"ab" == "a" + "b"` `true` in a literal example, yet you should not use `==` for two strings entered by a user?

**Answer:** `"a" + "b"` is a constant expression folded at compile time and interned; runtime input has no guarantee of referencing the same object even when values match. Use `equals()`.

**Question 3.** After the snippet below, does `s` still have the value `"Java"`?

~~~java
String s = "Java";
s.toUpperCase(java.util.Locale.ROOT);
~~~

**Answer:** Yes. The return value of `toUpperCase()` is discarded; `s` still references the value `"Java"`.

**Question 4.** Given `String x = new String("ok");`, what is the difference between `x.equals("ok")` and `x.intern() == "ok"`?

**Answer:** Both evaluate to `true` here, but the first checks content directly, while the second compares two canonical references after interning. Prefer the first in application code.

## 8. Key Takeaways

1. Both text blocks and double-quoted strings produce the same type **`String`**; the value consists of the exact characters after whitespace, newline, and escape processing.
2. **`String` is immutable**; transformations return a resulting value without altering the original object's content.
3. **`equals()`** is the default choice for content comparison. **`==`** compares reference identity.
4. Literals and constant expressions are **interned automatically**; `intern()` provides a canonical reference by value, but should not be overused in applications.
5. With text blocks, **trailing newlines and indentation** can change both `equals()` results and reference sharing after interning.

**Official reference documentation:**
- [Java Language Specification – Text Blocks (`3.10.6)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6)
- [Oracle – Text Blocks](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html)
- [Java API – String, equals, and intern](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html)
