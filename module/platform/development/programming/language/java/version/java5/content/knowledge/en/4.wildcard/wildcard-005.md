# Reading and Adding Element Rules for Each Wildcard Kind

## 1. Objectives and Context

In Java, generics enable the compiler to check the element types of collections. However, regular generic types are **invariant** (*invariance*): even though `Integer` is a subtype of `Number`, `List<Integer>` is **not** a subtype of `List<Number>`. Java 5 introduced **wildcards** so APIs can accept multiple related collection types while preserving type safety. These rules are still used in modern Java, especially in `List`, `Collection`, `Comparator`, and generic APIs.

Example:

```java
List<Integer> integers = new ArrayList<>();
List<Number> numbers = new ArrayList<>();

// numbers = integers; // Lỗi biên dịch: List<Integer> không là List<Number>.

List<? extends Number> readable = integers; // Hợp lệ.
List<? super Integer> writable = numbers;    // Hợp lệ.
List<?> unknown = integers;                  // Hợp lệ.
```

The three forms `?`, `? extends T`, and `? super T` **do not grant the same reading and adding permissions**. To understand accurately, always ask:

1. **What minimum type does the compiler know for sure the element read out has?**
2. **Can the compiler guarantee that the value to add fits every concrete type allowed by the wildcard?**

> In this lesson, "reading" primarily means calling `get(...)` or iterating a collection and assigning the value to a variable of a known type; "adding" means calling `add(...)` with an element. Removal operations, replacing with `null`, copying, and whether a collection is modifiable will be distinguished separately.

## 2. Core Rules Table

| Variable Type | Under which type can each element be read? | Which non-`null` values can be passed to `add`? | Is `add(null)` type-valid? |
| --- | --- | --- | --- |
| `List<Number>` | `Number` | `Number` or subtypes, such as `Integer`, `Double` | Yes |
| `List<? extends Number>` | `Number` | **No type is guaranteed safe** | Yes |
| `List<? super Number>` | `Object` | `Number` or subtypes, such as `Integer`, `Double` | Yes |
| `List<?>` | `Object` | **No type is guaranteed safe** | Yes |
| `List<Object>` | `Object` | Any value of a reference type | Yes |

Easy-to-remember rule: **PECS — Producer Extends, Consumer Super**.

- `? extends T`: the collection is typically used as a **producer** (*producer*) supplying values read as type `T`.
- `? super T`: the collection is typically used as a **consumer** (*consumer*) receiving values of type `T` or subtypes of `T`.
- `?`: the collection has an **unknown** element type; elements can be read as `Object`, but non-`null` values cannot be safely added.

These are **compile-time type safety** rules. They do not imply that an actual collection instance necessarily supports data-modifying operations. For example, `List.of(...)` or `Collections.unmodifiableList(...)` do not allow adding elements even when the `add(...)` call is type-valid.

## 3. Why Is `List<Integer>` Not a `List<Number>`?

Suppose Java allowed the following assignment:

```java
List<Integer> integers = new ArrayList<>();

// Giả sử phép gán này hợp lệ (thực tế Java sẽ từ chối):
// List<Number> numbers = integers;
// numbers.add(3.14); // Nếu được phép, sẽ đưa Double vào List<Integer>.
```

Then the `Integer` list would contain a `Double`, breaking the type contract. Therefore, Java keeps `List<Integer>` and `List<Number>` separate, and provides wildcards to express permissions that can be safely guaranteed.

Do not confuse **putting a subtype element into a supertype list** with **assigning a subtype list to a supertype list**:

```java
List<Number> values = new ArrayList<>();
values.add(Integer.valueOf(10)); // Hợp lệ: Integer là Number.
values.add(Double.valueOf(2.5)); // Hợp lệ: Double là Number.

// List<Number> wrong = new ArrayList<Integer>(); // Không hợp lệ.
```

## 4. Unbounded Wildcard: `List<?>`

