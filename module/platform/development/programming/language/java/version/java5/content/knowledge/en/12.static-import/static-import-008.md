# Guidelines for Readable Test and Math Code

`static import` allows using **`static` members** of a class or interface without repeating the type name on every call. This feature has existed since Java 5 and **is still used in modern Java**, especially in test code with many assertion statements and in some mathematical formulas with familiar function names.

For example, instead of writing `Math.sqrt(value)`, we can `import static java.lang.Math.sqrt;` and then call `sqrt(value)`. Both ways invoke **the exact same method**. What needs to be decided is which way helps readers recognize behavior faster, with less confusion, and easier maintenance as code grows.

This lesson belongs to the **Static import** chapter of the `JAVA_VERSION_JAVA5` module, focusing on criteria for applying it to **test code and math code**, in the context where Java 5 knowledge remains useful today. Test examples use JUnit Jupiter (JUnit 5), while math examples use the Java Standard Library.

## 1. Syntax and effective scope

There are two main forms:

```java
import static java.lang.Math.PI;    // Nhập riêng một trường static
import static java.lang.Math.sqrt;  // Nhập riêng một phương thức static
// import static java.lang.Math.*;  // Nhập các thành viên static có thể truy cập
```

Afterward you can call:

```java
double radius = 3.0;
double circumference = 2 * PI * radius;
double side = sqrt(9.0);
```

Comparison:

| Syntax | When used | What the reader sees |
| --- | --- | --- |
| `Math.sqrt(x)` | Without static import | The type owning the method and the method name |
| `import static java.lang.Math.sqrt;` then `sqrt(x)` | Using single-static-import | Short method name, origin located at the top of the file |
| `import static java.lang.Math.*;` then `sqrt(x)` | Using static-import-on-demand | Short name, but hard to tell exactly which names are brought into scope |

`static import` only brings **the names of accessible static members** into the source file's name-resolution scope. It does **not** turn methods into instance methods, does not change `private`/`protected` access rights, does not create extra objects, and does not make the program run faster. The compiler still binds calls to the appropriate members under Java rules.

Distinguish the two syntaxes:

```java
import java.util.Collections;               // Import kiểu Collections
import static java.util.Collections.emptyList; // Import phương thức static
```

Regular `import` allows using shorter type names; `import static` allows using shorter `static` member names. Only use static import for members with valid access permissions from the current file.

## 2. First criterion: is the short name still clear at the call site?

The primary goal of static import is to **reduce syntactic noise**. It works well when:

1. The method/constant name is self-explanatory about what it does, such as `assertEquals`, `assertThrows`, or `PI` in a mathematical formula.
2. Surrounding context is clear enough that readers do not frequently need to check which class the method belongs to.
3. Within a block of code, the same group of methods is used many times; omitting the prefix helps highlight the **core logic**.
4. The source file does not have many colliding names or multiple libraries providing methods with similar signatures.
5. Importing the short name does not hide important behavior such as creating resources, system operations, writing data, or unexpected side effects.

Conversely, a class prefix can be **valuable information**:

```java
long start = System.nanoTime();
int rounded = Math.round(3.6f);
```

`System.nanoTime()` clearly states that a clock timer is being read; `Math.round(...)` clearly states a rounding operation from the math library. Forms like `nanoTime()` or `round(...)` can be less clear if the file has many utility functions and methods with similar names.

**Pragmatic rule:** evaluate how the call appears **at the usage site**, not just how many characters are saved at the `import` line.

## 3. Test code: where static import usually improves readability

In tests, what needs to be seen quickest are usually **inputs, expectations, and verification conditions**. Repeating `Assertions.assertEquals(...)`, `Assertions.assertTrue(...)`, or `Assertions.assertThrows(...)` dozens of times can make tests long without adding information.

