# Name Collisions Among Imported Static Members

## 1. Context and objectives

`static import` was introduced in Java 5 and remains useful in modern Java: it allows using the **short name** of `static` members without writing the class name on each reference. For example, after `import static java.lang.Math.PI;`, you can write `PI` instead of `Math.PI`.

However, when a source file imports multiple members sharing the same name, readers and the compiler must determine **which member is being referenced**. Some cases fail right at the `import` declaration; some cases only fail when the name is used; and some cases validly select one member under scope or overload rules, even if the programmer thought another member was being called.

After this lesson, you will be able to:

- Distinguish `import static Type.MEMBER;` and `import static Type.*;`.
- Analyze name collisions of constant fields, `static` methods, and nested types.
- Understand **name shadowing** and **overload call resolution** rules.
- Resolve conflicts by writing the class name explicitly, narrowing imports, and giving methods clear names.

## 2. Review of the two static import forms

| Form | Example | Meaning |
| --- | --- | --- |
| Specific name import (*single-static-import*) | `import static java.lang.Math.PI;` | Imports `static` members named `PI` that the program has permission to access. |
| On-demand import (*static-import-on-demand*) | `import static java.lang.Math.*;` | Allows using accessible `static` members of `Math` by short name when needed. |

`import static` can apply to **`static` fields**, **`static` methods**, and **`static` member types** (such as nested types). It does not turn instance members into `static` and does not create copies of constants or methods.

Example of a valid Java file:

```java
import static java.lang.Math.PI;
import static java.lang.Math.max;

public class Geometry {
    public static double circleArea(double radius) {
        return PI * radius * radius;
    }

    public static int larger(int left, int right) {
        return max(left, right);
    }
}
```

`PI` and `max` still belong to `java.lang.Math`. The two `import` statements only enable writing short names in **the source file declaring the imports**; they do not affect other Java files in the same package.

## 3. Field name collisions: two constants with the same name

Two standard classes `Math` and `StrictMath` both have a constant `PI`. Consider the following file:

```java
import static java.lang.Math.PI;
import static java.lang.StrictMath.PI;

public class AmbiguousPi {
    public static double area(double radius) {
        return PI * radius * radius; // Lỗi biên dịch: PI mơ hồ
    }
}
```

Two declarations import a field named `PI` from **two different classes**. When `PI` is used without the class name, the compiler cannot select one of the two fields. This still causes an error even though both constants have the same mathematical value: **equal values do not resolve a name collision**.

The most readable fix is to specify the owner clearly:

```java
public class ClearPi {
    public static double area(double radius) {
        return Math.PI * radius * radius;
    }
}
```

If you still want to use `PI` without the class name, import that name from only **one clear source**.

### Collision with two `*` imports

```java
import static java.lang.Math.*;
import static java.lang.StrictMath.*;

public class AmbiguousWildcard {
    static double area(double radius) {
        return PI * radius * radius; // Lỗi: PI mơ hồ
    }
}
```

Both on-demand imports bring `PI` into the searchable scope. When at least two matching fields exist without a higher-priority declaration, writing `PI` fails to identify a unique owner.

**Do not confuse:** having two `*` imports does not mean the entire file will definitely fail. A collision is exposed when a specific name is referenced and cannot be resolved; names that exist in only one source can still be used normally.

## 4. A specific-name import can shadow a `*` import

An important rule of Java: **a field imported via single-static-import shadows a field with the same name imported via static-import-on-demand** in the same compilation unit.

```java
import static java.lang.Math.PI;
import static java.lang.StrictMath.*;

public class SelectedPi {
    static double area(double radius) {
        return PI * radius * radius; // Chọn Math.PI
    }
}
```

Here there is no ambiguity error for `PI`: the declaration `import static java.lang.Math.PI;` takes precedence over `StrictMath.PI` imported via `*`. Writing `PI` is valid, though for someone reading only the method body, the constant's origin is not obvious.

This rule applies by name, **independent of the before/after order of the import lines**. Swapping the two statements does not change how resolution works.

For `static` methods, shadowing by single-static-import also depends on **method signatures**; do not infer that individually importing one name automatically eliminates all overloads with the same name from `*` imports.

## 5. Methods with the same name: may overload, may be ambiguous

