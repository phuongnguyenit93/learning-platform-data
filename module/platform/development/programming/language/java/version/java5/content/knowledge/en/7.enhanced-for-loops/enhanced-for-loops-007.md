# Effects of Reassigning the Loop Variable

## 1. Problem: Why Does the Array Stay Unchanged Even After Assigning a New Value?

The **for-each** loop (*enhanced for*) appeared in Java 5 and remains a popular way to iterate over arrays, `Iterable`, and collections in modern Java. Its syntax is concise:

```java
for (KiểuPhầnTử item : nguồn) {
    // Xử lý item
}
```

However, a very common misconception is thinking that **reassigning the `item` variable will write back to the source element**. Look at this:

```java
int[] scores = {5, 7, 9};

for (int score : scores) {
    score = score + 1;
}

System.out.println(java.util.Arrays.toString(scores));
// [5, 7, 9] — mảng không đổi
```

This holds true even though the loop actually ran three iterations. On each iteration, `score` is a **local variable receiving the value read out of an array slot**. The statement `score = score + 1` only reassigns the local variable; it is not a `scores[i] = ...` statement.

General rule to remember:

> Reassigning the element variable in for-each **does not automatically replace the element** in the array or collection being iterated. If the variable holds a reference to a mutable object, calling a method that mutates **the state of that object** can affect the object held by the source.

These are two different kinds of operations: **reassigning a reference variable** and **mutating object state through a reference**.

### Lesson Objectives

After this lesson, you can:

1. Explain how the element variable is assigned on each for-each iteration.
2. Distinguish the assignment `item = ...` from updating `array[i]` or `list.set(i, ...)`.
3. Identify the difference between primitive types, wrappers, immutable strings, and objects with mutable state.
4. Understand why modifying an object's property is observable from the collection even though reassigning the variable has no such effect.
5. Choose an indexed loop, `List.replaceAll`, or `ListIterator.set` to replace elements explicitly.
6. Know the effect of `final` and the *effectively final* rule when a for-each variable is used by a lambda.

## 2. The Loop Variable Is a Local Variable, Not an “Alias” of the Data Slot

With an array:

```java
String[] names = {"An", "Bình"};

for (String name : names) {
    System.out.println(name);
}
```

You can visualize the iteration process with a standard `for` loop:

```java
String[] array = names;

for (int i = 0; i < array.length; i++) {
    String name = array[i];
    System.out.println(name);
}
```

This is a behaviorally close model, not source code that the compiler is required to generate. On each iteration, **an element's value is assigned to the variable `name`**. This variable is scoped to the loop statement and is not a direct reference to the `array[i]` slot.

When writing:

```java
for (String name : names) {
    name = "Khác";
}
```

you change **the value of the local variable `name`**; elements `names[0]` and `names[1]` remain unchanged.

### Read and Write Model

| Expression | Where Is Data Read From? | On Assignment, What Changes? |
| --- | --- | --- |
| `String name = names[i]` | Array slot `names[i]` | Local variable `name` receives a copy of the reference value. |
| `name = "Khác"` | New value is a reference to the string | Only the `name` variable changes. |
| `names[i] = "Khác"` | Array slot identified by `i` | The array slot `names[i]` itself is replaced. |
| `list.set(i, "Khác")` | Position `i` of a modifiable list | Replaces the element in the list when the operation is supported. |

Java passes and assigns values **by value**. For primitive types, the value is a number/boolean/character; for reference types, the copied value is **a reference to the object**, not a new copy of the entire object.

## 3. Reassigning a Variable of Primitive Type

### 3.1. Direct Assignment and Compound Assignment

```java
int[] quantities = {2, 4, 6};

for (int quantity : quantities) {
    quantity = 100;
}

System.out.println(java.util.Arrays.toString(quantities));
// [2, 4, 6]
```

Operations such as `quantity++`, `quantity *= 2`, or `quantity += 10` also only compute and update the **loop variable**:

```java
double[] prices = {10.0, 20.0};

for (double price : prices) {
    price *= 1.1;
    System.out.println(price); // 11.0 rồi 22.0 (có thể thể hiện sai số floating point)
}

System.out.println(java.util.Arrays.toString(prices));
// [10.0, 20.0]
```

The fact that the value changed when printed **inside** the loop does not prove the source was modified. To check the real effect, inspect the array itself **after looping**.

### 3.2. Properly Modifying Array Slots Using Indices

To double every element:

