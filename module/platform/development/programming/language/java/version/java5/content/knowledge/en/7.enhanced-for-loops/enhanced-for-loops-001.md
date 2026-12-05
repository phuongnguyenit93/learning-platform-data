# Enhanced for-each Syntax for Arrays and Iterable

## 1. What is for-each and when is it used?

The **for-each loop**, also called the *enhanced for statement*, was added in **Java 5** to iterate sequentially over the elements of an **array** or an object implementing the **`Iterable`** interface. It remains a foundational syntax in modern Java, widely used with `List`, `Set`, other collections, and primitive arrays.

Suppose you need to calculate the sum of an array of numbers:

```java
int[] scores = {8, 9, 10};
int sum = 0;

for (int score : scores) {
    sum += score;
}

System.out.println(sum); // 27
```

Here, the loop clearly states **what to do with each element** without having to manually manage an index variable. This way of writing helps reduce errors such as incorrect termination conditions or accessing the wrong position in the array.

For-each is suitable when the algorithm only needs to take elements one by one. If you need to access the **index**, iterate in reverse order, operate directly on positions in the array, or remove elements through an iterator, another iteration approach should be considered.

### Learning Objectives

After this lesson, you can:

1. Write the correct for-each syntax for arrays and `Iterable<T>`, including primitive arrays.
2. Explain why `List`/`Set` work, while an individual `Iterator` or `Map` cannot be placed directly after `:`.
3. Understand how for-each iterates over an array and calls `iterator()` when iterating over an `Iterable`.
4. Distinguish between **reassigning the loop variable** and **modifying elements in an array or collection**.
5. Use `break`, `continue`, nested loops, and handle `null` properly.
6. Recognize the risk of structurally modifying a collection while iterating and choose the appropriate API.

## 2. General Syntax and Compile-Time Conditions

The form of enhanced for:

```java
for (KiểuPhầnTử biếnPhầnTử : biểuThứcMảngHoặcIterable) {
    // Xử lý biếnPhầnTử
}
```

Note the three components:

| Component | Role | Example |
| --- | --- | --- |
| `KiểuPhầnTử` | Type that can receive the iterated element | `int`, `String`, `User`, `Map.Entry<String, Integer>` |
| `biếnPhầnTử` | Local variable representing the element in the current iteration | `number`, `name`, `entry` |
| `biểuThứcMảngHoặcIterable` | Expression producing an array or an object whose type implements `Iterable` | `numbers`, `names`, `map.entrySet()` |

A program can use the same syntax with two different groups of sources:

```java
int[] numbers = {1, 2, 3};
for (int n : numbers) {
    System.out.println(n);
}

java.util.List<String> names = java.util.List.of("An", "Bình");
for (String name : names) {
    System.out.println(name);
}
```

At **compile time**, the expression after `:` must have an array type or a subtype of `java.lang.Iterable`. Just because an object “has multiple elements” does not mean it automatically qualifies for enhanced for.

Invalid examples:

```java
// int count = 5;
// for (int x : count) { } // int không phải mảng hoặc Iterable

// java.util.Iterator<String> iterator = names.iterator();
// for (String name : iterator) { } // Iterator không phải Iterable
```

**`Iterable<T>` differs from `Iterator<T>`:** `Iterable` provides a way to create an iterator via `iterator()`, while `Iterator` performs the retrieval of each element. Java for-each accepts an `Iterable` object, not an `Iterator` directly.

### About the `:` symbol

In a for-each loop, `:` can be roughly read as “in”:

```java
for (String name : names) {
    System.out.println(name);
}
```

Do not confuse `:` with the `;` of the traditional `for` loop:

```java
for (int i = 0; i < names.size(); i++) {
    System.out.println(names.get(i));
}
```

Both approaches can iterate over the same list, but their underlying mechanisms and the operations that can be performed conveniently are not completely identical.

## 3. Iterating Over Arrays: Both Primitive and Reference Types

Arrays are the first input group supported by Java for-each. Arrays **do not need to implement `Iterable`**; the compiler handles arrays according to a separate rule.

### 3.1. Primitive Arrays

```java
int[] temperatures = {28, 30, 31, 29};

int highest = Integer.MIN_VALUE;
for (int temperature : temperatures) {
    if (temperature > highest) {
        highest = temperature;
    }
}

System.out.println(highest); // 31
```

