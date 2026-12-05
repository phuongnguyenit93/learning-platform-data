# Unboxing in Arithmetic, Comparisons, and Conditions

## 1. What is unboxing and why does it matter in expressions?

Since **Java 5**, the language has supported **autoboxing** (automatically converting a primitive type to its corresponding wrapper object) and **unboxing** (automatically extracting the primitive value from a wrapper). These two conversions make code using types like `Integer`, `Long`, and `Boolean` more concise, especially when combined with **generics** and **Collections**. However, when a wrapper participates in arithmetic, comparisons, or conditions, the compiler can insert an unboxing operation even though the source code does not call `intValue()`, `booleanValue()`, etc.

Example:

```java
Integer price = Integer.valueOf(20);
int total = price + 5; // Integer -> int, rồi phép cộng int.

Boolean enabled = Boolean.TRUE;
if (enabled) {         // Boolean -> boolean trước khi kiểm tra.
    System.out.println(total); // 25
}
```

Crucial point: **a wrapper can be `null`, whereas a primitive value cannot**. Therefore, an expression that looks like an ordinary operation can throw `NullPointerException` right at the unboxing step. Operator semantics also differ depending on whether both operands are wrappers or one side is a primitive.

By the end of this lesson, you will be able to:

1. Identify when arithmetic operators force a wrapper to unbox and how the result type is inferred.
2. Distinguish between comparing **numeric values**, **object identity**, and **object content**.
3. Use `Boolean` safely in `if`, `while`, the operators `&&`, `||`, `!`, and the ternary operator.
4. Handle `null` intentionally, understand evaluation order, and avoid errors that only arise at runtime.
5. Apply Java 5 knowledge properly in modern Java code without depending on legacy APIs or unguaranteed optimization assumptions.

## 2. Table of primitive types and corresponding wrappers

| Primitive type | Wrapper | Explicit unboxing method | Automatic unboxing example |
| --- | --- | --- | --- |
| `boolean` | `Boolean` | `booleanValue()` | `if (flag)` with `flag` as `Boolean` |
| `byte` | `Byte` | `byteValue()` | `byte value = boxedByte;` |
| `short` | `Short` | `shortValue()` | `short value = boxedShort;` |
| `char` | `Character` | `charValue()` | `char value = boxedChar;` |
| `int` | `Integer` | `intValue()` | `int value = boxedInt;` |
| `long` | `Long` | `longValue()` | `long value = boxedLong;` |
| `float` | `Float` | `floatValue()` | `float value = boxedFloat;` |
| `double` | `Double` | `doubleValue()` | `double value = boxedDouble;` |

`String`, `BigDecimal`, and `BigInteger` are **not** primitive wrappers for which Java has automatic unboxing. They may provide their own conversion methods or operations, but they cannot implicitly be used like `int` or `double`:

```java
java.math.BigDecimal amount = new java.math.BigDecimal("12.50");
// double x = amount; // Không biên dịch: không có auto-unboxing.
double x = amount.doubleValue(); // Chuyển đổi tường minh; có thể mất độ chính xác.
```

### Steps in an expression

```text
Integer wrapper
      |
      | unboxing (ngầm định nếu ngữ cảnh cho phép)
      v
int primitive
      |
      | có thể tiếp tục mở rộng kiểu / numeric promotion
      v
long, float, double hoặc int
      |
      | phép toán trên các giá trị primitive
      v
kết quả primitive
      |
      | boxing trở lại nếu kiểu đích là wrapper
      v
Integer / Long / Double ... theo kiểu kết quả
```

This is a **semantic explanatory model**, not a guarantee that the JVM always allocates new objects or executes step-by-step at the machine level exactly like the diagram. The JIT can optimize; the program must still obey Java's conversion rules.

## 3. Unboxing in arithmetic operations

### 3.1. Operators that commonly trigger unboxing

