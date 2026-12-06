# Passing an Existing Array to a Varargs Method

**Varargs** (*variable arguments*) allows a Java method to accept a variable number of arguments via the `Type... name` syntax. This feature was introduced in Java 5 and is still used in modern Java, such as in string formatting APIs, logging, collection processing, and utility methods. A particularly important point is: **an existing array can be passed directly into a varargs parameter of the same type**. In that case the method receives that exact array, so you need to understand reference passing, possible data mutation, `null` handling, and differences between primitive arrays and object arrays.

This lesson belongs to the **Varargs** chapter of the `JAVA_VERSION_JAVA5` module. The content focuses on foundational knowledge that remains true in modern Java, with examples that can be written in Java 5. The goal is to know when to pass an array directly, when to copy the array, and how to avoid bugs when a varargs method is called from code that already has an array.

## 1. Varargs syntax and actual array form

Method definition:

~~~java
static void printNames(String... names) {
    for (String name : names) {
        System.out.println(name);
    }
}
~~~

It can be called in three ways:

~~~java
printNames("An", "Bình", "Chi"); // Truyền ba đối số riêng lẻ
printNames();                    // Không truyền phần tử nào

String[] existing = {"Dung", "Hà"};
printNames(existing);            // Truyền một mảng đã tồn tại
~~~

In the method body, `names` **is a variable of type `String[]`**, not a new collection type. You can use `names.length`, `names[i]`, `for-each` loops, and regular array operations.

In terms of parameter-level signature, the declaration `String... names` corresponds to `String[] names`. The ellipsis syntax mainly allows the **call site** to list multiple individual arguments; it does not change the nature of the data inside the method.

~~~java
static int count(String... values) {
    return values.length;
}
~~~

Results:

| Call | Object represented by `values` | `count` returns |
|---|---|---:|
| `count()` | An empty `String[]` array created by the varargs call | `0` |
| `count("A")` | A one-element array | `1` |
| `count("A", "B")` | A two-element array | `2` |
| `count(new String[]{"A", "B"})` | The array passed directly | `2` |
| `count(existing)` where `existing` is a two-element `String[]` | The `existing` array itself | `2` |

**Declaration rules:** each method has at most one varargs parameter, and this parameter must be at the end of the parameter list.

~~~java
static void write(String prefix, String... messages) {
    for (String message : messages) {
        System.out.println(prefix + ": " + message);
    }
}

String[] batch = {"Bắt đầu", "Hoàn tất"};
write("INFO", batch); // Hợp lệ: mảng được truyền vào tham số cuối
~~~

You cannot declare `void write(String... messages, int level)` or two varargs parameters at the same time.

## 2. An existing array is passed directly, without automatic copying

Suppose we already have an array from another part of the application:

~~~java
static void inspect(String... values) {
    System.out.println(values.length);
    System.out.println(values[0]);
}

String[] names = {"Minh", "Lan", "Tuấn"};
inspect(names);
~~~

When using `inspect(names)`, Java treats this as a valid call with an **array parameter**: the argument `names` already has the exact `String[]` type that the varargs parameter expects. Java **does not automatically copy** the `names` array.

This can be demonstrated by comparing reference identity:

~~~java
static boolean isSameArray(String[] original, String... received) {
    return original == received;
}

String[] names = {"Minh", "Lan"};

System.out.println(isSameArray(names, names)); // true
~~~

The two parameters of `isSameArray` in this example reference the same array. The expression `original == received` checks array identity, suitable for demonstration purposes.

Conversely, when passing individual arguments such as `inspect("Minh", "Lan")`, the compiler handles the varargs call by packing the elements into an appropriate array to pass to the method.

~~~mermaid
flowchart TD
    A["Có sẵn String[] names"] --> B["inspect(names)"]
    B --> C["Tham số values nhận cùng tham chiếu mảng"]
    D["Các đối số: A, B"] --> E["inspect(\"A\", \"B\")"]
    E --> F["Đóng gói đối số thành String[]"]
    F --> G["Tham số values nhận mảng mới"]
~~~

This difference matters if the method body modifies array contents, stores the reference for later use, or forwards the array to another API.

## 3. Modifying elements inside the method can alter the caller's array

Because both sides share the same array, modifying an **element** inside the method can be observed from the caller side:

~~~java
public class VarargsArrayIdentityDemo {
    static void replaceFirst(String... values) {
        if (values.length > 0) {
            values[0] = "Đã thay";
        }
    }