You can also iterate over `long[]`, `double[]`, `boolean[]`, `char[]`, and other primitive arrays:

```java
double[] prices = {12.5, 19.0, 7.25};
double total = 0;
for (double price : prices) {
    total += price;
}

char[] letters = {'J', 'a', 'v', 'a'};
for (char letter : letters) {
    System.out.print(letter);
}
// In ra Java
```

Iterating over `int[]` with `for (int n : array)` does not require boxing each element into `Integer`. Note that operations in the loop body may still need separate handling for integer overflow or floating-point precision errors, depending on the business logic.

### 3.2. Reference Arrays

```java
String[] cities = {"Hà Nội", "Đà Nẵng", "TP. Hồ Chí Minh"};

for (String city : cities) {
    System.out.println(city.toUpperCase());
}
```

If the array contains a `null` element, the loop variable on the corresponding iteration also receives `null`:

```java
String[] names = {"An", null, "Chi"};

for (String name : names) {
    if (name != null) {
        System.out.println(name.length());
    }
}
```

**A `null` element is different from a `null` array.** An array can exist and contain some `null` elements; if the array expression itself is `null`, for-each cannot iterate and will throw `NullPointerException` when evaluating the loop.

### 3.3. Empty Arrays

```java
int[] empty = {};
int count = 0;

for (int ignored : empty) {
    count++;
}

System.out.println(count); // 0
```

An empty array has length 0, so the loop body does not execute at all. There is no need to add a separate check condition just because the array might be empty.

## 4. Iterating Over `Iterable<T>`: List, Set, and Collections

The second input group of for-each is objects whose type implements `Iterable<T>`. `java.util.Collection<E>` extends `Iterable<E>`, so standard collections such as `List` and `Set` can be used directly.

```java
import java.util.List;
import java.util.Set;

List<String> languages = List.of("Java", "Kotlin", "Scala");
for (String language : languages) {
    System.out.println(language);
}

Set<Integer> uniqueIds = Set.of(10, 20, 30);
for (Integer id : uniqueIds) {
    System.out.println(id);
}
```

With `List`, the iteration sequence normally follows the element order of the list. With `Set`, **you must not assume an iteration order** if that set type does not guarantee order. For example, `HashSet` does not guarantee a specific iteration order, whereas `LinkedHashSet` preserves insertion order and `TreeSet` iterates according to its sorted order.

In the `Set.of(...)` example, the elements are unique, but this API does not guarantee iteration order; do not write tests or business logic that depend on the printed order.

### 4.1. Generics Make the Loop Variable Type-Safe

```java
List<Integer> scores = List.of(7, 8, 9);

for (Integer score : scores) {
    System.out.println(score + 1);
}
```

The compiler knows `scores` is `Iterable<Integer>`, so an element read from the iterator is used with type `Integer`, and when computing `score + 1`, Java automatically unboxes it to `int`.

If you write:

```java
// for (String score : scores) { } // Lỗi biên dịch
```

then the program violates the type contract: `Integer` cannot be assigned directly to `String`.

### 4.2. Iterating Over a Source With Only the `Iterable<T>` Interface

An API that only needs sequential iteration capability can declare a parameter of type `Iterable<T>` instead of requiring `List<T>`:

```java
static int totalLength(Iterable<String> values) {
    int result = 0;
    for (String value : values) {
        result += value.length();
    }
    return result;
}

int length = totalLength(List.of("An", "Bình")); // 2 + 4 = 6
```

Choosing `Iterable` keeps the contract focused on the needed capability: **iterating over elements**. The method does not need index access or to modify the collection. If you only need to read each item, you can increase flexibility with:

```java
static void printAll(Iterable<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

The wildcard `?` expresses that the method does not require a specific element type. This is a natural application of generics and for-each in modern Java.

## 5. Execution Mechanism: Arrays and Iterable Have Different Iteration Ways

Both expressions use the `for (T item : source)` syntax, but compile according to different rules.

### 5.1. For Arrays: Equivalent to an Index-Based Loop

```java
String[] names = {"An", "Bình"};

for (String name : names) {
    System.out.println(name);
}
```

Behaviorally, this can be understood as:

```java
String[] array = names;
for (int i = 0; i < array.length; i++) {
    String name = array[i];
    System.out.println(name);
}
```

This is an **illustrative model**, not a requirement that the compiler generate these exact lines of Java. The important point is that the array source is evaluated once for the loop; then elements are retrieved by ascending index from 0 to `length - 1`.

If the source expression has side effects, it is not called again on each iteration:

```java
static int[] generateNumbers() {
    System.out.println("Tạo mảng");
    return new int[] {1, 2, 3};
}

