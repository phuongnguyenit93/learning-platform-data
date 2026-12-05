# Invocations with Zero, One, or Multiple Arguments

## 1. What problem does varargs solve?

`Varargs` (*variable arity parameters*) is a syntax for parameters with a variable number of arguments, introduced in Java 5 and still widely used in modern Java. A method can accept **zero**, **one**, or **multiple** values at the varargs parameter position without the caller having to manually create an array for each call.

For example, instead of writing multiple overloads `log(String a)`, `log(String a, String b)`, `log(String a, String b, String c)`, you can define a single method accepting `String... messages`. This approach is especially suitable for operations that gather multiple elements of the same type, such as logging messages, creating sets, computing sums, or building queries with a variable number of parameters.

This lesson focuses on varargs invocation rules as the number of arguments varies. After studying it, you will be able to:

- Accurately distinguish calls with **0, 1, N** varargs arguments and the actual element count of the array received by the method.
- Recognize the difference between passing **individual elements** and passing **an existing array**.
- Handle `null`, empty arrays, and arrays containing a single `null` element.
- Understand how the compiler chooses a method when varargs overloads exist, avoiding ambiguous calls.
- Design varargs APIs that are easy to call, safe, and not reliant on outdated behaviors.

## 2. Declaration and syntax rules

A varargs parameter has the form `Type... parameterName`, for example:

```java
public static int sum(int... values) {
    int total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
```

`int... values` allows the method to be called with a variable number of primitive `int` arguments. In the method body, `values` behaves like an **`int[]` array**, so you can use `values.length`, access `values[index]`, or iterate with `for-each`.

Declaration rules to remember:

1. Each method/constructor has **at most one** varargs parameter.
2. The varargs parameter **must be in the last position** of the parameter list.
3. Fixed parameters declared before varargs remain **mandatory** at the call site.
4. Varargs is syntax for method invocation; in the method body, it is still an **array**.

Valid example:

```java
static void record(String category, long... ids) {
    System.out.println(category + ": " + ids.length);
}

record("orders");             // category + 0 phần tử varargs
record("orders", 100L);       // category + 1 phần tử varargs
record("orders", 100L, 200L); // category + 2 phần tử varargs
```

`record()` is invalid because the mandatory `category` argument is missing.

The declarations below are **invalid**:

```java
// static void wrong(int... ids, String category) { }
// static void wrongAgain(int... ids, long... timestamps) { }
```

In both cases, varargs violates the rule of having only one variable-arity parameter at the end of the list.

## 3. Calls with 0, 1, or multiple arguments

This is the most intuitive difference when using varargs. The code snippet below can run standalone:

```java
import java.util.Arrays;

public class VarargsCallDemo {
    static void inspect(String label, int... values) {
        System.out.println(
                label + ": length=" + values.length
                + ", values=" + Arrays.toString(values));
    }

    public static void main(String[] args) {
        inspect("zero");
        inspect("one", 7);
        inspect("many", 7, 8, 9);
    }
}
```

Output:

```text
zero: length=0, values=[]
one: length=1, values=[7]
many: length=3, values=[7, 8, 9]
```

| Call | Arguments supplied for `int... values` | `values.length` | Interpretation |
| --- | --- | --- | --- |
| `inspect("zero")` | None | `0` | Empty varargs array |
| `inspect("one", 7)` | One `int` value | `1` | Array of one element |
| `inspect("many", 7, 8, 9)` | Three `int` values | `3` | Array of three elements |
| `inspect("array", new int[]{7, 8})` | One `int[]` array | `2` | Passing an array in fixed-arity invocation form |

Common confusion: in `inspect("array", new int[]{7, 8})` there is **one argument expression** after `label`, yet this expression is a **two-element array**; the value of `values.length` is `2`, not `1`.

### 3.1. No arguments does not mean `null`

```java
static void printCount(String... items) {
    System.out.println(items.length);
}

printCount();                      // 0
printCount(new String[0]);         // 0
printCount("A");                   // 1
printCount("A", "B", "C");         // 3
```

A valid `printCount()` call creates a situation where the method receives an empty **non-`null`** array. If a method's contract requires receiving at least one element, it must check `items.length == 0` and handle it according to business requirements.

Example:

```java
static String firstOrDefault(String fallback, String... values) {
    return values.length == 0 ? fallback : values[0];
}

System.out.println(firstOrDefault("N/A"));               // N/A
System.out.println(firstOrDefault("N/A", "ready"));      // ready
```

An empty call may be valid at the language level, yet the **meaning** of an empty set of elements is decided by the API: the sum of an empty set can be `0`, whereas an operation to "get the first element" needs a fallback rule or clear error reporting.

## 4. How does the compiler turn varargs into an array?

Java's varargs parameter **has an array type at runtime**. You can envision it as:

```java
static void addAll(int... numbers) {
    System.out.println(numbers.length);
}

addAll();       // tương ứng về mặt ngữ nghĩa với addAll(new int[0])
addAll(3);      // tương ứng với addAll(new int[]{3})
addAll(3, 4);   // tương ứng với addAll(new int[]{3, 4})
```

When the compiler selects a **variable arity invocation**, it prepares an array containing the arguments in the varargs part, with the number of elements equal to the number of varargs argument expressions. The expressions are evaluated according to normal method-invocation rules; if an argument requires type conversion, the compiler applies the appropriate conversion before assigning into the array.

Diagram:

```text
addAll()            -> numbers: int[0]      -> length = 0
addAll(3)           -> numbers: int[]{3}     -> length = 1
addAll(3, 4)        -> numbers: int[]{3, 4}  -> length = 2
addAll(new int[]{3, 4})
                    -> numbers: int[]{3, 4}  -> length = 2
                       (mảng được truyền trực tiếp)
```

This is a **semantic model**, not a guarantee that the JVM always creates a new array object on the heap; the JIT can optimize under suitable conditions. What matters for the programmer is that the method observes the varargs parameter as an array.

### 4.1. Passing an existing array differs from passing elements

```java
static void changeFirst(String... labels) {
    if (labels.length > 0) {
        labels[0] = "updated";
    }
}

String[] source = {"original", "next"};
changeFirst(source);
System.out.println(source[0]); // updated

changeFirst("original", "next"); // lời gọi dùng các giá trị riêng lẻ
```

In `changeFirst(source)`, the `String[]` type matches the array parameter directly; the method receives the **exact same array** passed by the caller. Modifying elements will alter the caller's data. With `changeFirst("original", "next")`, the method receives a varargs array corresponding to the supplied arguments; no external `source` array is modified.

**Design principle:** a normal varargs method should treat the input array as read-only data, unless the API contract explicitly states that it mutates the array. If you need to keep the array after the method finishes or pass it to an asynchronous task, consider making a defensive copy.

```java
import java.util.Arrays;

static String[] retainedCopy(String... labels) {
    return Arrays.copyOf(labels, labels.length);
}
```

The function above returns its own array, avoiding directly storing the caller's array reference. `Arrays.copyOf` is an API available since Java 6 and remains the modern choice; understanding varargs still holds from Java 5. For code that must compile strictly on Java 5, you can use `labels.clone()` to copy the array.

## 5. A single `null` value and a `null` array are two different cases

With reference-type varargs, `null` requires special attention:

```java
static void describe(String... parts) {
    if (parts == null) {
        System.out.println("null array");
        return;
    }
    System.out.println("length=" + parts.length);
}

describe();                   // length=0
describe((String) null);      // length=1, mảng chứa một null
describe((String[]) null);    // null array
describe(new String[]{null}); // length=1
```

When passing `(String) null`, the argument expression has type `String`, so the varargs call creates a one-element array containing `null`. When passing `(String[]) null`, the argument type is already the array type, so the call passes **a `null` array reference**.

With a single method `describe(String... parts)`, the call `describe(null)` can also be interpreted as passing a `null` `String[]` array during the fixed-arity evaluation phase; the `javac` compiler usually emits a warning about an imprecise/non-varargs call. Avoid this ambiguous syntax: write `(String) null` or `(String[]) null` to express intent.

| Intent | Syntax to use | Resulting state |
| --- | --- | --- |
| Supply no elements | `describe()` | Empty array, `length == 0` |
| Supply one `null` element | `describe((String) null)` | One-element array of `null` |
| Supply an empty array | `describe(new String[0])` | Empty array |
| Intentionally pass a `null` array | `describe((String[]) null)` | Parameter `parts == null` |

