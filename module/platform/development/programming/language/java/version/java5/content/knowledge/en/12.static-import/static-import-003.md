# Wildcard Static Imports

## 1. What is a wildcard static import?

Since **Java 5**, Java has supported **static import** to directly use the name of a `static` member from another type without writing the type name before each reference. One variant is **static-import-on-demand**: importing the accessible `static` members of a type via the wildcard character `*`.

Syntax:

```java
import static ten.goi.day.du.TenKieu.*;
```

Classic example with the standard library:

```java
import static java.lang.Math.*;

public class CircleArea {
    public static void main(String[] args) {
        double radius = 3.0;
        double area = PI * pow(radius, 2);

        System.out.println(area);            // 28.274333882308138
        System.out.println(max(4, 9));       // 9
        System.out.println(sqrt(81));        // 9.0
    }
}
```

In the code above, `PI`, `pow`, `max`, and `sqrt` are `static` members of `java.lang.Math`. Normally we write `Math.PI`, `Math.pow(...)`, `Math.max(...)`, `Math.sqrt(...)`; with a wildcard static import, short names can be used when Java can resolve the reference.

**Key point:** `*` means eligible `static` members **can be referenced by their short name when needed**. It does not copy source code, does not execute all methods, does not create a `Math` object, and does not pull everything from the `java.lang` package into the program.

This feature is still used in modern Java. It is helpful when a file uses many constants or `static` methods belonging to the same type, though readability must be weighed.

## 2. Syntax and declaration placement

A Java file with a typical structure:

```java
package example;

import java.util.List;               // Import kiểu thông thường
import static java.lang.Math.*;       // Static import theo ký tự đại diện
import static java.util.Collections.emptyList; // Static import một thành viên

public class Sample {
    public static void main(String[] args) {
        double value = max(5, 8);
        List<String> names = emptyList();

        System.out.println(value);
        System.out.println(names);
    }
}
```

When saving the example as `Sample.java`, the corresponding package path is `example/Sample.java`.

Rules to remember:

1. `import static` is placed at the **top of the compilation unit**, after `package` (if present), before class, interface, or enum declarations. It can be interleaved with regular `import` statements.
2. `java.lang.Math` in the example is the **fully qualified type name**, while `*` sits **after the last dot** and represents the `static` members of that type.
3. Multiple static imports can be used, but only members that satisfy Java's scope and access rules can be referenced.
4. `import` affects **name lookup in the source code of the file currently being compiled**. It does not create a shared short name for the entire project.
5. Member names can still be written in full even when imported, for example `Math.max(5, 8)`.

There is no need to write a static import just because a type has `static` members. For example, `Math.max(5, 8)` is normal usage, makes the definition location clear, and requires no extra import.

## 3. What does `*` import?

Wildcard static import allows short-name references to **accessible `static` members** of the specified type. In practice, three common groups are:

| Group | Example | Usage after import |
| --- | --- | --- |
| `static` fields, including constants | `Math.PI`, `Integer.MAX_VALUE` | `PI`, `MAX_VALUE` |
| `static` methods | `Math.abs(...)`, `Math.min(...)` | `abs(...)`, `min(...)` |
| Accessible `static` member types | `Map.Entry` (member type of `Map`) | `Entry` |

Things that should not be inferred from the wildcard character:

- **Does not import instance members**. You cannot call `String.length()` on an object just via static import because `length()` is an instance method.
- **Does not import inaccessible members**, such as a `private static` field of another class.
- **Does not import all types in the same package**, and does not automatically import subpackages. `import static java.lang.Math.*;` does not make `Integer` or `String` members of `Math`.
- **Does not disable overload rules**. Calls like `max(3, 4)` and `max(3.5, 4.2)` are still resolved according to matching method signatures.

### 3.1. Importing `static` fields and methods

```java
import static java.lang.Math.*;

public class Distance {
    public static double length(double x, double y) {
        return sqrt(pow(x, 2) + pow(y, 2));
    }

    public static void main(String[] args) {
        System.out.println(length(3, 4));   // 5.0
        System.out.println(ceil(2.1));       // 3.0
        System.out.println(min(10, 6));      // 6
    }
}
```

In this example, mathematical operations appear repeatedly so short syntax can improve readability. If calling only a single operation, `Math.sqrt(...)` is usually clearer.

### 3.2. Importing enum constants

Each enum constant is a `public static final` field of the enum type. Therefore, constants can be static imported with `*`.

```java
import static java.time.DayOfWeek.*;

import java.time.DayOfWeek;

public class Workday {
    public static boolean isWeekend(DayOfWeek day) {
        return day == SATURDAY || day == SUNDAY;
    }

    public static void main(String[] args) {
        System.out.println(isWeekend(MONDAY));   // false
        System.out.println(isWeekend(SATURDAY)); // true
    }
}
```

