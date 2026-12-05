# Upper Bounds with extends for Type Parameters

> **Chapter:** Generic Methods · **Module:** `JAVA_VERSION_JAVA5`  
> **Topic:** Using an **upper bound** to specify which types may be passed to a method's type parameter, thereby writing shared algorithms while still calling required behaviors on the data. This is a core mechanism introduced in Java 5 that remains practical in modern Java. Examples use only ideas and APIs relevant today; syntax or APIs from newer versions are explicitly noted when they appear.

## 1. What should you be able to do after this lesson?

- Read the syntax `<T extends Bound>` accurately in a **method declaration**, distinguishing `T` from `Bound` and the actual passed type.
- Understand why a bound allows calling methods of `Number`, `CharSequence`, or `Comparable` on variables of type `T`.
- Distinguish a **type parameter upper bound** from an **upper-bounded wildcard** `? extends Bound`.
- Know how to specify **multiple bounds** with `&` and use `Comparable<? super T>` in general-purpose APIs.
- Understand how the compiler infers types, how the return type preserves type information, and limitations caused by **type erasure**.
- Choose signatures that are both safe and easy to use in practical situations.

Central example:

```java
public static <T extends Number> double sum(List<T> numbers) {
    double result = 0.0;
    for (T number : numbers) {
        result += number.doubleValue();
    }
    return result;
}
```

In this signature, the compiler knows every allowed `T` is a subtype of `Number`, so `number.doubleValue()` is valid. Without `extends Number`, the compiler only knows the common members of `Object` and does not allow calling `doubleValue()`.

## 2. From a regular generic method to a method with an upper bound

### 2.1. Generic method without an explicit bound

```java
public static <T> T identity(T value) {
    return value;
}
```

`<T>` is the **method's own type parameter declaration**, placed **before the return type** `T`. The method above accepts many reference types and returns the same inferred type:

```java
String name = identity("Java");
Integer count = identity(5);
```

A type parameter without an explicit bound has an implicit upper bound of `Object`. Therefore, inside the method body, the compiler only guarantees members callable on `Object`:

```java
public static <T> int lengthOf(T value) {
    // return value.length(); // LỖI BIÊN DỊCH: Object không có length()
    return value.toString().length();
}
```

This illustrative snippet requires `value != null` to avoid a `NullPointerException` at runtime. The important point is that `length()` is not guaranteed for every type `T`.

### 2.2. Adding an upper bound

If the algorithm genuinely needs `length()` on a string or string-like object, declare:

```java
public static <T extends CharSequence> int lengthOf(T value) {
    return value.length();
}
```

`CharSequence` is an **interface**. A valid `T` must be a subtype of `CharSequence`, so the compiler allows calling `length()`:

```java
int a = lengthOf("Java");                   // String, a = 4
int b = lengthOf(new StringBuilder("Hi"));  // StringBuilder, b = 2

// lengthOf(42); // LỖI BIÊN DỊCH: Integer không là CharSequence
```

Here, **`extends` is used for both classes and interfaces** in generic bound syntax. Do not write `<T implements CharSequence>`.

### 2.3. Three components of the syntax

```text
<T extends Number>  double  sum(List<T> values)
 |    |     |        |           |
 |    |     |        |           +-- Kiểu tham số sử dụng T
 |    |     |        +-------------- Kiểu trả về của phương thức
 |    |     +----------------------- Upper bound
 |    +----------------------------- Từ khóa giới hạn kiểu
 +---------------------------------- T là type parameter của phương thức
```

| Component | Role |
| --- | --- |
| `T` in `<T extends Number>` | Type parameter, to be inferred or explicitly passed at call sites |
| `Number` | Upper bound: `T` must be `Number` or a subtype of `Number` |
| `List<T>` | Method parameter using the same `T` to maintain the type relationship |
| `double` | Result type; the return type itself does not have to be `T` |

`extends Number` describes a **subtype relationship**, not a numeric value range. It does not guarantee a positive number, a number less than 100, or exact arithmetic results.

## 3. First example: summing over `Number` types

A method without a bound cannot easily call arithmetic APIs on generic values:

