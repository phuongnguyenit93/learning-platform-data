# Interaction with Overloaded Methods

In Java, **static import** allows calling a `static` method by a short name without repeating the owning class name. This feature appeared in Java 5 and remains useful in modern Java, especially with utility methods such as `Math.max`, `Objects.requireNonNull`, and data-builder functions in test code.

When a class has multiple `static` methods with **the same name but different parameter lists** (method overloading), static import can bring **that entire overload group** into scope. The compiler still chooses which version to invoke based on **argument types and Java's name lookup/overloading rules**. Static import does not create a new method selection algorithm.

**Objectives:** understand how static import interacts with overloaded methods; distinguish name lookup from overload selection; predict outcomes with widening, boxing, varargs, and `null`; recognize collisions when importing from multiple classes; and apply clear, maintainable coding practices.

> Scope: the lesson focuses on mechanisms from Java 5 still used today. Some APIs introduced after Java 5, such as the `Supplier`-taking overload of `Objects.requireNonNull`, are used to illustrate practical scenarios on modern JDKs.

## 1. What does static importing a method name bring into scope?

Consider the overloads of `java.lang.Math.max`:

```java
// Các chữ ký public static tiêu biểu trong Math:
// int max(int a, int b)
// long max(long a, long b)
// float max(float a, float b)
// double max(double a, double b)
```

Without static import, every call must include the class name:

```java
int largerInt = Math.max(5, 9);
long largerLong = Math.max(5L, 9L);
double largerDouble = Math.max(2.5, 7.25);
```

When using **single-static-import**:

```java
import static java.lang.Math.max;

public class MathExample {
    public static void main(String[] args) {
        int largerInt = max(5, 9);
        long largerLong = max(5L, 9L);
        double largerDouble = max(2.5, 7.25);

        System.out.println(largerInt);    // 9
        System.out.println(largerLong);   // 9
        System.out.println(largerDouble); // 7.25
    }
}
```

The line `import static java.lang.Math.max;` enables using **all accessible `max` overloads** from the `Math` type. It does not pre-select the `int` or `double` overload. Each `max(...)` call is still resolved at compile time.

### Two forms of static import

| Declaration | Members brought into scope | What to remember |
| --- | --- | --- |
| `import static java.lang.Math.max;` | Accessible static members named `max`, including `max` overloads | Usually easier to trace |
| `import static java.lang.Math.*;` | Accessible static members of `Math`, including methods and constants like `PI` | Convenient in math-heavy contexts, but easily brings many names into scope |

Static import does not turn instance methods into static methods, does not import constructors, and does not change access permissions of `private` members. These declarations take effect only **within the compilation unit containing the import**; they do not modify code defined in the `Math` class.

## 2. Two distinct steps: name lookup and overload selection

When encountering `max(5, 9)`, the compiler must perform two related tasks:

1. **Name lookup:** identify which method declarations named `max` can be considered from the call site, including members present in the current class/scope and eligible static imports.
2. **Overload resolution:** among the methods under consideration, find the most specific applicable method for the **static types of the arguments**.

Static import affects the first step; **standard overloading rules** govern the second step. The order of `import static` lines at the top of the file is not a priority order for selecting overloads.

### Three phases of finding applicable methods

For regular method invocations, Java evaluates in order:

| Phase | Applicability form | Notable conversions |
| --- | --- | --- |
| 1. Strict, fixed arity | Number of arguments matches regular parameters; varargs parameter may be viewed as an array | Primitive widening (`int` → `long`) and reference widening (`String` → `Object`), no boxing |
| 2. Loose, fixed arity | Considered only when phase 1 has no applicable candidates | Allows eligible boxing/unboxing as well |
| 3. Variable arity | Considered only when the previous two phases find no applicable method | Allows packing trailing arguments into a varargs array |

In the **first phase where applicable methods are found**, the compiler identifies the **most specific** method. If there are multiple candidates and no single unique candidate can be chosen, the call is reported as an **ambiguous method call**. Java does not move to a later phase to resolve an ambiguity in the current phase.

This is a general Java rule; there is no separate overloading rule specifically for static imports.

## 3. Overloads of the same method after static import

This example uses only one static import:

```java
import static java.lang.Math.max;

public class PickMax {
    public static void main(String[] args) {
        int a = max(3, 8);        // max(int, int)
        long b = max(3, 8L);      // max(long, long)
        float c = max(3, 8.5f);   // max(float, float)
        double d = max(3, 8.5);   // max(double, double)

        System.out.println(a); // 8
        System.out.println(b); // 8
        System.out.println(c); // 8.5
        System.out.println(d); // 8.5
    }
}
```

In the expression `max(3, 8L)`, `3` has type `int` and `8L` has type `long`. The overload `max(long, long)` applies after widening `int` to `long`. Similarly, `max(3, 8.5f)` uses the `float` overload.

**Return type is not the usual way to choose an overload.** Example:

```java
import static java.lang.Math.max;

class ReturnTypeExample {
    static void demo() {
        long result = max(3, 8);  // Chọn max(int, int), sau đó nới int -> long
        System.out.println(result); // 8
    }
}
```

Assigning the result to `long` does not force the compiler to pick `max(long, long)`. To request the `long`-accepting overload, use `long` arguments: `max(3L, 8L)` or an appropriate cast.

### Static type differs from runtime object type

Overloading is typically decided **at compile time**, even when the call uses static import:

```java
// File: demo/util/Descriptions.java
package demo.util;

public final class Descriptions {
    private Descriptions() { }

    public static String describe(Object value) {
        return "Object";
    }

    public static String describe(String value) {
        return "String";
    }
}
```

```java
// File: demo/DescribeDemo.java
package demo;

import static demo.util.Descriptions.describe;

public class DescribeDemo {
    public static void main(String[] args) {
        Object first = "hello";
        String second = "hello";

        System.out.println(describe(first));       // Object
        System.out.println(describe(second));      // String
        System.out.println(describe((String) first)); // String
    }
}
```

`first` points to a string at runtime but has **declared type `Object`**. Therefore, the call `describe(first)` selects the overload accepting `Object`. Static import does not turn this mechanism into dynamic dispatch based on the object's runtime type.

## 4. Importing methods with the same name from multiple classes

Java allows two **single-static-import** declarations to import the same name from different classes **when the members sharing the name are methods**. When the overloads have different parameters, a call can select the appropriate method.

Suppose there are two utilities:

```java
// File: demo/util/NumberRenderer.java
package demo.util;

public final class NumberRenderer {
    private NumberRenderer() { }

    public static String render(int number) {
        return "number:" + number;
    }
}
```

```java
// File: demo/util/TextRenderer.java
package demo.util;

public final class TextRenderer {
    private TextRenderer() { }

    public static String render(String text) {
        return "text:" + text;
    }
}
```

And the consumer file:

```java
// File: demo/RenderDemo.java
package demo;

import static demo.util.NumberRenderer.render;
import static demo.util.TextRenderer.render;

public class RenderDemo {
    public static void main(String[] args) {
        System.out.println(render(12));     // number:12
        System.out.println(render("hello")); // text:hello
    }
}
```

Both methods are named `render`, but one accepts `int` and one accepts `String`. Both calls can choose the overload from the right class without needing the class name in the expression.

However, **static import does not attach an alias** to each method. If two classes provide overloads that both apply to the same call without a unique most-specific choice, the compiler will report ambiguity.

### Situation where signatures match across multiple sources

Example adding a third class:

```java
// File: demo/util/OtherTextRenderer.java
package demo.util;

public final class OtherTextRenderer {
    private OtherTextRenderer() { }

    public static String render(String text) {
        return "other:" + text;
    }
}
```

If importing both `render(String)` methods together:

```java
import static demo.util.TextRenderer.render;
import static demo.util.OtherTextRenderer.render;

// Trong thân một phương thức:
// render("hello"); // LỖI BIÊN DỊCH: hai phương thức render(String)
//                  // từ hai lớp, không có lựa chọn duy nhất.

String result = demo.util.TextRenderer.render("hello");
```

The examples are presented as standalone files; those `import` lines must appear at the top of the corresponding Java file, before the class declaration. When needing to show ownership clearly, call `TextRenderer.render(...)` or use the class's fully qualified name.

Do not design APIs relying on two static imports with the same name differing only by declaring location: adding an overload in a library class can cause consumer code that currently compiles fine to become ambiguous after updating a dependency.

## 5. `null` can make an overload call ambiguous

`null` can convert to many unrelated reference types, so methods sharing a name with different reference parameters can collide. This is a common issue even in standard APIs.

`java.util.Objects` has overloads (on modern JDKs):

