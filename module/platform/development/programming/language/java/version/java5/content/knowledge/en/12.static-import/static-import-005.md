# Accessibility Rules and Name Resolution

## 1. What does static import solve?

In Java, `static` members belong to the declaring type, so they are usually accessed via the type name: `Math.max(4, 7)`, `Math.PI`, or `Objects.requireNonNull(value)`. Since Java 5, **static import** allows using simple names `max(4, 7)`, `PI`, `requireNonNull(value)` after declaring an appropriate import at the top of the file.

For example, the following two ways both call the `Math.max` method:

~~~java
int greater = Math.max(4, 7); // Dùng tên kiểu
~~~

~~~java
import static java.lang.Math.max;

public final class GreaterExample {
    public static void main(String[] args) {
        int greater = max(4, 7); // Dùng tên đơn giản nhờ static import
        System.out.println(greater); // 7
    }
}
~~~

Static import is a **compile-time name lookup mechanism**: it does not copy methods, does not create objects, and does not cause a `static` member to execute when the import statement is read. Both calls above have the same target method invocation meaning when resolved identically.

In the `JAVA_VERSION_JAVA5` module, static import is a Java 5 feature that remains useful in modern Java, especially when constant/method names are repeated many times. However, omitting the type name also removes reading context; therefore, it is important to understand **access permissions, import scope, name-shadowing rules, and how to handle colliding names**.

**Lesson objectives:**

- Distinguish regular `import` from `import static`; understand both single-name import and on-demand import (`*`).
- Identify which members are permitted to be static imported and which access restrictions remain preserved.
- Resolve simple names when local variables, parameters, fields, and imported members share the same name.
- Explain behavior with `static` methods brought in via import, including overloads and ambiguous situations.
- Choose when static import makes code more readable and when to use an explicit type name.

## 2. Syntax and effective scope

Static imports are written at the **compilation unit level** (Java source file), after the `package` declaration if present and before type declarations. Two common forms:

~~~java
import static java.lang.Math.PI;  // Single-static-import
import static java.lang.Math.max; // Single-static-import
~~~

~~~java
import static java.lang.Math.*;   // Static-import-on-demand
~~~

| Form | Meaning | Example after import |
| --- | --- | --- |
| `import static TenKieu.tenThanhVien;` | Enables lookup of accessible `static` members with that name | `max(2, 5)`, `PI` |
| `import static TenKieu.*;` | Enables lookup of accessible `static` members of the type when needed | `sin(x)`, `cos(x)`, `PI` |
| `import TenKieu;` | Imports a **type name**, to reference the type with a simple name | `List<String>` instead of `java.util.List<String>` |

The `*` in static import does **not** mean copying or executing all members, and also does not pull sub-types in a package. It only affects compile-time name lookup. For instance, `import static java.lang.Math.*;` is not equivalent to `import java.lang.*;`.

Some limiting rules:

1. The type before the member name must be an **accessible type** via the name written in the import; do not write a static import pointing to a package.
2. The imported name must correspond to an **accessible static member**, including methods, fields, enum constants, or eligible static member types. Instance members are not imported this way.
3. The import applies to **the current source file**; it does not automatically carry over to other files in the same package.
4. Multiple static imports can be declared in the same file, but each name appearing at a usage site must still be resolved unambiguously by the compiler.
5. A single-static-import declaration for a method name can provide **multiple overloads** with the same name, as long as they are accessible members.

A Java file can contain both regular imports and static imports. Grouping static imports separately is a formatting convention to aid readability; Java does not require a specific grouping order between import kinds.

## 3. Types of members permitted to be accessed

### 3.1. `static` fields and constants

~~~java
import static java.lang.Math.PI;

public final class CircleArea {
    public static double area(double radius) {
        if (radius < 0) {
            throw new IllegalArgumentException("radius must be non-negative");
        }
        return PI * radius * radius;
    }
}
~~~

`PI` in `area` resolves to `java.lang.Math.PI`. Static import can be used with `static` fields in general, not just `static final` fields; however, **importing a mutable field does not make it immutable**. In code needing to protect shared state, writability and concurrency issues must still be controlled just as when using the qualified type name.

### 3.2. `static` methods

~~~java
import static java.lang.Math.max;
import static java.util.Objects.requireNonNull;

public final class Inventory {
    public static int normalize(int requested, int minimum) {
        return max(requested, minimum);
    }

    public static String requireSku(String sku) {
        return requireNonNull(sku, "sku is required");
    }
}
~~~