`List<?>` expresses "a list with some concrete element type, though right now we do not know what that type is". It can refer to `List<String>`, `List<Integer>`, `List<Person>`, and many other types:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Bình"));
List<Integer> ids = new ArrayList<>(Arrays.asList(10, 20));

List<?> first = names;
List<?> second = ids;
```

### 4.1. Reading from `List<?>`

```java
Object item = first.get(0); // Hợp lệ: chỉ chắc chắn là Object.
System.out.println(item);   // An

// String text = first.get(0);
// Lỗi biên dịch: phần tử được biết dưới kiểu Object, không phải String.
```

Even though at runtime `first` points to a `List<String>`, the **declared type** `List<?>` does not allow the compiler to assert that the element read out is a `String`. Every reference type is a subtype of `Object`, so reading as `Object` is safe.

Reading to handle properties independent of the element kind is also sensible:

```java
static void printAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

### 4.2. Adding to `List<?>`

```java
// first.add("Mai");               // Lỗi biên dịch.
// first.add(Integer.valueOf(1));  // Lỗi biên dịch.
// first.add(new Object());        // Lỗi biên dịch.

first.add(null); // Hợp lệ về kiểu; chỉ chạy được nếu list thực sự hỗ trợ add.
```

Because `?` could represent `String`, `Integer`, or any reference type, no non-`null` value is guaranteed to fit all of them. `null` is compatible with every reference type, so it is accepted for type checking.

**Do not use `List<?>` as a destination to accumulate elements.** Declare a concrete element type or a generic method with a type parameter when values need to be added.

### 4.3. `List<?>` Does Not Mean Immutable

"Cannot add non-`null` elements" is **different from** "the collection is read-only". Operations that do not require knowing the element type can still compile:

```java
List<?> editable = new ArrayList<>(Arrays.asList("A", "B"));

int size = editable.size();
boolean hasA = editable.contains("A");
Object removed = editable.remove(0);
editable.clear();
editable.add(null);
```

`remove`, `clear`, and certain other operations can mutate the collection. If the target object does not support the operation, it may throw `UnsupportedOperationException` at runtime. **Generic type permissions** and **mutability of the collection object** are two separate concerns.

## 5. Upper-Bounded Wildcard: `List<? extends T>`

`List<? extends Number>` means a list whose element type is **some type that is `Number` or a subtype of `Number`**. The compiler does not know whether it is specifically `Number`, `Integer`, `Double`, or another subclass.

```java
List<Integer> ids = new ArrayList<>(Arrays.asList(1, 2, 3));
List<Double> prices = new ArrayList<>(Arrays.asList(1.5, 2.75));

List<? extends Number> source = ids;
source = prices; // Cả hai cách gán đều hợp lệ.
```

### 5.1. Reading under the upper bound

```java
Number n = source.get(0);   // Hợp lệ.
Object value = source.get(0); // Cũng hợp lệ.
double amount = source.get(0).doubleValue();

// Integer onlyInteger = source.get(0); // Lỗi biên dịch.
```

Every element of any `? extends Number` list can be treated as `Number` when reading. Thus, methods of `Number`, such as `doubleValue()`, can be called. However, one cannot assert it is `Integer`; in the example above, `source` ends up pointing to a `Double` list.

General example:

```java
static double sum(List<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}

double a = sum(Arrays.asList(1, 2, 3));   // 6.0
double b = sum(Arrays.asList(1.5, 2.5)); // 4.0
```

`sum` accepts both `Integer` and `Double` lists without casting.

### 5.2. Why can't `Number` or `Integer` be added?

```java
List<? extends Number> values = new ArrayList<Integer>();

// values.add(Integer.valueOf(5)); // Lỗi biên dịch.
// values.add(Double.valueOf(5.5)); // Lỗi biên dịch.
// values.add((Number) 5);          // Lỗi biên dịch.

values.add(null); // Hợp lệ về kiểu nếu đối tượng hỗ trợ add.
```

