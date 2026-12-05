# Value Comparison with equals vs. Reference Comparison with ==

In Java, two expressions *with the same value* do not necessarily *point to the same object*. This difference is especially important when using primitive wrapper classes such as `Integer`, `Long`, `Double`, and `Boolean`. Since Java 5, the **autoboxing** mechanism automatically converts primitive values into wrappers, while **unboxing** converts wrappers into primitive values. Consequently, the same `==` sign can carry different meanings depending on the types of its operands.

This lesson belongs to the **Boxing and unboxing** chapter of the Java 5 foundation, focusing on rules that still apply in modern Java: choosing `equals` when comparing object values, choosing `==` when comparing primitive values or intentionally checking reference identity, and always checking for `null` risk before unboxing.

## 1. Distinguishing value from object identity

- **Value equality:** two objects represent the same information according to the definition of the `equals(Object)` method.
- **Reference identity:** two reference variables point to the exact **same** object. The `==` operator between references checks this.
- **Primitive equality:** the `==` operator directly compares two primitive values, after any necessary numeric conversions.

Example:

~~~java
int first = 1000;
int second = 1000;
System.out.println(first == second); // true: so sánh hai giá trị int

Integer a = 1000; // autoboxing
Integer b = 1000; // autoboxing

System.out.println(a.equals(b)); // true: cùng kiểu Integer, cùng giá trị 1000
// a == b chỉ hỏi có cùng đối tượng hay không.
// Không dùng kết quả của a == b để kết luận hai số có bằng nhau.
~~~

With `Integer`, the `equals` method compares the wrapped `int` value inside while requiring the other object to also be an `Integer`. Conversely, `a == b` in the example above is a reference comparison, so its result must not be used as a criterion for numeric equality.

| Expression | Participating types | Meaning |
|---|---|---|
| `intA == intB` | `int` and `int` | Compares integer values |
| `wrapperA == wrapperB` | Two `Integer` references | Checks whether same object |
| `wrapperA.equals(wrapperB)` | Two `Integer`s | Compares values per `Integer.equals` |
| `wrapperA == intB` | `Integer` and `int` | Unboxes `Integer` then compares values |
| `Objects.equals(a, b)` | Two object references | Null-handling comparison; uses `a.equals(b)` if needed |

**Core rule:** `==` does not automatically mean "numeric comparison" just because two variables hold numeric wrapper objects.

## 2. When does `==` perform unboxing?

If one operand is a primitive numeric type and the other operand is a corresponding or compatible wrapper, Java can unbox the wrapper and perform a numeric comparison. Numeric types may then be widened (*binary numeric promotion*) according to language rules.

~~~java
Integer boxed = 1000;
int plain = 1000;
long wider = 1000L;

System.out.println(boxed == plain); // true: boxed được unbox thành int
System.out.println(boxed == wider); // true: unbox rồi so sánh số với long

Integer left = 1000;
Integer right = 1000;
// left == right: so sánh tham chiếu vì cả hai đều là Integer
System.out.println(left.equals(right)); // true: so sánh giá trị
~~~

The key factor is the **declared type of the expressions**, not how the numbers appear on screen. Do not try to "force" `==` into value comparison by mixing wrappers with primitives; unboxing can raise `NullPointerException` if the wrapper is `null`.

A pair of wrappers of **different classes**, such as `Integer` and `Long`, also does not automatically unbox simply because both represent numbers. For example, `integerWrapper == longWrapper` fails to compile when the two variables have types `Integer` and `Long`. If you genuinely want to compare them numerically, choose an explicit conversion policy:

~~~java
Integer count = 10;
Long limit = 10L;

System.out.println(count.equals(limit)); // false: Integer khác Long
System.out.println(count.longValue() == limit.longValue()); // true
~~~

Converting to `long` in the example suits these two integer types. For other numeric types, especially `float`, `double`, or very large numbers, first consider potential precision loss or type overflow; there is no single universal cast that is always correct.

## 3. Wrapper cache: why does `==` sometimes return `true`?

Autoboxing often uses a mechanism to reuse certain wrapper objects. Java guarantees that boxing results of certain constant values share the same reference, including `int` values from `-128` to `127`, `boolean` values, `byte` values, and certain `char` values. Some JVMs may expand the cache range for `Integer`.

~~~java
Integer smallA = 42;
Integer smallB = 42;

System.out.println(smallA == smallB);      // true: giá trị boxing được bảo đảm dùng chung
System.out.println(smallA.equals(smallB)); // true

