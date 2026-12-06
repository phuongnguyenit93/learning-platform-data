# Array Iteration vs. Iterable Iteration Mechanics

> **Chapter:** The for-each Loop  
> **Scope:** The `for (Type element : expression)` construct, introduced in Java 5, along with the two iteration mechanisms still applicable in modern Java: accessing each **array** element by index and retrieving elements of an **`Iterable`** through `Iterator`.

## 1. Lesson Objectives

After this lesson, you can:

- Recognize accurately when Java accepts the enhanced `for` syntax (often called **for-each**).
- Explain why a for-each loop iterates over arrays by **index**, while a loop over a collection calls **`iterator()`**, `hasNext()`, and `next()`.
- Distinguish the **loop element variable** from the storage location in an array or collection, avoiding misunderstandings when reassigning the variable.
- Write an `Iterable<T>` class that can be used directly with for-each.
- Choose the appropriate loop when indices, element removal, `null` handling, or iterating over large data are needed.

## 2. Common Syntax, Two Execution Mechanisms

Java 5 introduced the **enhanced `for`** syntax into the language:

```java
for (ElementType element : source) {
    // Xử lý từng phần tử
}
```

Here:

- `source` is an expression whose type is compatible with an **array** or `Iterable` (including classes implementing `Iterable` such as `List`, `Set`).
- `element` is a local variable assigned the element's value on each iteration.
- `ElementType` must be compatible with the element type inferred by the compiler.
- `source` is **evaluated once** at the start of the loop; Java does not re-evaluate that expression after each element.

Two examples that look similar:

```java
int[] scores = {10, 20, 30};

for (int score : scores) {
    System.out.println(score);
}

List<String> names = Arrays.asList("An", "Bình", "Chi");

for (String name : names) {
    System.out.println(name);
}
```

Yet underneath are two different rules:

```text
                              enhanced for
                                    │
                         Kiểu của biểu thức nguồn?
                                    │
                       ┌────────────┴────────────┐
                       │                         │
                     Mảng                     Iterable
                       │                         │
          Lưu tham chiếu mảng         Gọi source.iterator()
          Dùng chỉ số 0, 1, 2, ...    Kiểm tra hasNext()
          Lấy array[index]            Lấy next()
                       │                         │
                       └────────────┬────────────┘
                                    │
                       Gán giá trị vào biến phần tử
                       Thực thi thân vòng lặp
```

Key point: **arrays do not have to implement `Iterable`**, yet can still use for-each thanks to a separate branch in the language rules. Conversely, a `List` is not an array; it is iterated using an `Iterator` provided by `Iterable`.

## 3. Array Iteration: Java Uses an Implicit Index

### 3.1. Source Code and Equivalent Model

Short syntax:

```java
int[] numbers = {4, 8, 12};

for (int number : numbers) {
    System.out.println(number);
}
```

You can picture the compiler translating the loop into semantically equivalent code:

```java
int[] capturedArray = numbers; // Đánh giá biểu thức mảng một lần

for (int index = 0; index < capturedArray.length; index++) {
    int number = capturedArray[index];
    System.out.println(number);
}
```

In compiler-generated code, temporary variable names may differ, and the JVM/JIT may optimize execution. What to remember is that **the array is evaluated once, and elements are read in index order from 0 to `length - 1`**.

Because no `Iterator` is needed, for-each works directly with both primitive arrays and reference arrays:

```java
long[] ids = {100L, 200L};
for (long id : ids) {
    System.out.println(id);
}

String[] tags = {"java", "backend"};
for (String tag : tags) {
    System.out.println(tag);
}
```

This is especially useful for primitive arrays like `int[]`, because each element can be processed directly as an `int` without creating an `Integer` just to iterate.

### 3.2. Source Reference Is Evaluated Once

Consider:

```java
int[] original = {2, 4};
int[] replacement = {8, 16};

for (int n : original) {
    System.out.println(n);
    original = replacement;
}
```