```java
// <T> T requireNonNull(T obj)
// <T> T requireNonNull(T obj, String message)
// <T> T requireNonNull(T obj, Supplier<String> messageSupplier)
```

When static imported:

```java
import static java.util.Objects.requireNonNull;

public class NullOverloadExample {
    public static void main(String[] args) {
        String code = "A-100";

        requireNonNull(code);                    // overload một tham số
        requireNonNull(code, "code is required"); // overload có String
        requireNonNull(code, () -> "missing code"); // overload có Supplier<String>

        // requireNonNull(code, null);
        // LỖI BIÊN DỊCH: tham số thứ hai có thể là String hoặc Supplier<String>.

        requireNonNull(code, (String) null); // Chọn overload String
    }
}
```

`String` and `Supplier<String>` have no subtype relationship; the same literal `null` matches both. Thus a call whose second argument is `null` **has no unique most-specific candidate**, even when there is only one `import static` line.

Practical intent should be passing a clear message or passing a supplier, rather than using `null` for the message. Casting is only a way to demonstrate overload selection; it does not make an API taking `null` any better.

> `requireNonNull(T, Supplier<String>)` was added after Java 5, while static import and overloading still follow the same language principles. This is a valid example for modern Java.

## 6. When a method name in the current class matches a static import

Methods declared in the current class/scope also participate in **name lookup rules**. Do not assume that having `import static` causes Java to lump all methods across all classes into one pool and always choose the overload with the shortest argument conversion.

Consider:

```java
import static java.lang.Math.max;

public class LocalMethodExample {
    static long max(long a, long b) {
        return a + b; // Chỉ để phân biệt nguồn phương thức trong ví dụ.
    }

    public static void main(String[] args) {
        System.out.println(max(2, 3));      // 5: gọi phương thức của lớp hiện tại
        System.out.println(Math.max(2, 3)); // 3: gọi Math.max(int, int)
    }
}
```

At the call without a class name, the `max` method declared in `LocalMethodExample` is considered via member lookup of the current class. Static import does not ensure `Math.max(int, int)` is placed into the same pool to compete directly with `LocalMethodExample.max(long, long)`. The compiler selects the current class's method and widens `int` to `long` for both parameters.

In production code, **avoid reusing names of static-imported utilities if the two methods represent two different meanings**. If there is risk of confusion, write the full class name at the call site:

```java
int highest = Math.max(2, 3);
```

Adding a same-named method to the current class can change how unqualified calls are looked up later. This can happen even while the static import lines remain unchanged.

## 7. Static import and overloads with varargs

A static method with varargs can still be imported by name:

```java
import static java.lang.String.format;
import java.util.Locale;

class FormatExample {
    static void run() {
        String one = format("Ticket %d", 25);
        String two = format(Locale.US, "%.2f", 12.5);

        System.out.println(one); // Ticket 25
        System.out.println(two); // 12.50
    }
}
```

Two common overloads are:

```java
// String.format(String format, Object... args)
// String.format(Locale locale, String format, Object... args)
```

Static import allows calling both; the type of the **first argument** determines the appropriate overload in this situation. Meanwhile, the `Object...` part still follows normal varargs rules, including array packing and boxing of primitive values.

Example of choosing a fixed-arity overload before a variable-arity overload when both are static:

```java
// File: demo/util/Audit.java
package demo.util;

public final class Audit {
    private Audit() { }

    public static String audit(Object event) {
        return "one event";
    }

    public static String audit(Object... events) {
        return "many: " + events.length;
    }
}
```

```java
// File: demo/AuditDemo.java
package demo;

import static demo.util.Audit.audit;

public class AuditDemo {
    public static void main(String[] args) {
        System.out.println(audit("login"));      // one event
        System.out.println(audit("login", "logout")); // many: 2
        System.out.println(audit(new Object[] {"login"})); // many: 1
    }
}
```

The call `audit("login")` has an eligible `audit(Object)` overload in fixed-arity form, so there is no need to consider `audit(Object...)` in variable-arity form. The call passing an `Object[]` array can select the varargs overload right in fixed-arity form, because its actual parameter is `Object[]`.

**Static import does not change the evaluation order of fixed arity, boxing/unboxing, and variable arity.** These situations should be considered when naming and overloading utility APIs.

## 8. Common errors and misconceptions when static importing overloads