When wrappers participate in arithmetic operations `+`, `-`, `*`, `/`, `%`, unary `+`/`-`, increment/decrement `++`/`--`, or certain bitwise and shift operations, Java may need primitive values. For numeric types, **binary numeric promotion** specifies the type used for the operation.

```java
Integer a = Integer.valueOf(8);
Integer b = Integer.valueOf(3);

int sum = a + b;         // 11: unbox cả a và b thành int.
int difference = a - b;  // 5
int product = a * b;     // 24
int quotient = a / b;    // 2: chia số nguyên.
int remainder = a % b;   // 2

long widened = a + 2L;   // a -> int -> long; kết quả là long.
double fraction = a / 2.0; // a -> int -> double; kết quả 4.0.
```

In `a / b`, the fact that `a` and `b` are `Integer` does **not** automatically make division floating-point division: both sides unbox to `int`, so `8 / 3 == 2`. To get a fractional part, at least one operand must be converted to an appropriate floating-point type:

```java
Integer count = Integer.valueOf(3);
Integer total = Integer.valueOf(8);

double averageWrong = total / count;   // 2.0 sau chia int.
double averageRight = total.doubleValue() / count; // ~2.6667.
```

Do not confuse this with string concatenation: `"Total: " + boxed` uses **string concatenation**, which can convert `null` to the string `"null"` without unboxing. Conversely, `boxed + 1` is numeric addition, which will unbox and can throw an error.

### 3.2. Integer promotion for smaller wrappers

When participating in most arithmetic operations, `Byte`, `Short`, and `Character` are unboxed and then **promoted to `int`**:

```java
Byte left = Byte.valueOf((byte) 3);
Short right = Short.valueOf((short) 4);
Character letter = Character.valueOf('A');

int total = left + right; // byte + short -> int: 7.
int nextCodeUnit = letter + 1; // char -> int: 66.

// Không hợp lệ: biểu thức left + right có kiểu int.
// Short wrong = left + right;
```

There is no arbitrary implicit conversion chain of "primitive widening followed by boxing". For instance, `Integer` unboxes to `int` and can then widen to `long`, but that does not mean direct assignment into `Long` is permitted:

```java
Integer count = Integer.valueOf(7);
long primitive = count;   // Hợp lệ: Integer -> int -> long.

// Long boxedLong = count; // Không biên dịch.
Long boxedLong = Long.valueOf(count.longValue()); // Chủ động chuyển đổi.
```

### 3.3. `+=` and `++` on wrappers

`Integer` is an **immutable** class: addition does not modify the old `Integer` object. When you write `count++` or `count += 1`, Java computes on numeric values, then assigns the result back to the `Integer`-typed variable via boxing:

```java
Integer count = Integer.valueOf(4);
Integer before = count;

count++;   // Unbox, cộng 1, boxing và gán lại biến count.
count += 2; // Unbox, cộng 2, boxing và gán lại.

System.out.println(count);  // 7
System.out.println(before); // 4
```

Specifically, `count++` when `count == null` will throw `NullPointerException` at the read/unbox step. With `int` or `Integer`, integer addition can **overflow** according to Java's rules; boxing does not automatically detect overflow:

```java
Integer max = Integer.valueOf(Integer.MAX_VALUE);
max++;
System.out.println(max); // -2147483648: int overflow rồi boxing.
```

When business logic needs overflow detection, use checked operations such as `Math.addExact` (added in Java 8) and choose a type suitable for the data range. Do not treat autoboxing as a safeguard against overflow.

### 3.4. The case of `null` in arithmetic operations

```java
Integer quantity = null;

// Các biểu thức sau hợp lệ về cú pháp nhưng ném NPE tại runtime:
// int total = quantity + 1;
// long size = quantity * 2L;
// quantity++;
// int value = -quantity;
```

If `null` means "data not yet available", handle it before performing the operation:

```java
Integer quantity = null;
int effectiveQuantity = (quantity == null) ? 0 : quantity.intValue();
int total = effectiveQuantity + 1;
System.out.println(total); // 1
```

Do not turn every `null` into `0` by default; only do so when the business contract states that the two states are equivalent.

