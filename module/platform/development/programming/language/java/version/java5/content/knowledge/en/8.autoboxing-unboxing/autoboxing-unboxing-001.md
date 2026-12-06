# Automatic Conversion Between Primitives and Wrapper Classes

## 1. What problem do boxing and unboxing solve?

Java has two common groups of types:

- **Primitive types**, such as `int`, `double`, `boolean`: directly represent a value belonging to the value set of that type.
- **Reference types**, which include **wrapper classes** such as `Integer`, `Double`, `Boolean`: the value of a variable is a reference to an object or `null`.

Java generics only accept **reference type arguments**. Therefore, code like `List<int>` is invalid, whereas `List<Integer>` is valid. Before automatic conversion existed, passing an `int` where an `Integer` was needed, and then getting the `int` back, required explicit conversion code.

Since Java 5, the compiler has supported:

- **Autoboxing**: automatically converting a primitive value to the corresponding wrapper class object when the context allows.
- **Unboxing**: automatically extracting a primitive value from a corresponding wrapper class reference when the context requires a primitive.

Example:

```java
int raw = 42;
Integer boxed = raw;     // Autoboxing: int -> Integer.
int restored = boxed;   // Unboxing: Integer -> int.

System.out.println(boxed);    // 42
System.out.println(restored); // 42
```

This feature remains an essential part of modern Java: it helps work with Collections, generic methods, Stream, callbacks, and APIs that use wrapper classes. However, **concise syntax does not mean the two groups of types have become one**. Automatic conversion has consequences regarding `null`, comparison operations, performance, and expression semantics.

## 2. The eight pairs of primitive types and wrapper classes

| Primitive | Wrapper | Boxing example | Unboxing example |
| --- | --- | --- | --- |
| `boolean` | `Boolean` | `Boolean b = true;` | `boolean x = b;` |
| `byte` | `Byte` | `Byte b = (byte) 7;` | `byte x = b;` |
| `short` | `Short` | `Short s = (short) 12;` | `short x = s;` |
| `char` | `Character` | `Character c = 'A';` | `char x = c;` |
| `int` | `Integer` | `Integer i = 42;` | `int x = i;` |
| `long` | `Long` | `Long l = 42L;` | `long x = l;` |
| `float` | `Float` | `Float f = 1.5f;` | `float x = f;` |
| `double` | `Double` | `Double d = 1.5;` | `double x = d;` |

Each corresponding wrapper class represents a primitive type. The wrapper classes in the table are reference types and can accept `null`; ordinary primitive variables cannot.

Note:

- `String` is not a wrapper class for a primitive. `String text = 42;` is not valid through autoboxing alone.
- `Void` does not have a primitive value `void` for boxing/unboxing like the eight pairs above. `void` is used in declarations of methods that do not return a result.
- Primitives and wrappers **cannot be substituted arbitrarily** for one another: `int[]` differs from `Integer[]` and `List<int>` is still invalid.

## 3. How does the compiler perform the conversion?

Semantically, autoboxing of `int` to `Integer` can be envisioned using `Integer.valueOf(int)`; unboxing of `Integer` to `int` can be envisioned using `intValue()`.

```java
int quantity = 5;

// Cách viết tự động:
Integer boxedAutomatically = quantity;
int unboxedAutomatically = boxedAutomatically;

// Cách viết tường minh tương đương về giá trị:
Integer boxedExplicitly = Integer.valueOf(quantity);
int unboxedExplicitly = boxedExplicitly.intValue();
```

This is a **semantic explanation**, not a guarantee that the machine code always contains exactly two calls as in the example. The JDK/JVM may optimize the compilation and execution process, as long as it preserves the observable behavior according to the specification.

### Autoboxing

```text
int value = 5
     |
     | boxing (theo nghĩa Integer.valueOf(value))
     v
Integer boxed = 5
```

### Unboxing

```text
Integer boxed = Integer.valueOf(5)
     |
     | unboxing (theo nghĩa boxed.intValue())
     v
int value = 5
```

Wrapper classes **do not change their internal value after creation**. For example, `Integer` is immutable; an operation producing a new result does not modify an existing `Integer` object.

## 4. Contexts where Java automatically performs boxing/unboxing

