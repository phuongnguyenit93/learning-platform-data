# Loop Variable Types and Element Type Conversions

## 1. Why Does the Type of the `for-each` Variable Matter?

**Enhanced for** (often called **for-each**) was introduced in Java 5 to iterate over each element of an **array** or an object whose type implements `Iterable`. On each iteration, an element is retrieved from the source and assigned to the **loop variable**. The type of this variable determines whether the assignment is valid, whether **boxing/unboxing** occurs, whether access to subtype-specific methods is lost, and what errors might be thrown at runtime.

```java
int[] values = {1, 2, 3};

for (long value : values) {
    System.out.println(value);
}
```

The snippet above is valid even though the array has `int` elements while the loop variable is `long`: Java performs a **widening primitive conversion** from `int` to `long` on each iteration. However, if the variable is `short`, the code does not compile because there is no automatic narrowing conversion from `int` to `short` in this context.

**Lesson Goal:** Read `for (Type item : source)` accurately; determine the static element type of `source`; distinguish valid conversions for arrays, `Iterable<E>`, and wildcards; recognize boxing/unboxing costs, `NullPointerException`, and practical limitations of the loop variable. These rules from Java 5 still apply in modern JDKs.

## 2. Syntax, Data Sources, and Element Types

Basic syntax:

```java
for (ElementType element : expression) {
    // Sử dụng element trong từng lượt.
}
```

The loop variable can be declared with `final` if you do not want the variable's value to be changed:

```java
for (final String name : names) {
    System.out.println(name);
}
```

In Java 5, the expression after `:` must have an **array** type or be compatible with **`java.lang.Iterable`**. `Iterable<E>` is the generic interface added alongside enhanced for; `Collection<E>`, `List<E>`, and `Set<E>` are all common sources. An individual `Iterator<E>` is **not** a direct source for enhanced for, because `Iterator` does not necessarily implement `Iterable`.

| Source Expression | Static Element Type Known by Compiler | Suitable Variable Examples |
| --- | --- | --- |
| `int[]` | `int` | `int`, `long`, `double`, `Integer` |
| `String[]` | `String` | `String`, `CharSequence`, `Object` |
| `List<Integer>` | `Integer` | `Integer`, `Number`, `Object`, `int`, `long` |
| `Iterable<String>` | `String` | `String`, `CharSequence`, `Object` |
| `List<? extends Number>` | An unknown type that is `Number` or a subtype | `Number`, `Object` |
| `List<? super Integer>` | An unknown type that is `Integer` or a supertype | `Object` |
| `List<?>` | An unknown type | `Object` |

The element type is determined from the **static type of the source expression**, not merely from the class of some arbitrary object contained inside. The loop variable may have a **wider** type than the element type if Java allows a safe conversion. It is not implicitly allowed to have a **narrower** type just because the actual runtime data happens to contain objects of that type.

### How Do `Iterable` and `Map` Differ?

A `Map<K, V>` does not directly implement `Iterable`; to iterate over key/value pairs, retrieve `entrySet()`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<String, Integer>();
counts.put("A", 2);
counts.put("B", 4);