`DayOfWeek` belongs to the `java.time` API (Java 8+), while static import syntax appeared in Java 5. This is a way of combining a foundational feature with an API still recommended in modern Java applications.

Readability note: if a file uses multiple different enums that all have constants named `ACTIVE` or `UNKNOWN`, wildcard imports for multiple enums can make names ambiguous. In that case, using `State.ACTIVE` or importing individual constants is easier to understand.

### 3.3. Importing `static` member types

A nested type declared as an accessible `static` member also falls within the scope of static import. For example, `Entry` is a member type of `Map`.

```java
import static java.util.Map.*;

import java.util.HashMap;
import java.util.Map;

public class EntryDemo {
    public static void main(String[] args) {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("An", 8);
        scores.put("Binh", 9);

        for (Entry<String, Integer> entry : scores.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }
}
```

`Entry` in the example is `java.util.Map.Entry`. For a nested type, directly importing `java.util.Map.Entry` via a regular import is also very clear; there is no need to use a wildcard if only this single type is needed.

## 4. Differences between regular import, explicit static import, and wildcard

The following three declaration styles each have their own purpose:

```java
import java.lang.Math;               // Import kiểu Math
import static java.lang.Math.PI;     // Import duy nhất trường PI
import static java.lang.Math.*;      // Import-on-demand các thành viên static phù hợp
```

`Math` belongs to `java.lang` so the type name is usually already available without importing; the first line is mainly to illustrate the syntax difference.

| Syntax | Names usable | When appropriate |
| --- | --- | --- |
| Without static import | `Math.PI`, `Math.sqrt(9)` | Most business code; member origin is clearly visible |
| `import static java.lang.Math.PI;` | `PI` | Need one specific constant |
| `import static java.lang.Math.sqrt;` | `sqrt(9)` | Need one specific method name, including overloads with that name |
| `import static java.lang.Math.*;` | `PI`, `sqrt(9)`, `max(2,3)`, ... | Using many members of `Math` in the same file |

`import static java.lang.Math.sqrt;` imports the **method name**, so Java still considers eligible overloads of `sqrt` if any exist; wildcard does not mean bypassing overload selection or changing return types.

When wanting to import a few names individually, use multiple explicit import lines:

```java
import static java.lang.Math.PI;
import static java.lang.Math.pow;
import static java.lang.Math.sqrt;
```

That is a common choice in code where readers need to clearly identify dependencies. Wildcard is more useful when the list of names is long and belongs to a very recognizable functional domain, such as `Math` operations.

## 5. How does Java resolve short names?

Static import does not allow a name to arbitrarily point to multiple different members. The compiler still applies **scope rules, name hiding, member lookup, and overloading**. The following situations are especially important.

### 5.1. A closer member or variable can shadow an imported name

```java
import static java.lang.Math.*;

public class ShadowingDemo {
    private static final double PI = 3.0;

    public static double roughArea(double radius) {
        return PI * radius * radius; // Dùng PI của ShadowingDemo
    }

    public static double accurateArea(double radius) {
        return Math.PI * radius * radius; // Chỉ rõ hằng của Math
    }

    public static void main(String[] args) {
        System.out.println(roughArea(2));    // 12.0
        System.out.println(accurateArea(2)); // Xấp xỉ 12.566370614...
    }
}
```

Even with `import static java.lang.Math.*;`, the constant `PI` declared in the class itself is used when writing the unqualified name `PI`. If a short name could mislead readers, write `Math.PI` in full.

Similarly, a local variable can share the name of an imported constant. Therefore, static import is not the right way to guarantee a name always points to a fixed member regardless of calling code scope.

### 5.2. Two wildcard imports can cause ambiguity

```java
import static java.lang.Integer.*;
import static java.lang.Long.*;

public class AmbiguousConstants {
    public static void main(String[] args) {
        // long limit = MAX_VALUE; // Lỗi biên dịch: tên MAX_VALUE không rõ nguồn

        long integerLimit = Integer.MAX_VALUE;
        long longLimit = Long.MAX_VALUE;

        System.out.println(integerLimit);
        System.out.println(longLimit);
    }
}
```

Both `Integer` and `Long` have a `MAX_VALUE` constant. Writing just `MAX_VALUE` in this case leaves Java unable to choose the right constant from a single source. Using `Integer.MAX_VALUE` and `Long.MAX_VALUE` clearly resolves both the origin and the data type.

**Having two wildcard imports is not automatically a compile error.** Only specific references that result in ambiguity need to be resolved. When two classes provide overloads or colliding names, resolution depends on both signatures and lookup rules; do not assume the order of `import` lines determines which method is chosen.