for (int number : generateNumbers()) {
    System.out.println(number);
}
// "Tạo mảng" chỉ được in một lần
```

### 5.2. For Iterable: Create an Iterator and Call `hasNext()`/`next()`

```java
List<String> names = List.of("An", "Bình");

for (String name : names) {
    System.out.println(name);
}
```

It can be thought of as equivalent to:

```java
java.util.Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

With an `Iterable`, Java obtains an iterator from `iterator()` and loops until `hasNext()` returns `false`. This explains why an `Iterator` itself is not directly accepted in the for-each syntax: it is not yet an `Iterable`.

The equivalence above illustrates sequential iteration; details such as generic types, compiler-generated variables, and variable scoping are handled by Java according to language rules.

### 5.3. Key Differences Worth Remembering

| Aspect | For-each on an Array | For-each on an Iterable |
| --- | --- | --- |
| Source structure | Array type, e.g., `int[]` or `String[]` | Object whose type implements `Iterable<T>` |
| How elements are retrieved | By array element index | Via `Iterator.next()` |
| Order | Ascending from index 0 | Determined by the `iterator()` implementation |
| Needs to implement `Iterable`? | No | Yes |
| Can be used on empty data? | Yes | Yes, if the iterator implementation is correct |
| Handling a `null` source | `NullPointerException` | `NullPointerException` |

## 6. Implementing Iterable Yourself to Use the for-each Syntax

A custom class can also appear after `:` if it implements `Iterable<T>` and returns an appropriate iterator.

For example, a sequence of integers from `startInclusive` to `endExclusive`, without needing to store all elements in advance:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntRange implements Iterable<Integer> {
    private final int startInclusive;
    private final int endExclusive;

    IntRange(int startInclusive, int endExclusive) {
        if (startInclusive > endExclusive) {
            throw new IllegalArgumentException("Khoảng không hợp lệ");
        }
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = startInclusive;

            @Override
            public boolean hasNext() {
                return current < endExclusive;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return current++;
            }
        };
    }
}
```

Used like standard collections:

```java
for (int n : new IntRange(2, 5)) {
    System.out.println(n);
}
// 2
// 3
// 4
```

This example intentionally keeps the range small to illustrate the mechanism. During value retrieval, `Integer` is boxed when `next()` returns and automatically unboxed when assigned to `int n`. When processing large quantities and performance-sensitive workloads, primitive-specialized APIs such as `IntStream.range(2, 5)` may be more suitable.

A good `Iterable` implementation needs to adhere to the `Iterator` contract: `hasNext()` indicates whether there is a next element; `next()` returns the element or throws `NoSuchElementException` when exhausted. Each call to `iterator()` in the example returns a new iterator, so the sequence can be iterated again.

You should not assume every `Iterable` implementation is repeatable: some sources are *one-shot* or depend on external resources/data streams. The ability to iterate multiple times is a specific contract of each implementation, not strictly guaranteed by the interface itself.

## 7. Nested Loops and Multidimensional Arrays

In Java, a two-dimensional array is typically an **array of arrays**. With `int[][]`, each element of the outer array has type `int[]`; therefore, two for-each loops are needed to iterate over each number:

```java
int[][] matrix = {
    {1, 2, 3},
    {4, 5},
    {6}
};

for (int[] row : matrix) {
    for (int value : row) {
        System.out.print(value + " ");
    }
    System.out.println();
}
// 1 2 3
// 4 5
// 6
```

Rows can have different lengths; there is no need to assume this is a rectangular matrix. The outer array can also contain a `null` row, in which case the inner loop will throw `NullPointerException`. If the data allows empty or `null` rows, check for them:

```java
for (int[] row : matrix) {
    if (row == null) {
        continue;
    }
    for (int value : row) {
        System.out.println(value);
    }
}
```

For-each helps focus on the contents of each row and each element. If you need row/column coordinates to modify `matrix[i][j]` or print indices, a standard `for` loop is easier to understand.

## 8. Iterating Over Map: Using `entrySet()`, `keySet()`, or `values()`

`Map<K, V>` **does not implement `Iterable`**, so you cannot write:

```java
java.util.Map<String, Integer> stock = java.util.Map.of(
        "book", 4,
        "pen", 10
);

