# Wrapper Immutability and Increment/Decrement Operations

In Java, *wrapper classes* such as `Integer`, `Long`, `Double`, and `Character` represent primitive values as objects. Since Java 5, **autoboxing** and **unboxing** allow converting between primitive types and wrapper classes automatically. This feature is still used frequently with generics, collections, and many modern Java APIs.

A common point of confusion is that an `Integer` variable can be written with `count++`, even though **`Integer` objects are immutable**. Understanding increment/decrement operations accurately helps avoid bugs when sharing references, comparing objects, handling `null`, and updating data concurrently.

## 1. Immutable objects and reference variables are two different concepts

Primitive wrapper classes consist of `Boolean`, `Byte`, `Short`, `Character`, `Integer`, `Long`, `Float`, and `Double`. They provide no operation to mutate the value stored inside an existing object. For instance, there is no `setValue()` method to turn an `Integer` object holding `10` into that same object holding `11`.

However, **a reference variable** pointing to an object can be reassigned to another object, unless the variable itself is declared `final`:

```java
Integer first = 10;       // Autoboxing: tương đương Integer.valueOf(10)
Integer second = first;   // Cả hai cùng tham chiếu tới giá trị 10

first = 11;               // first được gán một tham chiếu biểu diễn giá trị 11

System.out.println(first);   // 11
System.out.println(second);  // 10
```

No object had its value modified. Only the `first` variable was reassigned. This phrasing also holds true for `Long`, `Double`, and the other wrapper classes.

You can picture the state before and after assignment:

```text
Trước: first  ──┐
                ├──> Integer(10)
       second ──┘

Sau:   first  ─────> Integer(11)
       second ─────> Integer(10)
```

The diagram depicts **values and reference relationships semantically**. In practice, the JVM may reuse cached objects or optimize allocations; one should not infer that every boxing creates a new object on the heap.

### `final` protects the reference variable, not object immutability

```java
final Integer limit = 10;
// limit = 11; // Lỗi biên dịch: không được gán lại biến final
// limit++;   // Lỗi biên dịch: ++ cũng cần gán lại biến limit
```

`Integer` remains immutable even when the variable does not have `final`. Conversely, placing `final` on a reference to an object with mutable state does not automatically make that object immutable either.

## 2. Why can `Integer` use `++` and `--`?

With a primitive type, `int count = 5; count++;` increments the value of `count` by one. With a wrapper class, Java performs automatic type conversion and **reassigns the variable**:

```java
Integer count = 5;
count++;
System.out.println(count); // 6
```

The operation above can be understood as equivalent in result to:

```java
Integer count = 5;
int oldValue = count.intValue(); // Unboxing
int newValue = oldValue + 1;     // Tính toán bằng kiểu nguyên thủy
count = Integer.valueOf(newValue); // Boxing rồi gán lại biến
```

This is a model explaining the behavior of `count++`, **not a guarantee about machine instructions or the actual number of allocated objects**. In increment/decrement expressions, Java applies the language's numeric conversion and assignment rules.

Similarly, `count--` decrements by one; `++count` and `--count` also must read the primitive value, compute, and update the variable's reference.

### Prefix and postfix differ in the expression's value

| Expression | Value returned by the expression | Variable value after execution |
| --- | --- | --- |
| `old = count++` with `count = 5` | `old` is `5` | `count` is `6` |
| `now = ++count` with `count = 5` | `now` is `6` | `count` is `6` |
| `old = count--` with `count = 5` | `old` is `5` | `count` is `4` |
| `now = --count` with `count = 5` | `now` is `4` | `count` is `4` |

```java
Integer number = 5;

Integer previous = number++;  // previous = 5, number = 6
Integer current = ++number;   // current = 7, number = 7

System.out.println(previous); // 5
System.out.println(current);  // 7
System.out.println(number);   // 7
```

Importantly, `previous` retains the old value. The `++` operation **does not modify the object** that `previous` points to.

### When multiple variables hold the same reference

```java
Integer score = 40;
Integer snapshot = score;

score++;

System.out.println(score);    // 41
System.out.println(snapshot); // 40
```

When incrementing `score`, the value observed by `snapshot` does not change. `score` and `snapshot` are two independent variables after reassignment; they do not update together like two aliases to a mutable-state counter.

Compound assignments have a similar characteristic:

```java
Integer total = 8;
Integer saved = total;
total += 3;

System.out.println(total); // 11
System.out.println(saved); // 8
```

`++`, `--`, and `+=` work with appropriate numeric wrapper classes. With `Byte`, `Short`, or `Character`, the result is also subject to conversion and narrowing rules to the corresponding type. `Boolean` is not a numeric type and cannot use `++` or `--`.

## 3. Three common pitfalls when incrementing/decrementing wrappers

### 3.1. Unboxing from `null` causes `NullPointerException`

```java
Integer count = null;
// count++; // NullPointerException khi chạy vì phải unbox null
```

`count++` requires an `int` value to add one, but `null` holds no value to unbox. Errors can also occur with `count + 1`, `++count`, and many comparisons mixing wrappers with primitives.

If `null` means "no value yet", handle that case according to business rules before computing:

