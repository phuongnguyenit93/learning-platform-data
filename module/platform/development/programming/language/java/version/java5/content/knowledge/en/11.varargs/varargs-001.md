# Variable-Arity Parameters and Ellipsis Syntax

## 1. What problem does varargs solve?

**Varargs** (variable arguments) is a feature introduced in **Java 5**, allowing you to declare a method or constructor that accepts a **variable number of arguments** of the same type. This feature remains useful in modern Java when writing concise, easy-to-call APIs such as formatting messages, joining values, or accepting a group of options.

Suppose a method needs to add multiple integers. If only fixed parameters are used, we have to write multiple versions:

```java
static int sum2(int a, int b) {
    return a + b;
}

static int sum3(int a, int b, int c) {
    return a + b + c;
}
```

That approach does not scale well when the number of values varies. With varargs, we write one method:

```java
static int sum(int... numbers) {
    int result = 0;
    for (int number : numbers) {
        result += number;
    }
    return result;
}
```

The method can be called with varying numbers of arguments:

```java
System.out.println(sum());         // 0: không truyền phần tử nào
System.out.println(sum(7));        // 7: một phần tử
System.out.println(sum(2, 3, 5));  // 10: ba phần tử

int[] values = {4, 6, 8};
System.out.println(sum(values));   // 18: truyền trực tiếp một mảng int[]
```

The core point: **`int... numbers` allows a flexible calling style, while inside the method `numbers` has type `int[]`.** Varargs is convenient syntax built on top of arrays, not a new data type.

## 2. Exact meaning of the `...` syntax

Declaration syntax:

```java
returnType methodName(FixedType fixed, ElementType... elements) {
    // ...
}
```

The three consecutive dots `...` are written **after the element type, before the parameter name**. Valid examples: `int... numbers`, `String... tags`, `Permission... permissions`. This syntax appears in the **parameter declaration position of a method or constructor**, not when declaring local variables or data fields.

Example:

```java
static void printTags(String title, String... tags) {
    System.out.println(title);
    for (String tag : tags) {
        System.out.println("- " + tag);
    }
}

printTags("Bài học", "generics", "enum", "varargs");
printTags("Chưa gắn thẻ"); // Hợp lệ: 0 đối số cho tags
```

`title` is a required parameter, while `tags` accepts from **0 to many** elements. No parameter is allowed after `tags`.

### Mandatory declaration rules

| Rule | Valid | Invalid or to avoid |
| --- | --- | --- |
| Varargs must be the **last parameter** | `void log(String prefix, Object... args)` | `void log(Object... args, String prefix)` |
| Each declaration has only **one** varargs parameter | `void send(String to, String... cc)` | `void send(String... to, String... cc)` |
| Element type is explicitly declared | `void record(long... ids)` | `void record(... ids)` |
| At least one varargs argument is not required | `record()` is valid | Assuming `ids.length >= 1` without checking |
| Fixed part remains mandatory | `log("INFO")` | `log()` if `prefix` is mandatory |

The example code in the table only illustrates individual signatures, not methods declared together in a single class.

### Constructors can also use varargs

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

final class TaskBatch {
    private final String name;
    private final List<String> taskIds;

    TaskBatch(String name, String... taskIds) {
        this.name = Objects.requireNonNull(name, "name");
        Objects.requireNonNull(taskIds, "taskIds");
        this.taskIds = new ArrayList<>(Arrays.asList(taskIds));
    }

