# Varargs Combined with Primitives and Autoboxing

## 1. Problem and goals

In Java, sometimes a method needs to accept a non-fixed number of arguments. For instance, a sum operation may accept two numbers, five numbers, or none at all:

```java
sum(10, 20);
sum(10, 20, 30, 40);
sum();
```

The **variable arity parameters** feature, commonly called **varargs**, was introduced in Java 5. At the same time, Java added **autoboxing/unboxing** to convert automatically between primitive types like `int` and their corresponding wrapper classes like `Integer`. These two features work together, yet **do not turn a primitive array into a wrapper array**, and they significantly affect overloaded method selection (*overloading*).

This lesson belongs to the **Varargs** chapter of the `JAVA_VERSION_JAVA5` module and focuses strictly on rules and programming habits that remain practical in modern Java. After this lesson, you should be able to explain:

- how `int...` differs from `Integer...` in array type, boxing conversions, and `null` handling;
- which calls can autobox, unbox, or widen numeric types, and which calls are invalid;
- why a method accepting fixed arguments can be selected before a varargs overload;
- when an array is passed directly to the method and when the compiler creates an array to hold the arguments;
- how to design clear varargs APIs that avoid performance pitfalls, overload ambiguity, and null-handling errors.

## 2. Varargs syntax and its array nature

A varargs declaration places an ellipsis after the **element type**:

```java
static long sum(int... numbers) {
    long total = 0;
    for (int number : numbers) {
        total += number;
    }
    return total;
}
```

The method can be called with zero, one, or multiple `int` arguments:

```java
sum();                   // 0
sum(7);                  // 7
sum(7, 8, 9);            // 24
sum(new int[] {7, 8, 9}); // 24
```

**Inside the method body, `numbers` has type `int[]`.** The two declarations below are equivalent in signature at the method level, so both cannot be declared in the same class:

```java
static void inspect(int... values) {
    System.out.println(values.length);
}

// Không thể bổ sung một overload cùng tên với:
// static void inspect(int[] values) { ... }
// Lỗi khai báo trùng chữ ký.
```

The call `inspect(1, 2, 3)` is handled equivalently to creating a three-element `int[]` array to pass to the method. The call `inspect()` provides an array with zero elements. If an `int[]`-typed expression is already passed, that array can be used directly without requiring a new array to be created.

Declaration rules remain in force in modern Java:

- A method has at most **one varargs parameter**, and that parameter must be at the **end of the parameter list**.
- Parameters preceding varargs are fixed parameters: `void log(String prefix, Object... args)`.
- Each element is checked and converted according to the type declared by varargs; Java does not automatically turn every argument into `Object`.

Example:

```java
static void log(String prefix, int... codes) {
    for (int code : codes) {
        System.out.println(prefix + ": " + code);
    }
}

log("HTTP", 200, 201, 204);
log("HTTP"); // Không có phần tử nào.
```

## 3. How do `int...` and `Integer...` differ?

The two declarations below accept **two different array types**:

```java
static int totalPrimitive(int... numbers) {
    int total = 0;
    for (int value : numbers) {
        total += value;
    }
    return total;
}

static int totalWrapper(Integer... numbers) {
    int total = 0;
    for (Integer value : numbers) {
        total += value; // Unboxing Integer thành int khi cộng.
    }
    return total;
}
```

| Criterion | `int...` | `Integer...` |
| --- | --- | --- |
| Parameter type in method body | `int[]` | `Integer[]` |
| Array elements | Primitive `int` values | `Integer` references |
| Calling with `(1, 2, 3)` | Elements are in `int` form | Boxes each `int` to `Integer` |
| Calling with individual `Integer` | Can unbox the element | Matches reference type |
| Passing a whole `int[]` array | Allowed | Does not auto-convert to `Integer[]` |
| Passing a whole `Integer[]` array | Does not auto-convert to `int[]` | Allowed |
| An element is `null` | Cannot be represented | Can occur and requires checking |
| Boxing/unboxing risk during computation | None arising from `int` elements | Occurs when passing primitives and using numbers in arithmetic |

Both methods are varargs. When calling `totalWrapper(1, 2, 3)`, Java can perform boxing for each argument:

```java
System.out.println(totalPrimitive(1, 2, 3)); // 6
System.out.println(totalWrapper(1, 2, 3));   // 6
```

