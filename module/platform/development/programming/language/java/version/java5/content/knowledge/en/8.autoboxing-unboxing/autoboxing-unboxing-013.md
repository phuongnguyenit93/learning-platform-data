# Distinguishing remove(int) from remove(Object) on List<Integer>

In Java, `List<Integer>` has **two methods with the same name `remove` that carry different meanings**: one removes an element by **position**, while the other removes by **value**. When working with `Integer`, automatic boxing/unboxing makes the two calls look very similar, easily creating logic bugs or runtime exceptions.

This is an important scenario under the **Boxing and unboxing** topic in the `JAVA_VERSION_JAVA5` module. Although autoboxing and generics were introduced in Java 5, this overload selection rule still applies in modern Java and appears frequently when using Collections.

## 1. Two overloads differing in parameter, return value, and effect

For `List<E>`, the two declarations have the form:

```java
E remove(int index);       // Xóa phần tử ở vị trí index (đếm từ 0)
boolean remove(Object o);  // Xóa lần xuất hiện đầu tiên của phần tử bằng o
```

When `E` is `Integer`, they can be understood as follows:

| Call on `List<Integer>` | Selected overload | Meaning | Return value |
| --- | --- | --- | --- |
| `list.remove(2)` | `remove(int index)` | Removes the element **at index 2** | The `Integer` just removed |
| `list.remove(Integer.valueOf(2))` | `remove(Object o)` | Removes the first **value 2**, if present | `boolean`: whether removal succeeded |
| `list.remove((Object) 2)` | `remove(Object o)` | Boxes `2` to `Integer` then searches by value | `boolean` |
| `list.remove(null)` | `remove(Object o)` | Removes the first `null` element, if present | `boolean` |

**Note:** `remove(Object)` still takes an `Object`-typed parameter, even when the list has type `List<Integer>`. Generics restrict the element type that can be added and provide compile-time type checking; they do not turn this method into `remove(Integer)`.

## 2. Runnable example: removing by index vs. removing by value

```java
import java.util.ArrayList;
import java.util.List;

public class RemoveIntegerDemo {
    public static void main(String[] args) {
        List<Integer> byIndex = new ArrayList<>(List.of(10, 20, 30, 20));
        Integer removedElement = byIndex.remove(2);

        System.out.println(removedElement); // 30
        System.out.println(byIndex);         // [10, 20, 20]

        List<Integer> byValue = new ArrayList<>(List.of(10, 20, 30, 20));
        boolean removed = byValue.remove(Integer.valueOf(20));

        System.out.println(removed);         // true
        System.out.println(byValue);         // [10, 30, 20]
    }
}
```

In the first example, the argument `2` is `int`, so Java calls `remove(int)` to remove **the third element** (`30`). In the second example, `Integer.valueOf(20)` has type `Integer`, so Java calls `remove(Object)` to remove **the first occurrence** of value `20`; the remaining `20` is kept.

`List.of(...)` is used to create initial data, then wrapped with `new ArrayList<>(...)` to obtain a list that allows removal. Calling `remove` directly on an unmodifiable list, such as one created by `List.of(...)`, will throw `UnsupportedOperationException`.

## 3. Why doesn't autoboxing/unboxing automatically turn `remove(2)` into value removal?

Java determines **overloading at compile time**, based on **the type of the passed expression**. It does not inspect values inside the list to guess whether the developer wants to remove by index or by value.

When the argument is `int`:

```java
list.remove(2); // int -> remove(int): khớp trực tiếp
```

`remove(int)` applies immediately without type conversion. To call `remove(Object)`, Java would have to box `int` to `Integer` first. Therefore `remove(int)` is selected.

When the argument is `Integer`:

```java
Integer target = 2;
list.remove(target); // Integer -> Object: mở rộng tham chiếu
```

`Integer` can be passed to an `Object` parameter via reference widening conversion without needing unboxing. Conversely, `remove(int)` requires unboxing `Integer` to `int`. Per overload resolution rules, Java checks methods applicable **without boxing/unboxing first**, so `remove(Object)` is selected.

Direct comparison example:

```java
List<Integer> first = new ArrayList<>(List.of(10, 20, 30));
int indexOrValue = 1;
first.remove(indexOrValue);          // Xóa theo chỉ số 1 -> [10, 30]

List<Integer> second = new ArrayList<>(List.of(10, 20, 30));
Integer indexOrValueBoxed = 1;
second.remove(indexOrValueBoxed);   // Tìm giá trị 1 -> false, danh sách giữ nguyên
```

This also explains why changing a variable's type from `int` to `Integer` (or vice versa) can **change the program's behavior**, even though the numeric value remains identical.

## 4. Common mistakes and fixes

### 4.1. Intending to remove a value but accidentally passing an `int`

```java
List<Integer> numbers = new ArrayList<>(List.of(5, 10, 15));

numbers.remove(10); // Sai mục đích: xóa chỉ số 10, không phải giá trị 10
                     // Ném IndexOutOfBoundsException
```