The output is still:

```text
2
4
```

Because the loop has already retained the reference to the original array. Reassigning the `original` variable in the loop body does not change the array being iterated.

However, **modifying elements of the original array itself** can affect subsequent iterations, because each subsequent element is read from the array when reaching that index:

```java
int[] values = {1, 2, 3};

for (int n : values) {
    if (n == 1) {
        values[1] = 99;
    }
    System.out.println(n);
}
```

Output:

```text
1
99
3
```

The two examples illustrate two different things: **changing the variable pointing to the array** and **changing an element inside the array**.

### 3.3. Reassigning the Element Variable Does Not Write Back to the Array

```java
int[] values = {1, 2, 3};

for (int value : values) {
    value *= 10;
}

System.out.println(Arrays.toString(values)); // [1, 2, 3]
```

On each iteration, `value` receives **a copy of the primitive value** at the corresponding position. Reassigning `value` does not change `values[index]`.

To modify each element, use an index:

```java
for (int i = 0; i < values.length; i++) {
    values[i] *= 10;
}

System.out.println(Arrays.toString(values)); // [10, 20, 30]
```

For object arrays, the for-each variable receives **a copy of the reference** to the object; calling a method that mutates the object can cause observable changes, but reassigning the variable does not replace the element in the array:

```java
StringBuilder[] builders = {new StringBuilder("A")};

for (StringBuilder builder : builders) {
    builder.append("B");                   // Thay đổi đối tượng
    builder = new StringBuilder("Khác");   // Chỉ đổi biến cục bộ
}

System.out.println(builders[0]);          // AB
```

Therefore, distinguish between **mutating the state of the referenced object**, **replacing an element at a position**, and **reassigning the loop's local variable**.

### 3.4. Multidimensional Arrays Still Iterate Each Element of the Outer Array

A two-dimensional array in Java is actually an array containing sub-arrays. Therefore:

```java
int[][] matrix = {
    {1, 2},
    {3, 4, 5}
};

for (int[] row : matrix) {
    for (int cell : row) {
        System.out.print(cell + " ");
    }
    System.out.println();
}
```

Output:

```text
1 2
3 4 5
```

The outer loop retrieves each element of type `int[]`; the inner loop retrieves each `int`. Sub-arrays with different lengths still iterate normally.

## 4. Iterable Iteration: Java Uses Iterator

`Iterable<T>` is the standard interface defining the capability to **provide an iterator** to step through elements of type `T`. Its core component is:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
    // Lược bớt các phương thức khác có trên JDK hiện đại.
}
```

`Iterator<T>` provides two key traversal operations:

- `boolean hasNext()`: whether a next element exists.
- `T next()`: retrieves the next element while advancing the iterator's position.

Example:

```java
List<String> names = Arrays.asList("An", "Bình", "Chi");

for (String name : names) {
    System.out.println(name);
}
```

This can be visualized as:

```java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

This explains three characteristics:

1. `List` can be iterated with for-each because `List` extends `Collection`, and `Collection` extends `Iterable`.
2. How the next element is reached is determined by the **`Iterator` implementation**; it is not required to use indices.
3. The loop does not need to know whether data is stored in an array, linked list, tree, or custom structure.

In a for-each loop over an `Iterable`, the source expression and the call to obtain the iterator are performed once when the loop starts, and then `hasNext()` and `next()` are used on each iteration. This is the semantic model; the compiler may generate different bytecode from a handwritten `while` loop, especially when generics, casts, or autoboxing are involved.

### 4.1. Iterator Is a Stateful Traversal Object

`Iterator` typically maintains information about the current position during traversal. On each call to `next()`, that state is updated. If `next()` is called when no elements remain, standard implementations must throw `NoSuchElementException`.