    public static void main(String[] args) {
        String[] original = {"Ban đầu", "Giữ nguyên"};

        replaceFirst(original);

        System.out.println(original[0]); // Đã thay
        System.out.println(original[1]); // Giữ nguyên
    }
}
~~~

This is an effect on the **caller's array**, not a special property of varargs. Any method accepting `String[]` and modifying elements can cause a similar phenomenon.

However, **reassigning the parameter variable** does not replace the array held by the caller:

~~~java
static void reassign(String... values) {
    values = new String[] {"Mảng mới"};
    values[0] = "Nội dung khác";
}

String[] original = {"Mảng ban đầu"};
reassign(original);

System.out.println(original[0]); // Mảng ban đầu
~~~

Java passes **references by value** into method parameters: the caller and callee initially point to the same array object, yet assigning `values = ...` inside the callee only changes the callee's local variable.

| Operation inside the method | Affects the original array? |
|---|---|
| `values[0] = "X"` | Yes, if `values` still points to the caller's array |
| `values = new String[]{"X"}` | Does not change the variable or array held by the caller |
| `values[0].length()` | Read-only; does not modify elements |
| `Arrays.sort(values)` | Yes, if sorting the passed array directly |
| `String[] copy = values.clone()` then modify `copy[0]` | Does not modify elements in the original array |

When designing APIs, leave input data unchanged unless the method contract explicitly states that it modifies the array.

## 4. Proactively copy the array when data independence is required

If the method is allowed to modify the array but the caller needs to preserve the original data, you can copy before passing:

~~~java
static void upperCaseFirst(String... values) {
    if (values.length > 0 && values[0] != null) {
        values[0] = values[0].toUpperCase();
    }
}

String[] input = {"java", "varargs"};

upperCaseFirst(input.clone());

System.out.println(input[0]); // java
~~~

`clone()` on an array creates a new array **of the same type and length**. This is a *shallow copy*: reference-type elements still point to the original objects. In the example using `String`, each string is immutable so this copy suffices to prevent replacing elements in the original array.

You can also have the **receiving method** protect the data itself:

~~~java
static void normalize(String... input) {
    if (input == null) {
        throw new IllegalArgumentException("Mảng không được null");
    }

    String[] workingCopy = input.clone();

    for (int i = 0; i < workingCopy.length; i++) {
        if (workingCopy[i] != null) {
            workingCopy[i] = workingCopy[i].trim();
        }
    }

    // Xử lý tiếp trên workingCopy, không sửa input.
}
~~~

When a method retains an array as long-term state, such as in a class constructor, consider copying upon receipt and copying when returning data outside to prevent callers from altering data after configuration has been stored.

> **Scope of shallow copying:** if an array contains mutable objects, copying the array does not deep-copy each object. Both arrays can still point to the same internal object. Only use `clone()` as a complete isolation measure when elements are immutable or the contract permits element sharing.

## 5. An empty array differs from a `null` array

Varargs allows calling with no arguments:

~~~java
static int size(String... values) {
    return values.length;
}

System.out.println(size());               // 0
System.out.println(size(new String[0]));  // 0
~~~

Both calls yield **a valid empty array** inside the method. Unlike them, a `null` array reference has no `length`:

~~~java
String[] missing = null;

// size(missing); // NullPointerException trong size() khi đọc values.length
~~~

For a literal `null` call, Java distinguishes two interpretations:

~~~java
static void describe(String... values) {
    if (values == null) {
        System.out.println("Tham chiếu mảng null");
        return;
    }
    System.out.println("Số phần tử: " + values.length);
}

describe((String[]) null); // Tham chiếu mảng null
describe((String) null);   // Số phần tử: 1
describe(new String[0]);   // Số phần tử: 0
~~~

Reason:

- `(String[]) null` has type **`String[]` array**, so it passes the `null` array reference itself.
- `(String) null` has type **one `String` element**; the varargs call creates an array containing one element whose value is `null`.
- `new String[0]` is **a real array of length 0**.

`describe(null)` without a cast is normally treated by Java as passing a `null` array; the compiler may warn about an unclear varargs call. To make code easy to understand, **cast explicitly** or pass an explicit array, and do not treat `null` as a way to represent an empty list.

When writing a new API, it is usually more sensible to represent an empty list input with an empty array. If you want to support `null`, document and handle that case in the method contract.

## 6. Element type must be compatible with the varargs parameter

A method accepting `int...` actually accepts `int[]`:

~~~java
static int sum(int... values) {
    int result = 0;
    for (int value : values) {
        result += value;
    }
    return result;
}

int[] numbers = {2, 3, 5};
System.out.println(sum(numbers)); // 10
System.out.println(sum(2, 3, 5)); // 10
~~~

However, `Integer[]` and `int[]` **are not interchangeable array types**, even though boxing/unboxing can occur at the single-value level:

~~~java
Integer[] boxed = {2, 3, 5};

// sum(boxed); // Không biên dịch: Integer[] không chuyển thành int[]
// sum((int[]) boxed); // Không thể ép kiểu giữa hai loại mảng này

int[] converted = new int[boxed.length];
for (int i = 0; i < boxed.length; i++) {
    converted[i] = boxed[i]; // Unboxing từng Integer; null sẽ gây NPE
}
System.out.println(sum(converted)); // 10
~~~

Similarly, `String[]` cannot be passed to `int...` because the element types differ. **Autoboxing applies to values**, and does not automatically convert an entire primitive array into a wrapper array or vice versa.

## 7. Common pitfalls with `Object...` and primitive arrays

Be especially careful when a method declares `Object...`. Because `Object...` is equivalent to `Object[]`, how Java interprets a passed array depends on **that array's type**.

~~~java
static void report(Object... items) {
    System.out.println("Số phần tử: " + items.length);
}

String[] words = {"Java", "Varargs"};
Integer[] boxedNumbers = {1, 2, 3};
int[] primitiveNumbers = {1, 2, 3};

report(words);            // 2: String[] tương thích với Object[]
report(boxedNumbers);     // 3: Integer[] tương thích với Object[]
report(primitiveNumbers); // 1: một phần tử kiểu int[]
~~~

**Explanation:**

- `String[]` and `Integer[]` are reference-type arrays. They are compatible with `Object[]`, so they are passed directly as an array.
- `int[]` is a Java object, but **not** an `Object[]`. Therefore Java packs **the entire `int[]` as a single element** in a new `Object[]` array.

If you want to pass an object array as **a single element** of `Object...`, cast the array to `Object`:

~~~java
String[] words = {"Java", "Varargs"};

report(words);            // 2 phần tử
report((Object) words);   // 1 phần tử: chính mảng String[]

// Tương đương mục đích:
report(new Object[] {words}); // 1 phần tử: mảng String[] nằm bên trong
~~~

Casting `(Object)` is meaningful here because it forces the call to be handled as passing **one `Object` value**, instead of passing an `Object[]` array directly.

### Beware of covariant arrays when mutated

Reference arrays in Java are *covariant*: `String[]` can be used where `Object[]` is expected. However, an array whose actual type is `String[]` cannot hold an `Integer`:

~~~java
static void replaceWithNumber(Object... values) {
    values[0] = Integer.valueOf(99);
}

String[] words = {"A"};

// replaceWithNumber(words); // ArrayStoreException lúc chạy
~~~

When passing `words`, the `values` parameter points to an array whose actual type is `String[]`, so assigning an `Integer` will fail at runtime. This is one more reason **not to change the element type or contents** of an array supplied by someone else. Keeping APIs with specific element types is easier to control.

## 8. Standard APIs accepting varargs and their behavior with arrays

### `Arrays.asList(T... a)`

`Arrays.asList` is a practical example because the method accepts a `T...` parameter, corresponding to a `T[]` array:

~~~java
import java.util.Arrays;
import java.util.List;

String[] names = {"An", "Bình"};

List<String> list = Arrays.asList(names);
System.out.println(list.size()); // 2
System.out.println(list.get(1)); // Bình
~~~

The list returned from `Arrays.asList` has **fixed size** and is **backed by** the input array, meaning changing elements via `set` is reflected in the original array:

~~~java
list.set(0, "Chi");

System.out.println(names[0]); // Chi
// list.add("Dung"); // UnsupportedOperationException
~~~

If you need an independent, resizable list, create a new list from the result:

~~~java
List<String> independent =
    new java.util.ArrayList<String>(Arrays.asList(names));
~~~

Another pitfall is primitive arrays:

~~~java
int[] numbers = {10, 20};

List<int[]> oneElement = Arrays.asList(numbers);
System.out.println(oneElement.size()); // 1
~~~

`int[]` is not `Integer[]`, so the entire primitive array is treated as **one element** in this generic varargs call. To get a list of `Integer`s, convert each element or use an `Integer[]` array.

