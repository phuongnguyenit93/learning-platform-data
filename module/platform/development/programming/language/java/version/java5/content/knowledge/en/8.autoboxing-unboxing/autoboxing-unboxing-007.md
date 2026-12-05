# Interaction Between Boxing, Unboxing, and Primitive Widening

## 1. Why understand conversion order?

Java 5 introduced **autoboxing** and **auto-unboxing**, allowing the compiler to automatically convert between primitive types (`int`, `long`, `double`...) and their corresponding wrapper classes (`Integer`, `Long`, `Double`...). When combined with **primitive widening** (*widening primitive conversion*), lines of code that look nearly identical can compile differently, pick different overload methods, or raise runtime errors.

This knowledge remains practical when working with generic collections, APIs taking `Number`, numeric expressions, comparisons, nullable data, and performance optimization in modern Java.

After this lesson, you should be able to:

- Determine the actual type of an expression after boxing, unboxing, and widening.
- Distinguish **permitted** conversion chains from **disallowed** ones in assignments and method calls.
- Explain effects on overloading, numeric operations, overflow, and `NullPointerException`.
- Choose primitives or wrappers appropriate to the data contract and performance.

## 2. Three foundational conversions

### 2.1. Boxing and unboxing

**Boxing** converts a primitive value into a reference to its corresponding wrapper; **unboxing** extracts the primitive value from that wrapper.

| Primitive type | Wrapper | Example |
| --- | --- | --- |
| `boolean` | `Boolean` | `Boolean ready = true;` |
| `byte` | `Byte` | `Byte level = (byte) 2;` |
| `short` | `Short` | `Short level = (short) 2;` |
| `char` | `Character` | `Character letter = 'A';` |
| `int` | `Integer` | `Integer count = 12;` |
| `long` | `Long` | `Long id = 12L;` |
| `float` | `Float` | `Float ratio = 1.5f;` |
| `double` | `Double` | `Double amount = 1.5;` |

```java
int primitive = 42;
Integer boxed = primitive;  // boxing: int -> Integer
int restored = boxed;       // unboxing: Integer -> int

// Về mặt giá trị, tương đương với:
Integer explicitBox = Integer.valueOf(primitive);
int explicitUnbox = explicitBox.intValue();
```

Wrappers are **immutable** objects and can hold a `null` reference. In contrast, primitive variables cannot accept `null`. Auto-unboxing a wrapper that is `null` will throw `NullPointerException`.

### 2.2. Primitive widening

Widening allows converting to a primitive type with a wider representable range along valid paths:

```text
byte -> short -> int -> long -> float -> double
char --------> int -> long -> float -> double
```

The diagram shows the main paths; a type can widen directly to multiple types further along its branch. For instance, `byte -> long` and `char -> double` are both valid. `boolean` does not participate in numeric conversions; `byte` and `char` do not automatically convert between each other.

```java
byte small = 7;
long widened = small; // byte -> long
double decimal = widened; // long -> double
```

**Widening does not mean precision is always preserved.** `int -> float` and `long -> double` can round, even though they do not cause overflow in the sense of moving to a value outside the target type's range.

```java
long original = 9007199254740993L; // 2^53 + 1
double rounded = original;         // làm tròn thành 9007199254740992
boolean lostPrecision = (long) rounded != original; // true
```

### 2.3. Not every conversion chain is automatically combined by Java

The most easily confused point is that Java **permits unboxing followed by primitive widening**, yet **does not automatically perform primitive widening followed by boxing** during assignment or argument passing:

```text
Integer -> int -> long           HỢP LỆ: unboxing, sau đó widening primitive
int -> Integer -> Number         HỢP LỆ: boxing, sau đó widening reference
int -> long -> Long              KHÔNG tự động: widening primitive rồi boxing
Integer -> int -> long -> Long   KHÔNG tự động: unboxing, widening, rồi boxing
```

`Number` is the superclass of numeric wrappers such as `Integer`, `Long`, and `Double`; converting `Integer -> Number` is **reference widening** (*widening reference*), distinct from `int -> long`.

## 3. Combination rules in assignments

Consider the independent examples:

```java
byte raw = 7;
Byte boxedByte = raw;       // byte -> Byte: boxing
long a = boxedByte;        // Byte -> byte -> long: unboxing + widening
Number b = raw;            // byte -> Byte -> Number: boxing + widening reference
Object c = 7;              // int -> Integer -> Object: boxing + widening reference

Integer boxedInt = 7;
long d = boxedInt;         // Integer -> int -> long

Long correct1 = 7L;        // long -> Long
Long correct2 = (long) raw;// byte -> long tường minh, sau đó boxing
```

The following assignments **do not compile**, even though the numeric value appears to fit the target type:

```java
// Long wrong1 = 7;        // int -> long -> Long không được ghép ngầm
// Integer wrong2 = raw;   // byte -> int -> Integer không được ghép ngầm
// Long wrong3 = boxedInt; // Integer -> int -> long -> Long không được ghép ngầm
```

When you truly need a `Long` from an `Integer`, explicitly convert via `long`:

```java
Integer source = 7;
Long target = (long) source; // unboxing -> widening; kết quả long được boxing
```

The cast `(long) source` can still throw `NullPointerException` if `source == null`.

### Special case: integer constants in assignments

Assignments to `Byte`, `Short`, and `Character` have an exception: a **compile-time constant expression** of type `byte`, `short`, `char`, or `int` can be narrowed to the target primitive type if the value is representable, and then boxed.

```java
Byte smallest = 127;     // int constant -> byte -> Byte: hợp lệ
Short code = 1000;       // int constant -> short -> Short: hợp lệ
Character letter = 65;   // int constant -> char -> Character: 'A'

// Byte outside = 128;  // lỗi: ngoài miền byte (-128..127)

int variable = 1;
// Byte fromVariable = variable; // lỗi: biến int không phải hằng số biên dịch
```

**This exception is for assignments**, and does not apply to automatically narrowing literals in method calls:

```java
static void receive(Byte value) {
    System.out.println(value);
}

// receive(1);            // lỗi biên dịch: int không tự thu hẹp rồi boxing sang Byte
receive((byte) 1);        // hợp lệ: byte -> Byte
```

## 4. Numeric expressions: unboxing, promotion, operation, then assignment

In numeric operations such as `+`, `-`, `*`, `/` and numeric comparisons, appropriate wrappers are unboxed; then Java applies **binary numeric promotion** to determine operand types and the result type. The result of the operation can subsequently undergo widening or boxing depending on where it is assigned.

```java
Integer left = 10;
Long right = 20L;

long total = left + right;
// left -> int; right -> long; int được nâng lên long; kết quả là long (30)

Integer first = 2;
Integer second = 3;
Integer boxedSum = first + second;
// unbox hai Integer -> cộng int -> boxing kết quả int thành Integer
```

For `byte`, `short`, and `char`, ordinary numeric operations first promote operands to at least `int`:

```java
Byte a = 1;
Byte b = 2;
int sum = a + b;          // kết quả là int
// Byte wrong = a + b;    // lỗi: kết quả int không tự thu hẹp về Byte
```

### Overflow trap before widening

```java
Integer max = Integer.MAX_VALUE;
Integer one = 1;

long wrong = max + one;          // -2147483648: phép cộng int đã tràn
long correct = (long) max + one; // 2147483648: mở rộng trước khi cộng
```

The deciding factor is **the type of the operation**, not the type of the variable receiving the result. In `max + one`, both `Integer`s are unboxed to `int`, addition occurs in type `int`, and the already-overflowed result is then widened to `long`. Casting the first operand to `long` causes addition to be performed in type `long`.

## 5. Overloading prefers calls without boxing

Java examines overloaded methods in multiple phases. First, the compiler looks for calls applicable using type conversions without boxing/unboxing, including primitive widening. Only when this phase finds no suitable method does Java additionally consider boxing/unboxing. Therefore, primitive widening can be chosen before boxing.

```java
public class OverloadExample {
    static String select(long value) {
        return "long";
    }

    static String select(Integer value) {
        return "Integer";
    }

    public static void main(String[] args) {
        System.out.println(select(5));                 // long
        System.out.println(select(Integer.valueOf(5))); // Integer
    }
}
```

- `select(5)`: the argument is `int`. `int -> long` applies immediately in the first phase, so `select(long)` is chosen, even though `int -> Integer` could also box in a later phase.
- `select(Integer.valueOf(5))`: the argument is already `Integer`, so the method taking `Integer` matches directly.

Similarly, a method that only accepts `long` can still receive an `Integer` argument via `Integer -> int -> long`; a method that only accepts `Number` can still receive the literal `5` via `int -> Integer -> Number`. These are valid conversions in method invocation contexts.

Do not predict overloads solely based on which method has a wrapper name that looks "close" to the argument. Identify the **initial expression type** and the **permitted conversion phase**. When designing new APIs, avoid overloads differing only between primitive and wrapper unless genuinely necessary.

## 6. Runtime risks and semantic bugs

### 6.1. Unboxing `null`

```java
Integer possibleCount = null;
// int count = possibleCount; // biên dịch được, chạy sẽ ném NullPointerException
// long total = possibleCount; // cũng NPE: unbox trước rồi mới widening

int safeCount = possibleCount != null ? possibleCount : 0;
```

The conditional expression `?:` can also create a numeric conversion and unboxing context:

```java
Integer cached = null;
boolean useDefault = false;

// long selected = useDefault ? 0L : cached;
// Với useDefault == false, nhánh cached được chọn rồi unbox -> NPE.
```