```java
// Ví dụ không biên dịch:
static <T> double sumWrong(List<T> values) {
    double sum = 0;
    for (T value : values) {
        // sum += value.doubleValue(); // Không biết T có doubleValue()
    }
    return sum;
}
```

Adding `extends Number`:

```java
import java.util.List;

public final class NumberUtils {
    private NumberUtils() {}

    public static <T extends Number> double sum(List<T> values) {
        double total = 0.0;
        for (T value : values) {
            total += value.doubleValue();
        }
        return total;
    }
}
```

Valid calls:

```java
double a = NumberUtils.sum(List.of(3, 5, 8));       // 16.0
double b = NumberUtils.sum(List.of(1.5, 2.25));      // 3.75
double c = NumberUtils.sum(List.of(10L, 20L));       // 30.0

// NumberUtils.sum(List.of("3", "5")); // LỖI BIÊN DỊCH
```

`List.of` is from Java 9; generic method upper bounds are from Java 5. `Integer`, `Double`, and `Long` are subtypes of `Number`, whereas `String` does not satisfy the condition.

**Important limitation:** Converting `Number` to `double` is an algorithmic choice that can lose precision for certain large values or decimal numbers requiring high precision. For monetary calculations, `BigDecimal` and explicitly defined rounding rules are usually needed. The `Number` bound does **not** automatically grant operators like `value1 + value2` for `T`; Java does not support directly adding two generic variables just because they both `extends Number`.

## 4. Type bounds help preserve the exact return type

An upper bound is also useful when a method must **return the same type as the input data**, rather than a broader supertype.

```java
public static <T extends Number> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    return values.get(0);
}
```

`T` in the return type and in `List<T>` are linked together:

```java
Integer firstCount = first(List.of(3, 7, 9));
Double firstRate = first(List.of(0.5, 0.8));

// String invalid = first(List.of(1, 2)); // LỖI BIÊN DỊCH
```

Compare with returning `Number`:

```java
public static Number firstAsNumber(List<? extends Number> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    return values.get(0);
}
```

Both approaches can be used correctly. However, `first(...)` returns a specific type (`Integer`, `Double`), whereas `firstAsNumber(...)` only promises to return `Number`. **Keep `T` when the type relationship between parameter and result is a useful part of the API contract.**

Place `<T extends ...>` before the **return type**:

```java
static <T extends Number> T first(List<T> values) { /* ... */ }

// static T <T extends Number> first(List<T> values) { /* ... */ }
// SAI CÚ PHÁP: khai báo type parameter đặt sai vị trí.
```

In a `static` generic method, the order is `static <T extends ...> ReturnType name(...)`. A `static` generic method has its own type parameter, independent of the enclosing class's type parameters.

## 5. One or multiple upper bounds with `&`

Sometimes an algorithm needs multiple capabilities at the same time. For example, wanting a value that is both numeric (`Number`) and comparable (`Comparable`):

```java
public static <T extends Number & Comparable<T>> T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

`<T extends Number & Comparable<T>>` means **`T` must satisfy both conditions**:

- `T` is a subtype of class `Number`.
- `T` also implements the `Comparable<T>` contract.

`Integer` and `BigDecimal` satisfy both conditions; `AtomicInteger` (even though it extends `Number`) does not implement `Comparable<AtomicInteger>`, so it does not fit.

```java
Integer x = larger(8, 12);     // 12
Double y = larger(2.0, 3.5);   // 3.5

// larger(new AtomicInteger(1), new AtomicInteger(2));
// LỖI BIÊN DỊCH: AtomicInteger không đáp ứng Comparable<AtomicInteger>
```

### 5.1. Bound ordering rules

Syntax of a generic method with multiple bounds:

```java
static <T extends SomeClass & FirstInterface & SecondInterface>
T process(T value) {
    return value;
}
```

Rules:

1. There is at most **one class** as an explicit bound, and **if present** it must appear first in the list.
2. There can be multiple interface bounds, joined by `&`.
3. The bounds must form a valid combination without conflicting type contracts.
4. **Do not** write `T extends SomeClass, FirstInterface` in a bound declaration; commas separate **different type parameters**, whereas `&` combines **bounds** for the same type parameter.

Example with interfaces only:

```java
public static <T extends CharSequence & Comparable<T>>
T laterLexicographically(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}