However, there is no mechanism to **automatically convert an entire primitive array into a wrapper array**, or vice versa:

```java
int[] raw = {1, 2, 3};
Integer[] boxed = {1, 2, 3};

totalPrimitive(raw); // Hợp lệ: int[].
totalWrapper(boxed); // Hợp lệ: Integer[].

// totalWrapper(raw);      // Lỗi biên dịch: int[] không phải Integer[].
// totalPrimitive(boxed);  // Lỗi biên dịch: Integer[] không phải int[].
```

Reason: Java only performs boxing/unboxing for matching **element expressions** in a varargs call; it does not bulk-convert elements of one array into another array type. `int[]` and `Integer[]` have no inheritance relationship or array-level boxing conversion.

### 3.1. Passing individual wrappers to primitive varargs

Unboxing can still occur when passing an `Integer` variable as **one element** of `int...`:

```java
Integer count = Integer.valueOf(5);
System.out.println(totalPrimitive(count, 2)); // 7
```

Semantically, the `count` argument is unboxed to `int` to become an element of the `int[]` array.

If `count == null`, unboxing will throw `NullPointerException` before the method body can process that element. Replacing an `Integer...` parameter with `int...` does not automatically guarantee that every call with wrappers is null-safe.

### 3.2. Passing individual primitives to wrapper varargs

In the opposite direction:

```java
int count = 5;
System.out.println(totalWrapper(count, 2)); // 7
```

Each primitive argument can be boxed into `Integer` when creating `Integer[]`. Inside `totalWrapper`, the expression `total += value` again requires unboxing. The code runs properly but performs extra type conversions and may incur object/array creation costs, depending on JVM optimizations.

If there is no need to represent `null` or use wrapper objects, prefer `int...` for pure integer arithmetic.

## 4. Widening, boxing, and permitted calls

Java has two conversion groups easily confused when calling varargs:

- **Widening primitive**: widening a primitive type, such as `int` to `long`.
- **Boxing/unboxing**: converting between a primitive type and its corresponding wrapper, such as `int` <-> `Integer`.

When considering each varargs element, Java can use conversions permitted in an *invocation context*, including boxing followed by reference widening, or unboxing followed by primitive widening. However, **not every conversion chain is valid**.

Consider the methods:

```java
static void takeInt(int... values) { }
static void takeLong(long... values) { }
static void takeInteger(Integer... values) { }
static void takeLongWrapper(Long... values) { }
static void takeNumber(Number... values) { }
```

| Call | Valid? | Reason |
| --- | --- | --- |
| `takeInt(1, 2)` | Yes | Elements are `int` |
| `takeInt(Integer.valueOf(1))` | Yes | Unboxing `Integer` -> `int` |
| `takeLong(1)` | Yes | Widening `int` -> `long` |
| `takeInteger(1)` | Yes | Boxing `int` -> `Integer` |
| `takeNumber(1)` | Yes | Boxing `int` -> `Integer` then widening reference -> `Number` |
| `takeLongWrapper(1L)` | Yes | Boxing `long` -> `Long` |
| `takeLongWrapper(1)` | **No** | Does not auto-widen `int` -> `long` then box to `Long` |
| `takeLongWrapper(Integer.valueOf(1))` | **No** | Does not auto-unbox, widen, and re-box to `Long` |
| `takeInteger(new int[] {1, 2})` | **No** | Does not convert `int[]` array to `Integer[]` |
| `takeInt(new Integer[] {1, 2})` | **No** | Does not convert `Integer[]` array to `int[]` |

For example, when passing `Long`, make the type explicit:

```java
takeLongWrapper(1L);                 // long -> Long.
takeLongWrapper(Long.valueOf(1L));  // Long trực tiếp.
takeLong(1);                        // int -> long, không boxing.
```

Do not misinterpret the validity of `takeLong(1)` as a rule that "`int` can automatically turn into any numeric wrapper".

### 4.1. Why can an array become one element of Object varargs?

With `Object...`, the parameter type is actually `Object[]`. A single argument of type `int[]` is still **one object** because every array in Java is an object, yet `int[]` **is not an `Object[]`**:

```java
static int argumentCount(Object... args) {
    return args.length;
}

System.out.println(argumentCount(1, 2));                 // 2
System.out.println(argumentCount(new int[] {1, 2}));     // 1
System.out.println(argumentCount(new Integer[] {1, 2})); // 2
```