If an API does not want to support a `null` array, clearly specify that the input must not be `null` and check right at the beginning of the method, rather than inferring that varargs is always non-`null`. Having **0 varargs arguments** does not by itself cause a `NullPointerException`; an error only occurs if code handles a `null` array or `null` element improperly.

## 6. Overloading: a single argument does not necessarily call the varargs method

Java selects overloaded methods based on applicability phases. Put simply, the compiler prioritizes finding a call matching parameters of fixed arity (including permitted conversions) **before** using varargs expansion rules.

Example:

```java
public class OverloadDemo {
    static void publish(String message) {
        System.out.println("single: " + message);
    }

    static void publish(String... messages) {
        System.out.println("varargs: " + messages.length);
    }

    public static void main(String[] args) {
        publish("hello");                // single: hello
        publish();                       // varargs: 0
        publish("hello", "goodbye");     // varargs: 2
        publish(new String[]{"hello"}); // varargs: 1
    }
}
```

In `publish("hello")`, the `publish(String)` overload matches directly, so Java chooses that method. When the call has 0 or 2 `String`s, the single-`String` overload is not applicable, so the compiler selects `publish(String...)`.

Point to remember: `...` **does not guarantee** that the varargs method always takes priority. When there are multiple overloads, you need to read the signatures of the entire group.

### 6.1. Ambiguous overload calls

The following snippet intentionally illustrates a **compile-time error**:

```java
static void printAll(String... values) { }
static void printAll(Integer... values) { }

// printAll(); // LỖI BIÊN DỊCH: hai overload đều phù hợp, không có lựa chọn duy nhất
```

Because both overloads can accept 0 elements and neither array type is more specific than the other, `printAll()` is ambiguous. If both overloads above are truly needed, you can specify the type using an array:

```java
printAll(new String[0]);  // chọn String...
printAll(new Integer[0]); // chọn Integer...
```

However, a clearer API design approach is usually to give the two methods different names if they carry two different business meanings.

### 6.2. Cannot overload solely with `...` and `[]`

These two signatures are **duplicate signatures** from the perspective of Java's type system:

```java
// static void send(String... parts) { }
// static void send(String[] parts) { } // LỖI BIÊN DỊCH nếu khai báo cùng lớp
```

`String...` only changes how calls can be written in source code; the parameter type is essentially still `String[]`. The two declarations do not form two distinct overloads.

## 7. Varargs combined with primitives and boxing

Both primitives and reference types can be used as the varargs element type:

```java
static long total(long... values) {
    long result = 0L;
    for (long value : values) {
        result += value;
    }
    return result;
}

System.out.println(total());           // 0
System.out.println(total(5L));         // 5
System.out.println(total(5L, 10L));    // 15
```

With `long...`, the method receives a primitive `long[]` array, without needing to create a `Long` wrapper object for each element just because varargs is used. Conversely, `Long...` has type `Long[]`, and when called with primitive expressions, appropriate boxing conversions can take place.

```java
static int countNonNull(Integer... numbers) {
    int count = 0;
    for (Integer number : numbers) {
        if (number != null) {
            count++;
        }
    }
    return count;
}

System.out.println(countNonNull());          // 0
System.out.println(countNonNull(10));        // 1, có boxing int -> Integer
System.out.println(countNonNull(10, null));  // 1, mảng có hai phần tử
```

Choose an element type that reflects the data to represent: `int...` or `long...` when processing primitive values; wrappers when you genuinely need to allow `null` or interact with reference-type APIs. Do not rely on boxing/unboxing to silently accept every kind of argument.

## 8. Designing long-lived varargs APIs

### 8.1. Define a clear contract for the 0-element case

Varargs makes a 0-element call syntactically valid. If the logic requires at least one element, there are two common approaches:

**Approach 1 — check at runtime:**

```java
static String joinNonEmpty(String... values) {
    if (values == null || values.length == 0) {
        throw new IllegalArgumentException("At least one value is required");
    }
    return String.join(",", values);
}
```

**Approach 2 — require the first element in the signature:**

```java
static String joinNonEmpty(String first, String... rest) {
    StringBuilder builder = new StringBuilder(first);
    for (String value : rest) {
        builder.append(',').append(value);
    }
    return builder.toString();
}

joinNonEmpty("A");          // A
joinNonEmpty("A", "B", "C"); // A,B,C
// joinNonEmpty(); // LỖI BIÊN DỊCH: thiếu đối số first
```