For methods, Java also inspects the **argument list**, parameter types, type conversion possibilities, and rules for selecting the most specific method. Therefore, two imports of the same method name do not automatically cause the file to fail.

Example using two standard classes `Math` and `Integer`, both providing `max(int, int)`:

```java
import static java.lang.Math.max;
import static java.lang.Integer.max;

public class ImportedMax {
    static long maxOfLongs() {
        return max(10L, 20L); // Math.max(long, long)
    }

    static int maxOfInts() {
        // return max(10, 20); // Mơ hồ: hai phương thức max(int, int)
        return Math.max(10, 20); // Rõ ràng lớp cung cấp phương thức
    }
}
```

In `max(10L, 20L)`, `Integer.max(int, int)` does not accept two `long` arguments because Java does not automatically narrow `long` to `int` in method invocations. An eligible overload of `Math.max` is selected. Conversely, `max(10, 20)` has two `max(int, int)` candidates from unrelated classes with no conflict-resolution priority, so calling the short name is ambiguous.

The example shows **two coexisting possibilities**:

1. Two methods share a name, but only one applies to the argument types: the call can be valid.
2. Two methods share a name and are equally applicable: the call can be rejected as ambiguous.

Do not try to dodge the error by casting arguments to another type if the business intent is to call a specific method. Writing `Math.max(...)` or `Integer.max(...)` explicitly is usually more readable and safer.

### Overloads with different signatures do not necessarily collide

Suppose one library has `NumberFormatter.format(int)` and another library has `TextFormatter.format(String)`. Importing both `format` names can still be valid: `format(7)` and `format("abc")` resolve according to argument types.

What must be checked is **the set of applicable methods at every call site**, including when a library later adds new overloads. Two imports that worked fine today can become hard to read or ambiguous when an API expands.

## 6. Locally declared members can shadow imported names

Collisions do not come only from two `import static` lines. A field, local variable, or method in a closer scope can also share the imported name.

```java
import static java.lang.Math.PI;

public class ShadowedPi {
    private static final double PI = 3.0;

    static void printValues() {
        double PI = 2.0;

        System.out.println(PI);           // 2.0: biến cục bộ
        System.out.println(ShadowedPi.PI); // 3.0: trường của lớp
        System.out.println(Math.PI);       // Hằng PI trong java.lang.Math
    }
}
```

This example is **not necessarily a compile error**. Java looks up names based on scope and shadowing rules, so `PI` in the method body refers to the local variable `2.0`. The practical problem is that **readers might think it is `Math.PI`**, leading to logic bugs.

When a member is used in important calculations or has a common name like `PI`, `MAX_VALUE`, `EMPTY`, `DEFAULT`, prefer class-qualified calls to show its origin.

## 7. Nested types can also collide right at the import line

`static import` can also import member types. Consider two classes in package `example`, each having a nested type named `Token`:

**File `example/First.java`**

```java
package example;

public class First {
    public static class Token {}
}
```

**File `example/Second.java`**

```java
package example;

public class Second {
    public static class Token {}
}
```

**File `app/BadImports.java`**

```java
package app;

import static example.First.Token;
import static example.Second.Token; // Lỗi biên dịch ngay tại các import

public class BadImports {}
```

Two single-static-imports simultaneously import **two different types** sharing the simple name `Token`. According to the Java Language Specification, this is a type collision causing **an error at the import declaration level**, even when the body of `BadImports` does not use `Token`.

The clear usage is to import the two enclosing classes and write the full nested names:

```java
package app;

import example.First;
import example.Second;

public class GoodImports {
    private final First.Token first = new First.Token();
    private final Second.Token second = new Second.Token();
}
```

Distinction note: the import-line error rule above applies to **two different member types with the same simple name** imported explicitly. Do not mechanically apply this rule to **two methods** with the same name, because method resolution also considers overloads.

## 8. Comparing situations and fixes

