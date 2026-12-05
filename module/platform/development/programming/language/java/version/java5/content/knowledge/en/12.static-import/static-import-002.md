# Importing a Single Static Member

## 1. Objectives and context

**Static import** is a syntax introduced in Java 5 that allows direct reference to an **accessible `static` member** of a type without repeating the class name on every use. In modern Java, this syntax remains useful for mathematical constants, utility functions, collection factory methods, and assertion functions in test code.

This lesson belongs to the **Static import** chapter of the **JAVA_VERSION_JAVA5** module, focusing on **importing a specific static member**. Examples use standard APIs that remain relevant today; core examples can compile using syntax from Java 5.

After this lesson, the reader should be able to:

- Write `import static PackageName.ClassName.memberName;` correctly.
- Distinguish importing a **static field** from importing a **static method** by name.
- Understand that static import shortens names in source code, without creating objects or changing how methods operate.
- Know how to handle cases of shadowed names, collisions, importing methods with multiple overloads, and access permission requirements.
- Select which members should be static imported so that code still clearly shows its origin.

## 2. Single-static-import syntax

Declare a single member following the pattern:

~~~java
import static ten.package.TenKieu.tenThanhVien;
~~~

Where:

| Component | Meaning |
|---|---|
| `import static` | Declares importing a static member |
| `ten.package.TenKieu` | Fully qualified name of the class, interface, or type containing the member |
| `tenThanhVien` | Name of an accessible static field, static method, or static member type |
| `;` | Ends the import declaration |

Example importing **a constant**:

~~~java
import static java.lang.Math.PI;

public class CircleArea {
    public static void main(String[] args) {
        double radius = 3.0;
        double area = PI * radius * radius;
        System.out.println(area);
    }
}
~~~

The line `import static java.lang.Math.PI;` allows writing `PI` instead of `Math.PI` within the scope where that name can be used.

Example importing **a method name**:

~~~java
import static java.lang.Math.max;

public class LargerValue {
    public static void main(String[] args) {
        int larger = max(10, 25);
        System.out.println(larger); // 25
    }
}
~~~

The line `import static java.lang.Math.max;` allows calling `max(10, 25)` instead of `Math.max(10, 25)`.

Important point: the word `static` in the import line **does not mean declaring a new member**. It only allows the compiler to look up an already existing member when encountering the short name in the current file.

## 3. Comparing qualified calls and calls after static import

The two versions below use the same `Math.max` method:

**Calling with the class name:**

~~~java
public class ScoreWithoutStaticImport {
    public static void main(String[] args) {
        int highest = Math.max(75, 90);
        System.out.println(highest);
    }
}
~~~

**Calling after importing a specific member:**

~~~java
import static java.lang.Math.max;

public class ScoreWithStaticImport {
    public static void main(String[] args) {
        int highest = max(75, 90);
        System.out.println(highest);
    }
}
~~~

Both approaches return `90`. The second call still uses the static method in `java.lang.Math`. Static import does not make the calculation faster, does not turn the method into an instance method, and does not affect how `max` chooses the larger value.

Another case is a constant:

~~~java
import static java.lang.Integer.MAX_VALUE;

public class CapacityLimit {
    public static void main(String[] args) {
        System.out.println(MAX_VALUE); // 2147483647
    }
}
~~~

In this example, `MAX_VALUE` is a `public static final` field of `Integer`. Static import shortens writing the constant when used multiple times; it does not create a copy of the field and does not change the constant's value.

### When does shortening names bring benefits?

If a calculation needs to use the same name multiple times, static import can make the expression easier to read:

~~~java
import static java.lang.Math.PI;
import static java.lang.Math.sqrt;

public class CircleMetrics {
    public static void main(String[] args) {
        double radius = 4.0;

        double circumference = 2.0 * PI * radius;
        double area = PI * radius * radius;
        double distance = sqrt(9.0 + 16.0);

        System.out.println(circumference);
        System.out.println(area);
        System.out.println(distance); // 5.0
    }
}
~~~