In approach 2, the call cannot omit the `first` parameter, yet a `null` policy still needs to be defined: `joinNonEmpty((String) null)` is permitted by Java at the reference-type level. Which approach to use depends on the API contract; do not assume varargs automatically validates data integrity.

### 8.2. Avoid APIs with too many varargs overloads

When combining multiple overloads with varargs, empty calls, `null`, or convertible argument types can lead to unintuitive results or compile-time ambiguity errors. Naming methods with clear intent and separating fixed parameters from optional element sets yields a more readable design.

### 8.3. Do not rely on performance guesses

Varargs brings convenient syntax, yet the variable-argument part is represented as an array. On very hot paths, some calls may cause the program to allocate intermediate arrays; the JIT may optimize depending on the situation. Only replace varargs with overloads or specialized paths when actual measurements show it is worthwhile.

### 8.4. Be cautious with varargs containing generic types

For example, `List<String>... lists` has a runtime array type whose element involves a generic type that does not preserve full type information. The compiler may issue warnings about *heap pollution*. This is a different issue from argument count, yet still important when designing APIs. Avoid writing values of the wrong type into the varargs array and only use `@SafeVarargs` when the method truly satisfies the safety conditions promised by the annotation. `@SafeVarargs` is a modern API (added after Java 5) and is not a tool to arbitrarily ignore errors.

## 9. Comprehensive example: accepting a flexible list of IDs

The program below shows an API with a fixed parameter, calls with 0, 1, multiple arguments, and an existing array:

```java
import java.util.Arrays;

public class BatchRequestDemo {
    static void submit(String batchName, long... ids) {
        if (ids == null) {
            throw new IllegalArgumentException("ids must not be null");
        }

        System.out.println(batchName + ": " + Arrays.toString(ids));
        if (ids.length == 0) {
            System.out.println("No items selected");
            return;
        }

        for (long id : ids) {
            if (id <= 0) {
                throw new IllegalArgumentException("Invalid id: " + id);
            }
        }
        System.out.println("Accepted " + ids.length + " items");
    }

    public static void main(String[] args) {
        submit("empty");
        submit("single", 101L);
        submit("multiple", 101L, 102L, 103L);

        long[] imported = {201L, 202L};
        submit("from-array", imported);
    }
}
```

Output:

```text
empty: []
No items selected
single: [101]
Accepted 1 items
multiple: [101, 102, 103]
Accepted 3 items
from-array: [201, 202]
Accepted 2 items
```

The `submit` method does not need three different versions for each ID count. The `batchName` parameter must always be present; the `ids` part can be empty or receive multiple IDs. Data validation is performed on the actual array, independent of how the caller wrote the invocation.

In real applications, replace `System.out.println` with business processing while preserving input-contract validation principles. A batch processing method should also clearly define whether having no IDs is acceptable.

## 10. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Varargs requires at least one argument." | The varargs part can accept 0 elements. Only preceding fixed parameters are mandatory. |
| "No arguments means a `null` array." | An empty varargs call provides a zero-length array. A `null` array is an explicit pass or corresponding fixed call. |
| "An array-typed argument means one element." | If the argument matches the parameter's array type, the array is passed directly, with its own number of elements. |
| "Varargs at runtime is a special flexible list." | The varargs parameter is represented as an array. |
| "Passing an array to varargs always copies it." | An existing array is normally passed by the same reference; modifying elements in the method can affect the caller. |
| "A varargs method always beats a regular overload." | The compiler considers methods applicable to fixed-arity calls before requiring varargs expansion. |
| "You can overload `String[]` and `String...`." | Both declarations have the same parameter type in the signature, causing a duplicate method. |
| "Using `Long...` and `long...` is the same." | Wrapper arrays and primitive arrays have different semantics, including boxing and the ability to hold `null`. |

## References

- [Java Language Specification, Java SE 25 – §8.4.1 Formal Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1) — syntax and position of varargs parameters.
- [Java Language Specification, Java SE 25 – §15.12.2 Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2) — overload evaluation phases, including variable-arity invocations.
- [Java Language Specification, Java SE 25 – §15.12.4.2 Evaluate Arguments](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.4.2) — argument evaluation and array creation for varargs calls.
- [Java SE 25 API – `Arrays.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html) — defensive copying when retaining the input array is required.
