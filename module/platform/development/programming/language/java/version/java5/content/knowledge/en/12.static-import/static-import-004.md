# Distinguishing Static Imports from Type Imports

## 1. Problem statement: importing a type and importing a member are two different things

In Java, a type like `java.util.List` and a static member like the method `java.util.List.of(...)` are related to each other but **are not the same kind of name**. Having to write fully qualified names everywhere makes programs verbose:

```java
public final class ImportExample {
    public static void main(String[] args) {
        java.util.List<String> names =
                java.util.List.of("An", "Binh", "Chi");

        double area = java.lang.Math.PI * 2 * 2;
        System.out.println(names);
        System.out.println(area);
    }
}
```

Java provides two groups of declarations to use **short names** in a source file:

- **Type import:** brings the name of a type into lookup scope by short name, e.g. `import java.util.List;` to write `List`.
- **Static import:** allows direct reference to **accessible static members** of a type, e.g. `import static java.lang.Math.PI;` to write `PI`.

Both are **compile-time source code** mechanisms. They do not create objects, do not call methods, do not turn a `static` member into an instance member, and do not grant extra access permissions on their own.

Static import originated in Java 5. This lesson focuses on mechanisms that remain valuable in modern Java, using examples with Java SE and clearly noting when examples also use APIs introduced after Java 5.

## 2. Syntax: look at the position of the static keyword

There are four common import forms:

```java
// 1. Import một kiểu
import java.util.List;

// 2. Import các kiểu trong một package
import java.util.*;

// 3. Import thành viên static theo tên
import static java.lang.Math.PI;

// 4. Import các thành viên static từ một kiểu
import static java.lang.Math.*;
```

The difference lies in **what is being looked up**:

| Form | Syntax | Which names become short? | Usage example |
|---|---|---|---|
| Single-type import | `import java.util.List;` | `List` | `List<String> names;` |
| Type-import-on-demand | `import java.util.*;` | Accessible types in `java.util` as needed | `List<String> names;` |
| Single-static-import | `import static java.lang.Math.PI;` | `PI` | `double r = PI * 2;` |
| Static-import-on-demand | `import static java.lang.Math.*;` | Accessible static members of `Math` as needed | `max(1, 2)`, `PI` |

The `*` in the last two forms **does not have the same meaning**:

- `import java.util.*;` pulls **type names** from the package `java.util`.
- `import static java.lang.Math.*;` pulls **static member names** from the type `Math`.

The `*` does not automatically import subpackages, does not import every class on the classpath, and does not force the program to use every listed name in the usual reading sense.

Import declaration placement in a compilation unit:

```java
package example;

// Các import nằm ở đây, sau package và trước khai báo kiểu.
import java.util.List;
import static java.lang.Math.max;

public class Example {
    List<Integer> values = List.of(max(2, 5), 7);
}
```

Each source file uses its own imports; imports in file A do not automatically apply to file B, even if both files are in the same package.

## 3. Type import: shortening class, interface, and other type names

`import java.util.List;` helps the compiler recognize the type name `List` when encountering it in an appropriate position:

```java
import java.util.List;

public class TypeImportDemo {
    public static void main(String[] args) {
        List<String> languages = List.of("Java", "Kotlin");
        System.out.println(languages.size());
    }
}
```

In the example, the two positions have different meanings:

- `List<String>` is a type name, shortened via **type import**.
- `List.of(...)` is a static method call **through the type name**; type import **does not bring the name `of` alone** into scope.

Without declaring a static import, the following call does not automatically make sense just because `List` was imported:

```java
import java.util.List;

public class IncorrectCall {
    public static void main(String[] args) {
        // KHÔNG BIÊN DỊCH chỉ nhờ import List:
        // List<String> names = of("Java", "Kotlin");

        List<String> names = List.of("Java", "Kotlin");
        System.out.println(names);
    }
}
```

A type that can be imported via type import is a class, interface, enum, annotation type, or nested member type meeting accessibility requirements. Type import is not limited to concrete classes.

Example with the nested type `Map.Entry`:

```java
import java.util.Map;
import java.util.Map.Entry;

public class EntryTypeDemo {
    public static void main(String[] args) {
        Entry<String, Integer> item = Map.entry("items", 3);
        System.out.println(item.getKey());
    }
}
```