Integer largeA = 1000;
Integer largeB = 1000;

System.out.println(largeA.equals(largeB)); // true
// largeA == largeB có thể true hoặc false tùy cách JVM tái sử dụng đối tượng
~~~

Two things to remember:

1. The cache is an **optimization detail and a set of limited boxing guarantees**, not a value-comparison contract for wrappers.
2. A `==` result that appears to work for a small dataset can fail when values grow larger, JVM configuration changes, or object creation differs.

Therefore, **do not write** business conditions such as `if (userIdA == userIdB)` when both `userIdA` and `userIdB` are `Integer`. Use `equals` or `Objects.equals` depending on whether they can be `null`.

## 4. `null`: important difference between `equals`, `==`, and unboxing

`null` is the state of "referencing no object". When both operands are references, `==` can safely check `null`. However, unboxing `null` throws `NullPointerException`.

~~~java
Integer quantity = null;

System.out.println(quantity == null); // true, không unbox
System.out.println(quantity != null && quantity == 0); // false, đoản mạch an toàn

// System.out.println(quantity == 0);   // NullPointerException khi unbox
// System.out.println(quantity.equals(0)); // NullPointerException vì gọi phương thức trên null
~~~

If the application uses Java 7 or higher, `java.util.Objects.equals(a, b)` is a concise option when one of the two objects may be `null`:

~~~java
import java.util.Objects;

Integer requested = null;
Integer actual = 0;

System.out.println(Objects.equals(requested, actual)); // false
System.out.println(Objects.equals(requested, null));   // true
System.out.println(Objects.equals(10, 10));             // true
~~~

`Objects.equals` handles the case where both references are `null`; when both are non-null, it relies on the object's `equals`. It does **not** turn `Integer(10)` and `Long(10)` into two equal numeric values.

> **Version note:** autoboxing/unboxing has existed since Java 5, while `Objects.equals` was added in Java 7. If you need to compile for Java 5, you can write `a == b || (a != null && a.equals(b))` to safely compare two references.

Similarly, `Boolean enabled = null; if (enabled) { ... }` causes an error due to unboxing `null`. Clearly define what `null` means in the data model; do not automatically assume it equals `false`.

## 5. `equals` checks for the same wrapper type

Numeric wrappers have their own `equals` definitions. `Integer.equals` only considers the other object equal to it if that object is an `Integer` and has the same `int` value. `Long.equals` follows the same principle for `Long`.

~~~java
Integer intValue = 7;
Long longValue = 7L;

System.out.println(intValue.equals(7));         // true: 7 được boxing thành Integer
System.out.println(intValue.equals(longValue)); // false: khác lớp wrapper
System.out.println(intValue.longValue() == longValue.longValue()); // true
~~~

This difference has practical significance when handling `Number`-typed inputs, keys in a `Map`, or data parsed from JSON. Data types (`Integer`, `Long`, etc.) must be standardized at system boundaries. You should not rely on implicit conversions to mask schema differences.

**Notable exception for floating-point numbers:** `Float.equals` and `Double.equals` do not behave identically to `==` on the corresponding primitives, due to IEEE 754 floating-point representation rules.

~~~java
double nan = Double.NaN;
System.out.println(nan == nan); // false theo quy tắc số thực

Double boxedNaN1 = Double.valueOf(Double.NaN);
Double boxedNaN2 = Double.valueOf(Double.NaN);
System.out.println(boxedNaN1.equals(boxedNaN2)); // true

System.out.println(+0.0 == -0.0); // true với primitive double
System.out.println(Double.valueOf(+0.0).equals(Double.valueOf(-0.0))); // false
~~~

These cases show that `equals` is **the class's contract**; do not assume every `equals` method shares the exact same rules as numeric comparison operators.

## 6. Relationship between `equals` and `hashCode` in Collections

Many data structures like `HashMap` and `HashSet` rely on `equals` combined with `hashCode` to identify value-equivalent keys or elements. They do not require two keys to be the exact same object by `==`.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> names = new HashMap<Integer, String>();
names.put(Integer.valueOf(1000), "Đơn hàng đã xác nhận");

String result = names.get(Integer.valueOf(1000));
System.out.println(result); // Đơn hàng đã xác nhận
~~~

If you build your own value-representing data type, when overriding `equals` you must override `hashCode` consistently: **two objects equal according to `equals` must have the same `hashCode`**. For a simple immutable class:

~~~java
final class Coordinate {
    private final int x;
    private final int y;

