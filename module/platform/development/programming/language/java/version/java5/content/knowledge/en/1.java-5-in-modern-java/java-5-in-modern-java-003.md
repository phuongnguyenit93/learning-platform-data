# Relationship Between Generics, Collections, Boxing, and the for-each Loop

Java 5 introduced four capabilities that often appear together in modern Java code: **generics** describe element types, **collections** store and manage multiple elements, **autoboxing/unboxing** converts between primitive types and wrapper types, and the **for-each loop** helps traverse elements according to their declared type. Understanding how they work together helps write clear code and avoid type errors, `null` errors, and unsafe traversal operations.

This lesson focuses on mechanisms from Java 5 **that are still used today**. Examples also explicitly indicate when a utility comes from a newer Java version, so they are not confused with features introduced in Java 5.

## 1. The Big Picture: One Value Passing Through Four Mechanisms

Consider a list of scores:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> scores = new ArrayList<Integer>();
scores.add(7);
scores.add(9);

int sum = 0;
for (int score : scores) {
    sum += score;
}
System.out.println(sum); // 16
```

The code above demonstrates all four relationships:

| Component | Role in the example | Key takeaway |
| --- | --- | --- |
| Collection | `ArrayList` holds the scores; the variable is declared with the `List` interface | `List` manages an ordered sequence and allows duplicate elements. |
| Generics | `List<Integer>` specifies that elements must have type `Integer` | The compiler checks types when adding and reading elements. |
| Autoboxing | `scores.add(7)` converts `int` to `Integer` | Generic collections use reference types and do not accept `int` as a type argument. |
| For-each and unboxing | `for (int score : scores)` retrieves each `Integer` and assigns it to an `int` variable | Assignment to the loop variable automatically unboxes each element. |

You can visualize the data flow as follows:

```text
int 7, int 9
   │ autoboxing
   ▼
Integer 7, Integer 9
   │ lưu trong List<Integer> (collection + generics)
   ▼
for-each lấy từng phần tử Integer
   │ unboxing khi biến vòng lặp có kiểu int
   ▼
int score → phép tính sum += score
```

**Core point:** `List<Integer>` does not become an `int` array. The elements remain `Integer` objects; automatic conversion simply makes working with them look close to working with `int`.

## 2. Generics Create a Type Contract for Collections

The most frequently used collection interfaces are:

| Interface | Characteristics | Typical declaration |
| --- | --- | --- |
| `List<E>` | Ordered, positional access, allows duplicates | `List<String> names` |
| `Set<E>` | Contains no two equal elements according to set rules | `Set<String> tags` |
| `Map<K, V>` | Maps keys to values; keys are unique | `Map<String, Integer> stock` |

`E`, `K`, and `V` are **type parameters**. When writing `List<String>`, the compiler knows that added elements must be compatible with `String` and read values have type `String`:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Bình");

String first = names.get(0); // Không cần ép kiểu thủ công
// names.add(123);            // Lỗi biên dịch: int/Integer không phải String
```

Several important rules:

- `List<int>` is **invalid**: generic type arguments must be reference types. To store integers, use `List<Integer>`.
- `List<Integer>` and `List<String>` differ in compile-time type checking. **Type erasure** causes type argument information to be largely absent directly at runtime. Therefore, do not rely on generics to check element types at runtime or mix `raw type` code with typed code.
- Prefer declaring by interface, such as `List<Integer>`, then choosing a suitable implementation class like `ArrayList<Integer>`. This makes it easier to change storage implementation with minimal impact on caller code.
- The syntax `new ArrayList<>()` (diamond) comes from **Java 7**; `new ArrayList<Integer>()` in the example above works since **Java 5**.

In modern Java there is also `List.of(1, 2, 3)` (since **Java 9**) to create a list where **elements cannot be added, removed, or replaced**. `List.of` also rejects `null` elements. If modification is needed, you can use `new ArrayList<>(List.of(1, 2, 3))` (Java 9 and above).

## 3. Autoboxing and Unboxing Bridge Primitive Types and Generics

Java has primitive types such as `int`, `long`, `double`, `boolean` and corresponding wrapper types `Integer`, `Long`, `Double`, `Boolean`. **Autoboxing** allows converting a primitive value to its wrapper type in appropriate contexts; **unboxing** converts the wrapper type back to the primitive type.

```java
Integer boxed = 42; // boxing: int -> Integer
int plain = boxed;   // unboxing: Integer -> int

List<Integer> numbers = new ArrayList<Integer>();
numbers.add(42);     // boxing khi thêm vào List<Integer>

Integer item = numbers.get(0); // Lấy một Integer
int value = numbers.get(0);    // Lấy Integer rồi unbox thành int
```