for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    String key = entry.getKey();
    Integer count = entry.getValue();
    System.out.println(key + ": " + count);
}
```

In this example, each element of `entrySet()` has type `Map.Entry<String, Integer>`. The type `Map.Entry<K, V>` is the type of the loop variable; `String` and `Integer` are the generic type arguments of the entry itself.

## 3. Conversion Rules on Each Iteration

Think of enhanced for as semantically equivalent to:

1. Retrieving an element from the array or via `Iterator.next()`.
2. **Assigning** that element to the variable of the type declared after `for (`.
3. Executing the loop body with that variable.

Therefore, for a loop to be valid, there must be a **conversion accepted by Java in an assignment context** from the source element type to the loop variable type. The most useful cases:

| Conversion | Example in Enhanced For | Valid? |
| --- | --- | --- |
| Identity | `int` → `int`, `String` → `String` | Yes |
| Widening primitive | `int` → `long`, `char` → `int` | Yes |
| Widening reference | `Integer` → `Number`, `String` → `CharSequence` | Yes |
| Boxing | `int` → `Integer` | Yes |
| Boxing followed by reference widening | `int` → `Number` | Yes |
| Unboxing | `Integer` → `int` | Yes; a `null` element causes `NullPointerException` |
| Unboxing followed by primitive widening | `Integer` → `long` | Yes; a `null` element also causes an error |
| Primitive narrowing | `long` → `int` | Not automatic |
| Reference narrowing | `Number` → `Integer` | Not automatic |
| Primitive widening followed by boxing | `int` → `Long` | Not automatic |
| Unboxing a type that is not the appropriate wrapper | `Number` → `int` | No |

The invalid rows in the table are **compile-time** errors without a valid explicit conversion. You should not change the loop variable type by guessing from **values**, such as “all the numbers are small so it can be `short`”.

This is an application of **assignment conversion** in Java, including widening, boxing, unboxing, and certain valid conversion chains. Java does not automatically allow every multi-step chain that might seem “reasonable”.

## 4. With Primitive Arrays: Same Type, Wider Type, or Wrapper Variable

Primitive arrays directly hold primitive values, so enhanced for can read and convert each value according to assignment rules.

```java
public final class PrimitiveArrayLoop {
    public static void main(String[] args) {
        int[] data = {10, 20, 30};

        for (int value : data) { // int -> int
            System.out.println("int: " + value);
        }

        for (long value : data) { // int -> long: widening
            System.out.println("long: " + value);
        }

        for (Integer value : data) { // int -> Integer: boxing
            System.out.println("Integer: " + value);
        }

        for (Number value : data) { // int -> Integer -> Number
            System.out.println("Number: " + value.doubleValue());
        }
    }
}
```

In the last case, `int` is boxed into `Integer`, followed by a reference widening to be used under type `Number`. This is a **conversion of the element value** on each iteration; the original array still has type `int[]`.

The following declarations are invalid:

```java
long[] measures = {100L, 200L};
// for (int measure : measures) { } // Sai: long -> int là narrowing.

int[] counts = {1, 2};
// for (Long count : counts) { }     // Sai: int -> Long không phải
//                                 // phép gán tự động được hỗ trợ.
```

Another scenario: `char` can widen to `int` to read the UTF-16 code unit of a character:

```java
char[] letters = {'A', 'B'};
for (int codeUnit : letters) {
    System.out.println(codeUnit); // 65, 66
}
```

This example only illustrates the widening rule for `char`. Each `char` is **a UTF-16 code unit**, not implicitly corresponding to an entire Unicode code point; if handling characters outside the Basic Multilingual Plane, use an appropriate code-point iteration API.

## 5. With `Iterable<E>`: Type `E` Governs Reading

`Iterable<E>` provides `Iterator<E>`. When iterating over `List<Integer>`, the static element type is `Integer`; when iterating over `List<String>`, the element type is `String`.

```java
import java.util.Arrays;
import java.util.List;

public final class IterableTypes {
    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(1, 2, 3);

        for (Integer n : numbers) { // Integer -> Integer
            System.out.println(n);
        }

        for (Number n : numbers) { // Integer -> Number
            System.out.println(n.doubleValue());
        }

        for (Object n : numbers) { // Integer -> Object
            System.out.println(n);
        }

        for (int n : numbers) { // Integer -> int: unboxing
            System.out.println(n * 2);
        }

        for (long n : numbers) { // Integer -> int -> long
            System.out.println(n + 10L);
        }
    }
}
```

There is no requirement that the loop variable be **strictly equal** to `E`. The `Number` and `Object` variables in the example above are valid due to reference widening; `int` or `long` variables are valid due to appropriate unboxing.

### Why Can `List<Integer>` Be Iterated Using a `Number` Variable, Yet Not Assigned to `List<Number>`?

The two checks are different:

```java
List<Integer> numbers = Arrays.asList(1, 2);

// Không hợp lệ: generics là invariant.
// List<Number> other = numbers;

// Hợp lệ: MỖI PHẦN TỬ Integer có thể được gán cho Number.
for (Number value : numbers) {
    System.out.println(value.intValue());
}
```

Assigning `List<Integer>` → `List<Number>` would allow adding a `Double` into an `Integer` list, so Java rejects it. Enhanced for only **takes an `Integer` out and uses it as a `Number`**; it does not grant permission to add a `Number` into the list.

### What About a Loop Variable With a Narrower Type Than the Static Element?

```java
List<Number> values = Arrays.<Number>asList(
        Integer.valueOf(1), Double.valueOf(2.5));

// Không biên dịch: Number -> Integer cần narrowing reference.
// for (Integer number : values) { }