// for (var entry : stock) { } // Không biên dịch: Map không phải Iterable
```

To iterate over each key–value pair, use `entrySet()`:

```java
for (java.util.Map.Entry<String, Integer> entry : stock.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
}
```

To iterate over only keys or values:

```java
for (String key : stock.keySet()) {
    System.out.println(key);
}

for (Integer quantity : stock.values()) {
    System.out.println(quantity);
}
```

**When both key and value are needed, prefer `entrySet()`** to directly access the pair currently being iterated. There is no need to loop over `keySet()` and call `get(key)` on every iteration when `entrySet()` is available.

The iteration order depends on the `Map` type. `HashMap` does not guarantee order; `LinkedHashMap` preserves order according to its contract; `TreeMap` iterates by key order. `Map.of(...)` (Java 9+) also does not promise a specific iteration order.

## 9. `break`, `continue`, `return`, and Variable Scope

For-each is a normal Java loop statement, so it supports control flow constructs:

### 9.1. `continue` Skips the Current Iteration

```java
int[] values = {-1, 0, 3, 5};

for (int value : values) {
    if (value <= 0) {
        continue;
    }
    System.out.println(value);
}
// 3
// 5
```

### 9.2. `break` Stops the Enclosing Loop

```java
String[] names = {"An", "Bình", "Chi"};

for (String name : names) {
    if (name.equals("Bình")) {
        System.out.println("Đã tìm thấy");
        break;
    }
}
```

### 9.3. `return` Exits the Executing Method

```java
static boolean containsNegative(int[] values) {
    for (int value : values) {
        if (value < 0) {
            return true;
        }
    }
    return false;
}
```

With nested loops, a plain `break` only exits the innermost loop. Java has labeled `break` when exiting an outer loop is needed; however, readable structures such as extracting into a method and using `return` should be preferred where appropriate.

The element variable declared in the loop header exists only within the scope of the loop statement and is assigned a value for each iteration. That variable cannot be used after the loop finishes:

```java
for (String name : names) {
    System.out.println(name);
}
// System.out.println(name); // Lỗi: name nằm ngoài phạm vi
```

## 10. Reassigning the Loop Variable Does Not Change Source Elements

This is one of the easiest points to misunderstand about enhanced for. With a primitive array:

```java
int[] numbers = {1, 2, 3};

for (int number : numbers) {
    number *= 10;
}

System.out.println(java.util.Arrays.toString(numbers));
// [1, 2, 3]
```

The variable `number` receives the **element value** in the current iteration. The assignment `number *= 10` only modifies the local variable; it does not write back to the array slot.

If you need to modify elements directly by position, use an index-based `for` loop:

```java
for (int i = 0; i < numbers.length; i++) {
    numbers[i] *= 10;
}

System.out.println(java.util.Arrays.toString(numbers));
// [10, 20, 30]
```

The same applies to reference arrays: reassigning the **local reference** does not change the reference stored in the array.

```java
String[] labels = {"a", "b"};

for (String label : labels) {
    label = label.toUpperCase();
}

System.out.println(java.util.Arrays.toString(labels));
// [a, b]
```

To replace the strings, use `labels[i] = labels[i].toUpperCase()` in an index-based `for` loop.

### Distinguishing from Mutating the State of a Referenced Object

If the element is a **mutable object**, the loop variable and the collection point to **the same object**, so calls that mutate state can be observed through the collection:

```java
final class Counter {
    int value;
    Counter(int value) { this.value = value; }
}

java.util.List<Counter> counters =
        new java.util.ArrayList<>(java.util.List.of(new Counter(1)));

for (Counter counter : counters) {
    counter.value += 5; // Thay đổi trạng thái của cùng đối tượng
}

System.out.println(counters.get(0).value); // 6
```

This difference stems from the semantics of a **local variable receiving a copy of the value**: for primitive types, it is a copy of the numeric value; for reference types, it is a copy of the reference to the object. Either way, reassigning the loop variable does not automatically update a slot in an array or collection.

## 11. Structural Modification of a Collection During Iteration: Points Requiring Caution

With many common collections, **adding or removing elements directly from the collection** while iterating with an iterator can cause the iterator to detect structural modification and throw `ConcurrentModificationException`. This is not a locking mechanism or a guarantee to detect every situation; many iterators are described as *fail-fast on a best-effort basis*.

Example to avoid:

```java
java.util.List<String> names =
        new java.util.ArrayList<>(java.util.List.of("An", "Bình", "Chi"));