The compiler only knows the element type is **an unknown concrete type** below `Number`. If the list is actually `List<Integer>`, adding a `Double` would be wrong. If it is `List<Double>`, adding an `Integer` would also be wrong. Even a value typed as `Number` is not guaranteed to match that actual subtype.

This restriction stems from **hiding the actual element type**, not because `Number` cannot hold subtypes.

### 5.3. Upper bound can be an interface

```java
static void printLengths(List<? extends CharSequence> values) {
    for (CharSequence value : values) {
        System.out.println(value.length());
    }
}

printLengths(Arrays.asList("Java", "Generics"));
```

`CharSequence` is an interface. The `extends` keyword in wildcards works with both classes and interfaces; when reading, we are guaranteed the operations declared in `CharSequence`.

## 6. Lower-Bounded Wildcard: `List<? super T>`

`List<? super Number>` means a list whose element type is **some type that is `Number` or a supertype of `Number`**. For example:

```java
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

List<? super Number> target = numbers;
target = objects; // Hợp lệ: Object là kiểu cha của Number.
```

### 6.1. Adding values of type `T` or subtypes of `T`

```java
List<? super Number> destination = new ArrayList<Object>();

destination.add(Integer.valueOf(10)); // Hợp lệ.
destination.add(Double.valueOf(2.5)); // Hợp lệ.
Number score = Integer.valueOf(7);
destination.add(score);              // Hợp lệ: biến có kiểu Number.
destination.add(null);               // Hợp lệ về kiểu.

// destination.add("text");           // Lỗi: String không phải Number.
```

When the actual destination is `List<Number>` or `List<Object>`, a `Number` value and any of its subtypes fit. Hence `? super Number` is safe for **receiving** such values.

With `List<? super Integer>`, we can add `Integer`; the actual type of the list can be `List<Integer>`, `List<Number>`, or `List<Object>`:

```java
List<? super Integer> integerSink = new ArrayList<Number>();
integerSink.add(42); // int được boxing thành Integer.

// integerSink.add(3.14); // Lỗi: Double không là Integer.
```

### 6.2. Why can reads only be guaranteed as `Object`?

```java
Object value = destination.get(0); // Hợp lệ.

// Number number = destination.get(0); // Lỗi biên dịch.
// Integer integer = destination.get(0); // Lỗi biên dịch.
```

`? super Number` can represent `Object`. An `Object` list is allowed to already contain non-`Number` values; therefore, reading an item out and directly assigning it to `Number` is unsafe.

Specifically, **the lower bound does not guarantee the read type is the lower bound**. This is the easiest point to confuse when first learning wildcards: `? super Number` allows **adding `Number`**, but does not guarantee **reading `Number`**.

Example illustrating pre-existing data:

```java
List<Object> mixed = new ArrayList<>();
mixed.add("đã có từ trước");
List<? super Number> sink = mixed;

sink.add(10);
Object first = sink.get(0); // Thực tế là String, nên chỉ đọc chắc chắn Object.
```

## 7. Direct Comparison on the Same Values

Suppose we have:

```java
List<Integer> integers = new ArrayList<>(Arrays.asList(10, 20));
List<Number> numbers = new ArrayList<>(Arrays.asList(1.5, 2.5));
List<Object> objects = new ArrayList<>(Arrays.asList("hi", true));
```

The following lines are valid:

```java
List<?> any = integers;
Object a = any.get(0);

List<? extends Number> source = integers;
Number b = source.get(0);

List<? super Integer> destination = numbers;
destination.add(99);
Object c = destination.get(0);

List<? super Number> broadDestination = objects;
broadDestination.add(3.14);
Object d = broadDestination.get(0);
```

The following lines are rejected immediately at compile time:

```java
// any.add(99);                   // Không biết kiểu phần tử của List<?>.
// source.add(99);                // Không biết kiểu con cụ thể của Number.
// Integer x = source.get(0);     // Chỉ biết chắc Number.
// Number y = destination.get(0); // Chỉ biết chắc Object.
// destination.add(3.14);         // Double không tương thích với Integer.
// List<Number> bad = integers;   // Generic bất biến.
```

One way to self-check is to imagine **every possible concrete type standing behind the wildcard**. If an operation is valid for all of those types, the compiler has a sound basis to accept it.

## 8. The PECS Rule in API Design

Suppose we need to transfer a series of values from a source to a destination. The source is only read; the destination receives new elements:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;

public class CopyIntoDemo {
    static <T> void appendAll(
            Collection<? super T> destination,
            Collection<? extends T> source) {
        destination.addAll(source);
    }

    public static void main(String[] args) {
        List<Integer> ids = Arrays.asList(1, 2, 3);
        List<Number> values = new ArrayList<>();

        appendAll(values, ids);
        System.out.println(values); // [1, 2, 3]
    }
}
```

Analysis:

- `Collection<? extends T> source`: retrieves elements as `T`; the source can be `Collection<Integer>` when `T` matches `Integer` or an appropriate supertype.
- `Collection<? super T> destination`: can insert values of type `T` into the destination; the destination can be `Collection<Number>` or `Collection<Object>` when appropriate.
- The compiler combines both constraints to infer `T` for the call `appendAll(values, ids)`.

This is a direct example of **Producer Extends, Consumer Super**. `Collection` can be replaced with `List` when index-based operations are needed, though you should use the most abstract interface sufficient for the method's functionality.

### 8.1. Standard APIs applying the same principle

`Collections.copy` has an equivalent signature:

```java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
```

Example:

```java
List<Integer> source = Arrays.asList(7, 8);
List<Number> destination = new ArrayList<>(Arrays.asList(0, 0, 0));

Collections.copy(destination, source);
System.out.println(destination); // [7, 8, 0]
```

Unlike `appendAll` above, `Collections.copy` **overwrites existing positions** in the destination list; the destination must have at least as many elements as the source list, otherwise `IndexOutOfBoundsException` occurs. Generic types guarantee element compatibility, but do not automatically guarantee the size requirement or mutability of the list.

`Collection.addAll` in modern Java also uses an upper-bounded wildcard (`Collection<? extends E>`) for incoming elements. Thanks to that, a `Number` list can accept all elements from a `Collection<Integer>`.

### 8.2. What if a method both reads and adds?

When a method must read **and** write values of the same exact type, consider declaring a **named type parameter**:

```java
static <T> void duplicateFirst(List<T> items) {
    if (!items.isEmpty()) {
        items.add(items.get(0));
    }
}

List<String> words = new ArrayList<>(Arrays.asList("A", "B"));
duplicateFirst(words);
System.out.println(words); // [A, B, A]
```

`T` constrains the element type read and added to be **the same type**. Wildcards fit when an interface only needs one read/write direction; type parameters are usually better when an API needs to link multiple positions or operational directions with a single type relationship.

## 9. Important Exceptions: `null`, Removal, and Element Replacement

Saying "`? extends T` is read-only" is a **rule of thumb**, not a ban on every method that can mutate a collection. All of the following examples are type-valid:

```java
List<? extends Number> upper =
        new ArrayList<Integer>(Arrays.asList(1, 2));
List<?> unknown = new ArrayList<String>(Arrays.asList("A", "B"));

upper.add(null);   // Hợp lệ về kiểu.
upper.set(0, null); // Hợp lệ về kiểu.
upper.remove(1);   // Hợp lệ về kiểu.