### `String.format(String, Object...)`

A formatting call can also directly receive an array of arguments:

~~~java
Object[] fields = {"HD-001", Integer.valueOf(3)};
String message = String.format("Mã: %s, số lượng: %d", fields);

System.out.println(message); // Mã: HD-001, số lượng: 3
~~~

`fields` has the exact type `Object[]`, so it is passed directly to the `Object...` parameter of `String.format`. Using an existing array is especially useful when the argument list has been prepared beforehand by another processing step.

In real systems, keep the format string and the argument count/types compatible to avoid runtime formatting errors.

## 9. A varargs call can pass through multiple methods

You can write a method that accepts varargs and then passes the received array to another varargs method:

~~~java
static void printItems(String... values) {
    for (String value : values) {
        System.out.println(value);
    }
}

static void printWithHeader(String header, String... values) {
    System.out.println(header);
    printItems(values); // Chuyển trực tiếp mảng hiện có
}
~~~

Example:

~~~java
String[] items = {"Mục A", "Mục B"};
printWithHeader("Danh sách:", items);
~~~

The `items` array can be passed through multiple call layers without needing to repack it into a new array. The benefit is concise code and avoiding unnecessary copying. On the other hand, if one layer stores the reference or mutates elements, other layers can still observe that effect.

If a method needs to forward an array as **one element of `Object...`**, create an `Object`-typed argument or write an explicit nested array call as in section 7, rather than relying on guesswork.

## 10. Limitations when overloading and passing arrays

Varargs does not create a separate parameter type distinct from an array. Therefore the two declarations below **cannot coexist** in one class:

~~~java
// Hai khai báo minh họa xung đột chữ ký, không đặt cùng lớp:
// static void process(String[] args) { }
// static void process(String... args) { }
~~~

Both have parameter form `String[]` at the method signature level; the compiler reports a duplicate method definition.

Having multiple overloads with varargs parameters can also make calls confusing or ambiguous. For example:

~~~java
// Hai overload minh họa:
static void display(String... values) { }
static void display(Integer... values) { }

// display(); // Mơ hồ: không biết chọn String... hay Integer...
~~~

This code illustrates two overloads; the `display()` call is commented out because it does not compile. An easier-to-use design is to give methods distinct intent-revealing names or avoid varargs overloads with the same arity that make type selection hard to predict.

When calling a varargs method with **an existing array variable**, check the actual array type, especially when the API has overloads and the declared type at the call site is broader than the actual element type.

## 11. Designing a method that accepts both separate arguments and an existing array

A string-joining utility can naturally support both calling styles:

~~~java
public class JoinValuesDemo {

    public static String join(String separator, String... values) {
        if (separator == null) {
            throw new IllegalArgumentException("Dấu phân cách không được null");
        }
        if (values == null) {
            throw new IllegalArgumentException("Mảng giá trị không được null");
        }

        StringBuilder result = new StringBuilder();

        for (int i = 0; i < values.length; i++) {
            if (i > 0) {
                result.append(separator);
            }
            if (values[i] != null) {
                result.append(values[i]);
            }
        }
        return result.toString();
    }

    public static void main(String[] args) {
        String[] parts = {"Java", "5", "varargs"};

        System.out.println(join("-", parts));          // Java-5-varargs
        System.out.println(join("/", "A", "B", "C"));    // A/B/C
        System.out.println(join(",", new String[0]));   // Chuỗi rỗng
        System.out.println(join(",", (String) null));   // Chuỗi rỗng
    }
}
~~~

This design makes several clear decisions:

1. `separator` is a mandatory parameter, placed before `String... values`.
2. `values == null` is rejected to avoid dereferencing a `null` array.
3. An empty array is treated as valid input and yields an empty string.
4. `null` elements are represented as an empty string. This is a **custom convention of the example**, not the default behavior of every varargs API.
5. The method only reads `values`, so callers can pass an array directly without fear of element modification.
6. `StringBuilder` helps join multiple values without creating intermediate strings for each concatenation.

If you want to distinguish `null` elements from empty strings, change the rule at the `values[i]` handling step and document it in the API.

## 12. Common mistakes and fixes

