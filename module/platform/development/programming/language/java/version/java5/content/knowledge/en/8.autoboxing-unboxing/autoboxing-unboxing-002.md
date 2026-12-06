# Boxing in Assignments, Method Arguments, and Collections

> **Chapter:** Boxing and unboxing  
> **Module:** `JAVA_VERSION_JAVA5` — learning foundations introduced in Java 5 that remain practical in modern Java.  
> **Scope:** *Autoboxing* in assignments, method calls, and collections; the accompanying *unboxing* conversions; how the compiler selects conversions; handling `null`, reference identity, performance, and API contracts. Syntax or APIs added after Java 5 will be noted when they appear.

## 1. Learning objectives

After studying, you can:

1. Describe boxing, unboxing, and the relationship between a **primitive type** and a **wrapper class**.
2. Identify the exact conversion inserted by the compiler in **assignments**, **argument passing**, and **reading/writing generic collections**.
3. Explain why `List<Integer>` accepts `int` while `List<int>` is invalid.
4. Predict the outcome of several **overloaded** method calls involving widening, boxing, and varargs.
5. Avoid `NullPointerException` when unboxing values that may be `null`, especially results from `Map.get`.
6. Compare wrappers by **value**, understand the limits of `==`, and the wrapper reuse mechanism.
7. Recognize when to use primitives, wrappers, or primitive-specialized APIs to ensure contracts and performance.
8. Apply this knowledge in common modern Java APIs without relying on obsolete idioms.

## 2. From Java 5 to the present: primitives and wrappers

Java has two common groups of types when working with simple data:

- **Primitive:** basic values such as `int`, `long`, `double`, and `boolean`; they are not objects themselves.
- **Wrapper:** the corresponding object classes, such as `Integer`, `Long`, `Double`, and `Boolean`. Wrappers allow primitive values to be used where reference types are required, such as in `List<T>` or `Map<K, V>`.

Correspondence table:

| Primitive | Wrapper | Boxing example | Unboxing example |
|---|---|---|---|
| `boolean` | `Boolean` | `Boolean b = true;` | `boolean x = b;` |
| `byte` | `Byte` | `Byte b = (byte) 7;` | `byte x = b;` |
| `short` | `Short` | `Short s = (short) 8;` | `short x = s;` |
| `char` | `Character` | `Character c = 'A';` | `char x = c;` |
| `int` | `Integer` | `Integer n = 10;` | `int x = n;` |
| `long` | `Long` | `Long n = 10L;` | `long x = n;` |
| `float` | `Float` | `Float f = 1.25f;` | `float x = f;` |
| `double` | `Double` | `Double d = 1.25;` | `double x = d;` |

**Autoboxing** is when the compiler automatically inserts a conversion from a primitive to its corresponding wrapper when the context permits. **Unboxing** is converting from a wrapper to a primitive. Both were introduced in Java 5 and are still used in modern Java.

Key point: boxing does not create a "nullable primitive type". The result is a **reference to a wrapper object**, while primitives remain values that cannot be `null`. Unboxing a `null` reference will fail.

## 3. Boxing in assignments: from `int` to `Integer`

First, look at a simple assignment:

~~~java
public class AssignmentBoxing {
    public static void main(String[] args) {
        int count = 12;

        Integer boxed = count;  // int -> Integer: boxing.
        int restored = boxed;   // Integer -> int: unboxing.

        System.out.println(boxed);    // 12
        System.out.println(restored); // 12
    }
}
~~~

You can conceptually picture what the compiler handles as equivalent to:

~~~java
int count = 12;

Integer boxed = Integer.valueOf(count);
int restored = boxed.intValue();
~~~

This illustrative example does not require you to manually call `valueOf` or `intValue` everywhere. Automatic conversion makes code shorter and clearer. However, understanding the corresponding methods helps reveal the costs and error conditions hidden by the syntax.

### 3.1. Distinguishing value conversion from variable reassignment

~~~java
int original = 10;
Integer boxed = original;

original = 20;
System.out.println(boxed); // 10

boxed = 30;
System.out.println(original); // 20
~~~

Boxing converts **the value at the time the assignment executes**. The primitive variable `original` and the reference variable `boxed` do not become two "synchronized memory cells". Changing one does not automatically update the other.

Wrappers like `Integer` are **immutable**. The line `boxed = 30` causes the reference variable to receive a wrapper value corresponding to `30`; it does not modify the content of the old `Integer` object.

### 3.2. Boxing combined with reference widening

An assignment does not necessarily have the exact wrapper as its target type:

~~~java
Number number = 42;  // int -> Integer -> Number.
Object object = 42;  // int -> Integer -> Object.

System.out.println(number.getClass().getSimpleName()); // Integer
System.out.println(object.getClass().getSimpleName()); // Integer
~~~

The compiler can apply **boxing followed by reference widening** in an appropriate assignment context. That explains why a primitive can be assigned to a `Number` or `Object` variable. The runtime type of an object boxed from `int` is still `Integer`.

**Do not confuse this with "primitive widening followed by boxing":**

~~~java
long primitiveLong = 5;  // int -> long: widening primitive.
Long boxedLong = 5L;     // long -> Long: boxing.

