# Combining Generics, Boxing, and for-each with Collections

Collections in modern Java commonly work together with three features introduced in Java 5: **generics** for element type checking, **autoboxing/unboxing** for converting between primitive types and wrappers, and **for-each** for concise, clear data iteration. When combined properly, code that processes lists and sets reduces type casting, becomes easier to read, and has fewer type errors. When combined carelessly, code can cause wrapper allocations, `NullPointerException`, overload confusion, or errors from modifying a collection while iterating.

A common example is `List<Integer>`: a collection cannot store `int` directly, because generic type arguments must be reference types. Java automatically boxes `int` into `Integer` when adding elements and unboxes when retrieving values into an `int` variable. For-each helps iterate through the list, yet the actual element is still a wrapper and can be `null`.

**Lesson objectives:** use generic collections with explicit types; understand boxing/unboxing at collection boundaries; use for-each to iterate over `List`, `Set`, and `Map`; handle null, overloading, and removal operations; choose appropriate primitive arrays or primitive streams when boxing needs to be reduced.

> The scope focuses on collection APIs still used in modern Java. Generics, boxing/unboxing, and for-each have existed since Java 5; some supporting syntax/APIs are noted by version: diamond operator (Java 7), lambdas, `removeIf`, and primitive streams (Java 8), `List.of` (Java 9). Do not rely on legacy collections such as `Vector` or `Hashtable` for new designs.

## 1. Generics help collections preserve the right type

Before generics, a collection could hold many kinds of objects and users had to cast when reading. With generics, the element type is declared at compile time:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("An");
names.add("Binh");

String first = names.get(0); // Không cần cast.

// names.add(Integer.valueOf(10)); // Lỗi biên dịch.
```

`List<String>` only accepts values compatible with `String`. The compiler catches adding an `Integer` before the program runs, and also allows `get` to return `String` without manual casting.

If no type argument is specified, the code may use a **raw type**:

```java
List values = new ArrayList();
values.add("hello");
values.add(Integer.valueOf(42));

String text = (String) values.get(0);
// String number = (String) values.get(1); // ClassCastException lúc chạy.
```

Raw types lose most of the type-checking benefits of generics and can generate unchecked warnings. In new code, declare the type argument explicitly:

```java
List<String> values = new ArrayList<String>();
```

Since Java 7, the diamond operator can be used so the compiler infers the type argument on the right-hand side:

```java
List<String> values = new ArrayList<>();
```

A generic type argument cannot be a primitive type:

```java
// Không hợp lệ:
// List<int> counts = new ArrayList<>();

// Hợp lệ:
List<Integer> counts = new ArrayList<>();
```

The reason is that Java generics work with reference types. When integers need to be represented in a `List`, `Set`, or `Map`, use the `Integer` wrapper; Java supports automatic conversion at appropriate positions.

## 2. Boxing and unboxing when adding to and reading from a collection

Autoboxing automatically converts a primitive value to its corresponding wrapper; unboxing extracts the primitive from the wrapper:

```java
List<Integer> scores = new ArrayList<>();

scores.add(10); // int -> Integer (boxing)
scores.add(20); // int -> Integer (boxing)

int first = scores.get(0); // Integer -> int (unboxing)
Integer second = scores.get(1); // Không cần unbox.

System.out.println(first + second); // 30
```

Semantically, the lines above are roughly equivalent to:

```java
scores.add(Integer.valueOf(10));
scores.add(Integer.valueOf(20));

int first = scores.get(0).intValue();
```

In practice, `Integer.valueOf` caches at least a certain range of values and the JVM can optimize some operations. One should not assume that every boxing operation always allocates a new object. Even so, `List<Integer>` still stores **references to wrappers**, not a primitive `int[]` array.

### 2.1. Iterating a collection with a primitive unboxes

```java
List<Integer> values = List.of(10, 20, 30); // List.of: Java 9