### 4.1. Variable assignment and method return

```java
public class AssignmentDemo {
    static Integer asWrapper(int value) {
        return value; // Boxing.
    }

    static int asPrimitive(Integer value) {
        return value; // Unboxing; nếu value == null sẽ ném NPE.
    }

    public static void main(String[] args) {
        Integer wrapped = 7;  // Boxing ở phép gán.
        int raw = wrapped;    // Unboxing ở phép gán.

        System.out.println(asWrapper(raw)); // 7
        System.out.println(asPrimitive(wrapped)); // 7
    }
}
```

Whether a method declares `Integer` or `int` still matters. The `Integer` type can represent the absence of a value with `null`; `int` must always have a valid value.

### 4.2. Passing method arguments

```java
static void printWrapper(Integer value) {
    System.out.println(value);
}

static void printPrimitive(int value) {
    System.out.println(value);
}

printWrapper(10);              // int -> Integer.
printPrimitive(Integer.valueOf(10)); // Integer -> int.
```

The compiler applies the appropriate conversion when determining a valid call. However, Java does not automatically convert a `String` such as `"10"` into an `Integer` simply because the parameter requires an integer.

### 4.3. Arithmetic expressions

```java
Integer left = 10;
Integer right = 20;

int total = left + right;     // Unboxing hai toán hạng, cộng int.
Integer boxedTotal = left + right; // Cộng int, sau đó boxing kết quả.

System.out.println(total);      // 30
System.out.println(boxedTotal); // 30
```

When an arithmetic operator needs a primitive value, the appropriate wrappers are unboxed. The result of the expression depends on the **numeric promotion** rules and operand types, and can then be boxed if assigned to a wrapper.

### 4.4. Boolean conditions

```java
Boolean enabled = Boolean.TRUE;

if (enabled) { // Unboxing Boolean -> boolean.
    System.out.println("Đang bật");
}

Boolean first = true;
Boolean second = false;
boolean both = first && second; // Hai toán hạng Boolean được unboxing.
```

Pay attention to `Boolean` being able to hold `null`; for example, `if (enabled)` will throw `NullPointerException` when `enabled == null`.

## 5. Important application: generics and Collections

In Java, the type parameter of `List<E>` must be a **reference type**, so you cannot declare `List<int>`. We use `List<Integer>`, while converting between elements and primitive variables usually happens automatically.

```java
import java.util.ArrayList;
import java.util.List;

public class CollectionBoxingDemo {
    public static void main(String[] args) {
        List<Integer> scores = new ArrayList<>();

        scores.add(8);          // Boxing: int -> Integer.
        scores.add(9);          // Boxing.

        int first = scores.get(0); // Unboxing: Integer -> int.

        int sum = 0;
        for (Integer score : scores) {
            sum += score;      // Unboxing trong phép cộng.
        }

        System.out.println(first); // 8
        System.out.println(sum);   // 17
    }
}
```

With the loop `for (Integer score : scores)`, the loop variable has a wrapper type; the addition to `int sum` is where unboxing is needed. If you write `for (int score : scores)`, Java unboxes each element when assigning it to the loop variable.

### 5.1. Boxing with `Map` and other generic types

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> frequency = new HashMap<>();
frequency.put("java", 2);   // int -> Integer.

Integer boxedCount = frequency.get("java");
int count = boxedCount;     // Integer -> int.
```

This convenience helps Collections interoperate with primitives, but it also makes missing data (`null`) dangerous if unboxed without checking. Section 8 presents how to handle it safely.

### 5.2. Generic methods still use reference types

```java
static <T> T identity(T value) {
    return value;
}

Integer wrapped = identity(100); // int được boxing thành Integer.
int raw = identity(100);         // Boxing để tham gia generic, rồi unboxing.
```

The compiler infers the type argument `T` as a suitable reference type, usually `Integer` in this example. It does not specialize the generic method into `identity(int)`. This is a point to keep in mind when designing modern generic APIs.

## 6. Boxing is not every numeric type conversion

Java primitives have their own numeric conversion rules such as widening (`int` to `long`). **Boxing**, **unboxing**, and **primitive widening** are not the same operation.

```java
int x = 10;
long widened = x;        // Widening primitive: int -> long.
Integer boxed = x;      // Boxing: int -> Integer.
Long longBoxed = 10L;   // Boxing: long -> Long.