String result = laterLexicographically("Alpha", "Beta"); // "Beta"
```

`String` implements `CharSequence` and `Comparable<String>`; a type implementing only one of the two interfaces will not satisfy the constraint.

### 5.2. Multiple type parameters, each with its own bound

```java
public static <K extends CharSequence, V extends Number>
String formatPair(K key, V value) {
    return key + "=" + value;
}
```

The comma separates the declarations of two type parameters `K` and `V`, with bounds `CharSequence` and `Number` respectively:

```java
String entry = formatPair(new StringBuilder("attempts"), 3);
// "attempts=3"

// formatPair(99, "three"); // LỖI: cả hai đối số đều vi phạm bound
```

One type parameter can be declared with multiple bounds (`T extends A & B`), and a method can have multiple type parameters (`<K extends A, V extends B>`). These two techniques serve different purposes.

## 6. The `Comparable<? super T>` bound and writing more general APIs

To find the largest value in a list, comparison capability is needed:

```java
public static <T extends Comparable<T>> T max(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }

    T best = values.get(0);
    for (T value : values) {
        if (value.compareTo(best) > 0) {
            best = value;
        }
    }
    return best;
}
```

This version works with `Integer` or `String`:

```java
Integer highest = max(List.of(5, 10, 8));     // 10
String last = max(List.of("An", "Bình"));      // Theo compareTo của String
```

However, `Comparable<T>` is sometimes **too strict**: a subclass may inherit its comparison mechanism from a superclass. For example:

```java
class BaseRank implements Comparable<BaseRank> {
    final int rank;

    BaseRank(int rank) {
        this.rank = rank;
    }

    @Override
    public int compareTo(BaseRank other) {
        return Integer.compare(rank, other.rank);
    }
}

class RankedItem extends BaseRank {
    RankedItem(int rank) {
        super(rank);
    }
}
```

`RankedItem` is `Comparable<BaseRank>` via inheritance; it is not `Comparable<RankedItem>` in the exact type-argument sense. Therefore, a more flexible version uses **`Comparable<? super T>`**:

```java
public static <T extends Comparable<? super T>> T maxFlexible(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }

    T best = values.get(0);
    for (T value : values) {
        if (value.compareTo(best) > 0) {
            best = value;
        }
    }
    return best;
}

RankedItem selected = maxFlexible(List.of(
    new RankedItem(5), new RankedItem(9)
));
```

**Accurate breakdown of the two kinds of bounds appearing here:**

- `T extends Comparable<? super T>` is the **upper bound of type parameter `T`**: `T` must implement or inherit a suitable comparison contract.
- `? super T` is **inside the type argument of `Comparable`**, allowing a type to compare against `T` or a supertype of `T`.
- `? super T` does not turn `T` into a “lower-bounded type parameter”. Java **has no** type parameter declaration syntax like `<T super Number>`.

For comparison utilities, `Comparable<? super T>` generally provides better reusability than `Comparable<T>` while remaining type-safe. However, if the domain needs an ordering other than the natural `compareTo`, consider accepting an additional `Comparator<? super T>`:

```java
public static <T> T maxBy(
        List<T> values,
        java.util.Comparator<? super T> comparator) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }

    T best = values.get(0);
    for (T value : values) {
        if (comparator.compare(value, best) > 0) {
            best = value;
        }
    }
    return best;
}
```

The `Comparator` version does not require `T` to implement `Comparable`, because the comparison rule is passed in. For example, `Comparator.comparingInt(String::length)` uses a method reference (Java 8+) to order by string length.

## 7. Type inference: how does the compiler choose `T`?

In most cases when calling a generic method, Java can automatically infer `T` from arguments and context:

```java
static <T extends Number> T echo(T value) {
    return value;
}

Integer i = echo(12);       // T = Integer
Double d = echo(12.5);      // T = Double
Number n = echo(7L);        // T = Long, gán được cho Number