```java
int[] quantities = {2, 4, 6};

for (int i = 0; i < quantities.length; i++) {
    quantities[i] *= 2;
}

System.out.println(java.util.Arrays.toString(quantities));
// [4, 8, 12]
```

The difference lies on the left-hand side of the assignment: `quantities[i]` identifies the **array slot** to write to, whereas `quantity` in for-each is only a local variable.

Since Java 8, `Arrays.setAll` can also update a primitive array directly via a function of the index:

```java
int[] quantities = {2, 4, 6};

java.util.Arrays.setAll(quantities, i -> quantities[i] * 2);

System.out.println(java.util.Arrays.toString(quantities));
// [4, 8, 12]
```

`Arrays.setAll` mutates the passed-in array itself; it does not merely return a new result set. Choose transformation rules clearly and avoid relying on unnecessary side effects inside the value-generating function.

### 3.3. For-each Does Not “Directly Reference” a Primitive Element

An `int[]` array stores `int` values. When using `for (int value : values)`, reading elements does not require boxing to `Integer`. The variable `value` is an independent `int` variable on the iteration being processed, so writing to it has no mechanism to alter the array.

## 4. Reassigning a Reference-Type Variable: Source Elements Still Keep Old References

With reference objects, behavior is similar at the level of **the slot storing the reference**:

```java
String[] names = {"An", "Bình"};

for (String name : names) {
    name = name.toUpperCase();
}

System.out.println(java.util.Arrays.toString(names));
// [An, Bình]
```

`String.toUpperCase()` returns a string representing the transformed content. Whether the method returns the current object in some cases or returns a new object, the statement `name = ...` still only changes **the `name` variable**, without reassigning the slot in the array.

The same happens with a `List<String>`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Bình"));

for (String name : names) {
    name = "Thay thế";
}

System.out.println(names); // [An, Bình]
```

Even a **modifiable** list like `ArrayList` does not change elements just because we reassign the for-each variable. Collection mutability and variable assignment semantics are two separate issues.

### An Example With a New Object

```java
final class Item {
    final int id;

    Item(int id) {
        this.id = id;
    }
}

List<Item> items = new ArrayList<>(List.of(new Item(1), new Item(2)));

for (Item item : items) {
    item = new Item(99);
}

System.out.println(items.get(0).id); // 1
System.out.println(items.get(1).id); // 2
```

`new Item(99)` may create a new object, but the new object is only assigned to the local variable `item`. The list still keeps the references stored previously. Those new objects are not placed into the list merely by this assignment.

## 5. Mutating an Object's State Differs From Reassigning a Reference

The most important distinction appears when the source contains objects **with mutable state**:

```java
final class Counter {
    private int value;

    Counter(int value) {
        this.value = value;
    }

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}

List<Counter> counters = new ArrayList<>(
        List.of(new Counter(1), new Counter(3))
);

for (Counter counter : counters) {
    counter.increment();
}

System.out.println(counters.get(0).value()); // 2
System.out.println(counters.get(1).value()); // 4
```

Here, the reference in the `counter` variable and the reference in the list point to **the same `Counter` object**. The `increment()` method mutates that object's state, so callers looking through the list also see the new state.

Conceptual diagram:

```text
Trước khi gán lại biến:
list[0] ──► Counter(value=1)
local   ───► Counter(value=1)  (cùng một đối tượng)

Gọi local.increment():
list[0] ──► Counter(value=2)
local   ───► Counter(value=2)

Nếu gọi local = new Counter(99):
list[0] ──► Counter(value=2)
local   ───► Counter(value=99) (đối tượng khác)
```

This is the distinction between **mutating the object** and **changing the reference variable**:

- `counter.increment()` mutates the object referenced by both the variable and the collection.
- `counter = new Counter(99)` changes where the local variable points; the element in the collection still points to the old object.

### Combining Both Operations in One Loop

```java
for (Counter counter : counters) {
    counter.increment();       // Có tác động lên đối tượng trong danh sách
    counter = new Counter(99); // Không thay tham chiếu lưu trong danh sách
    counter.increment();       // Chỉ sửa đối tượng mới mà biến đang trỏ tới
}
```

After the iteration, the old objects in the list are only affected by the first `increment()` call. The final call affects the new object that is not in the collection.

**Design note:** just because an object is mutable does not mean it should always be mutated directly inside a loop. If the object is shared across parts of a program, mutating state can cause side effects. Immutable types generally reduce this risk; when wanting to change immutable data, create new values and then update the source via an intentional operation.

## 6. Wrappers and String: Operations Usually Create New Values for the Local Variable

Wrappers such as `Integer`, `Long`, `Double`, and `Boolean` are immutable classes. When using them in for-each, assignment does not write back to the collection:

```java
List<Integer> scores = new ArrayList<>(List.of(5, 7, 9));