Number number = x;      // int -> Integer, rồi widening reference -> Number.
Object object = x;      // int -> Integer, rồi widening reference -> Object.

long fromWrapper = boxed; // Integer -> int (unbox), rồi int -> long.

// Long invalid = x;     // Lỗi: không tự int -> long -> Long trong phép gán.
// Long alsoInvalid = boxed; // Lỗi: Integer không chuyển trực tiếp sang Long.
```

If you truly need a `Long` from an `int`, you can use:

```java
Long explicit = Long.valueOf((long) x);
Long viaLongLiteral = 10L;
```

Do not infer that because "Java automatically boxes", all numeric types are converted back and forth. `Integer`, `Long`, and `Double` are **different classes**; autoboxing uses the wrapper pair corresponding to the specific primitive type.

### 6.1. Converting a wrapper to a larger primitive

```java
Integer age = 25;
long ageAsLong = age;       // Unboxing Integer -> int, widening -> long.
double ageAsDouble = age;   // Unboxing Integer -> int, widening -> double.
```

Both assignments are valid; if `age == null`, the unboxing process still throws `NullPointerException` **before** widening is performed.

### 6.2. String conversion is a different operation

```java
int parsed = Integer.parseInt("42");   // String -> int.
Integer parsedWrapper = Integer.valueOf("42"); // String -> Integer.
String text = String.valueOf(42);     // int -> String.

// Integer invalid = "42";           // Không có autoboxing String -> Integer.
```

`parseInt` and `valueOf(String)` can throw `NumberFormatException` if the string is invalid. Parsing text is explicit API logic, not part of the autoboxing/unboxing mechanism.

## 7. Overload selection order: widening before boxing in applicable cases

If multiple methods share the same name, boxing can affect **overload resolution**. Java selects a method at compile time according to applicability-checking phases; for ordinary calls, an overload matching via a wider primitive conversion may be considered before an overload requiring boxing.

```java
public class OverloadBoxingDemo {
    static void show(long value) {
        System.out.println("long");
    }

    static void show(Integer value) {
        System.out.println("Integer");
    }

    public static void main(String[] args) {
        show(10);                   // long: int -> long.
        show(Integer.valueOf(10));  // Integer: khớp chính xác.
    }
}
```

Output:

```text
long
Integer
```

In `show(10)`, `int` can undergo widening to `long` directly in the phase that does not require boxing. Therefore Java chooses `show(long)` before considering the need for boxing to call `show(Integer)`.

**You should not rely too heavily on nearly identical overloads between primitives and wrappers** in public APIs, especially when callers may pass `null` or when the API also has varargs. Write signatures that clearly express intent and test common calls with concrete types.

## 8. The most important risk: unboxing `null` causes `NullPointerException`

Wrappers can accept `null`; primitives cannot. Unboxing a `null` reference has no value to extract and causes the program to throw `NullPointerException`.

```java
Integer count = null;

// int actual = count; // Biên dịch được, nhưng ném NullPointerException.
// int next = count + 1; // Cũng ném NullPointerException khi unboxing.
```

Similarly with boolean logic:

```java
Boolean approved = null;

// if (approved) { ... } // Ném NullPointerException.
```

### 8.1. Reading values from a `Map`

`Map.get(key)` can return `null` if there is no mapping for the key or if the map allows `null` values for that key.

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<>();
counts.put("java", 3);

Integer existing = counts.get("java");  // 3.
Integer missing = counts.get("kotlin"); // null.

int safe = (missing == null) ? 0 : missing;
System.out.println(safe); // 0.

// int unsafe = counts.get("kotlin"); // Ném NullPointerException.
```

For data guaranteed to **have no `null` mappings**, `getOrDefault` is a convenient option:

```java
int count = counts.getOrDefault("kotlin", 0);
```

**Important note:** `Map.getOrDefault` returns the mapped value if the key exists, even if that value is `null` in an implementation that permits `null`. In that case, assigning the result to `int` still throws `NullPointerException`. Do not treat `getOrDefault` as a general-purpose `null` filter.