## 4. Comparisons: `<`, `>` differ from `==` and `equals`

### 4.1. Ordering comparisons require handling numeric values

The relational operators `<`, `<=`, `>`, `>=` on numeric wrappers require appropriate numeric conversions, usually including unboxing:

```java
Integer left = Integer.valueOf(10);
Long right = Long.valueOf(12L);

boolean smaller = left < right;     // 10 < 12: true.
boolean atLeastTen = right >= 10;  // true.
boolean unequalSize = left > 20;   // false.
```

If a wrapper operand that needs unboxing is `null`, the expression will throw `NullPointerException`:

```java
Integer age = null;
// if (age >= 18) { ... } // NPE khi unbox age.

if (age != null && age >= 18) {
    System.out.println("Đủ tuổi");
}
```

The left-hand side `age != null` is a reference comparison against `null`, **requiring no unboxing**. The `&&` operator only evaluates the right-hand side if the left-hand side is `true`, so this is an appropriate guard.

### 4.2. `==` between two wrappers: reference comparison

This is one of the most common confusions. When **both operands have reference types** such as compatible `Integer` or `Boolean`, `==` checks whether they point to **the exact same object**, rather than automatically turning into a numeric comparison:

```java
Integer a = Integer.valueOf(200);
Integer b = Integer.valueOf(200);

boolean sameReference = (a == b); // So sánh tham chiếu.
boolean sameValue = a.equals(b);  // So sánh giá trị: true.
```

Do not use the specific result of `a == b` to check value equality, because `Integer.valueOf` can reuse objects via caching, and reuse across certain value ranges should not become an application contract.

Comparing a **wrapper with a primitive** has different semantics:

```java
Integer boxed = Integer.valueOf(200);

boolean a = (boxed == 200); // boxed -> int; true.
boolean b = (boxed != 199); // boxed -> int; true.
```

In `boxed == 200`, one side has type `int`, so Java performs unboxing and numeric value comparison. If `boxed == null`, the expression `boxed == 200` will cause `NullPointerException`; whereas `boxed == null` itself is a safe reference check.

| Expression | Operand types | Main semantics |
| --- | --- | --- |
| `Integer a; Integer b; a == b` | Two references | Compares **object identity**; must not be used to compare values. |
| `Integer a; a == 10` | Wrapper and `int` | Unboxes `a` then compares numbers; `a == null` causes NPE. |
| `Integer a; Long b; a < b` | Two numeric wrappers of different types | Unboxing + numeric promotion; may cause NPE. |
| `Integer a; Integer b; a.equals(b)` | Method call on a reference | Compares content; `a` must be non-null. |
| `Integer a; Integer b; java.util.Objects.equals(a, b)` | API added in Java 7 | Null-safe comparison, without needing unboxing. |

**`equals` also must be used properly:** `Integer.valueOf(1).equals(Long.valueOf(1L))` returns `false` due to different wrapper types, even though both values have the same mathematical meaning. If you want to compare numbers across different numeric types, explicitly define the value range and conversions to use; do not arbitrarily cast every type to `double` when high precision is needed.

### 4.3. Comparing against `null` properly

```java
Integer score = null;

boolean missing = score == null; // true, không unbox.
boolean present = score != null; // false, không unbox.

// boolean zero = score == 0; // NPE: unbox.

boolean zeroOrMissing = (score == null || score.intValue() == 0);
System.out.println(zeroOrMissing); // true
```

The `null`-checking expression should come **before** operations or comparisons requiring unboxing. The `||` operator only runs the right-hand side when the left-hand side is `false`, so `score == null || score == 0` is safe.

## 5. `Boolean` in `if`, `while`, and logical operators

`Boolean` holds an object with value `Boolean.TRUE`, `Boolean.FALSE`, or a `null` reference; whereas the `boolean` type has only two values, `true` and `false`.

### 5.1. Conditions requiring `boolean`

