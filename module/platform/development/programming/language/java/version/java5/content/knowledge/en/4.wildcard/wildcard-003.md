# Lower-Bounded Wildcards with ? super T

## Learning Objectives

In Java generics, `? super T` is a **lower-bounded wildcard** (*lower-bounded wildcard*). This syntax appeared in Java 5 and continues to be widely used in modern Java, especially in the Collections API, `Comparator`, and `Consumer`.

After this lesson, you will be able to:

- Explain accurately the meaning of `List<? super T>` and its relationship with generic **invariance** (*invariance*).
- Know **which value types can be added** to a collection using `? super T` and **which type can be safely read** from it.
- Apply the **PECS** (*Producer Extends, Consumer Super*) rule to design methods accepting sources and destinations.
- Read generic signatures in `Collections.copy`, `Comparator<? super T>`, and `Consumer<? super T>`.
- Avoid common mistakes related to misunderstanding "super", trying to cast read data, or writing overly strict APIs.

**Scope:** This lesson belongs to the **Wildcard** chapter of the **Java 5 in Modern Java** module. The examples only use knowledge that remains valid in Java today. When an example uses an API or syntax introduced after Java 5, the lesson explicitly notes the version milestone.

## 1. What Does `? super T` Mean?

Given the type hierarchy:

```text
Object
  └── Number
        ├── Integer
        ├── Double
        └── Long
```

When declaring:

```java
List<? super Integer> destination;
```

read it as: "`destination` is a `List` whose **actual element type is `Integer` or a supertype of `Integer`**".

More precisely, the compiler does not yet know what the real type argument is; calling that unknown type `U`, we only know that **`Integer` is a subtype of `U`** (`Integer <: U`). Valid types include `Integer`, `Number`, `Object`, and other suitable supertypes/interfaces.

For example:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> integerList = new ArrayList<>();
List<Number> numberList = new ArrayList<>();
List<Object> objectList = new ArrayList<>();

List<? super Integer> destination;

destination = integerList;  // Hợp lệ
destination = numberList;   // Hợp lệ
destination = objectList;   // Hợp lệ

// List<Double> doubleList = new ArrayList<>();
// destination = doubleList; // Lỗi biên dịch: Double không phải kiểu cha của Integer
```

**Important point:** the `super` keyword describes the relationship of the **type argument** inside `List<...>`, not turning `List<Integer>` into a subclass of `List<Number>`.

These are two completely different concepts:

```java
List<Number> numbers = new ArrayList<>();
List<Integer> integers = new ArrayList<>();

// numbers = integers; // Không hợp lệ: Java generics là invariant

List<? super Integer> sink = numbers; // Hợp lệ
sink = integers;                      // Cũng hợp lệ
```

Java forbids directly assigning `List<Integer>` to `List<Number>`, because doing so would allow adding a `Double` to a list that actually holds only `Integer`. Wildcards address the need to **use a list according to a bounded type relationship**, while keeping compile-time type checking.

### What does the "lower bound" bound here?

With `List<? super Integer>`, **`Integer` is the lower bound of the unknown type argument**. That **does not mean** every element currently inside the list is an `Integer`.

For example, a `List<Number>` can contain both `Double` and `Integer`. If referenced through `List<? super Integer>`, the `Double` elements still exist and can still be read out.

## 2. The Most Important Rule: `T` Can Be Added, Reads Are Only Guaranteed to Be `Object`

Consider the example:

```java
import java.util.ArrayList;
import java.util.List;

List<Number> actualList = new ArrayList<>();
actualList.add(3.14); // Double

List<? super Integer> values = actualList;

values.add(10);                 // Đúng: int được boxing thành Integer
values.add(Integer.valueOf(20)); // Đúng
values.add(null);               // Đúng: null được phép với kiểu tham chiếu

// values.add(2.5);             // Sai: Double không phải Integer
// values.add(new Object());    // Sai: không biết List thực sự có phải List<Object> không