for (Integer score : scores) {
    score++; // unboxing, cộng 1, boxing rồi gán lại biến score
}

System.out.println(scores); // [5, 7, 9]
```

The expression `score++` reads the `Integer` value, auto-unboxes to `int`, performs addition, and then boxes the result to reassign to the `Integer` variable. There is no automatic call to `List.set`.

The same applies to `String`:

```java
List<String> labels = new ArrayList<>(List.of("a", "b"));

for (String label : labels) {
    label += "!";
}

System.out.println(labels); // [a, b]
```

`String` is immutable; the `+=` operator creates a concatenated string result and reassigns the `label` variable. If the data needs updating, we must replace elements in the list another way.

### Risk of Unboxing null

```java
List<Integer> values = new ArrayList<>();
values.add(null);

// for (Integer value : values) {
//     value++; // Ném NullPointerException khi unboxing null
// }
```

Even if the intent is only to modify the local variable, `value++` still must unbox. For elements that can be `null`, check or explicitly disallow null values in the source data.

## 7. Special Case: Multidimensional Arrays and Row Variables

Java arrays can contain **sub-arrays**, for example `int[][]`. With for-each:

```java
int[][] matrix = {
    {1, 2},
    {3, 4}
};

for (int[] row : matrix) {
    row = new int[] {9, 9}; // Chỉ thay biến row
}

System.out.println(java.util.Arrays.deepToString(matrix));
// [[1, 2], [3, 4]]
```

The variable `row` is **a copy of the reference** to the sub-array. Assigning another array to `row` does not change `matrix[0]` or `matrix[1]`.

However, you can still modify **elements inside the referenced sub-array**:

```java
for (int[] row : matrix) {
    row[0] = 99; // Sửa trực tiếp mảng con
}

System.out.println(java.util.Arrays.deepToString(matrix));
// [[99, 2], [99, 4]]
```

`row[0]` is an actual data slot inside the sub-array. The difference between `row = ...` and `row[0] = ...` is analogous to reassigning a reference versus mutating an object's state.

To replace **an entire row** of the matrix, you need the index of the outer array:

```java
for (int i = 0; i < matrix.length; i++) {
    matrix[i] = new int[] {i, i + 1};
}

System.out.println(java.util.Arrays.deepToString(matrix));
// [[0, 1], [1, 2]]
```

Sub-arrays can have different lengths; if there is a `null` row, `row[0] = ...` will cause `NullPointerException`. Handle this case if the input allows null rows.

## 8. Properly Replacing List Elements: Indices and `List.replaceAll`

With a modifiable `List`, the clearest way to update an element at a position is calling `set(index, newValue)`:

```java
List<String> names = new ArrayList<>(List.of("an", "binh"));

for (int i = 0; i < names.size(); i++) {
    names.set(i, names.get(i).toUpperCase());
}

System.out.println(names); // [AN, BINH]
```

The signature `List.set(int, E)` replaces the element at the specified index and returns the old element. It only works if the implementation supports this replacement operation.

### 8.1. Transforming Every Element with `replaceAll`

Since Java 8, `List.replaceAll(UnaryOperator<E>)` provides a direct way to express the intent “replace all elements according to a transformation function”:

```java
List<String> names = new ArrayList<>(List.of("an", "binh"));

names.replaceAll(String::toUpperCase);

System.out.println(names); // [AN, BINH]
```

With numeric data:

```java
List<Integer> scores = new ArrayList<>(List.of(5, 7, 9));

scores.replaceAll(score -> score + 1);

System.out.println(scores); // [6, 8, 10]
```

Unlike `score++` in for-each, `replaceAll` performs the operation of **replacing the list's own elements** with the result of the function applied to each element, according to the API contract.

With immutable or unmodifiable lists such as a list from `List.of(...)`, calling `replaceAll` can throw `UnsupportedOperationException`. Create a modifiable copy when needed:

```java
List<String> original = List.of("an", "binh");
List<String> copy = new ArrayList<>(original);
copy.replaceAll(String::toUpperCase);