// Long notAllowed = 5;  // LỖI: int -> long -> Long không phải
//                       // một chuỗi chuyển đổi boxing được cho phép ở đây.

Integer boxedInt = 5;
long widened = boxedInt; // Integer -> int -> long: unboxing + widening.
~~~

Java permits certain conversion chains, such as **unboxing followed by primitive widening**. You must not infer that the compiler freely performs every desired "numeric conversion followed by boxing" chain. For `Long`, use the `L` literal suffix or explicitly convert to `long` before boxing.

### 3.3. Wrapper assignments can hide `null`

~~~java
Integer optionalCount = null;

// Dòng sau biên dịch được nhưng sẽ ném NullPointerException:
// int count = optionalCount;
~~~

The compiler knows `Integer` can unbox to `int`, but it cannot guarantee that every `Integer` reference is non-null. Therefore, **compile-time type safety does not equate to runtime null safety**.

## 4. Boxing in expressions and operations

Boxing/unboxing does not only appear in assignment statements. They frequently occur when wrappers participate in computations:

~~~java
Integer left = 7;
Integer right = 3;

int sum = left + right;   // Hai wrapper được unbox.
int difference = left - right;
boolean greater = left > right;

System.out.println(sum);        // 10
System.out.println(difference); // 4
System.out.println(greater);    // true
~~~

Arithmetic operators on primitives require primitive values, so the compiler inserts unboxing when appropriate. After unboxing, Java continues applying the expression's **numeric promotion** rules.

### 4.1. `Integer++` does not mutate the Integer object

~~~java
Integer total = 0;
total++;

System.out.println(total); // 1
~~~

Conceptually, each increment performs:

1. Unbox `total` to `int`.
2. Add `1` according to primitive arithmetic rules.
3. Box the result into `Integer`.
4. Reassign the reference variable `total`.

Thus, incrementing an `Integer` repeatedly can cause repeated boxing activity. It is **not** a thread-safe atomic operation when multiple threads update it concurrently.

~~~java
private Integer count = 0;

void increment() {
    count++; // Không an toàn khi nhiều luồng cùng gọi.
}
~~~

When a concurrently updated counter is needed, consider `AtomicInteger` or an appropriate lock:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger completed = new AtomicInteger();
completed.incrementAndGet();
int result = completed.get();
~~~

`AtomicInteger` is an API from Java 5 and remains practical. Atomicity comes from this API, not from boxing.

### 4.2. `null` in arithmetic expressions

~~~java
Integer first = null;
Integer second = 2;

// int result = first + second;
// Ném NullPointerException khi unboxing first.
~~~

Wrapper types do not automatically substitute `0` or any other default value for `null`.

### 4.3. `Boolean` in conditions

~~~java
Boolean enabled = Boolean.TRUE;
if (enabled) { // Boolean -> boolean.
    System.out.println("Enabled");
}

Boolean unknown = null;
// if (unknown) { } // NullPointerException khi unboxing.
~~~

When `Boolean` represents **three states** (true/false/unknown), a clear policy must be decided. For example:

~~~java
if (Boolean.TRUE.equals(unknown)) {
    System.out.println("Được bật");
}
~~~

`Boolean.TRUE.equals(unknown)` returns `false` if `unknown == null`, so it does not cause an unboxing error. This style is suitable when only the `TRUE` state is considered enabled.

## 5. Boxing when passing method arguments

Autoboxing enables method calls accepting wrappers to use primitives directly:

~~~java
public class MethodArgumentBoxing {
    static void printCount(Integer value) {
        System.out.println("Wrapper: " + value);
    }

    static void printPrimitive(int value) {
        System.out.println("Primitive: " + value);
    }

    public static void main(String[] args) {
        int primitive = 15;
        Integer wrapper = 16;

        printCount(primitive);    // Boxing: int -> Integer.
        printPrimitive(wrapper);  // Unboxing: Integer -> int.
    }
}
~~~

The call `printCount(primitive)` compiles because the **method invocation** context allows boxing. Similarly, `printPrimitive(wrapper)` allows unboxing.

### 5.1. Passing a wrapper does not update the caller's variable

Java passes arguments by **value**. When passing a wrapper, the passed value is a copy of the **reference**, not a caller variable that can be reassigned from inside the method:

~~~java
public class ParameterPassing {
    static void replace(Integer value) {
        value = 99;  // Chỉ gán lại biến cục bộ value.
    }

    public static void main(String[] args) {
        Integer count = 10;
        replace(count);
        System.out.println(count); // 10
    }
}
~~~

`Integer` is also immutable, so the method cannot change the integer value inside the object either.

Compare this with receiving a mutable collection: the method still receives a copy of the reference, but it can mutate **the collection object that both point to**, if the API allows:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> scores = new ArrayList<>();
appendScore(scores);
System.out.println(scores); // [10]

static void appendScore(List<Integer> values) {
    values.add(10); // Boxing int -> Integer, sửa chính List được chia sẻ.
}
~~~

*The snippet above illustrates statements and methods in the same class; when writing a complete program, place them inside a valid Java class.*

## 6. Overloading: boxing is not always the preferred conversion

When a method has multiple overloads, overload selection is decided **at compile time** based on Java's method applicability rules. Boxing is not treated as "having higher priority than every other conversion".