### 3.1. Example with JUnit Jupiter

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    @Test
    void calculatesPriceAfterDiscount() {
        assertEquals(800, DiscountCalculator.apply(1000, 20));
        assertEquals(1000, DiscountCalculator.apply(1000, 0));
    }

    @Test
    void rejectsInvalidPercentage() {
        assertThrows(
            IllegalArgumentException.class,
            () -> DiscountCalculator.apply(1000, 101)
        );
    }

    static final class DiscountCalculator {
        static int apply(int amount, int percent) {
            if (amount < 0 || percent < 0 || percent > 100) {
                throw new IllegalArgumentException("Invalid discount");
            }
            return amount * (100 - percent) / 100;
        }
    }
}
```

Here, two explicit imports tell us the file uses `assertEquals` and `assertThrows`. The assertion lines clearly show the **expected result** and **behavior under test**; readers focus on the goal of the test.

For comparison, writing without static import is also valid:

```java
org.junit.jupiter.api.Assertions.assertEquals(
    800, DiscountCalculator.apply(1000, 20)
);
```

In a test class with many assertions, the short form is usually easier to scan. For a test with only one assertion, the decision depends on the project's coding standard; there is no need to force static import at all costs.

JUnit Jupiter is a testing library outside the JDK. The import lines in the example above require the project to have declared the appropriate JUnit dependency. Static import syntax is a Java language feature, independent of which testing framework is used.

### 3.2. Specific imports or `*` in tests?

Both of the following approaches are valid:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
// Hoặc:
// import static org.junit.jupiter.api.Assertions.*;
```

Compare to choose:

| Criterion | Importing individual members | Importing `*` |
| --- | --- | --- |
| Know exact APIs used in the file | Clear right in the imports section | Must read the calls below |
| Adding a new assertion | May need to add an import line | No need to add an import |
| Reviewing name collisions | Easy to spot the origin of each name | Must pay closer attention if multiple libraries are present |
| Test file with many assertions | Still fine, IDEs usually manage automatically | Can be convenient if conventions agree |

**Default recommendation:** prefer **explicit imports** for commonly used assertions. `*` can be used for tests when project conventions allow, name scope is clear, and there are no confusing collisions. This is a decision about readability and maintainability, not a performance difference.

### 3.3. When tests use multiple assertion libraries

Multiple libraries may provide the same name such as `assertThat`. For instance, AssertJ and Hamcrest have similar APIs yet different phrasing and argument types. Static importing methods with the same name from multiple sources can make calls **ambiguous** or make it hard for readers to tell which library is being used.

If a test must combine multiple libraries:

- Prefer consistently using **one primary assertion style** within the same test class.
- Only static import names that are genuinely unambiguous and do not cause confusion.
- For easily confused calls, use the full class name or a regularly imported type name:

```java
// Ví dụ minh họa khi dự án có AssertJ:
org.assertj.core.api.Assertions.assertThat(actual)
    .isEqualTo(expected);
```

The corresponding dependency is needed for the AssertJ example to compile. Prefixed calls are helpful when the presence of multiple libraries obscures the clarity of short calls.

## 4. Math code: prioritize readable formulas and clear units

In math code, readers often want to compare Java expressions against mathematical formulas. Static import is helpful when mathematical names are familiar, such as `PI`, `sqrt`, or `hypot`.

### 4.1. Example calculating circle circumference and distance

```java
import static java.lang.Math.PI;
import static java.lang.Math.hypot;

public final class Geometry {
    private Geometry() {
    }

    public static double circumference(double radius) {
        if (!Double.isFinite(radius) || radius < 0) {
            throw new IllegalArgumentException("Invalid radius");
        }
        return 2 * PI * radius;
    }

    public static double distance(
            double x1, double y1, double x2, double y2) {
        return hypot(x2 - x1, y2 - y1);
    }

    public static void main(String[] args) {
        System.out.println(circumference(2.0));
        System.out.println(distance(0.0, 0.0, 3.0, 4.0)); // 5.0
    }
}
```

`2 * PI * radius` is close to the mathematical notation `2πr`. `hypot(dx, dy)` expresses Euclidean distance in two dimensions; readers do not have to repeat the `Math` prefix. If the team is accustomed to `Math.hypot(...)` and wants to see the function's origin at the call site, the prefixed style remains completely reasonable.

Keep **input validation** operations and edge-case handling clear. Shortening calls must not lose information about units (meters, pixels, radians), domain limits, or precision requirements.

### 4.2. When generic names like `min`, `max` are hard to distinguish