`Entry` is a **member type** inside `Map`. `import java.util.Map.Entry;` shortens the type name `Entry`; that differs from static importing the method `Map.entry` (lowercase) shown below.

> **Version note:** `List.of(...)` and `Map.entry(...)` were added in Java 9. They are used because they are common in modern Java. The type import and static import mechanisms have existed since Java 5 and follow the same principles.

## 4. Static import: shortening static member names

The declaration `import static java.lang.Math.PI;` allows using the constant name `PI` without putting `Math.` in front:

```java
import static java.lang.Math.PI;
import static java.lang.Math.sqrt;

public class Geometry {
    public static double circleArea(double radius) {
        return PI * radius * radius;
    }

    public static double distance(double x, double y) {
        return sqrt(x * x + y * y);
    }
}
```

It is also possible to import a group of **static methods with the same name**. For example, `Math.max` has overloads taking `int`, `long`, `float`, and `double`:

```java
import static java.lang.Math.max;

public class MaxExample {
    public static void main(String[] args) {
        int highestId = max(12, 18);
        double highestRate = max(0.25, 0.75);

        System.out.println(highestId);   // 18
        System.out.println(highestRate); // 0.75
    }
}
```

The compiler still chooses the overload based on argument types just as when calling `Math.max(...)`. Static import **does not change how the method is called or its algorithm**; it only creates another way to use the short name.

Another practical example is `Objects.requireNonNull`:

```java
import static java.util.Objects.requireNonNull;

public final class UserId {
    private final String value;

    public UserId(String value) {
        this.value = requireNonNull(value, "value");
    }

    public String value() {
        return value;
    }
}
```

Here `requireNonNull(...)` is still a static method call on `java.util.Objects`, even though `Objects.` is not seen in the constructor body.

### 4.1. What can static import be used with?

The scope of static import is not limited to methods:

| Member of a type | Can be static imported? | Example |
|---|---|---|
| Accessible `static` field | Yes | `Math.PI`, `Integer.MAX_VALUE` |
| Accessible `static` method | Yes | `Math.max(...)`, `Objects.requireNonNull(...)` |
| Enum constant | Yes | `DayOfWeek.MONDAY` |
| Accessible `static` member type | Yes | `Map.Entry` |
| Instance method | No | `String.substring(...)` |
| Instance field | No | Fields belonging to individual objects |
| Inaccessible `private` member of a type | No | Static import does not alter access permissions |

An example with enum constants:

```java
import java.time.DayOfWeek;
import static java.time.DayOfWeek.MONDAY;
import static java.time.DayOfWeek.FRIDAY;

public final class WorkingDay {
    static boolean isBoundaryDay(DayOfWeek day) {
        return day == MONDAY || day == FRIDAY;
    }
}
```

`DayOfWeek` is type-imported to write the type name; `MONDAY` and `FRIDAY` are static-imported to write the **value** names. Both kinds of imports can appear in the same file.

**Easy-to-miss point:** a static member type is also a static member under Java semantics. For instance, `Map.Entry` is a nested interface, implicitly static. Linguistically, you can import a member type via `import java.util.Map.Entry;` and there is also the form `import static java.util.Map.Entry;`. In regular code, **type import is usually easier to understand if the goal is solely to use the type name**.

## 5. Placing both import kinds side by side in a complete example

Compare two ways of writing the same program.

**Approach A: Keep the class name before static members**

```java
import java.util.List;

public class ExplicitNames {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        int maximum = Math.max(names.size(), 5);

        System.out.println(maximum); // 5
    }
}
```

`List` is the imported type. `List.of` and `Math.max` keep the containing class clear; `Math` belongs to `java.lang` so its short name can be used without an explicit type import.

**Approach B: Also use static imports**

```java
import java.util.List;
import static java.lang.Math.max;
import static java.util.List.of;

public class ShortNames {
    public static void main(String[] args) {
        List<String> names = of("Lan", "Minh");
        int maximum = max(names.size(), 5);

        System.out.println(maximum); // 5
    }
}
```

Both approaches have the same behavior:

| Expression | Supporting import | Meaning |
|---|---|---|
| `List<String>` | `import java.util.List;` | Reference to the `List` type |
| `List.of(...)` | Type import of `List`, or qualified name | Call static member through class name |
| `of(...)` | `import static java.util.List.of;` | Call static method name directly |
| `Math.max(...)` | `Math` name available from `java.lang` | Call static method with class name |
| `max(...)` | `import static java.lang.Math.max;` | Call static method name directly |

No "new type" or "new method" is created when adding static imports. The compiler still identifies the exact member declared in the original class or interface.

With `List.of`, writing `List.of(...)` generally benefits code readability, especially when a project also uses `Set.of(...)` and `Map.of(...)`. Being able to static import **does not mean you always should**.

## 6. Distinguishing four similar-looking statements

Examine the following lines:

```java
import java.lang.Math;
import static java.lang.Math.PI;
import static java.lang.Math.max;
import static java.lang.Math.*;
```

Each line has a distinct meaning:

1. `import java.lang.Math;` is a **type import**. It allows using the name `Math`; in practice it is usually redundant because `java.lang` is already automatically provided for type-name lookup.
2. `import static java.lang.Math.PI;` is a **static import of a field**.
3. `import static java.lang.Math.max;` is a **static import of static methods named `max`**.
4. `import static java.lang.Math.*;` is a **static-import-on-demand**, covering accessible static member names of `Math`.

The following forms are **incorrect** for their intended purposes:

```java
// KHÔNG BIÊN DỊCH: max là phương thức, không phải kiểu.
// import java.lang.Math.max;

// KHÔNG BIÊN DỊCH: PI là trường, không phải kiểu.
// import java.lang.Math.PI;

// KHÔNG BIÊN DỊCH: substring là phương thức instance.
// import static java.lang.String.substring;

// KHÔNG BIÊN DỊCH: cú pháp static import này không chỉ một kiểu chứa thành viên.
// import static java.util.*;

// Không có cú pháp alias import của Java theo dạng này:
// import java.util.List as MyList;
```

Do not confuse `import java.util.*;` with `import static java.util.*;`. The first is valid because `*` attaches to a package name. The second is invalid because static import must specify **a type containing members**, rather than a package.

## 7. The asterisk does not mean “import everything”

Two wildcard imports are often understood too broadly:

```java
import java.util.*;
import static java.lang.Math.*;
```

For the first line:

- Allows using type names `List`, `Map`, `Set` in the `java.util` package if there are no collisions.
- Does **not** turn `Map.entry` or `Collections.emptyList` into direct method names `entry(...)`, `emptyList()`.
- Does **not** automatically import types in subpackages, such as `java.util.concurrent`.

For the second line:

- Allows using `PI`, `sqrt(...)`, `max(...)`, which are eligible static members of `Math`.
- Does **not** bring instance methods of other classes into scope.
- Does **not** mean every value in `java.lang` is imported.

To see the difference:

```java
import java.util.*; // Type import theo yêu cầu

public class WildcardExample {
    public static void main(String[] args) {
        List<String> names = Collections.emptyList();

        // KHÔNG hợp lệ nếu không có static import thích hợp:
        // List<String> missing = emptyList();
    }
}
```

Writing multiple explicit imports usually helps readers identify name origins and reduces collision risks. For constants or methods heavily used in a mathematical domain, static-import-on-demand can still be useful if the name set is clear.

## 8. When multiple names collide: resolution rules and readability

Imports reduce characters typed, but **short names can clash**. Example:

```java
import static java.lang.Math.*;
import static java.lang.StrictMath.*;

public class AmbiguousMath {
    public static void main(String[] args) {
        // KHÔNG BIÊN DỊCH: max(int, int) có từ hai nguồn static import.
        // System.out.println(max(2, 4));

        System.out.println(Math.max(2, 4)); // Rõ ràng: 4
    }
}
```

If two names are brought into the same scope and the compiler cannot choose a single applicable declaration, the program produces an ambiguity error. Using **class name with member** such as `Math.max` resolves that ambiguity immediately.

It is also important to distinguish name collision from **name shadowing**. For example, a local variable with the same name as an imported static field:

```java
import static java.lang.Math.PI;

public class ShadowingExample {
    public static void main(String[] args) {
        double PI = 3.0; // Biến cục bộ che khuất tên PI được import.

        System.out.println(PI);      // 3.0
        System.out.println(Math.PI); // Giá trị hằng số toán học.
    }
}
```