for (Number number : values) {
    System.out.println(number.doubleValue());
}
```

Even though the list above has an `Integer` element, the other element is a `Double`. More importantly, **even if the list only contains `Integer` at runtime**, the static type `List<Number>` does not allow inferring that all elements are `Integer`.

## 6. Boxing, Unboxing, and `null` Values

Boxing/unboxing is a Java 5 feature, yet it still carries cost and risk when using wrapper collections.

```java
import java.util.Arrays;
import java.util.List;

List<Integer> values = Arrays.asList(1, 2, 3);

int total = 0;
for (int value : values) { // Mỗi phần tử Integer được unbox thành int.
    total += value;
}
System.out.println(total); // 6
```

The type `List<Integer>` only promises that elements are **`Integer` or `null`** (if the collection allows it); it does not guarantee that every element is non-null. When iterating with a primitive variable, `null` will cause an error at the unboxing step:

```java
List<Integer> values = Arrays.asList(1, null, 3);

// Có thể ném NullPointerException ở phần tử thứ hai:
// for (int value : values) {
//     System.out.println(value);
// }

// Duyệt bằng wrapper rồi chủ động xử lý null:
for (Integer value : values) {
    if (value != null) {
        System.out.println(value.intValue());
    }
}
```

With a reference loop variable `Integer`, assigning `null` itself is valid; checking is only needed when calling `intValue()`. With an `int` variable, Java must unbox immediately before entering the loop body, so **an `if (value == null)` check inside the loop body cannot save that case**: an `int` variable cannot be `null`, and the error has already occurred.

**Choosing a type based on data:**

- If the source is `int[]` and you only need arithmetic calculations, use `int` or an appropriate primitive type to avoid unnecessary boxing.
- If the source is `List<Integer>` and is guaranteed not to contain `null` by API contract, an `int` variable can be convenient; unboxing still occurs.
- If the data may contain `null`, use `Integer` and handle it explicitly.
- When an `Integer` element is used under type `Number`, there is no automatic unboxing just because the loop variable is declared `Number`; unboxing only happens when the context actually requires a primitive value.

Additionally, `List<int>` is invalid because generic type arguments must be reference types. Primitive arrays like `int[]` still support for-each directly and are often suitable for tasks manipulating many primitive values.

## 7. Wildcards Change the Guaranteed Element Type

This is commonly encountered when designing methods that accept collections from multiple subclasses.

### `? extends Number` — Read as `Number`

```java
import java.util.Arrays;
import java.util.List;

public static double sum(Iterable<? extends Number> source) {
    double total = 0.0;

    for (Number number : source) {
        if (number == null) {
            throw new IllegalArgumentException("Không chấp nhận null");
        }
        total += number.doubleValue();
    }
    return total;
}

// Ví dụ lời gọi trong một phương thức:
List<Integer> ints = Arrays.asList(1, 2, 3);
List<Double> doubles = Arrays.asList(0.5, 1.5);

System.out.println(sum(ints));    // 6.0
System.out.println(sum(doubles)); // 2.0
```

The signature `Iterable<? extends Number>` accepts a source with `Number` elements or its subtypes. Inside the loop body, each element can be read as `Number`. You cannot write `for (Integer n : source)` because the hidden type might be `Double`.

The example uses `double` to illustrate arithmetic; for currency or specific decimal precision requirements, choose an appropriate numeric model (such as `BigDecimal`).

### `? super Integer` — Safely Read as `Object`

```java
List<? super Integer> target = new java.util.ArrayList<Number>();
target.add(Integer.valueOf(7)); // Hợp lệ: đích nhận Integer.

for (Object value : target) {
    System.out.println(value);
}

// Không biên dịch: phần tử có thể được lưu dưới kiểu Number hoặc Object.
// for (Integer value : target) { }
```

Because the wildcard `? super Integer` can represent `Integer`, `Number`, or `Object`, Java only guarantees that a retrieved element is assignable to `Object`. The fact that the list currently contains only an `Integer` does not change that rule.

### `List<?>` — Only Guaranteed to Read `Object`

```java
List<?> items = Arrays.asList("A", "B");

for (Object item : items) {
    System.out.println(item);
}

// Không biên dịch vì kiểu tĩnh của phần tử là một kiểu ẩn:
// for (String item : items) { }
```

| Source Type | Recommended Loop Variable | Reason |
| --- | --- | --- |
| `List<Integer>` | `Integer`, `Number`, `Object`, `int`, or `long` | Elements are known to be `Integer`. |
| `List<? extends Number>` | `Number` or `Object` | Only the upper bound is known. |
| `List<? super Integer>` | `Object` | Only known that elements have an unspecified supertype of `Integer`. |
| `List<?>` | `Object` | No specific upper bound known other than `Object`. |

**Do not confuse the two steps:** The wildcard determines **the static element type provided by `Iterable`**; while the loop variable type determines **which conversions are permitted** from that element type. This is why you need to look at both `source` and `ElementType` before drawing a conclusion.

## 8. Type Erasure and Retrieving Elements from `Iterator`

With `Iterable<E>`, enhanced for semantically uses `iterator()`, `hasNext()`, and `next()`. For example:

```java
List<String> names = Arrays.asList("An", "Bình");

