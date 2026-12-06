# Comparable and Comparator Constraints in Generic Algorithms

> **Chapter:** Designing Generic APIs  
> **Module:** `JAVA_VERSION_JAVA5` — language and library foundations established in Java 5, still used in modern Java.  
> **Scope:** Designing generic algorithms that need **comparison, finding extrema, and sorting** using `Comparable`, `Comparator`, bounded type parameters, and wildcards. Examples prioritize syntax and APIs that remain practical; places using features introduced after Java 5 will be explicitly noted.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **natural ordering** (`Comparable<T>`) from **externally provided ordering** (`Comparator<T>`).
2. Read and correctly use the signature `<T extends Comparable<? super T>>` in generic algorithms.
3. Explain why `Comparator<? super T>` is more flexible and safer than `Comparator<T>` in many APIs.
4. Design methods for finding maximum/minimum values and sorting data following the PECS rule.
5. Write multi-criteria comparators using standard APIs, handle `null` values when the contract allows, and avoid integer overflow when comparing.
6. Understand the guarantees and limitations of `Collections.sort`, `List.sort`, `TreeSet`, and `TreeMap` when working with ordering.
7. Apply this knowledge to business data without relying on raw types or unchecked casts.

## 2. Why Does a Generic Algorithm Need a Comparison Contract?

A "find the maximum element" algorithm cannot inherently know which `String` is greater, which `BigDecimal` is larger, or which task has higher priority. With an unknown `T`, operators `<` and `>` cannot be used to compare two objects of type `T`:

~~~java
// Ý tưởng chưa hợp lệ:
static <T> T larger(T left, T right) {
    // return left > right ? left : right;
    return left; // Chỉ để minh họa thiếu hợp đồng so sánh.
}
~~~

For an algorithm to compare two values of type `T`, one of two sources of information is needed:

- **Values know how to compare themselves:** `T` implements an appropriate `Comparable` and provides `compareTo`.
- **The algorithm is given a comparison strategy:** it accepts an appropriate `Comparator` and calls `compare`.

This is an important design boundary: a generic algorithm should require only **the minimum capabilities the algorithm needs**.

| Question | `Comparable<T>` | `Comparator<T>` |
|---|---|---|
| Where is the rule placed? | Inside the class of the compared objects | Inside an external comparator object |
| Primary method | `int compareTo(T other)` | `int compare(T left, T right)` |
| Typical purpose | Natural or default ordering of a type | One or more orderings depending on the situation |
| Must the data class be modified? | Usually yes, since the class must implement the interface | No need to modify the data class |
| Can there be multiple independent criteria? | One `compareTo` implementation per type at a time | Many comparators can be created for the same type |
| Usage in generic APIs | `T extends Comparable<? super T>` | `Comparator<? super T>` |

Both interfaces reside in `java.lang`/`java.util`, were parameterized with generics in Java 5, and remain the foundation of collections and algorithms in modern Java.

**Comparison result convention:** a negative value means the first argument is less than the second, zero means equivalent in order, and a positive value means greater. Never assume the result can only be `-1`, `0`, or `1`.

## 3. `Comparable<T>`: Natural Ordering of a Type

### 3.1. Implementing `compareTo` Clearly

Suppose an application manages requests by identifier. If the identifier is a stable and meaningful default criterion, it can serve as the natural ordering:

~~~java
import java.util.Objects;

final class Ticket implements Comparable<Ticket> {
    private final String id;
    private final int severity;

    Ticket(String id, int severity) {
        this.id = Objects.requireNonNull(id, "id");
        this.severity = severity;
    }

    String id() {
        return id;
    }

    int severity() {
        return severity;
    }

    @Override
    public int compareTo(Ticket other) {
        Objects.requireNonNull(other, "other");
        return this.id.compareTo(other.id);
    }

    @Override
    public String toString() {
        return id + "(severity=" + severity + ")";
    }
}
~~~

Usage:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Ticket> tickets = new ArrayList<>(Arrays.asList(
        new Ticket("T-003", 5),
        new Ticket("T-001", 3),
        new Ticket("T-002", 9)
));

Collections.sort(tickets);
System.out.println(tickets);
// [T-001(severity=3), T-002(severity=9), T-003(severity=5)]
~~~

`Collections.sort(List<T>)` invokes the elements' natural ordering; for `Ticket`, that is ordering by `id`. The `severity` field has no effect because `compareTo` does not use it.

**Domain choice:** implement `Comparable<Ticket>` only if a natural ordering is meaningful and maintained consistently. If the application frequently switches between "by ID", "by severity", and "by timestamp", using `Comparator<Ticket>` for each case expresses intent better.

### 3.2. Why Call `compareTo` Instead of `==`?

`==` on two object references checks whether they are the same object instance. It neither measures ordering nor replaces `compareTo`.

~~~java
Ticket a = new Ticket("T-001", 3);
Ticket b = new Ticket("T-002", 3);

int order = a.compareTo(b); // Âm: "T-001" đứng trước "T-002".
boolean sameReference = (a == b); // false
~~~

`equals` is the contract for object-level equality. Whether `compareTo(a, b) == 0` should correspond to `a.equals(b)` is an important design decision, especially for sorted sets/maps. A later section analyzes this.

## 4. Basic Bound: `<T extends Comparable<T>>`