Static import does not "lock" that name to the import source. Declarations in the class, method, or closer scopes can affect how the compiler resolves the name.

In a large project, if encountering short names like `of`, `create`, `get`, `from` without knowing which class they belong to, you should generally **not static import the method**. Keeping the class name helps readers understand the API's meaning without looking up the imports section.

### 8.1. Type imports can also collide in name

Suppose two standard APIs have types with the same name `Provider`:

```java
// Hai kiểu khác nhau:
// java.security.Provider
// java.util.ServiceLoader.Provider
```

Java does not support aliasing with `as` in imports. You can import one type and use the fully qualified name for the remaining type:

```java
import java.security.Provider;

public class ProviderTypes {
    Provider securityProvider;
    java.util.ServiceLoader.Provider<?> serviceProvider;
}
```

These two `Provider` types serve different purposes: a security provider and a service provider of `ServiceLoader`. When importing only one type, we can still write the fully qualified name of the other type. `ServiceLoader.Provider` is an API from Java 9, while type-name resolution rules applied previously and remain unchanged.

## 9. Type import also does not allow calling instance methods arbitrarily

Neither type import nor static import removes the requirement to **have an object** when calling an instance method:

```java
import java.util.ArrayList;

public class InstanceDemo {
    public static void main(String[] args) {
        ArrayList<String> items = new ArrayList<>();
        items.add("Java");               // add(...) là phương thức instance.
        System.out.println(items.size());
    }
}
```

The snippet above works because `items` is an object, not because `import java.util.ArrayList;` imported `add`.

Intentionally invalid example:

```java
// KHÔNG BIÊN DỊCH:
// import static java.util.ArrayList.add;
```

`add` of `ArrayList` is not a static method that can be imported that way. It must be called via an `items` object or the return value of an expression producing an appropriate object.

**Rule to remember:** type import handles how to **write type names**; static import handles how to **write static member names**; instance methods are always bound to a receiver object.

## 10. Static import does not alter accessibility

Only members meeting accessibility conditions from where the import is written can be used. Static import does not turn a `private` field into `public`.

```java
package api;

public final class FeatureFlags {
    private static final boolean INTERNAL_ONLY = true;
    public static final boolean READ_ONLY = false;

    private FeatureFlags() {
    }
}
```

In another source file, if access to the `FeatureFlags` type is permitted:

```java
import static api.FeatureFlags.READ_ONLY; // Hợp lệ.

// KHÔNG BIÊN DỊCH: thành viên private không thể import từ bên ngoài.
// import static api.FeatureFlags.INTERNAL_ONLY;
```

Similarly, type-importing a type does not break `public`, package-level access, module, or type-visibility rules. When a type or member is not permitted to be accessed, adding `import` does not fix that access design restriction.

In projects using the Java Platform Module System, exported package visibility (`exports`) and module requirements are also conditions independent of import syntax. The module system has existed since Java 9; it is not needed to understand static import principles.

## 11. Static import in modern code: choose purposefully

### 11.1. Reasonable when short names have a very clear origin

For mathematical code or checks used repeatedly, static import can make expressions more concise:

```java
import static java.lang.Math.cos;
import static java.lang.Math.sin;

public final class PolarCoordinates {
    static double x(double radius, double angleRadians) {
        return radius * cos(angleRadians);
    }

    static double y(double radius, double angleRadians) {
        return radius * sin(angleRadians);
    }
}
```

The names `sin` and `cos` have familiar mathematical meanings, so readers recognize them easily.

### 11.2. Be careful with generic-named factory methods

Modern Java has many static methods named `of`:

```java
import java.util.List;
import java.util.Set;
import java.util.Map;

public class FactoryMethods {
    public static void main(String[] args) {
        List<String> names = List.of("java", "kotlin");
        Set<String> tags = Set.of("stable", "fast");
        Map<String, Integer> weights = Map.of("high", 10);

        System.out.println(names);
        System.out.println(tags);
        System.out.println(weights);
    }
}
```

This is a situation where **keeping `List.of`, `Set.of`, and `Map.of` explicit is usually easier to understand** than static importing multiple methods sharing the name `of`, which easily causes ambiguity and makes the created collection type hard to recognize.