```java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

This API is usable when you need to control advancing the iterator with custom logic, or when you need to use `Iterator.remove()` on an iterator that supports this operation.

**`Iterator<T>` by itself is not `Iterable<T>`.** The following snippet is invalid:

```java
Iterator<String> iterator = names.iterator();

// for (String name : iterator) { } // Sai: Iterator không phải array/Iterable
```

If you already have an `Iterator`, iterate using `while` or place it inside an `Iterable` with a clear lifecycle contract when genuinely necessary.

### 4.2. Iterating Over a List Does Not Mean Iterating by Index

`ArrayList` may support very fast indexed access, but a `LinkedList` calling `get(i)` repeatedly can be expensive because it must walk the list.

With the code:

```java
for (String name : names) {
    System.out.println(name);
}
```

Java uses `names.iterator()` per the `Iterable` contract; it does not automatically turn into `names.get(0)`, `names.get(1)`, ... just because the source has type `List`.

This makes for-each a good default choice for **sequential, read-only iteration** across many different collection types.

## 5. Comparing Array Iteration and Iterable Iteration Mechanics

| Criterion | Source is an Array | Source is `Iterable<T>` |
|---|---|---|
| Supported objects | `int[]`, `String[]`, `T[]`... | `List<T>`, `Set<T>`, collections, and custom types implementing `Iterable<T>` |
| Equivalent mechanism | Array reference + index `0..length - 1` | `iterator()` + `hasNext()` + `next()` |
| Calls `Iterator`? | No | Yes |
| Order | Ascending index | In the order defined by the source's iterator |
| Traversal state | Temporary index | Iterator object |
| Reading elements | `array[index]` | `iterator.next()` |
| Reassigning element variable | Does not write back into array | Does not change element in collection |
| Removing elements | Arrays have fixed length; values can be replaced by index | Depends on collection; can use iterator or specialized API |
| Concurrent modification error handling | No collection fail-fast iterator | Depends on iterator type: may be fail-fast, snapshot, weakly consistent... |
| Can iterate `null` as source? | No; causes `NullPointerException` | No; causes `NullPointerException` |

**Same syntax, different implementation.** Do not infer from arrays working with for-each that arrays are `Iterable`, or infer from for-each on `List` that the runtime always uses `get(i)`.

## 6. Implementing Iterable Yourself to Use with for-each

A non-collection type can still support for-each by implementing `Iterable<T>` and returning an appropriate `Iterator<T>`. For example, a sequence of integers from `startInclusive` up to before `endExclusive`:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntRange implements Iterable<Integer> {
    private final int startInclusive;
    private final int endExclusive;

    IntRange(int startInclusive, int endExclusive) {
        if (endExclusive < startInclusive) {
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
                return Integer.valueOf(current++);
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException(
                        "IntRange không hỗ trợ xóa phần tử");
            }
        };
    }
}
```

Usage:

```java
IntRange range = new IntRange(3, 6);

for (int number : range) {
    System.out.println(number);
}
```

Output:

```text
3
4
5
```

Points to note:

- `iterator()` returns **a new iterator** on each call, so with this `IntRange` multiple independent traversals can be performed.
- `hasNext()` checks the condition for remaining elements; `next()` returns the element and updates `current`.
- `next()` throws `NoSuchElementException` if called after the last element, complying with the `Iterator` contract.
- `remove()` is unsuitable for a formula-generated sequence; reporting unsupported is a clear choice.
- The element type of `Iterable` is `Integer`. A loop declaring an `int` variable will **unbox** `Integer` to use the primitive type.

The snippet above uses the `Iterable`/`Iterator` mechanism from Java 5 and `@Override` syntax supported in modern Java; no Stream or lambda is needed. However, `Iterable` itself does not guarantee that *every implementation* can be iterated multiple times: how iterators are created and traversal semantics depend on the specific class's contract. This example intentionally creates a new iterator to support repeated traversal.

## 7. Type Checking and Autoboxing During Iteration

Concise syntax does not eliminate compiler type checking.