long total = 0L;
for (int value : values) {
    total += value; // Mỗi Integer được unbox sang int.
}
System.out.println(total); // 60
```

The variable `value` has type `int`, so each `Integer` element is unboxed when assigned to the loop variable. If you want to keep the wrapper, declare the loop variable as `Integer`:

```java
for (Integer value : values) {
    if (value != null) {
        System.out.println(value);
    }
}
```

Using a primitive keeps the computation part from holding wrappers in local variables, but the source collection still contains `Integer`. If the data is very large and purely numeric computation is on a hot path, consider `int[]`, `long[]`, or primitive streams instead of passing through many wrapper collections.

### 2.2. Unboxing null causes NullPointerException

A collection may contain `null` if the implementation and application contract allow it. When unboxing a null element, Java throws `NullPointerException`:

```java
List<Integer> readings = new ArrayList<>();
readings.add(12);
readings.add(null);
readings.add(18);

int total = 0;
for (int reading : readings) {
    total += reading; // NullPointerException tại phần tử null.
}
```

Clearly define the business meaning of `null`. If `null` means “no reading” and is allowed to be skipped:

```java
long total = 0L;
for (Integer reading : readings) {
    if (reading == null) {
        continue;
    }
    total += reading;
}
```

If null is invalid data, reject the input or report a specific error rather than silently skipping it. Do not automatically replace `null` with `0` if the two values have different meanings.

### 2.3. Comparing wrappers properly

Do not use `==` to compare the numeric values of two wrappers:

```java
Integer a = 1000;
Integer b = 1000;

System.out.println(a == b);      // Không nên dựa vào kết quả identity.
System.out.println(a.equals(b)); // true: so sánh giá trị.
System.out.println(a.intValue() == b.intValue()); // true.
```

`==` compares whether two references point to the same object. Wrapper caching can make some small values share identity, but that is not a rule for comparing numeric values. Use `equals` after checking for null, or unbox when certainly non-null.

## 3. For-each makes iterating collections clear

Enhanced for (for-each) was added in Java 5. For an object implementing `Iterable`, the syntax:

```java
for (Element element : collection) {
    // Xử lý element.
}
```

allows iterating over each element without manually managing indices or calling `Iterator` by hand.

### 3.1. Iterating a List

```java
List<String> tasks = new ArrayList<>();
tasks.add("validate");
tasks.add("persist");
tasks.add("notify");

for (String task : tasks) {
    System.out.println(task);
}
```

For-each is suitable when reading or processing each element in the collection's iterator order. For `List`, this order is usually the order of elements in the list.

### 3.2. Iterating a Set

```java
import java.util.HashSet;
import java.util.Set;

Set<String> roles = new HashSet<>();
roles.add("READER");
roles.add("EDITOR");
roles.add("ADMIN");

for (String role : roles) {
    System.out.println(role);
}
```

Do not assume `HashSet` iterates in insertion order or alphabetical order. If order matters, choose an appropriately ordered structure such as `LinkedHashSet` (preserves insertion order) or `TreeSet` (according to natural ordering/comparator).

### 3.3. Iterating a Map with entrySet

`Map` does not implement `Iterable`, so you cannot write `for (entry : map)` directly. The common way is to iterate over `entrySet()`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<>();
stock.put("BOOK", 12);
stock.put("PEN", 50);

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    String product = entry.getKey();
    Integer quantity = entry.getValue();
    System.out.println(product + ": " + quantity);
}
```

`entrySet()` provides each key/value pair. When both key and value are needed, this approach is usually more efficient and clearer than iterating over `keySet()` and calling `map.get(key)` for each key.

If only the values are needed, you can iterate over `values()`:

```java
for (Integer quantity : stock.values()) {
    System.out.println(quantity);
}
```

## 4. For-each works based on Iterable and arrays

For collections, the compiler uses the corresponding iterator mechanism. You can think of:

```java
for (String name : names) {
    System.out.println(name);
}
```