System.out.println(original); // [an, binh]
System.out.println(copy);     // [AN, BINH]
```

### 8.2. Note on Null Policy and Mutability

If the input can contain `null`, `String::toUpperCase` will cause `NullPointerException` when applied to a null element. You can express the policy explicitly:

```java
List<String> names = new ArrayList<>();
names.add("an");
names.add(null);

names.replaceAll(name -> name == null ? null : name.toUpperCase());
System.out.println(names); // [AN, null]
```

All update methods must follow the collection's contract; do not assume all `List` implementations support `set` or `replaceAll`.

## 9. When an Explicit Iterator Is Needed: `ListIterator.set`

For-each on `Iterable` uses an iterator, but does not directly expose the iterator variable to call advanced methods. With a modifiable `List`, `ListIterator.set` can replace **the element just returned** by `next()` or `previous()`:

```java
List<String> names = new ArrayList<>(List.of("an", "binh"));
java.util.ListIterator<String> it = names.listIterator();

while (it.hasNext()) {
    String current = it.next();
    it.set(current.toUpperCase());
}

System.out.println(names); // [AN, BINH]
```

`ListIterator.set` is permitted when the corresponding iterator and list support that operation. By contract, calling `set` must obey the iterator's state, e.g., there must be an element just returned via `next()`/`previous()` appropriately. If the list/iterator does not support modification, `UnsupportedOperationException` may occur.

Unlike:

```java
for (String name : names) {
    name = name.toUpperCase(); // Chỉ sửa biến cục bộ
}
```

`it.set(...)` is an operation that **updates the element in the list** per the iterator contract.

If the task only needs uniform transformation, `replaceAll` is usually more concise. `ListIterator` is suitable when needing positional control, bidirectional traversal, or specific iterator operations.

## 10. Reassigning Elements Differs From Adding or Removing Elements During Iteration

When trying to change source data, learners may try calling `add` or `remove` directly on the collection inside for-each:

```java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

// Không nên:
// for (Integer value : values) {
//     values.add(value + 10);
// }
```

**Adding or removing** is a structural modification of the collection, different from **replacing an element at an existing position**. With many common collections, the iterator may detect structural modifications outside the iterator and throw `ConcurrentModificationException`. The *fail-fast* mechanism is not guaranteed to catch every case, nor is it used to synchronize multiple threads.

If needed:

- **Replace an element:** use `List.set`, `List.replaceAll`, or `ListIterator.set` when supported.
- **Remove elements conditionally:** use `Collection.removeIf` (Java 8+) on a modifiable collection or `Iterator.remove` when the iterator supports it.
- **Add elements to a collection while iterating:** depending on the problem, create a separate result list or use a specialized API and specific iterator contract.

Example of filtering and creating a new collection:

```java
List<Integer> source = List.of(1, 2, 3, 4);
List<Integer> doubledEven = new ArrayList<>();

for (int value : source) {
    if (value % 2 == 0) {
        doubledEven.add(value * 2);
    }
}

System.out.println(source);      // [1, 2, 3, 4]
System.out.println(doubledEven); // [4, 8]
```

The code above does not modify the collection being iterated, so the loop's meaning is transparent. For `Map`, if you want to update values by key, use APIs like `computeIfPresent` or `replaceAll` per the `Map` contract, instead of expecting reassigning a `Map.Entry` variable in for-each to change map entries.

## 11. `final` and *Effectively Final* With the for-each Variable

In Java, the element variable of enhanced for can be declared `final`:

```java
int[] values = {1, 2, 3};

for (final int value : values) {
    System.out.println(value);
    // value = value + 1; // Lỗi biên dịch: biến final
}
```

`final` **forbids reassigning the local variable** on each iteration. For a reference-type variable, it does not automatically make the object immutable:

```java
List<StringBuilder> builders = new ArrayList<>();
builders.add(new StringBuilder("A"));
builders.add(new StringBuilder("B"));

for (final StringBuilder builder : builders) {
    builder.append("!"); // Hợp lệ: thay trạng thái đối tượng
    // builder = new StringBuilder("X"); // Lỗi: final
}

System.out.println(builders); // [A!, B!]
```

If you do not want the object's state mutated, use an immutable type, a read-only API, or design a contract disallowing mutation. Simply placing `final` on the reference variable is not enough.

### 11.1. Lambdas and *Effectively Final* Variables

Since Java 8, a lambda can only use a local variable from an enclosing scope if that variable is `final` or **effectively final** (assigned an initial value and never reassigned according to Java's rules).

```java
List<String> names = List.of("An", "Bình");
List<Runnable> jobs = new ArrayList<>();

