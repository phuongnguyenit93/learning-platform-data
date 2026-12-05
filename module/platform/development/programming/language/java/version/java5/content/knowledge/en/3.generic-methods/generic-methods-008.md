# Recursive Type Bounds with Comparable<T>

## 1. Introduction: a type constrained by itself

In Java, **generic methods** allow writing an algorithm usable across multiple reference types while the compiler still checks relationships between types. However, if the algorithm needs to compare two values by order, a plain `<T>` declaration is not enough: not every Java object has a `compareTo` method.

Since Java 5, generics support **recursive type bounds** (often called *F-bounded polymorphism*): the type parameter appears directly inside its own bound.

```java
<T extends Comparable<T>>
```

Read as: **`T` must be a type capable of comparing against a value of type `T`**. This remains a useful technique in modern Java, especially for algorithms finding minimum/maximum values, sorting, collection processing, and API designs specifying natural ordering.

For example, `String` implements `Comparable<String>` and `Integer` implements `Comparable<Integer>`, so both can be used with generic methods constrained in this way.

Lesson objectives:

- Understand the meaning of each part of `<T extends Comparable<T>>` and why this bound is needed.
- Write generic methods comparing values of the same type.
- Create domain classes implementing `Comparable<Itself>` with a correct `compareTo` contract.
- Recognize when `<T extends Comparable<T>>` is too strict and switch to `<T extends Comparable<? super T>>`.
- Distinguish natural ordering via `Comparable` from externally supplied comparison rules via `Comparator`.

## 2. Understanding the exact syntax of `Comparable<T>` and recursive bounds

The standard interface `java.lang.Comparable<T>` describes the **natural ordering** of a type. Its essential part can be pictured as follows:

```java
public interface Comparable<T> {
    int compareTo(T other);
}
```

This is a simplified model for learning; when programming, we use the built-in interface in Java. The `compareTo` method returns:

| Result | Meaning of `a.compareTo(b)` |
| --- | --- |
| Negative number | `a` comes before `b` in natural order. |
| `0` | `a` and `b` have the same comparison order. |
| Positive number | `a` comes after `b` in natural order. |

**Do not assume** the result must be `-1`, `0`, or `1`. Only negative sign, zero, and positive sign carry meaning in the `compareTo` contract.

Compare the declarations:

```java
// Không giới hạn: không được gọi a.compareTo(b).
static <T> T larger(T a, T b) {
    // return a.compareTo(b) >= 0 ? a : b; // Lỗi biên dịch
    return a;
}

// Ràng buộc T có thể so sánh với T.
static <T extends Comparable<T>> T largerComparable(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

In `<T extends Comparable<T>>`:

1. `<T>` declares the method's **type parameter**.
2. `extends` restricts which types may replace `T`. This keyword also works with interfaces, not just classes.
3. `Comparable<T>` requires a `compareTo` method accepting an object of type `T`.
4. Having `T` appear **inside `T`'s own bound** forms a recursive bound.

The word “recursive” here refers to the type declaration structure; **it is not function recursion**, does not call the method repeatedly, and does not create loops at runtime.

## 3. Method to find the larger value with a recursive bound

```java
public static <T extends Comparable<T>> T largerOf(T left, T right) {
    if (left == null || right == null) {
        throw new IllegalArgumentException("Không chấp nhận null");
    }
    return left.compareTo(right) >= 0 ? left : right;
}
```

Valid calls:

```java
Integer maxScore = largerOf(12, 8);
String lastName = largerOf("An", "Bình");

System.out.println(maxScore); // 12
System.out.println(lastName); // Bình (theo thứ tự từ điển của String)
```

The compiler infers `T = Integer` and `T = String` in the two calls, respectively. `Integer` and `String` both satisfy the constraint because they can compare against their own type.

Conversely, a class that only extends `Object` and does not implement `Comparable` cannot be used directly:

```java
class Ticket {
    final int priority;
    Ticket(int priority) { this.priority = priority; }
}