### 7.1. Primitive Arrays

```java
int[] values = {1, 2, 3};

for (int value : values) {
    System.out.println(value);
}
```

The array's elements already have type `int`. If you choose a variable of a different type, Java's type conversion rules must permit the corresponding assignment; for example, `long` can receive an `int`:

```java
for (long value : values) {
    System.out.println(value);
}
```

### 7.2. Iterable Parameterized With Reference Types

`Iterable<T>` uses a type parameter, and generic type arguments are **reference types**, not primitive types. Hence `Iterable<int>` is invalid; use `Iterable<Integer>`.

```java
List<Integer> values = Arrays.asList(1, 2, 3);

for (int value : values) {
    System.out.println(value); // Unboxing Integer -> int
}
```

If there is a `null` element, unboxing to `int` causes `NullPointerException`:

```java
List<Integer> values = Arrays.asList(1, null, 3);

// for (int value : values) { ... }
// Ném NullPointerException khi tới phần tử null.
```

When `null` is a value that must be handled, keep the loop variable as `Integer` and check before using:

```java
for (Integer value : values) {
    if (value != null) {
        System.out.println(value.intValue());
    }
}
```

### 7.3. Wildcards and Element Types

```java
Iterable<?> items = Arrays.asList("Java", 42, true);

for (Object item : items) {
    System.out.println(item);
}
```

Here the compiler only guarantees that each element can be read as `Object`; it cannot assume every element is a `String`. If an API needs `String`-specific operations, declare `Iterable<String>` or validate the data type appropriately.

If using raw `Iterable` instead of `Iterable<?>`, code may still run, but loses some type-checking benefits. Prefer parameterized types or purpose-appropriate wildcards.

## 8. Data Sources That Do Not Support for-each Directly

Enhanced `for` works with **arrays** or **objects whose type appropriately implements `Iterable`**. An object that has a method named like `iterator()` without implementing `Iterable` does not automatically become a valid source for for-each.

### 8.1. Map Is Not Iterable

`Map<K, V>` does not implement `Iterable`. Choose an appropriate view:

```java
Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
stock.put("pen", 3);
stock.put("notebook", 5);

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
}

for (String key : stock.keySet()) {
    System.out.println(key);
}

for (Integer quantity : stock.values()) {
    System.out.println(quantity);
}
```

`entrySet()`, `keySet()`, and `values()` return collection views that can be traversed using an iterator. Traversal order depends on the `Map` type; with `LinkedHashMap` in this example, traversal order follows insertion order.

### 8.2. Iterator Is Not Iterable

`Iterator<T>` represents an already-started traversal process, whereas `Iterable<T>` provides a way to obtain an iterator. Do not write `for (T x : anIterator)` when the variable only has type `Iterator<T>`.

### 8.3. Stream Is Also Not Iterable

`Stream<T>` from Java 8 does not implement `Iterable<T>`. Use a Stream terminal operation when wanting pipeline processing, or convert to a collection when repeated iteration is genuinely needed. `Stream` also has a single-use contract, so do not treat it like a repeatable collection.

With an array, you do not need to convert it into a collection just to use for-each:

```java
String[] tags = {"a", "b"};
for (String tag : tags) {
    System.out.println(tag);
}
```

Especially with primitive arrays, hastily converting to a collection can cause boxing or create a structure different from what was intended.

## 9. Structurally Modifying a Collection While Iterating

This is the most error-prone practical aspect when using for-each on an `Iterable`.

### 9.1. Changing the Loop Variable Does Not Change Elements Stored in a List

```java
List<String> names = new ArrayList<String>(
        Arrays.asList("An", "Bình"));

for (String name : names) {
    name = name.toUpperCase(); // Chỉ thay biến cục bộ
}

System.out.println(names); // [An, Bình]
```

If you need to replace individual positions, use `List`'s index-writing API or `ListIterator.set(...)` when appropriate. With a `Set`, there is no index to replace elements like a list.