Correct version:

```java
boolean removed = numbers.remove(Integer.valueOf(10));
System.out.println(removed); // true
System.out.println(numbers); // [5, 15]
```

`remove(int)` will throw `IndexOutOfBoundsException` if the index is outside the range `0` to `size() - 1`. `remove(Object)` returns `false` when no matching element is found, without throwing an exception merely because the value does not exist.

### 4.2. Intending to remove by index but passing an `Integer`

```java
List<Integer> numbers = new ArrayList<>(List.of(10, 20, 30));
Integer index = 1;

numbers.remove(index); // Tìm giá trị 1, không xóa phần tử ở chỉ số 1
```

If you genuinely want to use an `Integer` variable as an index, convert it to `int` explicitly:

```java
Integer index = 1;
Integer removed = numbers.remove(index.intValue()); // Xóa phần tử 20
```

In this case, `index` must be non-`null`, because `index.intValue()` will throw `NullPointerException` if the variable points to no object. For indices, prefer using `int` from the start unless representing an absent state is needed.

### 4.3. Confusing the return types of the two methods

```java
List<Integer> numbers = new ArrayList<>(List.of(4, 8, 12));

Integer removedAtIndex = numbers.remove(0);           // 4
boolean removedByValue = numbers.remove(Integer.valueOf(8)); // true
```

The two methods return different things: the removed element and whether removal succeeded. For instance, `boolean found = numbers.remove(0)` **does not compile** for `List<Integer>` because `remove(0)` returns `Integer`, not `boolean`.

### 4.4. Removing only the first element when needing to remove all

```java
List<Integer> numbers = new ArrayList<>(List.of(7, 9, 7, 7));

numbers.remove(Integer.valueOf(7)); // [9, 7, 7]
```

If the requirement is removing **all** elements equal to `7`, use `removeIf`:

```java
numbers.removeIf(value -> Integer.valueOf(7).equals(value));
System.out.println(numbers); // [9]
```

`removeIf` traverses and removes every element matching the predicate. The expression `Integer.valueOf(7).equals(value)` is also safe if the list contains `null`; by contrast, `value == 7` can cause `NullPointerException` due to unboxing `value` when it is `null`. `removeIf` is an API still used in modern Java, even though it was added after Java 5.

## 5. Edge cases worth checking

| Case | Behavior |
| --- | --- |
| `remove(0)` | Always requests removing the first element of the list, regardless of its value. |
| `remove(Integer.valueOf(0))` | Finds and removes the first value `0`, may return `false`. |
| `remove(-1)` | Calls `remove(int)` and throws `IndexOutOfBoundsException`. |
| `remove(Integer.valueOf(-1))` | Calls `remove(Object)`; only removes if an element equals `-1`. |
| `remove(null)` | Calls `remove(Object)`; can remove a `null` element in lists allowing `null`. |
| `remove((Object) Integer.valueOf(2))` | Explicit cast to express intent to remove value `2`. |

With lists that do not permit size changes, such as `Arrays.asList(...)`, removal operations can throw `UnsupportedOperationException`; a modifiable list is needed when practicing. For `ArrayList`, removing by index also must shift subsequent elements forward, so it generally has linear cost in the number of shifted elements. Removing by value typically has to search for the element before removing.

## 6. Practice exercise checking overload selection

Predict the output before running:

```java
import java.util.ArrayList;
import java.util.List;

public class RemoveQuiz {
    public static void main(String[] args) {
        List<Integer> values = new ArrayList<>(List.of(0, 1, 2, 1));

        System.out.println(values.remove(1));
        System.out.println(values);

        System.out.println(values.remove(Integer.valueOf(1)));
        System.out.println(values);

        System.out.println(values.remove(Integer.valueOf(99)));
        System.out.println(values);
    }
}
```

Output:

```text
1
[0, 2, 1]
true
[0, 2]
false
[0, 2]
```

Explanation: the first statement removes **the element at index 1** and returns the removed element itself (`1`). The second statement removes the remaining **value 1** and returns `true`. The final statement searches for the nonexistent value `99`, returns `false`, and leaves the list unchanged.

## 7. Rules to apply when writing real code

1. **Remove by position:** use `remove(int index)` with an `int`-typed index variable and check index bounds when needed.
2. **Remove by numeric value:** use `remove(Integer.valueOf(value))` or an argument typed `Integer`/`Object` to clearly express the desired overload.
3. **Remove all matching elements:** use `removeIf(...)` with a null-safe predicate if the list may contain `null`.
4. **During code review:** read **the static type of the argument**, not merely the numeric value or the element type of `List<Integer>`. Also check whether the list supports removal.

Properly understanding `remove(int)` and `remove(Object)` helps avoid removing the wrong element, out-of-bounds index errors, and silent behavioral changes when refactoring between `int` and `Integer`. This rule remains relevant to modern Java because it stems from overloading, boxing/unboxing, and Collection contracts.