// Ticket chosen = largerOf(new Ticket(2), new Ticket(4));
// Lỗi biên dịch: Ticket không thỏa mãn Comparable<Ticket>.
```

This is the core benefit of type bounds: **missing comparison capability is caught at compile time**, instead of forcing the algorithm author to cast or look up methods at runtime.

### Why not use `T extends Comparable`?

`Comparable` without a type argument is a *raw type*. Such a declaration loses exact information about the object type `compareTo` accepts and can lead to `unchecked` warnings or runtime cast errors.

```java
// Không khuyến nghị: giới hạn raw type.
// static <T extends Comparable> T largerRaw(T a, T b) { ... }

// Khuyến nghị khi so sánh các giá trị theo đúng kiểu của chúng.
static <T extends Comparable<T>> T largerTyped(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

Not every set of values of the same class has a sensible natural order. Require `Comparable` only when that ordering truly belongs to the data model.

## 4. Implementing `Comparable<T>` for a domain class

Suppose an application manages software versions consisting of three components `major`, `minor`, `patch`. The desired order prioritizes `major`, then `minor`, and finally `patch`. We can describe the natural ordering using `Comparable<Version>`:

```java
import java.util.Objects;

public final class Version implements Comparable<Version> {
    private final int major;
    private final int minor;
    private final int patch;

    public Version(int major, int minor, int patch) {
        if (major < 0 || minor < 0 || patch < 0) {
            throw new IllegalArgumentException("Thành phần phiên bản phải không âm");
        }
        this.major = major;
        this.minor = minor;
        this.patch = patch;
    }

    @Override
    public int compareTo(Version other) {
        Objects.requireNonNull(other, "other");

        int c = Integer.compare(major, other.major);
        if (c != 0) return c;

        c = Integer.compare(minor, other.minor);
        if (c != 0) return c;

        return Integer.compare(patch, other.patch);
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof Version)) return false;
        Version that = (Version) obj;
        return major == that.major
                && minor == that.minor
                && patch == that.patch;
    }

    @Override
    public int hashCode() {
        return Objects.hash(major, minor, patch);
    }

    @Override
    public String toString() {
        return major + "." + minor + "." + patch;
    }
}
```

The type argument of `Comparable` is `Version` itself, so `Version` satisfies `<T extends Comparable<T>>`:

```java
Version a = new Version(2, 9, 0);
Version b = new Version(2, 10, 0);

Version newer = largerOf(a, b);
System.out.println(newer); // 2.10.0
```

Using `Integer.compare(x, y)` avoids `x - y` subtraction which can overflow when comparing integers of extreme magnitude. `Integer.compare` and `Objects.hash` have been available since Java 7; both are APIs still suitable in modern Java. Once a class has a natural ordering, any generic algorithm based on `Comparable` can be reused without writing a separate function to find the latest version.

## 5. Using a recursive bound with a list

To find the largest element in a list, the algorithm needs to compare multiple objects of the same type. A basic signature is:

```java
import java.util.List;
import java.util.NoSuchElementException;

public static <T extends Comparable<T>> T maximum(List<T> items) {
    if (items.isEmpty()) {
        throw new NoSuchElementException("Danh sách trống");
    }

    T best = items.get(0);
    for (int i = 1; i < items.size(); i++) {
        T candidate = items.get(i);
        if (candidate.compareTo(best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

Example:

```java
List<Integer> numbers = List.of(7, 11, 3);
List<String> words = List.of("beta", "alpha", "gamma");

System.out.println(maximum(numbers)); // 11
System.out.println(maximum(words));   // gamma
```

`List.of` is from Java 9; if building a program for an older version, `Arrays.asList(...)` can be used. The important part of the example is **one algorithm and one generic signature** serving many self-comparable types.

Contract of the method above:

- Time complexity **O(n)** for `n` elements; requires at most `n - 1` comparisons if the list is non-empty.
- Does not modify the source list and returns **an element already present** in the list.
- An empty list is handled explicitly with an exception.
- `null` elements are not specially handled; encountering `null` during comparison may raise `NullPointerException`. Real APIs should clearly specify whether `null` is accepted.

**Do not replace with unbounded `<T>` and then cast to `Comparable<T>` inside the method body**. Putting the type bound in the signature lets the compiler verify comparability upfront and clearly shows the input requirement to API users.

## 6. More flexible bound: `Comparable<? super T>`

`<T extends Comparable<T>>` is easy to understand, yet there are cases where it is **too strict**. A subtype can inherit the comparison mechanism defined by a supertype without implementing `Comparable<Subclass>` itself.

Consider the following model:

```java
class Product implements Comparable<Product> {
    private final int price;

    Product(int price) {
        this.price = price;
    }

    @Override
    public int compareTo(Product other) {
        return Integer.compare(this.price, other.price);
    }
}

final class Book extends Product {
    Book(int price) {
        super(price);
    }
}
```

`Book` inherits `compareTo(Product)` through `Product`, meaning it can be compared with a `Product` (and since `Book` is a `Product`, it can also be compared with a `Book`). However, `Book` does **not** implement `Comparable<Book>`; it carries the `Comparable<Product>` interface from its superclass.

Therefore, the bound:

```java
// <T extends Comparable<T>>
```

does not work when inferring `T = Book`. To accept types comparable via a supertype, use:

```java
<T extends Comparable<? super T>>
```

`? super T` is a lower-bounded wildcard: it accepts a type argument that is `T` **or a supertype of `T`**. `Book` satisfies this bound because `Comparable<Product>` can compare any `Book` via the `Product` type.

Rewriting the method to find the maximum element:

```java
public static <T extends Comparable<? super T>> T maxNatural(
        List<? extends T> items) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("Danh sách trống");
    }

    T best = items.get(0);
    for (T candidate : items) {
        if (candidate.compareTo(best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

Now:

```java
List<Book> books = List.of(new Book(120), new Book(180));
Book mostExpensive = maxNatural(books); // Hợp lệ với Comparable<? super Book>

List<Integer> values = List.of(3, 9, 5);
Integer maxValue = maxNatural(values);  // Vẫn hợp lệ
```

The `List<? extends T>` signature lets the method read from a list of elements of type `T` or a subtype of `T`. It does not require adding elements to the list, so using a wildcard on the input parameter is appropriate.

### Comparing the two bound forms

| Declaration | Requirement when `T = X` | When appropriate |
| --- | --- | --- |
| `<T extends Comparable<T>>` | `X` implements `Comparable<X>` | Explaining principles, APIs restricting to exact self-comparable types. |
| `<T extends Comparable<? super T>>` | `X` can be compared with `X` or a supertype of `X` | Natural-order algorithms needing flexible inheritance support. |

In application generic utilities, the `Comparable<? super T>` form is usually **more flexible and practical**. For example, Java Collections' sorting and extremum APIs by natural order also support comparisons against supertypes.

**Note on type inference:** If placing the result in a supertype variable, the compiler can sometimes infer a `T` broader than the actual element type. To clearly see the difference between the two bounds, inspect the signature with `List<Book>` and an expected result of `Book`: `Comparable<Book>` is not satisfied, whereas `Comparable<? super Book>` is satisfied.

## 7. When should you use `Comparator` instead of a `Comparable` bound?

`Comparable<T>` describes **one natural ordering intrinsic to the data type**. However, many problems need multiple different orderings: products by price, by name, or by creation date. In such cases, do not force a class to implement `Comparable` multiple times (a class cannot simultaneously implement `Comparable<A>` and `Comparable<B>` with different type arguments due to type erasure); instead, **pass a `Comparator`** into the algorithm.

```java
import java.util.Comparator;
import java.util.List;

public static <T> T maxBy(
        List<? extends T> items,
        Comparator<? super T> comparator) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("Danh sách trống");
    }
    T best = items.get(0);
    for (T candidate : items) {
        if (comparator.compare(candidate, best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

Here `<T>` **does not need** a `Comparable` bound because comparison capability comes from the passed `Comparator<? super T>` object. Example with an `Employee` class that does not implement `Comparable`:

```java
record Employee(String name, int yearsOfExperience) {}

List<Employee> team = List.of(
        new Employee("An", 3),
        new Employee("Bình", 7),
        new Employee("Chi", 5)
);

Employee senior = maxBy(
        team,
        Comparator.comparingInt(Employee::yearsOfExperience)
);

Employee lastAlphabetically = maxBy(
        team,
        Comparator.comparing(Employee::name)
);

System.out.println(senior.name());             // Bình
System.out.println(lastAlphabetically.name()); // Chi
```

`record` is from Java 16, while lambdas, method references, and `Comparator.comparing...` were introduced in Java 8. These tools remain commonly used in modern Java. If you want the snippet compatible with Java 5, you can replace `record` with a normal class and pass a custom `Comparator<Employee>` implementation; **the generic rules remain unchanged**.

| Criterion | `Comparable<T>` | `Comparator<T>` |
| --- | --- | --- |
| Where does the comparison rule live? | Inside the class owning the data. | Inside a comparator object passed in. |
| Number of orderings selectable per call | Usually one natural ordering. | Flexible: by name, age, price, multiple criteria. |
| Illustrative generic signature | `<T extends Comparable<? super T>>` | `<T>` paired with `Comparator<? super T>`. |
| Suitable for unmodifiable classes? | Only if the class already supports Comparable. | Can be applied without modifying the class. |

## 8. Contract of `compareTo`: right types can still have wrong ordering

Generics ensure `compareTo` **can be called** with the right parameter type; they **do not automatically prove** that the comparison is programmed correctly. For sorting, extremum algorithms, `TreeSet`, and `TreeMap` to work consistently, the implementation must respect ordering properties.

### 8.1. Properties that must be guaranteed

For non-`null`, comparable values `x`, `y`, `z`:

- **Antisymmetry of sign:** `sgn(x.compareTo(y)) == -sgn(y.compareTo(x))` (and exception behavior must also be consistent).
- **Transitivity:** if `x > y` and `y > z`, then `x > z`.
- **Consistency when equal by comparison:** if `x.compareTo(y) == 0`, then the signs of `x.compareTo(z)` and `y.compareTo(z)` must be identical for all appropriate `z`.

Do not use direct subtraction to compute the result when overflow is possible:

```java
// Dễ sai khi a, b ở gần giới hạn int:
// return a - b;

return Integer.compare(a, b); // Tránh tràn khi so sánh int
```

The code above illustrates the body of a comparison method where `a` and `b` of type `int` are available.

### 8.2. Relationship among `compareTo`, `equals`, and ordered collections

Java **strongly recommends** that natural ordering be consistent with `equals`: `a.compareTo(b) == 0` should be equivalent to `a.equals(b)`. This is a recommendation, not a type-system constraint; some standard classes intentionally do not follow it.

A famous example is `BigDecimal`:

```java
import java.math.BigDecimal;

BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.compareTo(y) == 0); // true
System.out.println(x.equals(y));         // false
```

`BigDecimal.compareTo` compares **numeric value**, whereas `BigDecimal.equals` also considers **scale**. Because `TreeSet`/`TreeMap` determine key equality using the comparison used, two values with `compareTo == 0` can be treated as the same element/key, even though `equals` returns `false`.

```java
java.util.Set<BigDecimal> values = new java.util.TreeSet<>();
values.add(new BigDecimal("2.0"));
values.add(new BigDecimal("2.00"));
System.out.println(values.size()); // 1
```

When designing a data type with a natural ordering, define clearly **when two values are considered equal in order**; if possible, align this rule with `equals` and `hashCode`.

### 8.3. Explicit `null` handling

`compareTo(null)` normally throws `NullPointerException`. A generic algorithm with a `Comparable` bound does not automatically accept `null` elements safely. If the problem requires sorting `null` first or last, put that policy into a `Comparator`:

```java
List<Integer> ages = new java.util.ArrayList<>();
ages.add(20);
ages.add(null);
ages.add(18);

ages.sort(java.util.Comparator.nullsLast(Integer::compareTo));
System.out.println(ages); // [18, 20, null]
```

`List.sort` and `Comparator.nullsLast` have existed since Java 8. The example shows that `null`-handling policy belongs to a **specific comparison rule**, rather than arising automatically from generic type bounds.

## 9. Recursive bounds with multiple constraints and in the standard API

A type parameter can have multiple bounds using `&`. A class bound (if any) must precede interface bounds:

```java
// T vừa là Number (hoặc kiểu con), vừa so sánh được theo T.
static <T extends Number & Comparable<T>> T higherNumber(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}

Integer n = higherNumber(3, 7);
Double d = higherNumber(2.5, 1.5);
```

`Integer` and `Double` are subclasses of `Number`, and also implement `Comparable<Integer>` and `Comparable<Double>`, respectively. However, `Number` in general does **not** implement `Comparable<Number>`. Therefore, do not assume any two numeric subtypes can be naturally compared across types.

A major example in the JDK is the generic type of `Enum`:

```java
// Trích phần giới hạn kiểu mang tính minh họa:
abstract class Enum<E extends Enum<E>> implements Comparable<E> {
    // Các thành viên thực tế do JDK định nghĩa.
}
```

This illustrative declaration shows **type parameter `E` is bounded by a type `Enum<E>`**. In the JDK, enums are built on `java.lang.Enum<E extends Enum<E>>` and have a natural order following the declaration position of enum constants. Do not manually declare or directly extend class `Enum` like the abbreviated example; use Java's `enum` syntax:

```java
enum Priority { LOW, MEDIUM, HIGH }

Priority first = Priority.LOW;
Priority second = Priority.HIGH;
System.out.println(first.compareTo(second) < 0); // true
```

This is a long-standing application of the recursive bound idea: using the type system to express the relationship **“a type described by its own type”** while still checking it at compile time.

## 10. Type erasure and limitations of type checking

`<T extends Comparable<T>>` is a constraint checked by the compiler. It does not generate a separate copy of the algorithm for each comparable class. With **type erasure**, `T` is typically erased to `Comparable`, since that is `T`'s first bound in this example.

```java
static <T extends Comparable<T>> T choose(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

Conceptually, after type erasure, the relevant part of the signature can be viewed roughly as:

```java
// Minh họa ý tưởng sau erasure, không phải mã cần tự viết:
static Comparable choose(Comparable a, Comparable b) { /* ... */ }
```

The source-level `T` information is used to detect errors before running; in bytecode, the compiler can insert casts to preserve the expected return type. Thus, you cannot rely on `instanceof Comparable<String>` to check an object's generic argument at runtime:

```java
Object value = "abc";
System.out.println(value instanceof Comparable<?>); // true

// value instanceof Comparable<String> // Không hợp lệ
```

That does not reduce the value of recursive bounds: they provide an **explicit compile-time type contract**, which is precisely the purpose of generic methods.

## 11. Complete runnable example in modern Java

The following program puts both strategies in one place: finding the maximum by natural order with `Comparable<? super T>` and finding the maximum by a custom rule with `Comparator<? super T>`.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class RecursiveBoundDemo {
    public static <T extends Comparable<? super T>> T maxNatural(
            List<? extends T> items) {
        if (items.isEmpty()) {
            throw new IllegalArgumentException("Danh sách trống");
        }
        T best = Objects.requireNonNull(items.get(0));
        for (T value : items) {
            Objects.requireNonNull(value);
            if (value.compareTo(best) > 0) {
                best = value;
            }
        }
        return best;
    }

    public static <T> T maxBy(
            List<? extends T> items,
            Comparator<? super T> comparator) {
        if (items.isEmpty()) {
            throw new IllegalArgumentException("Danh sách trống");
        }
        Objects.requireNonNull(comparator);
        T best = items.get(0);
        for (T value : items) {
            if (comparator.compare(value, best) > 0) {
                best = value;
            }
        }
        return best;
    }

    record Package(String name, int weight) { }

    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình", "Chi");
        System.out.println(maxNatural(names)); // Chi

        List<Package> parcels = List.of(
                new Package("A", 4),
                new Package("B", 9),
                new Package("C", 6)
        );

        Package heaviest = maxBy(
                parcels,
                Comparator.comparingInt(Package::weight)
        );
        System.out.println(heaviest.name()); // B
    }
}
```

The example uses `record` (Java 16+) and `List.of` (Java 9+) for brevity; the content regarding `Comparable`, `Comparator`, and recursive bounds remains valid principles from Java 5 to modern Java.

Point to notice: `Package` does not implement `Comparable`, yet still works with `maxBy` because the method accepts a `Comparator`. Conversely, `String` already has a natural ordering so `maxNatural` is enough.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `<T>` and then calling `compareTo` directly | Does not compile because `T` is not guaranteed to have `compareTo`. | Use `<T extends Comparable<T>>` or pass a `Comparator`. |
| Writing `<T extends Comparable>` with a raw type | Loses type checking on the compared argument; prone to warnings and runtime errors. | Use parameterized type `Comparable<T>` or `Comparable<? super T>`. |
| Assuming `Comparable<T>` supports all subclasses of `T` | A subclass might only inherit `Comparable<Superclass>`. | Use bound `Comparable<? super T>` when flexibility is needed. |
| Using `a - b` to compare integers | Can overflow `int`, reversing the ordering. | Use `Integer.compare(a, b)` or a corresponding comparator. |
| Assuming `compareTo == 0` automatically equals `equals` | `TreeSet`/`TreeMap` may treat keys differently than expected. | Design comparison consistent with `equals` if possible; document exceptions. |
| Using one natural ordering for all business rules | Hard to change, cannot express multiple criteria. | Pass a `Comparator` into the method. |
| Ignoring empty cases and `null` | Prone to `IndexOutOfBoundsException` or `NullPointerException`. | State contract clearly, validate inputs, or use a comparator with a `null` policy. |

### Self-check questions

**1. Why is `<T extends Comparable<T>>` called a recursive bound?**

Because the parameter `T` is referenced again inside `T`'s own bound: `Comparable<T>`. This is recursion in type declaration, not a recursive function call.

**2. Why can't `static <T> T max(T a, T b)` call `a.compareTo(b)`?**

Because an unbounded `T` only guarantees operations available on `Object`; the compiler does not know `T` supports `Comparable`.

**3. Can class `Book extends Product` be used with `<T extends Comparable<T>>` if `Product implements Comparable<Product>`?**

Not when needing to infer `T = Book`, because `Book` carries `Comparable<Product>`, not `Comparable<Book>`. With `<T extends Comparable<? super T>>`, `T = Book` is valid.

**4. When users want to sort employees sometimes by age and sometimes by name, what should be used?**

Pass a `Comparator<Employee>` (or `Comparator<? super Employee>` in the API) appropriate for each case, rather than forcing a single natural ordering inside `Employee`.

**5. Why can `BigDecimal("2.0")` and `BigDecimal("2.00")` be treated as the same element by `TreeSet`?**

Because `BigDecimal.compareTo` returns `0` for two equal numeric values, even though `equals` may return `false` due to differing `scale`. `TreeSet` uses the comparison relation to determine duplicate elements.

## Key takeaways

`<T extends Comparable<T>>` expresses that type `T` can be compared with `T` itself, allowing generic algorithms to call `compareTo` safely at compile time. When subclasses inheriting comparison from a superclass must be supported, `<T extends Comparable<? super T>>` is the more flexible choice. When ordering depends on specific business scenarios, pass `Comparator<? super T>` to decouple the comparison rule from the data type. All three approaches suit building clear, type-safe, and long-term reusable Java APIs.