Both `max` and `requireNonNull` remain `static` methods of their original classes. Using a simple name does not turn them into instance methods, nor does it alter the meaning of parameters.

### 3.3. Enum constants and static member types

Enum constants are `static` members, so they can also be static imported:

~~~java
import static java.time.DayOfWeek.MONDAY;

import java.time.DayOfWeek;

public final class WeekStart {
    public static DayOfWeek firstDay() {
        return MONDAY;
    }
}
~~~

Static import can also access **static member types** (e.g. eligible nested types). In Java, the member type `Map.Entry` of the `Map` interface is static, so the following declaration is valid:

~~~java
import static java.util.Map.Entry;

import java.util.Map;

public final class EntryExample {
    public static Entry<String, Integer> sample() {
        return Map.entry("count", 3);
    }
}
~~~

In applications, `import java.util.Map.Entry;` or `Map.Entry` is usually clearer for nested types. The example above mainly serves to understand the scope supported by static import. `Map.entry(...)` was added after Java 5 and remains an API used in modern Java.

### 3.4. Members **not** imported via static import

~~~java
// Sai: length() là phương thức instance của String.
// import static java.lang.String.length;

// Sai: Math là một kiểu, không phải thành viên static đang được nêu tên.
// import static java.lang.Math;
~~~

Using an instance method still requires a receiver object:

~~~java
String text = "java";
int size = text.length(); // 4
~~~

To static import a member, the compiler must see that the member exists in static form and is **accessible** according to language rules.

## 4. Accessibility: import does not bypass `public`, `protected`, or `private`

Static import does not open up extra member visibility. Java access rules apply just as when using explicit type and member names:

| Member | Can it be static imported from the usage site? |
| --- | --- |
| `public static` in an accessible type | Yes, if not restricted by other rules on type/module accessibility |
| `private static` | Only where accessing private members is permitted by Java rules |
| `protected static` | Must satisfy same-package or valid subclass access conditions |
| `static` member with no access modifier | Only within the permitted package scope |
| Instance member | No; must be accessed via an object or valid instance invocation |

For example, suppose a library declares:

~~~java
package example.library;

public final class Limits {
    public static final int PUBLIC_LIMIT = 100;
    private static final int INTERNAL_LIMIT = 200;

    private Limits() {}
}
~~~

In a source file belonging to another package:

~~~java
package example.client;

import static example.library.Limits.PUBLIC_LIMIT;
// import static example.library.Limits.INTERNAL_LIMIT; // Không truy cập được

public final class LimitClient {
    public int publicLimit() {
        return PUBLIC_LIMIT;
    }
}
~~~

`INTERNAL_LIMIT` remains `private`. Importing does not allow code outside the permission scope to use it.

For projects using the Java Platform Module System, accessibility also depends on whether the source module `exports` the package to the consuming module. Importing also cannot bypass module encapsulation rules. This matters when working with modern Java libraries or modules.

## 5. Simple name resolution: what does the compiler look for?

When encountering `PI`, `max(...)`, or `MONDAY`, the compiler does not mechanically bind every name to a declared static import. Java distinguishes **name kinds and usage contexts** such as variable names, type names, and method names; it then evaluates declarations in scope, accessibility, and *shadowing/hiding* rules.

A suitable mental model when reading code:

~~~text
Tên xuất hiện: PI hoặc max(...)
          |
          v
Có khai báo hợp lệ trong phạm vi hiện tại?
  - biến cục bộ / tham số / thành viên của kiểu
  - tên được kế thừa (khi thích hợp)
          |
          v
Các import áp dụng được?
  - import trực tiếp một tên
  - import theo nhu cầu (*)
          |
          v
Tên có duy nhất và truy cập được không?
  - field/type: kiểm tra khai báo và phạm vi tên
  - method: kiểm tra các overload, kiểu đối số
          |
          +--> Có: gắn tới thành viên được chọn
          |
          +--> Không: lỗi biên dịch hoặc yêu cầu ghi rõ tên kiểu
~~~

This is a **learning model**, not a verbatim copy of all steps in the Java Language Specification. Exact rules differ between variables, types, and methods; a single priority order cannot be used for every case. Below are the most notable situations.

### 5.1. Local variables and parameters can shadow imported field names

~~~java
import static java.lang.Math.PI;

public final class ShadowingExample {
    static double printSelection(double PI) {
        System.out.println(PI);      // Tham số PI
        System.out.println(Math.PI); // Hằng Math.PI
        return PI;
    }

