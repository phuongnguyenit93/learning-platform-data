# Static Import Syntax for Fields and Methods

## 1. What is static import and why is it still useful?

`Static import` was introduced in Java 5 to allow source code to use the **short name of a `static` member** belonging to another type, instead of repeating the class name on every access. This feature remains valuable in modern Java, especially when calling math functions, using clearly named constants, or writing test code with assertion methods.

For example, with a `static` method in `java.lang.Math`:

```java
double radius = 3.0;
double area = Math.PI * radius * radius;
int larger = Math.max(10, 20);
```

We can declare static imports and write:

```java
import static java.lang.Math.PI;
import static java.lang.Math.max;

public class Calculation {
    public static void main(String[] args) {
        double radius = 3.0;
        double area = PI * radius * radius;
        int larger = max(10, 20);

        System.out.println(area);
        System.out.println(larger); // 20
    }
}
```

`PI` is still a field of `Math` and `max` is still a method of `Math`. Static import only helps the compiler **resolve names without the type name**; it does not copy fields, create new methods, or turn an instance method into `static`.

This lesson focuses on how to write static imports for **fields** and **methods**, how to use them in regular Java calls, and situations where confusion easily arises when names collide.

After this lesson, you will be able to:

- Write explicit static import syntax and on-demand import syntax with `*` correctly.
- Distinguish regular type imports from `static` member imports.
- Call `static` fields and overloads of `static` methods using a simple name.
- Resolve name collisions and know when to keep class-qualified calls.
- Design readable code, using only techniques that remain appropriate in modern Java.

## 2. Two syntax forms of static import

Java supports two declaration forms at the top of a source file:

```java
import static ten.goi.day.du.CuaKieu.tenThanhVien;
import static ten.goi.day.du.CuaKieu.*;
```

Where:

- `ten.goi.day.du.CuaKieu` identifies the type declaring the member to import, for example `java.lang.Math`. In most situations, write the fully qualified type name in the import declaration.
- `tenThanhVien` is the name of an accessible `static` field or group of `static` methods with the same name from the location where the code is written.
- `*` means importing **accessible `static` members** on demand during name resolution; it is not syntax for calling all methods.

| Form | Example | Effect |
| --- | --- | --- |
| Single-static-import | `import static java.lang.Math.PI;` | Can use `PI` directly |
| Single-static-import | `import static java.lang.Math.max;` | Can call `max(...)` directly |
| Static-import-on-demand | `import static java.lang.Math.*;` | Can use eligible `static` members of `Math` by short name |

The semicolon `;` ends the **import declaration**. Do not add function-call parentheses or parameter lists to the import.

```java
import static java.lang.Math.max;          // ĐÚNG
import static java.lang.Math.PI;           // ĐÚNG
import static java.lang.Math.*;            // ĐÚNG

// import static java.lang.Math.max(int, int); // SAI: import không mang chữ ký
// import static java.lang.Math.PI();          // SAI: trường không phải lời gọi
```

A single-name import declaration for `max` grants access to **all accessible `static` overloads with that name**, not just one specific signature.

### 2.1. Placement of the declaration

Static imports belong to the **top of a compilation unit**: after `package` if present and before class, interface, or enum declarations:

```java
package com.example.geometry;

import java.util.List;              // import kiểu thông thường
import static java.lang.Math.PI;    // import một trường static
import static java.lang.Math.max;   // import phương thức static

public class GeometryTools {
    public static double area(double radius) {
        return PI * radius * radius;
    }

    public static int larger(int first, int second) {
        return max(first, second);
    }
}
```

Regular imports and static imports can appear together in the same file. Do not write `import static` inside a method, inside a code block, or after a class declaration has already started. IDEs often group the two import kinds separately for easier tracking, but this is a formatting convention, not a different execution mechanism.

## 3. Static importing a field

A `static` field belongs to the class or interface that declares it, not to an individual instance. If that field is accessible, static import allows using the field name directly.

```java
import static java.lang.Integer.MAX_VALUE;
import static java.lang.Math.PI;

public class ImportedFieldsDemo {
    public static void main(String[] args) {
        System.out.println(MAX_VALUE); // 2147483647
        System.out.println(PI);        // 3.141592653589793
    }
}
```

Points to distinguish:

- `Integer.MAX_VALUE` is a `public static final int` constant.
- `Math.PI` is a `public static final double` constant.
- Static import **does not require the field to be `final`**. The core requirement here is that the `static` member is accessible.
- Static import does not change the field's type, value, assignability, or synchronization rules.