A generic method can call `compareTo` only if type `T` is constrained to be comparable.

~~~java
static <T extends Comparable<T>> T greater(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
~~~

How to read it:

- `<T ...>` declares a method type parameter.
- `extends Comparable<T>` requires `T` to implement the `Comparable<T>` contract.
- `left.compareTo(right)` is valid because the compiler knows `left` has a method accepting `T`.
- The return value is **a value of type `T`**, preserving the caller's contract.

~~~java
String later = greater("A", "B"); // "B"
Integer bigger = greater(12, 7); // 12
~~~

In the example above, `String` and `Integer` both have a natural ordering.

This bound is completely valid, yet it can be **too tight** when a subclass inherits comparison logic declared for its superclass. In general APIs, the following pattern is usually more appropriate:

~~~java
<T extends Comparable<? super T>>
~~~

This pattern appears widely in generic algorithms of the Java standard library and continues to be applied today.

## 5. Why Is `Comparable<? super T>` More Flexible Than `Comparable<T>`?

### 5.1. Scenario: A Subclass Inherits Ordering from Its Superclass

Look at the `Person` and `Employee` model:

~~~java
import java.util.Objects;

class Person implements Comparable<Person> {
    private final String name;

    Person(String name) {
        this.name = Objects.requireNonNull(name, "name");
    }

    String name() {
        return name;
    }

    @Override
    public int compareTo(Person other) {
        return name.compareTo(other.name);
    }

    @Override
    public String toString() {
        return name;
    }
}

final class Employee extends Person {
    Employee(String name) {
        super(name);
    }
}
~~~

`Employee` does not implement `Comparable<Employee>`. It inherits `Comparable<Person>` from `Person`. Nevertheless, an `Employee` can still be compared to another `Employee` because every `Employee` is a `Person`.

~~~java
Employee an = new Employee("An");
Employee binh = new Employee("Binh");

int result = an.compareTo(binh); // Hợp lệ: compareTo(Person).
~~~

If an algorithm required `T extends Comparable<T>` with `T = Employee`, the bound would demand that `Employee` implement `Comparable<Employee>`. That does not match the class above.

### 5.2. Using a Bound That Accepts a Supertype

~~~java
static <T extends Comparable<? super T>> T greater(
        T left,
        T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
~~~

With `T = Employee`, wildcard `? super Employee` can represent `Person`. `Employee` already supports comparison under the `Comparable<Person>` contract, so the call is valid:

~~~java
Employee chosen = greater(new Employee("An"), new Employee("Binh"));
System.out.println(chosen.name()); // Binh
~~~

The difference:

| Bound | Constraint for `T = Employee` | Accepts `Employee` from the example? |
|---|---|---|
| `T extends Comparable<T>` | Needs `Comparable<Employee>` | No |
| `T extends Comparable<? super T>` | Can use `Comparable<Employee>` or `Comparable<Person>` | Yes |

**Data-flow reasoning:** a `Comparable<Person>` can **consume** (receive for comparison) `Person` values; it also accepts `Employee` because `Employee` is a subtype of `Person`. This applies **Consumer Super** in the PECS principle.

There is no need to modify `Employee` or write a separate `compareTo(Employee)`. The generic bound accurately reflects the capability the type already has.

## 6. Reading the Bound `T extends Comparable<? super T>` Carefully

Read from left to right:

~~~java
<T extends Comparable<? super T>>
~~~

1. `T` is the element type the algorithm operates on and usually the result type as well.
2. `Comparable<X>` provides the ability to compare a value against an argument of type `X`.
3. `? super T` states that `X` can be `T` or a suitable supertype of `T`.
4. Therefore a value of type `T` can be passed to `compareTo` without breaking the contract.
5. The algorithm can still return the exact type `T`, without being forced to widen the result to the supertype.

The two positions have different roles: `T` in the **return type** needs to stay precise for the caller; the wildcard in the **argument accepted by Comparable** allows accepting a broader type.

This is a bound on **comparison capability**, not an assertion that `Comparable` is a superclass in a simple single-inheritance tree. `Comparable` is an **interface**; the `extends` keyword in generic bounds is used for interfaces as well.

### 6.1. Bounded Type Parameters Differ from Wildcards in Method Parameters

Distinguish two signatures:

~~~java
// Ràng buộc bản thân T: thuật toán có thể gọi compareTo.
static <T extends Comparable<? super T>> T maxNatural(
        Iterable<? extends T> values) {
    // ...
    throw new UnsupportedOperationException("Minh họa chữ ký");
}

// Không ràng buộc T phải Comparable:
// thứ tự được cung cấp từ bên ngoài.
static <T> T maxBy(
        Iterable<? extends T> values,
        java.util.Comparator<? super T> comparator) {
    // ...
    throw new UnsupportedOperationException("Minh họa chữ ký");
}
~~~

In the first method, `extends Comparable<? super T>` is a **bound on type variable `T`**. `Iterable<? extends T>` is a **wildcard in a parameter position**, allowing the source to provide elements of a subtype of `T`.

In the second method, `T` does not need to implement `Comparable`, because the algorithm is given an independent `Comparator`. This design is useful when the data type has multiple orderings or lies outside the application's control to modify.

## 7. Building a Generic Algorithm to Find the Maximum Value

### 7.1. Natural-Ordering Version

Below is a complete executable algorithm usable for `String`, `Integer`, `Person`, `Employee`, and other types satisfying the bound:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class GenericMaximum {
    private GenericMaximum() {
    }

    public static <T extends Comparable<? super T>> T maxNatural(
            Iterable<? extends T> values) {

        Iterator<? extends T> iterator = values.iterator();
        if (!iterator.hasNext()) {
            throw new NoSuchElementException("Nguồn dữ liệu rỗng");
        }

        T best = iterator.next();

        while (iterator.hasNext()) {
            T candidate = iterator.next();
            if (candidate.compareTo(best) > 0) {
                best = candidate;
            }
        }

        return best;
    }
}
~~~

Design points:

- `<T extends Comparable<? super T>>` allows calling `candidate.compareTo(best)` safely.
- `Iterable<? extends T>` accepts a read-only source, including element types that are subtypes of `T`.
- `T` in the return type keeps the result sufficiently specific; for example, receiving `List<Employee>` returns an `Employee`.
- There is no need to sort the entire list just to find one maximum value.
- The algorithm traverses once, using **O(n)** comparisons and **O(1)** extra memory.
- If multiple elements share the maximum value, the method keeps the one encountered first in iteration order.
- An empty source raises `NoSuchElementException`; this is a clear contract choice, similar to standard extrema-finding APIs.

The assumption here is that elements are non-`null`, comparison obeys its contract, and the `Iterable` source can be traversed normally. If the algorithm must accept `null`, design a transparent policy rather than relying on accidental behavior.

### 7.2. Testing with Different Types

~~~java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(5, 17, 2, 17);
Integer maxNumber = GenericMaximum.maxNatural(numbers);
System.out.println(maxNumber); // 17

List<String> labels = Arrays.asList("alpha", "omega", "beta");
String maxLabel = GenericMaximum.maxNatural(labels);
System.out.println(maxLabel); // omega

List<Employee> employees = Arrays.asList(
        new Employee("An"),
        new Employee("Binh"),
        new Employee("Chi")
);
Employee lastByName = GenericMaximum.maxNatural(employees);
System.out.println(lastByName.name()); // Chi
~~~

The snippet reuses `Person`/`Employee` defined earlier. Most notably, `List<Employee>` **is accepted** because `Employee` inherits `Comparable<Person>`.

## 8. `Comparator<? super T>`: Passing Ordering as a Dependency

### 8.1. An Algorithm Without Requiring `T` to Implement `Comparable`

If the data type has no natural ordering, or the problem needs comparison by a custom criterion, put a comparator into the signature:

~~~java
import java.util.Comparator;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ComparatorMaximum {
    private ComparatorMaximum() {
    }

    public static <T> T maxBy(
            Iterable<? extends T> values,
            Comparator<? super T> comparator) {

        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(comparator, "comparator");

        Iterator<? extends T> iterator = values.iterator();
        if (!iterator.hasNext()) {
            throw new NoSuchElementException("Nguồn dữ liệu rỗng");
        }

        T best = iterator.next();

        while (iterator.hasNext()) {
            T candidate = iterator.next();
            if (comparator.compare(candidate, best) > 0) {
                best = candidate;
            }
        }

        return best;
    }
}
~~~

There is **no `T extends Comparable...` bound** here. `T` can be any reference type; the requirement is **providing a comparator that can accept two `T` values**.

Why `Comparator<? super T>` instead of `Comparator<T>`?

Because a `Comparator<Person>` can accept two `Employee` objects. If an algorithm is finding the maximum `Employee` by a criterion on `Person`, it does not need to create a separate `Comparator<Employee>`.

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<Employee> team = Arrays.asList(
        new Employee("Chi"),
        new Employee("An"),
        new Employee("Binh")
);

// Comparator<Person> có thể so sánh mọi Employee.
Comparator<Person> byName =
        Comparator.comparing(Person::name);

Employee last = ComparatorMaximum.maxBy(team, byName);
System.out.println(last.name()); // Chi
~~~

`Comparator.comparing` and method references (`Person::name`) were introduced in Java 8. `Comparator<T>`, wildcards, and generic bounds have existed since Java 5; the Java 8 APIs provide a more convenient way to use that foundation.

### 8.2. Why Is This Consumer Super?

`Comparator<X>` **accepts** two `X` values to compute ordering. It is a *consumer* with respect to the values being compared:

~~~java
int compare(X left, X right);
~~~

Therefore `Comparator<? super T>` allows providing a comparator for `T` itself or for a supertype of `T`.

Similarly, `Comparable<? super T>` represents an object that can accept `T` as the `compareTo` argument. Both patterns follow the **data consumption** direction:

| API | Role | Useful Signature |
|---|---|---|
| An element with natural ordering | Compares itself against a value of a type broad enough to accept `T` | `T extends Comparable<? super T>` |
| Ordering passed from outside | Accepts two `T` values to compare | `Comparator<? super T>` |
| Element source | Produces values readable as type `T` | `Iterable<? extends T>` |

The PECS rule — **Producer Extends, Consumer Super** — applies not only to adding/removing elements in collections, but also helps design many kinds of APIs accepting functions, callbacks, and comparators.

## 9. When to Choose `Comparable`, When to Choose `Comparator`?

A practical question: **does the ordering belong to the essence of the data type, or is it specific to a single feature?**

- Choose **`Comparable<T>`** when the type has a clear, stable, widely used natural ordering. For example, `String` sorts lexicographically by character values, and `Integer` by numeric value.
- Choose **`Comparator<T>`** when there are multiple criteria (ID, name, deadline, priority), when the criterion can change by UI view, or when you cannot/do not want to modify the data class.
- Allow **both** if the type has a sensible default ordering while certain screens or algorithms need a different ordering.
- If there is no clear natural ordering, **do not force a business type to implement `Comparable` just to be able to call `Collections.sort(list)`**. An explicit comparator usually expresses intent better.

| Problem | Suggestion |
|---|---|
| Sorting a list of identifiers with an established standard order | `Comparable` or existing natural comparator |
| Sorting tickets by descending priority | `Comparator<Ticket>` |
| Sorting by priority then by ID | Chained multi-criteria comparator |
| Finding the maximum of a dataset with natural ordering | Bounded generic `<T extends Comparable<? super T>>` |
| Finding the maximum under a caller-chosen ordering | Method accepting `Comparator<? super T>` |
| Finding extrema of library objects not implementing `Comparable` | Pass a comparator |

In a public interface, avoid designing two ambiguous sources of "default" ordering. A signature taking a comparator should clearly document what ordering is applied.

## 10. Sorting with `Comparator` in Modern Java

### 10.1. Separating Data and Sorting Criteria

Suppose the `Ticket` class above has a natural ordering by ID, yet an incident triage list needs to prioritize severity:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<Ticket> queue = new ArrayList<>(Arrays.asList(
        new Ticket("T-003", 2),
        new Ticket("T-001", 9),
        new Ticket("T-002", 9),
        new Ticket("T-004", 3)
));

// Mức độ nghiêm trọng cao đứng trước.
// Nếu bằng nhau, sắp theo mã tăng dần.
Comparator<Ticket> bySeverityThenId =
        Comparator.comparingInt(Ticket::severity)
                .reversed()
                .thenComparing(Ticket::id);

queue.sort(bySeverityThenId);

System.out.println(queue);
// [T-001(severity=9), T-002(severity=9),
//  T-004(severity=3), T-003(severity=2)]
~~~

APIs to understand:

- `Comparator.comparingInt` builds a comparator from an `int` key, avoiding key boxing compared to many `Integer`-based approaches.
- `reversed()` reverses the direction of **the current comparator**.
- `thenComparing` uses the secondary criterion only when the preceding criterion returns `0`.
- `List.sort` (Java 8+) sorts the list **in place** according to the given comparator.
- `comparingInt`, `reversed`, `thenComparing`, and method references all appeared in Java 8, built atop the `Comparator<T>` interface and generics from Java 5.

**Mind the chaining order:** `comparingInt(...).reversed().thenComparing(Ticket::id)` means priority **descending** then ID **ascending**. Calling `reversed()` after chaining the entire comparator reverses the secondary criterion too.

### 10.2. `Collections.sort` Remains Valid

~~~java
java.util.Collections.sort(queue, bySeverityThenId);
~~~

`Collections.sort` is a standard API that remains useful. `List.sort` adds direct invocation on lists starting in Java 8. Both sort mutable lists in place, and their sorting methods are specified to be **stable**: elements considered equal by the comparator retain their original relative order.

To keep the input unchanged, copy first:

~~~java
List<Ticket> sorted = new ArrayList<>(queue);
sorted.sort(bySeverityThenId);
~~~

Avoid assuming every `List` allows modification. Lists that do not support updating elements may throw `UnsupportedOperationException` when asked to sort.

## 11. Standard Library Signatures Accurately Reflect Type Relationships

Representative examples:

~~~java
// Dạng chữ ký có tính minh họa, tập trung vào quan hệ kiểu:

static <T extends Comparable<? super T>> void sort(List<T> list);

static <T> void sort(
        List<T> list,
        Comparator<? super T> comparator);

// Java 8+:
void List.sort(Comparator<? super E> comparator);
~~~

How to read these three APIs:

1. **Sorting by natural order:** every element of type `T` must be comparable to another `T` through `Comparable<? super T>`.
2. **Sorting by comparator:** type `T` needs no natural order; the caller supplies `Comparator<? super T>`.
3. **Sorting directly on a list (Java 8+):** the list already fixes element type `E` and accepts a comparator for `E` or a suitable supertype.

`Collections.max` and `Collections.min` also support both natural ordering and comparator options. Some signatures in the JDK include an `Object & Comparable<? super T>` bound to maintain erasure/binary compatibility with historical APIs; the decisive part for natural comparison remains **`Comparable<? super T>`**. Therefore, if you see `Object &` in an API's Javadoc or metadata, do not misinterpret it as a business requirement to declare `Object` as a new capability.

### 11.1. Example Using Built-in Methods

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

List<Integer> numbers = Arrays.asList(4, 8, 3);

int naturalMax = Collections.max(numbers); // 8

Comparator<Number> byDoubleValue =
        (a, b) -> Double.compare(a.doubleValue(), b.doubleValue());

// Comparator<Number> có thể so sánh Integer.
int comparatorMax = Collections.max(numbers, byDoubleValue);
System.out.println(comparatorMax); // 8
~~~

Use standard functions when they already satisfy the contract: the `maxNatural`/`maxBy` methods written in this lesson primarily serve to explain **how to design signatures**.

## 12. Bounded Type Parameters with Multiple Bounds

Sometimes an algorithm needs **both comparison and another capability** of a type:

~~~java
static <T extends Number & Comparable<? super T>>
double biggerAsDouble(T left, T right) {
    T bigger = left.compareTo(right) >= 0 ? left : right;
    return bigger.doubleValue();
}
~~~

Here `T` must satisfy both conditions:

- Be a `Number` to call `doubleValue()`.
- Be comparable to compatible types via `Comparable<? super T>`.

~~~java
double result1 = biggerAsDouble(8, 3);   // 8.0
double result2 = biggerAsDouble(1.5, 2.5); // 2.5
~~~

In the intersection bound `<T extends Number & Comparable<? super T>>`, `Number` is the class bound and comes first; the remaining bound is an interface. Java does not support placing multiple independent classes as separate class bounds.

**Do not add bounds just to be "stricter".** If the algorithm only compares and never calls any `Number` method, adding a `Number` bound needlessly excludes `String`, `LocalDate`, and many other comparable types.

## 13. Comparison Contracts: Right Types Can Still Yield Wrong Algorithms

Generics prove **comparison methods can be called**. They do not prove that every call's results produce a valid ordering.

For a `Comparator<T>`, the main rules must be guaranteed:

1. **Antisymmetry of sign:** the sign of `compare(a, b)` must be the opposite of the sign of `compare(b, a)`.
2. **Transitivity:** if `a > b` and `b > c`, then `a > c`.
3. **Consistency with comparator equality:** if `compare(a, b) == 0`, then for any `c`, the signs of `compare(a, c)` and `compare(b, c)` must agree.
4. **Consistent treatment of data:** do not let fields used in comparison change during sorting or while the element resides in a sorted set/map.

In short: a comparator must produce a repeatable ordering. Random comparisons or comparisons relying on state changing during sorting can cause incorrect results or even throw exceptions.

### 13.1. Do Not Use Subtraction to Compare Arbitrary Integers

~~~java
import java.util.Comparator;

// Có rủi ro tràn số nguyên:
Comparator<Integer> risky = (a, b) -> a - b;

// Nên dùng:
Comparator<Integer> safe = Integer::compare;
~~~

For example, `Integer.MAX_VALUE` minus `-1` overflows to a negative number, yielding the wrong sign. For `long`, use `Long.compare`; for `double`, use `Double.compare` instead of subtracting and casting to `int`.

In classes with numeric keys, `Comparator.comparingInt`/`comparingLong`/`comparingDouble` also help express the exact numeric type being compared.

### 13.2. Do Not Rely on the Absolute Magnitude of Comparison Results

~~~java
int order = "apple".compareTo("pear");

// Cách dùng đúng:
if (order < 0) {
    System.out.println("apple đứng trước pear");
}
~~~

Negative/zero/positive is the contract; never depend on a method returning specifically `-1` or `1`.

### 13.3. Handle `null` Intentionally

Many natural orderings do not accept `null` elements. If business rules allow `null` in a list, define its ordering:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<String> names = new ArrayList<>(
        Arrays.asList("Binh", null, "An")
);

Comparator<String> nullsLast =
        Comparator.nullsLast(Comparator.naturalOrder());

names.sort(nullsLast);
System.out.println(names); // [An, Binh, null]
~~~

`Comparator.nullsLast` and `Comparator.naturalOrder` were introduced in Java 8. They remain helpful because they express `null` rules explicitly.

If `null` is undesired, it is better to validate input data and reject `null` per the API contract rather than arbitrarily assigning an order to it.

## 14. Relationship Between `compareTo`/`compare` and `equals`

Two objects can be ranked **equal by a comparator's sorting criteria** yet still be **unequal according to `equals`**.

Example:

~~~java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.compareTo(b)); // 0
System.out.println(a.equals(b));    // false
~~~

`BigDecimal.compareTo` compares by **numeric value**; `equals` also considers scale. This is intentional and is a clear example of natural ordering not being strictly consistent with `equals`.

### 14.1. Why Does This Affect `TreeSet` and `TreeMap`?

~~~java
import java.math.BigDecimal;
import java.util.Set;
import java.util.TreeSet;

Set<BigDecimal> amounts = new TreeSet<>();
amounts.add(new BigDecimal("2.0"));
amounts.add(new BigDecimal("2.00"));

System.out.println(amounts.size()); // 1
~~~

`TreeSet` uses `compareTo` or the provided comparator to decide whether two elements are **duplicates in ordering**. When comparison returns `0`, `TreeSet` treats the two elements as equivalent for set membership, even when `equals` returns `false`.

This also applies to `TreeMap` when determining key equivalence. Thus, when using a comparator in a sorted set/map:

- Choose criteria that truly match the domain concept of **unique key** or **unique element**.
- If objects sharing the primary criterion must remain distinct, add a secondary key as a *tie-breaker*.
- If the comparator is inconsistent with `equals`, understand the consequences for set and map operations.

### 14.2. Adding a Secondary Criterion to Avoid Accidentally Merging Elements

~~~java
import java.util.Comparator;
import java.util.TreeSet;

// Hai ticket cùng severity nhưng khác mã phải vẫn là hai ticket.
Comparator<Ticket> bySeverityThenId =
        Comparator.comparingInt(Ticket::severity)
                .thenComparing(Ticket::id);

TreeSet<Ticket> tickets = new TreeSet<>(bySeverityThenId);

tickets.add(new Ticket("T-1", 9));
tickets.add(new Ticket("T-2", 9));

System.out.println(tickets.size()); // 2
~~~

Here, `thenComparing(Ticket::id)` allows two tickets with the same severity to be distinguished by ID. However, if two tickets share both `severity` and `id`, the comparator still considers them equivalent. That may be right or wrong depending on the system's identity rules. Comparator design must stem from the equality/uniqueness semantics the application requires.

## 15. When Sorting by Non-Primitive Values

`Comparator.comparing` builds a comparator from a naturally comparable key:

~~~java
Comparator<Ticket> byId =
        Comparator.comparing(Ticket::id);
~~~

Conceptually, the essential signature of this factory is:

~~~java
// Diễn giải rút gọn chữ ký generic của Comparator.comparing:
<T, U extends Comparable<? super U>> Comparator<T> comparing(
        java.util.function.Function<? super T, ? extends U> keyExtractor)
~~~

This means:

- `T` is the original object type (here `Ticket`).
- `U` is the extracted key type (here `String`).
- `U` must be self-comparable via `Comparable<? super U>`.
- `Function<? super T, ? extends U>` accepts a `T` or subtype and returns a key readable as `U`.

If the key has no natural ordering or needs a custom policy, `Comparator.comparing(keyExtractor, keyComparator)` allows passing a key comparator:

~~~java
import java.util.Comparator;

// id có thể null theo giả định của ví dụ này:
Comparator<Ticket> byNullableId =
        Comparator.comparing(
                Ticket::id,
                Comparator.nullsFirst(Comparator.naturalOrder())
        );
~~~

The `Ticket` class defined in this lesson rejects `id == null`, so the second example illustrates **how to design a comparator** when another data model permits null keys. For the current `Ticket`, `Comparator.comparing(Ticket::id)` is sufficient.

### 15.1. Choosing an Ordering Suitable for Real Data

`String.compareTo` compares lexicographically based on character code units, not necessarily matching a user's natural language sorting expectations. If an application displays Vietnamese names or categories by locale rules, consider `java.text.Collator` or a clearly defined collation solution.

Short example:

~~~java
import java.text.Collator;
import java.util.Comparator;
import java.util.Locale;

Collator vietnamese = Collator.getInstance(new Locale("vi", "VN"));

Comparator<String> byVietnameseCollation =
        vietnamese::compare;
~~~

`Collator` is a Java API that remains useful; when applying it, test collation rules, diacritics, case sensitivity, and environment versions because comparison results can depend on locale data. Do not share a mutable `Collator` instance across threads if configuration changes concurrently without proper synchronization.

## 16. Designing APIs Accepting Source and Comparator

A good library API generally **does not force callers to copy data or lose result types** when the algorithm only needs to read.

Consider the signature:

~~~java
static <T> T maxBy(
        Iterable<? extends T> values,
        Comparator<? super T> order)
~~~

Each part has a purpose:

| Component | Role | Effect |
|---|---|---|
| `<T>` | Logical element type of the algorithm | Links source, comparator, and result |
| `Iterable<? extends T>` | Producer | Accepts data of `T` or a subtype |
| `Comparator<? super T>` | Consumer | Accepts a comparator that can receive `T` |
| `T` in return type | Result | Preserves concrete type for caller |

In particular, `Iterable` is a relatively small interface: if the algorithm only needs sequential traversal, accepting `Iterable` instead of `List` or `ArrayList` avoids tying the API to an unnecessary data structure.

**Pragmatic exception:** if the algorithm needs indexed access, fast size lookup, or specialized operations, choose `List` or `Collection` as appropriate. You do not always have to choose the smallest interface in every scenario, rather the interface that accurately describes the required operations.

## 17. Extended Example: Getting the Top K Largest Elements by Comparator

When wanting the `k` largest elements without sorting the entire dataset, `PriorityQueue<T>` can be used. This API has existed since Java 5 and remains useful.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public final class TopK {
    private TopK() {
    }

    // order: comparator theo thứ tự tăng dần (nhỏ -> lớn).
    public static <T> List<T> largest(
            Iterable<? extends T> source,
            int k,
            Comparator<? super T> order) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(order, "order");

        if (k < 0) {
            throw new IllegalArgumentException("k phải không âm");
        }
        if (k == 0) {
            return new ArrayList<>();
        }

        PriorityQueue<T> minHeap = new PriorityQueue<>(k, order);

        for (T value : source) {
            Objects.requireNonNull(value, "Phần tử không được null");

            if (minHeap.size() < k) {
                minHeap.offer(value);
            } else if (order.compare(value, minHeap.peek()) > 0) {
                minHeap.poll();
                minHeap.offer(value);
            }
        }

        List<T> result = new ArrayList<>(minHeap);
        result.sort(order.reversed()); // Java 8+
        return result;
    }
}
~~~