    static void localVariableExample() {
        double PI = 3.0;
        System.out.println(PI);      // Biến cục bộ 3.0
        System.out.println(Math.PI); // Hằng chuẩn của Math
    }
}
~~~

Even though `PI` is static imported, a parameter or local variable with the same name in a closer scope causes the name `PI` here to bind to that variable. Writing `Math.PI` retrieves the exact `Math` constant in all cases.

This rule does not apply only to static imports. It is part of how Java handles scoping and shadowing in general. In code review, two variables with the same name are usually a signal to rename or add a type name so readers do not have to infer.

### 5.2. Fields of the current class can shadow imported fields

~~~java
import static java.lang.Math.PI;

public final class LocalFieldExample {
    private static final double PI = 3.0; // Giá trị cố tình khác Math.PI

    public static double localConstant() {
        return PI;       // LocalFieldExample.PI
    }

    public static double standardConstant() {
        return Math.PI;  // java.lang.Math.PI
    }
}
~~~

A member field name of the current class takes priority in this context. There is no reason to rely on imports when a name is easily confused: use `Math.PI` or rename the internal constant.

### 5.3. Type names can also collide

Static import can bring a static member type into scope. If the same compilation unit contains a type declaration, another type import declaration, or a matching nested name, the simple name can be shadowed or become invalid depending on the case. Do not try to fix it by adding more imports; qualified names like `Map.Entry` clearly express where the type originates.

## 6. Two static imports with the same name: when is there an error?

Suppose we simultaneously import on demand from two classes that both have a `PI` constant:

~~~java
import static java.lang.Math.*;
import static java.lang.StrictMath.*;

public final class ConflictingImports {
    public static double circumference(double radius) {
        // return 2 * PI * radius; // Lỗi: PI không xác định duy nhất
        return 2 * Math.PI * radius; // Rõ ràng
    }
}
~~~

Both `import static ...*` declarations can be valid; **using the unqualified name `PI`** leads to ambiguity due to two fields having the same name. The compiler does not randomly pick a field based on import order. For this case, use `Math.PI` or import only the exact member needed.

For methods, a collision can also occur if multiple methods with the same name from static imports are equally applicable candidates and Java cannot select a single unique method. For example, if `helpers.A` and `helpers.B` both provide `public static String format(String)` and are both imported, `format("x")` may fail to determine the call target. The stable fix is to write `A.format("x")` or `B.format("x")`.

**Points to distinguish:**

- Two imports do not necessarily cause an error right at declaration; the kind of imported name and how it is used determine whether the collision is valid, shadowed, or ambiguous.
- For field names like `PI`, a **single-static-import** can shadow a same-named member coming from a **static-import-on-demand**. For example, `import static java.lang.Math.PI;` combined with `import static java.lang.StrictMath.*;` still allows `PI` to resolve from `Math`. This rule differs from having two `*` imports both providing `PI`. Do not mechanically apply "whoever comes first wins."
- When the compiler reports an *ambiguous reference*, placing the type name at the usage site is usually easier to maintain than relying on complex shadowing rules.

## 7. Overloaded methods and static import

A class can declare multiple `static` methods with the same name but accepting different parameter types. The declaration:

~~~java
import static java.lang.Math.max;
~~~

can make accessible `Math.max` overloads usable by simple name. The compiler still performs regular **method invocation/overload resolution** rules to choose an overload from the arguments passed in.

~~~java
import static java.lang.Math.max;

public final class MaxExamples {
    public static void main(String[] args) {
        int small = max(10, 20);       // max(int, int)
        long large = max(10L, 20L);    // max(long, long)
        double real = max(2.5, 3.5);   // max(double, double)

        System.out.println(small); // 20
        System.out.println(large); // 20
        System.out.println(real);  // 3.5
    }
}
~~~

Static import does not create a new method named `max` and does not change the parameter types that `Math.max` accepts. If argument types do not match or there are multiple equally specific candidates, the compiler can still report an error.

### When the current class also declares a method with the same name

~~~java
import static java.lang.Math.max;

public final class LocalMethodExample {
    private static int max(int a, int b) {
        return a - b; // Cố tình khác nghĩa Math.max để minh họa
    }

    public static int calculate() {
        return max(9, 4);      // Phương thức của LocalMethodExample: 5
    }

    public static int calculateWithMath() {
        return Math.max(9, 4); // Phương thức của Math: 9
    }
}
~~~