Object first = values.get(0);  // Đúng: first là Double được nhìn như Object
// Integer value = values.get(0); // Sai: compiler chỉ đảm bảo kiểu Object
```

Rules table for `List<? super Integer>`:

| Operation | Valid? | Why? |
| --- | --- | --- |
| `add(Integer.valueOf(5))` | Yes | Every possible element type can accept an `Integer` |
| `add(5)` | Yes | Autoboxing `int` to `Integer` |
| `add(null)` | Yes | `null` is assignable to reference types; assumes the collection has no specific rule forbidding `null` |
| `add(Double.valueOf(2.5))` | No | The actual list might be `List<Integer>` |
| `add(new Object())` | No | The actual list might be `List<Integer>` or `List<Number>` |
| `Object x = get(0)` | Yes | Every Java reference type is a subtype of `Object` |
| `Integer x = get(0)` | No | The list might hold `Number` or `Object` values other than `Integer` |
| `size()`, `clear()`, `contains(...)` | Yes | Does not require knowing the exact element type |

**Write rule:** you can write a value of type `T` or a **subtype of `T`**, because every actual element type accepted by the wildcard is a supertype of `T`.

**Read rule:** reads are only guaranteed to be `Object` (aside from information provided by runtime checks or other APIs). Even if you just added an `Integer`, the `get(index)` method still has compile-time type `Object` through a `List<? super Integer>` reference.

### Trying with `Number` to see allowed subtypes

```java
List<? super Number> results = new ArrayList<Object>();

results.add(Integer.valueOf(1)); // Integer extends Number
results.add(Double.valueOf(2.5)); // Double extends Number
results.add(Long.valueOf(9));     // Long extends Number
results.add(null);                // null

Object item = results.get(0);
// Number n = results.get(0); // Vẫn không hợp lệ
```

This case proves the general interpretation: `? super Number` allows **writing `Number` and subclasses of `Number`**. However, elements cannot be read out as `Number`, because the actual type argument could very well be `Object`.

**Library note:** Java's type checker allows `add(null)` in the expression above, but a concrete `Collection` implementation may forbid `null` via its runtime contract. Wildcards do not change that rule.

## 3. Why Did Java Design It This Way?

Suppose a method needs to add integer codes to a collection supplied by the caller. The caller might want to store them as `List<Integer>`, `List<Number>`, or `List<Object>`.

Overly strict signature:

```java
static void addDefaults(List<Integer> target) {
    target.add(10);
    target.add(20);
}
```

This only accepts `List<Integer>`; `List<Number>`, despite being able to store integer values, is rejected:

```java
List<Number> metrics = new ArrayList<>();
// addDefaults(metrics); // Lỗi: List<Number> không phải List<Integer>
```

Flexible yet still type-safe signature:

```java
static void addDefaults(List<? super Integer> target) {
    target.add(10);
    target.add(20);
}
```

Callers can now pass:

```java
List<Integer> integers = new ArrayList<>();
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

addDefaults(integers);
addDefaults(numbers);
addDefaults(objects);
```

The method **only needs permission to write `Integer` values**, so there is no need to require the list to have the exact type argument `Integer`.

That is the meaning of `Consumer Super`: a **data-receiving destination** of type `T` can use a container accepting `T` itself or a broader type.

## 4. Comparing `? super T`, `? extends T`, and `?`

The three wildcard forms carry different **usage contracts**:

| Parameter Type | Assignable From | Write Non-`null` Value | Read With Guaranteed Type |
| --- | --- | --- | --- |
| `List<? super Integer>` | `List<Integer>`, `List<Number>`, `List<Object>`, … | `Integer` (or its subtype) | `Object` |
| `List<? extends Number>` | `List<Integer>`, `List<Double>`, `List<Number>`, … | Cannot arbitrarily add a `Number` | `Number` |
| `List<?>` | `List<String>`, `List<Integer>`, … | Cannot arbitrarily add a non-`null` element | `Object` |
| `List<Number>` | Only values whose type is compatible with `List<Number>` | `Number` and subtypes | `Number` |

In the table, "cannot write" means **no non-`null` value is guaranteed to be accepted based solely on the wildcard type**. Operations like `clear()` can still be used.

Example on the **data-reading** side:

```java
static double sum(List<? extends Number> source) {
    double total = 0;
    for (Number number : source) {
        total += number.doubleValue();
    }
    return total;
}
```

Example on the **data-writing** side:

```java
static void seed(List<? super Number> target) {
    target.add(1);   // Integer
    target.add(2.5); // Double
}
```

When an API only reads from a source, `? extends T` is usually appropriate; when only writing values of type `T` into a destination, `? super T` is usually appropriate. For APIs that both read and write with an exact type, analyze the type relationships carefully before choosing a wildcard.

## 5. The PECS Rule: Producer Extends, Consumer Super

PECS is a mnemonic for the relationship between a parameter's type and its role:

- **Producer extends:** the parameter **supplies** elements for the function to read → `? extends T`.
- **Consumer super:** the parameter **receives** elements written by the function → `? super T`.

Let's design a method that copies **by appending** elements from one collection to another:

```java
import java.util.List;