// String s = echo("hello"); // Không thể thỏa T extends Number
```

You can also specify an explicit type argument using `ClassName.<Type>method(...)`:

```java
Integer exact = GenericBoundsDemo.<Integer>echo(42);

// GenericBoundsDemo.<String>echo("42"); // LỖI: String không extends Number
```

In normal code, prefer letting the compiler infer when the result is clear. Explicit specification is useful when illustrating inference cases or resolving confusing calls.

### 7.1. Do not infer `T` from every value as “one identical type”

Suppose:

```java
static <T extends Number> T choose(boolean flag, T left, T right) {
    return flag ? left : right;
}
```

If `Integer` and `Double` are passed, the compiler can find a common type satisfying the bound for `T`. The result type is **not** automatically `Integer` or `Double` as the caller might wish:

```java
Number selected = choose(true, 10, 2.5);

// Integer wrong = choose(true, 10, 2.5);
// Không thể bảo đảm kết quả là Integer.
```

Type parameter inference depends on **all constraints of the call** (argument types and any required context). Do not guess the exact type picked by the compiler in complex cases without reading the signature and constraints.

### 7.2. Type parameters exist only in their declared scope

```java
class Container<T> {
    private final T value;

    Container(T value) {
        this.value = value;
    }

    public T get() { // T ở đây thuộc lớp Container
        return value;
    }

    public <U extends Number> double doubleValueOf(U number) {
        return number.doubleValue(); // U riêng của phương thức
    }
}
```

The class's `T` and the method's `U` are two independent type parameters. `Container<String>` can still call `doubleValueOf(12)` because `U` does not depend on `T`.

For a `static` method, any type parameter used must be declared on **the method itself** or an appropriate static scope; it cannot directly reference `T` of the generic class:

```java
class Holder<T> {
    // static T invalid(T value) { return value; }
    // SAI: static không dùng được T thuộc lớp.