This example shows why a single method name is not enough to show ownership when reading code. Declarations with the same name in the current class can govern resolution, while overloads/imports must obey Java rules. For important APIs or code with many overloads, using `Math.max` directly is usually clearer.

### Instance methods do not become static

Static import affects only `static` names. It does not help you call an instance method without a receiver object:

~~~java
String text = "java";
int count = text.length(); // length() cần String cụ thể
~~~

You cannot write `import static java.lang.String.length;` to turn `length()` into a standalone callable method.

## 8. Precedence between variable names, type names, and method names

The same spelling can have different meanings depending on context:

| Syntax after import | What the compiler looks for | Notes |
| --- | --- | --- |
| `PI` in expression `PI * r * r` | Field/variable value | Local variables or class fields can shadow imported names |
| `max(3, 8)` | Method named `max` with applicable overload | Considers argument types; collisions can cause errors |
| `MONDAY` in `return MONDAY;` | Static-imported enum constant | Constant name can collide with other names in scope |
| `Entry<String, Integer>` | Type name | Member type can be imported, but `Map.Entry` is usually more readable |
| `Math.max(3, 8)` | Member `max` of `Math` | Needs no static import and reduces ambiguity |

A useful distinction: a field name in an expression is a **value**, whereas a method name followed by `(...)` is a **call**; Java does not treat a field with the same name as a method overload. However, identical spelling can still make it difficult for readers to identify the origin of a value or behavior.

If you see a hard-to-identify reference, the practical inspection order is: check local declarations and class members, inspect import declarations, identify the type/value of each name, then read compiler messages. When in doubt, write `ClassName.memberName` in full at the usage site.

## 9. Explicit name import or `*` import?

Some code with many mathematical formulas makes sense when importing a group of methods:

~~~java
import static java.lang.Math.cos;
import static java.lang.Math.sin;

public final class Vector2D {
    public static double x(double magnitude, double angle) {
        return magnitude * cos(angle);
    }

    public static double y(double magnitude, double angle) {
        return magnitude * sin(angle);
    }
}
~~~

The names `cos` and `sin` have clear context in a class dedicated to mathematical formulas. However, a business logic class like `OrderService` using `max` only once is usually easier to understand with `Math.max(...)`.

| Option | When appropriate | Points to watch |
| --- | --- | --- |
| No static import, use `Math.max` | Few calls, multiple utilities with similar names, need to emphasize origin | Many type names can make expressions long |
| `import static java.lang.Math.max;` | Repeatedly calling a clear-meaning member | Easy to lose context if names are common like `of`, `get`, `valueOf` |
| `import static java.lang.Math.*;` | File with many math operators/constants and consistent conventions | Large name set, prone to ambiguity as code evolves |

Avoid indiscriminate `*` static imports in large applications. However, this is a **readability and maintainability convention**, not a language prohibition. Explicit static imports also do not completely eliminate collisions when a new declaration with the same name is introduced.

## 10. Modern Java scenarios: testing and input validation

### 10.1. Validating arguments with `Objects.requireNonNull`

~~~java
import static java.util.Objects.requireNonNull;

public final class AccountId {
    private final String value;

    public AccountId(String value) {
        this.value = requireNonNull(value, "value must not be null");
    }

    public String value() {
        return value;
    }
}
~~~

In a small class using a single check, both `Objects.requireNonNull(...)` and `requireNonNull(...)` are valid. When the import does not obscure ownership, it can make the validation condition stand out more.

### 10.2. Assertions in unit tests

Modern Java testing libraries often provide `static` methods for writing checks, such as `assertEquals`, `assertTrue`. With **JUnit Jupiter** (a library outside the JDK), static imports can be used:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        int result = 2 + 3;
        assertEquals(5, result);
        assertTrue(result > 0);
    }
}
~~~

This is a typical example where simple names express a single common operation in a test file. If you define your own `assertEquals` method with a different meaning in the same file or bring in another library with the same name, re-verify name resolution.

### 10.3. Constants from an enum in a rule set

~~~java
import static java.time.DayOfWeek.SATURDAY;
import static java.time.DayOfWeek.SUNDAY;

import java.time.DayOfWeek;

public final class CalendarRules {
    public static boolean isWeekend(DayOfWeek day) {
        return day == SATURDAY || day == SUNDAY;
    }
}
~~~