### 6.1. Primitive widening can beat boxing

~~~java
public class OverloadExample {
    static void process(long value) {
        System.out.println("long");
    }

    static void process(Integer value) {
        System.out.println("Integer");
    }

    public static void main(String[] args) {
        process(5);                // long
        process(Integer.valueOf(5)); // Integer
    }
}
~~~

Explanation:

- `process(5)` passes an `int`. In the method applicability phase without boxing, `int` can **widen** to `long`, so `process(long)` is chosen.
- Calling `process(Integer)` with `5` requires boxing; the phase considering that conversion is only needed if no suitable choice is found in the earlier phase.
- `process(Integer.valueOf(5))` passes an `Integer`: the overload taking `Integer` matches directly.

This is an important rule when reading libraries with many overloads. Do not assume that because a wrapper name appears in an overload, every numeric literal will pick that overload.

### 6.2. Boxing and varargs

~~~java
public class VarargsOverload {
    static void send(Integer value) {
        System.out.println("Integer");
    }

    static void send(int... values) {
        System.out.println("varargs");
    }

    public static void main(String[] args) {
        send(7);             // Integer
        send(7, 8);          // varargs
        send(new int[] {9}); // varargs
    }
}
~~~

For `send(7)`, the `send(Integer)` overload can be selected in the phase that allows boxing, before the compiler needs to consider `send(int...)` as a varargs call. The two-number call `send(7, 8)` does not match the single-parameter overload, so varargs is used.

**Order of reasoning when reading overloads:** check methods applicable without boxing/varargs; then consider boxing/unboxing; finally consider variable-arity parameters. In practice there are also rules for determining the "most specific" method, so some overloads can cause an **ambiguous invocation** error and require fixing the API or calling explicitly.

### 6.3. Conversions cannot always be chained

~~~java
static void acceptLong(Long value) {
    System.out.println(value);
}

// acceptLong(10); // Không biên dịch: int không được widen sang long rồi box Long.
acceptLong(10L);   // Hợp lệ: boxing long -> Long.

Integer number = 10;
// acceptLong(number); // Không biên dịch: Integer -> int -> long -> Long
//                     // không phải chuỗi chuyển đổi truyền đối số hợp lệ.

acceptLong(number.longValue()); // Tường minh chuyển thành long, rồi box.
~~~

When an overload or API expects `Long`, the clearest way is to produce a `long`/`Long` value of the right type, rather than forcing the compiler into an unspecified conversion chain.

## 7. Generic methods: why passing `int` can infer `T = Integer`?

Generic type parameters only accept **reference types**, not primitives:

~~~java
static <T> T identity(T value) {
    return value;
}

Integer boxed = identity(10);
String name = identity("An");
~~~

In the call `identity(10)`, `int` is boxed to `Integer` when needed; the compiler can infer `T` as `Integer`. However, there is no `identity<int>` instantiation in Java's generic syntax.

~~~java
// Không hợp lệ:
 // List<int> ints = new ArrayList<int>();

// Hợp lệ:
List<Integer> ints = new ArrayList<>();
~~~

The diamond operator `<>` appeared in Java 7. On Java 5, the instantiation needed to be written in full as `new ArrayList<Integer>()`. The rule that generics only accept reference types has existed since Java 5 and remains unchanged.

### 7.1. Boxing does not erase the static type of the call

~~~java
static <T> void audit(T value) {
    System.out.println(value.getClass().getSimpleName());
}

audit(10);    // Thường nhận một Integer tương ứng với 10.
audit(10L);   // Long.
audit(true);  // Boolean.
~~~

This is an example illustrating inference. You should **not** call `value.getClass()` in a generic function if `value` can be `null`. Generics ensure the right reference type per the compile-time contract, but do not automatically eliminate `null`.

## 8. Boxing in collections: `List<Integer>` stores wrapper objects

This is the most frequent scenario where autoboxing appears in application Java. Because `List<E>` and `Map<K,V>` use reference types, they do not directly hold primitive `int` elements at the type parameter level.

~~~java
import java.util.ArrayList;
import java.util.List;

public class ScoresExample {
    public static void main(String[] args) {
        List<Integer> scores = new ArrayList<>();

        scores.add(7);    // Boxing int -> Integer.
        scores.add(8);    // Boxing.
        scores.add(10);   // Boxing.

        Integer firstBoxed = scores.get(0); // Đọc tham chiếu Integer.
        int firstPrimitive = scores.get(0); // Unboxing Integer -> int.

        int total = 0;
        for (int score : scores) { // Mỗi phần tử Integer được unbox.
            total += score;
        }

        System.out.println(firstBoxed);     // 7
        System.out.println(firstPrimitive); // 7
        System.out.println(total);          // 25
    }
}
~~~

When calling `scores.add(7)`, the `int` value is boxed to match `E = Integer`. When reading into `int`, the compiler must unbox. The same occurs in a for-each loop with a primitive loop variable.

**Important detail:** `List<Integer>` holds **references to `Integer`**, not a contiguous sequence of `int` memory slots like `int[]`. Therefore, memory, object, and boxing/unboxing costs may arise when manipulating large volumes.

### 8.1. Generic collections differ from primitive arrays