If data may be missing, explicitly decide the policy: use a default value, return a wrapper for the caller to handle absence, or report an error. Do not rely on automatic unboxing to decide for you.

### 8.2. With `Boolean`, safe comparison when nullable

```java
Boolean enabled = null;

if (Boolean.TRUE.equals(enabled)) {
    System.out.println("Enabled");
} else {
    System.out.println("Not explicitly enabled");
}
```

`Boolean.TRUE.equals(enabled)` does not unbox the nullable variable. It only returns `true` when `enabled` is the `Boolean.TRUE` object. This approach is appropriate when `null` means "undetermined" or "not explicitly enabled". If `null` has its own business meaning, you must explicitly handle three states instead of merging it with `false`.

### 8.3. The ternary operator can also unbox

```java
Integer maybe = null;
boolean useValue = true;

// Integer result = useValue ? maybe : 0;
// Có thể ném NullPointerException: biểu thức số cần unbox maybe.
```

The context here is a **numeric conditional expression**. Because one branch is `int` and the other is `Integer`, the type rules of the `?:` operator may require unboxing the `Integer` branch even when the variable receiving the result is `Integer`. If you want to preserve the nullable meaning, design the branches and target type explicitly; if you want to replace `null` with a default, check for `null` first:

```java
Integer maybe = null;
int safe = (maybe == null) ? 0 : maybe;
```

## 9. `==` and `equals`: value differs from object identity

For two primitive variables, `==` compares **values**. For two wrapper references (for example, two `Integer`s), `==` compares **reference identity**, not numeric value.

```java
int a = 1000;
int b = 1000;
System.out.println(a == b); // true: so sánh hai int.

Integer x = 1000;
Integer y = 1000;

System.out.println(x.equals(y)); // true: cùng giá trị Integer.
// x == y so sánh tham chiếu; không nên dùng để so giá trị.
```

Java guarantees that certain cases of boxing small constant values will use identical references per the specification; implementations may reuse additional wrapper objects. Therefore, some tests with small numbers seeing `a == b` as `true` do not establish a general rule for wrapper comparison. **Do not use `==` between two `Integer`s to check for value equality.**

### 9.1. Comparing wrappers properly

```java
Integer left = 1000;
Integer right = 1000;

boolean sameValue = left.equals(right);             // true.
boolean nullSafe = java.util.Objects.equals(left, right); // true.
```

`Objects.equals(a, b)` is useful if one or both wrappers may be `null`. `left.equals(right)` will throw `NullPointerException` if `left` is `null`.

### 9.2. Comparing a wrapper with a primitive can cause unboxing

```java
Integer boxed = 15;
int raw = 15;

System.out.println(boxed == raw); // true: boxed được unboxing thành int.
```

This is a **different rule** from `Integer == Integer`. If `boxed == null`, comparing it with `int` can throw `NullPointerException` because unboxing is needed.

### 9.3. `equals` does not automatically normalize all numeric types

```java
Integer intValue = 10;
Long longValue = 10L;

System.out.println(intValue.equals(longValue)); // false.
```

Two wrappers of different classes, even if they represent the same numeric value, are not necessarily considered equal by `equals`. When you need to compare numbers of different types, choose a normalization approach that is safe for your application's value domain, such as converting to the same primitive when appropriate while considering precision loss.

## 10. Wrappers are immutable; `++`, addition, and reassignment

Autoboxing makes the following snippet look like an `int` increment:

```java
Integer counter = 0;
counter++;
System.out.println(counter); // 1.
```

Semantically, this operation needs to get the `int` value from the wrapper, increment the primitive value, then create/obtain a wrapper reference for the result and **reassign** the `counter` variable. It does not modify the state of the original `Integer` object.

That leads to two notes:

1. `Integer counter = null; counter++;` throws `NullPointerException` due to unboxing `null`.
2. An `Integer counter` used across multiple threads with `counter++` does **not** automatically become an atomic or thread-safe counter. There are multiple steps—read, compute, write reference; boxing does not provide synchronization.

If you truly need a counter shared across threads, consider APIs such as `java.util.concurrent.atomic.AtomicInteger` or `LongAdder` depending on the need. For a local counter variable that does not need to represent `null`, `int` or `long` is usually simpler and clearer.