In practice, boxing is usually equivalent to calling `Integer.valueOf(...)`, and unboxing is equivalent to calling `intValue()`, depending on compilation context. Concise syntax does not mean there is no conversion operation or object allocation/read cost.

### 3.1. `null` Can Be Inside a Collection but Cannot Be Unboxed

An `ArrayList<Integer>` can contain `null`; an `int` variable cannot.

```java
List<Integer> values = new ArrayList<Integer>();
values.add(10);
values.add(null);

for (Integer value : values) {
    if (value != null) {
        int number = value; // Chỉ unbox sau khi kiểm tra null
        System.out.println(number);
    }
}
```

If you change the loop to `for (int value : values)`, the `null` element will throw `NullPointerException` **as soon as it is unboxed for assignment to the loop variable**, before running the body for that element.

Similarly, be careful when unboxing the result of `Map.get(key)`: this call can return `null` if the key is absent or mapped to `null`. You can use an appropriate default value, check `null`, or distinguish missing keys with `containsKey`.

### 3.2. Comparing Values Instead of Object Identity

`==` between two `Integer` variables checks **whether the references point to the same object**, not a reliable way to compare numeric values. Some boxed values may use cached objects, making `==` results misleading.

```java
Integer a = 1000;
Integer b = 1000;

System.out.println(a.equals(b)); // true: cùng giá trị
// Không dùng a == b để kết luận hai số có bằng nhau hay không.
```

Use `a.equals(b)` when you are sure `a` is non-`null`; use `Objects.equals(a, b)` when null-safe comparison is needed (`Objects` was added in Java 7). For arithmetic operations, primitive types are usually more natural and memory-efficient.

## 4. For-each Uses Type Information from Collections

The enhanced `for` loop (commonly called *for-each*) from Java 5 has two input groups:

1. **Arrays**: `int[]`, `String[]`, and other arrays.
2. **Objects implementing `Iterable<T>`**: such as `List<T>` and `Set<T>`.

Example:

```java
int[] rawScores = {7, 9};
for (int score : rawScores) {
    System.out.println(score); // Không boxing/unboxing khi duyệt mảng int[]
}

List<Integer> boxedScores = new ArrayList<Integer>();
boxedScores.add(7);
boxedScores.add(9);
for (Integer score : boxedScores) {
    System.out.println(score); // Biến score vẫn là Integer
}
for (int score : boxedScores) {
    System.out.println(score); // Unboxing từng Integer để gán vào int
}
```

With an `Iterable<Integer>` like `List<Integer>`, for-each traversal is roughly equivalent to using `Iterator<Integer>`:

```java
for (java.util.Iterator<Integer> it = boxedScores.iterator(); it.hasNext(); ) {
    int score = it.next(); // it.next() trả Integer; phép gán unbox
    System.out.println(score);
}
```

This explains why **generics and for-each connect directly**: the element type advertised by `Iterable<Integer>`/`Iterator<Integer>` lets the compiler type-check the loop variable. With `Iterable<? extends Number>`, you can declare the loop variable as `Number`.

Some limitations to know:

- For-each iterates through elements one by one but **does not provide the index**. If you need the position to update a `List`, use an indexed loop or an appropriate method.
- **Iteration order depends on the collection**: `ArrayList` follows list order; `HashSet` does not guarantee order; `LinkedHashSet` preserves insertion order.
- `Map<K, V>` **does not directly implement `Iterable`**. To use for-each, iterate over `entrySet()`, `keySet()`, or `values()`.
- The methods `Iterable.forEach(...)` and `Collection.removeIf(...)` appeared in **Java 8**, distinct from the for-each loop syntax from Java 5. The loop syntax allows `break` and `continue` directly; a lambda passed to `forEach` cannot use them to control the enclosing loop.

### Iterating Over a Map with Explicit Key and Value Types

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
stock.put("Bút", 3);
stock.put("Vở", 5);

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    String product = entry.getKey();
    int quantity = entry.getValue(); // Integer -> int
    System.out.println(product + ": " + quantity);
}
```

Here, `Map<String, Integer>` defines key/value types; `entrySet()` provides a `Set<Map.Entry<String, Integer>>` for for-each to traverse; the `Integer` value is unboxed to `int`. `LinkedHashMap` preserves insertion order of entries, whereas `HashMap` does not guarantee iteration order.

## 5. Complete Example: Computing an Average and Handling Missing Data

Suppose a system receives a list of scores, which may contain `null` because data has not yet been entered. We compute only over valid scores.

```java
import java.util.ArrayList;
import java.util.List;