Although this example has **two single-static-import declarations**, each line still imports only **one specific name**: `PI` and `sqrt`. Readers can quickly identify the dependent members without having to import all members of `Math`.

## 4. How does regular import differ from static import?

`import` and `import static` address two different needs:

| Purpose | Declaration | Usage |
|---|---|---|
| Use a type name without its package name | `import java.util.Collections;` | `Collections.emptyList()` |
| Call a static method directly | `import static java.util.Collections.emptyList;` | `emptyList()` |
| Reference a static constant directly | `import static java.lang.Math.PI;` | `PI` |
| Call an instance method of an object | Do not use static import | `text.length()`, `list.size()` |

Example importing the `Collections` type:

~~~java
import java.util.Collections;
import java.util.List;

public class RegularImport {
    public static void main(String[] args) {
        List<String> names = Collections.emptyList();
        System.out.println(names.size()); // 0
    }
}
~~~

And importing the static method `emptyList`:

~~~java
import static java.util.Collections.emptyList;
import java.util.List;

public class StaticMethodImport {
    public static void main(String[] args) {
        List<String> names = emptyList();
        System.out.println(names.size()); // 0
    }
}
~~~

`emptyList` is a **generic static** method of `Collections`. Static importing does not change the return type or generic rules; in this example, the result is still an empty `List<String>` to which elements cannot be added.

**Do not confuse:** `import java.lang.Math;` (without `static`) only imports the type name `Math`; that declaration does not allow writing `max(1, 2)` without the name `Math`.

## 5. Static importing a specific static field

A static field is data attached to the **class**, not to each instance. Immutable fields or constants with clear names are common candidates for single-static-import.

Example:

~~~java
import static java.lang.Math.PI;

public class CylinderVolume {
    public static void main(String[] args) {
        double radius = 2.0;
        double height = 5.0;

        double volume = PI * radius * radius * height;
        System.out.println(volume);
    }
}
~~~

When `PI` is used, the compiler resolves the name according to scope and import rules. If `PI` is not shadowed by a closer declaration, this name points to `Math.PI`.

With self-defined `public static final` fields, the syntax is similar. Suppose a project has two files:

**File `src/main/java/example/config/RetryDefaults.java`:**

~~~java
package example.config;

public final class RetryDefaults {
    private RetryDefaults() {
        // Không tạo đối tượng tiện ích.
    }

    public static final int MAX_ATTEMPTS = 3;
}
~~~

**File `src/main/java/example/app/RetryDemo.java`:**

~~~java
package example.app;

import static example.config.RetryDefaults.MAX_ATTEMPTS;

public class RetryDemo {
    public static void main(String[] args) {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            System.out.println("Lần thử: " + attempt);
        }
    }
}
~~~

When compiled, `MAX_ATTEMPTS` has the same value as `RetryDefaults.MAX_ATTEMPTS`. Choose constant names that are clear enough for readers to understand their meaning, and do not overuse static import if the class name `RetryDefaults` carries important context.

A technical note: **`static` is not synonymous with immutable**. A mutable `public static` field can also be imported if access is valid, but this easily obscures shared state. For new code, prefer encapsulating mutable fields and granting read/write access through a clear API; static import is not a state management tool.

## 6. Static importing a specific static method

When a method is declared `static` and has appropriate access rights, its **method name** can be imported:

~~~java
import static java.lang.Math.abs;

public class Difference {
    public static void main(String[] args) {
        int expected = 20;
        int actual = 17;

        int difference = abs(expected - actual);
        System.out.println(difference); // 3
    }
}
~~~

Writing `abs(expected - actual)` does not alter the argument and does not require instantiating `Math`.

### One method name can have multiple overloads

`Math.max` provides multiple signatures, for example taking two `int`s or two `double`s. When specifically importing the name `max`, all accessible overloads of this name are considered when calling; **there is no syntax to import a single signature such as `max(int, int)`**.

~~~java
import static java.lang.Math.max;