// Không nên sửa cấu trúc trực tiếp trong enhanced for:
// for (String name : names) {
//     if (name.equals("Bình")) {
//         names.remove(name);
//     }
// }
```

Depending on the collection type, modification position, and iterator state, an error may appear; **do not rely on it definitely throwing an exception** to verify code correctness.

### 11.1. When You Want Conditional Removal: `removeIf`

Since Java 8, `Collection.removeIf` is the appropriate API for conditional removal on collections that support this operation:

```java
java.util.List<String> names =
        new java.util.ArrayList<>(java.util.List.of("An", "Bình", "Chi"));

names.removeIf(name -> name.startsWith("B"));
System.out.println(names); // [An, Chi]
```

For collections that do not support modification, such as the direct result of `List.of(...)`, a removal operation will throw `UnsupportedOperationException`. When removal is needed, use a mutable collection or create a copy first.

### 11.2. When You Need Control Over Removal: Use Iterator Directly

```java
java.util.List<Integer> numbers =
        new java.util.ArrayList<>(java.util.List.of(1, 2, 3, 4));

java.util.Iterator<Integer> iterator = numbers.iterator();
while (iterator.hasNext()) {
    if (iterator.next() % 2 == 0) {
        iterator.remove();
    }
}

System.out.println(numbers); // [1, 3]
```

Here `iterator.remove()` is a removal through **the very iterator currently iterating**. Not every iterator supports `remove()`; if unsupported, the method may throw `UnsupportedOperationException`. The choice depends on the specific collection and iterator contract.

**For-each does not give you direct access to the iterator generated by the compiler**, so if you need to call the iterator's `remove()` or control the iteration process based on specific state, write an explicit `while` loop with an iterator.

### 11.3. Do Not Equate All Collection Implementations

Some collections designed for concurrent programming have different iterator mechanisms, such as *weakly consistent* or snapshot. Therefore, you cannot assert that every structural modification during for-each causes an exception. Read the contract of the specific collection and use an appropriate thread-safe API if multiple threads access it concurrently.

## 12. Issues with null, Unboxing, Ordering, and Performance

### 12.1. Null Source Object

```java
java.util.List<String> names = null;

// for (String name : names) { } // Ném NullPointerException
```

If an API allows an absent source, handle it explicitly, for example by checking `names != null` or returning an empty collection per the contract. You should not silently treat `null` and an empty collection as having the same meaning when business logic needs to distinguish them.

### 12.2. Unboxing a Null Value

```java
java.util.List<Integer> values = new java.util.ArrayList<>();
values.add(10);
values.add(null);

// for (int value : values) {
//     System.out.println(value); // Có thể NPE tại phần tử null
// }
```

The variable `int value` requires Java to auto-unbox the `Integer` element. If the element is `null`, unboxing throws `NullPointerException`. When data may contain `null`, iterate using `Integer` and handle missing values:

```java
for (Integer value : values) {
    if (value == null) {
        continue;
    }
    System.out.println(value);
}
```

### 12.3. Do Not Assume the Order of Set/Map

Enhanced for only iterates in the order provided by the source. It does not automatically sort a list, set, or map. If a problem requires a deterministic order, choose a structure with a contracted order or sort a copy of the data using an appropriate API.

### 12.4. Iteration Cost Depends on the Structure

For-each on an array is typically equivalent to an index-access loop. With `Iterable`, the cost depends on the `iterator()` and `next()` implementations. Do not assume every `Iterable` supports random access or has a finite number of elements.

With linked lists, for-each is usually easy to understand and avoids an inefficient index-based traversal (such as repeatedly calling `get(i)` on a `LinkedList`). With large integer arrays, for-each keeps code readable without forcing element boxing. To optimize, measure on actual data and the target JVM; switching from a `for` loop to for-each **does not automatically guarantee** improved performance.

## 13. How Does It Differ from the `forEach(Consumer)` Method from Java 8?

In modern Java, you also encounter the call:

```java
java.util.List<String> names = java.util.List.of("An", "Bình");