    public List<String> getTaskIds() {
        return new ArrayList<>(taskIds);
    }
}
```

Calling `new TaskBatch("nightly", "T01", "T02")` or `new TaskBatch("empty")` are both valid. The constructor copies the data into its own list to avoid depending on later changes to the array provided by the calling code.

## 3. How varargs works at call time

Semantically, when passing individual elements, the compiler creates an appropriate array to pass to the method. For example, the following two calls yield the same sequence of values:

```java
sum(10, 20, 30);
sum(new int[] {10, 20, 30});
```

With the call `sum(10, 20, 30)`, you can **envision** the compiler preparing an array such as `new int[] {10, 20, 30}`. With `sum()`, the array has length `0`.

Inside the method:

```java
static void inspect(String... words) {
    System.out.println(words.length);

    for (int i = 0; i < words.length; i++) {
        System.out.println(i + ": " + words[i]);
    }
}
```

The parameter `words` has all the usual capabilities of a `String[]`: it has `length`, indices, and works with `for` or `for-each` loops.

| Call | Array observed by the method |
| --- | --- |
| `inspect()` | Empty `String[]` array, `length == 0` |
| `inspect("A")` | Array containing `"A"` |
| `inspect("A", "B")` | Array containing `"A"`, `"B"` |
| `inspect(new String[] {"A", "B"})` | Array provided by the caller |

### Varargs and arrays have the same parameter type at the method level

The declarations `void inspect(String... words)` and `void inspect(String[] words)` have the same parameter type at the method signature level: `String[]`. Therefore, **you cannot declare both** as two distinct overloads in the same class:

```java
// Ví dụ KHÔNG biên dịch nếu khai báo chung trong một lớp:
static void inspect(String... words) { }
static void inspect(String[] words) { } // Trùng chữ ký phương thức
```

The difference lies in the syntax that calling code is allowed to use: the declaration `String... words` accepts `inspect("A", "B")`, whereas the declaration `String[] words` only accepts passing a matching array.

**Implication for APIs:** Changing a method that accepts `String[]` to `String...` does not change the parameter type at the bytecode level, but adds a shorter calling syntax in source code. There is no need to maintain both overloads to support array-passing calls.

### Passing an existing array does not mean automatic copying

```java
static void replaceFirst(String... names) {
    if (names.length > 0) {
        names[0] = "CHANGED";
    }
}

String[] original = {"Alice", "Bob"};
replaceFirst(original);
System.out.println(original[0]); // CHANGED
```

In this case, `original` is passed as **an existing array**; the method can modify elements of the array that the caller is holding. Therefore, for APIs that need to avoid side effects, **do not modify the input array** or proactively copy it with `Arrays.copyOf` before making changes.

## 4. Special cases: no arguments and `null`

An easily confused point is that **passing no arguments** differs from **passing a `null` array**, and both differ from **an array containing a single `null` element**.

```java
static void inspectNames(String... names) {
    if (names == null) {
        System.out.println("Mảng tham số là null");
        return;
    }

    System.out.println("Số phần tử: " + names.length);
}
```

Calls and results:

```java
inspectNames();                        // Số phần tử: 0
inspectNames("Mai");                   // Số phần tử: 1
inspectNames((String) null);           // Số phần tử: 1
inspectNames(new String[] {null});     // Số phần tử: 1
inspectNames((String[]) null);         // Mảng tham số là null
```

Explanation:

- `inspectNames()`: Java prepares an empty array.
- `inspectNames((String) null)`: there is **one** argument of type `String` with value `null`, placed into a one-element array.
- `inspectNames((String[]) null)`: passes **the `null` array reference itself**.
- `inspectNames(null)` when written without a cast can be interpreted as passing a `null` array, accompanied by a compiler warning about an unclear varargs call; you should cast or create an array to express intent.

With primitive varargs such as `int...`, you cannot pass a `null` element because `int` does not accept `null`, but you can still pass an `int[]` array reference equal to `null`.

**Recommended design:** Choose a consistent contract. If the method requires a non-`null` array, check early with `Objects.requireNonNull(items, "items")` before reading `items.length`. Do not silently treat `null` as an empty array if you need to distinguish missing data from an empty list.

## 5. Combining varargs with fixed parameters and multiple element types

Varargs can be used with primitive types, reference types, enums, and generic types. The following example assumes an enum `Permission` with two constants `READ` and `WRITE`:

```java
enum Permission {
    READ, WRITE
}

static double average(double... samples) {
    if (samples.length == 0) {
        throw new IllegalArgumentException("Cần ít nhất một mẫu");
    }

    double total = 0.0;
    for (double sample : samples) {
        total += sample;
    }
    return total / samples.length;
}

static boolean hasAny(Permission requested, Permission... granted) {
    for (Permission permission : granted) {
        if (permission == requested) {
            return true;
        }
    }
    return false;
}
```

In the second example, the `requested` parameter is mandatory, while `granted` can have zero elements.

### When to use `Object...`?

Formatting APIs such as `System.out.printf` accept multiple values of different types thanks to `Object...`:

```java
String user = "An";
int count = 3;