For instance, `System.out` is a `static` field and can be imported:

```java
import static java.lang.System.out;

public class OutputDemo {
    public static void main(String[] args) {
        out.println("Hello from Java"); // out chính là System.out
    }
}
```

Here, `out` is a **`static` field of `System`**. In contrast, `println(...)` is an **instance method of the `PrintStream` object**, invoked through `out`. Do not infer that `println` can be static imported just because the call usually starts with `System.out`.

In application code, writing `System.out.println(...)` is usually clearer in intent than `out.println(...)`. The example above only clarifies the language rule.

### 3.1. Using `static` fields from application-declared types

Suppose there is a class providing shared limits:

**File `com/example/config/AppLimits.java`**

```java
package com.example.config;

public final class AppLimits {
    public static final int MAX_BATCH_SIZE = 100;
    public static final int DEFAULT_RETRY_COUNT = 3;

    private AppLimits() {
    }
}
```

**File `com/example/service/BatchService.java`**

```java
package com.example.service;

import static com.example.config.AppLimits.MAX_BATCH_SIZE;

public class BatchService {
    public boolean isAcceptable(int size) {
        return size >= 0 && size <= MAX_BATCH_SIZE;
    }
}
```

The field must be accessible from the using class; across two different packages as above, `public` allows importing that member. Static import does not bypass `private`, package-private, or other access rules.

Using well-named constants makes semantics clearer than raw numbers scattered in expressions, but if the name `MAX_BATCH_SIZE` cannot be understood without `AppLimits`, consider keeping `AppLimits.MAX_BATCH_SIZE` to clearly identify the configuration source.

## 4. Static importing a method

Static import is very commonly used with pure computational utility methods:

```java
import static java.lang.Math.max;
import static java.lang.Math.min;

public class RangeDemo {
    public static int clamp(int value, int lower, int upper) {
        if (lower > upper) {
            throw new IllegalArgumentException("lower must not exceed upper");
        }
        return max(lower, min(value, upper));
    }

    public static void main(String[] args) {
        System.out.println(clamp(12, 0, 10)); // 10
        System.out.println(clamp(-5, 0, 10)); // 0
        System.out.println(clamp(6, 0, 10));  // 6
    }
}
```

Both `min` and `max` remain `static` methods of `Math`. When reading the expression `max(lower, min(value, upper))`, the reader directly understands the range-clamping operation.

### 4.1. Importing by method name, not by overload signature

`Math.max` has overloads accepting `int`, `long`, `float`, and `double`. One import suffices:

```java
import static java.lang.Math.max;

public class OverloadImportDemo {
    public static void main(String[] args) {
        int biggerInt = max(7, 15);
        long biggerLong = max(7L, 15L);
        double biggerDouble = max(7.5, 15.25);

        System.out.println(biggerInt);    // 15
        System.out.println(biggerLong);   // 15
        System.out.println(biggerDouble); // 15.25
    }
}
```

The compiler selects an overload using regular **method resolution rules** based on argument types and applicable signatures. Static import only brings the name `max` into the search scope; it does not decide for the compiler which overload is chosen.

### 4.2. Static import does not turn an instance method into a static method

```java
String name = "Java";
int count = name.length(); // length() là phương thức instance của String
```

You cannot replace `name.length()` with `length()` just by using static import. To call an instance method, an appropriate object is still required.

Comparison examples:

| Expression | Member called | Can static import to omit the type name? |
| --- | --- | --- |
| `Math.abs(-5)` | `static` method `abs` | Yes: `import static java.lang.Math.abs;` |
| `Math.PI` | `static` field `PI` | Yes |
| `Integer.parseInt("42")` | `static` method `parseInt` | Yes |
| `"abc".length()` | Instance method `length` | No |
| `System.out.println("ok")` | `println` is an instance method of `PrintStream` | No; only the field `System.out` is `static` |

## 5. How should single-static-import and the `*` form be used?

When only a few names are needed, **explicit import** is usually the more readable choice:

```java
import static java.lang.Math.PI;
import static java.lang.Math.sqrt;
```

When many members sharing the same meaning are genuinely needed, the on-demand syntax can make code shorter:

```java
import static java.lang.Math.*;

public class DistanceDemo {
    public static double distance(double x, double y) {
        return sqrt(pow(x, 2) + pow(y, 2));
    }

    public static double circleArea(double radius) {
        return PI * pow(radius, 2);
    }
}
```

In the example, `sqrt`, `pow`, and `PI` all come from `Math`. The `*` form does not "run" or "load" all methods of the class at import time; it expands **the names considered at compile time**. However, the list of names allowed to appear can be broader than actual needs and increases collision risk as code changes.

| Criterion | Single-member import | `*` import |
| --- | --- | --- |
| Example | `import static java.lang.Math.sqrt;` | `import static java.lang.Math.*;` |
| Easy to see where a name comes from | Usually clearer | May require checking the source class |
| Adding another method from the same class | Needs an import if it is a new name | Can be called immediately if there is no conflict |
| Name collision risk | Limited to imported names | Depends on many names that may be brought into scope |
| Runtime performance impact | No inherent difference from import style | No inherent difference from import style |

For business code, importing only the names actually used usually makes reading easier for reviewers. In test files with many assertion calls from the same library, static import can keep test scripts concise; if using a library outside the JDK, the project must still declare the dependency normally because import does not install libraries.

## 6. Name collisions and resolution

Static import enables using simple names, but simple names can collide with fields, local variables, methods, or members imported from another type.

### 6.1. A closer member or variable shadows the imported name

```java
import static java.lang.Math.PI;

public class PiDemo {
    private static final double PI = 3.0;

    public static void main(String[] args) {
        System.out.println(PI);      // 3.0: trường của PiDemo
        System.out.println(Math.PI); // 3.141592653589793
    }
}
```

`PI` declared directly in the class shadows the static-imported name `PI` in field resolution. The fact that Java allows static import does not mean every reference to `PI` points to `Math.PI`.

Within method scope, a local variable with the same name can further shadow field names:

```java
import static java.lang.Math.PI;

public class LocalNameDemo {
    public static void main(String[] args) {
        double PI = 3.14;
        System.out.println(PI);      // 3.14: biến cục bộ
        System.out.println(Math.PI); // giá trị từ Math
    }
}
```

If the business meaning or source of a name matters, writing the full `Math.PI` is clearer and more reliable than guessing which declaration a simple name points to.

### 6.2. Two static imports introduce the same field name

The following example illustrates an **ambiguous name error**:

```java
import static java.lang.Integer.MAX_VALUE;
import static java.lang.Long.MAX_VALUE;

public class AmbiguousFieldDemo {
    public static void main(String[] args) {
        // System.out.println(MAX_VALUE); // LỖI: tên trường mơ hồ
        System.out.println(Integer.MAX_VALUE);
        System.out.println(Long.MAX_VALUE);
    }
}
```

`Integer.MAX_VALUE` has type `int`; `Long.MAX_VALUE` has type `long`. If code only writes `MAX_VALUE`, there is no basis to determine which field is chosen. The safe approach is to qualify with the type name or only import names that are truly needed without conflicts.

Similarly, `static` methods with the same name from different types can create a confusing overload set or lead to ambiguous calls. Do not rely on static import to obscure the origin of methods with different meanings just because their names match.

### 6.3. Qualifying with the type name is always an unambiguous option

There is no need to remove a static import just because one call wants to use the qualified name:

```java
import static java.lang.Math.max;

public class ExplicitCallDemo {
    public static void main(String[] args) {
        int first = max(4, 9);
        int second = Math.max(4, 9);
        System.out.println(first == second); // true
    }
}
```

You can use the shortened syntax for familiar expressions and the `ClassName.memberName` syntax where emphasis on meaning is needed, or simply omit the static import if the file only calls it once.

## 7. Limitations to understand

### 7.1. Only accessible members can be imported

Static import is subject to the same accessibility rules as writing the qualified name. You cannot import a `private static` field of another class just by adding `import static`.

```java
package demo;

public final class Secrets {
    private static final String INTERNAL_TOKEN = "hidden";
}
```

In another file, the declaration `import static demo.Secrets.INTERNAL_TOKEN;` will be invalid because `INTERNAL_TOKEN` is a `private` field. Static import does not change access scope.

### 7.2. Instance members cannot be imported

If a method or field belongs to an object, create or obtain the object and access it through that object. The `import static` statement applies only to accessible `static` members (and according to the Java language, can also import `static` member types where appropriate; this lesson focuses on fields and methods).

### 7.3. Importing does not create objects or execute methods

The declaration:

```java
import static java.lang.Math.random;
```

does not call `random()` by itself. The method is only called when code executes the corresponding call, such as:

```java
double probabilitySample = random();
```

Class initialization, expression evaluation, exceptions, threads, and data visibility rules still follow regular Java. Static import only concerns how source code references members.

### 7.4. Does not change signature rules or type bounds

Java resolves method calls by argument types as before. Importing `Integer.parseInt` does not make `parseInt(123)` valid, because the `parseInt` overloads require arguments of matching types. Likewise, `import static` does not grant access to a `static` method that is not permitted to be called from the current scope.

## 8. Compilable comprehensive example

The following example uses `static` members from two JDK utility groups: the constant `PI`, and the `max` and `min` methods of `Math`; all operations remain appropriate in modern Java.

```java
import static java.lang.Math.PI;
import static java.lang.Math.max;
import static java.lang.Math.min;

public class StaticImportExample {
    static double circleArea(double radius) {
        if (radius < 0) {
            throw new IllegalArgumentException("radius must be >= 0");
        }
        return PI * radius * radius;
    }

    static int clamp(int value, int lower, int upper) {
        if (lower > upper) {
            throw new IllegalArgumentException("Invalid range");
        }
        return max(lower, min(value, upper));
    }

    public static void main(String[] args) {
        System.out.println(circleArea(2.0)); // 12.566370614359172
        System.out.println(clamp(15, 0, 10)); // 10
        System.out.println(clamp(-3, 0, 10)); // 0
    }
}
```

If the three static import lines are removed, the method bodies can be written with `Math.PI`, `Math.max(...)`, and `Math.min(...)` with the same meaning. Depending on length and name recognizability, either approach can be a good choice in code review.

### Practice exercises

1. Change `import static java.lang.Math.PI;` to the type-qualified form `Math.PI`. Observe that the area calculation result does not change.
2. Replace the three import lines with `import static java.lang.Math.*;`; re-read the code to identify which names come from `Math`.
3. Add a local variable `double PI = 3.0;` inside `main` and compare `PI` with `Math.PI`. Explain why they can differ.
4. Try also importing `Long.MAX_VALUE` and `Integer.MAX_VALUE` and then referencing `MAX_VALUE`; find a way to resolve the collision while keeping the source name clear.

## 9. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| “Static import creates a copy of the constant or method.” | Static import only allows the member name to be written shorter at the code location. |
| “Regularly importing `Math` allows calling `max(1, 2)`.” | Type import enables using the type name `Math`; calling `max` without the class name requires an appropriate static import or a declaration in the current scope. |
| “`import static` requires the field to be `final`.” | The field only needs to be `static` and accessible; `final` is not a syntax requirement. |
| “Instance methods can be static imported.” | Only `static` members can be imported this way. |
| “Each overload of `Math.max` needs a separate import.” | A single-static-import for the name `max` grants access to all accessible `static` overloads with the same name. |
| “The `*` form makes the JVM load and call all methods.” | The `*` form serves compile-time name resolution, not method execution. |
| “A static-imported name always wins over local names.” | Java's name resolution rules still apply; local names or class members can shadow imported names. |
| “Static import makes the program faster.” | Shorter syntax creates no inherent runtime performance benefit. |

## 10. Project usage guidelines

- **Prefer explicit static import** when using only a few constants or methods with clear names such as `PI`, `max`, `min`.
- **Keep the type name** when a member's origin is hard to identify, when there are name collisions, or when the declaring type carries important business meaning.
- **Do not use static import to hide dependencies**: the imported class and member must still exist on the appropriate classpath/module path and must have valid access permissions.
- **Read the full context** when a name has no prefix: it may be a local variable, a class field, a class method, or a static-imported member.
- **Use modern Java capabilities purposefully**: static import remains widely supported, but should be applied when it genuinely makes expressions shorter and easier to understand.

## References

- [Java Language Specification, Java SE 25 — §7.5.3 Single-Static-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.3) — syntax and importing a single `static` member name.
- [Java Language Specification, Java SE 25 — §7.5.4 Static-Import-on-Demand Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.4) — importing accessible `static` members on demand.
- [Java Language Specification, Java SE 25 — §6.5 Determining the Meaning of a Name](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.5) — name resolution and selecting the referenced member.
- [Java SE 25 API — `Math`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html) — examples of `static` fields, `static` methods, and overloads still used in modern Java.