### 5.3. `import static ...*` can coexist with explicit static import

```java
import static java.lang.Integer.MAX_VALUE;
import static java.lang.Long.*;

public class SpecificImportDemo {
    public static void main(String[] args) {
        int maximum = MAX_VALUE; // Integer.MAX_VALUE từ import tường minh
        System.out.println(maximum);
    }
}
```

In the case of colliding field names, **single-static-import** (explicitly importing a single member) takes precedence over searching fields from static-import-on-demand when resolving that name.

Although valid, combining two sources with the same name as above makes code harder to read. For common names like `MAX_VALUE`, `MIN_VALUE`, `EMPTY`, `DEFAULT`, consider writing the full type name.

## 6. Wildcards do not weigh down the program by “importing everything”

Import syntax is used by Java during **compilation** to identify names. It does not mean:

- Copying all `static` fields or methods into the current class.
- Calling all `static` methods of the imported type.
- Creating an extra object just because of an `import` declaration.
- Automatically loading all other classes in the same package.

Code using `sqrt(81)` after `import static java.lang.Math.*;` still actually calls the method of `Math`, equivalent to writing `Math.sqrt(81)`. Choosing wildcard or explicit import by itself is not a performance optimization strategy.

However, wildcards do **impact readability and maintainability**. When an imported library or type adds new `static` names, a file using many import-on-demand declarations can sometimes run into name collisions upon recompilation. Thus, development teams should have consistent conventions rather than relying on personal preference per file.

## 7. Example of a custom class containing static members

Static import is not just for the standard library. Consider a class defining values and operations for data pagination:

```java
// File: src/demo/PageRules.java
package demo;

public final class PageRules {
    public static final int DEFAULT_PAGE_SIZE = 25;
    public static final int MAX_PAGE_SIZE = 100;

    private PageRules() {
        // Không cần tạo instance.
    }

    public static int normalizePageSize(int requested) {
        if (requested <= 0) {
            return DEFAULT_PAGE_SIZE;
        }
        return Math.min(requested, MAX_PAGE_SIZE);
    }
}
```

Consumer file:

```java
// File: src/demo/PageService.java
package demo;

import static demo.PageRules.*;

public class PageService {
    public static void main(String[] args) {
        int firstPageSize = normalizePageSize(0);
        int largePageSize = normalizePageSize(500);

        System.out.println(firstPageSize);           // 25
        System.out.println(largePageSize);           // 100
        System.out.println(DEFAULT_PAGE_SIZE);       // 25
    }
}
```

Points to observe:

1. `PageRules` has `public static` fields and methods, so they can be imported in another file.
2. `private PageRules()` indicates this is a utility class that should not be instantiated.
3. `PageService` uses `DEFAULT_PAGE_SIZE` and `normalizePageSize` without repeating `PageRules.`.
4. If `PageRules` had a `private static` field, static import in another class would not make that field accessible.
5. If another file needs these values, it must write its own appropriate import or use qualified names; imports in `PageService.java` do not carry over to other files.

When a utility class contains many different concepts or many methods with common names, writing `PageRules.normalizePageSize(...)` can be clearer. Static import shortens code at the call site; it does not replace designing an API with good names.

## 8. Using wildcard static imports with modern APIs

Another practical case is using many `static` functions from a utility group with a clear purpose. For example with `java.util.Comparator`, if using multiple factory methods in the same file, a wildcard can reduce expression length.

```java
import static java.util.Comparator.*;

import java.util.Arrays;
import java.util.List;

public class SortUsers {
    static final class User {
        private final String name;
        private final int age;

        User(String name, int age) {
            this.name = name;
            this.age = age;
        }

        String getName() {
            return name;
        }

        int getAge() {
            return age;
        }

        @Override
        public String toString() {
            return name + " (" + age + ")";
        }
    }

    public static void main(String[] args) {
        List<User> users = Arrays.asList(
                new User("An", 22),
                new User("Binh", 20),
                new User("Chi", 22)
        );

        users.sort(
                comparingInt(User::getAge).thenComparing(User::getName)
        );

        System.out.println(users);
        // [Binh (20), An (22), Chi (22)]
    }
}
```

`Comparator.comparingInt` appeared in Java 8, while `import static ...*;` syntax has existed since Java 5. This example shows static import remains useful alongside lambdas, method references, and modern Java APIs.

If calling `comparingInt` only once, `Comparator.comparingInt(...)` is also easy to understand and avoids creating a broader import than needed. Suitability depends on the file's context.

## 9. Choosing import styles in a project

You can use the following table during code reviews:

| Situation | Approach to consider | Reason |
| --- | --- | --- |
| Using `Math.max` only a few times | `Math.max(...)` | Origin is clear right at the call site |
| Only needing `PI` and `sqrt` | `import static java.lang.Math.PI;` and `import static java.lang.Math.sqrt;` | Brings only necessary names into scope |
| Using many `Math` operations in an algorithm | `import static java.lang.Math.*;` | Reduces type-name repetition in math expressions |
| Writing `DayOfWeek` logic needing many constants | `import static java.time.DayOfWeek.*;` | Day expressions are concise and clear if context already establishes the enum |
| Multiple classes contain `MAX_VALUE` constants | Use `Integer.MAX_VALUE`, `Long.MAX_VALUE` | Avoids ambiguity |
| Reading code cannot guess where `normalize`, `of`, `create` come from | Prefer type names or explicit imports | Helps trace APIs and reduces collisions |
| Project has a convention against wildcard imports | Follow the convention | Keeps code consistent and easy to review |

An easy rule to apply: **only use wildcards when short names belong to the same clear semantic domain**. If you constantly have to jump to the top of the file to find the origin of `of`, `empty`, `parse`, `get`, the short syntax has become a comprehension cost.

IDEs can automatically organize imports or convert between explicit and wildcard forms according to configuration. Even though IDEs manage the syntax, the final decision remains maintainability and comprehension for readers.

## 10. Common mistakes

| Mistake | Why it is a problem | How to fix |
| --- | --- | --- |
| Writing `import java.lang.Math.*;` intending to call `sqrt` directly | Missing `static`; that is not the form for importing `static` methods | Write `import static java.lang.Math.*;` |
| Thinking wildcard brings instance members into scope | Static import applies only to eligible `static` members | Use an object for instance methods |
| Thinking wildcard automatically imports an entire package | `*` applies to members of **one specified type** | Import needed types/packages with the corresponding syntax |
| Using `MAX_VALUE` after wildcard importing from `Integer` and `Long` | Name is not uniquely determined | Write `Integer.MAX_VALUE` or `Long.MAX_VALUE` in full |
| Using `PI` without noticing the current class also has a `PI` field | A closer name can shadow the imported name | Rename or explicitly call `Math.PI` |
| Assuming wildcard automatically improves speed | Import is a compile-time name resolution mechanism | Measure actual algorithm performance instead of changing imports |
| Placing static import in the middle of a class body | Invalid declaration placement | Place imports after package, before type declarations |
| Overusing static imports across many classes with generic names | Reduces readability, increases risk of ambiguous names | Only import needed members or write qualified names |

## 11. Practice exercises

### Exercise 1 — Try both import styles

Write a class calculating circle area using `Math.PI` and `Math.pow`. Then modify it to the form:

```java
import static java.lang.Math.*;

double area = PI * pow(radius, 2);
```

Compare the results of the two styles. Is there any change in the calculation meaning or runtime result?

### Exercise 2 — Identify imported members

Suppose there is:

```java
import static java.lang.Math.*;
```

Indicate which expressions directly use an imported name and which still require an object:

- `sqrt(49)`
- `PI`
- `max(8, 3)`
- `"Java".length()`

Explain why `length()` of `String` does not belong to the `static` members of `Math`.

### Exercise 3 — Spot the collision

Consider:

```java
import static java.lang.Integer.*;
import static java.lang.Long.*;
```

Why is `MAX_VALUE` hard to resolve? Rewrite two expressions printing the maximum values of `int` and `long`, while ensuring no ambiguity.

### Exercise 4 — Enums and constants

Use `import static java.time.Month.*;` to write a method taking a `Month` and returning `true` if the month is `DECEMBER`, `JANUARY`, or `FEBRUARY`. Rewrite the method using `Month.DECEMBER`, `Month.JANUARY`, `Month.FEBRUARY`; compare clarity.

### Exercise 5 — Decision during code review

A file uses only `requireNonNull` from `java.util.Objects` yet writes `import static java.util.Objects.*;`. Propose a more maintainable style and explain why. Hint: use `Objects.requireNonNull(...)` or `import static java.util.Objects.requireNonNull;`.

## 12. Key takeaways

- **`import static package.TypeName.*;`** allows using short names of accessible `static` members belonging to the specified type, when no name-resolution collision occurs.
- The `*` character does not import instance members, does not open an entire package, and incurs no runtime cost merely for appearing in an import declaration.
- Enum constants and eligible `static` member types can also be imported this way.
- The wildcard form is convenient when using many members of the same type; **explicit static import** or **writing the full type name** is usually better if only a few members are used.
- When names collide, check the current scope, explicit static imports, and other static-import-on-demand declarations; writing `TypeName.member` is the clear way to eliminate ambiguity.
- Static import rules from Java 5 still work with modern APIs such as `java.time` and `Comparator`; choose syntax based on readability and project conventions.