~~~java
int[] primitiveScores = {7, 8, 10};
Integer[] boxedScores = {7, 8, 10};

List<Integer> scores = new java.util.ArrayList<>();
scores.add(7);

// Không hợp lệ:
// List<int> invalid = new ArrayList<>();
// Integer[] wrongArray = primitiveScores;
~~~

There is no automatic conversion of an **entire** `int[]` to `Integer[]` just because boxing exists for **a single `int` value**. If conversion between structures is needed, elements must be processed individually or specialized APIs must be used.

### 8.2. Be careful with `Arrays.asList` and primitive arrays

~~~java
import java.util.Arrays;
import java.util.List;

List<Integer> boxedList = Arrays.asList(1, 2, 3);
System.out.println(boxedList.size()); // 3

int[] primitive = {1, 2, 3};
List<int[]> oneArray = Arrays.asList(primitive);
System.out.println(oneArray.size()); // 1
~~~

Because `Arrays.asList` is a generic method using varargs, when passing three primitive arguments `1, 2, 3`, they can be boxed into `Integer` and the result is `List<Integer>`. But when passing **an `int[]` array**, that array is **one object** and is treated as a single element of type `int[]`. Java does not automatically convert each element inside this array into `Integer`.

Additional note: `Arrays.asList` returns a **fixed-size** list backed by the underlying array. You can use `set`, but `add`/`remove` that change the size will throw `UnsupportedOperationException`. If you want a list where you can add/remove, create a copy:

~~~java
List<Integer> mutable =
        new java.util.ArrayList<>(Arrays.asList(1, 2, 3));
mutable.add(4);
~~~

This is a valid choice in modern Java; there is no need to implement a custom collection just to support boxing.

## 9. Boxing and modern Java collection factories

Since Java 9, factories such as `List.of` and `Set.of` allow creating collections that do not permit modification through their APIs:

~~~java
import java.util.List;

List<Integer> priorities = List.of(1, 3, 5);
int highest = priorities.get(2); // Unboxing Integer -> int.

// priorities.add(7); // Biên dịch được, nhưng ném UnsupportedOperationException.
~~~

The values `1, 3, 5` are boxed when needed. **Unmodifiability** comes from the `List.of` implementation, not from boxing or generics.

`List.of` also does not accept `null` elements. Meanwhile, `ArrayList<Integer>` can contain `null`:

~~~java
List<Integer> values = new java.util.ArrayList<>();
values.add(null); // Có thể lưu null vì E là kiểu tham chiếu Integer.

// int first = values.get(0);
// Ném NullPointerException khi unboxing null.
~~~

The differences between implementations are important: whether a collection can hold `null`, be modified, sorted, or appended to is determined by **the collection contract**, not by `Integer` being a wrapper.

## 10. `Map<String, Integer>`: boxing when counting and reading values

`Map<K,V>` frequently appears in business code: counting occurrences, managing stock quantities, status codes, scores.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> inventory = new HashMap<>();

inventory.put("book", 5);   // Boxing int -> Integer.
inventory.put("pen", 12);   // Boxing.

Integer boxedBookCount = inventory.get("book");
int bookCount = inventory.get("book"); // Unboxing.

System.out.println(boxedBookCount); // 5
System.out.println(bookCount);      // 5
~~~

When the key is present and the value is non-null, this snippet is valid. However, `Map.get` also has the case where the key is not found.

### 10.1. Common bug: unboxing a `Map.get` result that is null

~~~java
Map<String, Integer> stock = new HashMap<>();
stock.put("book", 5);

// Không có khóa "tablet":
Integer maybeCount = stock.get("tablet"); // null.

// int count = stock.get("tablet"); // Ném NullPointerException.
~~~

The compiler allows converting `Integer` to `int`; the exception occurs at runtime when `null` is encountered.

How to handle it depends on the contract:

~~~java
Integer maybeCount = stock.get("tablet");

int countIfMissingIsZero =
        (maybeCount != null) ? maybeCount : 0;

if (maybeCount == null) {
    System.out.println("Không có dữ liệu tồn kho");
}
~~~

This approach clearly distinguishes "no data" from "value equal to zero" when business logic requires it.

### 10.2. `getOrDefault` and `merge` (Java 8+)

Java 8 added operations that make handling counting maps more concise:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<>();

int current = counts.getOrDefault("download", 0); // 0.
counts.merge("download", 1, Integer::sum);         // 1.
counts.merge("download", 1, Integer::sum);         // 2.

System.out.println(counts.get("download")); // 2.
~~~

In the example:

- `getOrDefault("download", 0)` receives the default value `0` as an `Integer` when needed; assigning the result to `int` performs unboxing.
- `merge` receives the value `1` via boxing; `Integer::sum` sums the appropriate `int` values after unboxing and returns `Integer`.
- `getOrDefault` and `merge` are **Java 8 APIs**, while boxing, generic `Map<K,V>`, and unboxing are foundations from Java 5.

**Distinguishing a missing key from a key mapped to null:** if a map allows storing `null` and a key is currently mapped to `null`, `getOrDefault` can return **`null`** instead of the default value, because the map still contains a mapping for that key. If it is then assigned to `int`, a `NullPointerException` can still occur. Therefore, `getOrDefault` is not a general-purpose tool to "turn every `null` into 0".