Using with `Ticket`:

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<Ticket> tickets = Arrays.asList(
        new Ticket("T-01", 8),
        new Ticket("T-02", 2),
        new Ticket("T-03", 9),
        new Ticket("T-04", 5)
);

Comparator<Ticket> severityThenId =
        Comparator.comparingInt(Ticket::severity)
                .thenComparing(Ticket::id);

List<Ticket> top2 = TopK.largest(tickets, 2, severityThenId);
System.out.println(top2);
// [T-03(severity=9), T-01(severity=8)]
~~~

Explanation:

1. `minHeap` retains at most the `k` best values seen so far, with the **smallest element in the group** at the head.
2. When a new element is greater than the heap head, the current smallest element is replaced.
3. After traversing the source, the heap holds at most the `k` largest values under the comparator.
4. `new ArrayList<>(minHeap)` does not guarantee order on its own; `result.sort(order.reversed())` puts the result in descending order.
5. The signature `Iterable<? extends T>` and `Comparator<? super T>` enables using a subtype source with a supertype comparator.

**Complexity:** given `n` elements, heap operations take roughly **O(n log k)**, plus **O(k log k)** to sort the result and **O(k)** extra memory when `k` does not exceed the element count; if `k > n`, the actual heap size is only `n`. The `k = 0` case is handled separately.