public class ImportedOverloads {
    public static void main(String[] args) {
        int largerInt = max(3, 8);
        double largerDouble = max(2.5, 7.5);

        System.out.println(largerInt);    // 8
        System.out.println(largerDouble); // 7.5
    }
}
~~~

The compiler still applies overload selection rules just as when calling `Math.max(...)`. Importing the name `max` does not create overloads on its own and does not guarantee every set of arguments is valid.

### Generic static methods can be imported

~~~java
import static java.util.Collections.emptyList;
import java.util.List;

public class EmptyNames {
    public static void main(String[] args) {
        List<String> names = emptyList();
        System.out.println(names.isEmpty()); // true
    }
}
~~~

This is a useful example in code working with collections. Static import preserves the generic nature of `emptyList` and does not create new elements.

## 7. Declaration placement and effective scope

A static import declaration sits at the top of a **compilation unit** (usually a `.java` file), after `package` if present and before any top-level type declarations:

~~~java
package example;

import static java.lang.Math.PI;
import static java.lang.Math.sqrt;

public class Geometry {
    public static double hypotenuse(double a, double b) {
        return sqrt(a * a + b * b);
    }

    public static double circleArea(double r) {
        return PI * r * r;
    }
}
~~~

A static import line applies to **the source file containing the declaration**, not automatically to all files in the same package or other classes in the project.

Incorrect syntax forms to avoid:

~~~java
// Sai: import phải đứng ngoài thân class.
// public class Example {
//     import static java.lang.Math.PI;
// }

// Sai: thiếu tên thành viên cuối cùng.
// import static java.lang.Math;

// Sai: import một phương thức instance.
// import static java.lang.String.length;

// Sai: thêm dấu ngoặc gọi hàm vào phần import.
// import static java.lang.Math.max();
~~~

`String.length()` is an instance method, so it is still called on a specific `String`, such as `"Java".length()`. Static import applies only to accessible static members (and certain static member types); it does not turn an instance method into a static one.

### Java auto-imports `java.lang` but does not auto-import its members

Java allows writing `Math.max(1, 2)` without declaring `import java.lang.Math;`, because `java.lang` is implicitly imported. However, to write just `max(1, 2)`, you still need:

~~~java
import static java.lang.Math.max;
~~~

This rule also applies to the constant `PI` and other static members in `java.lang`.

## 8. Access permissions are still checked

Single-static-import does not bypass `public`, `protected`, package scope, or `private`. It only allows short-name access when the member is already **permitted to be accessed from the current location**.

For example, `RetryDefaults.MAX_ATTEMPTS` is `public static final` and the `RetryDefaults` class is also `public`, so a file in another package can import that member. If the field is changed to `private`, the `RetryDemo` file cannot static import the field.

You should not change a field's visibility from `private` to `public` just for the convenience of static import. Prefer an API with a clear contract:

~~~java
package example.config;

public final class RetryDefaults {
    private RetryDefaults() {
    }

    private static final int MAX_ATTEMPTS = 3;

    public static int defaultMaxAttempts() {
        return MAX_ATTEMPTS;
    }
}
~~~

In another file, you can import the method:

~~~java
import static example.config.RetryDefaults.defaultMaxAttempts;
~~~

And call `defaultMaxAttempts()` if this is an intentionally public API. In real projects, API choices depend on stability and encapsulation requirements; static import does not replace API design.

## 9. When an imported name is shadowed

Static import allows using a short name, but a short name can **collide with another variable, field, or method** in the current scope.

Example of a local variable with the same name as an imported constant:

~~~java
import static java.lang.Math.PI;

public class ShadowedPi {
    public static void main(String[] args) {
        double PI = 3.0; // Biến cục bộ che khuất tên PI nhập vào.

        System.out.println(PI);      // 3.0
        System.out.println(Math.PI); // 3.141592653589793
    }
}
~~~

In the body of `main`, the simple name `PI` uses the local variable. If you want to be sure to read the library constant, write `Math.PI` explicitly.

This is especially meaningful in large functions or after adding a new declaration, because the meaning of a short name can change.

### Name collision between imported members