for (String name : names) {
    System.out.println(name);
}
```

To visualize the iteration flow, you can write the equivalent:

```java
java.util.Iterator<String> it = names.iterator();
while (it.hasNext()) {
    String name = it.next();
    System.out.println(name);
}
```

The generic type `String` helps the compiler protect the assignment. Under Java 5's **type erasure** mechanism, the bytecode may require cast operations inserted by the compiler when retrieving objects from the iterator. If a collection's type contract is corrupted via unsafe code or unchecked operations, `ClassCastException` may arise during iteration.

You should not conclude that “for-each automatically casts any `Object` to `String`”. For instance, a `List<Object>` **cannot** be iterated with `for (String x : list)` merely because its elements happen to be strings:

```java
List<Object> mixed = Arrays.<Object>asList("A", "B");

// Lỗi biên dịch: Object không tự chuyển thành String.
// for (String s : mixed) { }

for (Object element : mixed) {
    System.out.println(element);
}
```

If you truly need to handle `String` separately in a mixed collection of objects, check the specific type before casting:

```java
for (Object element : mixed) {
    if (element instanceof String) {
        String text = (String) element;
        System.out.println(text.length());
    }
}
```

This syntax has worked since Java 5; **pattern matching for `instanceof`** standardized in Java 16 allows writing it more concisely on newer JDKs without changing the type conversion rules during iteration.

## 9. Does Modifying the Loop Variable Modify the Original Element?

**No.** The enhanced for variable is a local variable receiving **a copy of the element's value** on that iteration. With primitives, it is a copy of the value; with reference types, it is a copy of the **reference** pointing to the object.

### 9.1. Changing the Variable Value Does Not Update the Array

```java
int[] data = {1, 2, 3};

for (int value : data) {
    value *= 10; // Chỉ đổi biến cục bộ value.
}

System.out.println(java.util.Arrays.toString(data)); // [1, 2, 3]
```

To update each slot of the array, use an index:

```java
for (int i = 0; i < data.length; i++) {
    data[i] *= 10;
}
System.out.println(java.util.Arrays.toString(data)); // [10, 20, 30]
```

### 9.2. Reassigning a Reference Variable Does Not Change the List

```java
List<String> names = new java.util.ArrayList<String>();
names.add("an");
names.add("binh");

for (String name : names) {
    name = name.toUpperCase(); // Gán lại biến cục bộ, list không đổi.
}
System.out.println(names); // [an, binh]
```

If you need to replace all element values in a `List`, use an appropriate position-based update API or a transformation creating a new list. `List.replaceAll` was added in **Java 8**, so it is not Java 5 syntax or API.

### 9.3. However, You Can Still Modify the **State of the Referenced Object**

```java
List<StringBuilder> builders =
        new java.util.ArrayList<StringBuilder>();
builders.add(new StringBuilder("A"));
builders.add(new StringBuilder("B"));

for (StringBuilder builder : builders) {
    builder.append("!"); // Sửa chính đối tượng mà phần tử tham chiếu tới.
}

System.out.println(builders); // [A!, B!]
```

This differs from `builder = new StringBuilder("X")`, which only changes the local variable. Therefore, the phrase **“for-each is read-only”** must be understood accurately: the loop variable does not directly provide a slot to reassign the element, but it can reference an object whose state is mutable.

## 10. Common Compile-Time and Runtime Errors

| Situation | Error or Result | How to Handle |
| --- | --- | --- |
| `for (short x : intArray)` | Compile error: primitive narrowing | Use `int`/`long` or an explicit conversion with range checking. |
| `for (Integer x : List<Number>)` | Compile error: narrowing reference | Iterate using `Number`; check at runtime if a specific subtype is truly needed. |
| `for (int x : List<Number>)` | Compile error: `Number` is not a wrapper that can be directly unboxed | Use `Number` and then call an appropriate conversion method. |
| `for (Long x : intArray)` | Compile error: the chain int → long → Long is not automatically combined | Use `long` or explicit boxing after conversion. |
| `for (int x : listOfNullableInteger)` | `NullPointerException` when encountering `null` | Use an `Integer` variable and check for null before unboxing. |
| `for (String x : List<?>)` | Compile error: element is only guaranteed to be `Object` | Use `Object`, and check specific types if needed. |
| Iterating over an array/`Iterable` source whose value is `null` | `NullPointerException` before iterating elements | Check the source before the loop. |
| Structurally modifying an `ArrayList` via `list.add/remove` during iteration | May throw `ConcurrentModificationException` | Use `Iterator.remove`, a two-pass algorithm, or an appropriate API. |

### Note When a Collection Changes During Iteration

Incorrect example of structurally modifying an `ArrayList`:

```java
List<String> names = new java.util.ArrayList<String>();
names.add("A");
names.add("B");