as conceptually equivalent to:

```java
for (java.util.Iterator<String> iterator = names.iterator();
     iterator.hasNext();) {
    String name = iterator.next();
    System.out.println(name);
}
```

This is a way of explaining the mechanism, not a claim that the compiler always emits the exact bytecode text as above. For arrays, for-each uses an index to read each element:

```java
int[] values = {3, 5, 8};
for (int value : values) {
    System.out.println(value);
}
```

For-each does not require the collection to be a `List`; any type compatible with the enhanced for mechanism (arrays or `Iterable`) can be used.

## 5. Combining generics, boxing, and for-each in a processing flow

Suppose a system receives a list of order quantities and needs to compute the sum and find values greater than a threshold. Use a generic collection for the data, for-each for iteration, and primitives for calculations:

```java
import java.util.ArrayList;
import java.util.List;

class OrderMetrics {
    public static void main(String[] args) {
        List<Integer> quantities = new ArrayList<>();
        quantities.add(2);
        quantities.add(5);
        quantities.add(8);

        long total = 0L;
        int aboveThreshold = 0;

        for (Integer quantity : quantities) {
            if (quantity == null) {
                throw new IllegalArgumentException("quantity must not be null");
            }

            int value = quantity; // Unboxing sau khi kiểm tra null.
            total += value;
            if (value > 4) {
                aboveThreshold++;
            }
        }

        System.out.println("total=" + total); // 15
        System.out.println("aboveThreshold=" + aboveThreshold); // 2
    }
}
```

This design has clear points:

- `List<Integer>` represents the list of quantities using the wrapper type because generic collections do not accept primitives.
- The `add(2)` operation automatically boxes the `int` value.
- For-each iterates over wrappers; the `quantity` variable is checked for null before unboxing.
- The sum variable uses `long` to reduce the risk of `int` overflow when adding many large values.
- The computation variables are primitives, avoiding re-boxing at every step.

If data must not be null, you can validate and reject at the data ingestion boundary so the subsequent loop is simpler.

## 6. Generics with wildcards when passing collections to methods

Generic type arguments are usually **invariant**. `List<Integer>` is not a subtype of `List<Number>`, even though `Integer` is a subtype of `Number`:

```java
List<Integer> integers = new ArrayList<>();

// Không hợp lệ:
// List<Number> numbers = integers;
```

If a method only reads values belonging to a type hierarchy, use the `? extends` wildcard:

```java
static double sumNumbers(List<? extends Number> values) {
    double total = 0.0;
    for (Number value : values) {
        if (value != null) {
            total += value.doubleValue();
        }
    }
    return total;
}

List<Integer> integers = List.of(1, 2, 3);
List<Double> decimals = List.of(1.5, 2.5);

System.out.println(sumNumbers(integers)); // 6.0
System.out.println(sumNumbers(decimals)); // 4.0
```

The method can read each element as a `Number`, but cannot add an arbitrary `Number` into `values`, because the actual list could be a `List<Integer>`.

If a method needs to **write** elements of type `Integer` into a collection capable of accepting `Integer`, use `? super Integer`:

```java
static void addDefaults(List<? super Integer> destination) {
    destination.add(10);
    destination.add(20);
}

List<Integer> integers = new ArrayList<>();
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

addDefaults(integers);
addDefaults(numbers);
addDefaults(objects);
```

The mnemonic rule is often called **PECS**:

- **Producer Extends:** a source providing data to read usually uses `? extends T`.
- **Consumer Super:** a destination receiving data to write usually uses `? super T`.

If a parameter both reads and writes the same specific type, using `List<T>` is usually clearer than a wildcard. Do not add wildcards just to make the signature look generic; base it on how the method uses the collection.

## 7. Overload pitfall when removing elements from List<Integer>

`List` has two overloads:

```java
boolean remove(Object value);
E remove(int index);
```