System.out.printf("Người dùng %s có %d tác vụ%n", user, count);
```

Here `count` of type `int` can be **autoboxed** into `Integer` to be placed into an `Object[]` array.

`Object...` is flexible but weakens type checking at the call site. When elements share a business meaning, prefer a specific type such as `Permission...`, `String...`, or `int...` instead of using `Object...` broadly.

## 6. Varargs and overload selection

When a class has both an overload accepting a fixed number of parameters and a varargs overload, Java resolves calls in phases. Methods applicable **without varargs expansion** are considered before methods that require varargs expansion.

```java
public class OverloadDemo {
    static String describe(int value) {
        return "Một số: " + value;
    }

    static String describe(int... values) {
        return "Danh sách: " + values.length;
    }

    public static void main(String[] args) {
        System.out.println(describe(7));       // Một số: 7
        System.out.println(describe());        // Danh sách: 0
        System.out.println(describe(7, 9));    // Danh sách: 2
    }
}
```

The example above illustrates overload selection, but you should not overuse complex overloading just to save a few characters. Similar varargs signatures easily cause **ambiguous** calls when passing `null` or no arguments.

```java
// Hai overload độc lập có thể khai báo cùng nhau:
static void show(String... values) { }
static void show(Integer... values) { }

// show(); // Lỗi biên dịch: không thể quyết định overload nào
```

This is why you should design clear method names and parameter groups, especially for public APIs. When one overload accepts a specific array and another accepts varargs, verify how the compiler resolves typical calls.

## 7. Generic varargs and type safety warnings

Varargs relies on arrays, while generics in Java have **type erasure**. When the varargs element type cannot be fully determined at runtime (for example `T...` or `List<String>...`), the compiler may warn of the risk of **heap pollution**: an array at runtime containing elements not matching the expected generic type.

Example of a generic method that only reads elements:

```java
@SafeVarargs
static <T> void printAll(T... items) {
    for (T item : items) {
        System.out.println(item);
    }
}
```

`@SafeVarargs` (Java 7+) can be used when the method author has **verified that the body is safe**, does not put elements of the wrong type into the array, and does not expose the array to code that could break type safety. It is a programmer's commitment, not an automatic tool to fix an unsafe method.

In modern Java, this annotation is valid on `static`, `final` methods, constructors, and `private` methods (support for `private` methods was added in Java 9). Do not use `@SafeVarargs` just to silence warnings without understanding how the data is used.

When an API primarily processes existing generic collections, it is sometimes better to accept `Collection<T>` or `List<T>` instead of `List<T>...`:

```java
static int totalSize(List<List<String>> groups) {
    int total = 0;
    for (List<String> group : groups) {
        total += group.size();
    }
    return total;
}
```

This approach fits when the groups are already in collection form, while avoiding the need to create an array containing generic types. Varargs remains appropriate if the goal is an API that naturally accepts a few arguments of the same type.

## 8. Cost and API design principles

Each call that passes individual elements to varargs usually has to prepare an array to hold them. This incurs object creation and garbage collection costs in some cases. However, the JIT compiler can optimize certain usages and the actual impact depends on the workload.

Some useful principles:

1. **Prioritize readability at the call site.** `log("Order %s has %d items", orderId, count)` fits formatting APIs, while data already in a list should probably be passed as a `List` or `Collection`.
2. **Publish rules about element count.** Varargs allows `0` elements by default; if at least one is required, use a mandatory first parameter or check `length`.
3. **Publish rules about `null`.** Decide whether a `null` array and `null` elements are accepted, and check early.
4. **Avoid storing the caller-provided array reference directly.** Copy when data needs to be kept long-term or when the object must be immutable.
5. **Measure performance before optimizing.** In genuinely hot paths, an API accepting an existing array or fixed parameters can reduce the number of allocated arrays; evaluate with real measurements.
6. **Keep element types specific.** Varargs types like `String...` and `Permission...` are easier to control than an all-purpose `Object...`.

In particular, do not assume a method with an `Object...` parameter always creates a new array. If the caller passes a matching `Object[]`, the method can receive that exact array; this is another reason to avoid modifying or directly storing the varargs array when the contract does not permit it.

## 9. Complete example: joining labels with varargs

The following example runs on modern Java, using varargs introduced in Java 5 and `Objects.requireNonNull` available since Java 7. It illustrates a mandatory parameter, an empty array, `null` handling, and passing an existing array.

```java
import java.util.Objects;

public class VarargsDemo {