Example:

~~~java
Map<String, Integer> values = new HashMap<>();
values.put("unknown", null);

Integer result = values.getOrDefault("unknown", 0);
System.out.println(result); // null đối với HashMap này.

// int primitive = values.getOrDefault("unknown", 0);
// Có thể ném NullPointerException.
~~~

When the policy is "treat both null and absent as 0", you must handle null explicitly or use a data model guaranteed not to store null.

### 10.3. Concurrent counting: boxing does not bring atomicity

~~~java
// Không an toàn nếu nhiều luồng cùng dùng HashMap mà không đồng bộ:
Integer previous = counts.get("download");
counts.put("download", previous == null ? 1 : previous + 1);
~~~

This read–compute–write sequence is not automatically atomic. Boxing only helps store values in the map. When concurrent access exists, consider `ConcurrentHashMap` with appropriate per-key update operations, `AtomicInteger`/`LongAdder` for counters, or using locks according to actual needs. Knowledge of `java.util.concurrent` and the Java Memory Model still needs to be applied independently of generics.

## 11. For-each, streams, and hidden unboxing in loops

The for-each loop was introduced in Java 5 and commonly goes along with generic collections:

~~~java
import java.util.Arrays;
import java.util.List;

List<Integer> amounts = Arrays.asList(3, 4, 5);

int total = 0;
for (int amount : amounts) {
    total += amount; // Mỗi Integer trong danh sách được unbox thành int.
}
System.out.println(total); // 12.
~~~

If the list has a `null` element, the error occurs **right when assigning the current element to the primitive variable `amount`**:

~~~java
List<Integer> amounts = Arrays.asList(3, null, 5);

// for (int amount : amounts) { ... }
// Sẽ ném NullPointerException ở phần tử null.
~~~

For large datasets or heavy arithmetic computation, Java 8+ provides primitive-specialized streams such as `IntStream`, `LongStream`, and `DoubleStream`:

~~~java
import java.util.stream.IntStream;

int sum = IntStream.rangeClosed(1, 100).sum();
System.out.println(sum); // 5050.
~~~

`IntStream` helps many computations operate directly on `int` in the pipeline. When the original source is still a `List<Integer>`, converting via `mapToInt(Integer::intValue)` still has to unbox the elements; the new API does not automatically erase the cost already present in the source data.

## 12. Boxing in varargs and collection-based calls

Varargs `T...` and boxing both appeared in Java 5, but they solve two different needs:

- **Varargs:** allows passing a variable number of arguments.
- **Boxing:** converts a primitive to a wrapper when the actual parameter requires a reference type.

Example:

~~~java
import java.util.Arrays;
import java.util.List;

public class BoxingVarargs {
    static void accept(Integer... values) {
        for (Integer value : values) {
            System.out.println(value);
        }
    }

    public static void main(String[] args) {
        accept(1, 2, 3); // Các int được box thành Integer trong varargs.

        List<Integer> numbers = Arrays.asList(1, 2, 3);
        System.out.println(numbers);
    }
}
~~~

The compiler can create an `Integer[]` array and perform boxing on each `int` argument when calling `accept(1, 2, 3)`. In the `Arrays.asList(1, 2, 3)` example, the compiler infers the type parameter as `Integer` and handles the numeric literals in the generic varargs context.

Point to remember: varargs is not a mechanism to turn an `int[]` into `Integer[]`. If you want to accept a primitive array without boxing, declare a specialized `int...` API:

~~~java
static long sum(int... values) {
    long total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}

long result = sum(1, 2, 3);
~~~

This remains a reasonable API design in modern Java, especially when arithmetic operations are the focus.

## 13. Wrapper identity: avoid comparing two `Integer`s with `==`

`Integer` is a reference object. For two wrappers, the `==` operator compares **reference identity**, not the numeric value in business semantics:

~~~java
Integer left = Integer.valueOf(1_000);
Integer right = Integer.valueOf(1_000);

System.out.println(left.equals(right)); // true

// Không dựa vào left == right để kiểm tra hai số bằng nhau.
~~~

Java has a mechanism to reuse certain wrapper values, especially integer values in a small range. That very mechanism causes some `==` comparisons between wrappers to "accidentally" return `true`, while other values do not. **Reference identity results are not a contract for checking numeric values.**

Safe choices depending on the situation:

~~~java
import java.util.Objects;

Integer a = 120;
Integer b = 120;

// An toàn kể cả khi có null:
boolean sameNullableValue = Objects.equals(a, b);

// Nếu chắc chắn khác null:
boolean sameNumber = a.equals(b);

// Nếu cần so sánh thứ tự:
int order = Integer.compare(a, b);
~~~

`Objects.equals` has existed since Java 7; `Integer.compare` was also added in Java 7. They are useful current APIs. Do not use wrapper constructors just to "test caching" or force creating a new object; in modern code, boxing and `valueOf` factories are the standard choice.

### 13.1. `==` between a wrapper and a primitive can unbox

~~~java
Integer wrapper = 5;
int primitive = 5;

System.out.println(wrapper == primitive); // true: so sánh giá trị sau unboxing.

Integer anotherWrapper = 5;
// wrapper == anotherWrapper so sánh tham chiếu, không phải kiểm tra giá trị.
~~~