```java
Boolean allowed = Boolean.TRUE;

if (allowed) { // Boolean -> boolean.
    System.out.println("Được phép");
}

Boolean ready = null;
// if (ready) { } // NPE trước khi vào thân if.
```

Similarly, `while (ready)`, `for`-loop conditions, the negation operator `!ready`, and logical expressions requiring a `boolean` value can trigger unboxing. If the wrapper is `null`, an error can occur immediately when evaluating the condition.

### 5.2. Choosing semantics for `null` before checking

**If `null` is treated as "not enabled"** by contract, the clear and safe approach is:

```java
Boolean enabled = null;

if (Boolean.TRUE.equals(enabled)) {
    System.out.println("Bật");
} else {
    System.out.println("Chưa bật hoặc không xác định");
}
```

`Boolean.TRUE.equals(enabled)` calls the method on an object guaranteed to be non-null and returns `false` when the argument is `null`. It does not attempt to unbox the argument. However, if `null` means "unknown" separately from `false`, keep a dedicated handling branch:

```java
Boolean enabled = null;

if (enabled == null) {
    System.out.println("Chưa có trạng thái");
} else if (enabled.booleanValue()) {
    System.out.println("Bật");
} else {
    System.out.println("Tắt");
}
```

The example above works in Java 5. You should not automatically turn `null` into `false` if the business logic needs to distinguish **three states**.

### 5.3. Short-circuiting and evaluation order

`&&` and `||` have **short-circuit evaluation**: they may skip evaluating the right-hand side.

```java
Boolean active = null;

boolean safeAnd = active != null && active; // false, không unbox null.
boolean safeOr = active == null || active;  // true, không unbox null.

// Không an toàn: unbox ở vế trái TRƯỚC khi kiểm tra null.
// boolean wrong = active && active != null;
```

Operand order determines safety. The left-hand side of `&&`/`||` is evaluated first; to guard an unboxing on the right-hand side, **the `null` check must appear first**.

The `&` and `|` operators, when applied to `boolean`/`Boolean`, **evaluate both sides**. Thus, the following seemingly equivalent checks are unsafe:

```java
Boolean active = null;

// NPE vì & buộc đánh giá vế phải:
// boolean wrongAnd = active != null & active;

// NPE vì | buộc đánh giá vế phải:
// boolean wrongOr = active == null | active;
```

The `^` operator on boolean values also requires both operands. When you only want to build a `null`-guarding condition, normally use `&&` or `||` instead of `&`/`|`.

### 5.4. `Boolean == Boolean` versus `Boolean == boolean`

```java
Boolean status = null;

boolean absent = (status == null);      // true: kiểm tra tham chiếu.
boolean truth = Boolean.TRUE.equals(status); // false: null-safe.

// boolean wrong = (status == true);    // NPE: unboxing.

Boolean a = Boolean.TRUE;
Boolean b = Boolean.TRUE;
boolean sameReference = (a == b); // So sánh tham chiếu.
boolean sameValue = a.equals(b);  // true.
```

`Boolean.TRUE`/`Boolean.FALSE` are reused constants, so `==` can sometimes appear "correct" in simple examples. Even so, **the language meaning of `==` between two references is identity**, and the reliable way to express business checks is `equals` or checking values after handling `null`.

## 6. The ternary operator `?:` and subtle unboxing

The conditional operator has the form:

```java
condition ? valueWhenTrue : valueWhenFalse
```

Only **one of the two result branches** is evaluated after the condition, yet **the type of the entire expression** is determined from both branches. Having one branch be a primitive and the other its corresponding wrapper can cause the wrapper value to be **unboxed**.

```java
Integer nullable = null;
boolean chooseFirst = false;

// Nhánh thứ nhất kiểu int, nhánh thứ hai Integer.
// Biểu thức có kiểu int; nhánh nullable phải unbox khi được chọn.
// int result = chooseFirst ? 5 : nullable; // NPE khi chooseFirst == false.

int safe = chooseFirst ? nullable : 5; // 5, không đánh giá nhánh null.
```