public class ScoreSummary {
    public static void main(String[] args) {
        List<Integer> scores = new ArrayList<Integer>();
        scores.add(6);
        scores.add(8);
        scores.add(null);
        scores.add(10);

        long total = 0;
        int validCount = 0;

        for (Integer score : scores) {
            if (score == null) {
                continue;
            }

            total += score; // Unbox Integer; cộng vào long
            validCount++;
        }

        double average = validCount == 0
                ? 0.0
                : (double) total / validCount;

        System.out.println("Số điểm hợp lệ: " + validCount);
        System.out.println("Tổng điểm: " + total);
        System.out.println("Trung bình: " + average);
    }
}
```

Output:

```text
Số điểm hợp lệ: 3
Tổng điểm: 24
Trung bình: 8.0
```

Layer-by-layer breakdown of mechanisms:

1. `List<Integer>` requires valid scores to be `Integer`; `null` is still permitted by `ArrayList`.
2. The calls `scores.add(6)`, `scores.add(8)`, and `scores.add(10)` perform autoboxing.
3. For-each retrieves each element as `Integer`, allowing a `null` check before computing.
4. `total += score` automatically unboxes `score`, then performs arithmetic addition. Using `long` for the total variable helps reduce overflow risk compared to `int`, though `long` still has limits.
5. Cast `total` to `double` before division to avoid integer division; check `validCount == 0` to handle empty or all-`null` lists.

**When designing real-world data**, decide upfront whether `null` means "not entered", "invalid", or "no value". If missing values are not allowed, reject `null` early instead of forcing every loop to handle it.

## 6. Generics Help Write Reusable Traversal Algorithms

`List<Integer>` is **not** a subtype of `List<Number>`, even though `Integer` is a subtype of `Number`. Generics in Java are **invariant** by default. If you need to read numbers from multiple collections of different numeric types, use an upper-bounded wildcard:

```java
import java.util.List;