Explanation:

1. With `argumentCount(1, 2)`, both numbers are boxed into `Integer`s and placed into `Object[]`.
2. With `argumentCount(new int[] {1, 2})`, `int[]` cannot stand in for the whole `Object[]` parameter; the call is treated as one `Object`-typed element. The result is a varargs array with **one** element, which is the `int[]` object itself.
3. With `argumentCount(new Integer[] {1, 2})`, `Integer[]` can convert to `Object[]` via reference widening between array types. Therefore the array is passed as **the entire varargs argument**, and `args.length == 2`.

If you want to pass a whole `Integer[]` as **one Object element**, cast explicitly:

```java
Integer[] numbers = {1, 2};
System.out.println(argumentCount((Object) numbers)); // 1
```

This is a common real-world pitfall with logging, message-building, or `Object...`-accepting APIs: primitive arrays and wrapper arrays can produce different varargs results.

## 5. Varargs combined with overloaded methods

Java selects overloads at **compile time** based on applicable methods. According to the Java Language Specification (JLS), method evaluation consists of three phases in order:

| Phase | Invocation type considered | Example |
| --- | --- | --- |
| 1 — Strict invocation | Methods accepting fixed argument count; no boxing/unboxing needed | `int` -> `long`, `Integer` -> `Object` |
| 2 — Loose invocation | Methods accepting fixed argument count; boxing/unboxing permitted | `int` -> `Integer`, `Integer` -> `int` |
| 3 — Variable arity | Expanding arguments into varargs elements | `takeInteger(1, 2, 3)` |

**As soon as applicable candidates are found in a phase, the compiler does not consider subsequent phases.** Within that phase, Java proceeds to pick the most specific method; if a unique choice cannot be determined, the call may be reported as ambiguous.

### 5.1. Primitive widening beats an overload that must expand varargs

```java
static String select(long value) {
    return "long";
}

static String select(Integer... values) {
    return "Integer...";
}

System.out.println(select(5)); // long
```

The call `select(5)` has one `int`-typed argument. `select(long)` applies immediately in phase 1 via widening `int` -> `long`, while `select(Integer...)` needs to expand arguments into an array and is only a candidate in phase 3. As a result, `select(long)` is selected.

If the argument has type `Integer`, the `select(long)` overload can still win in phase 2 via unboxing followed by widening, before considering varargs expansion.

### 5.2. Boxing to a fixed parameter can beat primitive varargs

```java
static String dispatch(Integer value) {
    return "Integer";
}

static String dispatch(int... values) {
    return "int...";
}

System.out.println(dispatch(5));                // Integer
System.out.println(dispatch(new int[] {5, 6})); // int...
```

`dispatch(5)` does not match `dispatch(Integer)` in phase 1, yet matches in phase 2 via boxing. `dispatch(int...)` with **a single individual integer** requires phase 3, so it is skipped. When passing `new int[] {5, 6}` directly, `dispatch(int...)` instead applies by array type in phase 1.

**Key takeaway:** varargs is not always evaluated in phase 3. If the last argument is already an array compatible with the varargs array parameter type, the method can apply in **fixed-arity** form in phase 1 or phase 2.

### 5.3. Two varargs overloads can cause ambiguity

```java
static void record(int... values) {
    System.out.println("primitive");
}

static void record(Integer... values) {
    System.out.println("wrapper");
}

// record();   // Lỗi biên dịch: hai phương thức đều áp dụng được.
// record(1);  // Lỗi biên dịch: không có overload cụ thể nhất.
// record(null); // Lỗi biên dịch: null hợp lệ với int[] và Integer[].

record(new int[] {1});             // Chọn record(int...).
record(new Integer[] {1});         // Chọn record(Integer...).
```

With `record(1)`, both varargs expansions are applicable in phase 3: one uses an `int` element, the other boxes to `Integer`. There is no universal "primitive always beats wrapper" rule to break ambiguity in this case.

With `record()`, both can receive their respective empty arrays. `int[]` and `Integer[]` have no relationship making one overload more specific than the other. Using distinct method names or removing one of the two overloads is usually easier to maintain.

## 6. Three different null scenarios

Because varargs is essentially an array, you must distinguish a **null array**, an **array with a null element**, and a **null wrapper being unboxed**.