### 9.2. Do Not Arbitrarily Remove Directly From ArrayList While Using for-each

```java
List<String> names = new ArrayList<String>(
        Arrays.asList("An", "Bình", "Chi"));

for (String name : names) {
    if ("An".equals(name)) {
        names.remove(name); // Không an toàn trong vòng lặp này
    }
}
```

Common collection iterators such as `ArrayList` have a mechanism to detect unexpected structural modifications (*fail-fast*) and usually throw `ConcurrentModificationException` on the next iterator use. You should not rely on the exception **definitely** appearing to catch every modification: fail-fast is a best-effort detection mechanism, not a thread synchronization guarantee.

**The right way when needing removal during iteration:** use an explicit iterator with `Iterator.remove()` if the iterator supports it:

```java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if ("An".equals(name)) {
        iterator.remove();
    }
}

System.out.println(names); // [Bình, Chi]
```

`Iterator.remove()` (if supported) removes the last element returned by `next()`, while giving the iterator a chance to update its internal state. Not every iterator supports `remove()`; `UnsupportedOperationException` may occur.

With many modern collections, when you only need conditional removal, `removeIf` (Java 8 and above) often expresses the intent concisely:

```java
names.removeIf(name -> name.startsWith("B"));
```

Support and mutability still depend on the specific collection. For-each fits best when the loop body **processes elements without altering the structure of the source being iterated**.

### 9.3. Iterators Have Different Consistency Strategies

Not every `Iterable` uses a fail-fast iterator:

- `ArrayList` normally uses a fail-fast iterator to detect structural modifications outside the iterator.
- `CopyOnWriteArrayList` has a snapshot-based iterator, so it does not reflect updates occurring after the iterator is created.
- `ConcurrentHashMap` provides a *weakly consistent* iterator, allowing traversal under concurrent modification with weak consistency semantics.

These strategies are **implementation/contract characteristics of the collection**, not automatic features of the for-each syntax. When multiple threads access data concurrently, choose the appropriate data structure and concurrency rules; simply writing for-each does not create thread safety.

## 10. When to Use for-each, and When to Use Another Loop?

| Need | Recommended Choice | Reason |
|---|---|---|
| Iterate and process all elements of an array | For-each | Concise, implicitly follows ascending index order |
| Iterate all elements of a `Collection` | For-each | Based on `Iterable`, no need to know storage structure |
| Modify `array[i]` or need array position | Indexed `for` | Need to write to a specific position |
| Need indices of a `List` supporting efficient random access | Indexed `for` | Actively access `get(i)`/`set(i)` |
| Iterate `LinkedList` sequentially | For-each or iterator | Avoids costly repeated `get(i)` calls |
| Remove elements from a collection during iteration | Explicit `Iterator` or `removeIf` when suitable | Performs the operation through a supporting API |
| Precisely control the number of `next()` calls | `while` with `Iterator` | Actively advance the iterator |
| Need a filter, transform, aggregate pipeline | Stream API when suitable | Expresses a chain of operations rather than manipulating each element directly |

These choices are design guidelines, not mandatory rules. When an operation is very simple and no index is needed, for-each is usually the most readable. When data structure modification is needed, the source type and iterator contract matter more than syntactic brevity.

## 11. Complete Compilable Example