Operator context determines whether unboxing occurs. If one operand is a numeric primitive, Java can unbox the wrapper to perform a numeric comparison. If both are references of the same wrapper group, `==` is a reference comparison.

**Risk:** `Integer maybe = null; if (maybe == 5) ...` can throw `NullPointerException` because the comparison requires unboxing `maybe`.

### 13.2. `equals` distinguishes wrapper types

~~~java
Integer oneInt = 1;
Long oneLong = 1L;

System.out.println(oneInt.equals(oneLong)); // false.
System.out.println(oneInt.longValue() == oneLong.longValue()); // true.
~~~

Two numbers have the same mathematical value but different wrapper classes. `Integer.equals` checks whether the object is actually of type `Integer` and has the same value. If you need to compare between **different numeric types**, you must define an appropriate conversion policy, while considering precision loss when using `float`/`double` for large data or currency.

## 14. Boxing in assignments and API calls: cases to anticipate

| Code snippet | Valid? | Explanation |
|---|---|---|
| `Integer x = 10;` | Yes | Boxing `int` → `Integer` |
| `int x = Integer.valueOf(10);` | Yes | Unboxing `Integer` → `int` |
| `Object x = 10;` | Yes | Boxing to `Integer` then reference widening |
| `Number x = 10;` | Yes | Boxing to `Integer` then reference widening |
| `long x = Integer.valueOf(10);` | Yes | Unboxing to `int` then primitive widening to `long` |
| `Long x = 10L;` | Yes | Boxing `long` → `Long` |
| `Long x = 10;` | No | Automatic `int` → `long` → `Long` chain is not applied |
| `List<Integer> xs = new ArrayList<>(); xs.add(10);` | Yes | `int` value is boxed when calling `add(Integer)` |
| `List<int> xs;` | No | Generic type argument cannot be a primitive |
| `int x = map.get("missing");` | May compile, may fail at runtime | If `get` returns `null`, unboxing throws `NullPointerException` |
| `Integer a = null; int b = a;` | May compile, fails at runtime | Unboxing `null` |
| `Integer a = 1; Integer b = 1; a.equals(b);` | Yes | Compares wrappers by value |
| `Integer a = 1; Integer b = 1; a == b;` | Yes, but unsuitable for value comparison | Compares wrapper references |

A subtle note: in assignments, **certain `int` constants can be narrowed and then boxed to `Byte`, `Short`, or `Character`** if the constant value fits within the representable range of the target type. This is a rule specific to assignment conversion, not a basis for assuming every method call can automatically perform a narrowing + boxing chain. In public APIs, pass arguments of the exact type to avoid confusion.

## 15. Absent values: should you use `null`, a wrapper, or another model?

One reason to use wrappers is to represent the possibility of **no value**:

~~~java
Integer optionalAge = null;
Integer availableAge = 26;
~~~

However, `null` also comes at a cost:

- Cannot unbox while the reference is `null`.
- Cannot directly invoke methods on a null wrapper.
- Some modern collections or APIs do not accept null.
- Data loses distinction if the application does not clearly define "null", "0", and "missing key".

For values that **must always be present**, primitives express intent more clearly:

~~~java
int retryCount = 0;
boolean active = false;
~~~

For results that may not exist, you can return `OptionalInt` or `Optional<Integer>` (Java 8+) if appropriate for the API design:

~~~java
import java.util.OptionalInt;

static OptionalInt findAge(boolean found) {
    return found ? OptionalInt.of(26) : OptionalInt.empty();
}

OptionalInt age = findAge(false);
System.out.println(age.isPresent()); // false.
~~~

`OptionalInt` is designed for a primitive `int` value that may be absent without needing boxing inside the result container itself. It does not solve every API choice on its own: consider how callers consume the data, serialization, and the business contract.

If a DTO field receiving potentially absent data needs `Integer`, clearly document the meaning of `null` and check it before computing.

## 16. Boxing cost: when should you pay attention?

Autoboxing is very convenient for ordinary application code, especially when interfacing with `List`, `Map`, or generic APIs. However, it can entail:

1. **Wrapper objects and references:** `List<Integer>` typically needs to store references to wrappers, unlike `int[]`.
2. **Object allocation or reuse:** Java may reuse some wrappers or optimize objects; **you should not assume** every boxing always creates a new object, nor should you assume boxing is always free.
3. **Repeated conversion:** reading `Integer` into `int`, computing, and writing back `Integer` can create extra work and memory garbage.
4. **Unboxing bad data:** `null` can cause runtime errors right inside arithmetic operations or loops.
5. **Mathematical values do not change:** wrappers still obey the representable range and overflow rules of the corresponding primitive when unboxed for computation.

A common example:

~~~java
Integer sum = 0;

for (int i = 0; i < 1_000_000; i++) {
    sum += i; // Unbox -> tính toán int -> box lại.
}
~~~

If the variable is only used to sum numbers and does not need to be an object, the more natural way is:

~~~java
long sum = 0;

for (int i = 0; i < 1_000_000; i++) {
    sum += i;
}
~~~

Here `long` also helps avoid `int` overflow for large sums. Type selection must satisfy both **value range** and **execution cost**.