unknown.add(null);   // Hợp lệ về kiểu.
unknown.set(0, null); // Hợp lệ về kiểu.
unknown.clear();      // Hợp lệ về kiểu.
```

**Explanation:**

- `null` is compatible with every reference type, including an element type hidden behind a wildcard.
- `remove(int)` and `clear()` do not insert a new wrong-typed element into the collection, so they do not need to know the element type.
- `set(index, null)` likewise does not insert a value of an incompatible type.
- If the collection is unmodifiable, the operations can still throw `UnsupportedOperationException` at runtime.

Do not add `null` just because the compiler permits it: many modern APIs such as `List.of(...)` do not accept `null`, and `null` can cause errors later. The examples above serve to explain **type checking** boundaries, not data design recommendations.

## 10. Wildcard Capture: Why Reading and Writing the Same Type Still Sometimes Needs Help

Suppose we want to write the first element back into its exact position. With a `List<?>`:

```java
static void attempt(List<?> items) {
    if (!items.isEmpty()) {
        // items.set(0, items.get(0)); // Lỗi biên dịch.
    }
}
```

At the `get` call, the value read out is seen as `Object` in source code, while `set` requires the list's exact **unknown** element type. The compiler cannot accept an arbitrary `Object` as the input element.

We can use a **capture helper**: a separate generic method naming the element type of that list itself.

```java
static void replaceFirstWithItself(List<?> items) {
    replaceFirstWithItselfCaptured(items);
}

private static <T> void replaceFirstWithItselfCaptured(List<T> items) {
    if (!items.isEmpty()) {
        items.set(0, items.get(0)); // Cùng một T.
    }
}

List<String> names = new ArrayList<>(Arrays.asList("An", "Bình"));
replaceFirstWithItself(names);
```

The compiler can *capture* the hidden type behind `?` when inferring the call `replaceFirstWithItselfCaptured(...)`. Inside the helper, `get` and `set` use the same type parameter `T`, so the write is safe.

Points to remember:

- Wildcards **do not erase** the actual element type; they limit what code holding the reference may assume.
- A generic method names the hidden type to express the relationship between operations in the same call.
- A capture helper only resolves type constraints; it does not turn an unmodifiable list into a modifiable one.

In the standard library, `Collections.swap(List<?>, int, int)` also supports swapping two elements of a list with any element type, illustrating that a safe operation on the same list need not be disallowed just because the API accepts `List<?>`.

## 11. Type Safety Differs from Object Immutability

Java distinguishes **the type of a reference** from **the actual mutability of an object**.

```java
List<? super Number> editable = new ArrayList<Number>();
editable.add(10); // Biên dịch và chạy được.

List<? super Number> immutable = List.<Number>of(1, 2);
// immutable.add(3); // Biên dịch được, nhưng nếu chạy sẽ ném
// UnsupportedOperationException.
```

`List.of`, introduced in Java 9, returns an unmodifiable list. Writing `List<? super Number>` only states that **if** an add operation is performed, a `Number` value is compatible with the element type—not that the object supports `add`.

Conversely, a `List<? extends Number>` variable can point to a completely modifiable `ArrayList<Integer>`. The restriction against adding `Integer` through that variable still exists because **the compiler is not allowed to assume the hidden element type is `Integer`**.

| Aspect | Governing Mechanism | Example |
| --- | --- | --- |
| Is passing a value to `add` allowed? | Static type and generic rules | `List<? extends Number>` forbids adding `Integer`. |
| Does calling `add` succeed at runtime? | Runtime object contract and state | `List.of(...)` does not support `add` even if the variable has type `List<Number>`. |
| Can an element be read as `Number`? | Static type and wildcard bounds | `List<? super Number>` only guarantees `Object`. |
| Are `null` elements present? | Collection contract and actual data | `ArrayList` can contain `null`; `List.of` cannot. |

## 12. Why Not Use Raw Types or Casts to "Bypass" Wildcards?

`List<?>` is a parameterized type with type checking. The **raw type** `List` omits generic type parameter information to support compatibility with legacy code. Using raw types or unchecked casts can defeat compile-time error detection.

```java
List<String> words = new ArrayList<>();
words.add("Java");