Create the file `EnhancedForMechanicsDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;

public final class EnhancedForMechanicsDemo {

    static final class IntRange implements Iterable<Integer> {
        private final int start;
        private final int endExclusive;

        IntRange(int start, int endExclusive) {
            if (endExclusive < start) {
                throw new IllegalArgumentException("Khoảng không hợp lệ");
            }
            this.start = start;
            this.endExclusive = endExclusive;
        }

        @Override
        public Iterator<Integer> iterator() {
            return new Iterator<Integer>() {
                private int current = start;

                @Override
                public boolean hasNext() {
                    return current < endExclusive;
                }

                @Override
                public Integer next() {
                    if (!hasNext()) {
                        throw new NoSuchElementException();
                    }
                    return Integer.valueOf(current++);
                }

                @Override
                public void remove() {
                    throw new UnsupportedOperationException(
                            "Không thể xóa phần tử khỏi IntRange");
                }
            };
        }
    }

    public static void main(String[] args) {
        // Nhánh mảng: duyệt ngầm qua chỉ số.
        int[] values = {1, 2, 3};
        for (int value : values) {
            value *= 10; // Chỉ thay bản sao biến cục bộ.
        }
        System.out.println("after local assignment = "
                + Arrays.toString(values));

        for (int i = 0; i < values.length; i++) {
            values[i] *= 10; // Ghi trực tiếp vào mảng.
        }
        System.out.println("after indexed update = "
                + Arrays.toString(values));

        // Nhánh Iterable: duyệt qua iterator().
        List<String> names = new ArrayList<String>(
                Arrays.asList("An", "Bình", "Chi"));

        for (String name : names) {
            System.out.println("name = " + name);
        }

        // Iterable do ứng dụng tự triển khai.
        for (int number : new IntRange(3, 6)) {
            System.out.println("range = " + number);
        }

        // Khi xóa trong lúc duyệt, điều khiển iterator trực tiếp.
        Iterator<String> iterator = names.iterator();
        while (iterator.hasNext()) {
            String name = iterator.next();
            if ("Bình".equals(name)) {
                iterator.remove();
            }
        }
        System.out.println("remaining = " + names);

        // Map cần một collection view.
        Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
        stock.put("pen", 3);
        stock.put("notebook", 5);

        for (Map.Entry<String, Integer> entry : stock.entrySet()) {
            System.out.println(entry.getKey() + " = " + entry.getValue());
        }
    }
}
```

Expected output:

```text
after local assignment = [1, 2, 3]
after indexed update = [10, 20, 30]
name = An
name = Bình
name = Chi
range = 3
range = 4
range = 5
remaining = [An, Chi]
pen = 3
notebook = 5
```

The example uses `Iterable`, `Iterator`, generics, enhanced `for`, and autoboxing from Java 5, while remaining suitable to run on modern JDKs. `IntRange` returns a new iterator each time; the array is updated by index; the list has an element removed via the iterator itself; and `Map` is traversed via `entrySet()`.

## 12. Situations Requiring Attention

### 12.1. A `null` Source Causes NullPointerException

```java
int[] numbers = null;

// for (int n : numbers) { } // NullPointerException

Iterable<String> words = null;

// for (String word : words) { } // NullPointerException
```

With an array, the error occurs when accessing the length or elements of a `null` array; with an `Iterable`, the error occurs when calling `iterator()` on a `null` reference. These are two different places, yet neither can begin iteration. If the source can be `null`, handle it according to the application contract before the loop.

### 12.2. A `null` Element Is Different from a `null` Source

```java
String[] words = {"Java", null, "JVM"};

for (String word : words) {
    if (word != null) {
        System.out.println(word.toUpperCase());
    }
}
```

An array is a valid object even if it contains `null` elements. A collection can also contain `null` elements if the implementation allows it; handle them when calling methods or unboxing.

### 12.3. Order on Iterable Is Determined by the Source

```java
Set<String> set = new HashSet<String>();
set.add("B");
set.add("A");

for (String value : set) {
    System.out.println(value);
}
```

Do not assume `HashSet` yields elements in the exact order added. If the application needs a stable order, use a collection with an appropriate ordering contract, such as `LinkedHashSet` for insertion order or `TreeSet` for sorted order.

### 12.4. `break` and `continue` Work Normally

```java
for (int number : new int[]{1, 2, 3, 4}) {
    if (number == 2) {
        continue;
    }
    if (number == 4) {
        break;
    }
    System.out.println(number);
}
```

Output:

```text
1
3
```