// Không nên sửa trực tiếp cấu trúc list đang được duyệt như sau:
// for (String name : names) {
//     names.remove(name);
// }
```

`ArrayList` uses an iterator with a **fail-fast** mechanism when detecting structural modifications outside the iterator; detection is **best effort**, not an absolute guarantee at all times. When you need to remove elements while iterating, you can use an explicit iterator:

```java
java.util.Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if ("A".equals(name)) {
        iterator.remove();
    }
}
```

On Java 8+, `Collection.removeIf` is a concise choice when the problem is strictly conditional removal. This issue is a limitation of the **collection iteration and update mechanism**, not of choosing `String` or `Object` for the loop variable type itself.

## 11. Approximate Reading of How Enhanced For Is Executed

Enhanced for does not create a “new list type”. With **arrays**, the compiler organizes iteration by **index**; with **`Iterable`**, it iterates via **`Iterator`**. Two illustrative examples:

### Array

```java
int[] values = {3, 4};

for (long n : values) {
    System.out.println(n);
}

// Minh họa tương đương về ý nghĩa:
for (int i = 0; i < values.length; i++) {
    long n = values[i]; // int -> long.
    System.out.println(n);
}
```

### `Iterable`

```java
List<Integer> values = Arrays.asList(3, 4);

for (long n : values) {
    System.out.println(n);
}

// Minh họa tương đương về ý nghĩa:
for (java.util.Iterator<Integer> it = values.iterator();
        it.hasNext();) {
    long n = it.next(); // Integer -> int -> long.
    System.out.println(n);
}
```

This is a **semantic illustration**, not a claim that the compiler preserves the exact intermediate variable names or ordering of all internal details like handwritten code. The important rule is that there is an element retrieval step and a conversion step to assign to the loop variable on each iteration.

**Regarding performance:** Iterating over `int[]` with an `int` variable avoids boxing each element. Iterating over `List<Integer>` with an `int` variable requires unboxing; if data is large and code runs frequently, consider data structures and measure actual performance. Do not assume enhanced for is always faster or always slower than an indexed `for` loop: performance depends on the collection, iterator, JIT, and data access.

## 12. Practice Exercises and Solutions

### Exercise 1 — Choosing the Right Variable Type

Given:

```java
int[] counts = {2, 4, 6};
```

Determine which statements are valid:

| Statement | Result |
| --- | --- |
| `for (int x : counts) { }` | Valid: identity. |
| `for (long x : counts) { }` | Valid: widening primitive. |
| `for (Integer x : counts) { }` | Valid: boxing. |
| `for (Number x : counts) { }` | Valid: boxing then widening reference. |
| `for (short x : counts) { }` | Invalid: requires narrowing primitive. |
| `for (Long x : counts) { }` | Invalid: does not automatically widen primitive then box. |

### Exercise 2 — Predicting Errors Due to `null`

```java
List<Integer> values = Arrays.asList(5, null, 7);

for (int value : values) {
    System.out.println(value);
}
```

**Answer:** Prints `5` then throws `NullPointerException` when retrieving the second element because `null` is unboxed into `int`. If you want to skip missing values:

```java
for (Integer value : values) {
    if (value != null) {
        System.out.println(value);
    }
}
```

### Exercise 3 — Choosing Variables When Wildcards Are Present

Given:

```java
List<? extends Number> source = Arrays.asList(1, 2, 3);
List<? super Integer> destination =
        new java.util.ArrayList<Number>();
```

**Answer:** Iterate `source` with `Number` and `destination` with `Object`.

```java
for (Number number : source) {
    destination.add(Integer.valueOf(number.intValue()));
}