for (String name : names) {
    jobs.add(() -> System.out.println(name));
}

jobs.forEach(Runnable::run); // An rồi Bình
```

Each enhanced for iteration has its own element variable; a lambda can capture that iteration's variable value when it is not reassigned. Not every lambda executes immediately at the time it is created.

The snippet below **does not compile**:

```java
// for (String name : names) {
//     name = name.toUpperCase();
//     jobs.add(() -> System.out.println(name));
// }
```

Because `name` was reassigned, it no longer satisfies the *effectively final* requirement for lambda capture. You can use a new local variable **initialized once** per iteration:

```java
for (String name : names) {
    String upper = name.toUpperCase();
    jobs.add(() -> System.out.println(upper));
}
```

Each `upper` is never reassigned, so it can be captured. A lambda does not change array or list contents just because it uses an element variable.

**Note:** *effectively final* only concerns **variable reassignment**; it does not forbid mutating the state of a mutable object. A lambda capturing a reference and then calling a mutating method on the object can still create side effects; be mindful when handling concurrency.

### 11.2. The `var` Syntax in for-each

Since Java 10, `var` can be used for the element variable if the compiler can infer the type:

```java
for (var name : List.of("An", "Bình")) {
    System.out.println(name);
}
```

Using `var` **does not change** semantics: `name` is still a local variable, and `name = ...` still does not automatically update the source element. If Java 5 syntax compatibility is needed, use an explicit type such as `String`.

## 12. Distinguishing Variable Reassignment From Transformation via Stream

Modern APIs sometimes create a **new** result collection instead of modifying the source directly. For example:

```java
List<String> source = List.of("an", "binh");

List<String> upper = source.stream()
        .map(String::toUpperCase)
        .collect(java.util.stream.Collectors.toList());

System.out.println(source); // [an, binh]
System.out.println(upper);  // [AN, BINH]
```

`stream().map(...)` expresses a per-element transformation, and in this example the result is collected into a new list. This differs from `List.replaceAll`, which updates elements inside the target list itself.

| Code | Changes Source Elements? | Meaning |
| --- | --- | --- |
| `for (String s : list) { s = s.toUpperCase(); }` | No | Only reassigns a local variable. |
| `list.set(i, newValue)` | Yes, if the list supports `set` | Replaces the element at a specific index. |
| `list.replaceAll(String::toUpperCase)` | Yes, if the list supports it | Transforms and replaces each element at the source. |
| `list.stream().map(...).collect(...)` | No, if the lambda is pure and only collects into a new result | Creates a new result from the transformation. |
| `for (Mutable x : list) { x.mutate(); }` | Can change object state | Does not replace the element reference, yet mutates the referenced object. |

Stream API and `List.replaceAll` from Java 8 remain widely used. When the requirement is **creating a new dataset**, prefer explicit transformation operations; when the requirement is **modifying data in place**, use APIs with a direct update contract.

## 13. Complete Modern Java Example: Contrasting the Effects

The following program runs on Java 9+ and illustrates three behaviors: assigning primitive variables, assigning reference variables, and mutating objects; then updating the data itself using appropriate APIs.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class EnhancedForReassignmentDemo {
    static final class Task {
        private String title;

        Task(String title) {
            this.title = title;
        }

        void rename(String newTitle) {
            this.title = newTitle;
        }

        String title() {
            return title;
        }
    }

    public static void main(String[] args) {
        int[] scores = {1, 2, 3};
        for (int score : scores) {
            score *= 10;
        }
        System.out.println(Arrays.toString(scores)); // [1, 2, 3]

        for (int i = 0; i < scores.length; i++) {
            scores[i] *= 10;
        }
        System.out.println(Arrays.toString(scores)); // [10, 20, 30]

        List<String> labels = new ArrayList<>(List.of("a", "b"));
        for (String label : labels) {
            label = label.toUpperCase();
        }
        System.out.println(labels); // [a, b]

        labels.replaceAll(String::toUpperCase);
        System.out.println(labels); // [A, B]

        List<Task> tasks = new ArrayList<>(
                List.of(new Task("first"), new Task("second"))
        );

        for (Task task : tasks) {
            task.rename(task.title() + "!");
            task = new Task("not-in-list");
        }

        System.out.println(tasks.get(0).title()); // first!
        System.out.println(tasks.get(1).title()); // second!
    }
}
```

Step-by-step explanation:

1. The for-each pass over `scores` only modifies the `score` variable; the array stays `[1, 2, 3]`.
2. The indexed loop writes directly into `scores[i]`; the array becomes `[10, 20, 30]`.
3. Reassigning `label` only modifies the local variable; `labels` stays `[a, b]`.
4. `labels.replaceAll(...)` invokes the list's element-replacement operation; the result is `[A, B]`.
5. `task.rename(...)` mutates the state of the object whose reference the list holds; whereas `task = new Task(...)` only changes the local reference. Therefore, the list holds two objects named `first!` and `second!` respectively.

The snippets use `List.of` (Java 9+) and `replaceAll` (Java 8+). The fundamental rules about for-each variables and assignment have existed since Java 5 and have not changed in modern Java.

## 14. Common Errors and Misconceptions

| Misconception | Reality and How to Handle |
| --- | --- |
| “`item = newValue` in for-each will modify the source.” | It only reassigns the local variable. Use `array[i] = ...`, `List.set`, or an element-replacement API if needed. |
| “`item++` changes the element in `List<Integer>`.” | With wrappers, unboxing/computing/boxing only reassigns the `item` variable. |
| “Mutating an object via the for-each variable also has no effect.” | If the variable still references the same mutable object, state-mutating calls are visible through the collection. |
| “Assigning a new array to `row` will replace a row in `int[][]`.” | Only changes the `row` variable; to replace a row use `matrix[i] = newRow`. |
| “`final` makes objects in the list immutable.” | `final` only blocks variable reassignment; it does not forbid calling state-mutating methods on the object. |
| “A list created from `List.of` allows `replaceAll`.” | That list does not support modification; create a modifiable copy if updates are needed. |
| “During for-each you can freely call `list.add`/`remove`.” | Structural modification while an iterator is iterating can invalidate the iterator; use an appropriate API. |
| “A lambda can capture a loop variable even if the variable was reassigned.” | Local variables used by lambdas must be `final` or *effectively final*. |
| “Using `var` makes for-each a reference to the element.” | `var` only infers the type; it does not change variable assignment semantics. |
| “`stream().map(...)` always mutates the input collection.” | `map` transforms elements in the stream; collecting into a new list does not automatically alter source positions. |

### Self-Check Questions

**1. What does the following print and why?**

```java
int[] numbers = {1, 2};
for (int number : numbers) {
    number = 99;
}
System.out.println(Arrays.toString(numbers));
```

**Answer:** `[1, 2]`. The `number` variable receives a copy of the element value; the assignment does not write into the array slot.

**2. What happens to a `List<Integer>` if each iteration writes `value += 1`?**

**Answer:** The list keeps its elements unchanged. `value += 1` only operates on that iteration's local value, potentially involving unboxing and boxing.

**3. Why can `builder.append("!")` change data observed from `List<StringBuilder>`?**

**Answer:** The `builder` variable and the list element both reference the same mutable `StringBuilder` object. `append` mutates that object itself.

**4. To update all elements of an `ArrayList<String>` to uppercase, which approach should you choose?**

**Answer:** `list.replaceAll(String::toUpperCase)` or an indexed `for` loop using `list.set(i, ...)`. Reassigning the `name` variable inside for-each will not update the list.

**5. With `int[][] matrix`, what is the difference between `row = new int[]{...}` and `row[0] = 7`?**

**Answer:** The first assignment changes the local reference `row` without modifying the outer array; the second assignment modifies slot 0 of the sub-array that `row` references.

**6. Does placing `final` before the for-each variable forbid calling methods that mutate the object?**

**Answer:** No. It forbids reassigning the local variable, while the referenced object can still be mutated if its API permits.

**7. Why is a lambda capturing `name` valid in a loop without reassignment, yet invalid if writing `name = name.toUpperCase()` before capture?**

**Answer:** Lambdas require captured local variables to be `final` or *effectively final*. Once `name` is reassigned, that requirement is no longer satisfied.

## Key Takeaways

With enhanced for in Java, **the element variable is a local variable receiving the value read from the source on each iteration**. Assigning `item = ...`, `item++`, or `item += ...` only changes that variable's value, not the array slot or storage position in the collection. For reference types, you can mutate object state through the loop variable if the object allows it, because the variable and the collection reference the same object. When the goal is **replacing source elements**, use array indices, `List.set`, `List.replaceAll`, or `ListIterator.set` depending on requirements and data mutability. Clearly distinguishing these operations makes Java code easier to understand, type-safe, and free from silent logic bugs.