Each branch is only evaluated when selected, yet the type of the whole conditional expression still follows Java's typing rules. Do not view `?:` as an automatic `null` guard.

When reading from collections, check for missing keys or `null` values before unboxing:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<>();
Integer stored = counts.get("success"); // null nếu chưa có khóa
int safe = stored != null ? stored : 0;
counts.put("success", safe + 1);
```

`getOrDefault(key, 0)` is convenient when **the key does not exist**, but if the map allows mapping a key to `null` and that key exists, the result can still be `null`; unboxing can still throw NPE.

### 6.2. `==` between wrappers differs from `==` with primitives

```java
Integer x = 1000;
Integer y = 1000;

boolean sameReference = x == y; // so sánh tham chiếu, không dùng để so giá trị
boolean sameValue = x.equals(y); // true: hai Integer có cùng giá trị
boolean numericCompare = x == 1000; // true: x được unbox thành int
```

Wrappers may be reused through caching, so the result of `x == y` should not be used to conclude whether numeric values are equal. For a potentially `null` wrapper, `x == 1000` also risks NPE. When comparing values, use `equals` after checking `null` or normalize to a primitive if non-null is guaranteed.

Wrapper `equals` distinguishes **wrapper kinds**:

```java
Integer intValue = 10;
Long longValue = 10L;
boolean equal = intValue.equals(longValue); // false: Integer khác Long
```

A practical consequence is that a `Map<Long, String>` storing key `1L` will not find that key with `map.get(1)`: the number `1` is boxed into `Integer`, which differs from `Long` under `equals`.

## 7. Applying this in modern Java

| Situation | Appropriate choice | Reason |
| --- | --- | --- |
| Counting, summing, loops with many numeric operations | `int`, `long`, `double`... | Avoids unintended nullability and reduces wrapper overhead on hot paths. |
| Data field that may not yet be provided | `Integer`, `Long`... if the contract truly needs `null` | Distinguishes "absent" from value `0`; check before unboxing. |
| Generic collections such as `List<Integer>`, `Map<String, Long>` | Corresponding wrapper | Generics do not directly accept `int`, `long` as type arguments. |
| Processing large numeric streams without needing `null` | Primitive arrays, `IntStream`, `LongStream`, `DoubleStream` | Specialized streams (since Java 8) help avoid many boxing operations in pipelines. |
| Interfacing across multiple numeric widths | Explicit type conversion at boundaries | Easy to spot precision loss, overflow, or wrapper type changes. |

For example, when summing a set of integers:

```java
import java.util.stream.IntStream;

int total = IntStream.of(2, 4, 6, 8).sum(); // xử lý primitive int
```

When an API requires `List<Integer>`, boxing remains a correct and useful mechanism. Wrappers have reference-management overhead and *may* allocate extra objects; the JVM/JIT is capable of optimizing some cases, so do not assume every boxing allocates a new object. Optimize only when there is a real need and performance measurement data.

**Checklist for inspecting an expression with multiple conversions:**

1. Determine the declared type of each variable/literal (`5` is `int`, `5L` is `long`).
2. Determine the context: assignment, method call, or numeric operation.
3. For operations, check unboxing and numeric promotion **before** considering the receiving variable's type.
4. Check whether the conversion chain is permitted by that context; do not assume `widening primitive -> boxing` is automatic.
5. Consider `null`, overflow, precision loss, and the final wrapper type.

## 8. Self-check

Predict **whether it compiles or not** for each independent line; if it compiles, state the conversion types and the result. The snippet below intentionally contains invalid lines to practice spotting errors:

```java
Integer a = 4;
long p = a;                  // (1)
Long q = 4;                  // (2)
Long r = (long) a;           // (3)
Number s = 4;               // (4)
Byte t = 100;               // (5)

Integer high = Integer.MAX_VALUE;
long u = high + 1;          // (6)
long v = (long) high + 1;   // (7)
```

### Answers and explanations

- **(1)** Valid: `Integer -> int -> long`; `p = 4`.
- **(2)** Does not compile: literal `4` is `int`; `int -> long -> Long` is not implicitly chained.
- **(3)** Valid: casts `a` to `long` (unboxing + widening), then boxes to `Long`; `r = 4L`.
- **(4)** Valid: `int -> Integer -> Number`; the actual object is `Integer`.
- **(5)** Valid: `int` constant has a value within the `byte` range; narrowed then boxed to `Byte`.
- **(6)** Valid, but overflows in `int`; `u = -2147483648L`.
- **(7)** Valid and added in `long`; `v = 2147483648L`.

## 9. Reference documentation

- [Java Language Specification — §5.1.2 Widening Primitive Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.2).
- [Java Language Specification — §5.1.7 Boxing Conversion and §5.1.8 Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7).
- [Java Language Specification — §5.2 Assignment Contexts and §5.3 Invocation Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.2).
- [Java Language Specification — §15.12.2 Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2).