In the `safe` example, the expression still has type `int`, but **the chosen branch is `5`**, so no unboxing of `nullable` occurs. This illustrates the difference between **compile-time type determination** and **runtime branch evaluation**.

An easily overlooked bug occurs when the target type is a wrapper:

```java
Integer maybe = null;
boolean selected = true;

// Vẫn NPE: nhánh đầu int, nhánh sau Integer -> kiểu kết quả int;
// sau khi tính int, kết quả mới được boxing để gán vào Integer.
// Integer result = selected ? maybe : 0;

// Nếu hai nhánh đều có kiểu tham chiếu Integer (hoặc null phù hợp),
// biểu thức có thể trả về null mà không cần unbox.
Integer nullableResult = selected ? maybe : Integer.valueOf(0);
System.out.println(nullableResult); // null.
```

**Note:** The type inference rules for `?:` are quite detailed, depending on the pair of types of the two branches (numeric, boolean, reference). Do not infer that every ternary expression with a wrapper unboxes, or that the receiving variable's type always determines the intermediate type. A safe approach is:

1. Check the type of **the condition**: `Boolean` can unbox and throw NPE before examining the two branches.
2. Check the types of **both branches**: mixing primitive and wrapper can alter the result type.
3. Determine which branch is **actually evaluated**; unboxing that branch can throw NPE.
4. When an expression is hard to read, split it into `if/else` with clearly typed intermediate variables to make `null` handling explicit.

An unambiguous example when `null` means "no score":

```java
Integer score = null;
int effectiveScore;

if (score == null) {
    effectiveScore = 0; // Quy tắc nghiệp vụ: thiếu điểm => 0.
} else {
    effectiveScore = score.intValue();
}
```

In modern Java code, prefer this clarity over a long ternary expression with hard-to-predict unboxing semantics.

## 7. Other contexts that commonly entail unboxing

### 7.1. Primitive-typed method parameters

```java
public static int doubleValue(int input) {
    return input * 2;
}

Integer boxed = Integer.valueOf(7);
int result = doubleValue(boxed); // Unbox boxed thành int trước khi gọi.
```

Calling with `boxed == null` causes an NPE before entering the body of `doubleValue`. Java does not automatically know which number a `null` wrapper corresponds to.

### 7.2. Unboxing in enhanced-for loops

```java
import java.util.Arrays;
import java.util.List;

List<Integer> quantities = Arrays.asList(1, 2, 3);

int sum = 0;
for (int quantity : quantities) { // Unboxing mỗi Integer.
    sum += quantity;
}
System.out.println(sum); // 6.
```

If an `Integer` element in the list is `null`, the loop `for (int quantity : quantities)` throws NPE right when assigning the element to the primitive variable. Handling missing values requires using an `Integer` variable and checking before accessing it as a number.

### 7.3. Values retrieved from `Map<K, Integer>`

`Map.get(key)` returns `Integer`, which can be `null` when there is no mapping or when the mapping stores `null`. Operations on the result can throw NPE:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<String, Integer>();
stock.put("book", Integer.valueOf(4));

// int pens = stock.get("pen") + 1; // NPE khi get trả null.

Integer current = stock.get("pen");
int amount = current != null ? current.intValue() : 0;
stock.put("pen", Integer.valueOf(amount + 1));
```

The `null` check expresses a **business decision**: here, not yet having `"pen"` is treated as quantity `0`. If you must distinguish "no key" from "key with null value", add `containsKey` or design the data not to allow ambiguous cases.

On **Java 8+**, `Map.getOrDefault` and `Map.merge` help express certain operations more concisely; they do not alter the nature of wrappers and unboxing. In particular, `getOrDefault(key, 0)` does not replace a `null` explicitly stored under the key with `0`, so the data contract must still be considered.

### 7.4. `switch` statements and conditional comparisons involving wrappers

Statement-form `switch` can use certain numeric wrappers corresponding to supported integral types, such as `Integer`, thanks to unboxing:

```java
Integer code = Integer.valueOf(2);