names.forEach(name -> System.out.println(name));
```

This is the **method** `Iterable.forEach(Consumer<? super T>)` added in Java 8, different from the **language syntax**:

```java
for (String name : names) {
    System.out.println(name);
}
```

| Criterion | Statement `for (T x : source)` | Method `source.forEach(action)` |
| --- | --- | --- |
| Available since which version? | Java 5 | `Iterable.forEach` since Java 8 |
| Input | Array or `Iterable` | Object with a corresponding `forEach` method |
| Writing the processing body | Block of statements in the loop | `Consumer` / lambda / method reference |
| Direct `break` or `continue`? | Yes | Not directly applicable like a loop |
| `return` in the processing body | Returns from the enclosing method | `return` in a lambda only finishes that lambda invocation |
| Used directly with `int[]` | Yes | Arrays do not have an instance `forEach` method |

For example, finding the first element matching a condition can use `break`:

```java
String found = null;
for (String name : names) {
    if (name.startsWith("B")) {
        found = name;
        break;
    }
}
```

With `forEach` taking a lambda, you cannot write a `break` statement to exit the entire iteration process:

```java
// names.forEach(name -> {
//     if (name.startsWith("B")) break; // Không biên dịch
// });
```

Do not confuse `Iterable.forEach` with `Stream.forEach`. Stream is an API for processing data through a pipeline of operations and has its own semantics, especially when running in parallel; `Stream` is also **not** directly an `Iterable` for use with enhanced for syntax. Choose streams only when transformations or aggregations truly make the code clearer.

## 14. When to Use for-each, and When to Use Another Loop?

| Requirement | Appropriate Choice | Reason |
| --- | --- | --- |
| Sequentially read every array/collection element | Enhanced for | Concise, avoids manual index management. |
| Find the first element then stop | Enhanced for + `break` or `return` | Allows clear early termination. |
| Need to modify `array[i]` directly | Indexed `for` | Has the position to write back into the array. |
| Need indices, step size, or reverse iteration | Indexed `for`, or an appropriate iterator | Controls order and position. |
| Remove collection elements conditionally | `removeIf` or `Iterator.remove()` | Matches the contract for modification during iteration. |
| Iterate over a Map needing both keys and values | Enhanced for on `entrySet()` | Directly provides key–value pairs. |
| Need to process data via a chain of operations | Stream API when appropriate | `map`, `filter`, `reduce` operations can be easily combined. |
| Create a custom iterable data source | Implement `Iterable<T>` and `Iterator<T>` | Can be used with Java's for-each syntax. |

No single choice is always better. **Prefer the syntax that clearly expresses the operation the algorithm needs to perform**, then consider data source characteristics and performance requirements.

## 15. Complete Example: Aggregating Data with Arrays, List, and Map

The following Java 9+ program uses the same enhanced for syntax with a primitive array, a generic list, and a map's entry set. In this lesson, `List.of`/`Map.of` values are used for conciseness; these two APIs appeared in Java 9, while enhanced for syntax has existed since Java 5.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class EnhancedForDemo {
    static int sum(int[] values) {
        int result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }

    static List<String> filterByPrefix(
            Iterable<String> names, String prefix) {
        List<String> filtered = new ArrayList<>();
        for (String name : names) {
            if (name != null && name.startsWith(prefix)) {
                filtered.add(name);
            }
        }
        return filtered;
    }

    static void printStock(Map<String, Integer> stock) {
        for (Map.Entry<String, Integer> entry : stock.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }

    public static void main(String[] args) {
        int[] scores = {6, 7, 8, 9};
        System.out.println("Tổng điểm: " + sum(scores)); // 30

        List<String> names = List.of("An", "Bình", "Chi", "Bảo");
        List<String> selected = filterByPrefix(names, "B");
        System.out.println(selected); // [Bình, Bảo]

        Map<String, Integer> stock = Map.of("pen", 12, "book", 4);
        printStock(stock); // Thứ tự các dòng không được Map.of cam kết
    }
}
```

In this example:

1. `sum` uses an `int[]` array, so elements do not need to be converted to `Integer`.
2. `filterByPrefix` accepts `Iterable<String>`, so it is not tied specifically to `ArrayList` or `LinkedList`; the input data is only read.
3. `printStock` iterates over `stock.entrySet()` because `Map` is not directly an `Iterable`.
4. `List.of` does not accept `null`, but `filterByPrefix` still checks for `null` so it can work with `Iterable<String>` implementations that allow null elements.