### 11.3. When wanting to create multiple map entries

One case where static import can be considered is `Map.entry(...)`, because the name `entry` usually still carries enough meaning within the context of creating a map:

```java
import java.util.Map;
import static java.util.Map.entry;

public class Configuration {
    static final Map<String, String> VALUES = Map.ofEntries(
            entry("mode", "safe"),
            entry("region", "apac")
    );
}
```

`Map.entry` and `Map.ofEntries` appeared in Java 9. The example illustrates a modern syntax choice; the static import mechanism remains a feature introduced in Java 5.

## 12. When needing to know a name's origin: read imports step by step

When reading a Java file with short names like `requireNonNull`, `MAX_VALUE`, or `Entry`, analyze in order:

1. **Look at where the name is used:** if declaring a variable, generic, or cast, it is usually a type name; if followed by call parentheses `(...)`, it is usually a method; if it is a value expression, it may be a field or constant.
2. **Check declarations in nearby scopes:** methods, local variables, fields, nested types, or inherited members can provide the name without an import.
3. **Check type imports:** forms `import package.Type;` or `import package.*;`.
4. **Check static imports:** forms `import static Type.member;` or `import static Type.*;`.
5. **If still ambiguous:** use the qualified name or add a qualifier like `Math.max` and reduce conflicting imports.

Example:

```java
import java.util.Map.Entry;
import static java.lang.Integer.MAX_VALUE;

public class NameLookup {
    Entry<String, Integer> first;
    int maximumAllowed = MAX_VALUE;
}
```

`Entry` is recognized from a **type import**; `MAX_VALUE` from a **static import**. Both are written short, but the compiler processes them in different name contexts.

## 13. Practice exercises

**Scenario:** You are writing a score-calculation component for a Java learning system. The component uses `List<Integer>`, `Math` operations, and argument validation with `Objects.requireNonNull`.

1. Write the method `int highest(List<Integer> values)`. Type-import `List` via `import java.util.List;` and static-import `requireNonNull`. Define the policy when the list is empty or contains a null element.
2. Write two versions of a distance calculation method: one using `Math.sqrt` and another using `sqrt` with `import static java.lang.Math.sqrt;`. Compare results and readability.
3. Create an example using `import java.util.Map.Entry;` to declare `Entry<String, Integer>`. Explain why this is a type import, even though `Entry` is a static member type.
4. Static-import two enum constants `MONDAY` and `FRIDAY` of `DayOfWeek`. Write a method checking whether a day is at the start or end of the workweek.
5. Temporarily write two static-imports-on-demand from `Math` and `StrictMath`, then call `max(1, 2)`. Observe and explain the ambiguity; fix it with `Math.max(1, 2)`.
6. State why `import java.util.List;` does not automatically allow calling `of("A", "B")`; fix it by keeping `List.of(...)` or adding an explicit static import.

**Self-check outcomes:**

- You can distinguish **type names** (`List`, `Entry`) from **static member names** (`PI`, `max`, `requireNonNull`).
- You can identify syntax forms with and without the `static` keyword.
- You know that `*` in type import and static import target **two different kinds of name sources**.
- You do not expect imports to change access modifiers or turn instance methods into static ones.
- You can resolve name collisions by using clear class names and choosing less confusing imports.

## 14. Summary

`import package.Type;` or `import package.*;` is used to reference **types** by short name; `import static Type.member;` or `import static Type.*;` is used to reference **static members** by short name. Static import can also import static member type names, though in practice prefer type import for type declarations and static import for constants or utility functions with sufficiently clear names.

Both mechanisms are resolved by the compiler at compile time. They add no runtime capabilities and do not bypass access checks. When an import makes a name's origin hard to understand, keep class names like `List.of`, `Math.max`, or `Objects.requireNonNull`.

### Authoritative references

- [Java Language Specification, section 7.5 — Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5)
- [Java Language Specification, section 7.5.1 — Single-Type-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.1)
- [Java Language Specification, section 7.5.2 — Type-Import-on-Demand Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.2)
- [Java Language Specification, section 7.5.3 — Single-Static-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.3)
- [Java Language Specification, section 7.5.4 — Static-Import-on-Demand Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.4)