## 11. Primitive arrays, wrapper arrays, and `Arrays.asList`

Boxing applies to **individual values** in appropriate conversion contexts; it does not automatically convert an entire `int[]` array into `Integer[]`.

```java
int[] raw = {1, 2, 3};

// Integer[] boxedArray = raw; // Lỗi biên dịch.
// List<Integer> boxedList = Arrays.asList(raw); // Lỗi biên dịch.
```

The following example may be surprising:

```java
import java.util.Arrays;
import java.util.List;

int[] values = {1, 2, 3};
List<int[]> oneArray = Arrays.asList(values);

System.out.println(oneArray.size()); // 1.
System.out.println(oneArray.get(0).length); // 3.
```

`Arrays.asList(values)` here creates a list with **one element that is the entire `int[]` array**, because `int[]` itself is a valid reference type for generics. It does not box each element of the array.

### 11.1. Converting a primitive array to a wrapper list when truly needed

In Java 8+ you can use a primitive Stream:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

int[] source = {1, 2, 3};
List<Integer> boxedValues = Arrays.stream(source)
        .boxed()
        .collect(Collectors.toList());

System.out.println(boxedValues); // [1, 2, 3]
```

`Arrays.stream(source)` creates an `IntStream` processing `int`; `boxed()` converts it into `Stream<Integer>`. This is an explicit way to write it, suitable when the target API requires `List<Integer>`.

Conversely, when you want to obtain `int[]`:

```java
List<Integer> values = Arrays.asList(1, 2, 3);
int[] rawValues = values.stream()
        .mapToInt(Integer::intValue)
        .toArray();
```

`mapToInt` unboxes each element. If the list contains `null`, the method reference `Integer::intValue` will cause a `NullPointerException` when it encounters that element.

## 12. Performance cost and type choice

The benefit of wrappers is participating in APIs that require reference types and being able to represent `null`. In return, compared to pure primitive code, boxing/unboxing can introduce extra:

- Conversion work and operations on wrapper objects.
- Allocation or reuse of wrapper objects depending on values and JVM optimizations.
- Storing references instead of direct primitive values in certain data structures.
- Risk of unboxing `null` on uncommon execution paths.

Modern JVMs have many optimizations, so **one cannot conclude that every boxing operation creates a new object, or that all wrapper code is significantly slow**. Performance evaluation must be based on actual needs and appropriate measurements.

### 12.1. Loops with many computations

```java
long primitiveTotal = 0;
for (int i = 0; i < 1_000_000; i++) {
    primitiveTotal += i;
}
```

When nullable values or generic interfaces are not needed, using `int`/`long` directly avoids the wrapper overhead in computational code.

For data already in `List<Integer>` form, reading out as `int` is usually reasonable:

```java
List<Integer> values = Arrays.asList(2, 4, 6);
long sum = 0;
for (int value : values) { // Unboxing mỗi phần tử.
    sum += value;
}
```

If the processing volume is large, you can consider primitive Stream APIs:

```java
int total = java.util.stream.IntStream.rangeClosed(1, 100).sum();
System.out.println(total); // 5050.
```

`IntStream` processes `int` and avoids forcing `Stream<Integer>` at every step of the pipeline. However, choosing a stream or a loop still depends on clarity and the application's performance requirements.

## 13. Other pitfalls to know

### 13.1. `List.remove(int)` and `List.remove(Object)`

`List<Integer>` has two related overloads:

- `remove(int index)`: removes the element at the specified **position**.
- `remove(Object value)`: removes the element whose **value equals** the provided object.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<Integer> values = new ArrayList<>(Arrays.asList(10, 20, 30));
values.remove(1);                 // Chọn remove(int): xóa phần tử tại index 1.
System.out.println(values);       // [10, 30]

values.remove(Integer.valueOf(10)); // Chọn remove(Object): xóa giá trị 10.
System.out.println(values);         // [30]
```

Having autoboxing does not make Java automatically interpret `remove(1)` as "remove Integer value 1". You must clearly determine which overload you want to call and use a wrapper argument when removing by value.

### 13.2. Overflow does not disappear when boxing

```java
Integer max = Integer.MAX_VALUE;
Integer overflow = max + 1; // Unbox, cộng theo int, boxing lại.

System.out.println(overflow); // -2147483648.
```