for (Object item : destination) {
    System.out.println(item);
}
```

Converting via `intValue()` in the example is an **explicit data-processing decision**, which may lose fractional parts if `source` contains `Double`. If you want to copy elements verbatim without changing values, design a generic method with `List<? extends T>` for the source and `List<? super T>` for the destination; the destination in this example only accepts `Integer`, so an arbitrary `Number` cannot be added.

### Exercise 4 — Writing a Method to Iterate Over Multiple Number Types

Requirement: iterate over an `Iterable` containing subtypes of `Number` and return the total number of elements without casting.

```java
public static int countNumbers(Iterable<? extends Number> numbers) {
    int count = 0;
    for (Number number : numbers) {
        count++;
    }
    return count;
}
```

The signature allows passing `List<Integer>`, `List<Double>`, or `List<Number>`. Because it only needs to count and does not use `Number` operations, a simpler practical signature is `Iterable<?>` with an `Object` variable; that reflects the principle of **not constraining types more tightly than necessary**.

### Exercise 5 — Loop Variable and Original Value

```java
String[] words = {"a", "b"};
for (String word : words) {
    word = word + "!";
}
System.out.println(java.util.Arrays.toString(words));
```

**Answer:** `[a, b]`. Reassigning `word` only changes the local variable. To change elements in the array, use an index and assign `words[i] = ...`.

### Self-Check Questions

1. **Can `List<Integer>` be iterated using a `long` variable?** Yes: `Integer` is unboxed to `int` and then widened to `long`.
2. **Can `int[]` be iterated using a `Long` variable?** Not via implicit conversion; `int` does not automatically widen and then box to `Long`.
3. **Does `for (Number n : List<Integer>)` turn the list into `List<Number>`?** No; only each retrieved element is used under type `Number`.
4. **Is `for (Integer n : List<? extends Number>)` valid?** No, because the actual element type could be `Double`.
5. **When does `NullPointerException` happen with `List<Integer>`?** When a `null` element is unboxed into a primitive variable like `int`.
6. **Does changing `n` inside `for (int n : array)` change the element in the array?** No.
7. **Can `Map<K,V>` be iterated directly with enhanced for?** No; typically `entrySet()`, `keySet()`, or `values()` is used.
8. **Are enhanced for and `Iterable.forEach` from the same Java milestone?** No; enhanced for syntax belongs to Java 5, while the `Iterable.forEach` method and lambdas belong to Java 8.

## 13. Applying in Modern Java

When reviewing a `for (Type element : source)` loop, check three points in order:

1. **What type does the source provide?** Primitive array, reference array, `Iterable<E>`, or `Iterable<? extends T>`? Can the source expression be `null`?
2. **What type does the loop variable require?** Is there a valid assignment between the element type and that variable type? Is there boxing/unboxing or potential information loss from explicit casting?
3. **What does the loop body do?** Read only, mutate the referenced object, or intend to modify the element slot? Might it encounter `null` or structurally modify the collection while iterating?

These principles do not change just because a project moves to a newer JDK. On Java 10+, you can declare `for (var element : source)` to infer the local variable type; on Java 8+, `Iterable.forEach`, lambdas, and Stream are available. These are syntax/API options added **after Java 5**. Explicit type declarations in enhanced for remain very useful when you want to clearly express conversion relationships or handle nullable data.

**Remember:** The enhanced for variable receives an element of a compiler-checked type; the conversion may be widening, boxing, unboxing, or a combination permitted by Java. Reasoning from the **static type of the source** before choosing the **type of the loop variable** helps avoid compile errors, `NullPointerException`, and misunderstandings about data mutability.

## References

1. [Java Language Specification — Section 14.14.2: The enhanced for Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.14.2): rules for source types, loop variables, and how enhanced for is translated for arrays/Iterable.
2. [Java Language Specification — Section 5.2: Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.2): conversions allowed when assigning a value.
3. [Java Language Specification — Section 5.1.7: Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.7) and [Section 5.1.8: Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.8): boxing, unboxing, and consequences when a value is `null`.
4. [Oracle Java Tutorials — The for Statement](https://docs.oracle.com/javase/tutorial/java/nutsandbolts/for.html): enhanced for loop syntax and differences from the classic loop.
5. [Javadoc — Iterable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Iterable.html) and [Iterator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Iterator.html): contracts of element iteration APIs.
6. [Oracle Java Tutorials — Wildcards and Subtyping](https://docs.oracle.com/javase/tutorial/java/generics/subtyping.html): meaning of element types when the source uses wildcards.