```java
import static java.lang.Math.max;
import static java.lang.Math.min;

public final class BoundedValue {
    public static int clamp(int value, int lower, int upper) {
        if (lower > upper) {
            throw new IllegalArgumentException("Invalid bounds");
        }
        return min(max(value, lower), upper);
    }
}
```

The expression `min(max(value, lower), upper)` is quite short and easy to read for someone familiar with value-clamping formulas. However, in a class that also has `max` or `min` serving another business purpose, two short names can make distinction difficult. In that case write:

```java
return Math.min(Math.max(value, lower), upper);
```

The `Math` prefix right in the expression clearly shows the library performing the operation. Keep both options in your toolkit, then choose the one fitting the context and codebase conventions.

### 4.3. Static import does not determine arithmetic precision

These two calls are completely equivalent algorithmically:

```java
// Với import static java.lang.Math.sqrt;
double a = sqrt(2.0);
double b = Math.sqrt(2.0);
```

`static import` does not change the `double` type, rounding rules, or floating-point issues. When business logic requires exact decimal monetary calculations, choose the appropriate data type and rounding rules (typically `BigDecimal` or integers representing the smallest unit); do not rely on the conciseness of a math expression to determine data types.

## 5. Five questions before adding a static import

| Question | If the answer is “yes” | Usually appropriate decision |
| --- | --- | --- |
| Does the short name have clear meaning in context? | `assertEquals` in tests, `PI` in formulas | Consider static import |
| Is the same API used many times? | Many checks in the same test class | Static import helps reduce repetition |
| Does the type prefix carry useful information? | `System.nanoTime`, `Objects.requireNonNull` in business code | Keep the prefix if easier to understand |
| Are there same-named members from multiple sources? | Multiple `assertThat`, multiple `max` functions | Use the class name to avoid ambiguity |
| Does the team have a clear import standard? | IDEs and formatters apply stable rules | Follow the shared standard, avoid unnecessary changes |

Try reading a code snippet **without opening the imports section**: if it is hard to guess which API `when(...)`, `of(...)`, `get(...)`, or `valueOf(...)` belongs to and what effect it has, the class name prefix usually helps. Short names like these are not automatically good fits for static import just because they are `static`.

## 6. Name collisions and resolutions

Java resolves calls based on visible declarations and argument types. A static import can add candidates to the set of names to consider. When imported names overlap, or current code has a same-named member, the result can be confusing or the compiler reports an ambiguous call.

### 6.1. Two classes both having a `max` method

`Math.max(int, int)` and `Integer.max(int, int)` both exist in modern Java. Importing the name `max` from both classes and calling `max(4, 7)` can cause a collision during resolution. In this case, show ownership explicitly:

```java
int selected = Math.max(4, 7);
// Hoặc:
int selectedFromInteger = Integer.max(4, 7);
```

**Do not try to shorten every call.** A qualified call (`Type.method(...)`) is the clearest fix when a name is contested.

### 6.2. Business function name matching a library function

Suppose a class has a `max(...)` method dedicated to a specific business rule. If `Math.max` is also static imported, maintainers must carefully check declaration types and scopes to know which method an unqualified call actually picks.

More readable approach:

```java
int mathematicalMaximum = Math.max(left, right);
int policyMaximum = PolicyLimits.maxAllowed(left, right);
```

Type-qualified calls clearly indicate whether this is an arithmetic operation or a limit policy rule. If the business API resides in the same class, give it an expressive name rather than forcing the same name `max`.

### 6.3. `*` import does not mean overriding another class's members

`import static SomeType.*;` does not copy code, does not alter any method in `SomeType`, and does not affect members of another class. It only changes which **`static` members can be called by short name in the source file**. If a name becomes ambiguous, a type-prefixed call can be used right at the usage site.

## 7. Distinguishing static import from other mechanisms

| Mechanism | Example | Nature |
| --- | --- | --- |
| Type import | `import java.util.List;` | Uses the type name `List` instead of the fully qualified name |
| Static import of a member | `import static java.lang.Math.PI;` | Uses the name `PI` instead of `Math.PI` |
| Instance method call | `text.trim()` | Needs the object `text`; cannot static import `trim` |
| Normal static method call | `Math.sqrt(16)` | Accesses the member via the type name |
| Override/polymorphism | `service.execute()` | Selects behavior by object type; unrelated to static import |