Boxing does not change the `int` limits and does not automatically detect numeric overflow. If business logic does not allow overflow, consider `Math.addExact` or an appropriate numeric type. `Math.addExact` throws `ArithmeticException` when addition overflows.

### 13.3. Do not equate "wrapper has a value" with "wrapper is non-null"

```java
Integer zero = 0;
Integer absent = null;

System.out.println(zero == null);   // false.
System.out.println(absent == null); // true.
```

`0` is a valid value; `null` is the state of missing a reference. When designing DTOs, data from a database, or lookup results, only use a nullable `Integer` if the "unknown/absent" state is genuinely needed and has clear handling conventions.

## 14. Complete runnable example: visit count statistics

The following Java 8+ program uses autoboxing with `List<Integer>` and `Map<String, Integer>`, avoids unboxing `null`, and uses `Map.merge` to update occurrence counts:

```java
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class BoxingUnboxingDemo {
    static int sumIgnoringNull(List<Integer> numbers) {
        int sum = 0;
        for (Integer number : numbers) {
            if (number != null) {
                sum += number; // Integer -> int.
            }
        }
        return sum;
    }

    static void record(Map<String, Integer> counts, String label) {
        counts.merge(label, 1, Integer::sum);
        // 1 được boxing thành Integer để đưa vào map;
        // Integer::sum nhận hai int và trả int; Java chuyển đổi khi cần.
    }

    public static void main(String[] args) {
        int raw = 7;
        Integer wrapped = raw; // Boxing.
        int restored = wrapped; // Unboxing.

        List<Integer> scores = Arrays.asList(2, null, 3);
        int safeTotal = sumIgnoringNull(scores);

        Map<String, Integer> visits = new HashMap<>();
        record(visits, "java");
        record(visits, "java");
        record(visits, "generics");

        int javaCount = visits.getOrDefault("java", 0);
        Integer missing = visits.get("absent");
        int missingAsZero = missing == null ? 0 : missing;

        System.out.println("boxed=" + wrapped + ", unboxed=" + restored);
        System.out.println("total=" + safeTotal);
        System.out.println("java=" + javaCount);
        System.out.println("absent=" + missingAsZero);
    }
}
```

Output:

```text
boxed=7, unboxed=7
total=5
java=2
absent=0
```

Save as `BoxingUnboxingDemo.java`, then compile and run:

```bash
javac BoxingUnboxingDemo.java
java BoxingUnboxingDemo
```

**Things to observe:**

1. `Integer wrapped = raw` and `int restored = wrapped` do not require writing `valueOf` or `intValue`.
2. `List<Integer>` can still contain `null` if the implementation allows it; `sumIgnoringNull` checks before unboxing.
3. `Map.merge` combines wrapper values with an integer computation function without requiring raw casts. In the example, the map only contains non-null counts.
4. `visits.get("absent")` returns `null`; the code sets an explicit default instead of assigning directly to `int`.
5. There is no wrapper object identity check using `==`, because the business logic here only needs numeric values.

## 15. Common mistakes and fixes

| Error-prone code or assumption | Issue | How to handle |
| --- | --- | --- |
| `Integer a = null; int b = a;` | Unboxing `null` throws `NullPointerException`. | Check for `null` or design data to always have a value. |
| `Boolean enabled = null; if (enabled) ...` | `if` requires `boolean`, forcing unboxing. | Use an explicit nullable policy, e.g. `Boolean.TRUE.equals(enabled)`. |
| `Integer a = 1000, b = 1000; a == b` | `==` compares wrapper identity, not value equality. | `Objects.equals(a, b)` or `a.equals(b)` when non-null. |
| `Long x = 10;` | Does not automatically widen `int` and then box to `Long`. | `Long x = 10L;` or `Long.valueOf((long) 10)`. |
| `List<int> values` | Generics require a reference type. | `List<Integer> values`. |
| `Arrays.asList(new int[]{1,2})` expected to have 2 `Integer` elements | Input is a single `int[]` array. | `Arrays.asList(1, 2)` or `Arrays.stream(array).boxed()`. |
| `list.remove(1)` expected to remove value `1` | Selects the `remove(int index)` overload. | `list.remove(Integer.valueOf(1))`. |
| `Integer counter = 0; counter++;` expected to be a thread-safe multi-threaded counter | Unboxing/computation/boxing do not form an atomic update. | Local primitive or appropriate concurrent utilities. |
| Using `Integer` for every computational variable | Increases complexity and may incur unnecessary boxing/unboxing. | Use `int`/`long` if nullability/generics are not needed. |
| `Integer value = "12";` | Autoboxing does not convert `String` to `Integer`. | Use `Integer.valueOf("12")` to get a wrapper, or `Integer.parseInt("12")` to get primitive `int`. |