Therefore, for `List<Integer>`, the expression `remove(1)` selects the overload taking an **`int` index**, not the overload that removes the value `Integer(1)`:

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));

values.remove(1); // Xóa phần tử ở index 1: giá trị 20.
System.out.println(values); // [10, 30]

values.remove(Integer.valueOf(10)); // Xóa phần tử có giá trị 10.
System.out.println(values); // [30]
```

This is an interaction between overloading and boxing: the literal argument `1` has type `int`, so `remove(int)` matches directly. To remove by value, explicitly pass a wrapper or a variable of type `Integer`.

```java
Integer target = 30;
values.remove(target); // remove(Object), xóa giá trị tương ứng.
```

Similarly, APIs with primitive/wrapper overloads must be read according to the **static type of the argument**; do not assume the compiler will automatically infer business intent.

## 8. Do not modify collection structure directly inside for-each

For-each on a collection usually uses an iterator. If you change the structure of the collection directly inside the loop, some implementations may detect the change and throw `ConcurrentModificationException`:

```java
List<String> names = new ArrayList<>(
        List.of("An", "Binh", "Chi")
);

for (String name : names) {
    if (name.startsWith("A")) {
        names.remove(name); // Không an toàn; có thể ném ConcurrentModificationException.
    }
}
```

If you need to remove elements while iterating, you can use `Iterator.remove()`:

```java
import java.util.Iterator;

List<String> namesForIterator = new ArrayList<>(
        List.of("An", "Binh", "Chi")
);
Iterator<String> iterator = namesForIterator.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        iterator.remove();
    }
}
```

`Iterator.remove()` is only supported if the iterator and collection allow removal; some immutable collections or those that do not support remove will throw `UnsupportedOperationException`.

With Java 8 and later, you can use `removeIf`:

```java
List<String> namesForFilter = new ArrayList<>(
        List.of("An", "Binh", "Chi")
);
namesForFilter.removeIf(name -> name.startsWith("B"));
```

Do not treat `ConcurrentModificationException` as a multithreaded synchronization mechanism. It is a **fail-fast best-effort** behavior of many iterators; it helps detect certain improper structural modifications, but does not guarantee detection of all race conditions and does not replace thread-safe collections.

If multiple threads update data concurrently, use synchronization mechanisms or concurrent collections appropriate to the requirements. Iterators of some concurrent collections may be weakly consistent and not throw `ConcurrentModificationException` in the same way as regular collections.

## 9. When should boxing be avoided?

`List<Integer>` is convenient for general collection APIs, but when processing large amounts of data, boxing/unboxing can create extra memory overhead and indirect access. Choose the structure according to how the data is used:

| Need | Choice | Notes |
| --- | --- | --- |
| List of numbers needing add/remove, combined with `List` API | `List<Integer>` | Boxing when adding primitives; unboxing when computing |
| Array of numbers with clear size and positional access | `int[]` or `long[]` | Stores primitives directly, avoiding per-element wrappers |
| Sequential computation on an `int` sequence | `IntStream` (Java 8+) | Primitive stream with `map`, `filter`, `sum` |
| Sequential computation on a `long` sequence | `LongStream` (Java 8+) | Avoids boxing in primitive pipelines |
| Working with generic collections or APIs taking `Number` | Appropriate wrapper | Cannot use `List<int>` |

Primitive stream example:

```java
import java.util.stream.IntStream;

int[] values = {10, 20, 30};
long total = IntStream.of(values)
        .asLongStream()
        .sum();