switch (code) { // Code là Integer; chuyển thành int để chọn nhánh.
    case 1:
        System.out.println("Mới");
        break;
    case 2:
        System.out.println("Đang xử lý");
        break;
    default:
        System.out.println("Khác");
}
```

If `code == null`, branch selection cannot proceed because unboxing is required (which can throw NPE). **`Boolean` is not a valid selector type for traditional `switch`**, so `if` with a `null` check or `Boolean.TRUE.equals(...)` is usually more appropriate. Switch expressions and pattern matching were introduced in versions after Java 5; they are not needed to understand the principles here.

## 8. Comparing safe wrapper-checking techniques

| Goal | Idiom | Behavior when wrapper is `null` |
| --- | --- | --- |
| Only check whether wrapper exists | `value != null` | Returns `false`, does not unbox |
| Non-`null` number greater than 0 | `value != null && value > 0` | Returns `false`, does not unbox |
| Missing number treated as 0 | `value == null ? 0 : value.intValue()` | Result `0` |
| Missing Boolean treated as false | `Boolean.TRUE.equals(flag)` | Returns `false` |
| Three-state Boolean | `if (flag == null) ... else if (flag) ...` | Handles the unknown branch |
| Compare two nullable numeric wrappers of same type | `java.util.Objects.equals(a, b)` | Null-safe comparison, since Java 7 |
| Compare two definitely non-null wrapper values | `a.equals(b)` | Value comparison per wrapper contract |
| Controlled conversion to primitive | `value.intValue()` after `null` check | NPE if check is forgotten |

If targeting Java 5 without `Objects.equals` (this API was added in Java 7), you can write:

```java
public static boolean same(Integer a, Integer b) {
    return a == null ? b == null : a.equals(b);
}
```

Here both `a == null` and `b == null` are reference checks; the `equals` method is only called when `a` is non-null. The code does not need to compare two value-bearing wrappers with `==`.

## 9. Performance and data design

Boxing/unboxing keeps code short and increases interoperability with Collections, but has noteworthy consequences:

- **Object overhead:** `List<Integer>` stores references to wrappers, whereas `int[]` stores primitive values; boxing may incur additional objects or memory depending on optimizations and caching.
- **Conversion overhead:** Computation loops with many `Integer`s can perform frequent unboxing. The compiler/JIT may optimize some cases, but you should not assume every conversion is "free".
- **`null` risk:** `Integer`/`Boolean` can be `null`, so implicit unboxing creates additional paths that can cause NPE.
- **API clarity:** If a value is **never absent** according to business rules, a primitive field/variable like `int` or `boolean` usually communicates the contract better than a wrapper. If an absent state exists, model it explicitly.
- **Atomicity in concurrency:** `Integer count` with `count++` does not become an atomic increment. Use `AtomicInteger`, locks, or appropriate synchronization mechanisms when there is concurrent access.

Simple example of avoiding wrappers on a high-volume computation path:

```java
int[] data = {3, 4, 5};
long total = 0L;