    static <N extends Number> double twice(N value) {
        return value.doubleValue() * 2;
    }
}
```

## 8. Distinguishing `<T extends Number>` from `List<? extends Number>`

Both syntaxes contain the word `extends`, but their API meanings differ:

| Syntax | What is bounded | Strength |
| --- | --- | --- |
| `<T extends Number>` | The method's **named type parameter** `T` | Links types across multiple parameters and the return type |
| `List<? extends Number>` | The **`List` wildcard type argument** | Allows accepting a list containing some subtype of `Number` without naming that type |
| `<T extends Number> List<T>` | Both declares a bounded `T` and uses `T` in the list type | Preserves a specific type relationship when needed |

For an algorithm that **only reads** a list to compute a sum, a simpler signature can be:

```java
public static double sum(List<? extends Number> numbers) {
    double total = 0;
    for (Number number : numbers) {
        total += number.doubleValue();
    }
    return total;
}
```

Because it does not return `T` and does not need to unify types across parameters, this method does not necessarily need to declare a type parameter.

Conversely, if **the return type depends on the input list type**, a named type parameter expresses the relationship clearly:

```java
public static <T extends Number> T first(List<T> numbers) {
    if (numbers.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    return numbers.get(0);
}
```

When you only need to read `Number` values from a list, `? extends Number` follows the **PECS** principle (*Producer Extends*). The compiler does not allow arbitrarily `add`ing a specific `Number` into `List<? extends Number>` because the list could actually be `List<Integer>` or `List<Double>`:

```java
void inspect(List<? extends Number> numbers) {
    Number first = numbers.get(0);

    // numbers.add(3); // LỖI: không biết kiểu phần tử cụ thể
}
```

Neither `List<T>` with `T extends Number` nor `List<? extends Number>` automatically makes `List<Integer>` a subtype of `List<Number>`. Generic types in Java remain **invariant**.

## 9. Using upper bounds to describe algorithm contracts

An upper bound is a promise about the behavior the algorithm needs. Choose a bound **narrow enough in terms of required capability**, not necessarily the most specific superclass you happen to have.

| Problem | Typically suitable bound | Why |
| --- | --- | --- |
| Measuring length of a string or string-like object | `T extends CharSequence` | Has `length()`, `charAt()` |
| Converting numbers to double for approximate statistics | `T extends Number` | Has `doubleValue()` |
| Selecting the largest element by natural order | `T extends Comparable<? super T>` | Has sufficiently general `compareTo(...)` |
| Needing both numeric behavior and natural ordering | `T extends Number & Comparable<? super T>` | Enforces both capabilities |
| Comparing by a customizable rule | No bound on `T` needed; take `Comparator<? super T>` | Makes the comparison algorithm an external dependency |

Example API measuring the length of any element conforming to `CharSequence`:

```java
static <T extends CharSequence> boolean hasAtLeast(T value, int minLength) {
    return value.length() >= minLength;
}

boolean ok1 = hasAtLeast("generics", 5);
boolean ok2 = hasAtLeast(new StringBuilder("java"), 4);
```

Because only `length()` is needed and `T` does not need to be preserved in the output, `static boolean hasAtLeast(CharSequence value, int minLength)` is also a simple and reasonable choice. **There is no need to use a generic method for every method accepting an interface.** Generic bounds shine most when the type parameter appears in multiple places and needs to preserve type relationships.

## 10. Return types, parameters, and exceptions: bounds do not replace data validation

A bound guarantees **type-based member accessibility**, not that every input object is business-valid:

```java
static <T extends Number> double average(List<T> values) {
    if (values == null || values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được null hoặc rỗng");
    }

    double total = 0.0;
    for (T value : values) {
        if (value == null) {
            throw new IllegalArgumentException("Danh sách chứa null");
        }
        total += value.doubleValue();
    }
    return total / values.size();
}
```

Things `<T extends Number>` does **not** guarantee:

1. The list is non-`null`, non-empty, or contains no `null` elements.
2. Arithmetic results do not overflow, have no `NaN`/`Infinity`, and have sufficient precision.
3. Numeric types share the same unit system (seconds, meters, currency) or the same business semantics.
4. Threads can share the list without proper synchronization.

**Type** boundaries and **value/state** boundaries must be handled separately. In modern Java, consider designing explicit domain data types when an algorithm needs more than just `Number`.

## 11. How does type erasure affect upper bounds?

Java generics primarily check types at compile time, then apply **type erasure**. For a type parameter with a class bound, the erasure of `T` uses that first bound (and if there is no explicit bound, `Object`).

For instance:

```java
static <T extends Number> double asDouble(T value) {
    return value.doubleValue();
}
```

Conceptually, the executed code can be understood by its erased types:

```java
static double asDouble(Number value) {
    return value.doubleValue();
}
```

This is only an illustration of **types after erasure**, not a suggestion to declare both methods simultaneously. If both signatures with the same name are written in one class, they can collide in *erased signature* and cause a compile error:

```java
class ErasureConflict {
    static <T extends Number> void print(T value) { }

    // static void print(Number value) { }
    // LỖI BIÊN DỊCH: name clash, cùng erasure với print(T).
}
```

With multiple bounds, erasure uses the **first bound**, so class bound ordering is meaningful in the language contract.

You cannot test `instanceof T` or instantiate `new T()` just because you wrote `T extends Number`:

```java
static <T extends Number> boolean isNumber(T value) {
    return value instanceof Number; // Hợp lệ nhưng dư thừa (nếu value != null)
}

// Tạo new T() là KHÔNG HỢP LỆ, vì không biết constructor của T.
```

If you need to create a new `T`, accept a factory or `Supplier<T>` from the caller; if you need a `Class<T>` object for reflection, require passing `Class<T>` separately. Bounds do not reconstruct type argument information of **individual instances** at runtime.

## 12. Common syntax and inference errors

| Situation | Why wrong or unsuitable | How to fix |
| --- | --- | --- |
| `static T first(List<T> x)` when `T` is undeclared | `T` is not in the method's scope | `static <T> T first(List<T> x)` |
| `static <T implements Number> ...` | Generic bounds use `extends` for both interfaces and classes | `<T extends Number>` |
| `static <T super Number> ...` | There is no syntax for lower-bounded type parameters | Depending on need, use `<T extends Number>` or wildcard `? super Number` |
| `<T extends Runnable, AutoCloseable>` | Incorrectly uses a comma to combine bounds | `<T extends Runnable & AutoCloseable>` |
| `<T extends Runnable & Number>` | Class bound `Number` must come first | `<T extends Number & Runnable>` |
| Calling `doubleValue()` inside `<T>` | Compiler does not yet know `T` is a Number | Add bound `<T extends Number>` |
| `List<Number> x = List.of(1, 2)` when an existing `List<Integer>` is passed via a variable | `List<Integer>` is not a subtype of `List<Number>` | Use `List<? extends Number>` if only reading |
| Expecting `<T extends Number>` to guarantee `T + T` | Generic bounds do not create `+` operators for objects | Use an appropriate conversion method or design another abstraction |
| Using `Comparable<T>` when a type only compares via a supertype | Exact bound is too narrow | Consider `Comparable<? super T>` |
| Adding a generic parameter even though it appears only once | API becomes harder to read without preserving extra type relationships | Use `Number`/`CharSequence`/`? extends Number` if sufficient |

Note: When the compiler cannot infer a valid type argument, error messages may mention *inference variable has incompatible bounds* or *no suitable method*. Check both the **bound** and the **relationship** among positions using `T`.

## 13. Complete compilable, runnable example

The file `GenericBoundsDemo.java` below uses Java 9+ because of `List.of`; generic syntax and upper bounds remain foundational from Java 5.

```java
import java.util.Comparator;
import java.util.List;

public final class GenericBoundsDemo {
    private GenericBoundsDemo() {}

    static <T extends Number> double sum(List<T> values) {
        double total = 0.0;
        for (T value : values) {
            total += value.doubleValue();
        }
        return total;
    }

    static <T extends Number> T echo(T value) {
        return value;
    }

    static <T extends CharSequence> int lengthOf(T value) {
        return value.length();
    }

    static <T extends Comparable<? super T>> T max(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách không được rỗng");
        }

        T best = values.get(0);
        for (T value : values) {
            if (value.compareTo(best) > 0) {
                best = value;
            }
        }
        return best;
    }

    static <T extends Number & Comparable<? super T>>
    T largerNumber(T first, T second) {
        return first.compareTo(second) >= 0 ? first : second;
    }

    static <T> T maxBy(List<T> values, Comparator<? super T> order) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách không được rỗng");
        }

        T best = values.get(0);
        for (T value : values) {
            if (order.compare(value, best) > 0) {
                best = value;
            }
        }
        return best;
    }

    public static void main(String[] args) {
        double total = sum(List.of(4, 6, 8));
        System.out.println("sum = " + total); // sum = 18.0

        Integer count = echo(7);
        System.out.println("echo = " + count); // echo = 7

        int length = lengthOf(new StringBuilder("Java"));
        System.out.println("length = " + length); // length = 4

        Integer largest = max(List.of(3, 9, 5));
        System.out.println("max = " + largest); // max = 9

        Integer larger = largerNumber(11, 4);
        System.out.println("larger = " + larger); // larger = 11

        String longest = maxBy(
            List.of("Java", "Generics", "API"),
            Comparator.comparingInt(String::length)
        );
        System.out.println("longest = " + longest); // longest = Generics
    }
}
```

Compile and run:

```bash
javac GenericBoundsDemo.java
java GenericBoundsDemo
```

Expected output:

```text
sum = 18.0
echo = 7
length = 4
max = 9
larger = 11
longest = Generics
```

Explanation of signature choices:

- `sum` needs `Number.doubleValue()`; uses `T extends Number`.
- `echo` uses the `Number` bound to reject other types while still returning exact `T`.
- `lengthOf` requires a `CharSequence`, without forcing every input to be `String`.
- `max` needs natural comparison, so it uses `Comparable<? super T>`.
- `largerNumber` simultaneously needs `Number` properties and comparability.
- `maxBy` accepts a `Comparator`, therefore needing no `Comparable` bound on `T`.

## 14. Practical design scenarios

### Scenario A: computing a statistic over multiple numeric types

You have `List<Integer>` of request counts, `List<Long>` of transmitted bytes, and `List<Double>` of measured durations. The algorithm only needs to convert each value to `double` for approximate computation. The signature `sum(List<? extends Number>)` is usually the most concise. If the library needs to retain or return **the exact element type `T`** matching the input list, then `<T extends Number>` should be used.

### Scenario B: picking an element by natural order

When values have `compareTo`, `<T extends Comparable<? super T>>` allows returning exact `T`. If the sort order varies by screen requirement (e.g., by name, price, or update time), accept `Comparator<? super T>` instead of requiring every object to implement `Comparable`.

### Scenario C: needing two independent capabilities

Suppose an algorithm wants both `doubleValue()` and selecting the larger number via `compareTo`. The signature `<T extends Number & Comparable<? super T>>` accurately describes both requirements. However, only add the second bound when the algorithm body **actually uses** comparability; unnecessary bounds exclude valid types that the API does not need to forbid.

## 15. Self-check exercises

**Exercise 1 — Analyze bound.** Consider:

```java
static <T extends CharSequence> T keepIfLong(T text, int limit) {
    if (text.length() > limit) {
        return text;
    }
    throw new IllegalArgumentException("Chuỗi quá ngắn");
}
```

Question: Why can `text.length()` be called? If `StringBuilder` is passed, what is the result type?

**Answer:** `T extends CharSequence` ensures `length()` is present. When passing `StringBuilder`, the compiler can infer `T = StringBuilder` and the result has type `StringBuilder`.

**Exercise 2 — Distinguish two styles.** Write the most suitable signature for a function that only **reads** elements in `List<Integer>` or `List<Double>` to compute a `double` sum **without** needing to return the element type.

**Suggested answer:**

```java
static double sum(List<? extends Number> numbers) { /* ... */ return 0; }
```

Here a wildcard expresses the requirement sufficiently. `<T extends Number>` is still valid, but is unnecessary for preserving type relationships since `T` appears only once.

**Exercise 3 — Fix bound error.**

```java
// Sai:
static <T extends Comparable<T> & Number> T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