// List raw = words;
// raw.add(123); // Có thể biên dịch kèm cảnh báo unchecked.
// String word = words.get(1); // Sau đó có thể gây ClassCastException.
```

Do not handle type errors like `source.add(...)` on `List<? extends Number>` by casting to a raw `List`. If you need to write into a collection, review the **API contract**: use `List<Number>` if you truly have a `Number` list, `List<? super Number>` if you want to accept any `Number`, or add the operation through an appropriate generic method.

## 13. Complete Compilable and Runnable Example

The program below brings together all three wildcard kinds in a score-collection scenario. It runs on Java 8+ and only uses generic APIs still common today:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class WildcardReadWriteDemo {
    // Nguồn: chỉ cần lấy Number ra để tính toán.
    static double average(List<? extends Number> scores) {
        if (scores.isEmpty()) {
            throw new IllegalArgumentException("Danh sách điểm trống");
        }
        double sum = 0;
        for (Number score : scores) {
            sum += score.doubleValue();
        }
        return sum / scores.size();
    }

    // Đích: cần thêm các giá trị Number vào nơi nhận.
    static void addSamples(List<? super Number> output) {
        output.add(8);    // Integer, boxing từ int.
        output.add(9.5);  // Double, boxing từ double.
    }

    // Không cần biết kiểu phần tử: chỉ thống kê và hiển thị.
    static void printSummary(List<?> values) {
        System.out.println("Số phần tử: " + values.size());
        for (Object value : values) {
            System.out.println("  " + value);
        }
    }

    public static void main(String[] args) {
        List<Integer> classA = Arrays.asList(7, 8, 9);
        List<Double> classB = Arrays.asList(7.5, 8.0, 9.5);

        System.out.println(average(classA)); // 8.0
        System.out.println(average(classB)); // 8.333333333333334

        List<Number> stored = new ArrayList<>();
        addSamples(stored);
        printSummary(stored);

        // Hai cách dùng wildcard trên cùng một List<Integer>.
        List<? extends Number> reader = classA;
        Number first = reader.get(0);
        // reader.add(10); // Lỗi biên dịch.

        List<? super Integer> writer = new ArrayList<Number>();
        writer.add(10); // Hợp lệ.
        Object saved = writer.get(0); // Chỉ đảm bảo Object.

        System.out.println("Đọc: " + first + ", lưu: " + saved);
    }
}
```

The code uses `Arrays.asList` and `ArrayList`, both of which are Java APIs still in use. `Arrays.asList` returns a fixed-size list that does not support changing the element count via `add` or `remove`; the program only reads from the source lists, so it does not encounter that issue.

Save the file as `WildcardReadWriteDemo.java` and run:

```bash
javac WildcardReadWriteDemo.java
java WildcardReadWriteDemo
```

Corresponding output:

```text
8.0
8.333333333333334
Số phần tử: 2
  8
  9.5
Đọc: 7, lưu: 10
```

### How to update an API signature when requirements change

Initially, the function is only used to print information:

```java
static void print(List<?> data) {
    for (Object item : data) {
        System.out.println(item);
    }
}
```

When the requirement changes to "add numeric scores to a list", the appropriate signature is:

```java
static void addScore(List<? super Number> data, Number score) {
    data.add(score);
}
```

When only aggregating scores regardless of whether the input is `Integer` or `Double`:

```java
static double sumScores(List<? extends Number> data) {
    double sum = 0;
    for (Number item : data) {
        sum += item.doubleValue();
    }
    return sum;
}
```

Choose the wildcard according to **the collection's role in the method**, rather than based on which list happens to be passed right now.

## 14. Common Mistakes and Fixes