for (int x : data) {
    total += x; // Không cần boxing.
}
System.out.println(total); // 12.
```

This does not mean every `List<Integer>` is bad design: generic collections also provide many convenient APIs, and choosing a data structure depends on the problem. Optimize only when needed and backed by appropriate measurement data.

## 10. Common mistakes and fixes

| Code / situation | Problem | How to handle |
| --- | --- | --- |
| `Integer x = null; int y = x + 1;` | NPE during unboxing | Check `x` before the operation. |
| `Integer a, b; a == b` to compare numbers | Reference comparison | Use null-safe `equals` or unbox once non-null is guaranteed. |
| `Integer x = null; x == 0` | Comparing with primitive causes unboxing and NPE | `x != null && x == 0`. |
| `Boolean flag = null; if (flag)` | Condition unboxes `null` | Handle `null` or `Boolean.TRUE.equals(flag)`. |
| `flag != null & flag` | `&` always evaluates right-hand side | Use `&&` with the null check first. |
| `Integer x = null; x++` | Unboxes old value to increment | Handle missing value before incrementing. |
| `int avg = IntegerA / IntegerB` | `int` division after unboxing loses fractional part | Convert to an appropriate numeric type before dividing. |
| `Long x = integerWrapper` | No automatic conversion via int → long → Long | Convert to `long` then box explicitly. |
| `condition ? IntegerNullable : 0` | May unbox wrapper branch because other branch is `int` | Determine result type, guard `null`, or split into `if/else`. |
| `stock.get(key) + 1` | `Map.get` may return `null` | Define default or handle missing key. |
| `Integer count; count++` across multiple threads | Not atomic; can also throw NPE | Use primitive with synchronization or `AtomicInteger` as required. |

## 11. Exercises and solutions

### Exercise 1 — Distinguish `==` and `<`

Given:

```java
Integer a = Integer.valueOf(200);
Integer b = Integer.valueOf(200);
```

Determine:

| Expression | Conclusion |
| --- | --- |
| `a == b` | **Reference** comparison; cannot be treated as a reliable value comparison. |
| `a.equals(b)` | `true`, because same wrapper type and same value. |
| `a == 200` | `true`, because `a` is unboxed to `int`. |
| `a < 201` | `true`, because numeric value comparison after unboxing. |
| `a == null` | `false`, a safe reference check. |

### Exercise 2 — Read condition evaluation order

```java
Boolean ok = null;

boolean a = ok != null && ok;
boolean b = ok == null || ok;
// boolean c = ok != null & ok;
```

**Answer:** `a == false`; `b == true`; neither unboxes `null` thanks to short-circuiting. If `c` is uncommented, the program throws NPE because `&` evaluates the right-hand side.

### Exercise 3 — Recognize integer division

```java
Integer a = Integer.valueOf(5);
Integer b = Integer.valueOf(2);

double x = a / b;
double y = a.doubleValue() / b;
```

**Answer:** `x == 2.0` because `a / b` computes on two `int`s; `y == 2.5` because `a.doubleValue()` makes the division use `double`. For nullable data, both `a` and `b` must be checked; and division by `0` must also be handled according to application requirements.

### Exercise 4 — Handle ternary condition

```java
Integer score = null;
boolean useScore = true;

// A: có thể NPE khi useScore == true.
// Integer answerA = useScore ? score : 0;

// B: có thể nhận null mà không unbox.
Integer answerB = useScore ? score : Integer.valueOf(0);
```

**Answer:** A has two branches of types `Integer` and `int`, so the result of the numeric conditional is determined as type `int`; when the `score` branch is selected, Java unboxes `null` and throws NPE before assignment. B has two branches of the same type `Integer`, so when the `score` branch is selected, the result is the `null` reference without unboxing.

### Exercise 5 — Sum a `List<Integer>` that may contain `null`

Requirement: compute the sum, skipping `null` elements without throwing NPE.

```java
import java.util.Arrays;
import java.util.List;

public final class NullableSum {
    public static int sumIgnoringNulls(List<Integer> items) {
        int sum = 0;
        for (Integer item : items) {
            if (item != null) {
                sum += item.intValue();
            }
        }
        return sum;
    }