```java
Integer storedCount = null;
int nextCount = (storedCount == null ? 0 : storedCount) + 1;
System.out.println(nextCount); // 1
```

When `null` is invalid data, check or reject `null` explicitly at the API boundary, rather than defaulting every missing value to `0`.

### 3.2. Confusing reference comparison with value comparison

```java
Integer first = Integer.valueOf(200);
Integer second = Integer.valueOf(200);

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // Không nên dựa vào kết quả này
```

When both operands are `Integer` references, the `==` operator checks **whether they are the same object**. The JVM can reuse wrapper objects for certain values (*wrapper caching*), so `==` sometimes yields `true` even when two variables were boxed in separate expressions. Do not use that result as a rule for numeric comparison.

Use `equals()` if both are guaranteed non-`null`, or `Objects.equals()` for null-safe comparison:

```java
import java.util.Objects;

Integer a = 200;
Integer b = 200;
Integer unknown = null;

System.out.println(Objects.equals(a, b));       // true
System.out.println(Objects.equals(a, unknown)); // false
```

Note the case `Integer boxed = 42; int raw = 42;`: the expression `boxed == raw` performs **unboxing** and numeric comparison, because one operand is a primitive type. If `boxed == null`, that comparison will cause `NullPointerException`.

Because wrappers are treated as value-bearing objects, do not use `Integer` or other wrapper objects as locks for `synchronized`; references may be cached or reused outside the program's intent.

### 3.3. Confusing immutability with overflow immunity

The immutability of `Integer` does not change the limits of the `int` type:

```java
Integer value = Integer.MAX_VALUE;
value++;

System.out.println(value); // -2147483648 (tràn số int)
```

In modern Java, if business logic does not allow overflow, `Math.incrementExact(int)` (available since Java 8) can be used to detect it via `ArithmeticException`:

```java
Integer value = Integer.MAX_VALUE;
// value = Math.incrementExact(value); // ArithmeticException khi chạy
```

## 4. Applications: keys in collections and counters

Immutability is helpful when an `Integer` object is used as a `HashMap` key: the value and `hashCode()` of the stored key do not change throughout the object's lifetime.

```java
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> statuses = new HashMap<>();
Integer orderId = 1001;

statuses.put(orderId, "Đã xác nhận");
orderId++;

System.out.println(statuses.get(1001));    // Đã xác nhận
System.out.println(statuses.get(orderId)); // null: orderId hiện là 1002
```

The `orderId++` operation only modifies the `orderId` variable; it does not alter the `1001` key already placed in the map. Calling `get(1001)` locates the key by value comparison, even when the two boxing operations do not use the same reference.

Conversely, using `Integer` as a **frequently changing counter** is usually unnecessary if only an integer is needed:

```java
int completedTasks = 0;
completedTasks++;
```

Using a primitive type avoids unnecessary boxing/unboxing steps and `null` risks. For APIs that require objects, such as `List<Integer>` or `Map<String, Integer>`, wrappers remain the appropriate choice.

### Immutable `Integer` does not mean `count++` is thread-safe

```java
class UnsafeCounter {
    private Integer count = 0;

    void increment() {
        count++; // Đọc, cộng và gán lại: không phải một thao tác nguyên tử
    }
}
```

If multiple threads call `increment()` concurrently, they may read the same old value and overwrite each other's results. Immutability only protects **the internal value of an object**; it does not make updating a reference variable an atomic operation.

When a concurrently updated counter is needed, use `AtomicInteger` in `java.util.concurrent.atomic` (provided since Java 5):

```java
import java.util.concurrent.atomic.AtomicInteger;

class RequestCounter {
    private final AtomicInteger count = new AtomicInteger(0);

    void increment() {
        count.incrementAndGet();
    }

    int current() {
        return count.get();
    }
}
```

`AtomicInteger` is **a mutable-state class**, differing in purpose from the immutable wrapper `Integer`. The `incrementAndGet()` operation performs an atomic update; if multiple threads increment concurrently, updates are not lost due to ordinary read–modify–write operations. In high-contention statistics scenarios, `LongAdder` (Java 8+) is also a modern option worth considering.

## 5. Rules to apply in modern Java

| Situation | Recommended approach | Reason |
| --- | --- | --- |
| Incrementing an ordinary counter | `int count; count++;` | Simple, no `null` or unnecessary boxing |
| Storing numbers in `List<Integer>`, `Map<Integer, V>` | Use `Integer`, compare via `equals`/`Objects.equals` | Generics use reference types; wrapper values are immutable |
| Wrapper value may be `null` | Check `null` before computing | Unboxing from `null` causes a runtime error |
| Wanting to keep the value before incrementing | Assign `Integer previous = count;` then `count++` | Old variable keeps old value because object is immutable |
| Needing counter updates from multiple threads | `AtomicInteger.incrementAndGet()` | `Integer count++` is not an atomic operation |
| Needing to detect `int` overflow | `Math.incrementExact(...)` | Integer `++` can wrap around on overflow |

**Remember:** `Integer` and other wrappers hold **immutable values**; whereas `++`, `--`, and compound assignments operate on **the variable holding the reference**. Distinguishing these two explains snapshot behavior, caching, unboxing errors, and safety limits when incrementing/decrementing in Java applications.