**Answer:** The class bound `Number` must precede the interface `Comparable`. You can write:

```java
static <T extends Number & Comparable<? super T>> T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

**Exercise 4 — Choose bound for a shared method.** You want to find the largest element in `List<RankedItem>`, but `RankedItem` only inherits `Comparable<BaseRank>` from `BaseRank`. Should you declare `<T extends Comparable<T>>` or `<T extends Comparable<? super T>>`?

**Answer:** `<T extends Comparable<? super T>>`. It also accepts the supertype-based comparison mechanism that `RankedItem` inherits.

**Exercise 5 — Identify bound limitations.** Does `<T extends Number>` guarantee that `T` cannot receive `null` or that `doubleValue()` returns an exact value?

**Answer:** No. Bounds guarantee type relationships at compile time; value validity, `null` possibility, and calculation precision are separate concerns.

## Standard documentation for further reading

- [Java Language Specification — Type Parameters (§4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): bounds and type parameters, including intersections of multiple bounds.
- [Java Language Specification — Generic Methods (§8.4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): generic method declaration syntax.
- [Java Language Specification — Type Inference (§18)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): type argument inference rules.
- [Java Language Specification — Type Erasure (§4.6)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): how bounds determine erasure.
- [Oracle Java Tutorials — Bounded Type Parameters](https://docs.oracle.com/javase/tutorial/java/generics/bounded.html): examples of upper bounds and multiple bounds.
- [Oracle Java Tutorials — Generic Methods](https://docs.oracle.com/javase/tutorial/java/generics/methods.html): declaring and calling generic methods.

**Remember:** `<T extends Bound>` sets an **upper bound** for the method's type parameter. It requires `T` to be a subtype of `Bound`, allowing the method body to call APIs guaranteed by the bound and preserving type relationships when `T` appears in multiple places. Use `&` when multiple capabilities are needed, use `Comparable<? super T>` for flexible comparisons, and prefer a wildcard or direct interface if there is no need to name `T`.