**Do not optimize blindly.** The JIT compiler and runtime perform many optimizations; actual cost depends on the application. Prefer clear code, and measure on a representative workload when a processing area is genuinely a hotspot.

## 17. Real-world scenario: counting processing occurrences by status

Consider a service collecting task statuses. Each time a task completes, the counter for that status increases by one:

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class StatusCounter {
    public static void main(String[] args) {
        List<String> events = Arrays.asList(
                "SUCCESS", "FAILED", "SUCCESS", "SUCCESS", "FAILED"
        );

        Map<String, Integer> counters = new HashMap<>();

        for (String event : events) {
            counters.merge(event, 1, Integer::sum);
        }

        int successCount = counters.getOrDefault("SUCCESS", 0);
        int unknownCount = counters.getOrDefault("UNKNOWN", 0);

        System.out.println(successCount); // 3
        System.out.println(unknownCount); // 0
    }
}
~~~

Design rationale:

- `Map<String, Integer>` is a standard clearly typed structure; `int` cannot be used directly as a generic type argument.
- `merge(event, 1, Integer::sum)` expresses the counter-increment operation. The argument `1` is boxed to `Integer` when needed.
- `successCount` receives `int`, so the value retrieved from the map is unboxed.
- `getOrDefault("UNKNOWN", 0)` expresses the policy **a missing key has value 0**. In the example the map does not store null, so unboxing is safe.
- `merge`, `getOrDefault`, and method references (`Integer::sum`) are from Java 8; generic collections, boxing, unboxing, and for-each are from Java 5.

If events arrive from **multiple threads**, `HashMap` in the example is not enough: concurrent access must be designed separately. For concurrent updates, you can consider `ConcurrentHashMap<String, Integer>` with `merge` on a key, or a specialized counter, depending on scale and statistics requirements. The fact that `Integer` is boxed does not make update operations on `HashMap` atomic.

### 17.1. When the number of events is extremely large

If this is a loop processing millions of events per second, evaluate:

- Do you really need a map keyed by strings, or can you use an enum and `EnumMap` over a fixed value domain?
- Can counts be accumulated in local `int`/`long` variables and then updated in the map in batches?
- Is concurrency needed? If so, is the per-key update strategy safe?
- Does the result risk exceeding the `int` limit? If so, consider `long`/`Long` or an appropriate numeric type.
- Does actual performance via profiling show that boxing or allocation is the bottleneck?

These considerations remain valuable in modern Java, regardless of boxing having been introduced in Java 5.

## 18. Common bugs and fixes

| Symptom | Cause | Appropriate fix |
|---|---|---|
| Assigning `int` to `Integer` still compiles | Assignment context allows boxing | This is expected behavior |
| `Long x = 5;` fails to compile | Does not automatically chain `int` → `long` widening and then `Long` boxing | Use `5L` or an explicit `long` value |
| Overload taking `long` is called instead of `Integer` | Primitive widening can apply before boxing | Read overload signatures and pass an explicit type when needed |
| `List<int>` reports an error | Generics require a reference type | Use `List<Integer>` or `int[]` |
| `Arrays.asList(intArray).size() == 1` | A primitive array is treated as **one element** of generic varargs | Convert elements individually or use a primitive API |
| `int x = list.get(i)` throws NPE | Element is `null` and gets unboxed | Check for null or use a source that forbids null |
| `int x = map.get(key)` throws NPE | Key is absent or value associated with key is null | Define a missing-data policy before unboxing |
| `getOrDefault` still returns null | Key exists and is mapped to null | Check/eliminate null in the data contract |
| Two `Integer`s have the same number but `==` behaves unexpectedly | `==` on wrappers compares references | Use `equals`/`Objects.equals` or convert to primitive in a controlled manner |
| `Integer total++` is too slow on a hot path | Repeatedly unboxes then boxes | Use a primitive accumulator when appropriate, measure |
| `Integer count++` loses updates across threads | Increment operation is not atomic | Use atomic types/locks, design concurrency appropriately |
| `List.of(1,2).add(3)` throws an exception | `List.of` is an unmodifiable collection | Choose a mutable list when adding/removing is needed |
| Reassigning a wrapper in a method does not affect the caller | Parameter is a copy of the reference value, wrapper is immutable | Return the result or use an appropriate state object |

## 19. Workflow for reading code with boxing

When encountering a confusing line of code, analyze in order:

1. **What is the static type of the source expression?** `int`, `long`, `Integer`, `Number`, or a generic type?
2. **What is the type required by the usage site?** Target variable, overload parameter, `List<E>`, or return type?
3. **Is there a valid implicit conversion?** Boxing, unboxing, primitive widening, or reference widening depending on context.
4. **Can the runtime value be `null`?** If unboxing occurs, this is a risk that must be handled.
5. **Is value or reference being compared?** Choose `equals`, `Objects.equals`, or primitive operators appropriately.
6. **Are there resource and concurrency impacts?** In hot loops or with shared data, consider primitives/atomics and measure.

Example statement:

~~~java
int count = stock.get("book");
~~~

Analysis: `stock` may be `Map<String,Integer>`, `get` returns `Integer`, the variable `count` requires `int` so the compiler inserts unboxing, and if `get` returns `null` it throws `NullPointerException`. You can only read this line of code accurately once you understand **the entire contract** of the map and data.