System.out.println(total); // 60
```

`IntStream` was introduced in Java 8, allowing a sequence of integers to be processed without converting each value into an `Integer` in the pipeline. Streams still have coordination overhead; do not conclude that they are always faster than a `for` loop. Measure on actual workloads if performance is a key requirement.

## 10. Practical guidelines

1. **Declare generic types explicitly.** Prefer `List<Customer>` over raw `List`; do not rely on casts to defer type errors until runtime.
2. **Know where boxing/unboxing occurs.** `add(10)` into `List<Integer>` boxes; reading an element into an `int` variable unboxes. Watch out for null before unboxing.
3. **Use for-each for read operations.** This is a clear choice when indices are not needed and the collection structure is not modified.
4. **Use an iterator or appropriate removal API.** Do not call `list.remove(...)` directly inside for-each while iterating over that same list.
5. **Iterate a Map via `entrySet()` when both key and value are needed.** Use `values()` if only values are needed; use `keySet()` when only keys are needed.
6. **Use wildcards according to data direction.** `? extends T` to read from a source; `? super T` to write into a destination.
7. **Choose primitives when data is purely numeric and performance/memory matter.** Do not force primitives in every case if the API requires generic collections.
8. **Do not assume collection ordering.** Choose `List`, `LinkedHashSet`, `TreeSet`, or another implementation according to ordering requirements.
9. **Distinguish null from default values.** Null can represent missing data; do not replace it with 0 if business logic does not allow it.
10. **Do not treat fail-fast as thread safety.** Choose synchronization or concurrent collections when multiple threads access concurrently.

## 11. Practice exercises

### Exercise 1 — Boxing and unboxing

```java
List<Integer> scores = new ArrayList<>();
scores.add(7);
scores.add(8);

int first = scores.get(0);
long total = 0;
for (int score : scores) {
    total += score;
}
```

Identify the boxing and unboxing positions.

**Answer:** `scores.add(7)` and `scores.add(8)` box `int` to `Integer`; `scores.get(0)` returns `Integer` and then unboxes into `int first`; for-each with the `int score` variable unboxes each element.

### Exercise 2 — Null in for-each

```java
List<Integer> values = new ArrayList<>();
values.add(4);
values.add(null);
values.add(6);

for (int value : values) {
    System.out.println(value);
}
```

**Question:** why can the code throw `NullPointerException`? Fix it according to the policy of skipping null.

**Answer:**

```java
for (Integer value : values) {
    if (value != null) {
        System.out.println(value);
    }
}
```

### Exercise 3 — Removing by index or by value?

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));
values.remove(1);
```

**Question:** which element is removed? Write the statement to remove the value `10`.

**Answer:** `remove(1)` removes the element at index 1, which is `20`. Use `values.remove(Integer.valueOf(10))` to remove by value.

### Exercise 4 — Wildcard

A method only needs to read a list of arbitrary numbers extending from `Number`. Choose `List<? extends Number>` or `List<? super Number>`?

**Answer:** `List<? extends Number>` is appropriate because the method reads each element as a `Number`. If it needs to write `Number` values into a destination list capable of accepting `Number`, consider `List<? super Number>`.

### Exercise 5 — For-each and modifying a collection

**Question:** why should `list.remove(item)` not be called directly while doing for-each on that same `list`? State two appropriate approaches.

**Answer:** structural modification outside the iterator can cause a fail-fast iterator to throw `ConcurrentModificationException`. Use `Iterator.remove()` inside an iterator loop, or `removeIf(...)` from Java 8 when the removal condition can be expressed as a predicate.

## Key takeaways

- Generics help collections check element types at compile time; generic type arguments must be reference types, so use `Integer` instead of `int`.
- Adding primitives to a wrapper collection causes boxing; retrieving elements into primitive variables causes unboxing. Unboxing `null` throws `NullPointerException`.
- For-each iterates over arrays or `Iterable`; use `entrySet()` when both keys and values of a `Map` are needed.
- `List<Integer>.remove(1)` selects removal by index; use `remove(Integer.valueOf(1))` if you want to remove by value.
- Do not modify collection structure directly inside for-each; use an iterator or `removeIf` when appropriate. Fail-fast is not a synchronization mechanism.
- When processing large volumes, consider primitive arrays or primitive streams; choose based on API contracts and measure performance rather than optimizing by intuition.