| Situation | Typical outcome | Clear resolution |
| --- | --- | --- |
| Explicitly importing `Math.PI` and `StrictMath.PI`, then using `PI` | Ambiguous field name at the reference site. | Use `Math.PI` or import only one field. |
| Importing `Math.*` and `StrictMath.*`, then using `PI` | Ambiguous field name at the reference site. | Narrow imports, specify the class clearly. |
| Explicitly importing `Math.PI` and `StrictMath.*` | `PI` resolves to `Math.PI`. | Keep imports clear or use `Math.PI` at critical sites. |
| Explicitly importing `Math.max` and `Integer.max`, calling `max(10, 20)` | Ambiguous call between the corresponding methods. | Write `Math.max(10, 20)`. |
| Explicitly importing two `format` methods with different parameters | Can be resolved by argument types. | Keep if truly clear; review again when overloads change. |
| Local variable `PI` matching the name imported from `Math` | The local variable is used according to scope. | Rename the variable; use `Math.PI` if wanting the standard constant. |
| Explicitly importing two member types named `Token` from two owners | Error at import declarations. | Use `First.Token`, `Second.Token`. |

## 9. Modern Java code design principles

### Keep static imports where they make code easier to read

`import static java.util.Objects.requireNonNull;`, `import static java.util.Comparator.comparing;`, or importing assertions in unit tests often produces short, easy-to-understand statements when the origin is already clear from context. Do not bulk-import `*` from utility classes with many generic names, because collision risk grows as the project and libraries evolve.

Reasonable example:

```java
import static java.util.Objects.requireNonNull;

public final class UserService {
    public String normalize(String userId) {
        String id = requireNonNull(userId, "userId");
        return id.trim();
    }
}
```

When a collision occurs, appropriate troubleshooting steps include:

1. **Read the error message and identify the ambiguous name:** is it a field, method, or nested type?
2. **Check all places declaring the same name:** including specific imports, `*` imports, and declarations close to the usage site.
3. **Write the owning class explicitly at the usage site:** for example `Math.PI`, `Math.max(...)`, `First.Token`.
4. **Remove unnecessary imports or replace `*` with specific names:** reduces candidates and makes code reviews easier to inspect.
5. **Avoid creating overloads differing only in types prone to ambiguity:** especially when methods accept `null`, boxing, or varargs; adding overloads can affect call resolution.

Java **does not support import aliasing** using syntax like `import static ... as alias`. If you need to distinguish two members with the same name, write the class name explicitly or design meaningful business wrappers/identifiers.

## 10. Self-check

**Question 1.** Given `import static java.lang.Math.*;` and `import static java.lang.StrictMath.*;`. Is writing `PI` guaranteed to be valid?

**Answer:** No. `PI` exists in both sources and the short-name reference is ambiguous if no other declaration shadows it.

**Question 2.** Replace `import static java.lang.Math.*;` with `import static java.lang.Math.PI;`, keeping `import static java.lang.StrictMath.*;`. Which constant does `PI` refer to?

**Answer:** `Math.PI`. A specific-name import shadows a same-named constant coming from a `*` import.

**Question 3.** If two methods named `max` are imported from `Math` and `Integer`, will every call to `max(...)` fail?

**Answer:** No. `max(10, 20)` is ambiguous because both have `max(int, int)`, but `max(10L, 20L)` selects the `long` overload of `Math`.

**Question 4.** Why can two imports of the same method name be accepted, while two imports of nested type `Token` from different classes fail right at the import?

**Answer:** Methods are resolved by signature and argument types at the call site; two different types with the same simple name from two single-static-imports create a type name collision forbidden by the JLS right at the declaration.

**Question 5.** If a method has a local variable named `PI`, how should you fix it to use the exact `Math` constant?

**Answer:** Explicitly call `Math.PI`; also consider renaming the local variable to avoid confusion.

## Key takeaways

`static import` collisions are resolved by **member kind**, **declaration scope**, **import form**, and, for methods, **overload selection rules**. Some errors appear right at type import; other errors appear only when calling the short name; some names still compile yet reference a member different from what was expected. When multiple sources share the same name, the most durable fix is to **explicitly write the owning class name** and only import members that genuinely make code easier to read.

### References

- [Java Language Specification, §7.5.3 — Single-Static-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.3).
- [Java Language Specification, §7.5.4 — Static-Import-on-Demand Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.4).
- [Java Language Specification, §6.4.1 — Shadowing](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4.1).
- [Java Language Specification, §15.12.2 — Method Signature Selection](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2).