Suppose code simultaneously needs the constants `Integer.MAX_VALUE` and `Long.MAX_VALUE`. If you try to static import both and then use the short name `MAX_VALUE`, the code will face a collision/fail to resolve the name as intended.

Clearer way to write it:

~~~java
public class NumericLimits {
    public static void main(String[] args) {
        int intLimit = Integer.MAX_VALUE;
        long longLimit = Long.MAX_VALUE;

        System.out.println(intLimit);
        System.out.println(longLimit);
    }
}
~~~

If two members have the same name and appear in the same context, the class name tells the reader exactly which value is being used. Whenever adding or modifying imports, re-check each short name for potential conflicts.

With overloaded methods sharing the same name across multiple classes, method resolution rules can become complex. Use `ClassName.methodName(...)` where confusion is likely; there is no need to force static imports on every utility function.

## 10. Why choose importing one member instead of importing all?

There are two syntax forms that are easily confused:

~~~java
// Nhập một tên cụ thể:
import static java.lang.Math.max;

// Nhập các thành viên static đủ điều kiện từ một kiểu:
import static java.lang.Math.*;
~~~

Both are valid, but their impact on **readability and maintainability** differs.

| Criterion | Importing one member | Importing all with `*` |
|---|---|---|
| Dependencies shown at the top of the file | Clear: only the name `max` | Hard to see which members are used |
| Can use the name `PI` without adding a separate import | No | Yes |
| Easy to identify the origin of a short name | Usually easier | Easy to confuse when multiple classes have similar names |
| When a class adds a new static member | Imported name set is explicitly specified | Can change name resolution in some contexts |
| Suitable when only a few members are used | Yes | Usually unnecessary |

For example, when only needing one operation to find the maximum value:

~~~java
import static java.lang.Math.max;
~~~

This declaration directly expresses the dependency. Most ordinary application code will be easier to read if it uses specific imports or writes `Math.max` in full.

Wildcard syntax can make sense in certain test classes or libraries that use very many static members of the same type, but it is not the default choice for every file.

**Note:** static import does not pull all instance methods or all methods in a package into scope; it applies only to valid static members of the stated type.

## 11. Static import or keep the class name?

There is no rule that “fewer characters is always better.” Weigh the clarity of each name:

| Situation | Usually reasonable approach | Reason |
|---|---|---|
| Mathematical formula using `PI` multiple times | `import static java.lang.Math.PI;` | `PI` is a well-known constant, little ambiguity |
| `max` method appearing sporadically | `Math.max(a, b)` | The class name provides context right at the call site |
| Many `abs` calls in a short calculation block | `import static java.lang.Math.abs;` | Reduces repetition while keeping intent clear |
| Test methods `assertEquals`, `assertTrue` | Static import each name from the test library in use | Short, readable test syntax |
| Multiple libraries having `parse` or `create` methods | `ClassName.parse(...)` | Avoids difficulty identifying the origin |
| Internal constants with generic names like `DEFAULT`, `TIMEOUT` | Consider keeping `ClassName.DEFAULT` | The class name helps understand the value's scope |

In modern Java projects, static import works best when member names are **short, distinctive, and familiar in the current context**. For less familiar APIs, the class name usually helps newcomers read the code better.

## 12. Practical example: handling distances and bounds

The following example illustrates using three **single-static-imports** from `java.lang.Math` in a standalone utility. Each import line names only one identifier.

~~~java
import static java.lang.Math.abs;
import static java.lang.Math.max;
import static java.lang.Math.min;

public class BoundedOffset {
    public static int clamp(int value, int lower, int upper) {
        if (lower > upper) {
            throw new IllegalArgumentException("Khoảng giới hạn không hợp lệ");
        }
        return max(lower, min(value, upper));
    }

    public static int differenceFromTarget(int actual, int target) {
        return abs(actual - target);
    }

    public static void main(String[] args) {
        System.out.println(clamp(15, 0, 10));       // 10
        System.out.println(clamp(-3, 0, 10));       // 0
        System.out.println(differenceFromTarget(7, 10)); // 3
    }
}
~~~

Here:

1. `min(value, upper)` ensures the value does not exceed the upper bound.
2. `max(lower, ...)` ensures the value is not less than the lower bound.
3. `abs(actual - target)` takes the magnitude of the integer difference.

This is a simple example using small numbers to illustrate syntax. In code handling arbitrary integers, the subtraction `actual - target` can overflow `int` before calling `abs`; separate design is required if the problem demands exact handling for all integer values. This caveat comes from Java arithmetic rules, **not** from static import.

If the reader is unfamiliar with the formula or needs to see the origin of each operation clearly, you can keep `Math.max`, `Math.min`, and `Math.abs`. The choice only affects code readability.

## 13. Self-check exercises

### Exercise 1 — Replace class name with a specific import

Given the code snippet:

~~~java
public class Circle {
    public static void main(String[] args) {
        double r = 2.0;
        double area = Math.PI * r * r;
        System.out.println(area);
    }
}
~~~

**Requirement:** add **one** static import so that `Math.PI` can be replaced with `PI`.

**Suggested solution:**

~~~java
import static java.lang.Math.PI;

public class Circle {
    public static void main(String[] args) {
        double r = 2.0;
        double area = PI * r * r;
        System.out.println(area);
    }
}
~~~

### Exercise 2 — Predict output with overloaded methods

~~~java
import static java.lang.Math.max;

public class OverloadCheck {
    public static void main(String[] args) {
        System.out.println(max(5, 9));
        System.out.println(max(1.25, 2.75));
    }
}
~~~

**Answer:** prints `9` and `2.75`. A single line `import static ...max;` allows calling available overloads with the same name, not just a single signature.

### Exercise 3 — Explain shadowed name

~~~java
import static java.lang.Integer.MAX_VALUE;

public class ShadowCheck {
    public static void main(String[] args) {
        int MAX_VALUE = 10;
        System.out.println(MAX_VALUE);
        System.out.println(Integer.MAX_VALUE);
    }
}
~~~

**Answer:** the first line prints `10` because the local variable `MAX_VALUE` shadows the imported constant; the second line prints `2147483647` thanks to using the class name to specify the origin clearly.

### Exercise 4 — Fix invalid import declarations

Examine the independent lines:

~~~java
// A
// import static java.lang.Math;

// B
// import static java.lang.Math.sqrt();

// C
// import static java.lang.Math.sqrt;

// D
// import java.lang.Math;
~~~

**Answer:** `C` is the valid single-member static import declaration. `A` is missing the member name, `B` must not include method-call parentheses in the import; `D` is a valid type import but does not allow calling `sqrt(...)` without the name `Math`.

### Exercise 5 — Decide whether to static import

A Java file uses `Math.max` once, and a custom library has another `max` method. Should you write `max(a, b)` after static import or `Math.max(a, b)`?

**Hint:** prefer `Math.max(a, b)` in this case. The class name distinguishes Java's standard method from the custom method, while the shortening benefit occurs only once. Not every static name needs to be imported.

### Exercise 6 — Write a utility method using one static import

**Requirement:** define `largerOfThree(int a, int b, int c)` using only one static import line for `Math.max`.

**Suggested solution:**

~~~java
import static java.lang.Math.max;

public class LargerOfThree {
    static int largerOfThree(int a, int b, int c) {
        return max(max(a, b), c);
    }

    public static void main(String[] args) {
        System.out.println(largerOfThree(7, 12, 4)); // 12
    }
}
~~~

## 14. Key takeaways

**`import static fully.qualified.Type.member;` imports a specific static member name** into the scope of a Java file. You can import static fields like `Math.PI`, static methods like `Math.max`, or generic methods like `Collections.emptyList`. When the imported name is a method with multiple overloads, eligible overloads with the same name are still considered according to Java's method selection rules.

Static import only assists with **how names are written in source code**. It does not create objects, does not alter method behavior, does not bypass access permissions, and does not take effect in other files. In modern Java, use single-static-import when the shortened name genuinely improves readability; if the origin could easily be confused, keep calling `ClassName.memberName`.