    public static void main(String[] args) {
        System.out.println(sumIgnoringNulls(
                Arrays.asList(1, null, 3))); // 4
    }
}
```

In the loop, the variable `item` keeps type `Integer` so it can be checked for `null`. After checking, `intValue()` performs an explicit conversion step. This sample problem can still suffer `int` overflow if the sum is too large; when that matters, choose an appropriate type or operation.

### Exercise 6 — Design a three-state condition

Suppose `Boolean verified` has three meanings: `TRUE` is approved, `FALSE` is rejected, `null` is no result yet. Print the right message:

```java
public static String statusText(Boolean verified) {
    if (verified == null) {
        return "Chưa có kết quả";
    }
    if (verified.booleanValue()) {
        return "Đã duyệt";
    }
    return "Từ chối";
}
```

This is safe in Java 5 and remains easy to understand in modern Java. `Boolean.TRUE.equals(verified)` also avoids NPE, but **merges the two states `false` and `null`** into the same `false` result; choose whichever fits the business meaning.

### Self-check questions

1. **Can `Integer` be used directly in addition?** Yes; the operator typically triggers unboxing before adding.
2. **Does `Integer a == Integer b` always compare values?** No; if both are reference types, `==` checks object identity.
3. **How is `Integer a == 5` different?** One side is `int`, so `a` is unboxed and compared numerically.
4. **Does `Boolean flag = null; if (flag)` behave like `false`?** No; it throws `NullPointerException`.
5. **Does `flag != null && flag` guard the unboxing?** Yes, due to short-circuiting.
6. **Is `flag != null & flag` equivalent?** No; `&` evaluates both sides.
7. **Does `Integer a / Integer b` return `double`?** No; after unboxing two `int`s, the division is integer division.
8. **Can `Integer x = null; Integer y = true ? x : 0;` throw NPE?** Yes, because one `Integer` branch and one `int` branch make the result type primitive and the `x` branch is selected.
9. **Does `List<Integer>` guarantee every element is non-null?** No.
10. **Can all wrappers be replaced by primitives?** No, generic collections require reference types and some business logic needs to express an absent state.

## 12. Applying this in modern Java

You should treat **unboxing as an operation that can fail** if the wrapper source is not guaranteed non-null. During code review, look for places where wrappers participate in arithmetic or conditions — including `++`, `+=`, comparisons with literals, `if (flag)`, and `?:` branches mixing primitives with wrappers. Verify the data contract first; only then choose how to handle `null`, such as throwing a clear error, returning a distinct state, or using a valid default.

**The Java 5 fundamentals apply completely unchanged:** boxing/unboxing, numeric promotion, distinguishing wrapper references from primitive values, short-circuiting of `&&`/`||`, and evaluation rules for expressions containing `null`. Modern APIs such as `Objects.equals` (Java 7), `Map.getOrDefault` (Java 8), `Optional` (Java 8), or `Math.addExact` (Java 8) can assist with their respective problems, but **do not automatically change the semantics of Java operators**.

A simple validation pattern:

```java
Integer limit = config.get("maxItems"); // Có thể null.
if (limit == null) {
    throw new IllegalArgumentException("Thiếu cấu hình maxItems");
}
if (limit.intValue() < 0) {
    throw new IllegalArgumentException("maxItems phải >= 0");
}
int maxItems = limit.intValue();
```

Assuming `config` is an initialized `Map<String, Integer>` and `config.get` returns configuration data. This pattern separates **presence check**, **valid-range check**, and **conversion to primitive** into explicit steps; it is preferable for code needing reliability over relying on implicit unboxing in a long expression.

## References

1. [Oracle Java Tutorials — Autoboxing and Unboxing](https://docs.oracle.com/javase/tutorial/java/data/autoboxing.html): boxing/unboxing contexts and `NullPointerException` examples.
2. [Java Language Specification — Section 5.1.7: Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.7) and [Section 5.1.8: Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.8): conversion mechanics and unboxing `null`.
3. [Java Language Specification — Section 5.2: Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.2): permitted conversion chains during assignment.
4. [Java Language Specification — Section 5.6: Numeric Contexts](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.6): unboxing and binary numeric promotion.
5. [Java Language Specification — Section 15.21: Equality Operators](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.21): distinguishing numeric comparison and reference comparison with `==`.
6. [Java Language Specification — Section 15.23: Conditional-And Operator](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.23), [Section 15.24: Conditional-Or Operator](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.24), and [Section 15.25: Conditional Operator](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.25): short-circuiting and the ternary operator.
7. [Javadoc — Boolean](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Boolean.html), [Integer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Integer.html), and [Map](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html): wrapper APIs, `get`, and subsequently added methods.