public class NumberTotals {
    static double sum(Iterable<? extends Number> numbers) {
        double result = 0.0;
        for (Number number : numbers) {
            if (number != null) {
                result += number.doubleValue();
            }
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> integers = List.of(1, 2, 3);
        List<Double> decimals = List.of(1.5, 2.5);

        System.out.println(sum(integers)); // 6.0
        System.out.println(sum(decimals)); // 4.0
    }
}
```

`List.of(...)` in this example requires Java 9 or above; **generics, wildcards, `Iterable`, and for-each** have all existed since Java 5.

Here:

- `? extends Number` states that the algorithm **reads** elements belonging to some subtype of `Number`, without knowing the exact subtype.
- `for (Number number : numbers)` is valid because every element can be viewed as a `Number`.
- You cannot arbitrarily add an `Integer` to a `List<? extends Number>`: the actual collection could be a `List<Double>`.
- When an API needs to **accept elements to insert**, `Collection<? super Integer>` may be more suitable: it accepts `Integer` and collections whose element type is a supertype of `Integer`. However, reading from it only guarantees type `Object`.

This is the **PECS** principle: *Producer Extends, Consumer Super*. It helps design methods that work with collections while preserving type checking and the ability to use for-each. Note that `doubleValue()` is a numeric conversion; for monetary amounts or exact decimal precision requirements, an appropriate numeric model such as `BigDecimal` is needed.

## 7. Modifying a Collection While Iterating

For-each is most convenient for **reading** elements. Directly modifying the structure of the same collection inside the loop can cause the iterator to detect the change and throw `ConcurrentModificationException`:

```java
List<Integer> numbers = new ArrayList<Integer>();
numbers.add(1);
numbers.add(2);
numbers.add(3);

// Tránh làm như sau:
// for (Integer number : numbers) {
//     if (number % 2 == 0) {
//         numbers.remove(number);
//     }
// }
```

If you need to iterate and remove at the same time, use `Iterator.remove()` on the very iterator doing the traversal:

```java
import java.util.Iterator;

for (Iterator<Integer> it = numbers.iterator(); it.hasNext(); ) {
    Integer number = it.next();
    if (number != null && number % 2 == 0) {
        it.remove();
    }
}
// numbers còn [1, 3]
```

In Java 8 and above, this can be written concisely:

```java
numbers.removeIf(number -> number != null && number % 2 == 0);
```

`removeIf` works only if the collection supports removal. Lists created by `List.of` do not support this operation; a mutable collection like `ArrayList` is required. The *fail-fast* modification detection mechanism is a **best-effort** behavior, not a safety guarantee under concurrent multi-threaded access; for multithreaded processing, an appropriate synchronization strategy or concurrent collection must be chosen.

## 8. Common Mistakes and Choices in Modern Java

| Situation | Issue | Solution |
| --- | --- | --- |
| `List<int> nums` | Generics do not accept primitive types as type arguments. | Use `List<Integer>`; for large volumes of pure integers, consider `int[]`. |
| `for (int n : boxedList)` when `null` is present | Unboxing `null` throws `NullPointerException`. | Iterate with `Integer` and check `null` first; or ensure the collection contains no `null`. |
| `Integer a, b; a == b` | Compares object identity. | Use `equals` or `Objects.equals` when null safety is needed. |
| `List<Number> list = integerList` | Generics are invariant; `List<Integer>` cannot be assigned to `List<Number>`. | If read-only, use `List<? extends Number>` / `Iterable<? extends Number>`. |
| Removing elements from `List` via `list.remove(...)` inside for-each | Modifies structure while the iterator is traversing. | Use `Iterator.remove()` or `removeIf` (Java 8+). |
| `List.of(...)` followed by `add`/`remove` | This list does not support modification. | Use `new ArrayList<>(List.of(...))` when modification is needed. |
| Traversing `HashSet`/`HashMap` and relying on observed order | These two structures do not guarantee traversal order. | Choose `List`, `LinkedHashSet`, or `LinkedHashMap` if ordering is required. |
| `Arrays.asList(new int[] {1, 2})` | The argument is an **`int[]` array**, not automatically split into two `Integer`s; the result is a single-element `List<int[]>`. | Use `List.of(1, 2)` (Java 9+) or add individual values to `List<Integer>`. |
| Using `List<Integer>` for millions of heavy arithmetic computations | Boxing/unboxing and objects can consume memory and processing cost. | Consider `int[]` or `IntStream` (Java 8+) if suitable for the task. |
| Using `raw List`, e.g. `List values = ...` | Loses generic type checking and can cause runtime cast errors. | Declare full type parameters; handle raw types only when integrating legacy code truly requires it. |

Two practical notes:

- **The collection does not decide whether boxing happens; the element type does.** Iterating over `int[]` with for-each involves no boxing; adding `int` to `List<Integer>` requires boxing; reading `Integer` from `List<Integer>` into an `Integer` variable requires no unboxing.
- **Generics do not transform data by themselves.** `List<Integer>` is a compile-time type contract; it does not automatically validate numeric bounds, exclude `null`, sort, or make a collection thread-safe. Those requirements must be addressed separately.

## 9. Self-Check

**Question 1.** How does the following code run?

```java
List<Integer> data = new ArrayList<Integer>();
data.add(2);
data.add(null);

for (int x : data) {
    System.out.println(x);
}
```

**Answer:** Prints `2`, then throws `NullPointerException` when unboxing the `null` element into the `int x` variable. If missing values should be skipped, use an `Integer` loop variable and check before unboxing.

**Question 2.** Can you pass a `List<Integer>` to a method taking `Iterable<? extends Number>`? Can you add `42` to the `Iterable<? extends Number>` parameter inside the method?

**Answer:** You can pass it, because `Integer` extends `Number` and `List<Integer>` implements `Iterable<Integer>`. You cannot call `add` on `Iterable` because that interface has no `add` method; even with `List<? extends Number>`, you still cannot add an arbitrary `Integer` because the exact element type is unknown.

**Question 3.** Why does the following loop not require boxing?

```java
int[] values = {1, 2, 3};
for (int value : values) {
    System.out.println(value);
}
```

**Answer:** The array directly stores `int` elements and the loop variable is also `int`, so no `int` ↔ `Integer` conversion occurs.

## 10. Takeaways to Apply

When encountering code like `for (int n : listOfIntegers)`, ask yourself four questions: **what type** of elements does that collection store; **what** do generics tell the compiler; where does **boxing/unboxing** occur; and does for-each fetch elements via an **array or an `Iterable`**? Answering these four questions accurately helps predict type errors, `null` issues, performance, and traversal behavior before running the program.

This foundation from Java 5 remains an essential part of modern Java. Newer APIs such as `List.of`, `removeIf`, or `IntStream` add options, but do not replace the need to understand how generics, collections, boxing, and for-each interact.