**Tie policy:** if the comparator returns `0` for multiple elements, the algorithm does not guarantee selecting or preserving original order among equivalent elements. If business rules require deterministic results, add a secondary criterion such as a unique ID.

**Caution with data:** this version disallows `null`. It assumes the comparator is stable, compatible with every element, and that no state mutations altering order occur during traversal.

## 18. Avoid Confusing "Ordering" with "Thread Safety"

`Comparable` and `Comparator` only describe **how to compare**. They do not guarantee:

- That `List.sort` is safe when multiple threads modify the list concurrently.
- That `TreeSet`/`TreeMap` are inherently thread-safe.
- That a comparator can be used concurrently if it depends on unsynchronized mutable state.
- That an element in a sorted set keeps a valid position after a field participating in comparison changes.

For example, if `Ticket.severity` can change after the ticket has been inserted into a `TreeSet` ordered by severity, the tree structure may no longer reflect the element's true order. Prefer immutable data for sorted keys, or manage remove–update–reinsert steps according to the collection contract.

If implementing parallel algorithms with `ExecutorService`/`Future`, separately resolve data ownership, synchronization, and exception handling. The Java Memory Model and concurrent libraries still govern correctness under concurrent state access; generic bounds do not replace those mechanisms.

## 19. Common Design Mistakes