### 6.1. The entire varargs array is null

```java
static void printCount(Integer... values) {
    System.out.println(values.length);
}

// Biên dịch được, nhưng thường có cảnh báo gọi kiểu non-varargs:
printCount(null); // Truyền một Integer[] null, gây NullPointerException.
```

`null` is compatible with the `Integer[]` array parameter type in fixed-arity invocation form. No empty array is created for this call. When the method body accesses `values.length`, Java throws `NullPointerException`.

To express intent clearly:

```java
printCount();                    // Mảng rỗng; in 0.
printCount(new Integer[] {});    // Mảng rỗng; in 0.
printCount((Integer[]) null);    // Mảng null; sẽ ném NPE nếu dùng length.
```

### 6.2. An array containing one null element

```java
static void inspect(Integer... values) {
    System.out.println("Số phần tử: " + values.length);
    System.out.println("Phần tử đầu: " + values[0]);
}

inspect((Integer) null);
// Số phần tử: 1
// Phần tử đầu: null
```

Here, the expression has static type `Integer`. Java creates an `Integer[]` of length 1 and places the null element inside it. This is not the same as `inspect((Integer[]) null)`.

If the method body uses `values[0].intValue()`, arithmetic operators, or assigns the element to `int`, **unboxing the null element** will throw `NullPointerException`.

### 6.3. A null wrapper passed to primitive varargs

```java
static void check(int... values) {
    System.out.println(values.length);
}

Integer missing = null;
// check(missing); // Hợp lệ lúc biên dịch nhưng unboxing gây NPE.
// check(null);    // Truyền int[] null; NPE nếu truy cập values.length.
```

With `check(missing)`, `Integer` must unbox to `int` to become a varargs element; the error occurs **before entering the method body**. With `check(null)`, `null` acts as the `int[]` argument of a fixed-arity call, so the method is invoked with a null array.

### 6.4. Null can also make overload calls ambiguous

Returning to two signatures:

```java
static void choose(Integer value) { }
static void choose(int... values) { }

// choose(null); // Lỗi biên dịch: null có thể là Integer hoặc int[].
choose((Integer) null); // Chọn choose(Integer).
choose((int[]) null);   // Chọn choose(int...) với mảng null.
```

Casting helps the compiler distinguish signatures, yet does not automatically make null data safe. When designing APIs, clearly specify whether null is valid, and consider using `Objects.requireNonNull` at processing boundaries.

## 7. Complete example: aggregating codes and routing calls

The following `VarargsBoxingDemo.java` file runs on modern Java without external libraries. This pattern separates method names by meaning, avoiding varargs overloads prone to ambiguity.

```java
import java.util.Objects;

public class VarargsBoxingDemo {
    static long sumPrimitive(int... values) {
        Objects.requireNonNull(values, "values");

        long result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }

    static long sumWrapper(Integer... values) {
        Objects.requireNonNull(values, "values");

        long result = 0;
        for (Integer value : values) {
            result += Objects.requireNonNull(value, "element");
        }
        return result;
    }

    static String route(long value) {
        return "long";
    }

    static String route(Integer... values) {
        return "Integer...";
    }

    static String tag(Integer value) {
        return "Integer";
    }

    static String tag(int... values) {
        return "int...";
    }

    static int countObjects(Object... args) {
        Objects.requireNonNull(args, "args");
        return args.length;
    }

    public static void main(String[] args) {
        int[] raw = {1, 2, 3};
        Integer[] boxed = {1, 2, 3};

        System.out.println(sumPrimitive(raw));           // 6
        System.out.println(sumPrimitive(4, 5));          // 9
        System.out.println(sumWrapper(boxed));           // 6
        System.out.println(sumWrapper(4, 5));            // 9

        System.out.println(route(7));                    // long
        System.out.println(tag(7));                      // Integer
        System.out.println(tag(new int[] {7, 8}));       // int...

        System.out.println(countObjects(raw));           // 1
        System.out.println(countObjects(boxed));         // 3
        System.out.println(countObjects((Object) boxed)); // 1
    }
}
```

Run:

```bash
javac VarargsBoxingDemo.java
java VarargsBoxingDemo
```

Output:

```text
6
9
6
9
long
Integer
int...
1
3
1
```