This style expresses concisely when only two enum constants are used repeatedly. If a file works with multiple enums sharing constant names like `OPEN`, `CLOSED`, using `Status.OPEN` or the qualified type name will be easier to recognize.

## 11. Common errors and how to fix them

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `cannot find symbol` when calling `max(...)` | Missing import, wrong class imported, or method not in scope | Add the right `import static java.lang.Math.max;` or use `Math.max(...)` |
| `non-static ... cannot be referenced from a static context` or invalid import | Attempting to access an instance member like a static member | Use an actual object or change the API design |
| `... has private access` | Member is not permitted to be accessed from the current location | Use the exposed public API or adjust access design in the owning module |
| `reference ... is ambiguous` | Multiple members share the same name and are all eligible | Write the type name explicitly; narrow imports and avoid overly broad `*` |
| Unexpected result even though code compiles | A local variable, field, or method in the class shadows the imported name | Check shadowing; call `Math.PI`, `Math.max`, or rename |
| Using `import static TenKieu;` | Syntax error: neither member nor `*` is specified | `import static TenKieu.tenThanhVien;` or `import static TenKieu.*;` |
| Hard-to-read code due to `of(...)`, `get(...)`, `MAX` appearing everywhere | Simple name is too generic, origin hard to guess | Keep the type name at the usage site |

Distinguish **compile errors** from **design flaws**: a static import can be completely valid yet make business code hard to inspect, especially when readers must open the import list to know which class `of(...)` calls.

## 12. Name resolution reasoning exercises

Consider the following Java file. Lines with Q&A comments are placed in a compilable program:

~~~java
import static java.lang.Math.PI;
import static java.lang.Math.max;

public final class NameResolutionPractice {
    private static final int DEFAULT = 10;

    public static void main(String[] args) {
        double PI = 3.0;
        int max = 100;

        System.out.println(PI);            // (A)
        System.out.println(Math.PI);       // (B)
        System.out.println(max);           // (C)
        System.out.println(max(4, 9));     // (D)
        System.out.println(DEFAULT);       // (E)
    }
}
~~~

**Questions:**

1. Do `(A)` and `(B)` print the same value? Explain the shadowing mechanism.
2. In `(C)` and `(D)`, why does using the same word `max` not necessarily cause a collision?
3. Where is `DEFAULT` resolved from?
4. If you add `import static java.lang.StrictMath.*;` and call `PI` in a method **without a local `PI` variable**, what happens to name resolution? If you want to read `Math.PI` accurately, how should you fix it?
5. If you add a `max(int, int)` method to the `NameResolutionPractice` class, which class's method does `max(4, 9)` use? How do you specify `Math.max` explicitly?

### Answers and explanations

1. `(A)` prints `3.0` because `PI` is a local variable; `(B)` prints the higher-precision `Math.PI` value. Static import does not alter local variable scope.
2. `(C)` prints `100` because `max` here is a variable name in an expression; `(D)` prints `9` because `max(...)` is method-call syntax. The compiler distinguishes variable names and method names by context.
3. `(E)` prints `10`, which is the `static final DEFAULT` field of the class itself.
4. This file already has a single-static-import for `Math.PI`, so when adding `import static java.lang.StrictMath.*;`, the name `PI` does not switch to `StrictMath` just because of import order. The single-static-import of field `Math.PI` shadows the on-demand import of the same name. If there are only two on-demand imports and no closer name, `PI` becomes ambiguous. Writing `Math.PI` is always transparent.
5. If a `max(int, int)` method is declared in the same class, the unqualified call binds to the class's method under name resolution rules; to specify the library, write `Math.max(4, 9)`.

## 13. Checklist when reviewing static imports

Before keeping a static import in Java source:

1. **Clear origin:** Can readers guess the owner of `max`, `requireNonNull`, or `assertEquals`?
2. **Valid access permissions:** Is the member truly `static` and accessible by package/module rules?
3. **No shadowing of important names:** Is there a local variable, parameter, field, method, or other type with the same name?
4. **No collisions created:** Do multiple static imports or wildcard imports make a name ambiguous?
5. **Maintainable:** If new overloads or libraries with the same name are added later, will simple names remain easy to understand?
6. **Worth using:** Does the benefit of reducing type-name repetition outweigh the loss of context?

Static import is a **source-level name-shortening** feature that does not affect `static` nature or access permissions. Putting simple names in the right places makes formulas, checks, and test code easier to read. When scope risks collisions or method meaning is not obvious, keeping `ClassName.memberName` is the clear and stable choice for modern Java.