### 19.1. Requiring Too Much from `T`

~~~java
// Quá hẹp khi không có nhu cầu Number:
static <T extends Number & Comparable<? super T>> T select(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}

// Rõ hơn cho thuật toán chỉ so sánh:
static <T extends Comparable<? super T>> T selectNatural(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
~~~

Adding `Number` excludes types with natural ordering like `String` without benefiting the algorithm.

### 19.2. Forcing `Comparable<T>` Instead of `Comparable<? super T>`

Unless there is a reason to require the exact type in `Comparable`, use `<? super T>` to support subtypes inheriting ordering from a supertype. This is a sound practice for long-lived APIs and general-purpose libraries.

### 19.3. Accepting Only `Comparator<T>`

~~~java
// Ít linh hoạt:
static <T> void sortCopy(List<T> values, Comparator<T> comparator) {
    // ...
}

// Linh hoạt hơn nếu comparator có thể so sánh T:
static <T> void sortCopyFlexible(
        List<T> values,
        Comparator<? super T> comparator) {
    // ...
}
~~~

The second method can accept `Comparator<Person>` when the list holds `Employee`. This is a significant API choice, not merely a syntactic improvement.

### 19.4. Mixing Natural Ordering and Custom Ordering Without Saying So

A method named `findHighestPriority` should indicate **how priority is defined**. Without a clear natural ordering, accept `Comparator<? super T>` or use a domain-specific comparator. Avoid having a type implement `compareTo` by ID when callers assume it compares by severity.

### 19.5. Comparator Missing a Tie-Breaker Rule

If using only `severity` as the comparator for `TreeSet<Ticket>`, two tickets with the same severity may be treated as the same element. If that violates business rules, add ID as a secondary criterion.

### 19.6. Using Subtraction or Sacrificing Type Safety

Never write `return a.priority() - b.priority();` for arbitrary `int`s due to overflow. Never use raw `Comparable` or unchecked casts to bypass bound errors. Choose the right comparator, bounds, and API types.

### 19.7. Mutating Comparison Fields After Insertion into a Sorted Collection

An element may be updated in an application, yet mutating fields affecting comparison while the element remains in a `TreeSet` or `TreeMap` breaks the structure's positional invariants. Consider immutable keys or updating through proper remove/add operations.

## 20. Signature Selection Table for Generic Algorithms

| Goal | Suggested Signature | Reason |
|---|---|---|
| Find extremum by natural order | `<T extends Comparable<? super T>> T maxNatural(Iterable<? extends T>)` | Accepts only genuinely comparable types |
| Find extremum by caller-chosen criteria | `<T> T maxBy(Iterable<? extends T>, Comparator<? super T>)` | Does not require `T` to implement `Comparable` |
| Sort in place | `<T> void sort(List<T>, Comparator<? super T>)` | Comparator is a consumer of `T` |
| Create sorted copy | `<T> List<T> sortedCopy(Collection<? extends T>, Comparator<? super T>)` | Source only supplies, comparator only compares |
| Get top K | `<T> List<T> topK(Iterable<? extends T>, int, Comparator<? super T>)` | Uses heap and external comparison rule |
| Process only naturally ordered numeric types | `<T extends Number & Comparable<? super T>>` | Needs both arithmetic and comparison capabilities |
| Build comparator from natural key | `Comparator.comparing(Function<? super T, ? extends U>)`, with `U extends Comparable<? super U>` | Constrains key type to be comparable |
| Reuse existing supertype comparator | `Comparator<? super Child>` | Accepts `Comparator<Parent>` |

The signature is only part of the contract. A good API also documents handling of empty sources, `null`, ties, mutable data, ordering direction, comparator errors, and whether input is modified.

## 21. Applied Exercises

### Exercise 1 — Reading Bounds

Given:

~~~java
static <T extends Comparable<? super T>> T maximum(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
~~~

Explain the role of each `T`, `Comparable`, and `? super T`. Why does `? super T` allow the method to accept a subclass that inherits `Comparable` from its superclass?

### Exercise 2 — Natural Ordering of a Subclass

Create `BaseRecord implements Comparable<BaseRecord>` comparing by an immutable key. Create `AuditRecord extends BaseRecord`. Test `List<AuditRecord>` with `Collections.sort` and the `maxNatural` algorithm. Try changing the bound to `<T extends Comparable<T>>` and explain why the subclass no longer satisfies it.

### Exercise 3 — Multi-Criteria Comparator

Create a `Job` class holding `String` ID, `int` priority, and `int` retryCount. Sort:

1. Priority descending.
2. On tie, retry count ascending.
3. On remaining tie, ID ascending.

Use `Comparator.comparingInt`, `reversed`, and `thenComparing`. Verify that reversing the entire final comparator differs from reversing only the priority criterion.

### Exercise 4 — Supertype Comparator

Create a `Comparator<Person>` comparing by name and pass it to `maxBy` with `List<Employee>`. Re-read the signature `Comparator<? super T>` and explain why the call is accepted.

### Exercise 5 — Handling `null`

Sort a `List<String>` containing both `null` and regular values in ascending order, with `null` last. Explain why `Comparator.naturalOrder()` alone is insufficient if the data includes `null`.

### Exercise 6 — Sorted Set and Equality

Use `TreeSet<BigDecimal>` to add `new BigDecimal("2.0")` and `new BigDecimal("2.00")`. Explain why only one element remains, even though `equals` on the two objects is `false`. Relate this to key design in `TreeMap`.

### Exercise 7 — Top K

Use `TopK.largest` to find the three tickets with highest severity. Add an ID criterion so results are deterministic when severities tie. Estimate the complexity if the source has one million elements and only three results are needed.

### Exercise 8 — Designing an API Contract

Write two methods:

~~~java
static <T extends Comparable<? super T>> T minNatural(
        Iterable<? extends T> source) {
    throw new UnsupportedOperationException("Hãy tự cài đặt");
}

static <T> T minBy(
        Iterable<? extends T> source,
        java.util.Comparator<? super T> order) {
    throw new UnsupportedOperationException("Hãy tự cài đặt");
}
~~~

Implement single-pass traversal without modifying the source. Decide the policy for empty sources and `null` elements, then document it in the methods' usage docs.

## 22. Self-Check Questions

1. How do `Comparable<T>` and `Comparator<T>` differ in where the rule lives and how many orderings can be expressed?
2. Why can `T extends Comparable<T>` exclude a subclass inheriting `Comparable<Parent>`?
3. In `T extends Comparable<? super T>`, does the `super` wildcard serve a producer or consumer role?
4. Why can `Comparator<Person>` be passed where `Comparator<? super Employee>` is expected?
5. When should you use a `max` variant taking a comparator instead of requiring `Comparable`?
6. Is `Comparator.compare(a, b)` returning `-7` valid? What determines the order?
7. Why can `return a - b` be a buggy comparator implementation?
8. How do `Collections.sort` and `List.sort` affect the original data?
9. When `compare(a, b) == 0` but `!a.equals(b)`, how does `TreeSet` treat the two elements?
10. Why can mutating a key's ordering field inside a `TreeMap` cause unintended behavior?
11. What do bounded type parameters verify, and what must programmers still ensure at runtime?
12. With millions of elements when only a small top K is needed, when is `PriorityQueue` better than sorting everything?

## 23. Key Takeaways

Three signatures to master when designing ordered generic algorithms:

~~~java
// Kiểu T có thứ tự tự nhiên:
<T extends Comparable<? super T>>

// Thuật toán được truyền thứ tự, không cần natural ordering:
Comparator<? super T>

// Nguồn dữ liệu chỉ cung cấp phần tử kiểu T hoặc subtype:
Iterable<? extends T>
~~~

`Comparable` places ordering inside the data type; `Comparator` separates ordering from data so callers can vary criteria. `? super T` in both comparison contracts widens acceptance of subclasses because `comparator`/`compareTo` **receives** arguments of type `T`. `? extends T` on the source lets the algorithm **read** subtypes without losing the result type.

In modern Java, standard algorithms like `Collections.sort`/`max`, `List.sort`, `Comparator.comparing`, `PriorityQueue`, and sorted collections still rely on these principles. Use the minimal necessary bounds, pick criteria suited to the domain, and keep comparison contracts consistent so code is both general and correct.