Some APIs declare `static` constants or nested types, and accessible members also fall within the scope of static import. However, for nested types or constants prone to confusion, writing the owning type name makes the meaning clearer. For example, `TimeUnit.SECONDS` is usually easier to recognize than a standalone `SECONDS` name in many contexts.

## 8. Before and after code-refactoring comparison examples

### 8.1. Test with multiple assertions

**Prefixed style:**

```java
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.Test;

class NameValidatorTest {
    @Test
    void trimsAndRejectsBlankNames() {
        Assertions.assertEquals("Mai", NameValidator.normalize(" Mai "));
        Assertions.assertThrows(
            IllegalArgumentException.class,
            () -> NameValidator.normalize("   ")
        );
    }

    static final class NameValidator {
        static String normalize(String name) {
            if (name == null || name.trim().isEmpty()) {
                throw new IllegalArgumentException("Name is blank");
            }
            return name.trim();
        }
    }
}
```

**Style with static import:** only two import lines and two calls need to change; test behavior does not change:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

// Trong phương thức test:
assertEquals("Mai", NameValidator.normalize(" Mai "));
assertThrows(
    IllegalArgumentException.class,
    () -> NameValidator.normalize("   ")
);
```

If the names `assertEquals`, `assertThrows` are very familiar to the development team, the second style allows focusing on test expectations. The shortened snippet above illustrates **the changed part** within the same test class context, not a standalone Java file.

### 8.2. Small math code requiring selectivity

There is no need to import all `Math` members when there is only one expression:

```java
// Rõ nguồn gốc, không thêm import:
double width = Math.hypot(dx, dy);
```

When the same class has multiple geometry formulas, a specific group of names can make method bodies more concise:

```java
import static java.lang.Math.PI;
import static java.lang.Math.hypot;
import static java.lang.Math.sqrt;

// Các công thức trong cùng tệp:
double circumference = 2 * PI * radius;
double diagonal = hypot(width, height);
double root = sqrt(discriminant);
```

Do not look solely at the number of imports. Evaluate whether readers understand **the role of each function** when it appears among many other calculations and APIs.

## 9. Applied exercises

### Exercise 1: Choose the more readable style

A test has 12 calls to `Assertions.assertEquals` and `Assertions.assertThrows`, with no other assertion libraries. Which approach would you choose?

**Hint:** static importing **the two methods actually used** usually reduces noise while keeping provenance clear. Importing `*` can also be acceptable if that is the project convention.

### Exercise 2: Handling colliding names in math code

In a class containing both pure arithmetic operations and a business function named `min`, should you continue using unprefixed `min(...)` everywhere?

**Hint:** do not rely on readers looking up types and overloads at every call. Use `Math.min(...)` for arithmetic operations; give the business method a specific name like `minimumAllowedAmount(...)`.

### Exercise 3: Does static import change results?

Compare:

```java
double x = Math.sqrt(25);
```

and:

```java
import static java.lang.Math.sqrt;
// Trong phương thức:
double x = sqrt(25);
```

**Answer:** both yield `x == 5.0` and both use `Math.sqrt`. The difference is only how it is written in source code, provided no name collision alters call resolution.

## 10. Checklist when reviewing static imports

- **Test code:** prefer static import for common, clear assertions such as `assertEquals`, `assertThrows`; keep assertion libraries consistent within the same file.
- **Math code:** consider static import for `PI`, `sqrt`, `hypot` when they make formulas easier to understand; use `Math.method(...)` if the prefix makes intent clearer.
- **Avoid ambiguity:** review common short names like `of`, `valueOf`, `min`, `max`, `assertThat` when multiple providers exist.
- **Prefer specific imports:** choose `import static Type.member;` when using only a few members; use `*` purposefully and per project conventions.
- **Do not expect performance gains:** static import is solely compile-time syntax; it does not change algorithms, data, precision, or concurrency mechanisms.
- **Keep expressions meaningful:** type names, units, validation rules, and exceptions must be clear enough for maintainable code, whether using short or qualified names.

**Guiding principle:** static import is good when it helps readers focus on the meaning of a test or formula **without having to guess the origin of behavior**. Selective use keeps modern Java code concise and clear; indiscriminate use can make names hard to distinguish.