| Situation | What happens | How to handle |
| --- | --- | --- |
| Thinking `import static Math.max;` imports only one overload | Every accessible `max` overload is imported | Determined by argument types at each call |
| Using `import static Math.*;` in many utility files | Easy to cause colliding names or obscure the owning class | Import only needed names or write `Math.max(...)` |
| Importing same-named methods from two classes | May select an overload or become ambiguous | Use clear names, use class name when conflicts occur |
| Passing `null` to a parameter with multiple reference overloads | Call may fail to compile | Pass an explicitly typed argument; only cast if intentional |
| Relying on the receiving variable's type to choose an overload | Selection still depends primarily on argument types | Change/cast argument types rather than changing result variable type |
| Thinking static import removes the ability to call with the full class name | `Math.max(...)` can still be called | Use a qualifier where origin clarity is needed |
| Thinking static import changes runtime dispatch | Overloads are chosen at compile time | Distinguish overloading from overriding |
| Adding a new overload without checking callers | Can alter which overload is chosen or create ambiguity | Check critical call sites when changing APIs |

### When should you static import?

Static import usually makes code faster to read when a method **is heavily used, has a distinctive enough name, and its origin is easily recognizable from context**:

```java
import static java.util.Objects.requireNonNull;

final class AccountService {
    void update(String accountId) {
        requireNonNull(accountId, "accountId");
        // Phần còn lại của nghiệp vụ.
    }
}
```

For methods with generic names such as `get`, `create`, `open`, `parse`, or `render`, writing the class name explicitly usually tells readers the method's origin immediately and avoids tracing back to import lines.

In Java test code, static importing assertion functions is usually very readable; however, still pay attention to overloads accepting primitives, objects, or failure messages, because the selected version can affect comparison behavior and failure messages.

## 9. Output prediction exercises

### Exercise 1: Overloads of `Math.max`

```java
import static java.lang.Math.max;

class ExerciseOne {
    static void run() {
        System.out.println(max(2, 7L));
        System.out.println(max(2.0f, 7));
        System.out.println(max(2, 7));
    }
}
```

**Answer:** `7` (`long` overload), `7.0` (`float` overload), and `7` (`int` overload), respectively. The corresponding return types are `long`, `float`, and `int`.

### Exercise 2: Which method is called?

Given the two classes `NumberRenderer` and `TextRenderer` in section 4:

```java
import static demo.util.NumberRenderer.render;
import static demo.util.TextRenderer.render;

// Trong thân phương thức:
String a = render(10);
String b = render("10");
String c = render(null);
```

**Answer:** `a` is `"number:10"`; `b` is `"text:10"`; `c` is `"text:null"` because `null` cannot convert to primitive `int`, whereas `render(String)` is applicable. Those import lines must reside at the top of a valid compilation unit; the detached presentation is solely for the exercise.

### Exercise 3: Ambiguous call

```java
import static java.util.Objects.requireNonNull;

class ExerciseThree {
    static void run() {
        String id = "A12";
        requireNonNull(id, "required");     // (A)
        requireNonNull(id, () -> "required"); // (B)
        // requireNonNull(id, null);        // (C)
    }
}
```

**Answer:** (A) uses the `String` overload; (B) uses the `Supplier<String>` overload; (C) compile error because `null` is compatible with both parameter types. Having one static import line does not mean only one overload is imported.

### Exercise 4: Member of the current class

```java
import static java.lang.Math.max;

class ExerciseFour {
    static long max(long x, long y) {
        return x + y;
    }

    static void run() {
        System.out.println(max(4, 6));
        System.out.println(Math.max(4, 6));
    }
}
```

**Answer:** prints `10` then `6`. The first call uses the current class's `max` method; the second explicitly specifies `Math.max(int, int)`. Do not mix two meanings—“adding” and “taking the maximum value”—under the same name `max` in real code.

## 10. Key takeaways

- A **single-static-import** for a method name brings all accessible overloads with the same name into scope; not just one signature version.
- Static import governs **the ability to use short names**; name lookup and overload selection rules remain Java's general rules.
- Overloading primarily examines **static types of arguments** and selects in the first applicable phase; import order and receiving variable type are not overload selection criteria.
- Two sources with methods of the same name can create collisions, especially when parameters share signatures or when using `null`.
- Members in the current class can affect lookup of unqualified calls. When needing certainty about origin, write `ClassName.method(...)`.
- Prefer static import for utility methods with clear names; re-check overloaded calls when adding overloads or updating libraries.