    public static String join(String separator, String... parts) {
        Objects.requireNonNull(separator, "separator");
        Objects.requireNonNull(parts, "parts");

        StringBuilder result = new StringBuilder();
        for (int i = 0; i < parts.length; i++) {
            String part = Objects.requireNonNull(parts[i], "parts[" + i + "]");

            if (i > 0) {
                result.append(separator);
            }
            result.append(part);
        }
        return result.toString();
    }

    public static int sum(int... numbers) {
        Objects.requireNonNull(numbers, "numbers");

        int total = 0;
        for (int number : numbers) {
            total += number;
        }
        return total;
    }

    public static void main(String[] args) {
        System.out.println(join(", ", "Java 5", "enum", "varargs"));
        // Java 5, enum, varargs

        System.out.println(join(" / ", "A", "B"));
        // A / B

        System.out.println(join(" / "));
        // In một dòng rỗng: không có phần tử varargs

        String[] topics = {"generics", "annotation"};
        System.out.println(join(" + ", topics));
        // generics + annotation

        System.out.println(sum(1, 2, 3, 4)); // 10
        System.out.println(sum());          // 0

        // join(", ", (String[]) null);
        // Ném NullPointerException với thông điệp "parts".
    }
}
```

In the `join` method, the condition `if (i > 0)` ensures the separator only appears **between** elements. An empty list returns an empty string, which is an explicitly specified choice in the example.

In `sum`, adding `int` values can overflow if the total exceeds the `int` limit. For financial, statistical, or large-quantity problems, choose types and overflow-checking rules matching system requirements; varargs does not automatically change the limits of numeric types.

## 10. Common mistakes

| Mistake | What happens? | How to fix |
| --- | --- | --- |
| Placing a varargs parameter before another parameter | Does not compile | Place `T... items` at the end of the list |
| Declaring two varargs parameters | Does not compile | Use only one varargs parameter |
| Writing two overloads `String[]` and `String...` | Duplicate method signature | Keep a single `String...` declaration if flexible calling is needed |
| Assuming `method()` passes a `null` array | Incorrect handling of empty case | A zero-argument call creates an empty array; check `length == 0` |
| Using `method((String[]) null)` then reading `length` | `NullPointerException` | Check the input array reference |
| Modifying elements of the passed array | May mutate data held by the caller | Read-only or copy the array |
| Creating multiple similar varargs overloads | Calls may be ambiguous | Design clear signatures, test zero-argument and `null` calls |
| Using generic varargs without checking safety | Heap pollution warning; risk of runtime type errors | Choose a collection when appropriate; only use `@SafeVarargs` for bodies verified to be safe |

## 11. Self-check exercises

**Exercise 1 — Count elements.** Write a method `count(String... tags)` that returns the number of tags. Call it with `0`, `1`, `3` arguments and with a `String[]` array. Explain the value of `length` in each case.

**Exercise 2 — Mandatory parameter.** Write `formatTitle(String prefix, String... words)` to join `prefix` and the words, separated by spaces. Why can't `prefix` be placed after `words`?

**Exercise 3 — Passing `null`.** Predict the output of the code snippet:

```java
static void report(String... values) {
    System.out.println(values == null ? "null-array" : values.length);
}

report();
report((String) null);
report((String[]) null);
report(new String[] {"A", "B"});
```

Answers in order: `0`, `1`, `null-array`, `2`.

**Exercise 4 — Reading overload calls.** Given the two methods `describe(int)` and `describe(int...)` shown earlier, which method is chosen for `describe(5)`, `describe()`, and `describe(5, 6)`? Explain the role of overload selection rules.

**Exercise 5 — Safe design.** Write a constructor `NotificationBatch(String channel, String... recipients)` that copies the `recipients` array into a private field. Try passing an array, modifying that array after creating the object, and inspecting the internal data. When should `null` elements be rejected?

## 12. Key takeaways

- **`Type... names`** is the Java 5 varargs syntax, allowing **0 to many arguments of the same type** to be passed to a method or constructor.
- There is only **one** varargs parameter and it must be the **last parameter**. Preceding parameters remain mandatory.
- **Inside the method, varargs is an array** (`T[]`); you can iterate with `for-each`, read `length`, and access by index.
- Calling without elements creates an **empty array**, which differs from passing a **`null` array** or an **array containing a `null` element**.
- `T...` and `T[]` produce the same parameter signature; do not use them as two separate overloads.
- Be careful when modifying or storing the passed array, designing overloads, or using generic varargs; proactively check for `null` and copy data when needed.