The code can run in a file named `EnhancedForDemo.java`. To use with pure original Java 5, newer collection creation APIs must be replaced with corresponding initializations; enhanced for syntax and the `Iterable` interface have not changed in principle.

## 16. Common Errors and Misconceptions

| Mistake or Misconception | Correct Fact to Remember |
| --- | --- |
| Thinking for-each runs on any object with a `next()` method | The expression after `:` must be an **array** or statically implement **`Iterable`**. |
| Thinking arrays must implement `Iterable` | Arrays are supported specially by the language; they do not need to implement this interface. |
| Writing `for (var entry : map)` | `Map` does not implement `Iterable`; iterate over `entrySet()`, `keySet()`, or `values()`. |
| Assigning `item = ...` and expecting the source element to change | Only the local variable changes. To write back to an array/list, operate via position or an appropriate API. |
| Removing directly with `collection.remove(item)` inside for-each | Can invalidate the iterator; consider `removeIf` or `Iterator.remove()`. |
| Assuming every `Set` iterates in insertion order | Order is determined by the specific Set type; some types do not guarantee order. |
| Thinking an empty collection throws an error on for-each | An empty source is valid; the loop body simply does not run. |
| Thinking a `null` source and a `null` element are the same | A `null` source causes `NullPointerException`; a `null` element may be returned and needs separate handling. |
| Thinking for-each automatically boxes every `int[]` array | Iterating over a primitive array with an `int` variable does not require boxing. |
| Thinking `forEach(lambda)` is just another syntax for the same statement | It is an API method call, with differences in control flow and lambda handling. |
| Using `List.get(i)` to iterate over any List type without considering cost | Enhanced for is iterator-based and is usually more suitable for Lists without efficient random access. |

### Self-Check Exercises

**Question 1.** Why does the following code compile?

```java
int[] raw = {1, 2, 3};
for (int value : raw) {
    System.out.println(value);
}
```

**Answer:** Because arrays are directly supported by the enhanced for statement. `int[]` does not need to implement `Iterable`, and `int` values are read by index.

**Question 2.** Why can't you write `for (String value : iterator)` if `iterator` has type `Iterator<String>`?

**Answer:** `Iterator` is not an `Iterable`. For-each requires an array or a type implementing `Iterable`; iterate using `while (iterator.hasNext())` or use the `Iterable` object that originally created the iterator.

**Question 3.** Why does the following snippet still print `[2, 4]`?

```java
int[] values = {2, 4};
for (int value : values) {
    value++;
}
System.out.println(java.util.Arrays.toString(values)); // [2, 4]
```

**Answer:** `value` is a local variable holding a copy of the value read from the array. Reassigning `value` does not modify `values[i]`.

**Question 4.** What should be used to remove empty strings from an `ArrayList<String>`?

**Answer:** You can use `items.removeIf(String::isEmpty)` if all elements are guaranteed non-`null`; if `null` is allowed, the condition must handle it explicitly. When direct iterator control is needed, use a `while` loop and `iterator.remove()` on a supporting iterator.

**Question 5.** Why is `for (Map.Entry<K, V> e : map.entrySet())` valid, while `for (Map.Entry<K, V> e : map)` is not?

**Answer:** `map.entrySet()` returns a `Set<Map.Entry<K, V>>`, and `Set` implements `Iterable`. `Map` itself does not implement `Iterable`.

**Question 6.** When is an indexed `for` loop a clearer choice than enhanced for?

**Answer:** When you need to modify an element at a specific position, use the index in the result, iterate backwards, or use non-sequential steps.

**Question 7.** Can you assume that for-each on a `HashSet` will always return elements in the exact order they were inserted?

**Answer:** No. Iteration order is determined by `HashSet` and is not guaranteed to follow insertion order; use a structure with an appropriate ordering contract if business logic requires it.

## Key Takeaways

Enhanced for is a syntax for iterating over **arrays** and **`Iterable`** added in Java 5 and still practical in modern Java. With arrays, Java retrieves elements sequentially by index; with `Iterable`, Java uses the iterator provided by `iterator()`. Use for-each when the goal is **processing each element**, while remembering that reassigning the loop variable does not write back to the source, and structurally modifying a collection during iteration must obey the iterator's contract. Choose an indexed `for` loop, an explicit iterator, or specialized collection APIs when the problem requires operations that for-each does not express directly.