    Coordinate(int x, int y) {
        this.x = x;
        this.y = y;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true; // Cùng tham chiếu: chắc chắn bằng nhau
        }
        if (!(obj instanceof Coordinate)) {
            return false;
        }
        Coordinate other = (Coordinate) obj;
        return x == other.x && y == other.y; // So sánh giá trị primitive
    }

    @Override
    public int hashCode() {
        int result = 17;
        result = 31 * result + x;
        result = 31 * result + y;
        return result;
    }
}
~~~

Here `this == obj` is used **for its intended purpose** to recognize the same object; `x == other.x` and `y == other.y` are also right because the fields are `int`. `equals` itself combines those checks to define "two coordinates have the same value".

If an object is used as a `HashMap` key, prefer immutable state so that `hashCode` does not change while the object resides in the hash structure.

## 7. When is `==` still the right choice?

| Need | Recommended usage | Reason |
|---|---|---|
| Comparing two `int`, `long`, `char`, `boolean` | `==` | Two primitive values |
| Comparing two `Integer`s that may be different objects | `a.equals(b)` if `a` is guaranteed non-`null` | Checks value per wrapper |
| Comparing two wrappers that may be `null` | `Objects.equals(a, b)` (Java 7+) | Safe `null` handling |
| Checking whether a reference is `null` | `a == null` | Does not cause unboxing |
| Checking whether two variables point to the exact same object | `a == b` | Reference identity is the actual intent |
| Comparing `enum` constants of the same type | `status == Status.READY` | Each enum constant is a unique object |
| Comparing `String` content | `a.equals(b)` or `Objects.equals(a, b)` | Compares characters per `String.equals` definition |

Numeric wrapper classes in modern Java are considered **value-based**: developers should treat two value-equal instances as interchangeable. Avoid using wrapper identity in logic, and do not use wrappers as lock objects in `synchronized`.

## 8. Common mistakes and fixes

**Mistake 1: Comparing `Integer` IDs with `==`.**

~~~java
Integer expectedId = 1000;
Integer actualId = 1000;

// Sai mục đích:
// if (expectedId == actualId) { ... }

// Đúng khi hai ID không null:
if (expectedId.equals(actualId)) {
    System.out.println("Khớp ID");
}
~~~

**Mistake 2: Comparing a wrapper with a primitive while forgetting `null`.**

~~~java
Integer attempts = null;

// Có nguy cơ NPE:
// if (attempts == 0) { ... }

// Chỉ so sánh giá trị khi khác null:
if (attempts != null && attempts == 0) {
    System.out.println("Chưa có lần thử");
}
~~~

**Mistake 3: Using `equals` to compare values of two different wrapper classes.**

~~~java
Integer items = 5;
Long target = 5L;

// items.equals(target) luôn false dù hai giá trị số trông giống nhau.
boolean sameQuantity = items.longValue() == target.longValue();
~~~

The fix for mistake 3 is only appropriate if converting to `long` preserves the data's meaning and `null` has been checked. Better yet, whenever possible, standardize data types at variable creation.

## 9. Self-check

Given the code snippet:

~~~java
Integer a = 25;
Integer b = 25;
Integer c = 1000;
Integer d = 1000;
int primitive = 1000;
Integer missing = null;
~~~

1. What is the result of `a == b`?
2. What is the result of `c.equals(d)`?
3. May `c == d` be used to confirm the two numbers are equal?
4. What is the result of `c == primitive`?
5. How do `missing == null` and `missing == 0` differ?
6. What is the result of `Objects.equals(missing, null)` in Java 7+?

**Answers and explanations:**

1. `true`: boxing the constant `25` falls within the range guaranteed to share objects.
2. `true`: two `Integer`s with the same value `1000`.
3. No: `==` checks object identity; for `1000`, the two references are not guaranteed to be the same.
4. `true`: `c` is unboxed to `int` and compared as `1000 == 1000`.
5. `missing == null` returns `true` and is safe; `missing == 0` attempts to unbox `null` and throws `NullPointerException`.
6. `true`: both operands are `null` and handled safely.

### Key takeaways for modern Java

When reading a comparison, determine the **actual type of each operand first**. For primitives, `==` normally compares values. For references, `==` compares identity; `equals` compares according to the class-defined rule. When boxing/unboxing appears, proactively handle `null` and do not depend on the wrapper cache. That is the foundation for writing accurate conditions and properly using collections based on `equals/hashCode`.