public static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

In this method:

1. `source` can be a list of `T` elements or subtypes of `T`.
2. `destination` can accept `T`, because its element type is `T` or a supertype of `T`.
3. `<T>` is the **method type parameter**, linking reading capability from the source with writing capability to the destination.
4. There is no unchecked cast (*unchecked cast*) and no raw type.

How to call it:

```java
List<Integer> source = java.util.Arrays.asList(1, 2, 3);
List<Number> destination = new java.util.ArrayList<>();

appendAll(source, destination);
System.out.println(destination); // [1, 2, 3]
```

If both parameters were declared as `List<T>`, the compiler would not directly accept `List<Integer>` as the source alongside `List<Number>` as the destination, because there is no single `T` satisfying both under invariant generics. The two wildcards here accurately express **both directions of data flow**.

### Another case: copying to a list of `Object`

```java
List<Double> temperatures = java.util.Arrays.asList(25.5, 26.0);
List<Object> auditLog = new java.util.ArrayList<>();

appendAll(temperatures, auditLog);
System.out.println(auditLog); // [25.5, 26.0]
```

Because `Object` is a supertype of `Double`, `List<Object>` can receive the values provided by `List<Double>`.

**A practical limitation:** The `appendAll` method above **appends to the end of the list**, rather than replacing existing elements. It also assumes `destination` allows adding elements; a fixed-size or immutable collection may throw an exception at runtime even when the generic types are valid.

## 6. `? super T` in the Java Standard API

Lower-bounded wildcards appear directly in many standard APIs still used today.

### 6.1. `Collections.copy`

The method signature:

```java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
```

The source `src` **supplies** elements; the destination `dest` **receives** elements. Both are described according to PECS.

Example:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> source = Arrays.asList(5, 6, 7);
List<Number> destination =
        new ArrayList<Number>(Arrays.<Number>asList(0, 0, 0));

Collections.copy(destination, source);
System.out.println(destination); // [5, 6, 7]
```

**Distinguishing from `appendAll`:** `Collections.copy` **replaces elements by position** in the destination list, and the destination must have **at least** as many elements as the source list; otherwise, the method throws `IndexOutOfBoundsException`. It does not automatically grow an empty list. This is a limitation of the **API contract**, independent of the validity of `? super T`.

### 6.2. `Collections.addAll`

Another example is the method:

```java
public static <T> boolean addAll(
        Collection<? super T> c,
        T... elements)
```

Example:

```java
List<Number> metrics = new java.util.ArrayList<>();
java.util.Collections.addAll(metrics, 1, 2, 3);

System.out.println(metrics); // [1, 2, 3]
```

`Collection<? super T>` allows the destination collection to have a broader element type than the elements being added. Varargs `T...` is also a feature from Java 5; when designing **your own generic varargs API**, watch out for warnings related to type erasure and heap pollution.

### 6.3. `Comparator<? super T>`

Since Java 8, `List.sort` accepts a comparator with the signature:

```java
void sort(Comparator<? super E> c)
```

That means: if a list holds `String`, the comparator can process `String` **or a supertype of `String`**.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

Comparator<CharSequence> byLength =
        Comparator.comparingInt(CharSequence::length);

List<String> words = new ArrayList<>(Arrays.asList("three", "a", "two"));
words.sort(byLength);

System.out.println(words); // [a, two, three]
```

`String` implements `CharSequence`, so `Comparator<CharSequence>` can accept `String` elements for comparison. This is a practical case of a **consumer**: the comparator *consumes* two passed-in objects to compare them, rather than producing objects of type `String`.