| Error or Misconception | Cause | How to Fix |
| --- | --- | --- |
| `List<? extends Number> src; src.add(1);` | The actual element type could be `Double` or another subtype. | Only read as `Number`; move writing intent to `List<Number>` or `List<? super Number>`. |
| `Number x = list.get(0);` with `List<? super Number>` | The destination object could be `List<Object>` and contain arbitrary values. | Read as `Object`; validate the actual type if needed. |
| `list.add("A")` with `List<?>` | The wildcard does not reveal the actual element type. | Name a type parameter `<T>` if the operation needs to link values of the same type. |
| Using `List<Object>` to accept `List<String>` | `List<String>` is not a subtype of `List<Object>`. | Use `List<?>` if you only need element-type-independent operations. |
| Thinking `List<? extends T>` is completely unmodifiable | Operations like removing elements, `clear`, `add(null)` can be type-valid. | Distinguish type-checking permissions from collection mutation contracts. |
| Seeing `add` compile and assuming it always succeeds at runtime | The collection may not support `add`. | Check the implementation's contract; use a modifiable collection when needed. |
| Casting to raw `List` to call `add` | Loses type safety, risking runtime errors. | Properly define data direction with `extends`/`super` or use a generic helper. |
| Using `? extends T` just because a class uses `extends` | Wildcards express an API's *input* relationship, not class inheritance declarations. | Determine whether the method needs to read or add elements. |

## 15. Self-Practice

**Exercise 1 — Identify read types and add permissions.** For each variable below, state the safest type that can be read by direct assignment and whether `add(1)` is valid:

```java
List<?> a = new ArrayList<Integer>();
List<? extends Number> b = new ArrayList<Integer>();
List<? super Number> c = new ArrayList<Object>();
List<Number> d = new ArrayList<Number>();
```

**Answer:** `a` reads `Object`, cannot add `1`; `b` reads `Number`, cannot add `1`; `c` reads `Object`, can add `1`; `d` reads `Number` and can add `1`. `1` is `int` but can be boxed to `Integer`.

**Exercise 2 — Fix the signature.** A method needs to accept `List<Integer>` or `List<Double>` to compute a sum using `doubleValue()`. Which signature is sensible?

```java
static double sum(List<? extends Number> source)
```

Solution guide: the source only provides `Number` for reading, so `? extends Number` fits. There is no need to cast it to `List<Number>`.

**Exercise 3 — Design a data sink.** To have a method add both `Integer` and `Double` to a destination that is `List<Number>` or `List<Object>`, choose:

```java
static void fill(List<? super Number> target) {
    target.add(10);
    target.add(2.5);
}
```

**Exercise 4 — Distinguish type errors from runtime errors.** Why does `List<? super Number> list = List.<Number>of(1); list.add(2);` compile yet throw an exception at runtime?

**Answer:** The wildcard allows adding `Number` at the type level; however, the `List.of` object does not support modifying the list.

## Takeaways

1. **`List<?>`:** reads elements as `Object`; cannot safely add non-`null` values.
2. **`List<? extends T>`:** reads elements as `T`; cannot safely add non-`null` values.
3. **`List<? super T>`:** can add values of type `T` and subtypes; reads are only guaranteed to be `Object`.
4. **`List<T>`:** both reads `T` and adds `T` and subtypes of `T`, when the type parameter `T` is explicitly known in the contract.
5. **PECS:** data-supplying source → `extends`; data-receiving sink → `super`. When both reading and writing the same type, consider a named type parameter such as `<T>`.
6. **Wildcards are compile-time type checks**; `null` and removal operations are exceptions to understand properly. Whether a collection is modifiable is an independent runtime contract.

### References

- [Java Language Specification — Wildcards (Section 4.5.1)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1)
- [Java Language Specification — Capture Conversion (Section 5.1.10)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10)
- [Oracle Java Tutorials — Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/wildcards.html)
- [Oracle Java Tutorials — Upper Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/upperBounded.html)
- [Oracle Java Tutorials — Lower Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/lowerBounded.html)
- [Oracle Java Tutorials — Wildcard Capture and Helper Methods](https://docs.oracle.com/javase/tutorial/java/generics/capture.html)