| Situation | Cause | How to handle |
|---|---|---|
| Pass `String[]` and the caller's array gets modified | Varargs method modifies the same array | Avoid modifying input; use `clone()` when isolation is needed |
| Call with `null` then `values.length` causes NPE | Passed a `null` **array** reference | Specify input contract clearly; check `values == null` |
| Think `(String) null` is an empty array | This is **one element** with value `null` | Use `new String[0]` or a zero-argument call |
| Pass `int[]` to `Object...` expecting multiple elements | Primitive array is packed as one object | Convert to `Integer[]` or handle `int[]` separately |
| Use `Arrays.asList(int[])` and see a one-element list | No conversion from primitive array to wrapper array | Convert each value or use `Integer[]` |
| Declare both `f(String[])` and `f(String...)` | Two duplicate signatures | Keep a single `f(String...)` declaration if separate arguments should be allowed |
| Pass `String[]` to `Object...` then assign `Integer` to an element | Actual array is still `String[]` | Do not change element types; use a copy of appropriate type |
| Rely on varargs to automatically protect data | Passing an existing array **does not auto-copy** | Make a defensive copy at ownership boundaries |

## 13. Self-check exercises

### Exercise 1 — Predict the element count

~~~java
static void printLength(String... values) {
    System.out.println(values == null ? "null-array" : values.length);
}

String[] values = {"X", "Y", "Z"};

printLength(values);
printLength("X", "Y");
printLength();
printLength(new String[0]);
printLength((String[]) null);
printLength((String) null);
~~~

**Answers in order:** `3`, `2`, `0`, `0`, `null-array`, `1`. The last case creates an array containing one `null` element; the preceding case passes a `null` array reference.

### Exercise 2 — Track the shared array

~~~java
static void change(String... values) {
    values[0] = "B";
}

String[] original = {"A"};
change(original);
System.out.println(original[0]);

original[0] = "A";
change(original.clone());
System.out.println(original[0]);
~~~

**Answer:** prints `B` and `A` respectively. The first call modifies the `original` array itself; the second call modifies the copy so the original array remains `A`.

### Exercise 3 — Distinguish one array from multiple elements

~~~java
static int numberOfArguments(Object... values) {
    return values.length;
}

String[] words = {"A", "B"};
int[] numbers = {1, 2};

System.out.println(numberOfArguments(words));
System.out.println(numberOfArguments((Object) words));
System.out.println(numberOfArguments(numbers));
~~~

**Answer:** `2`, `1`, `1`. `String[]` is compatible with `Object[]` so it is passed directly; casting to `(Object)` turns the whole array into one argument; whereas `int[]` is a single object but not an `Object[]`.

### Exercise 4 — Write a function safe with existing array input

Requirement: write `normalize(String... values)` returning a new array, trimming whitespace at both ends of each element, leaving `null` unchanged, not modifying the caller's array, and rejecting a `null` array reference. It should be callable with separate strings or an existing array.

**Solution hint:**

~~~java
static String[] normalize(String... values) {
    if (values == null) {
        throw new IllegalArgumentException("values không được null");
    }

    String[] result = values.clone();

    for (int i = 0; i < result.length; i++) {
        if (result[i] != null) {
            result[i] = result[i].trim();
        }
    }
    return result;
}
~~~

Check:

~~~java
String[] source = {" Java ", null, " 5 "};
String[] normalized = normalize(source);

System.out.println(source[0]);     // " Java "
System.out.println(normalized[0]); // "Java"
System.out.println(normalized[1]); // null
~~~

### Exercise 5 — Explain the array type error

Given `static void total(int... values)` and two variables `int[] raw`, `Integer[] boxed`. Why is `total(raw)` valid while `total(boxed)` does not compile? State a proper way to convert the data and handle `null` elements.

**Guidance:** varargs `int...` requires an `int[]` array when passed directly; Java does not convert `Integer[]` to `int[]` in bulk. You can create a new `int[]` array and loop to unbox each `Integer`. A policy for `null` (throw an error, skip, or substitute a default value) must be defined before unboxing.

## 14. Takeaways when applying in modern Java

**A `T...` method receives a `T[]` array.** If the caller already has a matching array, calling `method(existingArray)` passes that exact reference directly; creating a new array is only necessary when listing separate arguments or intentionally copying to isolate data. Distinguish **empty arrays**, **`null` arrays**, and **arrays containing `null` elements**; do not rely on varargs syntax to automatically protect the caller's array.

With `Object...`, object arrays like `String[]` can be passed directly, while primitive arrays like `int[]` normally become **one argument**. When designing APIs, prioritize a clear contract regarding element types, `null` handling rules, and data mutation rights; if you want to keep input immutable from the caller's viewpoint, **read without modifying** or create a **defensive copy**.