Explanation of relationships among the concepts:

1. `sumPrimitive(raw)` receives the `int[]` array itself; `sumPrimitive(4, 5)` receives two elements and may need a new `int[]` array.
2. `sumWrapper(boxed)` receives `Integer[]`; `sumWrapper(4, 5)` boxes the `int` arguments when creating elements for `Integer[]`.
3. `route(7)` picks the `long` overload via widening in phase 1, ahead of `Integer...`.
4. `tag(7)` picks the `Integer` overload via boxing in phase 2, ahead of `int...` which must expand in phase 3.
5. `countObjects(raw)` is **one** argument of object type `int[]`; `countObjects(boxed)` can pass the entire `Integer[]` as `Object[]`, so it sees **three** elements.
6. `countObjects((Object) boxed)` deliberately casts to `Object` to treat the entire `Integer[]` as **one element** of varargs.

## 8. Practical pitfalls when using generic varargs APIs

A common example involves `Arrays.asList(T... elements)`:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> a = Arrays.asList(1, 2, 3);
System.out.println(a.size()); // 3

List<int[]> b = Arrays.asList(new int[] {1, 2, 3});
System.out.println(b.size()); // 1
System.out.println(b.get(0).length); // 3
```

`Arrays.asList` accepts varargs of generic type `T`. With three arguments `1, 2, 3`, `T` is inferred as `Integer` (with boxing). However, when passing an `int[]` directly, `T` is inferred as `int[]`: **the entire primitive array is a single element of `List<int[]>`**.

This explains why you should not assume a generic varargs method will automatically turn `int[]` into `List<Integer>`. If you need a list of integers iterable in object form, convert elements explicitly or use an appropriate API:

```java
int[] numbers = {1, 2, 3};

List<Integer> boxedNumbers =
    Arrays.stream(numbers).boxed().toList(); // Java 16+.

System.out.println(boxedNumbers); // [1, 2, 3]
```

`Arrays.stream(numbers)` creates an `IntStream` for the primitive values; `boxed()` converts each element to `Integer`; `toList()` creates the resulting list. If you need to support Java versions earlier than Java 16, you can use `collect(java.util.stream.Collectors.toList())` (Java 8+). For purely computational tasks, do not box only to compute again on wrappers.

Another note: generic varargs like `List<String>...` can produce *heap pollution* warnings because the element type is not a *reifiable* type. `@SafeVarargs` is only appropriate when the method author has verified that the varargs operations are genuinely safe; do not use the annotation mechanically to suppress warnings. The `int...` and `Integer...` cases normally do not have *heap pollution* issues caused by a generic element type.

## 9. Performance and sensible API design

### 9.1. Prefer primitive varargs for pure numeric data

For frequent computations on primitive data, `int...` or `long...` avoids needing to create a wrapper object for each element. `Integer...` may require boxing when passing `int` and unboxing when adding, while also permitting null elements.

However, every varargs call in argument-expanding form has semantics equivalent to supplying an array. The compiler/JIT can optimize away part of the execution cost; do not assert that varargs always allocates a physical array on every call in machine code. When performance matters, measure on the actual execution path.

### 9.2. For large data volumes, consider accepting an existing array or stream

If you already have an `int[]`, pass it directly to `sumPrimitive(int...)`. For numeric stream processing problems, an API accepting `IntStream` may fit better to avoid unnecessary boxing. If data grows incrementally and changes continuously, a collection may suit better than varargs.

Do not use an `Object...` method as a catch-all entry point for every data type if the API needs to commit clearly that elements are integers: casting, runtime checks, and differences between primitive/wrapper arrays make calls hard to understand.

### 9.3. Control modification of argument arrays

When a caller passes an existing compatible array, the varargs parameter can point to **the caller's exact array**. For example:

```java
static void overwriteFirst(int... values) {
    if (values.length > 0) {
        values[0] = 99;
    }
}