### 6.4. `Consumer<? super T>`

Since Java 8, the `Iterable<T>` interface has the method `forEach(Consumer<? super T> action)`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

List<String> languages = Arrays.asList("Java", "Kotlin");
Consumer<Object> printer = System.out::println;

languages.forEach(printer); // Java, Kotlin (mỗi giá trị một dòng)
```

`Consumer<Object>` can handle any `String` because `String` is a subtype of `Object`. A `Consumer<String>` is also valid. This is a **wildcard at the type argument position of a function parameter**, following the same principle as `List<? super Integer>`.

APIs from Java 8 onward illustrate how the wildcard mechanism introduced in Java 5 continues to be a foundation for modern APIs.

## 7. Complete Self-Runnable Example and Predicting Output

The following example intentionally uses APIs that still apply today. The file is named `LowerBoundWildcardDemo.java`; it can be compiled with JDK 17 or a newer version supporting `--release 17`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class LowerBoundWildcardDemo {

    static void addDefaults(List<? super Integer> destination) {
        destination.add(10);
        destination.add(20);
    }

    static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {
        for (T item : source) {
            destination.add(item);
        }
    }

    static void showValues(List<? super Integer> values) {
        for (Object value : values) {
            System.out.println(value);
        }
    }

    public static void main(String[] args) {
        List<Number> numbers = new ArrayList<>();
        numbers.add(1.5);              // Double

        addDefaults(numbers);          // Thêm Integer vào List<Number>
        appendAll(Arrays.asList(30, 40), numbers);

        List<Object> audit = new ArrayList<>();
        appendAll(numbers, audit);     // List<Number> -> List<Object>

        List<? super Integer> view = numbers;
        Object first = view.get(0);    // Kiểu đảm bảo là Object

        System.out.println("Numbers: " + numbers);
        System.out.println("Audit: " + audit);
        System.out.println("First: " + first.getClass().getSimpleName());

        // showValues(view);           // Có thể in lần lượt từng phần tử
    }
}
```

Run:

```sh
javac --release 17 -Xlint:unchecked,rawtypes LowerBoundWildcardDemo.java
java LowerBoundWildcardDemo
```

Expected output:

```text
Numbers: [1.5, 10, 20, 30, 40]
Audit: [1.5, 10, 20, 30, 40]
First: Double
```

Explanation:

- `numbers` has the actual type `List<Number>`, so it can hold both `Double` and `Integer`.
- `addDefaults(numbers)` is valid because `List<Number>` satisfies `List<? super Integer>`.
- `appendAll(Arrays.asList(30, 40), numbers)` reads `Integer` values from the source and writes them to a list accepting `Number`.
- `appendAll(numbers, audit)` further writes the `Number`s into `List<Object>`.
- `view.get(0)` only guarantees the compile-time type `Object`. The actual first element is a `Double`, so `getSimpleName()` prints `Double`.

The examples use the `diamond operator` (`new ArrayList<>()`), which has existed since **Java 7**. Generics, bounded wildcards, enhanced for, and autoboxing have existed since **Java 5**.

## 8. Easy-to-Confuse Cases

### 8.1. "`? super Integer` only contains `Integer`"

False. The reference type `List<? super Integer>` **allows adding `Integer`**, but if the actual list is `List<Number>`, it can certainly already contain `Double`:

```java
List<Number> numbers = new ArrayList<>();
numbers.add(2.5);

List<? super Integer> sink = numbers;
sink.add(10);

Object first = sink.get(0); // Double, không phải Integer
```

If you write `Integer first = (Integer) sink.get(0);`, the code **compiles** but will throw `ClassCastException` at runtime on the `Double` element. Casting does not alter the wildcard's contract.

### 8.2. "`List<? super T>` reads out `T` because `T` is the lower bound"

False. The lower bound determines **the type of values that can be written**, not guaranteeing the exact stored type. If you need to read directly as `T`, use `List<T>` or a `List<? extends T>` source according to the purpose.

### 8.3. "If the real list is `List<Number>`, a `List<? super Integer>` variable can add `Double`"

False according to the variable's declared type:

```java
List<Number> actual = new ArrayList<>();
List<? super Integer> sink = actual;

actual.add(2.5);  // Hợp lệ qua List<Number>
// sink.add(2.5);  // Lỗi biên dịch qua List<? super Integer>
```

Both variables point to **the same object**, but the compiler only considers the type information of the expression being used. This prevents a method that is only granted permission to write `Integer` from accidentally writing a broader type.

### 8.4. "Every `List<?>` is a `List<Object>`"

False. `List<?>` can refer to `List<String>`, `List<Integer>`, etc. Elements read out can be assigned to `Object`, but that **does not** mean the list's type argument is `Object`.

```java
List<String> strings = new ArrayList<>();
List<?> unknown = strings;

// List<Object> objects = strings; // Không hợp lệ
Object item = unknown.isEmpty() ? null : unknown.get(0); // Hợp lệ
```

### 8.5. "`? super T` is a way to declare a type parameter"

False. A wildcard is a **type argument at the use site of a generic type**, not the name of a declared type parameter:

```java
// Không hợp lệ:
// class Box<? super Number> { }
// <T super Number> void f(T input) { }
```

The right way when wanting a generic class with an **upper bound**:

```java
class NumericBox<T extends Number> {
    private final T value;

    NumericBox(T value) {
        this.value = value;
    }

    T value() {
        return value;
    }
}
```

Meanwhile, `? super Number` only appears at a position expecting *a type argument*, such as `List<? super Number>` or `Consumer<? super Number>`. Java does not provide syntax to declare a **lower bound on a type variable** corresponding to `<T super Number>`.

### 8.6. "Two `List<? super Integer>` instances can copy any element between each other"

Not necessarily. See the example:

```java
static void transferFirst(
        List<? super Integer> source,
        List<? super Integer> destination) {

    // destination.add(source.get(0)); // Lỗi biên dịch
}
```

Because `source.get(0)` has compile-time type `Object`, `destination` is not guaranteed to accept every `Object`. The two `?` wildcards can represent **two different unknown types**.

If the goal is to copy elements, use the pair `List<? extends T>` (source) and `List<? super T>` (destination) like the `appendAll` method in Section 5.

### 8.7. "Wildcards determine thread safety or mutability"

False. `List<? super Integer>` is a **static type** constraint. It does not guarantee that the list is mutable, allows adding `null`, is thread-safe, or has sufficient size. Those come from implementation contracts (such as `ArrayList` or an immutable list) and thread coordination.

## 9. API Design: Use `? super T` When Write Access Is Truly Needed

Suppose a task takes a list of `Integer` scores and writes the results to a broader storage location.

Restricted version:

```java
static void recordScores(List<Integer> target, int first, int second) {
    target.add(first);
    target.add(second);
}
```

Flexible version:

```java
static void recordScores(
        List<? super Integer> target,
        int first,
        int second) {

    target.add(first);
    target.add(second);
}
```

The new version can be used with `List<Integer>`, `List<Number>`, or `List<Object>`. The contract remains clear: this method **writes `Integer`s**.

However, **you should not automatically place wildcards everywhere**:

- If a method needs to **return elements of exact type `T`** and also add elements to the same list, a `List<T>` parameter may be clearer to express.
- If a method only needs to iterate and read `Number`, `List<? extends Number>` is more suitable than `List<? super Number>`.
- If a parameter only needs to count elements, `Collection<?>` is usually clear enough.
- If the type relationship between **multiple parameters** is the primary requirement, declare a generic method such as `<T> void appendAll(List<? extends T>, List<? super T>)`.
- Avoid returning `List<? super T>` from an API if callers must read elements with a specific type; reads only guaranteeing `Object` can make the API awkward to use. Return type choices should accurately reflect the contract.

**Useful design question:** "Do I want this parameter to **supply** values to the function or **receive** values from the function?" The answer guides choosing `extends` or `super`, after which you should verify the specific operations the method actually performs.

## 10. Self-Check Exercises

### Exercise 1 — Choose which lists are valid

Given:

```java
List<Object> objects = new ArrayList<>();
List<Number> numbers = new ArrayList<>();
List<Integer> integers = new ArrayList<>();
List<Double> doubles = new ArrayList<>();
```

Among the four lists above, which ones can be passed to the method:

```java
static void accept(List<? super Integer> target) {
    target.add(1);
}
```

**Answer:** `objects`, `numbers`, and `integers` are all valid. `doubles` is invalid, because `Double` is not a supertype of `Integer`.

### Exercise 2 — Predict compile success or failure

```java
List<? super Number> output = new ArrayList<Object>();

output.add(5);
output.add(3.5);
Object a = output.get(0);

// Number b = output.get(0);
// output.add("text");
```

**Answer:** all uncommented statements are valid. `Number b = output.get(0)` is invalid because `get` only guarantees `Object`. `output.add("text")` is invalid because `String` is neither `Number` nor a subtype of `Number`.

### Exercise 3 — Combining `extends` and `super`

Write a method that can append elements from `List<Integer>` into `List<Number>` while also supporting `List<String>` into `List<Object>`, without unchecked casts.

**Suggested Answer:**

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T item : source) {
        destination.add(item);
    }
}
```

This is a classic example of PECS. `T` is inferred independently at each method call.

### Exercise 4 — Find the logic bug when using `Collections.copy`

```java
List<Integer> source = java.util.Arrays.asList(1, 2, 3);
List<Number> destination = new java.util.ArrayList<>();

java.util.Collections.copy(destination, source);
```

**Answer:** the generic types are completely valid; the bug is that `destination` is **empty**, whereas `Collections.copy` requires the destination list to have a size at least equal to the source. The result is `IndexOutOfBoundsException`. You must prepare a destination list with enough elements or use an **appending** method if you want to grow its size.

### Exercise 5 — Analyzing a modern Java API

Suppose we have:

```java
Comparator<Number> byValue =
        Comparator.comparingDouble(Number::doubleValue);
List<Integer> values = new ArrayList<>(
        java.util.Arrays.asList(9, 1, 3)
);

values.sort(byValue);
```

**Answer:** valid on Java 8+. `List<Integer>.sort` accepts `Comparator<? super Integer>`; `Number` is a supertype of `Integer`. The comparator can read `Integer`s as `Number` to call `doubleValue()`. The result is `[1, 3, 9]`.

## 11. Takeaways to Apply in Projects

| When you need… | Type to consider | Main capability |
| --- | --- | --- |
| To write `Integer`s into a list | `List<? super Integer>` | Safely adds `Integer` |
| To write `Number` and its subtypes | `List<? super Number>` | Adds `Integer`, `Double`, `Long`, … |
| To read numbers and process them as `Number` | `List<? extends Number>` | Reads as `Number` |
| To iterate any elements only as `Object` | `List<?>` | Reads as `Object` |
| To transfer data from a narrower-typed source to a broader-typed destination | `<T> void f(List<? extends T> src, List<? super T> dst)` | Type-safe relationship between two parameters |
| To pass a comparator for a `T` list | `Comparator<? super T>` | Comparators of `T` or supertypes are accepted |
| To pass an action handler for element `T` | `Consumer<? super T>` | Consumers of `T` or supertypes are accepted |

With `? super T`, **remember two sentences**: "You can add `T` (and subtypes of `T`)", and "When reading from a collection through this wildcard, you are only guaranteed to receive `Object`". Other operations must consider the specific contract of the collection and API being called.

## Official Reference Sources

1. [Java Language Specification, Java SE 25 — §4.5.1 Type Arguments and Wildcards](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1): definition of upper/lower bounded wildcards.
2. [Java Language Specification, Java SE 25 — §4.10.2 Subtyping among Class and Interface Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10.2): subtyping relationships for parameterized types.
3. [Java Language Specification, Java SE 25 — §5.1.10 Capture Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10): how the compiler handles unknown wildcard types.
4. [Java SE 25 API — `Collections`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): `copy`, `addAll`, and generic utility methods still in use today.
5. [Java SE 25 API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `add`, `get`, `sort`, and collection contracts.
6. [Java SE 25 API — `Iterable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html), [`Consumer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Consumer.html), and [`Comparator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): practical applications of `? super T` in modern Java.

When developing applications, consult the Javadoc and JLS according to **the JDK version your project actually supports**. The principles regarding `? super T`, invariance, PECS, and type safety presented in this lesson still apply in Java today.