The two methods `Integer.parseInt(String)` and `Integer.valueOf(String)` both belong to the `Integer` class, but their return types are `int` and `Integer` respectively. Parsing a numeric string is a separate operation and does not happen automatically via autoboxing.

## 16. Practice exercises with solutions

### Exercise 1 — Identify conversion directions

Given the code snippet:

```java
int a = 5;
Integer b = a;
int c = b + 2;
Integer d = c;
```

**Answer:** `a -> b` is boxing; in `b + 2` there is unboxing of `b` for primitive addition; `c -> d` is boxing. Both `c` and `d` end up representing the value `7`.

### Exercise 2 — Predict runtime error

```java
Map<String, Integer> counts = new HashMap<>();
Integer found = counts.get("missing");
// int number = found;
```

**Answer:** `found` is `null` when the key is absent; assigning to `int` will unbox and throw `NullPointerException`. You need to check for `null` or use a default appropriate to the data contract.

### Exercise 3 — Distinguish the two `remove` overloads

```java
List<Integer> values = new ArrayList<>(Arrays.asList(1, 2, 3));
values.remove(1);
System.out.println(values);
```

**Answer:** Prints `[1, 3]` because `remove(1)` selects the `int` parameter, removing the element at index 1 (value 2). To remove the element with **value** 1, use `values.remove(Integer.valueOf(1))`.

### Exercise 4 — Choose the data type

A variable is only used as a loop index from `0` to `999`, never receives `null`, and does not participate in generic APIs. Should you use `int` or `Integer`?

**Answer:** `int` is clearer and requires no boxing. If the values need to be stored in a `List<Integer>`, then `Integer` is the required generic element type.

### Exercise 5 — Safe wrapper comparison

```java
Integer left = null;
Integer right = null;
boolean equal = java.util.Objects.equals(left, right);
System.out.println(equal);
```

**Answer:** Prints `true`: `Objects.equals` handles both references being `null`. You should not write `left.equals(right)` when `left` might be `null`.

## 17. Key takeaways

1. **Boxing** converts a primitive to its corresponding wrapper; **unboxing** extracts a primitive from a wrapper. Java 5 introduced both mechanisms and they remain foundational in modern Java.
2. The eight corresponding pairs are `boolean/Boolean`, `byte/Byte`, `short/Short`, `char/Character`, `int/Integer`, `long/Long`, `float/Float`, `double/Double`.
3. Generics such as `List<Integer>` use reference types; boxing/unboxing helps handle primitive values but **does not allow** `List<int>`.
4. **Unboxing `null` throws `NullPointerException`**. Pay special attention to data from `Map.get`, nullable wrappers, logical operators, and arithmetic expressions.
5. **For wrapper-to-wrapper comparison, use `equals` to compare values**, or `Objects.equals` when `null` is possible. `==` between two wrapper references compares object identity.
6. Boxing does not replace numeric widening/narrowing, string parsing, or array conversion; verify the exact type of conversion taking place.
7. Wrappers are immutable; `counter++` on an `Integer` does not create an atomic update. For pure arithmetic computations, prefer primitives when nullability or generics are not needed.

### References

- [Java Language Specification — Boxing Conversion, Section 5.1.7](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7)
- [Java Language Specification — Unboxing Conversion, Section 5.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.8)
- [Java Language Specification — Method Invocation Expressions, Section 15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12)
- [Oracle Java Tutorials — Autoboxing and Unboxing](https://docs.oracle.com/javase/tutorial/java/data/autoboxing.html)
- [Java SE API — Integer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html)
- [Java SE API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html)