int[] source = {1, 2};
overwriteFirst(source);
System.out.println(source[0]); // 99
```

Treat varargs input as read-only data unless there is a contract permitting mutation. If internal modification is needed, copy the array beforehand with `Arrays.copyOf`. With `Integer...`, modifying **elements in the array** can still affect the caller, even though `Integer` objects themselves are immutable.

### 9.4. Do not create overloads whose calls are hard to predict

Avoid publicly exposing both `process(int...)` and `process(Integer...)` simultaneously unless there is a clear reason and call ambiguity has been evaluated. Distinct method names are usually better if the two variants perform different behaviors or have different null conventions.

When a method requires a minimum of one number, you can define `sum(int first, int... rest)` so that a call to `sum()` is invalid right at compile time. This is an API choice meant to express input conditions clearly.

## 10. Checklist for analyzing varargs calls

When encountering a hard-to-predict call, follow this sequence:

1. **Identify the element type** in the declaration: `int...`, `Integer...`, `Long...`, `Number...`, or `Object...`.
2. **Rewrite the corresponding array type**: `int[]`, `Integer[]`, `Long[]`, `Number[]`, `Object[]`.
3. **Check whether the last argument is already a compatible array.** If so, the method can apply as a fixed-arity call without expanding varargs.
4. **If varargs must be expanded, inspect each argument**: is primitive widening, boxing, unboxing, or boxing followed by reference widening needed?
5. **If there are overloads, evaluate the three phases in order**: strict invocation -> loose invocation -> variable arity. Pick the most specific method **in the first phase that has candidates**.
6. **Pinpoint the exact role of null**: null at the array parameter, a null wrapper element, or a null wrapper needing unboxing.
7. **Check the impact on the caller's array**: can it be mutated directly, and is boxing overhead worth considering?

## 11. Self-check exercises

Given the program (read and predict; no need to include the error-causing lines in a runnable program):

```java
class Exercise {
    static String f(long value) { return "long"; }
    static String f(Integer... values) { return "Integer..."; }

    static int g(Object... values) { return values.length; }

    static void h(int... values) { }
    static void h(Integer... values) { }

    public static void main(String[] args) {
        System.out.println(f(3));
        System.out.println(g(new int[] {1, 2}));
        System.out.println(g(new Integer[] {1, 2}));
        System.out.println(g((Object) new Integer[] {1, 2}));

        // h();              // Có biên dịch được không?
        // h(3);             // Có biên dịch được không?
        // h(new int[] {3}); // Có biên dịch được không?
    }
}
```

**Questions:**

1. What do the four `println` lines print in order?
2. Why does `f(3)` not pick `f(Integer...)` even though `3` can be boxed?
3. Why do `g(new int[] {1, 2})` and `g(new Integer[] {1, 2})` differ?
4. Among the three calls `h()`, `h(3)`, `h(new int[] {3})`: which is valid, and which is ambiguous?
5. With the method `static void x(Long... values)`, are the calls `x(1)` and `x(1L)` equally valid? Explain.

**Answers:**

1. The results in order are `long`, `1`, `2`, `1`.
2. `f(long)` applies immediately in phase 1 via widening `int` -> `long`; `f(Integer...)` in expanded form must wait until phase 3.
3. `int[]` is a single `Object`, whereas `Integer[]` is compatible with `Object[]` and can be passed as the entire varargs array. Casting `(Object)` forces the wrapper array to become a single element.
4. `h()` and `h(3)` are ambiguous because both `int...` and `Integer...` apply via varargs without a most specific overload. `h(new int[] {3})` is valid and picks `h(int...)`.
5. `x(1)` is invalid: it does not auto-widen `int` to `long` and then box to `Long`. `x(1L)` is valid via boxing `long` -> `Long`.

## 12. References

- [Java Language Specification — Variable Arity Method Declarations, section 8.4.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): declaration and rules for varargs parameters.
- [Java Language Specification — Method Invocation Expressions, section 15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): three phases of overload resolution and variable-arity invocations.
- [Java Language Specification — Invocation Contexts, section 5.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.3): type conversions when passing parameters.
- [Java Language Specification — Boxing/Unboxing Conversions, sections 5.1.7–5.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7): boxing and unboxing rules.
- [Java SE API — java.util.Arrays](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html): `asList` and array-handling APIs.

**Key takeaway:** `int...` is `int[]`, while `Integer...` is `Integer[]`. Boxing/unboxing applies to **each element argument** per method invocation rules, and does not automatically convert an entire array from one type to the other. For overloading, fixed-arity phases are evaluated before variable arity; for `null`, you must distinguish a null array from a null element. Choose the varargs type based on the API contract, null acceptance, and data-processing needs, rather than out of convenience for the ellipsis syntax.