There is no need to manually call `hasNext()` or update an index for `break` and `continue` to work. However, for-each does not give direct access to the underlying iterator object to call `remove()`.

## 13. Practice Exercises

### Exercise 1 — Rewrite an Array Loop

Given the code:

```java
int[] temperatures = {24, 27, 29};

for (int temperature : temperatures) {
    System.out.println(temperature);
}
```

Write an equivalent standard indexed `for` loop, ensuring the source expression only needs to be evaluated once. Explain why no `Iterator` is needed.

**Hint:**

```java
int[] captured = temperatures;
for (int i = 0; i < captured.length; i++) {
    int temperature = captured[i];
    System.out.println(temperature);
}
```

### Exercise 2 — Predict Array Modification

```java
int[] values = {5, 6, 7};

for (int x : values) {
    x += 100;
}

System.out.println(Arrays.toString(values));
```

What is the output? Fix the program so the elements actually increase by 100.

**Answer:** Still `[5, 6, 7]`, because `x` is only a local variable. Use `for (int i = 0; i < values.length; i++) values[i] += 100;` to update the array.

### Exercise 3 — Write Your Own Iterable for an Even Sequence

Write `EvenRange implements Iterable<Integer>` for even numbers from 2 to 10. Usage interface as follows:

```java
for (int even : new EvenRange()) {
    System.out.println(even);
}
```

Ensure:

- `iterator()` returns a new iterator so it can be iterated again.
- `hasNext()` stops at the right time.
- `next()` throws `NoSuchElementException` when finished.

**Hint:** Start from `current = 2`, increment `current += 2` after each `next()`.

### Exercise 4 — Fix the Error When Removing Elements

What is wrong with the following snippet?

```java
List<Integer> ids = new ArrayList<Integer>(
        Arrays.asList(1, 2, 3, 4));

for (Integer id : ids) {
    if (id % 2 == 0) {
        ids.remove(id);
    }
}
```

**Answer:** Modifying the structure of `ArrayList` directly while the for-each iterator is iterating. Use `Iterator<Integer>` with `iterator.remove()` when encountering an even number, or `removeIf` on Java 8 and above if the collection supports it.

### Exercise 5 — Identify the Traversal Branch

Determine how Java handles each line:

```java
int[] a = {1, 2};
List<Integer> b = Arrays.asList(1, 2);

for (int x : a) { }
for (int x : b) { }
```

**Answer:** With `a`, Java uses the array and an implicit index. With `b`, Java uses the `Iterator<Integer>` provided by `List` and unboxes each `Integer` to `int` when assigning to variable `x`.

## 14. Key Takeaways

- Enhanced `for` from Java 5 supports **two source types**: arrays and `Iterable`. Both sources share similar syntax, yet have different execution mechanisms.
- **Arrays** are iterated via an array reference and an implicit index. **`Iterable`** is iterated via `iterator()`, `hasNext()`, and `next()`.
- The source expression is evaluated **once** at the start of the loop. Reassigning the element variable does not change stored elements; to change by position, use an appropriate API.
- `Iterator` is not automatically `Iterable`; `Map` is also not `Iterable`. When iterating over a `Map`, choose `entrySet()`, `keySet()`, or `values()`.
- Do not arbitrarily modify a collection's structure inside for-each. If removal during iteration is necessary, use an explicit iterator with `remove()` when supported, or an appropriate collection API.
- Traversal order, mutability, and behavior when multiple threads access concurrently depend on **the source's contract**, not guaranteed by for-each itself.
- All of these fundamental rules continue to apply in modern Java, even though Java later added Stream, lambdas, `var`, and many convenient collection APIs.

### References

- [Java Language Specification — The Enhanced `for` Statement (Section 14.14.2)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2).
- [Java API — `Iterable<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html) and [`Iterator<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html).
- [Java API — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html), [`ArrayList<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html), [`LinkedHashMap<K, V>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html).