## 20. Hands-on exercises

### Exercise 1 — Identify boxing in assignments

Classify the conversion of each line:

~~~java
int a = 5;
Integer b = a;
Number c = a;
long d = b;
Long e = 5L;
// Long f = 5;
~~~

Explain why `f` is invalid; write a valid version without raw types or unsafe casts.

### Exercise 2 — Overload selection

Predict the output and then explain:

~~~java
static void choose(long value) {
    System.out.println("long");
}
static void choose(Integer value) {
    System.out.println("Integer");
}

choose(7);
choose(Integer.valueOf(7));
~~~

Then add the overload `choose(int... values)` and predict calling `choose(7, 8)`.

### Exercise 3 — Collections and unboxing null

~~~java
List<Integer> values = new ArrayList<>();
values.add(1);
values.add(null);
values.add(3);

int sum = 0;
for (int value : values) {
    sum += value;
}
~~~

Explain where the exception occurs. Write two solutions: one that **rejects null** and one that **skips null**; clearly describe which policy suits each case.

### Exercise 4 — Primitive arrays and `Arrays.asList`

Compare:

~~~java
List<Integer> a = Arrays.asList(1, 2, 3);
List<int[]> b = Arrays.asList(new int[] {1, 2, 3});
~~~

What are the `size()` results respectively? Why doesn't Java automatically turn `int[]` into `Integer[]`?

### Exercise 5 — Frequency counting with Map

Write a function to count the occurrences of each word in a `List<String>` into a `Map<String, Integer>`. Try an approach using `getOrDefault` then `put`, and an approach using `merge`. Explain where boxing/unboxing occurs in each approach. Watch out for the case where the map already contains a `null` value.

### Exercise 6 — Wrapper comparison

Predict:

~~~java
Integer a = 1000;
Integer b = 1000;
Long c = 1000L;

System.out.println(a.equals(b));
System.out.println(a.equals(c));
System.out.println(a.longValue() == c.longValue());
~~~

Why should you not replace `a.equals(b)` with `a == b` when you need to compare values?

### Exercise 7 — Optimizing an accumulator

Write two versions to sum integers from 0 to 999,999: one using `Integer total`, one using `long total`. Explain the conversions in the loop. When should you run a benchmark to draw conclusions about performance?

### Exercise 8 — Protecting an API from null

Design a function that takes a nullable `Integer` value and returns `int` per the contract: if null use `0`, if non-null keep the number as is. Test with `null`, `0`, and `5`. Explain why this approach might be inappropriate if "no data" must differ from "data equal to 0".

## 21. Self-check questions

1. Which groups of types do boxing and unboxing convert between, respectively?
2. What conversions are hidden in `Integer x = 5;` and `int y = x;`?
3. Why is `Number n = 10;` valid, while `Long l = 10;` is not?
4. When overloads have `long` and `Integer`, calling with an `int` literal usually picks which overload, and why?
5. Why does `List<Integer>` accept `list.add(3)` while `List<int>` does not exist?
6. How does `Arrays.asList(1,2,3)` differ from `Arrays.asList(new int[]{1,2,3})`?
7. Why can `int n = map.get("missing");` throw `NullPointerException`?
8. Does `Map.getOrDefault` guarantee returning a non-null value in all cases?
9. What does the `==` operator check between two `Integer`s? What if one operand is `int`?
10. Why is `Integer count++` not an atomic operation?
11. When should you use a primitive accumulator instead of a wrapper?
12. How does `IntStream` (Java 8+) help, and when the source is `List<Integer>`, what conversion still remains?
13. Why does passing `Integer` into a method and reassigning the parameter not change the caller's variable?
14. Does autoboxing guarantee that there is zero allocation cost?
15. Which Java 5 concepts in this lesson are still used alongside `List.of`, `Map.merge`, and `OptionalInt` in modern Java?

## 22. Key takeaways

Boxing is **converting a primitive to a wrapper** in contexts allowed by Java; unboxing converts a **wrapper to a primitive**. They were introduced in Java 5 to make code using collections, generic APIs, and method calls more concise, and they still appear in almost every modern Java application.

Three contexts to see clearly:

- **Assignments:** `Integer x = 5;` boxes `int` to `Integer`, while `int y = x;` unboxes. Widening/boxing chains are only valid according to the language rules and must not be guessed arbitrarily.
- **Passing arguments:** the compiler can box/unbox according to the parameter type, but overload resolution typically considers primitive widening before boxing, and varargs is considered at a later stage.
- **Collections:** `List<Integer>`, `Map<String,Integer>` store wrappers. Writing primitives can box; reading into primitives will unbox. A `null` result from an element or `Map.get` is a runtime risk that must be handled.

Use **primitives** for values that are always present and arithmetic computations; use **wrappers** when the contract requires a reference type or potential absence; use `equals`/`Objects.equals` to compare wrappers by value; avoid unboxing `null` and avoid assuming boxing creates atomicity or is free in terms of performance.

This knowledge connects directly to generics, collections, for-each, varargs, `Executor`/`Future`, atomic types, and the Java Memory Model in the modern Java ecosystem, while helping accurately read code that looks very short because it is automatically converted by the compiler.
